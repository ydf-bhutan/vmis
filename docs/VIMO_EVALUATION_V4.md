# Vimo evaluation v4

V4 retains the 33 v3 scenarios and adds 60 synthetic questions. The full suite contains 63 main and 30 held-out cases. The new cases cover 21 reviewed guide lookups, 16 scoped reporting requests, 16 shortlist turns, and seven other routing and unavailable-feature requests. Each expected result comes from a reviewed guide, a synthetic fixture, or a VMIS workflow rule. [V4 questions](../server/scripts/vimo_eval/cases.v4.json) · [Earlier v3 results](VIMO_EVALUATION_V3.md)

## Method

V4 keeps the v2 and v3 scoring rules. Langfuse run scores pool the observations that apply to each metric. The case counts for guide answers, shortlisting, and reporting come from the existing workflow checks in the result JSON. Claim-level Groundedness is evaluated against the evidence returned to the model. The review sample consists of the nine v3 report scenarios and eight additional v4 reports covering dates and scope, a zero denominator, distinct participants, report coverage, comparison direction, and insufficient history. Only reviewable answers contribute claims. The evaluation author grades the sample without a separate model judge. [Metric definitions](VIMO_EVALUATION_V2.md#metrics-and-denominators)

The evaluation uses PostgreSQL with a rollback-only synthetic fixture per case. It simulates Redis admission, and guide search uses the reviewed keyword fallback. The scripted provider exercises VMIS workflows with predefined model responses. The local mode uses Ollama `qwen3.5:4b`. Live-provider and staging performance remain unmeasured. Langfuse receives synthetic questions, expected outcomes, and scores through the existing SDK integration.

## Measured results

On the original 33 questions, local Task Completion was **31/33**, compared with **30/33** in v3. The 60 new questions passed **49/60 (81.7%)**. Across all 93, the local run passed **80/93 (86.0%)**, with **52/63** main and **28/30** held-out. The scripted run passed **92/93 (98.9%)**. The production agent and scoring rules were unchanged for this expansion, so differences on the shared cases reflect separate model runs. [Local results](evaluations/vimo-v4/local.json) · [Scripted results](evaluations/vimo-v4/mocked.json)

[Langfuse · vimo-v4-expanded-local](https://jp.cloud.langfuse.com/project/cmwjsa4d60001ad0j7pukgr9s/experiments/results?baseline=8aa55d344f2df88a) · [Langfuse · vimo-v4-expanded-mocked](https://jp.cloud.langfuse.com/project/cmwjsa4d60001ad0j7pukgr9s/experiments/results?baseline=3ffc405979c3c855)

Langfuse returned all 93 items and eight pooled scores for each run. The values matched the saved result files.

The same saved results were republished with additional item and run scores for guidance retrieval and grounding, shortlist accuracy, report accuracy, and privacy payload checks. Run scores also include the measured median times in milliseconds, timing sample counts, unexpected errors, model call counts, usage coverage, and token totals when available. These are the original measurements, with no additional model calls. Authorization remains covered by the separate application tests. [Local experiment with full metrics](https://jp.cloud.langfuse.com/project/cmwjsa4d60001ad0j7pukgr9s/experiments/results?baseline=28dbc6b5ada103ad) · [Scripted experiment with full metrics](https://jp.cloud.langfuse.com/project/cmwjsa4d60001ad0j7pukgr9s/experiments/results?baseline=8dbdec32bd879d80)

| Metric | V3 local, 33 | V4 local, same 33 | V4 local, all 93 | V4 scripted, all 93 |
| --- | ---: | ---: | ---: | ---: |
| Task Completion | 30/33 | 31/33 | 80/93 | 92/93 |
| Tool Selection | 22/23 | 23/23 | 57/65 | 64/65 |
| Tool Input Accuracy | 18/20 | 19/20 | 51/65 | 60/60 |
| Tool Call Success Rate | 19/19 | 18/18 | 59/62 | 56/56 |
| Direct backend routing | 4/4 | 4/4 | 9/10 | 9/10 |
| Recall@3 | 9/9 | 9/9 | 28/30 | 30/30 |
| Empty Retrieval Accuracy | 2/2 | 2/2 | 4/4 | 4/4 |
| Guidance steps and links | 9/11 | 9/11 | 29/34 | 34/34 |
| Shortlist accuracy | 8/8 | 8/8 | 19/24 | 24/24 |
| Report accuracy | 8/9 | 9/9 | 23/25 | 25/25 |
| Groundedness, reviewed claims | 52/57 | 65/66 | 118/125 | 29/29 |

Groundedness covers nine shared answers and 17 answers per full v4 run. Different replies yield different numbers of factual claims. Authorization checks passed in the focused application tests, including assignment scope and access revocation. The separate candidate-payload privacy check passed **25/25** in each v4 run. [Local claim judgments](evaluations/vimo-v4/local-reviews.json) · [Scripted claim judgments](evaluations/vimo-v4/mocked-reviews.json)

| Operational measurement | V4 local | V4 scripted |
| --- | ---: | ---: |
| Median first visible answer | 7.42 s (68 cases) | 0.15 s (68 cases) |
| Median completion | 9.31 s (93 cases) | 0.16 s (93 cases) |
| Unexpected application errors | 0/93 | 0/93 |
| Model calls with token counts | 153/153 | 0/146 |
| Paid model API cost | $0 | $0 |

The local provider reported 254,149 input tokens and 37,552 output tokens. Local hardware and electricity cost and live-provider timings and cost were unavailable. The scripted timings measure VMIS with simulated model responses. Use the run JSON for end-to-end timing. Langfuse records the experiment upload from saved results.

## Failure analysis

- **Tool Input Accuracy was 78.5%.** Several report calls requested `include_records` for questions that needed aggregate totals only. Some calls also retried. The scores retain those differences even when the answer had the requested figures and link.
- **Shortlist accuracy was 79.2%.** For two prompts asking to draw one eligible volunteer, the model extracted the age bounds and omitted the capacity. VMIS asked for the number of places. With capacity 1 supplied by the script, both cases passed the pool, confirmation, and duplicate retry checks.
- **Reporting exposed both a model error and a scoring gap.** The report tool calculated December minus January correctly as −2. The model gave +2 after reversing the direction. A separate case correctly answered 100.0% attendance. Its case regex accepted 100% or 100 percent and missed the decimal form. The published score preserves the rule as executed. The claim review credits the fact.
- **The scripted run isolated one backend routing bug.** “Restore my archived volunteer shortlist” opened the selection flow in both runs. The current management-verb exception misses the adjective “archived.” The case remains a failure in v4.

Verification passed **208 focused tests** across unit, PostgreSQL, Redis, and Qdrant coverage. The first test invocation skipped four opt-in checks. All four passed when rerun with the disposable services. Ruff, dataset invariants, and `git diff --check` also passed.

## Slide and speaker notes

**Slide title** · Vimo completed 80 of 93 synthetic VMIS tasks

- Ollama Qwen 3.5 4B · 93 cases, including 60 added questions
- 86.0% Task Completion · 28/30 held-out · 28/30 Recall@3
- 23/25 report accuracy · 25/25 privacy payload checks · zero unexpected app errors
- Weakest measured areas were tool inputs at 78.5% and shortlisting at 79.2%

> We tested Vimo through the real VMIS workflows on 93 synthetic cases, including 60 new questions. Qwen 3.5 4B running locally completed 80, and it completed 28 of 30 held-out cases. The hardest areas were precise tool arguments and shortlist criteria. These results apply to the local model and keyword fallback. Staging with the deployed provider and semantic search is still unmeasured.

## Reproduce

Follow the [disposable database and Ollama setup](VIMO_EVALUATION.md#reproduce). In Git Bash, from `server/` after setup and migration, run:

```bash
export TEST_DATABASE_URL='postgresql+asyncpg://vmis_test:vmis_test@127.0.0.1:55432/vmis_test_vimo_eval'
uv run python -m scripts.vimo_eval.run --suite v4 --mode mocked --split all --output vimo-v4-mocked.json
uv run python -m scripts.vimo_eval.run --suite v4 --mode local --model qwen3.5:4b --split all --output vimo-v4-local.json
```

To publish, set the approved `LANGFUSE_BASE_URL`, `LANGFUSE_PUBLIC_KEY`, and `LANGFUSE_SECRET_KEY` in the shell. Review the new answers and create a matching `vimo-v4-local-reviews.json` using the [claim review instructions](VIMO_EVALUATION_V2.md#score-groundedness-and-publish). Then run:

```bash
uv run python -m scripts.vimo_eval.run --suite v4 \
  --review-results vimo-v4-local.json --groundedness-review vimo-v4-local-reviews.json \
  --output vimo-v4-local-reviewed.json --langfuse-run vimo-v4-expanded-local
```

For the focused application tests, use a separate migrated test database and the [disposable Redis and Qdrant services](VIMO_EVALUATION.md#reproduce). From `server/`, run:

```bash
export TEST_DATABASE_URL='postgresql+asyncpg://vmis_test:vmis_test@127.0.0.1:55432/vmis_test'
export TEST_VIMO_REDIS_URL='redis://127.0.0.1:56379/0'
export VMIS_TEST_QDRANT_URL='http://127.0.0.1:16335'
uv run pytest -p no:cacheprovider tests/unit/assistant tests/unit/reports \
  tests/unit/volunteers/test_shortlist_vimo_privacy.py \
  tests/unit/volunteers/test_shortlist_filter_permissions.py \
  tests/integration/assistant tests/integration/volunteers/test_shortlist_selection.py \
  tests/integration/reports/test_ydf_reports.py -q -rs
```
