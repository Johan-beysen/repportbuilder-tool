# Export een rapport als standalone HTML via Docker.
# Vereiste: Docker Desktop moet draaien.
#
# Gebruik:
#   .\scripts\export-html.ps1
#   .\scripts\export-html.ps1 -Report 2026-KlantNaam
#   .\scripts\export-html.ps1 -Report 2026-KlantNaam -Feedback

param(
    [string]$Report = "YYYY-Voorbeeld",
    [switch]$Feedback
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error "Docker niet gevonden in PATH. Start Docker Desktop."
    exit 1
}

$Root = (Resolve-Path "$PSScriptRoot\..").Path
Set-Location $Root

if ($Feedback) {
    Write-Host "Feedback export starten voor: $Report"
} else {
    Write-Host "HTML export starten voor: $Report"
}
Write-Host "(Docker container bouwen/starten indien nodig...)"
Write-Host ""

$FeedbackFlag = if ($Feedback) { "--feedback" } else { "" }

if ($Feedback) {
    docker compose run --rm report bash scripts/export-html.sh $Report --feedback
} else {
    docker compose run --rm report bash scripts/export-html.sh $Report
}

if ($LASTEXITCODE -ne 0) { Write-Error "Export mislukt (exit $LASTEXITCODE)."; exit 1 }

Write-Host ""
Write-Host "Klaar. Bestand staat in: $Root\export\"
