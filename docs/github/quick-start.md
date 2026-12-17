# Current local Docker quick start

This guide reflects the Ultimate Verified Release and its private HTTPS overlay. Run from a fresh `modelaxis/` checkout in Windows PowerShell. Use Python 3.11, Docker Desktop with Linux containers and recent Compose. Keep ports 20443, 20590 and 20502 free. If an existing installation is running, manage it from its original directory using its original configuration instead of generating new secrets. A different Compose project alone does not resolve port conflicts.

```powershell
python scripts/configure.py --https
python scripts/monitoring.py
function mx {
  docker --context desktop-linux compose -p mxdemo --profile local-models --profile monitoring --profile edge -f compose.yaml -f compose.https.yaml @args
  if ($LASTEXITCODE) { throw "Compose failed" }
}
mx config --quiet
mx up -d --build --wait --wait-timeout 300
mx ps -a
mx exec -T api alembic current
mx cp edge:/data/caddy/pki/authorities/local/root.crt ../modelaxis-root.crt
mx exec -T ollama ollama pull qwen3:4b-instruct-2507-q4_K_M
```

Verify the exported public CA certificate came from this trusted isolated Caddy container. Trust it in an isolated browser profile and use `https://localhost:20443`; do not turn off certificate verification. Prometheus and Grafana are bound to loopback ports 20590 and 20502 respectively. Register and create a workspace. Try the explicit Qwen3 model, then `smart` at temperature zero. A supported exact calculation can work without a language model. The approved digest must match `backend/app/approved.json`; never qualify a changed model using historical performance. Keep `QUALITY_VERSION` empty for the shipped default. `LOCAL_QUALIFICATION` concerns the legacy Local Smart mode, not current Smart.

To enable additional manual models or semantic caching, pull the appropriate models from the release catalogue. For example, `mx exec -T ollama ollama pull qwen2.5:1.5b` and `mx exec -T ollama ollama pull all-minilm`. Installing weights does not qualify a model for Smart. Local inference uses host resources; first downloads need bandwidth and disk space.

## Operator enrollment

Register a dedicated owner account and verify its identity out of band. In a protected interactive terminal:

```powershell
mx exec api python -m app.admin OWNER_EMAIL --enroll
```

Replace `OWNER_EMAIL` with the registered account. Supply a unique cryptographically generated 32-character Base32 secret shared only with the authenticator. Never place the secret in the command line, logs or repository. Sign in again, visit `/operator` and verify with a current authenticator code. Use `--revoke` in place of `--enroll` to remove access.

## Stop and restart

```powershell
mx stop
mx up -d --wait --wait-timeout 300
```

Preserve configuration, secrets and volumes. Removing volumes can delete data and model weights. Keep the application private; the local TLS certificate and configuration are not a public deployment recipe. The complete release contains a more detailed Linux deployment guide, security runbook, verification commands and backup instructions. Do not publish these without reviewing them for private information.
