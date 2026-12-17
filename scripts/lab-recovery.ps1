# Synthetic lab only. Run from extracted modelaxis with the Python test environment active.
param([switch]$SyntheticLab)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
if (!$SyntheticLab) { throw "Only use -SyntheticLab on a disposable mxdef16 installation" }
if (!(Test-Path ../root.crt) -or !(Test-Path .env)) { throw "Missing local HTTPS configuration" }
function Invoke-LabCompose {
    docker --context desktop-linux compose -p mxdef16 --profile local-models --profile monitoring --profile edge -f compose.yaml -f compose.https.yaml @args
    if ($LASTEXITCODE) { throw "Compose operation failed" }
}
$actual=Invoke-LabCompose ps -q api
if (!$actual) {throw "Expected a running lab API"}
$dir=docker --context desktop-linux inspect $actual --format '{{index .Config.Labels "com.docker.compose.project.working_dir"}}'
if ($dir -ne (Get-Location).Path) { throw "Wrong lab directory" }
New-Item -ItemType Directory -Force ../proof | Out-Null
try {
    Invoke-LabCompose stop ollama
    python benchmarks/recovery.py down
    Invoke-LabCompose stop redis
    python benchmarks/redis_probe.py down
} finally {
    Invoke-LabCompose start redis ollama
}
Invoke-LabCompose restart worker
Start-Sleep 12
python benchmarks/redis_probe.py up
python benchmarks/recovery.py up
Invoke-LabCompose exec -T worker celery -A app.workers:celery inspect ping
python scripts/probe.py
