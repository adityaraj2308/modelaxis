# Historical evidence from the starting release

Use ModelAxis-Decision-Study.md and ModelAxis-Acceptance.md for current results. These historical commands and paths refer to the prior evidence.

# ModelAxis Routing Lab | Decision record

**Keep the challenger offline.** A classifier can estimate whether a question looks difficult without predicting which model will succeed where the strongest one fails. Serving the calibrated challenger would have lost 19 passes relative to always calling Qwen3. Sixteen requests received no answer. Even on exactly the rows it accepted it lost four passes. This is an observed deployment decision, not a proof that multi-model selection is impossible.

## Data boundaries

* Public replay uses [PACE-LLMRouterBench](https://huggingface.co/datasets/Newbeing/PACE-LLMRouterBench) at revision 274ce7b1466eee99e239ea948e3e6bf1d39ef468. See routing_lab/public.json for provenance and checksums. We read score columns and prompts, never execute serialized weights. Treat scores as proxy labels. The card declares MIT. Retain upstream terms and check original benchmark licensing before reuse. This archive contains derived measurements, not the source CSVs.
* Local development uses previous Qwen outputs and newly collected Llama outputs on 126 language cases. All older splits including named test files are development. Independent family assignments in runs/development.json give 76 fit, 26 validation and 24 calibration cases. The local development profiles mix runs, so their latency is approximate. No cloud model is mapped to a local model by name.
* The local general test consists of 30 newly authored families with two prompts each, including eight conversation cases. We excluded tool-solvable prompts. The input similarity checks compare strings at 0.86 and model embeddings against development (maximum 0.631). These checks cannot certify conceptual independence or absence from pretraining. Frozen prompts, decisions, protocol and code hashes precede observations. Hashes are integrity checks, not external timestamps. Scoring code is separately inspectable. One import path was corrected to select the lab statistics module. Outcomes use task-specific machine checks, including lexical constraints. These are imperfect proxies, especially for summaries. No blinded external human review.
* The independent follow-up uses [Stanford SQuAD 1.1](https://rajpurkar.github.io/SQuAD-explorer/) by Rajpurkar et al., 2016, with Wikipedia contributors, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). See [dataset record](https://huggingface.co/datasets/rajpurkar/squad). The span files contain sampled identifiers and model responses including short copied spans. Those derivatives retain CC BY-SA 4.0. No passages are redistributed as an input corpus. The public dev set is unseen to our selector, possibly familiar to the base models.

## Why these methods

[RouteLLM](https://github.com/lm-sys/RouteLLM) studies preference-based routing (Apache 2.0). Pairwise preferences cannot distinguish ties where both fail from ties where both pass. We retained the paired Smart comparator and tested absolute pass predictors. [RouterEval](https://github.com/MilkThink-Lab/RouterEval) (MIT code), [RouterArena](https://github.com/RouteWorks/RouterArena) (Apache 2.0 code, [evaluation data](https://huggingface.co/datasets/RouteWorks/RouterArena) CC BY 4.0) and [LLMRouterBench](https://github.com/ynulihao/LLMRouterBench) (MIT repository) motivated matched output matrices and separate distribution-shift evaluation. None establishes qualification of these local digests. No upstream router code or weights are bundled. [FrugalGPT](https://arxiv.org/abs/2305.05176) motivates measuring all attempts in cascades. [Conformal Risk Control](https://arxiv.org/abs/2208.02814) requires assumptions we cannot substantiate across these datasets. No finite-sample risk guarantee is claimed.

### Public replay

Five score columns, 11,579 development rows (8,163 fit, 1,127 validation, 2,289 calibration). Compare constant, sparse TF-IDF, 64 latent components, retrieval and boosted trees. Mean validation Brier improved from .214 to .176 with boosting. Platt calibration precedes evaluation. Remove 1 in-distribution and 19 shifted rows at sparse cosine >=.90 against development. This does not eliminate all template overlap. On the remaining 289 and 1,404 examples the router matches DeepSeek R1 at 81.31% and 84.90%. It chose that anchor 289 and 1,403 times respectively. An oracle reaches 87.54% and 90.74%. Only three benchmark groups per split limit bootstrap interpretation. The degenerate paired interval reflects identical binary results, not certainty about future outcomes. No remote inference or economic claim.

### Local transfer

Ollama all-minilm produces 384 features from role-labelled prompts. We compare regularized classifiers against priors, retrieval, 13 structural features and the combined vector. Mean validation Brier narrowly favors semantic over combined (.2180 vs .2185). Calibration adjusts log odds. The quality floor of 0.7 defines an acceptable answer. A distinct probability cutoff controls admission. The calibration sample did not establish the target operating point. The 0.7 probability fallback remained research-only.

| Model or policy | Served | Pass | Calls | Reported tokens | p50 / p95 / p99 ms |
|---|---:|---:|---:|---:|---|
| Qwen2.5 1.5B, fast |60|34|60|4768|633 / 1596 / 5939|
| Qwen3 4B, quality |60|55|60|4823|1886 / 7927 / 11144|
| Llama 3.2 3B |60|46|60|5514|1249 / 2988 / 4682|
| Current Smart |60|52|60|4787|1404 / 7734 / 11144|
| Length rule |60|49|60|4769|1381 / 7734 / 11144|
| Semantic |44|36|44|3800|1106 / 6652 / 9507|
| Anchor on same subset |44|40|44|3589|1282 / 7734 / 10734|
| Selective anchor |40|36|40|3302|1217 / 7734 / 10734|
| Agreement |21|19|120|9591|2626 / 9376 / 15358|
| Feasible oracle |59|59|59|4690|1001 / 4607 / 9667|

Local tariffs tie. Oracle calls are hypothetical and require knowledge of outcomes. Raw calls were measured through the previous HTTPS gateway with matching model hashes. Strategies replay those calls, including cold starts, with zero provider time for declines. They exclude encoder and live model switching costs. Ranking alone measured 1.15 / 1.56 / 2.05 ms. Encoder batches have their own times in the vector files. No end-to-end advantage follows from these percentiles.

The new selector chose fast once, anchor 23 times and Llama 20 times. Coverage 73.3% (95% family bootstrap 61.7–85.0), conditional success 81.8% (70.7–91.9), eight violations and 16 avoidable declines. Matched accuracy difference −9.1 points (−21.4 to +2.4). Overall difference −31.7 points (−46.7 to −16.7). Conversation passes were 5/8 versus Smart 8/8. Format validation never triggered a useful second attempt. Agreement discarded too many answers. At .85 probability only four prompts remained. The risk curve is diagnostic, not permission to tune. Test Brier fast/anchor/Llama .246/.121/.201 versus .247/.097/.179 for constants. More features did not fix distribution shift. At most four additional passes were available above the anchor. A practical improvement needs more independent examples of those rare disagreements and dependable evidence on which to accept a cheaper model.

## Reproduce

Unpack source and benchmark ZIP side by side. From modelaxis use the Quick Start Python environment and a scratch copy. Keep exact bytes including line endings. Do not run Python with assertions disabled.

~~~powershell
python routing_lab/score.py
python routing_lab/promote.py
# Expected refusal and nonzero exit. Run training separately in a copy.
python routing_lab/fit.py
# Public data requires internet and substantial disk
python routing_lab/download.py
python routing_lab/replay.py
python routing_lab/span_policy.py dev
python routing_lab/span_policy.py test
~~~

The last two fetch the pinned dataset when missing. For live regeneration use a clean copy with empty output paths for the applicable raw calls. Preserve the frozen inputs. Run python routing_lab/final.py run or python routing_lab/span.py test against local HTTPS with ../root.crt. Existing rows may be skipped. For new studies regenerate vectors by piping python routing_lab/encode.py dev (or test) into Invoke-ModelAxisCompose exec -T api python - and saving UTF-8 JSON lines without BOM. Use the direct Compose command for stdin. Refit and freeze with final.py freeze only before new outcomes. All released examples now count as development. Changes in BLAS, weights, caches or timing can change numerical results.

## Activation boundary

No deployable signature for the rejected model is supplied. Treat the scorer, raw results and offline operator workstation as trusted inputs. Recompute scores before approval. The optional compose.quality.yaml overlay mounts ../approved read-only. A future successful independent study requires offline review, a dedicated high-entropy QUALITY_KEY, a pinned QUALITY_VERSION and QUALITY_PROVIDER_VERSIONS for external models. Inspect backend/app/policy_store.py before activating. Verify serving digests, budget, privacy and circuit state. Do not enable with a mismatched encoder. Use a new immutable version and restart API instances for changes. Roll back to a previously approved pin or remove the overlay and pin together. Do not copy signing keys into artifacts. The serving verifier uses symmetric trust, so restrict process and file access. Model eligibility and scoring are contract-tested. No live deployment of a passing multi-model policy was possible.

Weight provenance and redistribution boundaries are documented by [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), [Qwen2.5](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct), [Qwen3](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) (Apache 2.0), [Llama 3.2](https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct) (community license) and [Gemma](https://huggingface.co/google/gemma-3-1b-it) (Gemma terms). Verify Ollama manifests against runs/deployed-version.log. No model binary is redistributed.

## Independent extractive experiment

This investigation began after the primary rejection and used a different source, task and grading function. Frozen files are span-lock.json and span-plan.txt. The random topic order uses seed 271. Two answerable questions per development topic across 12 topics give 24 development cases. Use the first qualifying sampled question for each of 36 other topics to bound compute without narrowing topic coverage. Passage and question length filters restrict scope. Both models received the same passage and answer format. Scoring uses the best normalized token F1 against reference spans, passing at 0.7.

On development the smaller model passed 19, larger 23, a copied-span check 20 and the short-span cascade 22. We locked the latter before inference on test. It calls the small model first, accepting a nonempty case-insensitive substring of six words or fewer, otherwise escalating once. No model sees reference answers.

| Held-out strategy | Pass | Calls | Tokens | Mean ms |
|---|---:|---:|---:|---:|
| Small |28/36|36|7237|4898|
| Strong |31/36|36|7266|12221|
| Substring |28/36|36|7237|4898|
| Short span |28/36|39|7840|5887|
| Oracle |33/36|hypothetical|—|—|

All 36 small outputs were substrings, including eight failing cases. Copying evidence does not establish that it answers the question. Short span served 100%, with mean F1 .824, accuracy 77.8% (95% paired topic resampling interval 63.9–91.7), eight violations, no abstentions and three escalations. The accuracy difference from strong was −8.3 points (−22.2 to +5.6). Replay p50/p95/p99 was 4648/12989/25723 ms versus 10158/23715/40348. The mean latency difference interval was −9314 to −3859 ms. The precommitted quality and noninferiority gates failed. No production integration.

One 502 interrupted collection after 43 completed calls during concurrent host activity. Docker Desktop and WSL reported running while Docker API returned 500 on container inspection. The engine recovered without an operator restart. We resumed the missing row, retaining the original protocol. There are 72 completed measurements plus one known failed attempt. Reported timings sum successful calls and exclude the lost attempt and downtime. Separate builds, load, model residency and host interruption confound latency. Treat these timings as descriptive only. Per-strategy means in span-test.json give pass rate, F1, small-model selection share, calls, tokens, elapsed ms and decision microseconds in that order. Oracle time omits reference grading and is not achievable.
