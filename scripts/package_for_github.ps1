# Packages HeartyFlow for GitHub web upload (no Git install required).
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$outDir = Join-Path $root "github-upload"
$zipPath = Join-Path $root "heartymeals-github.zip"

if (Test-Path $outDir) { Remove-Item $outDir -Recurse -Force }
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
New-Item -ItemType Directory -Path $outDir | Out-Null

$include = @(
    "app.py",
    "requirements.txt",
    "README.md",
    ".gitignore",
    ".streamlit",
    "app",
    "database",
    "data",
    "locales",
    "marketing",
    "models",
    "pages",
    "reports",
    "scripts",
    "services",
    "ui",
    "utils",
    "LOGO",
    "FICHAS TECNICAS"
)

foreach ($item in $include) {
    $src = Join-Path $root $item
    if (-not (Test-Path $src)) { continue }
    $dest = Join-Path $outDir $item
    Copy-Item $src $dest -Recurse -Force
}

# Include demo database (normally gitignored)
$dbSrc = Join-Path $root "database\heartyflow.db"
$dbDest = Join-Path $outDir "database\heartyflow.db"
if (Test-Path $dbSrc) {
    New-Item -ItemType Directory -Path (Split-Path $dbDest) -Force | Out-Null
    Copy-Item $dbSrc $dbDest -Force
}

# Strip junk from package
$prune = @(
    (Join-Path $outDir ".venv"),
    (Join-Path $outDir "__pycache__"),
    (Join-Path $outDir "agent-tools"),
    (Join-Path $outDir "terminals"),
    (Join-Path $outDir "github-upload"),
    (Join-Path $outDir "data\exports\*.xlsx")
)
foreach ($pattern in $prune) {
    Get-ChildItem $pattern -Recurse -Force -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
}
Get-ChildItem $outDir -Recurse -Directory -Filter "__pycache__" |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

Compress-Archive -Path (Join-Path $outDir "*") -DestinationPath $zipPath -Force
Write-Host "Created: $zipPath"
Write-Host "Size MB:" ([math]::Round((Get-Item $zipPath).Length / 1MB, 2))