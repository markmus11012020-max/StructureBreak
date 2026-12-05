# Sync the working tree to the production server and rebuild changed services.
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts/sync_to_server.ps1
#   powershell -ExecutionPolicy Bypass -File scripts/sync_to_server.ps1 -Services "api web"

param(
  [string]$Services = "api web",
  [switch]$Verify,
  [string]$IntegrationEnv = "",
  [switch]$StartTelegramBot
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$archive = Join-Path $env:TEMP "structurebreak-src.tgz"

Push-Location $root
try {
  tar -czf $archive `
    --exclude=.git --exclude=node_modules --exclude=dist `
    --exclude=.env --exclude=1.txt --exclude=structurebreak.egg-info `
    --exclude=.pytest_cache --exclude=.ruff_cache --exclude=*.mp4 `
    TZ_StructureBreak.md TZ_StructureBreak.pdf README.md pyproject.toml alembic.ini `
    .env.example .dockerignore .gitignore .gitattributes .editorconfig docker-compose.yml `
    .github apps packages services infra docs scripts tests
} finally {
  Pop-Location
}

$scpArgs = @("-i", "$env:USERPROFILE\.ssh\structurebreak_open", $archive)
if ($IntegrationEnv) {
  $scpArgs += $IntegrationEnv
}
$scpArgs += "deploy@38.180.147.17:/tmp/"
scp @scpArgs
if ($LASTEXITCODE -ne 0) {
  throw "scp failed with exit code $LASTEXITCODE"
}

$remote = "tar -xzf /tmp/structurebreak-src.tgz -C /opt/structurebreak && rm -f /tmp/structurebreak-src.tgz && cd /opt/structurebreak"
if ($IntegrationEnv) {
  $remote += " && python3 scripts/apply_integration_env.py"
}
$remote += " && docker compose up -d --build $Services"
if ($StartTelegramBot) {
  $remote += " && docker compose --profile bots up -d --build telegram-bot"
}
if ($Verify) {
  $remote += " && bash scripts/verify_prod.sh && bash scripts/check_env_bots.sh"
}

ssh structurebreak $remote
if ($LASTEXITCODE -ne 0) {
  throw "remote deploy failed with exit code $LASTEXITCODE"
}

Write-Host "sync complete"
