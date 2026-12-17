# ModelAxis quick start — Windows and Linux/macOS

Extract ModelAxis-Final-Source.zip, open the modelaxis directory, then follow the commands below. No API credentials are included. Docker Desktop must be running with Linux containers.

# ModelAxis quick start and deployment

## Windows: complete local stack (recommended)

Requirements: Docker Desktop running with Linux containers, Python 3.11+, internet for initial downloads, and enough memory/disk for PostgreSQL, Redis, Node/Python images and the models. Keep the project on a local drive. Commands below run in PowerShell from the extracted `modelaxis` directory.

```powershell
python scripts/configure.py
docker compose --profile local-models up -d --build
docker compose exec ollama ollama pull qwen2.5:0.5b
docker compose exec ollama ollama pull smollm2:135m
docker compose exec ollama ollama pull all-minilm
docker compose ps
Invoke-RestMethod http://localhost:8000/health/ready
Start-Process http://localhost:3000
```

`configure.py` generates `.env` secrets and refuses to overwrite an existing configuration. It defaults to the container Ollama URL. To compare both inference models, change `OLLAMA_MODELS=qwen2.5:0.5b,smollm2:135m` in `.env`, then:

```powershell
docker compose up -d api worker
```

Register your own account, open Playground, select a model and send a prompt. Pulling a model alone does not add it to the catalogue. PostgreSQL, Redis and Ollama have private container networking; web/API are bound to loopback. Migrations run before API/worker startup. A scheduler triggers minute-by-minute reservation reconciliation and cache expiration. Persistent volumes retain data and models.

```powershell
docker compose logs --tail 80 api worker scheduler
docker compose stop
docker compose --profile local-models up -d
```

Do not use `down -v` unless you intend to delete the database, Redis state and local models. Back up PostgreSQL and the private encryption/signing keys before upgrades.

## Native development on Windows

This path uses SQLite and inline background tasks; it does **not** demonstrate PostgreSQL/Redis or durable distributed workers.

```powershell
python scripts/configure.py --local
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c backend/requirements.lock -e ".\backend[test]"
Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

In a second terminal from the project root:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Install/run Ollama separately (`ollama serve` if the desktop app is not already serving), then `ollama pull qwen2.5:0.5b` and `ollama pull all-minilm`. Native configuration uses `http://localhost:11434/v1`.

For native PostgreSQL/Redis, set `DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/modelaxis`, `REDIS_URL=redis://localhost:6379/0` and `ENCRYPTION_KEY` in `backend/.env`. PostgreSQL must support pgvector and the migration user must be allowed to create its extension. Run migrations, then launch workers in additional terminals:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m celery -A app.workers.celery worker --pool=solo --loglevel=info
# Separate terminal; exactly one scheduler per deployment:
..\.venv\Scripts\python.exe -m celery -A app.workers.celery beat --loglevel=info
```

Windows Celery solo is for development. Use the Linux containers for the tested worker deployment.

## Linux/macOS

The Docker commands above are identical; use `python3 scripts/configure.py`. Native setup uses `python3 -m venv .venv`, `source .venv/bin/activate`, `pip install -c backend/requirements.lock -e './backend[test]'`, then `cd backend && alembic upgrade head && uvicorn app.main:app --port 8000`. In another shell run `cd frontend && npm ci && npm run dev`. Use Linux Celery workers without `--pool=solo`.

## Routing and reproducible evaluation

The router starts without a trained artifact. It will return 422 until you import observations, train and activate a version. Explicit model selection always remains available.

```powershell
python benchmarks/dataset.py
# Run with the backend environment (httpx/numpy installed), from the project root:
.\.venv\Scripts\python.exe benchmarks/evaluate_suite.py --output local-evidence --session local-session.json
```

`local-session.json` contains an automatically generated local evaluation account password: keep it private and delete it when no longer needed. The evaluator calls **local models only**, samples two variants per task family, rate-paces requests, persists actual responses, imports observations and starts a real training job. It needs two installed/configured local models. Do not interpret HTTP failures as model-quality evidence; inspect the saved status field before reporting results.

The supplied benchmark archive contains a completed 200-response run. Charts require optional `matplotlib`; run `python benchmarks/analyze.py local-evidence`. Cache experiment: `python benchmarks/cache.py --session local-session.json --output local-evidence/cache-results.json` (expects the default qwen model and local API port).

## PostgreSQL/Redis regression and isolated load tests

These commands create dedicated disposable databases. If they already exist, `createdb` reports that fact; do not delete a database containing wanted data.

```powershell
docker compose exec -T database createdb -U modelaxis modelaxis_test
docker compose run --rm --no-deps --user root -v "${PWD}/backend:/app" -v "${PWD}/local-evidence:/evidence" api sh -c 'pip install -c requirements.lock ".[test]" && python tests/infrastructure_runner.py'
docker compose exec -T database createdb -U modelaxis modelaxis_load
docker compose -f compose.yaml -f benchmarks/compose.load.yaml --profile load up -d load-api
.\.venv\Scripts\python.exe benchmarks/load.py --output local-evidence
```

The test runner resets tables only in `modelaxis_test` and flushes Redis database 3. The load fixture uses `modelaxis_load`, Redis database 4 and API port 8002. Never point those names/DB numbers at real data. Load results measure simulated-provider gateway behavior, not model generation. Stop the test services afterward with `docker compose -f compose.yaml -f benchmarks/compose.load.yaml --profile load stop load-api simulator`.

## Monitoring and administration

```powershell
python scripts/monitoring.py
docker compose --profile monitoring up -d api prometheus grafana
docker compose exec api python -m app.admin your-registered-email@example.com
```

Prometheus: http://localhost:9090. Grafana: http://localhost:3002, ModelAxis operations dashboard. Grafana is an anonymous **read-only local viewer** and must not be exposed publicly as configured. Metrics authentication is generated into `.secrets/metrics_token` and the private `.env`; never commit either. Revoke administration with the same CLI plus `--revoke`. Public signup cannot become a platform administrator.

## Optional external services

- BYOK: configure actual model IDs/prices in `MODEL_CATALOGUE_JSON`, then save the provider credential in workspace settings. No model name, price or availability should be assumed current. Custom endpoints require the operator's JSON mapping and hostname allowlist; only public HTTPS/443 is accepted. Ollama is a separate trusted local URL.
- Recovery/invitations: configure SMTP with STARTTLS and sender credentials. The UI reports unavailable delivery rather than pretending to send messages.
- Google: create OAuth credentials, set the exact authorized redirect URI and `GOOGLE_*` settings. For a same-origin HTTPS deployment use `https://YOUR_DOMAIN/backend/api/auth/google/callback`. No live OAuth account was used during verification.
- Stripe: configure a **test** secret key, test price and webhook secret. Forward signed test events to `/api/billing/webhook`. Live keys/events are rejected. Checkout/event history is implemented; a complete customer portal/subscription lifecycle and prepaid credit purchases are not.

## Public deployment (not executed)

Use a Linux host with Docker, a domain/TLS reverse proxy, private PostgreSQL/Redis networking, persistent volumes and tested backups. Route the public domain to web:3000; Next.js proxies `/backend/*` internally to api:8000. Keep database, Redis, metrics and admin ports private. Configure `ENVIRONMENT=production`, `COOKIE_SECURE=true`, an HTTPS `FRONTEND_ORIGIN`, PostgreSQL, Redis, unique encryption/signing keys, SMTP and optional provider secrets. Validate proxy SSE buffering/timeouts and OAuth callbacks before exposing users. Set CPU/memory limits appropriate to your model workload. Rotate secrets and apply image/dependency updates through CI.

The supplied stack is verified locally, not against a cloud host. No external account was published to and no paid resources were provisioned. Run a backup/restore exercise, external security review, email verification/MFA work and longer load tests before treating it as a commercial service.


## Expanded local routing experiment (v3)

Use the bundled frozen `benchmarks/data/prompts-v3.json` and `manifest-v3.json`. They contain 1,000 authored tasks, with a prespecified 260-prompt sample: 100 training, 20 validation, 60 calibration and 80 test prompts. The effective independent family counts are 46/10/20/20, so 80 test prompts must not be described as 80 independent task types.

For the recorded three-model experiment, add `qwen2.5:0.5b,qwen2.5:1.5b,qwen2.5:3b` to `OLLAMA_MODELS` in the private root `.env`, preserving any existing models. Pull the additional models and recreate the API:

```powershell
docker compose exec ollama ollama pull qwen2.5:1.5b
docker compose exec ollama ollama pull qwen2.5:3b
docker compose up -d api worker
.\.venv\Scripts\python.exe benchmarks/collect_v3.py --session local-session.json --output local-evidence-v3
.\.venv\Scripts\python.exe benchmarks/evaluate_v3.py --evidence local-evidence-v3
.\.venv\Scripts\python.exe -m pip install matplotlib
.\.venv\Scripts\python.exe benchmarks/chart_v3.py local-evidence-v3
```

The collector creates a synthetic local account when the session file does not exist, and saves its password privately. Never publish the session file. Calls are restricted to Ollama; downloads need network/disk space but no paid API credentials. The evaluator requires all 780 successful responses and refuses to overwrite a different frozen estimator. Collection is resumable; inspect HTTP failures rather than silently reporting them as successful inference. For an independent future evaluation, create a new family-held-out manifest before looking at outcomes; this release's test set is now a published evaluation set.

The 3B model ran within the recorded 8 GB Docker allocation on CPU. This is not a universal hardware guarantee. Slow machines may take substantially longer; reduce concurrent local workloads. Do not modify a frozen sample after observing test scores.

Stripe subscription state is updated only by signed test-mode events. Configure checkout, customer portal and webhook events `checkout.session.completed`, `customer.subscription.created`, `customer.subscription.updated` and `customer.subscription.deleted` in a Stripe test environment. The portal requires a verified customer from those events. No paid entitlements, refunds or prepaid credit fulfillment are implemented; live keys/events are rejected.


Import recorded observations into the running local workspace and queue background training:

```powershell
.\.venv\Scripts\python.exe benchmarks/import_v3.py --session local-session.json --evidence local-evidence-v3
```

Inspect and activate the ready version in Intelligence Studio, or add `--activate`. Import never lowers the workspace quality threshold. The frozen release evidence is also in `benchmarks/results-v3`; it can be inspected without running paid services. To reproduce calculations into a fresh folder, copy `manifest.json` and `observations.jsonl` there and run `evaluate_v3.py --evidence <folder>`. Floating-point details may vary across platforms; original frozen files remain the reference evidence.
