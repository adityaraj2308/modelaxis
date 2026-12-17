# ModelAxis | Every model. One axis.

## Request ownership and accounting

A local Caddy authority serves one HTTPS origin. Browser requests use the same origin via /backend. Direct API clients use /v1. Both enter the same FastAPI application. PostgreSQL is the durable state store. API keys grant inference scopes and the gateway derives a workspace from authenticated identity. Redis supports shared rate limits, circuit state and Celery. Tenant budget and idempotency state must survive process boundaries.

~~~text
Browser or bearer client
      -> Caddy -> two API processes -> identity, membership, shared limits
      -> workspace policy, model and provider controls
      -> idempotency and admission -> provider or exact result
      -> settlement and request log -> stream completion or HTTP result
~~~

Smart evaluates version-pinned task evidence before admission. The server reads approved.json once, checks the live Ollama tag manifest, applies streaming, context, workspace limits, local-only preferences, credential and circuit checks and then ranks qualified candidates. Neither the pairwise nor semantic challenger is active. Manual inference and workspace Auto remain separate. See ModelAxis-Decision-Study.md.

The exact path parses a bounded single user message. It has no language model usage. Smart permits pre-output recovery only if another eligible qualified model exists. With one approved candidate it returns an error instead of downgrading. No response substitution after streaming begins. Unknown external outcomes remain a reconciliation concern. Model qualification is maintained by the operator. The gate does not requalify a changed model digest automatically.

## Control plane

The operator console has separate role and authenticator controls. CLI provisioning, encrypted factor state, session invalidation and reauthentication for mutations are intentional. Provider and model blocks modify the allowed catalogue. Migration 0007 adds immutable model registration. The public catalogue includes only eligible enabled records. No user-provided URL can be entered through this form. BYOK secrets stay in tenant storage. Registration and activation are separate audited changes. Users and workspaces use ordered pages of 25. Jobs, events and billing panels still show bounded recent windows.

Workspace users own their datasets and routing artifacts. Workers train asynchronously. Store artifacts and signing keys separately and verify prior to activation. Operator visibility does not imply permission to train on tenant prompts. A security incident should restrict the workspace and revoke exposed credentials before recovery. UI suspension cannot retroactively interrupt all in-flight work.

## Failure domains

One engine hosts all services. Container health and persistence are useful for process failures, not correlated host failures. PostgreSQL owns the ledger. The runtime role cannot alter the schema, migration revision or existing operator events. Multiple application services still share a business-data role. Redis outage denies rate-limited operations. A single beat instance enqueues maintenance. Retrying uncertain generation can duplicate external consumption. The isolated restore test validated selected counts, not full failover or off-site continuity. No public deployment was attempted.

## Optional quality policy

See ModelAxis-Research.md for the offline qualification boundary. An operator-pinned policy adds one local embedding request before ranking. The Qualification panel reports policy state. No signed semantic policy ships. The default deterministic policy has its own image-pinned approval data. Never mount the research directory as production data.
