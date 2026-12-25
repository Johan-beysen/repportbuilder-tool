# Export naar één HTML-bestand:   .\scripts\export-html.ps1 -Report 2026-KlantNaam [-Feedback]
param(
    [Parameter(Mandatory)][string]$Report,
    [switch]$Feedback
)
$ErrorActionPreference = "Stop"
Set-Location (Resolve-Path "$PSScriptRoot\..").Path
$Soort = if ($Feedback) { "feedback" } else { "html" }
docker compose run --rm --no-deps report python3 scripts/export.py $Soort $Report
if ($LASTEXITCODE -ne 0) { exit 1 }
