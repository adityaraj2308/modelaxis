# ModelAxis | Every model. One axis.

**Decision • Private Docker demonstration approved. General routing advantage failed. Public release withheld.** My evidence-based rating is **7.5/10**. The stronger engineering result is that Smart refuses unqualified substitutions. No score for infrastructure compensates for a failed selection experiment.

Starting archive SHA-256 4f8837e1a3a2942ecad70a6e53946622ed4e559a6659dd0444e69c577264e90e. This release changes the default Smart decision path, introduces a digest-pinned registry and task-aware instructions, applies workspace policy constraints, protects streamed explanations and adds a reproducible selection study. No cloud credentials, payments, public deployment or repository publication.

## Acceptance

| Gate | Status | Evidence and limits |
|---|---|---|
| Intelligent automatic selection | FAIL | Neither new switch policy passed the prespecified quality and resource gate. The only approved local language model is Qwen3. A complementary candidate needs another independent test before activation. |
| General-language routing | PARTIAL | Two new mixed evaluations, 40 and 60 items. The second anchor got 57/60. The tasks are short and classification-heavy. Open-ended development and reasoning quality remains unknown. |
| Quality and coverage | PASS | Retained fixed anchor on study B only. 100% served, 95% correct, 5% violations at unchanged .7 floor. The 95% item bootstrap accuracy interval starts at 88.3%. No guarantee of future 90% accuracy. Both resource challengers failed. |
| Model capability registry | PARTIAL | Three measured local profiles. Approval, context, version, status, budget, privacy, credentials, observed latency and streaming checked. Reliability is unknown and stricter demands fail closed. New provider evidence needs offline review. |
| Smart preferences | PARTIAL | Distinct objectives exercised with controlled candidates. All four preferences used the same real eligible model in 15 requests each. No real price trade-off with zero local tariffs. |
| Core AI gateway | PASS | Real inference, streamed follow-up, exact tools, comparison, scoped key and revocation verified locally. Smart disables response caching. Manual cache behavior is separate. |
| Provider integration | PARTIAL | Ollama live. Separate cloud-only installation lists the configured fixture and refuses missing BYOK with 422. Remote adapters have only code/contract evidence. No paid or free remote inference. |
| User Portal | PASS | Scoped browser tests for registration, marketplace, dashboard, dataset, asynchronous training 202, workspace activation 200, comparison, saved chat and keys. Desktop, mobile, tablet and light views captured. Live mail, all team roles and external billing remain outside this pass. |
| Super Admin Portal | PASS | Tested ordinary user denial, MFA, replay denial, search, workspace suspend/restore, suspended model registration and operator revocation. Historical list navigation and commercial subscription operations remain limited. |
| Performance | PASS | Reproducible local measures below. Does not imply a service-level commitment or measured optimization of every component. |
| Scalability | PARTIAL | One host and two API processes. No multi-host, long soak or open-loop saturation study. Concurrency and competing processes caused failures. |
| Security | PASS | No known unresolved critical finding in performed checks. Test suites, secret pattern checks, npm audit and PyPI advisory checks for 68 pinned dependencies. No full image audit, independent penetration test or comprehensive XSS/SSRF certification. |
| Reliability | PARTIAL | Isolated interruption drills and duplicate request race passed. Concurrent DNS, comparison and provider failures remain material. No live cross-provider fallback or off-host recovery. |
| Docker | PASS | Next production, two FastAPI processes, pgvector PostgreSQL, Redis, Celery, beat, Ollama, monitoring, Caddy private HTTPS and persistent volumes. Cloud-only smoke test also ran. |
| Deployment configuration | PARTIAL | Existing isolated local project upgraded with preserved data. Fresh cloud-only project initialized revision 0007. Independent Linux host, public TLS, credentials and external backups were unavailable. |
| Documentation | PASS | Current Quick Start, Decision Study, verification commands and operational guides included. Historical documents are explicitly labeled. Staging steps require independent rehearsal. |

## Executed evidence

- Final suite on SQLite and PostgreSQL each passed 115 tests, one Starlette test-client deprecation warning each. Clean npm installation, typecheck, production build and eight frontend tests completed. Vitest warns about a future configuration loader change. Four scoped axe results reported no violations. 21 application screenshots are included.
- Study A and B included 200 genuine test completions and another 120 development calls. The first balanced challenger served 40, passed 33 and saved 22% mean time. The second speed challenger served 60, passed 51 and saved 28% mean time. Neither meets quality requirements. See ModelAxis-Decision-Study.md for selection, uncertainty, underlying labels and caveats.
- On a separate repeat of study B through Smart, 58 of 60 completed responses passed, 3241 reported tokens, p50/p95/p99 1762/4487/12257 ms. One additional 502 interrupted collection after 31 completions. The resumed series excludes the failure and downtime. These results describe the same public prompts, not a second independent test. The later change mapping unavailable manifest checks to 503 was verified by the outage drill. Cold starts, concurrent activity and prior residency confound comparisons with the paired study.
- Operational evidence includes one ID for concurrent duplicates and a 409 for a different payload, worker ping after restart, denied admission during Redis loss and HTTP 503 during Ollama loss. Exact computation still produced 220. After recovery Qwen3 produced blue in 19.66 seconds including model loading. Database restart and HTTPS probes passed. The separate, network-isolated PostgreSQL restore matched revision 0007 and counts of 43 users, 43 workspaces, 940 logs, 3 registered models, 3 artifacts and 24 operator events. No backup data ships.
- Simulated provider with 20 ms delay, 80 requests per phase. Concurrency 1/10/30 gave 19.81/63.39/64.14 requests per second. p50/p95/p99 ms were 48/60/110, 141/227/313 and 424/739/768. No failed calls. Ten controlled outage requests returned stable fallback. The earlier shared-host run at concurrency 10 gave 19.63 requests per second. Load conditions differed, so no causal speedup is claimed.
- Paced exact HTTPS workload, four workspaces, 208 responses in 60.28 seconds, zero errors, 3.45/s and 100/187/796 ms. This rate reflects the schedule. A sample during inference showed 816% CPU and 2.92 GiB memory for Ollama, not a peak. Docker had about 7.47 GiB total. Do not infer sustainable AI capacity from simulated or deterministic results.
- While workloads overlapped, PostgreSQL encountered temporary container DNS failure, browser comparison timed out and a provider request failed. Serial reruns passed. The operator test also depended on first-page visibility and was fixed to search explicitly. Preserve these failures when discussing reliability. Control concurrent model loads and isolate tests before setting capacity targets.

## Finding the evidence

Use logs for current test output, current for exact/race records, runs/current-sim for simulated raw requests, runs/current-resources.log for the sample and runs/live-smart.jsonl for the API repeat. Logs with overlap in their name contain selected failure lines. Build logs are filtered. Prior logs are under historical, prior results under results and runs/sim. The old semantic study, SQuAD and public replay are inherited. Current qualification and paired data names are listed in the Decision Study. The UI archive contains current synthetic account screenshots. Keep all evidence outside the public repository.

## Engineering assessment

Scores are judgments of demonstrated behavior, not a weighted formula. Routing effectiveness 5, ML methodology 8, data quality 6, calibration 5, profiling 7, rigor 8, originality 7, frontend 8, UX 8, administration 7, backend 8, database 8, API 8, distributed systems 6, security 7, reliability 6, performance 6, scalability 5, Docker 8, deployment readiness 6, testing 8, maintenance 7, documentation 8 and interview value 8. The primary gaps are unproven general model substitution, no independent long-form grading, single-host contention and no external recovery rehearsal.
