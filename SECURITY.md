# Security

Do not post credentials, private prompts, logs containing personal data, or exploitable details in public issues. Use the repository owner's private security reporting channel once a GitHub repository is created. No security contact address is invented here.

## Enforced controls

- Server-side tenant membership and role checks, inference-only API keys, scoped datasets/artifacts/cache/conversations, and operator-only platform-admin grants.
- Argon2 passwords, hashed revocable opaque tokens, HttpOnly SameSite cookies, mutation Origin validation, encrypted provider credentials and request-size/rate limits.
- Parameterized SQLAlchemy queries; Markdown renders without raw HTML or unsafe link schemes. Secrets and prompt bodies are omitted from structured request logs.
- Operator-controlled custom provider mapping: HTTPS/443 and hostname allowlist, reject all private/link-local/loopback DNS answers, pin the validated public IP while preserving TLS SNI, and disable redirects/environment proxies. Ollama's internal URL is trusted deployment configuration, never tenant input.
- HMAC-signed JSON routing artifacts with bounded finite arrays; no executable pickle loading. Explicit version activation and tenant scoping.
- Atomic reservation/idempotency constraints; uncertain provider outcomes do not trigger blind retries. Crash reconciliation conservatively accounts for reserved spend.
- Opt-in public semantic caching with principal/configuration isolation, ordered content matching and expiry; vectors alone do not authorize sharing.
- Stripe rejects live keys/events; webhook signatures and replay deduplication are verified. Google uses PKCE, state, nonce and verified identity claims. Email actions use hashed expiring one-use tokens.

## Deployment responsibilities and remaining limitations

Use HTTPS, `COOKIE_SECURE=true`, private database/Redis/metrics networking and unique encryption/signing keys. Store keys separately from database backups; losing encryption keys loses access to BYOK credentials. Test restoration before production. Run only one scheduler. Restrict outbound traffic further at the infrastructure layer if custom providers are enabled.

Recovery/OAuth/Stripe are contract-tested but not verified with real accounts. There is no MFA, email verification, organization SSO/SCIM, account-deletion/retention workflow, external penetration test or comprehensive abuse defense. Workspace budgets are internal accounting and not a guarantee of a provider's invoice. Semantic reuse is intentionally narrow and cannot prove answer equivalence. Redis failure rejects protected operations rather than bypassing limits.

The included Grafana viewer is read-only and loopback-bound; do not expose it publicly as configured. Prometheus is token protected at the API. The code has a single-process metrics design. Dependency and secret scan results are dated evidence, not a guarantee that future vulnerabilities do not exist.

Before publishing, exclude `.env`, `.secrets`, generated session JSON, databases, caches, node_modules and private evidence. The release packaging checks the actual local generated secrets and runs Gitleaks on the staged source. MIT licensing does not resolve the ModelAxis trademark conflict.
