# ModelAxis | Guarded selection and qualification

**Shipping decision.** Use exact local tools when their bounded grammar consumes the entire request. Otherwise require an approved, version-matched model. Of the three profiled models only Qwen3 4B Instruct passed review. The gateway cannot claim a general multi-model quality or efficiency advantage. No semantic challenger, cheaper model, or unverified commercial candidate was promoted. A deployer can still choose manual models or train workspace Auto separately.

## Opportunity and design

The starting language panel contained only four recoverable misses above Qwen3. Replaying the old semantic selector showed two beneficial switches and six harmful ones, plus 15 unnecessary declines on anchor successes. The prior 1,693-example public replay tied its strongest model. Those are **development** results. Repeating a larger semantic fit cannot establish complementarity. Instead we measured a short task with a checkable output space and deliberately left difficult, ambiguous and conversational requests with the best supported model.

The two new studies used English-dominant task mixes with translation, short technical and mathematical answers, extraction, decision labels and follow-up turns. All examples are newly authored. Half of each study is short classification to stress the switch opportunity. Repeated task types, unblinded authorship and exact-string grading limit generalization. Neither is representative of unrestricted chat, long code generation or specialist domains. A text similarity screen below .85 against included development prompts and within each new panel removes close strings, not shared templates. These are independent request sets for the frozen rules, not third-party benchmarks.

The shared request analyzer permits only a single short ASCII user turn, a single pair of alternatives, an instruction cue and no explicit explanation or JSON requirement for the specialized path. The second study tightens cues and passes the extracted alternatives to a short classification instruction. Other requests retain full messages and a concise general instruction. This is syntactic task recognition. It can misread an incidental choice or a mixed instruction. The existing embedding model participates only in offline research and optional separately approved policies. Arithmetic tools are separate from language grading.

## Study A • 40 prompts, 80 genuine calls

Development classification gave Qwen2.5 1.5B 28/30 and Qwen3 26/30 using the historical instruction. The prior general panel, in contrast, favored Qwen3 55/60 over 34/60. Profiles required at least 30 examples and a 95% Wilson lower endpoint of .70 for observed binary success. This is a screening rule, separate from the 0.7 answer-quality floor. No statistical guarantee applies outside that sample. The proposed Balanced policy prioritized observed quality with median time as tie-breaker.

| Policy | Correct / answered | Calls | Mean ms per request |
|---|---:|---:|---:|
| Strong fixed |33/40|40|1397|
| Fast fixed |30/40|40|721|
| Length |32/40|40|1023|
| Prior Smart |32/40|40|1328|
| Prior semantic on same pair |27/30|30|956|
| Format cascade |33/40|61|1520|
| Balanced candidate |33/40|40|1091|
| Oracle |34/40|40 hypothetical|786|

Prespecified targets required at least 80% coverage, at least 90% conditional accuracy, under 10% observed violations, paired lower quality difference of at least −3 percentage points, at least 10% lower average latency and a positive lower savings interval. The candidate had 100% coverage but 82.5% accuracy, seven violations and a paired quality interval of −7.5 to +7.5 points. Observed mean savings of 22.0% (12.7–32.2%) cannot justify deployment. Median ranking alone took 31.5 microseconds. The oracle failed the accuracy gate at full coverage. Several models returned extra JSON even for plain-text tasks. Those misses remain in the report.

## Study B • 60 other prompts, 120 genuine calls

After the first rejection, we tested shorter format-specific instructions on the 30 development prompts. Qwen3 went from 26 to 29 successes. The smaller model went from 28 to 27. We froze the better instruction per model on that development set. All competing strategies replay the same new model outputs. For non-classification requests we removed examples of unrelated formats. The revised Speed First proposal permitted at most one fewer observed success per 30 in exchange for faster median classification time. We retained the same acceptance gates. This study is independent of the first test outcomes at item level. Do not compare headline percentages between studies as a causal estimate of instruction changes.

| Policy | Correct / answered | Calls | Tokens | p50 / p95 / p99 ms |
|---|---:|---:|---:|---|
| Strong fixed |57/60|60|3242|1575 / 2143 / 2296|
| Fast fixed |45/60|60|3740|742 / 1356 / 1851|
| Length |52/60|60|3662|924 / 1920 / 2026|
| Prior Smart selector |57/60|60|3241|1544 / 1945 / 2146|
| Previous semantic selector |40/43|43|2364|1363 / 1925 / 2028|
| Format cascade |52/60|91|5474|1611 / 3118 / 3458|
| Proposed Speed First |51/60|60|3720|1013 / 1931 / 2292|
| Oracle |59/60|60 hypothetical|938 / 1921 / 2292|

Speed First lost six correct classifications, selecting the smaller model 30 times. Coverage was 100%, accuracy 85% (75–93.3%), nine violations. Mean latency fell from 1536 to 1110 ms, but quality difference was −10 points (−18.3 to −3.3). Reject. Estimated rank time p50/p95/p99 was 54/124/506 microseconds, excluding I/O. The format cascade checked whether the output matched one of the two offered words. It called the anchor when verification was impossible or the check failed. A label can be valid and wrong. No cascade is enabled. Costs tie at a zero local tariff. Tokens are provider counters, not monetary savings. Both studies count declines as zero inference latency and sum calls for cascades. No claim about energy or switching under cold loads.

The strongest baseline got 30/30 short classifications, 22/24 other single turns and 5/6 conversations. Observed accuracy 95% (88.3–100%), 100% coverage and 5% violations. The deployed default deliberately makes these same language decisions. This is **baseline evidence**, not proof of post-selection superiority. The final gate uses these now-public outcomes as qualification evidence. A subsequent full HTTP replay checks integration, not unseen performance.

## Controls and monitoring

Both protocols precommitted before their respective test calls. See decision-lock.json, focus-lock.json and the corresponding protocol files in runs. SHA-256 establishes byte identity, not an external timestamp. Temperature zero, 96-token cap, alternating first model and warm pair. Timing includes local HTTPS and gateway on the prior deployment. Offline selector timing and embedding cost are separate. The 10,000 paired percentile resamples assume independent items, which may understate uncertainty for similar task types. The neural selector replay restricts candidates to the same pair. The diagnostic oracle requires knowledge of labels and is not deployable.

The image includes backend/app/approved.json. guarded.py verifies its hash, the request-time model version, task evidence, current catalogue, streaming capability, available BYOK credential, private/local-only policy, circuit state, context, max cost, remaining budget and observed p95 limit. The final reservation is transactional. Unknown reliability or unsupported stricter quality requirements fail closed. Per-request version checks add I/O and cannot prevent a concurrent operator retag between lookup and generation. Pin the deployment model and restrict administrative access. Cloud version assertions require independent operator review. A custom provider must be configured through the existing catalogue and separately profiled. Registration, model feedback and workspace training cannot modify the bundled approval file. Runtime operator catalogue data supplies current prices and capabilities. No unsupported schema, multimodal, live queue or sandboxed code execution claim.

Balanced prioritizes measured success then latency. Quality prefers success then cost. Speed and cost minimize their resource within the qualifying margin. They coincide on the current approved pool and the UI says why. Availability fallback is permitted only before output to another approved eligible model. No fallback exists when the only qualified model goes offline. Treat ambiguous upstream outcomes as uncertain and never splice streams. Inspect the Operator Qualification tab, modelaxis.explanation in responses, usage ledger and request logs. The profile digest prefix identifies the decision data.

To change approval, evaluate exact model and instruction versions on independent workloads, review raw scores and resources, then update release_gate.py and the trusted digest in guarded.py in an audited image build. Deploy privately, run API and browser canaries and retain the former image and matching manifests for rollback. The hash is an integrity pin inside a trusted image, not a separate signer. QUALITY_VERSION is reserved for the separate signed research path. Leave it unset. A fresh deployment has no need for a training job to use Smart.

## Reproduction and provenance

Unpack source and evidence side by side using the Quick Start Python environment. From modelaxis run **python routing_lab/verify_decisions.py**. It checks the study locks, recomputes reports from raw rows, ignores only timing jitter of the selector itself and reconstructs approval data in a temporary directory. Raw files include qualify.jsonl, qualify-focus.jsonl, unseen.jsonl, independent-paired.jsonl, both vector sets, traces and live-smart.jsonl. Earlier runs files and historical logs refer to the starting release. Do not overwrite them with the older scorer before verifying the locks.

For new inference work in a private scratch copy with ../root.crt and the isolated deployment. Move the matching raw output outside runs first because collectors resume completed rows. Run python routing_lab/panel.py qualify or unseen, python routing_lab/focused.py independent and python routing_lab/live.py as appropriate. To reproduce the original focused development condition use the focused instruction for both models, with python routing_lab/compare_instructions.py. Export embeddings by piping python routing_lab/study.py encode or compare.py encode to the API container's python - and save ASCII JSON lines as focus-vectors.jsonl or new-vectors.jsonl. Rebuild the research profiles via build_registry.py and review.py only in scratch copies. Changing raw measurements invalidates the frozen hashes by design. A new study requires a separate holdout and prospective lock.

The local hardware was used at no additional service charge. [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing) was reviewed as a possible credential-dependent free resource. No cloud inference or subscription was authorized or used. [PACE-LLMRouterBench](https://huggingface.co/datasets/Newbeing/PACE-LLMRouterBench) was retained as external development evidence only. See the historical ModelAxis-Research.md for pinned revision, dataset terms, model licenses and research references. No weights, vendor keys or private environment are redistributed.
