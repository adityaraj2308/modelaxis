# ModelAxis | Docker Desktop on Windows

Extract ModelAxis-Final-Source.zip to a short private path. Use PowerShell from its modelaxis directory. This profile uses local PostgreSQL, Redis, worker, beat, API, Next production server, Ollama, monitoring and Caddy. Use Linux containers and current Compose with !override and !reset support. Reserve localhost ports 20443, 20590 and 20502. Allow time and disk for image and weight downloads. No cloud credentials needed.

If the lab is still running, use its original folder and configuration for management. Never connect a newly generated environment to existing volumes. For a second installation choose a fresh project name and unused ports, updating origin and test URLs accordingly. Run the configuration commands only on a fresh installation.

~~~powershell
python scripts/configure.py --https
python scripts/monitoring.py
function Invoke-ModelAxisCompose {
  docker --context desktop-linux compose -p mxdef16 --profile local-models --profile monitoring --profile edge -f compose.yaml -f compose.https.yaml @args
  if ($LASTEXITCODE) { throw "Compose command failed" }
}
Invoke-ModelAxisCompose config --quiet
Invoke-ModelAxisCompose up -d --build --wait --wait-timeout 300
Invoke-ModelAxisCompose ps -a
Invoke-ModelAxisCompose exec -T api alembic current
Invoke-ModelAxisCompose cp edge:/data/caddy/pki/authorities/local/root.crt ../root.crt
foreach ($model in 'qwen2.5:1.5b','qwen2.5:3b','qwen3:4b-instruct-2507-q4_K_M','gemma3:1b','llama3.2:3b','all-minilm') {
  Invoke-ModelAxisCompose exec -T ollama ollama pull $model
}
~~~

Use https://localhost:20443 with the verified lab CA in an isolated browser profile. Do not disable certificate verification globally. Keep .env, .secrets, CA private keys, database and volumes private. Prometheus is on http://127.0.0.1:20590 and Grafana on http://127.0.0.1:20502. Allow a scrape interval. Registration creates a regular workspace. Choose a pulled model for direct inference. In Playground choose Single model to continue a conversation. Try Local Smart with “Convert 3 hours to minutes.” Other Local Smart requests require qualification. Auto needs a trained active artifact.

## Verification from source

~~~powershell
py -3.11 -m venv ../mxvenv
& ../mxvenv/Scripts/Activate.ps1
python -m pip install -c backend/requirements.lock -e "backend[test]"
python scripts/probe.py
Push-Location backend
python -m pytest -q
Pop-Location
Push-Location frontend
npm.cmd ci
npm.cmd run typecheck
npm.cmd test
Pop-Location
~~~

Extract ModelAxis-Routing-and-Benchmark-Evidence.zip alongside the source folder. The directories modelaxis, runs, proof and results must be siblings. Follow ModelAxis-Decision-Study.md for the current gates and ModelAxis-Research.md for historical experiments. Use a scratch copy.

Smart is available to a new workspace at temperature zero without workspace training. It checks the exact local model digest at request time. Use qwen3:4b-instruct-2507-q4_K_M (manifest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0). Check the digest against backend/app/approved.json. A missing or different version remains unavailable. Keep QUALITY_VERSION empty. LOCAL_QUALIFICATION only concerns legacy Local Smart. Never use a historical success fraction to qualify a new deployment. Review the active policy in Operator > Qualification and the response rationale in Playground. See ModelAxis-Decision-Study.md for current evidence.

Preload when memory permits with Get-Content scripts/warm_local.py -Raw | docker --context desktop-linux compose -p mxdef16 --profile local-models --profile monitoring --profile edge -f compose.yaml -f compose.https.yaml exec -T api python - (use the direct docker compose command with the same flags if your PowerShell function does not forward stdin). Historical studies in docs/Research.md refer to the previous release.

Use python benchmarks/replay_race.py and python benchmarks/edge_load.py only on the isolated lab. These create synthetic workspaces. For browser tests put dataset.json from proof in ../proof, create ../ui, set $env:NODE_EXTRA_CA_CERTS=(Resolve-Path ../root.crt).Path and $env:MX_SPKI=(python scripts/local_pin.py) and $env:MX_CONTAINER='1'. From frontend install Chromium via npx.cmd playwright install chromium then run node release.cjs, node chat-check.cjs and node operations.cjs. The last requires Docker access to mxdef16-api-1 and temporarily grants its own synthetic operator.

## Super Admin

Verify the operator identity out of band and register the account first. In a protected interactive terminal run Invoke-ModelAxisCompose exec api python -m app.admin OWNER_EMAIL --enroll and supply a unique cryptographically generated 32-character Base32 secret shared only with the authenticator. Sign in again, visit /operator and verify with a current code. Use --revoke in place of --enroll to revoke. Never put the secret on the command line. Restrict host access.

## Disposable database test

Use a fresh dedicated project. Create the unused database once. The test suite recreates its tables repeatedly. Never use an existing application database.

~~~powershell
Invoke-ModelAxisCompose exec -T database createdb -U modelaxis mxtest
Invoke-ModelAxisCompose exec -T database psql -U modelaxis -d mxtest -c "CREATE EXTENSION IF NOT EXISTS vector"
Get-Content scripts/container-tests.sh -Raw | docker --context desktop-linux compose -p mxdef16 --profile local-models --profile monitoring --profile edge -f compose.yaml -f compose.https.yaml run --rm --no-deps -T --user root migrate sh -c 'tr -d "\015" | sh'
~~~

Use Invoke-ModelAxisCompose stop when done. Preserve volumes and configuration. Restart with the same up command.
