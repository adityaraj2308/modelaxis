# ModelAxis verification report

Evidence date: 10 December 2026. This release updates the existing project and preserves the original 71 backend tests.

## Acceptance result

**The critical 0.7 routing-coverage objective remains unresolved.** The new, frozen experiment produced 780 genuine local responses, but adaptive routing abstained on all 80 held-out prompts at 0.7. The default policy was not lowered. Explicit inference, streaming, offline training, artifact activation and strict abstention work. This is a substantial, runnable portfolio project, not a verified 9.5+/10 production service. No routing superiority or cost-savings claim is supported.

## Implemented changes and fixes

- Added schema-2 task-family quality estimates, validation-selected shrinkage and a separate calibration partition. Repeated rows/near-duplicate templates do not inflate quality support. Signed schema-1 artifacts and legacy imports remain supported.
- Kept training in background workers; inference only uses trained values. Added feature-version rejection, partition contamination checks and tests proving test labels do not affect fitted artifacts.
- Expanded the authored dataset from 500 to 1,000 prompts and evaluated a prespecified 260-prompt sample on Qwen 0.5B, 1.5B and 3B models. All 780 requests returned HTTP 200. Test data was excluded from fitting and estimator selection; code hashes were frozen before test analysis.
- Added persistent Stripe test subscription state, stale-event ordering, first-insert serialization and a workspace-bound customer portal. Live keys/events remain rejected. No real Stripe account was configured.
- Added owner-only member-role changes with audit events and cross-tenant/owner-role regression checks.
- Preserved Carbon Black/Electric Lime styling; added calibration counts and honest task-mean uncertainty wording. Screenshot review found vertical centering of short console pages and stale preview notices; fixed both without redesigning pages.
- Recovered a damaged local Redis AOF tail only after backing up its volume. The private backup is excluded from deliverables. This was local environment repair, not evidence of comprehensive disaster-recovery readiness.

## Root cause of abstention

The previous evaluation had only 22 held-out prompts. Even an oracle choosing the best observed candidate could satisfy 0.7 on just 3/22 (13.6%). Its split had no training classification or summarization examples, and several categories were absent from validation. The old per-model residual margin further depressed already-low predictions.

The new experiment fixes category representation and separates training/validation/calibration/test. It also distinguishes uncertainty about a task-type mean from the variability of individual answers. Nevertheless, each quality bucket has few independent families (classification collapses to one normalized training family). The strongest 3B model's best lower bound is approximately 0.578, below 0.7. No eligible candidate is therefore the correct result for these fitted bounds.

Inspecting training failures found real arithmetic/code-output mistakes and formatting failures: extraction answers include unwanted prose and JSON answers sometimes include Markdown fences despite JSON-only instructions. Strict format failures were not silently regraded into successes. The larger models improve available answer quality, but do not establish reliable task-level quality across the chosen workload.

## Dataset and frozen experiment

1,000 authored prompts; 100 declared families; ten task categories. Selected sample: 100 training, 20 validation, 60 calibration and 80 test prompts, each evaluated on all three candidates. Effective independent family counts after deduplication: 46/10/20/20. The test set contains only 20 independent families, not 80 independent task types. Sampling was fixed before inference to bound CPU cost while covering every category.

Model settings: temperature 0, maximum 128 output tokens, local Ollama. Docker allocation: 18 logical CPUs and 8,025,456,640 bytes RAM; observed model runners used CPU. Dataset SHA-256: `8d7eeb4a632873c7b106e7b81fbc8679eb93015612b12f4f0f2c513038c4e10c`. The separately recorded estimator/code-freeze hashes are in `pretest-code-freeze.json` and `frozen-estimators.json`. Model digests and exact software/environment details are in the benchmark archive.

The published test set is now open evidence and must not be reused as an untouched tuning target. Future algorithm selection needs a new independent holdout. Development/build activity shared this machine during collection, so timings are observational and not controlled hardware comparisons. All local provider fees were zero; electricity, hardware and opportunity cost were not measured. Actual paid API spend: $0.

## Held-out results at the unchanged 0.7 floor

| Strategy | Coverage | Mean score | Violation rate / answered | Mean latency ms | P95 ms | Decision ms |
|---|---:|---:|---:|---:|---:|---:|
| adaptive | 0% | — | — | — | — | 0.445 |
| random | 100% | 0.447 | 0.550 | 1455.213 | 7566.339 | 0.403 |
| cheap | 100% | 0.302 | 0.688 | 675.131 | 2077.981 | 0.706 |
| fast | 100% | 0.302 | 0.688 | 675.131 | 2077.981 | 0.663 |
| quality | 100% | 0.565 | 0.425 | 1511.050 | 8282.908 | 0.368 |
| rule | 100% | 0.403 | 0.588 | 1064.929 | 2445.430 | 0.356 |

All baselines use the same frozen candidate predictions and select unconditionally. Only adaptive enforces the conservative quality floor. Local cost ties are deterministic, so cheapest-first does not measure economic savings. Oracle feasibility is 51/80 (63.75%); that uses actual outcomes only as a diagnostic upper bound, never for selection. For complete abstention, conditional quality/latency/violation rates are undefined, not zero. P50/P95/P99, task success, per-decision choices and raw answers are included in `routing-results.json` and `observations.jsonl`.

### Prespecified threshold sensitivity

| Floor | Answered / 80 | Coverage | Mean score / answered | Violations / answered |
|---|---:|---:|---:|---:|
| 0.3 | 56 | 70% | 0.593 | 0.393 |
| 0.5 | 32 | 40% | 0.756 | 0.219 |
| 0.7 | 0 | 0% | — | — |
| 0.8 | 0 | 0% | — | — |
| 0.9 | 0 | 0% | — | — |

These are descriptive trade-offs, not a recommendation to lower the operating floor. The residual-margin ablation answered 2/80 at 0.3 and 0/80 at every higher tested floor. The revised estimator provides more coverage at lower floors but incurs observed violations; that does not resolve the requested 0.7 acceptance condition.

### Prediction quality

| Model | Achieved mean score | Revised MAE | Residual ablation MAE | Revised RMSE |
|---|---:|---:|---:|---:|
| ollama/qwen2.5:0.5b | 0.302 | 0.312 | 0.330 | 0.397 |
| ollama/qwen2.5:1.5b | 0.375 | 0.359 | 0.301 | 0.391 |
| ollama/qwen2.5:3b | 0.575 | 0.468 | 0.451 | 0.496 |

Prediction improvements are mixed. Bayesian lower bounds are approximate task-mean credible bounds using fractional scores and empirical priors; no per-answer correctness or distribution-free 90% coverage guarantee is claimed. Task classification is heuristic. Summary grading uses key-fact coverage and a 60-word ceiling although the newer prompts request 40 words; it may over-credit verbosity and does not check factual entailment. JSON and exact-output tasks enforce strict formats. This corpus is useful for regression and diagnosis, not a comprehensive real-world LLM benchmark.

## Executed verification

- `python -m pytest ... --cov=app`: 82 tests passed against PostgreSQL/Redis, including all original 71 tests. Overall statement coverage: 87.89%.
- Critical statement coverage: calibration 95.65%, routing 94.17%, gateway 90.64%, ledger 90.38%, semantic caching 94.23%, subscription state 96.67%. These are statement metrics, not branch coverage or a proof of security.
- Final extracted-source SQLite regression: 82 tests passed in 38.38 seconds. The extracted ZIP code was tested separately from the working checkout.
- `npm run typecheck`, `npm test`, `npm run build`: passed; six frontend unit tests. `npm run test:e2e`: two browser workflows passed with an explicitly simulated provider.
- `docker compose build api worker migrate web`: succeeded. Final frontend rebuilt after the screenshot fixes. All four Alembic migrations applied to a newly created PostgreSQL verification database; `alembic check` found no schema drift.
- Actual local runtime: Celery training, registry activation, 0.7 abstention, explicit 3B inference and idempotent response replay passed. Prometheus scraping, Grafana health and API readiness were also verified. Distributable `benchmarks/import_v3.py` was also executed successfully without changing the active version.
- Real semantic cache experiment: five requests verified a hit and private/changed-meaning bypasses. Raw timings are included; this is not a representative cache-hit-rate estimate.
- Simulated-provider load: 1,200/1,200 requests succeeded at concurrency 1/10/30; all ten controlled outages recovered through explicit fallback. At concurrency 10: 37.18 requests/s; at 30: 34.88 requests/s, P95 1167.6 ms. Single-machine closed-loop test with a 20 ms simulated service delay; no multi-node/soak claim.

## UI/UX verification

Actual production application screenshots at 1440 px desktop, 768 px tablet and 390 px mobile, dark and light themes. Twenty-one checked views recorded zero axe violations, horizontal document overflow or page errors. Real 3B/1.5B streamed responses are visible in the playground evidence. Routing screenshots retain floor 0.7 and show the real abstention. No mockups or invented usage numbers were used. Visual review checked spacing, table containment, typography and both themes; short-page vertical alignment was corrected.

Local production landing-page Lighthouse: performance 95, accessibility 100, best practices 100, SEO 100. Single local run, not field performance or WCAG certification.

## Security and repository checks

`pip-audit -r backend/requirements.lock --no-deps --disable-pip`: no known vulnerabilities. `npm audit --json`: zero reported vulnerabilities. Gitleaks directory scan of staged source: zero findings. An additional scan checks actual locally generated secret values without printing them. Packaging excludes private configuration/session files, databases, Redis backups, dependencies and caches. ZIP path/integrity/extraction checks and extracted-source tests are included in the final evidence. No git history or publication was fabricated; this workspace has no Git repository history to preserve.

Reviewed controls include backend tenant authorization, role escalation prevention, encrypted BYOK, SSRF host/IP restrictions, signed bounded JSON artifacts, webhook signatures/test-only mode, budgets/idempotency and semantic cache scoping. Automated checks do not replace independent security review. Invalid fixture keys are explicitly marked test literals, not credentials.

## Remaining blockers and exact next steps

1. **0.7 coverage remains zero.** Obtain more independently authored training/calibration families and a stronger candidate pool; freeze a new untouched test set before training. Do not tune on this published test set or remove the bound to manufacture coverage.
2. No cloud-provider keys were present. Configure only providers you intend to use and authorize any billable calls before live inference checks. Cloud adapters have contract verification only.
3. SMTP, Google OAuth and Stripe test credentials were absent. Configure these external services and perform their real end-to-end flows; no actual emails or payments were sent. Subscription state/portal contracts are implemented, but paid entitlements, prepaid-credit fulfillment, refunds and full billing administration are incomplete.
4. Workspaces remain the tenancy boundary. Organization hierarchy, SSO/SCIM, MFA, email verification, account deletion/retention and comprehensive platform user administration remain incomplete.
5. No public deployment or remote GitHub Actions run was performed. Local production containers/migrations passed; configure HTTPS, secure cookies, private infrastructure, backups and restore testing before public operation.
6. No independent penetration test, long soak test or multi-node scaling proof. Synchronous SQLAlchemy and process-local metrics need further profiling before high-concurrency deployment.
7. ModelAxis trademark clearance remains unresolved for commercial launch.

## Evidence-based self-assessment (provisional)

| Area | /10 | Basis / limitation |
|---|---:|---|
| UI/UX | 8.8 | Consistent responsive themes; inspected screenshots and accessible controls; no user study |
| Frontend engineering | 8.5 | Production build, functional streaming/navigation; limited browser-suite breadth |
| Backend engineering | 8.7 | Durable ledger, isolation and real infrastructure regression; synchronous DB path |
| AI/ML engineering | 6.5 | Reproducible offline experiments and honest uncertainty; core 0.7 coverage goal unmet |
| Technical originality | 7.5 | Explainable constrained routing integrated with gateway controls; simple estimators |
| System design | 8.5 | Practical modular monolith and background lifecycle |
| Security | 8.0 | Meaningful controls/scans/tests; no external audit or MFA |
| Testing | 8.7 | 82 backend tests, real PG/Redis/local inference; external services unverified |
| Scalability | 7.0 | 1,200-request local test; no distributed or soak evidence |
| Documentation | 8.8 | Runnable commands, raw evidence and explicit limitations |
| GitHub readiness | 9.0 | Clean source, migrations, lockfiles, CI, license and screenshots; publication not performed |
| Resume impact | 8.3 | Defensible engineering story; no demonstrated adaptive-routing advantage |

The requested 9.5+ target is not substantiated. Resume claims should emphasize implemented controls and verified experiments, including negative results.
