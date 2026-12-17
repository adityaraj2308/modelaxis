# Linux staging and deployment boundary

The release was exercised in Linux containers under Docker Desktop. Independent Linux hardware, public DNS, ACME, remote backups and external identity or payment providers remain unverified. Keep the service private. These steps reproduce the tested internal HTTPS boundary. Require an authenticated access layer, reviewed firewall and managed secrets before exposing a real installation.

## Fresh isolated installation

Use a maintained Linux host, current Docker Engine and Compose supporting !override and !reset, unzip and Python 3.11. Verify the archive hashes and unpack only ModelAxis-Final-Source.zip. Never reuse a project name with newly generated secrets. Use local Docker access only from trusted operators.

~~~bash
cd modelaxis
umask 077
python3 scripts/configure.py --https
python3 scripts/monitoring.py
chmod 600 .env
mx() { docker compose -p mxdef16 --profile edge --profile local-models --profile monitoring -f compose.yaml -f compose.https.yaml "$@"; }
mx config --quiet
mx up -d --build --wait --wait-timeout 300
mx ps -a
mx exec -T api alembic current
for model in qwen2.5:1.5b qwen2.5:3b qwen3:4b-instruct-2507-q4_K_M gemma3:1b llama3.2:3b all-minilm qwen2.5:0.5b; do
  mx exec -T ollama ollama pull "$model"
done
mx exec -T ollama ollama list
mx exec -T api python - < scripts/warm_local.py
mx cp edge:/data/caddy/pki/authorities/local/root.crt ../root.crt
python3 -m venv ../env
. ../env/bin/activate
python -m pip install -c backend/requirements.lock -e 'backend[test]'
python scripts/probe.py
~~~

Check the actual model IDs against runs/deployed-version.log. Initial startup requires migration 0007, a successful restricted role login and healthy Redis, database and API. Worker, scheduler and web use the private network. Caddy maps only localhost port 20443. Verify the exported public certificate from the same host and use a private browser profile. Tunnel the same localhost port to a trusted workstation if necessary. Never copy the CA private key. Grafana is on 20502 and Prometheus on 20590 over loopback. Keep .secrets/metrics_token readable to the container process using a narrowly scoped ACL if Linux bind permissions block scraping. Do not weaken the host directory permissions. The repository root Caddyfile is an alternate host proxy example and is not used by this profile.

Use Quick Start for qualification, local activation and operator enrollment. Smart uses backend/app/approved.json, pinned by app/guarded.py. Leave QUALITY_VERSION empty. The pairwise selector is for historical comparisons. No pickle or external inference token is required. Workspace Auto requires an imported dataset and signed artifact. Train with Intelligence Studio, inspect results, activate only within the owning workspace, and retain previous versions for rollback. Unqualified Smart language requests are refused. Do not enable Smart on an untested model pool.

## Cloud-only configuration

Use a fresh folder and distinct project. Generate .env using python3 scripts/configure.py --https --cloud-only, then run python3 scripts/monitoring.py. Set OPENAI_MODELS to approved model ID and explicit input/output prices in micro-USD per token. For the credential-free smoke test use only fixture-only:1:2, which is a synthetic catalogue identifier. Do not attach credentials to it.

~~~bash
cloud() { docker compose -p mxcloud16 --profile edge -f compose.yaml -f compose.https.yaml -f compose.cloud.yaml "$@"; }
cloud up -d --build --wait --wait-timeout 300
cloud cp edge:/data/caddy/pki/authorities/local/root.crt ../cloud.crt
python scripts/cloud_probe.py
~~~

Cloud-only listens on https://localhost:19444. The test covers the model list, registration and missing-key rejection. For real use remove the synthetic entry and restart with valid pricing. Store BYOK credentials through workspace settings only. A real request may incur charges. Never enable managed credits on the strength of this check.

## Operations

Inspect mx logs --tail 50 migrate api worker scheduler for readiness, then validate scraping and API-key revocation. Check model residency and available RAM if model loading stalls. Two worker processes are configured for Uvicorn. The model service is limited to 12 CPU cores and 5 GiB with two loaded models at 2048 context. Resource settings must be retested on the target host. A separate private proxy configuration, reviewed origin and certificate issuance are required for a public hostname.

Before each change record image digests and volume names, drain writers and follow the backup procedure in the runbook. Validate the snapshot against separate infrastructure, apply migrations, verify role permissions and run the probes before reopening admission. Use a matching application and database snapshot for rollback. Keep the same project, configuration, encryption keys and signed artifacts. Avoid recreating persistent storage during troubleshooting. For credential errors first check whether configuration was inadvertently regenerated. For 503 check Redis and for 502 check provider status and workspace access. Do not replay unknown provider outcomes blindly.
