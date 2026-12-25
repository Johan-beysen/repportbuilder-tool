# Nieuw rapport:   .\scripts\new-report.ps1 -Engagement 2026-KlantNaam -Klant "Klant NV"
param(
    [Parameter(Mandatory)][string]$Engagement,
    [string]$Klant = "KLANT_NAAM",
    [string]$Type = "Pentestrapport"
)
$ErrorActionPreference = "Stop"
Set-Location (Resolve-Path "$PSScriptRoot\..").Path
docker compose run --rm --no-deps report python3 scripts/new_report.py $Engagement --klant $Klant --type $Type
if ($LASTEXITCODE -ne 0) { exit 1 }
