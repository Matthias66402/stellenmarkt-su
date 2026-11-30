# Erstellt einen pg_dump-Backup der laufenden Postgres-Datenbank (stellenmarkt_postgres)
# und ein ZIP des Ordners data/ (generierte/hochgeladene PDFs, auf die die DB verweist).
#
# Aufruf:      .\backup_db.ps1
# Restore DB:  docker cp backups\stellenmarkt_20260910_083000.sql stellenmarkt_postgres:/tmp/restore.sql
#              docker exec stellenmarkt_postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/restore.sql'
#              (nicht per Get-Content | docker exec: PowerShell 5.1 zerstört dabei die Umlaute)
# Restore PDFs: Expand-Archive backups\stellenmarkt_20260910_083000_data.zip -DestinationPath data -Force
#
# Empfehlung: regelmässig laufen lassen (z.B. per Windows Task Scheduler taeglich),
# damit ein Datenverlust durch Docker/WSL2-Resets, "down -v" o.ae. nicht die
# einzige Kopie der Daten trifft.

$ErrorActionPreference = "Stop"

$container = "stellenmarkt_postgres"
$backupDir = Join-Path $PSScriptRoot "backups"
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$backupFile = Join-Path $backupDir "stellenmarkt_$timestamp.sql"
$keepLast = 14

$running = docker ps --filter "name=^$container`$" --format "{{.Names}}"
if (-not $running) {
    Write-Error "Container '$container' laeuft nicht. Erst 'docker compose up -d' ausfuehren."
    exit 1
}

New-Item -ItemType Directory -Force -Path $backupDir | Out-Null

# Dump im Container schreiben und per "docker cp" byte-genau holen. NICHT die
# Ausgabe von "docker exec" in PowerShell einlesen: PowerShell 5.1 dekodiert sie
# mit der Konsolen-Codepage (z.B. 850) und macht aus UTF-8-Umlauten Mojibake
# ("ö" -> "├Â").
docker exec $container sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" > /tmp/backup.sql'
if ($LASTEXITCODE -ne 0) {
    Write-Error "pg_dump fehlgeschlagen."
    exit 1
}
docker cp "${container}:/tmp/backup.sql" $backupFile
$copyExit = $LASTEXITCODE
docker exec $container rm -f /tmp/backup.sql
if ($copyExit -ne 0 -or -not (Test-Path $backupFile) -or (Get-Item $backupFile).Length -eq 0) {
    Write-Error "Backup-Datei konnte nicht aus dem Container kopiert werden."
    exit 1
}

Write-Host "Backup erstellt: $backupFile"

# PDFs aus data/ (Bind-Mount des App-Containers) mit gleichem Zeitstempel sichern.
# Einträge einzeln mit "/" als Trenner anlegen: Compress-Archive und
# ZipFile.CreateFromDirectory schreiben unter PowerShell 5.1 (.NET Framework)
# Backslashes in die Eintragsnamen, solche ZIPs entpacken unter Linux falsch.
$dataDir = Join-Path $PSScriptRoot "data"
if (Test-Path $dataDir) {
    $dataFile = Join-Path $backupDir "stellenmarkt_${timestamp}_data.zip"
    Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
    $dataRoot = (Resolve-Path $dataDir).Path.TrimEnd('\') + '\'
    $zip = [System.IO.Compression.ZipFile]::Open($dataFile, [System.IO.Compression.ZipArchiveMode]::Create)
    try {
        foreach ($file in Get-ChildItem $dataDir -Recurse -File) {
            $entryName = $file.FullName.Substring($dataRoot.Length).Replace('\', '/')
            [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                $zip, $file.FullName, $entryName, [System.IO.Compression.CompressionLevel]::Optimal) | Out-Null
        }
    } finally {
        $zip.Dispose()
    }
    Write-Host "Backup erstellt: $dataFile"
} else {
    Write-Warning "Ordner '$dataDir' fehlt - PDFs nicht gesichert."
}

# Nur die letzten $keepLast Backups behalten (DB-Dumps und PDF-ZIPs getrennt)
foreach ($pattern in @("stellenmarkt_*.sql", "stellenmarkt_*_data.zip")) {
    Get-ChildItem $backupDir -Filter $pattern |
        Sort-Object LastWriteTime -Descending |
        Select-Object -Skip $keepLast |
        Remove-Item -Force
}
