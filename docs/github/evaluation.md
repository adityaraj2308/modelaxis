# Current evaluation — Ultimate Verified Release

Source: ModelAxis-Acceptance.md and ModelAxis-Decision-Study.md from the Ultimate Verified Release. This page summarizes supplied release evidence; the README pack does not rerun the application or the experiments.

## Language routing

Study B evaluated 60 held-out short, mixed, classification-heavy prompts. Fixed Qwen2.5 passed 45/60; the speed challenger passed 51/60; fixed Qwen3 passed 57/60; the hindsight oracle passed 59/60. The retained Qwen3 policy served all 60 with 95% observed accuracy, 5% violations and an unchanged 0.7 grading floor. The reported 95% item-bootstrap accuracy interval starts at 88.3%. These numbers do not guarantee future performance.

The speed challenger averaged 1,110 ms versus 1,536 ms for the anchor. The accuracy loss made it unsuitable for activation. The current registry approves only the exact Qwen3 model version. All four Smart preferences chose this same model in real checks; model selection superiority, live cloud routing and a second qualified fallback are unproven. The later Smart repeat passed 58/60 completed responses on the same prompts, excluding an additional interrupted request and downtime. It is not an independent evaluation.

## Local infrastructure

- Backend: 115 tests passed on each of PostgreSQL and SQLite; frontend: eight tests passed, type checking and production build completed.
- Simulated provider (20 ms delay): 80 requests per phase at concurrency 1, 10 and 30; 240 successful. At concurrency 30, 64.14 requests/s and p95 739 ms. These figures do not measure LLM generation capacity.
- Exact HTTPS workload: 208 successful scheduled requests over 60.28 seconds. The schedule constrains the rate.
- Controlled recovery: duplicate-request race, worker restart, Redis failure denial, provider failure/recovery and isolated database restoration checked. Concurrent activity caused transient DNS failures, comparison timeouts and provider errors. Serial reruns passed. No long soak, multi-host test or off-host recovery.
- Security: targeted tests, secret-pattern checks, npm audit and advisory checks for 68 pinned Python dependencies. No comprehensive image audit or external penetration test.

## Reproduction and publication boundary

The complete release contains the Decision Study, raw request evidence, frozen inputs, configuration and verification commands. Keep the raw operational evidence outside the public repository; review and sanitize individual research artifacts and their data licenses before releasing them. Follow the bundled Decision Study and Verification Commands in an isolated scratch extraction. Earlier numbered studies in `docs/Research.md` describe historical experiments rather than the current default policy.

**Acceptance:** private Docker demonstration approved. General routing advantage failed. Public release withheld. Cloud-only startup is verified, but remote inference has not been exercised with real credentials. This is a portfolio implementation, not an audited public service.
