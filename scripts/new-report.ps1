# Scaffold een nieuw engagement-rapport vanuit de templates.
#
# Gebruik:
#   .\scripts\new-report.ps1 -Engagement 2026-KlantNaam

param(
    [Parameter(Mandatory)]
    [string]$Engagement
)

$ErrorActionPreference = "Stop"

$Root      = (Resolve-Path "$PSScriptRoot\..").Path
$Target    = Join-Path $Root "docs\reports\$Engagement"
$Templates = Join-Path $Root "docs\templates"

if (Test-Path $Target) {
    Write-Error "Map bestaat al: $Target"
    exit 1
}

# Directories
foreach ($dir in @("findings", "uitgevoerde-exploits", "assets\screenshots", "endpoints", "tasks")) {
    New-Item -ItemType Directory -Force -Path "$Target\$dir" | Out-Null
}
New-Item -ItemType File -Force -Path "$Target\endpoints\.gitkeep" | Out-Null
New-Item -ItemType File -Force -Path "$Target\tasks\.gitkeep"     | Out-Null

# Report pages
Copy-Item "$Templates\pentest-report.md"            "$Target\index.qmd"
Copy-Item "$Templates\executive-summary.md"         "$Target\executive-summary.md"
Copy-Item "$Templates\bevindingen-overzicht.qmd"    "$Target\bevindingen-overzicht.qmd"
Copy-Item "$Templates\bevindingen-per-severity.qmd" "$Target\bevindingen-per-severity.qmd"
Copy-Item "$Templates\tasks.qmd"                    "$Target\tasks.qmd"
Copy-Item "$Templates\endpoint-matrix.qmd"          "$Target\endpoint-matrix.qmd"
Copy-Item "$Templates\owasp-coverage.qmd"           "$Target\owasp-coverage.qmd"
Copy-Item "$Templates\tasks-feedback.qmd"           "$Target\tasks-feedback.qmd"

# Engagement config
Copy-Item "$Templates\engagement.yml"               "$Target\engagement.yml"

# Lua filter metadata for finding/exploit detail pages
@"
filters:
  - ../../../../filters/finding-meta.lua
"@ | Set-Content "$Target\findings\_metadata.yml" -Encoding UTF8

@"
filters:
  - ../../../../filters/finding-meta.lua
"@ | Set-Content "$Target\uitgevoerde-exploits\_metadata.yml" -Encoding UTF8

# Scope page
@"
# Scope — $Engagement

{{< include ../../snippets/boilerplate/scope-disclaimer.md >}}

## In Scope

| Target | Type | Omgeving |
|--------|------|----------|
| | | |

## Testperiode

| | |
|---|---|
| Start | YYYY-MM-DD |
| Einde | YYYY-MM-DD |
| Tester | WeIT |
"@ | Set-Content "$Target\scope.md" -Encoding UTF8

Write-Host ""
Write-Host "Aangemaakt: $Target"
Write-Host ""
Write-Host "Voeg het volgende toe aan _quarto.yml onder website.sidebar.contents:"
Write-Host ""
@"
      - section: "${Engagement}"
        contents:
          - text: "Overzicht"
            href: docs/reports/${Engagement}/index.qmd
          - text: "OWASP Top 10"
            href: docs/reports/${Engagement}/bevindingen-overzicht.qmd
          - text: "Severity levels"
            href: docs/reports/${Engagement}/bevindingen-per-severity.qmd
          - text: "Tasks"
            href: docs/reports/${Engagement}/tasks.qmd
          - text: "Endpoint Matrix"
            href: docs/reports/${Engagement}/endpoint-matrix.qmd
          - text: "OWASP Coverage"
            href: docs/reports/${Engagement}/owasp-coverage.qmd
          - section: "Bevindingen"
            contents:
              - section: "Critical"
                contents: []
              - section: "High"
                contents: []
              - section: "Medium"
                contents: []
              - section: "Low"
                contents: []
              - section: "Info"
                contents: []
          - section: "Annex"
            contents:
              - section: "Uitgevoerde Exploits"
                contents: []
"@
