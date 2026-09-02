$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
python -m pytest
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Set-Location extension
if (-not (Test-Path node_modules)) { npm install }
npm run lint
