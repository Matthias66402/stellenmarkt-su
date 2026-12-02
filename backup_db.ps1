# Erstellt einen pg_dump-Backup der laufenden Postgres-Datenbank (stellenmarkt_postgres)
# und ein ZIP des Ordners data/ (generierte/hochgeladene PDFs, auf die die DB verweist).
# Beide werden mit age verschlüsselt (https://age-encryption.org), im Ordner backups/
# liegt nie Klartext: Die Dateien enthalten Lebensläufe und Personendaten.
#
# Einrichtung (einmalig):
#   winget install FiloSottile.age
#   age-keygen -o $env:USERPROFILE\.stellenmarkt-backup\backup-key.txt
#   age-keygen -y $env:USERPROFILE\.stellenmarkt-backup\backup-key.txt > backups\age-recipient.txt
# Das Skript braucht nur den öffentlichen Schlüssel (backups\age-recipient.txt oder
# Umgebungsvariable BACKUP_AGE_RECIPIENT). Den privaten Schlüssel (backup-key.txt)
# getrennt sichern (Passwort-Manager/USB-Stick) - ohne ihn sind die Backups wertlos.
#
# Aufruf:      .\backup_db.ps1
# Restore DB:  age -d -i <backup-key.txt> -o $env:TEMP\restore.sql backups\stellenmarkt_<Zeitstempel>.sql.age
#              docker cp $env:TEMP\restore.sql stellenmarkt_postgres:/tmp/restore.sql
#              docker exec stellenmarkt_postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/restore.sql'
#              Remove-Item $env:TEMP\restore.sql
#              (nicht per Get-Content | docker exec: PowerShell 5.1 zerstört dabei die Umlaute)
# Restore PDFs: age -d -i <backup-key.txt> -o $env:TEMP\data.zip backups\stellenmarkt_<Zeitstempel>_data.zip.age
#              Expand-Archive $env:TEMP\data.zip -DestinationPath data -Force; Remove-Item $env:TEMP\data.zip
#
# Empfehlung: regelmässig laufen lassen (z.B. per Windows Task Scheduler taeglich),
# damit ein Datenverlust durch Docker/WSL2-Resets, "down -v" o.ae. nicht die
# einzige Kopie der Daten trifft.

$ErrorActionPreference = "Stop"

$container = "stellenmarkt_postgres"
$backupDir = Join-Path $PSScriptRoot "backups"
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$keepLast = 14

# age finden: im PATH oder im winget-Paketordner (geplante Aufgaben sehen den
# PATH-Eintrag von winget je nach Anmeldung nicht).
$age = (Get-Command age -ErrorAction SilentlyContinue).Source
if (-not $age) {
    $age = (Get-ChildItem (Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages") -Recurse -Filter "age.exe" `
        -ErrorAction SilentlyContinue | Select-Object -First 1).FullName
}
if (-not $age) {
    Write-Error "age nicht gefunden. Installieren: winget install FiloSottile.age"
    exit 1
}

# Öffentlicher Schlüssel: Umgebungsvariable oder backups\age-recipient.txt.
$recipient = $env:BACKUP_AGE_RECIPIENT
$recipientFile = Join-Path $backupDir "age-recipient.txt"
if (-not $recipient -and (Test-Path $recipientFile)) {
    $recipient = (Get-Content $recipientFile -Raw).Trim()
}
if (-not $recipient) {
    Write-Error "Kein oeffentlicher Schluessel (BACKUP_AGE_RECIPIENT bzw. $recipientFile) - ohne Verschluesselung wird kein Backup geschrieben."
    exit 1
}

function Protect-BackupFile($plainFile, $targetFile) {
    # Klartext verschlüsseln und sofort löschen, auch wenn age scheitert.
    try {
        & $age -r $recipient -o $targetFile $plainFile
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $targetFile) -or (Get-Item $targetFile).Length -eq 0) {
            throw "Verschluesselung von $plainFile fehlgeschlagen."
        }
    } finally {
        Remove-Item $plainFile -Force -ErrorAction SilentlyContinue
    }
    Write-Host "Backup erstellt: $targetFile"
}

$running = docker ps --filter "name=^$container`$" --format "{{.Names}}"
if (-not $running) {
    Write-Error "Container '$container' laeuft nicht. Erst 'docker compose up -d' ausfuehren."
    exit 1
}

New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
# Klartext nur kurz im Temp-Ordner des Nutzers, nie in backups/.
$tempDir = Join-Path ([System.IO.Path]::GetTempPath()) "stellenmarkt_backup_$timestamp"
New-Item -ItemType Directory -Force -Path $tempDir | Out-Null

try {
    # Dump im Container schreiben und per "docker cp" byte-genau holen. NICHT die
    # Ausgabe von "docker exec" in PowerShell einlesen: PowerShell 5.1 dekodiert sie
    # mit der Konsolen-Codepage (z.B. 850) und macht aus UTF-8-Umlauten Mojibake
    # ("ö" -> "├Â").
    $plainSql = Join-Path $tempDir "stellenmarkt_$timestamp.sql"
    docker exec $container sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" > /tmp/backup.sql'
    if ($LASTEXITCODE -ne 0) {
        Write-Error "pg_dump fehlgeschlagen."
        exit 1
    }
    docker cp "${container}:/tmp/backup.sql" $plainSql
    $copyExit = $LASTEXITCODE
    docker exec $container rm -f /tmp/backup.sql
    if ($copyExit -ne 0 -or -not (Test-Path $plainSql) -or (Get-Item $plainSql).Length -eq 0) {
        Write-Error "Backup-Datei konnte nicht aus dem Container kopiert werden."
        exit 1
    }
    Protect-BackupFile $plainSql (Join-Path $backupDir "stellenmarkt_$timestamp.sql.age")

    # PDFs aus data/ (Bind-Mount des App-Containers) mit gleichem Zeitstempel sichern.
    # Einträge einzeln mit "/" als Trenner anlegen: Compress-Archive und
    # ZipFile.CreateFromDirectory schreiben unter PowerShell 5.1 (.NET Framework)
    # Backslashes in die Eintragsnamen, solche ZIPs entpacken unter Linux falsch.
    $dataDir = Join-Path $PSScriptRoot "data"
    if (Test-Path $dataDir) {
        $plainZip = Join-Path $tempDir "stellenmarkt_${timestamp}_data.zip"
        Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
        $dataRoot = (Resolve-Path $dataDir).Path.TrimEnd('\') + '\'
        $zip = [System.IO.Compression.ZipFile]::Open($plainZip, [System.IO.Compression.ZipArchiveMode]::Create)
        try {
            foreach ($file in Get-ChildItem $dataDir -Recurse -File) {
                $entryName = $file.FullName.Substring($dataRoot.Length).Replace('\', '/')
                [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                    $zip, $file.FullName, $entryName, [System.IO.Compression.CompressionLevel]::Optimal) | Out-Null
            }
        } finally {
            $zip.Dispose()
        }
        Protect-BackupFile $plainZip (Join-Path $backupDir "stellenmarkt_${timestamp}_data.zip.age")
    } else {
        Write-Warning "Ordner '$dataDir' fehlt - PDFs nicht gesichert."
    }
} finally {
    Remove-Item $tempDir -Recurse -Force -ErrorAction SilentlyContinue
}

# Nur die letzten $keepLast Backups behalten (DB-Dumps und PDF-ZIPs getrennt)
foreach ($pattern in @("stellenmarkt_*.sql.age", "stellenmarkt_*_data.zip.age")) {
    Get-ChildItem $backupDir -Filter $pattern |
        Sort-Object LastWriteTime -Descending |
        Select-Object -Skip $keepLast |
        Remove-Item -Force
}
