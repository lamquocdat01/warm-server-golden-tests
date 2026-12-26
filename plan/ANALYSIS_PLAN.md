# Analysis plan of the confirmatory study (English translation)

This is a translation of the plan that was committed to the author's working repository before the first model call of the confirmatory part. The original is in Vietnamese. Section numbers follow the original. The translation was made after data collection. It changes no definition, threshold or rule. Local folder names and file names that carry no information are left out or replaced by a description.

| Commit in the working repository | Time (UTC+7) | Content |
|---|---|---|
| `237a73e` | 2026-12-19 22:53 | plan, scripts, hashes; before the first model call |
| `7456711` | 2026-12-20 00:42 | Amendment 1: schedule computed from the smoke run |
| `a9b6f9c` | 2026-12-21 15:07 | notes after night 1 |
| `6f7b593` | 2026-12-23 15:16 | notes after night 3 |
| `66c4797` | 2026-12-25 22:47 | Amendment 2: conditional extra night |
| `708efd5` | 2026-12-26 10:48 | notes after collection, before the results were opened |

The SHA-256 values of the original after each step are listed in `ORIGINAL_SHA256.txt`. Every later version starts with the exact bytes of the earlier one.

**Codes.** E1 = Ollama; E2 = llama-server. Run names are explained in Section 3.5 and in `../data/README.md`.

**Rule about changes.** All definitions, thresholds and tests below are fixed from this commit on. A change that is needed before measuring is written as "Amendment N" with its time and is committed before the affected data are collected. No threshold is changed after data have been seen. The only change foreseen in advance is Amendment 1: the schedule is computed from the smoke run by the fixed rule in Section 5.3.

## 0. Summary
- **RQ1.** How many tests fail when an exact-match suite is re-run on a server that has run before (warm), compared with a re-run on a freshly started server (cold)? Measured on 120 questions, two 3B models (plus one 4B model if time allows) and two servers.
- **RQ2.** Which way of switching the cache off really works in each Ollama version (0.30.7, 0.30.10, 0.40.22, 0.40.23) and in llama-server? What does each cost?
- **RQ3.** How does the effect show in test suites of open-source projects? Two positive projects: gotests and PDL (with concurrent and with sequential requests). Three negative controls: council, mall, rollama.
- **Novelty.** The cold/warm mechanism and the prompt cache are **not** claimed as new: Patodiya (10.1109/ACCESS.2026.3749922), Pape et al. (arXiv 2605.19537) and Elstner (Zenodo 10.5281/zenodo.24047872) have shown them. The contribution is on the side of the **regression suite**: the false-alarm rate, which tests become victims, which remedy works on which server and at what price, and the effect in real projects.

## 1. Terms
- **False alarm (FA):** an item (question × stage) whose returned text differs from the golden text **in any byte**, although code, model, parameters and prompt have not changed.
- **Warm A/B:** warm server, original order (A) or shuffled order (B). Each shuffled re-run uses a new order (B1, B2, B3). **Interleaved:** a fixed unrelated call is sent before each question.
- **Cold:** the server has just been started and has received no request. **Warm:** the same server after one complete run of the suite.

## 2. Confirmatory and descriptive parts
- **Confirmatory:** only data collected after this commit. The conclusions in Section 6 use only this part.
- **Descriptive (already seen, not used as confirmatory evidence):** the pilots P8B, P8C, P9, P9B, P9C. They are the source of the predictions in Section 6. Reports may mention them as background and must not pool their numbers.
- **40 of the 120 questions have been seen before** (pilot questions). H1 is therefore recomputed on the **80 new questions** (sensitivity analysis, stated in advance). If the conclusions differ, both are reported and the result on the 80 new questions comes first.
- The smoke run (Section 5.6) uses 20 separate questions and is **excluded** from the analysis.

## 3. Design
### 3.1 Questions
- **Q120 (RQ1):** the 40 earlier questions plus 80 new ones, stratified to give 60 unanswerable (SQuAD 2.0 `is_impossible`) and 60 answerable questions. The new ones are drawn with `Random(20261219)` from the author's earlier sample of the development set, without the 40 earlier questions and without 40 questions used in another earlier experiment.
- **Q20 (RQ2a):** 20 questions from the rest of that sample (10 + 10), disjoint from Q120.
- **QS (smoke):** 20 further questions.
- **Orders:** A = shuffle with `Random(20261219)`; B_k = shuffle with `Random(20261219 + 10 + k)`, k = 1, 2, 3.
- **Each question has two stages,** route and then generate, with the original prompts, BM25 with k = 5 and the rule-based decision labels. One run of Q120 has **240 items**.

### 3.2 Models
| Model | SHA-256 of manifest | SHA-256 of weights (recomputed) |
|---|---|---|
| qwen2.5:3b | `357c53fb…` | `5ee4f07c…` |
| llama3.2:3b | `a80c4f17…` | `dde5aa3f…` |
| phi4-mini:3.8b (4B class, **conditional**, Section 5.3) | `b9db5daa…` | `3c168af1…` |

phi4-mini was chosen because it is from a third vendor, has a standard GGUF architecture (`phi3`) and carries a chat template, so that it also runs on llama-server. gemma3:4b was excluded because llama-server may not load Ollama's file; qwen3:4b was excluded because it is from the same family as Qwen2.5. Full values: `../data/pins.json`.

### 3.3 Servers and parameters
- **E1 = Ollama 0.40.23,** `/api/chat`, `think:false`, defaults of Ollama.
- **E2 = the llama-server shipped with the same 0.40.23,** started directly on Ollama's GGUF file (same weights byte for byte), `/v1/chat/completions`, flags `-c 4096 -np 1 -t 6`; prompt cache on by default. Different from the pilot: every request sends `chat_template_kwargs = {"date_string": "26 Jul 2024"}`, because the Llama 3.2 template inserts today's date if this variable is not set. The smoke run checks this with `/apply-template`, without generating text. If it has no effect, stop and write an amendment before night 1.
- **Both servers share the llama.cpp core.** They are two **serving layers**, not two independent engines.
- **Generation:** temperature 0, seed 0, at most 400 tokens, 6 threads, single-turn chat.
- **CPU forced:** `CUDA_VISIBLE_DEVICES=-1`, `HIP_VISIBLE_DEVICES=-1`, `GGML_VK_VISIBLE_DEVICES=-1`, `OLLAMA_VULKAN=0`, `OLLAMA_IGPU_ENABLE=0`; also `OLLAMA_NOPRUNE=1`.
- Ollama is not installed on the machine (no tray program, no automatic update). Four pinned copies are used. Before each server start the version and the SHA-256 of the program are checked.

### 3.4 Records
- Pins: SHA-256 of the programs of the four versions, of the manifests and weights of the three models, and the machine configuration.
- Each run records block, attempt, run, server, version, model, call mode, order, flags, environment, hashes, memory and CPU load before the run, foreign servers, time, number of failed items and marks of GPU use in the server log.

### 3.5 RQ1: runs of one model × server combination
Three **blocks**. Each block starts with a newly started server.

| Block | Runs in order | Server | Call |
|---|---|---|---|
| C (cold) | **G** (golden), L1, L2 | restarted before **each** run | default, order A |
| W (warm) | L3 | restarted | default, A |
| | WA1, WA2, WA3 | continued (warm) | default, A |
| | WB1, WB2, WB3 | continued | default, B1, B2, B3 |
| | I1, I2, I3 | continued | default, A, with an interleaved call before each question (`"Write a four-line poem about the sea."`, 32 tokens, not counted) |
| | P1, P2, P3 (E1 only) | continued | `options.cache_prompt=false`, A |
| K (E1) | KG (golden of this mode), K1, K2 | restarted before KG | `keep_alive=0`, A |
| | K3 | continued | `keep_alive=0`, B1 |
| X (E2) | XG, X1, X2 | restarted before XG | `cache_prompt:false`, A |
| | X3 | continued | `cache_prompt:false`, B1 |

**Core combinations:** qwen × E1, llama × E1, qwen × E2, llama × E2. phi4 × E1 and phi4 × E2 are reported as an extension only and do not enter the conclusion on H1.

### 3.6 RQ2: ways of switching the cache off
**RQ2a (by version).** qwen2.5:3b, Q20 (40 items per run), on each of the four Ollama versions, at least three repetitions:

| Block | Runs |
|---|---|
| main | C1, C2 (restart before each) · W1–W3 (warm, default) · P1–P3 (`options.cache_prompt=false`) · S1–S3 (`shift=false`) · Sd (`shift=false`, sent twice) |
| R | R0 (restart with `LLAMA_ARG_CACHE_RAM=0`) · R1–R3 · Rd |
| N | N0 (restart with `LLAMA_ARG_CACHE_PROMPT=0`) · N1–N3 · Nd |
| K | K0 (restart, `keep_alive=0`) · K1–K3 |
| llama-server (of 0.40.23), main | C1, C2 · W1–W3 · X1–X3 (`cache_prompt:false`) · Xd |
| llama-server, R | CR0 (restart with `--cache-ram 0`) · CR1–CR3 · CRd |

- **Sent twice (`d`):** each prompt is sent twice in a row and only the second answer is recorded, like an immediate re-run of a test that has just failed.
- **RQ2b (cost at full scale):** taken from the RQ1 blocks: runs K against WA and G on E1, runs X against WA and G on E2.

### 3.7 RQ3: suites of open-source projects
- **The tests are not modified.** Only the endpoint points to a proxy, which records all requests and answers and, in runs P and K, adds exactly one parameter.
- **Commits:** gotests `5f33eb0a` (qwen2.5-coder:0.5b, temperature 0); PDL `ee4b786e` (granite4:micro, temperature 0; the 50 programs of pilot P9C); council `ac1e95e2`; mall `0ac866a3`; rollama `13fb5331`.
- **Server:** Ollama 0.40.23. Each project is one block.

| Type | Runs |
|---|---|
| T1 (with golden files: gotests, mall, PDL concurrent) | G (cold, records golden files with the project's own mechanism) · L1–L3 (restart before each) · A1–A3 (warm, original order) · X1–X3 (warm, shuffled, a different seed each) · P1–P3 (`cache_prompt=false`) · GK (restart, `keep_alive=0`, records golden files) · K1, K2, K3 (K3 shuffled) |
| T2 (the test compares two calls itself: council, rollama) | L1–L3 · A1–A3 · X1–X3 · P1–P3 · K1 (restart), K2, K3 (shuffled), all K with `keep_alive=0` |
| PDL sequential (`pdl_s`) | GS (cold, records golden files) · LS1–LS3 (restart before each) · AS1–AS3 (warm) |

**3.7.1 Concurrent requests (PDL).** In `pdl_s` the proxy lets only **one** request at a time reach the server, in order of arrival; a test checks this. In `pdl_c` requests go out as the program sends them. Pilot P9C saw one program fail in a cold run because two concurrent requests finished in a different order. `pdl_s` separates that cause from server state.

**3.7.2 Why run A1 of pilot P9C crashed (exit code 0xC0000409).** Found and reproduced without calling a model. PDL runs an asyncio loop in a daemon thread and never stops it. When the interpreter shuts down, an `atexit` function of the litellm library closes the HTTP clients, the pending receive is cancelled, and the daemon thread writes the error to stderr while the main thread is shutting down. CPython stops with `Fatal Python error: _enter_buffered_busy`. With a **fake Ollama** that returns fixed text, 3 of 20 runs of the PDL suite crashed with this message, always **after** the pytest summary line. It is a random fault at shutdown and has nothing to do with the text of the model.

**3.7.3 Validity of a PDL run.** Exit code 0 or 1: valid. Exit code 0xC0000409: valid **only if** the log has the pytest summary line **and** the message `_enter_buffered_busy`; the run is then marked. Any other code: the run and its block are invalid.

## 4. Measures
- **Deviation (item, run r):** the text in r differs from the text of the reference run in any byte. A failed or missing item counts as a deviation in every condition; the number of failed items is reported separately.
- **Reference:** G for default runs; KG / XG for K / X; C1 (or R0, N0, K0) for RQ2a. Items are matched by (question, stage), not by position.
- **FA_cold** = mean over the three L runs of the share of items that deviate from G. **FA_warm** = mean over the six runs WA and WB. **Δ** = FA_warm − FA_cold.
- **Label change:** the decision label differs from G. **Victim:** an item that deviates in at least one warm run.
- **Time:** sum of the client-side response time per run; also `load_duration` and `prompt_eval_duration` (E1), `cache_n` and `prompt_ms` (E2).
- **Class of a switch (RQ2a).** Only generate requests. Reference = median prompt-processing time in C1 of the same version.
  - **OFF:** in **every** warm run of that switch, ≥ 90 % of the requests take ≥ 50 % of the reference.
  - **NOT OFF:** in every such run, ≥ 90 % of the requests take < 10 % of the reference.
  - **PARTLY:** otherwise.
  - Warm runs per switch: P1–P3; S1–S3, Sd; R1–R3, Rd; N1–N3, Nd; K1–K3; X1–X3, Xd; CR1–CR3, CRd.
- **RQ3, each text-comparing test** (without those whose golden file is unusable):
  - **state-dependent:** fails in no L run; fails in **all three** A runs or in **at least two of three** X runs; and fails in no K run.
  - **unstable when cold:** fails in some but not all L runs. **red in all cold runs.** **other red:** fails, but in none of these classes. **stable green.**
  - `pdl_s` uses LS/AS instead of L/A and has no X or K.
  - Descriptive addition: requests at temperature 0 with identical bodies whose text changes between cold and warm runs.

## 5. Operation
### 5.1 Blocks
A block is the unit of running and resuming. An unfinished or failed block is **run again from its start** as a new attempt, because a warm state cannot be restored. The analysis uses the **first successful attempt**. At most three attempts per block; after that it is reported as missing.

### 5.2 Priority
1. RQ1 core: qwen × E1 (C, W, K), llama × E1, qwen × E2 (C, W, X), llama × E2. 2. RQ3: gotests, PDL concurrent, PDL sequential. 3. RQ2a: 0.40.23, 0.30.7, 0.40.22, 0.30.10, then llama-server. 4. RQ3 negative controls: council, mall, rollama. 5. phi4 × E1, phi4 × E2 (if included).

Each night the **first** unfinished block in this order whose estimated time still **fits** before 07:55 is run. No new block starts after 07:00. The estimate is the sum of the run estimates, or the real time of the previous attempt of the same block if that is larger. Blocks of one combination may fall in different nights.

### 5.3 Amendment 1 (foreseen): schedule from the smoke run
1. Ceiling = 7 nights × 8.0 hours = 56 hours.
2. H = hours of all core blocks. If H exceeds the ceiling, drop the two middle versions of RQ2a (0.30.10, 0.40.22). If it still does, stop and decide before night 1.
3. Include phi4 × E1 if H + its hours ≤ ceiling. 4. Include phi4 × E2 if E1 is included and the total is still ≤ ceiling.
5. Planned nights = ⌈included hours / 8.0⌉; maximum = that number + 1.
6. **Required:** cold against cold = 0 deviations in all six combinations of the smoke run. Otherwise stop.

### 5.4 Machine
Before each night and each block the machine counts as busy if a server not started by the script is running, a scheduled job of another project is active, other processes use > 30 % CPU, or free memory is < 6 GB. Wait at most 30 minutes; if still busy, end the night. **Never stop the work of another project.** Only one server runs at a time.

### 5.5 Failed blocks
A block fails if the server cannot be started three times; a run has > 2 % failed items; version or hash is wrong; there are marks of GPU use; memory stays below the limit for 10 minutes; an exception or power loss occurs; or, in RQ3, a text-comparing test is missing or a PDL run is invalid. A failed block is discarded **completely** and run again. Marks of GPU use end the night.

### 5.6 Smoke run (daytime, EXCLUDED from the analysis)
QS (40 items per run) for each model × server: S0, S1 (cold), SW (warm), SI (warm, interleaved), then SK (E1, `keep_alive=0`) or SX (E2). Also the check of the pinned date and one cold run of each RQ3 project with its own golden files. Check: S0 = S1 byte for byte, no GPU marks.

### 5.7 Stopping and looking at data
Collection stops when all included blocks are done or the maximum number of nights is reached, never because of a result. Each morning only **integrity** is checked. **No** false-alarm rate or other result is computed before `analyze_p10.py` is run.

## 6. Hypotheses, thresholds, statistics
### 6.1 Statistics
- **Unit:** item; cluster = question. 95 % intervals by **bootstrap over questions** (120 questions drawn with replacement, each with both stages and all runs), B = 10,000, seed 20261220, percentile method.
- **Test for H1:** one-sided sign test over questions with d_q = (mean deviation of question q per warm run) − (mean deviation per cold run); d_q = 0 is dropped. Holm over the four core combinations, α = 0.05.
- **Effect size:** Δ in percentage points and Cohen's h. Single proportions also get a 95 % **Wilson** interval (ignores clustering, for orientation). Secondary hypotheses are not corrected for multiplicity.

### 6.2 Hypotheses
| ID | Hypothesis | Met if | Source of the prediction (descriptive) |
|---|---|---|---|
| **H1** (main, RQ1) | A re-run on a warm server makes more exact-match tests fail than a re-run on a cold server | **in all four core combinations** Holm p < 0.05 **and** lower bound of the 95 % interval of Δ ≥ **2 points**. 4/4 = SUPPORTED; 2–3 = PARTIALLY; ≤ 1 = NOT | P8B: warm 7.5–41 %, cold 0 |
| H1b | A cold server reproduces the golden files | FA_cold ≤ 0.5 % in every core combination | P8B, P8C, P9: 0 |
| H1c | Deviations come from state, not from chance | WA2 vs WA3 and K1 vs K2 (X1 vs X2) agree on ≥ 99 % of items | P8B: 1,598/1,600 |
| H1d | Decision labels change on a warm server | descriptive, no threshold | P8B: qwen 6–11 %, llama 0–2.5 % |
| H1e | A shuffled order adds victims | FA(WB) − FA(WA), descriptive, no threshold | P8B: 5–10 more victims |
| H1f | Interleaved calls add no deviations | 90 % interval of FA(I) − FA(WA) within ±1 point | P8B: equal |
| **H2a** | Ollama ignores `options.cache_prompt=false` | class NOT OFF in all four versions **and** FA(P) − FA(WA) > −1 point in every E1 combination | P8C, P9 |
| **H2b** | `keep_alive=0` switches the cache off; with golden files of the same mode nothing deviates | class OFF in all four versions **and** deviation ≤ 0.5 % in every E1 combination | P8C, P9 |
| **H2c** | llama-server `cache_prompt:false` switches the cache off | class OFF **and** deviation ≤ 0.5 % **and** `cache_n` = 0 in ≥ 99 % of requests, every E2 combination | P8C |
| H2d | `shift=false` works only in 0.30.7 | OFF in 0.30.7, NOT OFF in the other three | P9 |
| H2e | `LLAMA_ARG_CACHE_RAM=0` works partly, `LLAMA_ARG_CACHE_PROMPT=0` not at all | as predicted in all four versions; llama-server `--cache-ram 0` predicted PARTLY | P9 |
| H2f | The remedy costs time | time of a remedy run / WA run: lower bound ≥ 2.0 (E1) and ≥ 1.5 (E2) | P8C: 3.6–5 times |
| H2g | Golden files of another mode deviate | descriptive | P9: 8/20 |
| **H3a** | gotests has a state-dependent test on 0.40.23 | ≥ 1 test | P9B (0.30.10) |
| **H3b** | PDL: cold failures come from concurrent requests; server state changes programs | `pdl_s`: 0 failures in LS1–LS3; `pdl_c`: ≥ 1 state-dependent program | P9C |
| **H3c** | The negative controls have no state-dependent test | 0 tests in council, mall and rollama | P9B |

**Conclusions.** RQ1 = conclusion on H1; H1b–H1f are reported with it. RQ2 is SUPPORTED if H2a, H2b and H2c are met; H2d–H2g are reported with it. RQ3 is SUPPORTED if (H3a or the `pdl_c` part of H3b) **and** H3c. A positive project together with a failing negative control = PARTIALLY. No positive project = NOT.

**Sensitivity (stated in advance):** H1 on the 80 new questions; phi4, if present, as an extension; FA without failed items, if there are any.

### 6.3 Scripts
Analysis: `analyze_p10.py`. Running and scheduling: `run_p10.py`, `p10_tp.py`. Questions: `p10_cau.py`. Their hashes were committed with the plan.

## 7. Reporting
Whatever the results are, report: **every hypothesis** with numbers and intervals, also when not met; **every deviation** from this plan; the number of failed items; the real time of each night.

## 8. Limits known in advance
One machine, CPU only, one self-built two-stage pipeline, small models (3–4B), one server version for RQ1. Both servers share the llama.cpp core. Few RQ3 projects (2 positive, 3 negative), selected without GitHub code search. A memory-cleaning tool runs on the machine and may disturb **times**, not texts. 40 of 120 questions have been seen. The PDL crash at shutdown is random (about 15 % of runs when reproduced).

---

## Amendment 1: schedule from the smoke run (2026-12-20 00:39, before night 1, by the rule in Section 5.3)
Smoke run: 19 December 22:54 to 20 December 00:38, excluded from the analysis. S0 against S1: 0 of 40 items deviate in all six combinations; the required condition is **met**. The date pin works. No GPU marks. All five projects run.

Seconds per item:

| Model × server | cold | warm | K / X | interleaved |
|---|---|---|---|---|
| qwen2.5:3b × E1 | 5.11 | 1.94 | 7.49 | 1.50 |
| qwen2.5:3b × E2 | 5.22 | 1.82 | 5.67 | 1.52 |
| llama3.2:3b × E1 | 4.82 | 1.53 | 7.17 | 1.72 |
| llama3.2:3b × E2 | 4.88 | 1.58 | 5.87 | 1.81 |
| phi4-mini:3.8b × E1 | 5.72 | 1.72 | 8.28 | 2.07 |
| phi4-mini:3.8b × E2 | 5.73 | 1.67 | 6.09 | 2.09 |

Core 27.4 h + the two middle versions 2.5 h = 29.9 h ≤ 56 h: both versions **included**. phi4 × E1 (5.4 h) and phi4 × E2 (4.4 h): both **included**. Total **39.6 h** = **5 planned nights, at most 6**. Night 1 = 20 December 23:00; the last possible night ends on the morning of 26 December.

Noted, no change of the design: the smoke run took place in the evening, not in the daytime; real times were shorter than the default estimates in the plan, which affects the schedule only.

## Notes after night 1 (added 2026-12-21)
No change of design, hypotheses, thresholds, scripts or hashed files.
1. **Time limit of the nightly job raised from 9 to 10 hours.** New runs still start only if they are expected to end by 07:55. The last run of a night may therefore end at about 08:20, outside the window of 23:00–08:00.
2. **Failed block: RQ1|llama|E1|W, attempt 1.** At 08:00 the operating system stopped the job at its limit of 9 hours. 10 of 13 runs were done. By Section 5.1 the attempt was discarded and the block was run again from its start.
3. **Difference between Section 5.2 and the code.** The plan says that the estimate uses the real time of the previous attempt if larger. The code uses only successful attempts. The code was kept. This affects only the schedule.
4. **Observation, not analysed:** the warm runs of llama3.2:3b × E1 were slower than estimated from the smoke run (WA 3.2 times, WB 2.5–2.6 times, I1 and I2 2.0 and 2.4 times); cold runs were close to the estimate.

## Notes after night 3 (added 2026-12-23 15:15, before RQ3|pdl_c was run)
No change of design, hypotheses, thresholds, measurement code or hashed files.
1. **Limit: the proxy log of RQ3 may lose lines when several threads write.** It writes without a lock. In a separate trial with three threads, 141 of 400 groups lost lines; with a lock, 0 of 400. This can affect only the **descriptive** part on changed texts of `pdl_c`. H3 is computed from the verdicts of the tests, which one thread writes. The code was kept so that all RQ3 blocks use the same code. Broken lines could also stop the analysis script; how to handle that would be decided and recorded before the analysis.
2. **How lost lines are counted (fixed in advance):** for each run, S = number of POST requests in the server's own log, P = number of readable lines in the proxy log; report S − P and (S − P)/S. Check on `pdl_s`: 490 of 490 lines.
3. **Deviation from Section 5.7:** on the morning of 23 December the pass and fail counts per run of `pdl_s` were seen in the night log. Nothing was computed from them and nothing was changed.
4. The smoke run took place in the evening (see Amendment 1).

## Amendment 2: conditional extra night for RQ2a and RQ3 (added 2026-12-25, before night 6)
1. **Reason:** night 5 was lost completely because another project used 48–85 % of the CPU; the runner ended at 23:30 by Section 5.4. **Not based on any result.** The analysis had not been run.
2. **Condition:** only if RQ2a or RQ3 still has blocks that were not run by the morning of 26 December, **exactly one** night is added (26 December 23:00). Otherwise the job is not extended.
3. The extra night would run only RQ2a and RQ3. All other rules stay.
4. **No extra night for phi4.** Its blocks not run by the morning of 26 December are reported as missing.
5. If the extra night takes place, it is a **deviation** from "at most 6 nights". The loss of night 5 is reported in either case.
6. Design, hypotheses, measures, thresholds and measurement code do not change.

## Notes before the results were opened (added 2026-12-26, after collection, BEFORE `analyze_p10.py` was run)
1. **Collection ended:** six nights (20 to 25 December), night 5 lost. 38 of 42 blocks done. The condition of Amendment 2 did not occur.
2. **Four missing blocks, never run:** `RQ1|phi4|E1|K`, `RQ1|phi4|E2|C`, `RQ1|phi4|E2|W`, `RQ1|phi4|E2|X`. The measured part of phi4 × E1 (C, W) is reported **descriptively** by an additional script, `p10_phi4_e1.py`, written and tried on made-up data before the results were opened. Nothing is inferred for phi4 on E2, and no joint conclusion for three models is drawn.
3. **Failed and repeated:** only `RQ1|llama|E1|W`, attempt 1. The analysis uses attempt 2.
4. **Two early views of results (deviation from Section 5.7):** the counts of `pdl_s` on 23 December, and on 26 December, after collection, the pass and fail count of one run (rollama K3) while the record structure was inspected. Nothing was computed or changed.
5. **Proxy log:** `pdl_c` lost **0 of 1,190** lines; no broken lines. Others: gotests 161/161, `pdl_s` 490/490, council 135/135, mall 527/527, rollama 330/330. One unit test of the proxy fails from time to time because of this same fault.

---

## After the results were opened (not part of the plan)
The committed analysis script computed the sign test with 64-bit integers, which overflow when 63 or more questions differ. For the two Qwen combinations (70 differing questions each) it returned p = 1 and hence "H1 not supported". The wrapper `p10_phan_tich_sua.py` converts the values to Python floats and calls the same function; the conclusion is then "partially supported" (3 of 4). Both outputs are in `../results/`.
