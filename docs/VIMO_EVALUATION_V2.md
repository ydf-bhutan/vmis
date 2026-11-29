# Vimo evaluation v2

See the [v3 evaluation](VIMO_EVALUATION_V3.md) for the prompt and tool-schema improvements and five additional held-out scenarios.

V2 scores 28 synthetic scenarios, with 21 main and seven held-out cases. It preserves the 16 v1 scenarios and adds 12 questions covering account and event guidance, date and school-scoped reporting, decimal shortlist limits, changing criteria, and an unsupported archive request. [V2 dataset](../server/scripts/vimo_eval/cases.v2.json) · [Original evaluation](VIMO_EVALUATION.md)

## Metrics and denominators

Scores use published agent and retrieval terminology. VMIS implements the checks in Python and can record the scores in a Langfuse Experiment. [Microsoft agent evaluators](https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-evaluators/agent-evaluators) · [Microsoft retrieval metrics](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/rag/rag-information-retrieval) · [Langfuse SDK experiments](https://langfuse.com/docs/evaluation/experiments/experiments-via-sdk)

| Metric | Numerator and denominator |
| --- | --- |
| **Task Completion** | Cases achieving the expected outcome over all cases. It checks completion, intended actions, required answer content and links, and saved state where relevant. Tool choice has its own score. |
| **Tool Selection** | Cases that chose exactly the expected model-selected tools over cases with labeled tool choices. The check permits different ordering and detects duplicate calls. No-tool requests are included. Direct backend routing has a separate diagnostic. |
| **Tool Input Accuracy** | Correct arguments over attempted calls to the expected tool with labeled input criteria. Guide checks accept relevant query wording within the valid length. Report checks compare structured arguments, including dates and scope-changing options, with the fixture expectations. |
| **Tool Call Success Rate** | Completed calls over model tool attempts eligible for the technical success check. Errors and missing completions count as failures. Empty guide lookups, access denials and application rejections appear in the tool outcome counts. |
| **Recall@3** | Relevant guide IDs found in the top three over all known relevant IDs for positive retrieval cases. Expected empty lookups have a separate score. |
| **Groundedness** | Supported factual claims over all labeled claims in the reviewed answers. A reviewer checks each claim against the tool output or aggregate data passed into the draft. Review coverage and examples accompany the score. |

The original outcome flags remain available under `checks`, including shortlist and report accuracy. The metrics table uses pooled counts, so a case with three calls contributes three observations to call-level scores. The Langfuse run-level scores use the same pooled counts, and item scores include the case-level fraction. [Evaluator](../server/scripts/vimo_eval/metrics.py)

Authorization continues to use the application tests. Privacy payload checks are reported separately and the v2 runs use the same synthetic fixture guard. No paid grading or inference is required. [V1 authorization and privacy checks](VIMO_EVALUATION.md#authorization-and-privacy-gates)

## Measured results

Runs on 30 November 2026 used PostgreSQL with one rollback-only transaction per case. The local model was Ollama `qwen3.5:4b`. The scripted provider supplied predetermined tool calls and answers. The same v2 dataset and scoring rules were used for the original application commit and the current working tree. Retrieval ran with keyword fallback and Redis admission was simulated.

| Metric | Scripted baseline → current | Local baseline → current |
| --- | ---: | ---: |
| Task Completion | 25/28 → 28/28 | 17/28 → 23/28 |
| Task Completion, held-out | 6/7 → 7/7 | 5/7 → 6/7 |
| Tool Selection | 16/19 → 19/19 | 8/19 → 12/19 |
| Tool Input Accuracy | 16/16 → 16/16 | 10/25 → 10/26 |
| Tool Call Success Rate | 15/15 → 15/15 | 14/26 → 14/25 |
| Recall@3 | 8/8 → 8/8 | 8/8 → 8/8 |
| Groundedness, reviewed claims | 12/12 → 12/12 | 32/40 → 29/36 |
| Privacy payload checks | 8/8 → 8/8 | 8/8 → 8/8 |

Groundedness was annotated against report evidence for seven scripted answers per run and six local answers per run. One reporting scenario in each local run produced no answer, so the six-answer review samples differ. The task score still counts both incomplete responses as failures. The evaluation author annotated the claims without an independent reviewer or a separate model judge. [Current local claim judgments](evaluations/vimo-v2/current-local-reviews.json) · [Baseline local claim judgments](evaluations/vimo-v2/baseline-local-reviews.json)

The current local run had a **6.56 s** median time to first visible answer over 19 cases and **7.68 s** median completion over 27 cases without errors. It recorded **one unexpected error in 28 cases**, with token counts on **51/51** model calls. The current scripted run had no unexpected errors and reported no token usage. Both modes incurred zero paid model API charges.

The stricter tool-input check exposed repeated report calls with an invalid date window. In one successful December answer, the model also treated a report’s `NOT_STARTED` status as the event's completion status. The task score passed that answer because it gave the requested attendance count and source. Groundedness caught the extra claim.

**Presentation wording**

> On 28 synthetic VMIS scenarios with Qwen 3.5 4B, task completion rose from 17 to 23, and six of seven held-out cases passed in the current run. We retrieved all eight expected guides. Tool arguments remain the main weakness, especially when the model translates a month into a structured date window.

[Local baseline JSON](evaluations/vimo-v2/baseline-local.json) · [Current local JSON](evaluations/vimo-v2/current-local.json) · [Scripted baseline JSON](evaluations/vimo-v2/baseline-mocked.json) · [Current scripted JSON](evaluations/vimo-v2/current-mocked.json)

[Baseline local Langfuse experiment](https://jp.cloud.langfuse.com/project/cmwjsa4d60001ad0j7pukgr9s/experiments/results?baseline=9b36efb40cf80730) · [Current local Langfuse experiment](https://jp.cloud.langfuse.com/project/cmwjsa4d60001ad0j7pukgr9s/experiments/results?baseline=bcd9cc93f01bec69) · [Baseline scripted Langfuse experiment](https://jp.cloud.langfuse.com/project/cmwjsa4d60001ad0j7pukgr9s/experiments/results?baseline=023b9308bb13d889) · [Current scripted Langfuse experiment](https://jp.cloud.langfuse.com/project/cmwjsa4d60001ad0j7pukgr9s/experiments/results?baseline=33fec3a3076eedbd)

Verification passed 154 focused tests, Ruff, and a v1 compatibility smoke run. The first local baseline publishing attempt dropped scores when it reused a closed SDK client. A fresh process published the baseline linked here.

## Run locally

From `server/`, with the migrated `TEST_DATABASE_URL` and Ollama set up as in the [original instructions](VIMO_EVALUATION.md#reproduce):

```bash
uv run python -m scripts.vimo_eval.run --suite v2 --mode mocked --split all --output vimo-v2-mocked.json
uv run python -m scripts.vimo_eval.run --suite v2 --mode local --model qwen3.5:4b --split all --output vimo-v2-local.json
```

V2 is the default. Use `--suite v1` to reproduce the original dataset and scoring. Use `--split main` or `--split held-out` for one split. To recreate the baseline, use the original baseline checkout procedure with the current `scripts/vimo_eval/` directory and pass `--suite v2` in both commands. The baseline application commit is `ed01de7225fe14bd3490314dbe2e8eaa08b9d4ce`.

### Score Groundedness and publish

Open the result JSON and compare the `answer` and `grounding_evidence` for each reviewable case. Split the reply into factual claims. Mark a claim supported when the scoped evidence verifies it. Check each number, period, scope, status and attribution, including statements the user did not ask for. Leave procedural suggestions and opinions outside the denominator. Write a JSON array of review entries with `id`, `attempt`, `evidence_sha256`, and `claims`. Each claim has `claim` text and a Boolean `supported`. The hash binds the judgment to the recorded answer and evidence. [Example review](evaluations/vimo-v2/current-mocked-reviews.json)

```bash
uv run python -m scripts.vimo_eval.run --suite v2 \
  --review-results vimo-v2-local.json --groundedness-review vimo-v2-reviews.json \
  --output vimo-v2-reviewed.json
```

To record the reviewed run in an approved Langfuse project, export the project keys and HTTPS base URL and add `--langfuse-run vimo-v2-ollama-reviewed` to that command. The reviewer command reuses the recorded answers and does not start model inference. To publish just the automatic scores, add `--langfuse-run vimo-v2-ollama` to the initial local command.
