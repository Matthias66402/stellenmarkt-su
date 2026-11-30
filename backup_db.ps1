# Erstellt einen pg_dump-Backup der laufenden Postgres-Datenbank (stellenmarkt_postgres).
#
# Aufruf:      .\backup_db.ps1
# Restore:     docker cp backups\stellenmarkt_20260910_083000.sql stellenmarkt_postgres:/tmp/restore.sql
#              docker exec stellenmarkt_postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/restore.sql'
#              (nicht per Get-Content | docker exec: PowerShell 5.1 zerstört dabei die Umlaute)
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

# Nur die letzten $keepLast Backups behalten
Get-ChildItem $backupDir -Filter "stellenmarkt_*.sql" |
    Sort-Object LastWriteTime -Descending |
    Select-Object -Skip $keepLast |
    Remove-Item -Force
