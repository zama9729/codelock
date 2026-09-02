$ErrorActionPreference = "Stop"
Set-Location (Join-Path (Split-Path -Parent $PSScriptRoot) "extension")
if (-not (Test-Path node_modules)) { npm install }
npm run package
