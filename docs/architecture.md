# Architecture and routing

## Request lifecycle

Browser → Next.js same-origin proxy → FastAPI authentication → workspace authorization/rate limit → model selection → cache eligibility → atomic reservation/idempotency → provider adapter → usage settlement → request metadata/audit. Streaming sends OpenAI-style SSE; a second model is never spliced into a partial answer. Prompts are not included in request logs. Saved conversations and evaluation datasets are explicit content storage.

FastAPI is a modular monolith. PostgreSQL is the durable source of truth; Redis holds rate counters, circuit state and Celery messages. Celery trains routing versions; a single scheduler enqueues periodic reconciliation/cache expiry. SQLAlchemy sessions are request/task scoped with connection pre-ping. Network calls are asynchronous; SQLAlchemy is synchronous, so high concurrency still requires profiling and worker/pool sizing.

## Offline model training: compatibility path

Each observation is `(prompt, model, quality, cost_micros, latency_ms, category, group_id)`. Quality must come from a documented rubric. Numeric/literal normalization, supplied task-family grouping and ≥0.9 token-set Jaccard similarity join near-duplicate groups. Stable seed-42 hashes split connected groups roughly 60/20/20. Group sizes cause unequal row proportions. No group crosses partitions; preprocessing has no learned vocabulary.

Features are 128 nonnegative word/bigram hashing dimensions, seven deterministic task-category indicators and one bounded length/newline/numeric complexity feature: 136 dimensions. The category/complexity estimates are heuristics, not separately trained classifiers. Hashing is compact but collisions and weak semantic generalization are trade-offs.

For each candidate model, multi-output Ridge regression predicts quality, `log(1+cost)` and `log(1+latency)`. Regularization α ∈ {0.1, 1, 10} is selected by validation quality MAE. The validation 90th percentile of positive quality overprediction defines a conservative residual margin. This is an empirical heuristic, **not a calibrated statistical guarantee**. Test outcomes are reserved for reporting.

`q_lower(m,x) = clip(q_hat(m,x) − residual_margin(m), 0, 1)`

Eligible models have credentials, a closed circuit, acceptable privacy/reliability, `q_lower ≥ quality_floor`, and predicted cost/latency within tenant limits. Among eligible models:

`argmin_m w_c c_hat_m/max(1,max c_hat) + w_l l_hat_m/max(1,max l_hat) + w_r (1−reliability_m)`

Reliability uses the latest 500 non-cache request logs with a Beta(19,1) prior: `(successes+19)/(observations+20)`. This prior is explicitly an assumption. Catalogue configuration/probes do not guarantee inference availability. No eligible model produces an explainable 422 abstention; cold start requires training or explicit selection. Explicit fallback does not apply to automatic routing because quality constraints have not been validated for fallback models.

## Calibrated quality model (schema 2)

Datasets with an explicit `partition` use four partitions: training, validation, calibration and test. Family identifiers, normalized prompts and token-set similarity >=0.95 reject cross-partition contamination. Duplicate rows and near-identical templates collapse before estimating effective quality support. Schema-1 datasets/artifacts remain usable. The new path does not silently change the tenant's 0.7 default floor.

Ten deterministic task types are inferred from prompt text (never the supplied evaluation label). Training computes model-specific, family-averaged rubric scores for each type. For a bucket with independent family scores s_1...s_n and model-wide training mean mu:

`a = 0.5 + lambda*mu + sum(s_i)`

`b = 0.5 + lambda*(1-mu) + n - sum(s_i)`

`q_hat = a/(a+b); q_lower = BetaQuantile(0.10, a, b)`

Validation MSE selects shrinkage lambda from {2,5,10}. Separate calibration families estimate systematic positive overprediction bias; that amount is subtracted from both estimates. These are approximate Bayesian bounds on **task-mean rubric quality**, using fractional scores and an empirical prior. They are not calibrated per-answer guarantees, nor distribution-free 90% coverage claims. Category shift, weak task classification and few independent families remain substantial limitations. Unknown task types use a global estimate. Fewer than five independent training families prevents training.

Cost and latency retain the 136-dimensional word-hash/category/complexity features and separate log-target Ridge regression; validation cost/latency error selects alpha from {1,10}. Complexity is therefore represented in resource predictions, while the deliberately coarse quality head trades lexical resolution for support that can be inspected. Inference only extracts features, evaluates saved coefficients and looks up saved quality buckets. It never trains or estimates parameters online.

Selection uses the same privacy, availability, reliability, budget and latency constraints and normalized weighted objective described above. The lower bound must meet the configured floor; no qualifying candidate means abstention. The API explanation explicitly distinguishes expected task quality from guaranteed answer correctness. Artifacts remain signed, finite, bounded JSON with a checked feature version.

The v3 experiment freezes the dataset and estimators before opening test quality. It compares all five existing baselines plus adaptive routing, and a residual-margin ablation using the same candidate models and four partitions. Baselines select unconditionally; only adaptive applies the quality floor. Local provider fees are zero, so cheapest-first has deterministic ties and cost-savings conclusions are unsupported. See the benchmark evidence for coverage, conditional quality, violation rate, prediction errors, latency and oracle feasibility.

## Artifact lifecycle

Training runs outside request inference. Artifacts contain plain JSON coefficients/intercepts, feature/schema version, dataset hash, split sizes, validation metadata and measured test comparisons. HMAC authenticates the payload; shape, finiteness and bounds are validated before use. No pickle/joblib or executable model deserialization is accepted. Rotation of the signing key requires retraining/resigning trusted artifacts. Activation and rollback are tenant-scoped administrator actions. Each decision records its artifact version.

The online path performs feature extraction and matrix multiplication; it never calls `fit`. Feedback is admin-approved metadata linked to requests. Because prompts are not logged, retraining requires explicit dataset curation/import; automatic feedback-to-training ingestion is intentionally absent.

## Budget and failure semantics

A transaction inserts a unique `(workspace, idempotency_key)` reservation and conditionally increments reserved funds only if the workspace cap permits it. Keys bind to principal and request hash. Completed non-streaming requests replay the saved response; pending/uncertain/conflicting requests return 409. Idempotency disables cache lookup to preserve request binding. Streaming responses are not replayable.

Admission estimates input tokens conservatively from UTF-8 bytes plus message overhead, then reserves output maximums using configured rates. Successful provider usage settles the ledger exactly once. Unknown usage is marked estimated. Ambiguous non-streaming timeouts are conservatively charged and do not fail over. Expired reservations become uncertain and transfer their upper bound to spent funds: crash recovery does not assume an unobserved provider request was free. Operator invoice reconciliation remains necessary. These amounts are budget accounting, not payment collection.

## Semantic cache

Local Ollama `all-minilm` creates normalized 384-dimensional vectors. PostgreSQL performs exact cosine-distance ordering after tenant/principal/model/config/TTL filtering; a composite scope index avoids scanning unrelated tenants. This implementation deliberately does not add an approximate global HNSW index that could complicate filtered recall. Large per-tenant caches require further performance testing.

Only explicitly public, single-user-message, deterministic, non-streaming requests qualify. Numbers, quoted literals, named entities, private/current/negative terms and code-like input bypass reuse. Cosine similarity (default 0.97, minimum 0.95) alone is insufficient: the ordered content-bearing token sequence must also match. Ten-minute expiry and workspace/provider-change invalidation apply. This trades hit rate for correctness; no semantic-equivalence guarantee is claimed. Content is stored for opted-in public prompts and should be covered by operator retention policy.

## Security and operations

Argon2 passwords; hashed opaque session/API tokens; HttpOnly SameSite cookies; Origin validation for cookie-authenticated mutations; backend RBAC; encrypted BYOK secrets; bounded bodies; parameterized SQL; Markdown without raw HTML; and scoped metadata queries form the baseline. Custom providers are configured only by the operator. HTTPS/443 allowlisting, rejection of non-public DNS answers, IP pinning with original TLS SNI, and disabled redirects/proxy environment prevent user-controlled internal network access. Ollama is a separate trusted operator URL.

Prometheus exposes route/status request counts, latency histograms, token/cost/cache ledger totals, reservations and training states behind a metrics token. Grafana provisions real queries. Structured correlation logs omit payloads and credentials. Histograms are process-local; the supplied deployment uses one API process. Multi-process metrics aggregation and OpenTelemetry tracing are not implemented.
