# Run against a dedicated Docker context. No pruning or existing volume changes.
$ErrorActionPreference = 'Stop'
function Invoke-CheckedDocker {
    & docker @args
    if ($LASTEXITCODE -ne 0) { throw "Docker command failed ($LASTEXITCODE)" }
}
Invoke-CheckedDocker version
Invoke-CheckedDocker compose version
$id = "mx-probe-" + [guid]::NewGuid().ToString("N")
Invoke-CheckedDocker network create $id
try {
    Invoke-CheckedDocker volume create $id
    try {
        Invoke-CheckedDocker run --rm --network $id -v "${id}:/probe" alpine:3.22 sh -ec "echo $id > /probe/check"
        Invoke-CheckedDocker run --rm --network $id -v "${id}:/probe:ro" alpine:3.22 grep -Fx $id /probe/check
        Invoke-CheckedDocker run -d --name $id --network $id alpine:3.22 sleep 90
        try {
            Invoke-CheckedDocker run --rm --network $id alpine:3.22 ping -c 1 $id
        } finally { Invoke-CheckedDocker rm -f $id }
    } finally { Invoke-CheckedDocker volume rm $id }
} finally { Invoke-CheckedDocker network rm $id }
Invoke-CheckedDocker compose --profile local-models --profile monitoring config --quiet
Invoke-CheckedDocker compose --profile local-models --profile monitoring up --build --wait --wait-timeout 360
Invoke-CheckedDocker compose ps
Invoke-CheckedDocker compose exec -T api alembic current
Invoke-CheckedDocker compose exec -T worker celery -A app.workers:celery inspect ping --timeout 10
Invoke-CheckedDocker compose exec -T ollama ollama list
Invoke-RestMethod http://127.0.0.1:8000/health/ready
Invoke-RestMethod http://127.0.0.1:9090/-/ready
Invoke-RestMethod http://127.0.0.1:3002/api/health
