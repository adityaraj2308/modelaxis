<div align="center">

# ModelAxis

### Every model. One axis.

**A self-hosted AI gateway and routing experimentation platform.**

One Chat Completions endpoint. Workspace-scoped access. Evidence-driven model selection.

![License: MIT](https://img.shields.io/badge/License-MIT-C6F432?style=flat-square&labelColor=101110)
![Docker](https://img.shields.io/badge/Docker-locally%20verified-C6F432?style=flat-square&labelColor=101110&logo=docker&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11-343830?style=flat-square&logo=python&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-TypeScript-343830?style=flat-square&logo=nextdotjs)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-343830?style=flat-square&logo=postgresql&logoColor=white)

[Quick start](#quick-start) · [Architecture](#architecture) · [API example](#developer-api) · [Evaluation](#measured-evidence) · [Screenshots](#product-tour)

<img src="docs/github/assets/playground.png" alt="ModelAxis Playground showing a real Smart follow-up response and routing explanation" width="920" />

*Local Docker demonstration · genuine inference with a synthetic test account*

</div>

## Why ModelAxis?

Integrating several AI providers means managing different credentials, APIs, limits, failure modes and costs. ModelAxis brings those concerns into one developer-facing control plane. It combines a multi-tenant text-chat gateway, a model playground, transactional usage accounting and an environment for measuring and qualifying routing policies before activation.

**Release status:** verified for private local Docker demonstrations. Public production deployment and a general multi-model routing advantage have not been established.

## What it does

| Capability | Implementation |
| --- | --- |
| Unified AI gateway | OpenAI-compatible text-chat and SSE streaming; Ollama live-tested, remote provider adapters contract-tested. |
| Manual and Smart inference | Explicit model IDs, guarded model qualification, workspace constraints and decision explanations. Supported exact tasks can bypass inference. |
| Developer workspace | Model catalogue, streaming comparison, conversation history, scoped API keys, usage analytics and budget controls. |
| Bring your own key (BYOK) | Tenant-scoped encrypted provider credentials; supported cloud providers require configuration and credentials. |
| Transactional accounting | Atomic budget reservations, idempotency, conservative reconciliation of uncertain provider outcomes. |
| Semantic caching | Opt-in public-request reuse with pgvector and tenant/principal/configuration isolation; Smart disables response caching. |
| Intelligence Studio | Dataset import, asynchronous routing training, signed artifacts, controlled activation and rollback. |
| Operator console | MFA-protected administration, model registration and qualification, workspace controls, health and audit events. |
| Operations | Docker Compose, private local HTTPS, PostgreSQL persistence, Redis, Celery, Prometheus and Grafana. |

## Architecture

```mermaid
flowchart TD
    Client["Browser / SDK client"] --> Edge["Caddy · HTTPS"]
    Edge --> Web["Next.js console"]
    Edge --> API["FastAPI gateway"]
    Web -->|"Same-origin /backend"| Edge
    API --> Guard["Identity · tenant · quota"]
    Guard --> Router["Manual / guarded Smart policy"]
    Router --> Ledger["Budget reservation & idempotency"]
    Ledger --> Exact["Supported exact tools"]
    Ledger --> Local["Ollama · local inference"]
    Ledger --> Cloud["Cloud adapters · BYOK"]
    API <--> PG[("PostgreSQL + pgvector")]
    API <--> Redis[("Redis")]
    Redis --> Worker["Celery worker + scheduler"]
    Worker <--> PG
    Worker --> Registry["Signed routing artifacts"]
    Registry --> Router
    API -.-> Metrics["Prometheus / Grafana"]
```

The diagram is a logical overview, not a claim of independent microservices or multi-host scaling. The backend is a modular monolith. PostgreSQL owns durable accounting and tenant state; Redis supports shared limits, circuit state and asynchronous work. The HTTPS profile runs two API processes on a single host.

| Layer | Technology |
| --- | --- |
| Interface | Next.js, React, TypeScript |
| API & inference | Python, FastAPI, Ollama, provider adapters |
| Persistence | PostgreSQL, pgvector, SQLAlchemy, Alembic |
| Background processing | Redis, Celery |
| Routing research | Semantic embeddings, lightweight predictors, calibration and evaluation |
| Infrastructure | Docker Compose, Caddy, Prometheus, Grafana |
| Testing | Pytest, Vitest, Playwright, GitHub Actions workflow |

## How Smart routing works

```mermaid
flowchart LR
    Request["Request + workspace policy"] --> Exact{"Supported exact task?"}
    Exact -->|Yes| Tool["Exact result"]
    Exact -->|No| Eligible["Filter by capability, version, qualification, privacy & budget"]
    Eligible --> Choice{"Eligible candidate?"}
    Choice -->|Yes| Select["Rank under requested preference"]
    Choice -->|No| Refuse["Return an explicit error"]
    Select --> Result["Inference + accounting + rationale"]
```

- **Manual:** call a configured model explicitly.
- **Smart:** at temperature zero, use an exact tool where supported; otherwise select from the qualified registry using capability and workspace checks. Preferences are Balanced, Quality First, Speed First and Cost First (`balanced`, `quality`, `latency`, `cost`).
- **Research:** workspace-trained Auto and earlier experimental policies remain available for controlled evaluation; they are not claims of production quality.

The shipped Smart language policy currently qualifies only the digest-pinned `qwen3:4b-instruct-2507-q4_K_M`. Consequently, all four preferences chose the same real eligible model in the latest local checks. A second eligible model is required for meaningful multi-model choice or Smart failover. The 0.7 grading floor is unchanged; a historical qualification score is not a per-answer guarantee.

## Measured evidence

The latest release records the following results in its acceptance report. These are local verification results, not CI badges, service-level guarantees or live production metrics.

| Check | Latest recorded result |
| --- | --- |
| Backend tests | 115 on PostgreSQL; 115 on SQLite (same suite) |
| Frontend tests | 8 passing; typecheck and production build passed |
| Simulated-provider workload | 240/240 successful requests across three concurrency phases |
| Inference | Genuine local Ollama responses and streamed follow-ups |
| Recovery | Isolated database restoration and controlled service interruption checks |
| Security | No reported advisories in the performed npm and pinned Python dependency checks |

### Routing study — 60 held-out short language requests

| Policy | Correct | Accuracy | Mean latency |
| --- | ---: | ---: | ---: |
| Fixed Qwen2.5 1.5B | 45/60 | 75% | — |
| Experimental Speed First | 51/60 | 85% | 1,110 ms |
| **Retained Qwen3 4B policy** | **57/60** | **95%** | **1,536 ms** |
| Diagnostic oracle (hindsight only) | 59/60 | 98.3% | — |

The retained policy answered all 60 prompts with five percent observed violations. The faster challenger reduced mean latency by about 28% but lost ten percentage points of accuracy and was rejected. The benchmark is small and classification-heavy; its results do not establish open-ended generalization or multi-model superiority. A later integration repeat reused the same prompts and is not independent evidence.

[Evaluation notes and limitations](docs/github/evaluation.md) · [Research history](docs/Research.md)

## Product tour

<table>
<tr>
<td width="50%"><img src="docs/github/assets/landing.png" alt="ModelAxis dark landing page" width="100%"/><br/><b>Product landing</b> · original interface design (earlier capture)</td>
<td width="50%"><img src="docs/github/assets/marketplace-light.png" alt="Model marketplace in light theme" width="100%"/><br/><b>Model marketplace</b> · light theme</td>
</tr>
<tr>
<td width="50%"><img src="docs/github/assets/studio.png" alt="Intelligence Studio dataset import" width="100%"/><br/><b>Intelligence Studio</b> · dataset-driven experiments</td>
<td width="50%"><img src="docs/github/assets/qualification.png" alt="Operator console displaying model qualification" width="100%"/><br/><b>Operator console</b> · qualification and administration</td>
</tr>
</table>

Screenshots are from the actual application release materials, not mockups. Account and usage figures shown in the current lab captures are synthetic test data, not customer adoption statistics.

## Quick start

**Requirements:** Docker Desktop (Linux containers), recent Docker Compose with `!reset` / `!override` support, Python 3.11, sufficient RAM and disk space for model weights. No paid API credentials are needed for the local demo.

From a fresh repository checkout, in Windows PowerShell:

```powershell
python scripts/configure.py --https
python scripts/monitoring.py

function mx {
  docker --context desktop-linux compose -p mxdemo --profile local-models --profile monitoring --profile edge -f compose.yaml -f compose.https.yaml @args
}

mx config --quiet
mx up -d --build --wait --wait-timeout 300
mx ps -a
mx exec -T ollama ollama pull qwen3:4b-instruct-2507-q4_K_M
mx cp edge:/data/caddy/pki/authorities/local/root.crt ../modelaxis-root.crt
```

Use a fresh project name and unused ports; never attach newly generated secrets to existing volumes. Check the local CA through the trusted Docker project and trust it only for this demo. Open **`https://localhost:20443`**, register a workspace and try the exact model explicitly before Smart. The pinned model digest must match the approved registry for Smart language inference.

[Full local setup, certificate and operator instructions](docs/github/quick-start.md)

Stop the demo without deleting persistent data using `mx stop`. Do not commit `.env`, `.secrets` or generated certificates/keys.

## Developer API

The gateway exposes a documented subset of OpenAI Chat Completions. Create an inference API key in your workspace, then provide it via the `MODELAXIS_API_KEY` environment variable. Install the optional Python SDK and `httpx`.

```python
import os
import ssl
import uuid
import httpx
from openai import OpenAI

# Use the verified local Caddy CA exported during setup.
tls = ssl.create_default_context(cafile="../modelaxis-root.crt")
with OpenAI(
    base_url="https://localhost:20443/v1",
    api_key=os.environ["MODELAXIS_API_KEY"],
    http_client=httpx.Client(verify=tls),
) as client:
    response = client.chat.completions.create(
        model="ollama/qwen3:4b-instruct-2507-q4_K_M",
        messages=[{"role": "user", "content": "Explain HTTP caching."}],
        temperature=0,
        max_tokens=128,
        extra_headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    print(response.choices[0].message.content)
```

For qualified automatic selection, change `model` to `"smart"` and keep temperature zero. Use the same idempotency key when retrying the **same** non-streaming request, not for unrelated prompts. Never disable TLS verification. See [API details](docs/api.md) for streaming, error semantics and workspace policies (older examples use the HTTP development profile).

## Repository layout

```text
modelaxis/
├── frontend/             # Next.js console and browser checks
├── backend/              # Gateway, database, auth, workers and tests
├── routing_lab/          # Offline routing experiments
├── benchmarks/           # Evaluation scripts and historical studies
├── scripts/              # Configuration and operational helpers
├── docs/                 # Technical documentation and screenshots
├── .github/workflows/    # Automated verification workflow
├── compose.yaml          # Base deployment
├── compose.https.yaml    # Private local HTTPS overlay
├── compose.cloud.yaml    # Cloud-only configuration
└── SECURITY.md
```

## Development checks

Use Python 3.11 and Node.js 24; execute from a clean checkout with an isolated environment.

```powershell
python -m venv .venv
. .\.venv\Scripts\Activate.ps1
python -m pip install -c backend/requirements.lock -e "backend[test]"
Push-Location backend
python -m pytest -q
Pop-Location
Push-Location frontend
npm.cmd ci
npm.cmd run typecheck
npm.cmd test
npm.cmd run build
Pop-Location
```

The GitHub Actions workflow is included but this README does not assert a successful hosted CI run. PostgreSQL tests require a disposable test database; never run them against live data.

## Security and current limits

ModelAxis uses server-side RBAC, encrypted provider credentials, scoped and revocable keys, operator MFA, signed routing artifacts and transactional accounting. These controls have been exercised locally; they are not an independent security certification. Cloud inference, full billing, long-duration scalability, off-host recovery and public production security are not verified. Tool calling, multimodal and a full OpenAI API replacement are outside the current API scope.

- [Security policy](SECURITY.md) (historical statements require reconciliation with the latest release)
- [Contribution guide](CONTRIBUTING.md)
- [Current evaluation](docs/github/evaluation.md)

Do not expose the local stack or operator interface directly to the public internet. Keep the full release archive, private logs and raw operational evidence outside the public repository.

## License & attribution

[MIT](LICENSE). AI-assisted development is acknowledged. Third-party models, datasets and research retain their own licenses; see the research documentation before redistributing them. The ModelAxis name has not been cleared for commercial trademark use.

<div align="center"><b>Every model. One axis.</b></div>
