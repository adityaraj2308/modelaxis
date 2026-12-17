# API quickstart

Interactive OpenAPI: `http://localhost:8000/docs`; machine-readable schema: `/openapi.json`. Create a workspace API key in the console. API keys authorize inference only; use a logged-in session for management. Store the key in `MODELAXIS_API_KEY`, never source code.

```python
import os
from openai import OpenAI
client = OpenAI(base_url="http://localhost:8000/v1", api_key=os.environ["MODELAXIS_API_KEY"])
answer = client.chat.completions.create(
    model="ollama/qwen2.5:0.5b",
    messages=[{"role": "user", "content": "Explain HTTP caching."}],
    max_tokens=128,
    extra_headers={"Idempotency-Key": "unique-request-identifier"},
)
print(answer.choices[0].message.content)
```

Install the optional official SDK with `pip install openai`. A small dependency-free Python client and a TypeScript fetch client are also in `sdk/`; they provide non-streaming completion helpers.

## Streaming

```python
for chunk in client.chat.completions.create(
    model="ollama/qwen2.5:0.5b",
    messages=[{"role": "user", "content": "Explain server-sent events."}],
    stream=True,
):
    if chunk.choices:
        print(chunk.choices[0].delta.content or "", end="")
```

Successful streams terminate with `[DONE]`. An interrupted stream returns an SSE error and does not claim completion. Cancellation releases/settles the reservation conservatively. Do not retry a partially received answer automatically.

## Routing, caching and configuration

Import measured rows in Intelligence Studio, train in Adaptive routing, then activate a version. Use `model="auto"` and `extra_body={"minimum_quality": 0.7}`. No trained version or no eligible candidate returns 422. Tenant privacy/cost/latency/reliability preferences apply. `POST /api/workspaces/{id}/routing/preview` explains a decision without inference. `POST /api/workspaces/{id}/routing/{version}/activate` also rolls back to a previous ready version.

Exact cache: `extra_body={"cache": True}`, `temperature=0`. Semantic cache: `extra_body={"semantic_cache": True, "privacy": "public", "similarity_threshold": 0.97}`, `temperature=0`. The embedding model must be installed. Private is the default. Idempotency requests bypass both caches. Cache hits have zero additional provider cost; local hardware costs are not accounted for.

Explicit fallback uses `extra_body={"fallback_models": ["ollama/smollm2:135m"]}` after installing/configuring that model. Auto requests prohibit manual fallbacks. Cloud credentials are stored through the settings UI and never returned. Operator `MODEL_CATALOGUE_JSON` declares model IDs, capabilities, optional context limits and explicit prices; values are not automatically synchronized to provider catalogues. Only text-chat and streaming are implemented.

## Errors

| Status | Meaning |
|---|---|
| 400/422 | Invalid request, missing credentials, or routing abstention |
| 401/403 | Authentication or workspace/role authorization failure |
| 402 | Workspace budget reservation would exceed cap |
| 404 | Unknown model/resource in this deployment |
| 409 | Idempotency conflict, pending or uncertain request |
| 413 | Request body/message limit exceeded |
| 429 | Workspace/authentication rate limit |
| 502/503 | Provider/queue/service failure; uncertain spend may be recorded |

Errors use FastAPI `detail`; SSE errors use `error.message`. `X-Correlation-ID` identifies HTTP processing; gateway responses include a durable request ID. This is a documented Chat Completions subset, not every OpenAI API behavior.

Provider protocol references checked during implementation: [Gemini compatibility](https://ai.google.dev/gemini-api/docs/openai), [Groq compatibility](https://console.groq.com/docs/openai), [DeepSeek API](https://api-docs.deepseek.com/), [Anthropic Messages](https://docs.anthropic.com/en/api/messages). Live cloud calls still require explicit credential/configuration validation.


## Calibrated datasets and workspace administration

Observation rows accept optional `partition` with exactly `train`, `validation`, `calibration` or `test`. If any row declares a partition, all rows must declare valid partitions and all four must be populated; families/normalized duplicates cannot cross partitions. Each row otherwise supplies `prompt`, `model`, `quality` in [0,1], nonnegative `cost_micros` and `latency_ms`, and optional `category`/`group_id`. Only prompt text determines inference features. Use `benchmarks/import_v3.py` for recorded JSONL evidence; dataset upload returns an ID, and `/datasets/{id}/train` queues a version. Unpartitioned legacy datasets retain schema-1 training.

`PATCH /api/workspaces/{id}/team/{user_id}` accepts `{"role":"member"}` or `{"role":"admin"}`. Only the workspace owner can change roles; this endpoint cannot transfer ownership. Backend checks are mandatory even when UI controls are hidden.

`GET /api/workspaces/{id}/billing` includes the verified subscription state. `POST /billing/checkout` and `POST /billing/portal` under that workspace require an administrator and Stripe test configuration. The portal uses a customer ID from signed webhook processing, never a caller-supplied customer. Unconfigured services return 503, missing verified customer returns 409, and cross-tenant access returns 403. These workflows do not implement paid credit fulfillment.
