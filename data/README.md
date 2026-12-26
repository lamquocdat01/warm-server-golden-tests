# Data

One JSON object per line; `.gz` files are gzip-compressed.

| File | One line per | Main fields |
|---|---|---|
| `answers.jsonl.gz` | answer of the 240-test suite (RQ1) or the 40-test suite (RQ2) | `block`, `attempt`, `run`, `engine`, `model`, `server_version`, `call`, `order`, `pos`, `stage`, `qid`, `prompt_sha`, `ok`, `text`, `label`, `seconds`, `server_metrics` |
| `runs.jsonl` | run | flags, environment, program and model hashes, load of the machine, number of failed answers |
| `blocks.jsonl` | block (unit of running and repeating) | `status`: ok or failed. Use the first successful attempt |
| `prompts.jsonl.gz` | prompt | `qid`, `set`, `stage`, `unanswerable`, full text, `prompt_sha` (first 16 digits of the SHA-256, equal to the value in `answers`) |
| `questions.json` | – | question identifiers and test orders |
| `project_runs.jsonl` | run of a project suite (RQ3) | what was injected, counts, exit code |
| `project_tests.jsonl.gz` | test verdict | `project`, `run`, `test`, `verdict`, `reason`, `got` |
| `project_calls.jsonl.gz` | request of a project suite, logged by the proxy | hash of the body, parameters, answer |
| `text_comparing_tests.json` | – | the tests of each project that compare text and enter the analysis |
| `pins.json` | – | SHA-256 of server programs, model manifests and weights |

**Block names.** `RQ1|model|E1 or E2|C, W, K or X`: E1 = Ollama, E2 = llama-server; C = cold, W = warm, K = `keep_alive=0`, X = `cache_prompt=false`. `RQ2a|version|branch`; `LS` marks llama-server.

**Run names.** G = golden files; L1–L3 = cold; WA1–WA3 = warm, recorded order; WB1–WB3 = warm, shuffled; I1–I3 = warm with an interleaved unrelated request; P1–P3 = option `cache_prompt=false` on Ollama; KG, K1–K3 and XG, X1–X3 = cache off. RQ2 and RQ3 use the names in Sections 3.6 and 3.7 of the plan. `pdl_c` = PDL as it is, `pdl_s` = PDL with one request at a time.

Attempt 1 of `RQ1|llama|E1|W` was stopped by the operating system. It is included and marked as failed. Blocks and runs whose project name starts with `smoke` do not enter the analysis.
