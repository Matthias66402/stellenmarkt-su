# Release mit Nachweisen (qualitaetsmanagement.md Abschnitt 5, Lücke Q2).
#
# Schritt 1, Nachweise:   .\release.ps1 [-Name release-JJJJ-MM-TT]
#   - prüft: Branch main, nichts Ungespeichertes, Stand wie origin/main,
#     CI und Security für diesen Commit auf GitHub grün, Tag und Ordner neu
#   - führt im App-Container release_evidence.py aus: Unit-Tests,
#     eval_matching.py, --fairness, eval/run_red_team.py (kostet KI-Aufrufe)
#   - legt die Ergebnisse in docs/compliance/nachweise/<Name>/ ab
#   Danach von Hand: Ergebnisse prüfen, Prüfprotokoll ergänzen, committen,
#   Tag setzen, pushen (das Skript zeigt die Befehle).
#
# Schritt 2, Archivkopie: .\release.ps1 -Archive [-Name release-JJJJ-MM-TT]
#   - git bundle des ganzen Repositorys, mit age verschlüsselt wie die
#     Datensicherungen (backup_db.ps1), nach backups\releases\<Name>.bundle.age
#   - die Kopie an den zweiten Ort zu bringen ist noch offen (Q3)
#   Wiederherstellen: age -d -i <backup-key.txt> -o $env:TEMP\r.bundle backups\releases\<Name>.bundle.age
#                     git clone $env:TEMP\r.bundle stellenmarkt-su-restore
#
# Probelauf:              .\release.ps1 -Probe
#   - dieselben Prüfungen ohne die Bedingungen an Git und CI, Ergebnisse im
#     Temp-Ordner statt in docs/. Kein Release.

param(
    [string]$Name = ("release-" + (Get-Date -Format "yyyy-MM-dd")),
    [switch]$Archive,
    [switch]$Probe
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$utf8 = New-Object System.Text.UTF8Encoding $false
$container = "stellenmarkt_app"

if ($Name -notmatch '^release-\d{4}-\d{2}-\d{2}(-\d+)?$') {
    Write-Error "Name muss release-JJJJ-MM-TT sein (zweites Release am selben Tag: release-JJJJ-MM-TT-2)."
    exit 1
}

function Get-Git {
    $out = & git @args
    if ($LASTEXITCODE -ne 0) { throw "git $args fehlgeschlagen." }
    return $out
}

function Test-Tag($tag) {
    & git rev-parse -q --verify "refs/tags/$tag" | Out-Null
    return $LASTEXITCODE -eq 0
}

# ---------------------------------------------------------------- Archivkopie
if ($Archive) {
    if (-not (Test-Tag $Name)) {
        Write-Error "Tag $Name gibt es nicht. Erst Schritt 1 abschließen und den Tag setzen."
        exit 1
    }
    $age = (Get-Command age -ErrorAction SilentlyContinue).Source
    if (-not $age) {
        $age = (Get-ChildItem (Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages") -Recurse -Filter "age.exe" `
            -ErrorAction SilentlyContinue | Select-Object -First 1).FullName
    }
    if (-not $age) { Write-Error "age nicht gefunden. Installieren: winget install FiloSottile.age"; exit 1 }
    $recipient = $env:BACKUP_AGE_RECIPIENT
    $recipientFile = Join-Path $PSScriptRoot "backups\age-recipient.txt"
    if (-not $recipient -and (Test-Path $recipientFile)) { $recipient = (Get-Content $recipientFile -Raw).Trim() }
    if (-not $recipient) { Write-Error "Kein öffentlicher Schlüssel (BACKUP_AGE_RECIPIENT bzw. $recipientFile)."; exit 1 }

    $targetDir = Join-Path $PSScriptRoot "backups\releases"
    $target = Join-Path $targetDir "$Name.bundle.age"
    if (Test-Path $target) { Write-Error "$target gibt es schon."; exit 1 }
    New-Item -ItemType Directory -Force -Path $targetDir | Out-Null
    $plain = Join-Path ([System.IO.Path]::GetTempPath()) "$Name.bundle"
    try {
        Get-Git bundle create $plain --all | Out-Null
        Get-Git bundle verify $plain | Out-Null
        & $age -r $recipient -o $target $plain
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $target) -or (Get-Item $target).Length -eq 0) {
            throw "Verschlüsselung fehlgeschlagen."
        }
    } finally {
        Remove-Item $plain -Force -ErrorAction SilentlyContinue
    }
    Write-Host "Archivkopie: $target"
    Write-Host "Noch an den zweiten Ort bringen (qualitaetsmanagement.md Q3)."
    exit 0
}

# ------------------------------------------------------------------ Nachweise
$sha = Get-Git rev-parse HEAD
$ciLines = @()
if ($Probe) {
    $sha = "$sha (Probelauf, Arbeitsstand nicht geprüft)"
    $outDir = Join-Path ([System.IO.Path]::GetTempPath()) "$Name-probe-$(Get-Date -Format 'HHmmss')"
    $ciLines += "- nicht geprüft (Probelauf)"
} else {
    $branch = Get-Git rev-parse --abbrev-ref HEAD
    if ($branch -ne "main") { Write-Error "Release nur von main (aktuell: $branch)."; exit 1 }
    if (Get-Git status --porcelain) { Write-Error "Es gibt ungespeicherte oder neue Dateien. Erst committen oder aufräumen."; exit 1 }
    Get-Git fetch -q origin | Out-Null
    if ($sha -ne (Get-Git rev-parse origin/main)) { Write-Error "main ist nicht gleich origin/main. Erst pushen bzw. holen."; exit 1 }
    if (Test-Tag $Name) { Write-Error "Tag $Name gibt es schon."; exit 1 }
    $outDir = Join-Path $PSScriptRoot "docs\compliance\nachweise\$Name"
    if (Test-Path $outDir) { Write-Error "$outDir gibt es schon."; exit 1 }

    $remote = Get-Git remote get-url origin
    if ($remote -notmatch 'github\.com[/:](.+?)(\.git)?$') { Write-Error "origin ist kein GitHub-Repository: $remote"; exit 1 }
    $repo = $Matches[1]
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $runs = (Invoke-RestMethod -Uri "https://api.github.com/repos/$repo/actions/runs?head_sha=$sha" `
        -Headers @{ Accept = "application/vnd.github+json" }).workflow_runs
    foreach ($workflow in "CI", "Security") {
        $run = $runs | Where-Object { $_.name -eq $workflow -and $_.event -eq "push" } |
            Sort-Object created_at -Descending | Select-Object -First 1
        if (-not $run -or $run.status -ne "completed" -or $run.conclusion -ne "success") {
            $state = if ($run) { "$($run.status) $($run.conclusion)" } else { "kein Lauf" }
            Write-Error "$workflow für $sha ist nicht grün ($state). Erst abwarten bzw. Fehler beheben."
            exit 1
        }
        $ciLines += "- ${workflow}: $($run.html_url)"
    }
}

if (-not (docker ps --filter "name=^$container`$" --format "{{.Names}}")) {
    Write-Error "Container '$container' läuft nicht. Erst 'docker compose up -d' ausführen."
    exit 1
}
$image = docker inspect -f "{{.Image}}" $container

Write-Host "Prüfungen für $Name ($sha) laufen, das dauert einige Minuten ..."
docker exec $container rm -rf /tmp/release_src /tmp/release_out
docker exec $container mkdir -p /tmp/release_src
docker cp release_evidence.py "${container}:/tmp/release_src/release_evidence.py"
docker cp tests "${container}:/tmp/release_src/tests"
docker exec -w /app -e PYTHONIOENCODING=utf-8 $container python /tmp/release_src/release_evidence.py `
    --app-dir /app --out /tmp/release_out --tests /tmp/release_src
$evidenceExit = $LASTEXITCODE
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
docker cp "${container}:/tmp/release_out/." $outDir
docker exec $container rm -rf /tmp/release_src /tmp/release_out

$summary = [System.IO.File]::ReadAllText((Join-Path $outDir "summary.json"), $utf8) | ConvertFrom-Json
$checkLines = foreach ($p in $summary.checks.PSObject.Properties) {
    "| $($p.Name) | $($p.Value.exit_code) | $($p.Value.summary) |"
}
$result = if ($summary.passed) { "bestanden" } else { "NICHT bestanden" }
$readme = @"
# Nachweise $Name

| Angabe | Wert |
|---|---|
| Geprüfter Stand (Commit) | ``$sha`` |
| Zeitpunkt der Prüfungen | $($summary.run_at) |
| Image des App-Containers | ``$image`` |
| Profil-Version | $($summary.versions.PROFILE_VERSION) |
| Schwelle | $($summary.versions.MIN_MATCH_SIMILARITY) |
| Modelle | Profil $($summary.versions.PROFILE_MODEL), Assistent $($summary.versions.ASSISTANT_MODEL), Stände in ``summary.json`` |
| Ergebnis der automatischen Prüfungen | $result |

CI und Sicherheitsprüfungen für diesen Commit:
$($ciLines -join "`n")

| Prüfung | Exit-Code | Ergebnis |
|---|---|---|
$($checkLines -join "`n")

Die Matching-Auswertung (``matching.txt``) wird von Hand bewertet
(``qualitaetsmanagement.md`` Abschnitt 4). Freigabe und Bewertung stehen im
Prüfprotokoll (``risikomanagement.md`` Abschnitt 4).

Erzeugt von ``release.ps1``. Enthält nur Zahlen, IDs und Kurztexte der
synthetischen Auswertungs-DB; keine Modellantworten.
"@
[System.IO.File]::WriteAllText((Join-Path $outDir "README.md"), ($readme -replace "`r`n", "`n") + "`n", $utf8)

Write-Host ""
Write-Host "Nachweise: $outDir ($result)"
if ($Probe) { Write-Host "Probelauf, kein Release."; exit $evidenceExit }
if ($evidenceExit -ne 0) {
    Write-Host "Keine Freigabe. Den Ordner als Beleg behalten oder löschen, Fehler beheben, neu starten."
    exit 1
}
Write-Host @"
Nächste Schritte:
  1. matching.txt bewerten, Zeile im Prüfprotokoll ergänzen (risikomanagement.md Abschnitt 4)
  2. git add docs/compliance/nachweise/$Name docs/compliance/risikomanagement.md
     git commit -m "evidence for $Name"
  3. git tag -a $Name -m "$Name"
     git push origin main $Name
  4. .\release.ps1 -Archive -Name $Name
"@
