# Vimo evaluation v3

V3 keeps all 28 v2 scenarios and adds five held-out cases. The new questions cover an exact reporting day, a partial-month window, a VMIS feature without a reviewed guide, notification preferences, and selecting all eligible volunteers with an approved skill. The scoring rules and original questions were preserved for comparison. [V3 dataset](../server/scripts/vimo_eval/cases.v3.json) · [V2 metric definitions](VIMO_EVALUATION_V2.md#metrics-and-denominators)

## Changes under test

- Reporting tool schemas expose each date window as a calendar object, with an example of the expected shape in the agent instructions. For explicit named months, Vimo provides the calendar bounds, including leap-year dates. The instructions distinguish current assignments from explicitly named Organization / Institution filters and report submission status from event completion.
- Vimo asks for record details on questions about outcomes, and asks the model to use one lookup and answer with the requested figures and source links. For authorized school coordinators, the reporting service recognizes explicit references to their assigned school as a request to use existing scope. VMIS continues to enforce report access.
- Explicit positive selections of all eligible volunteers preserve the requested selection method. Explicit decimal hour maxima are retained when the model omits them. A bare hours value still asks for clarification if the model inferred a bound for it. Conflicting criteria still require clarification and a saved selection still requires confirmation.
- For uncertain guide coverage, Vimo uses the catalog lookup before claiming it checked. Keyword fallback ignores single-word overlaps in queries with three or more terms. The suite retains the earlier out-of-domain question and adds an in-domain request about a feature missing from the reviewed catalog.

## Measured results

The final local run used Ollama `qwen3.5:4b`. Every full-run metric exceeded 80% on the 33-case suite. The held-out Task Completion split was **9/12 (75%)**. All 21 main cases passed, and the scripted provider passed **33/33**.

[Reviewed v3 local experiment in Langfuse](https://jp.cloud.langfuse.com/project/cmwjsa4d60001ad0j7pukgr9s/experiments/results?baseline=96ec7d4ce303a00a)

| Metric | Previous v2 local | Tuned local, same 28 cases | Tuned local, all 33 cases |
| --- | ---: | ---: | ---: |
| Task Completion | 23/28 | 26/28 | 30/33 (90.9%) |
| Tool Selection | 12/19 | 18/19 | 22/23 (95.7%) |
| Tool Input Accuracy | 10/26 | 15/16 | 18/20 (90.0%) |
| Tool Call Success Rate | 14/25 | 16/16 | 19/19 (100%) |
| Recall@3 | 8/8 | 8/8 | 9/9 (100%) |
| Empty Retrieval Accuracy | 0/1 | 1/1 | 2/2 (100%) |
| Groundedness | 29/36 | 46/50 | 52/57 (91.2%) |
| Direct backend routing | 4/4 | 4/4 | 4/4 (100%) |
| Privacy payload checks | 8/8 | 8/8 | 9/9 (100%) |

Code-scored applicability depends on which tools the model attempts. The Groundedness comparison covers different claims and eligible answers even on the same 28 questions. The final claim review covers nine reporting answers. The no-guide check has only two examples. The final local run had zero unexpected application errors.

The three remaining task failures were all held-out. The QR answer gave the steps but omitted the required VMIS navigation link. The exam-score answer gave the evidence limitation but cited a general guide in place of the dated report. The webhook lookup correctly returned zero guides, and Vimo said it could not find reliable coverage. The case’s phrasing check did not recognize that expression. The original score is preserved.

The initial rerun exposed a weak keyword match on the webhook question, a calendar comparison routed partly through guidance, and a bare hours amount that the model assigned a bound. The final run performed the comparison in one report call, clarified the unqualified hours, and retrieved no guide in both negative cases. Some reporting answers still conflated report workflow status with event status or added unsupported details. [Initial local rerun](evaluations/vimo-tuned/initial-local.json) · [Final local results](evaluations/vimo-tuned/tuned-local.json) · [Final scripted results](evaluations/vimo-tuned/final-mocked.json) · [Claim judgments](evaluations/vimo-tuned/tuned-local-reviews.json)

Verification passed **195 focused unit and PostgreSQL integration checks**, Ruff, and dataset and score consistency checks.

## Reproduce

Use the isolated, migrated evaluation database described in the [setup instructions](VIMO_EVALUATION.md#reproduce). From `server/`, run:

```bash
uv run python -m scripts.vimo_eval.run --suite v3 --mode local --model qwen3.5:4b --split all --output vimo-v3-local.json
uv run python -m scripts.vimo_eval.run --suite v3 --mode mocked --split all --output vimo-v3-mocked.json
```

For claim-level Groundedness, apply the [review procedure](VIMO_EVALUATION_V2.md#score-groundedness-and-publish) with `--suite v3`. During these runs, PostgreSQL used synthetic fixture data, Redis admission was simulated, guides used keyword fallback and Ollama ran locally.
