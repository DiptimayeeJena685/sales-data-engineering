$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force -Path output | Out-Null
& python -m sales_etl demo
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
exit 0
