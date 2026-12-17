# Use a new extraction. Keep evidence intact by running in a disposable copy.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
function Invoke-ModelAxisLab {
    docker compose -p modelaxis03lab -f compose.yaml -f compose.lab.yaml --profile local-models @args
    if ($LASTEXITCODE -ne 0) {throw "Docker Compose failed"}
}
if (-not (Test-Path .env)) {python scripts/configure.py}
Invoke-ModelAxisLab config --quiet
Invoke-ModelAxisLab up -d --build --wait
foreach ($model in "qwen2.5:0.5b","qwen2.5:1.5b","gemma3:1b","qwen2.5:3b"){
    Invoke-ModelAxisLab exec -T ollama ollama pull $model
}
Invoke-ModelAxisLab exec -T ollama ollama list
python benchmarks/score03.py
if ($LASTEXITCODE -ne 0) {throw "Locked score check failed"}
python benchmarks/preview03.py
if ($LASTEXITCODE -ne 0) {throw "Live training or preview failed"}
python benchmarks/controls03.py
if ($LASTEXITCODE -ne 0) {throw "Admission test failed"}
Push-Location frontend
try {
    npm.cmd ci
    if ($LASTEXITCODE -ne 0) {throw "Frontend installation failed"}
    npx.cmd playwright install chromium
    if ($LASTEXITCODE -ne 0) {throw "Chromium installation failed"}
    node live.cjs
    if ($LASTEXITCODE -ne 0) {throw "Browser verification failed"}
} finally {Pop-Location}
