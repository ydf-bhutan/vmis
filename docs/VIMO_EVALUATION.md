# Vimo evaluation for judges

See the [Vimo v2 evaluation](VIMO_EVALUATION_V2.md) for the expanded dataset and published metric definitions.

**Measured on 30 November 2026.** Vimo ran 16 synthetic cases through its application workflows. Thirteen cases were used for the baseline and rerun, and three were held out until after the initial changes. Both evaluation modes used migrated PostgreSQL 17.6, real VMIS authorization and domain services, and simulated Redis admission and a Qdrant outage. The scripted provider supplied fixed responses. The local mode used Ollama 0.40.19 and `qwen3.5:4b` (`d8b0f5e9760c`). [Dataset v1](../server/scripts/vimo_eval/cases.v1.json) · [Per-case results](evaluations/vimo-v1/)

## Results

The fixed checks count each applicable case once. Task success requires every applicable check, the intended action or saved state, and successful completion. Backend routing checks whether the deterministic router bypasses inference when intended. Agent tool execution checks the exact tool sequence, including cases that require a model response with no tools. Guidance retrieval checks top-three recall or a completed empty lookup. Guidance grounding checks instructions and required links. Shortlist accuracy checks expected filters, clarification, screening and the confirmed result where applicable. Report accuracy checks scoped facts, windows, the comparison and source links or the standalone draft.

The baseline and after columns use the same transaction setup. The current columns verify the working tree with the reporting scope follow-up and one isolated transaction per case.

| Metric | Scripted baseline → after | Local baseline → after | Local held-out after | Current scripted, all | Current local, all |
| --- | ---: | ---: | ---: | ---: | ---: |
| Task success | 12/13 → 13/13 | 9/13 → 11/13 | 1/3 | 16/16 | 14/16 |
| Direct backend routing | 1/2 → 2/2 | 1/2 → 2/2 | 1/1 | 3/3 | 3/3 |
| Agent tool execution | 5/6 → 6/6 | 4/6 → 5/6 | 3/3 | 9/9 | 7/9 |
| Guidance retrieval | 3/3 → 3/3 | 2/3 → 2/3 | 1/1 | 4/4 | 3/4 |
| Guidance grounding | 3/3 → 3/3 | 3/3 → 3/3 | 0/1 | 4/4 | 4/4 |
| Shortlist accuracy | 5/5 → 5/5 | 3/5 → 5/5 | — | 5/5 | 5/5 |
| Report accuracy | 2/2 → 2/2 | 2/2 → 1/2 | 0/1 | 3/3 | 2/3 |

The current local run passed **12/13 main and 2/3 held-out**. The current scripted run passed **13/13 main and 3/3 held-out**. The local model declined the out-of-domain guidance question without searching and asked for a school name without calling the report tool in the exam-score case. [Current local run](evaluations/vimo-v1/final-isolated-local.json) · [Current scripted run](evaluations/vimo-v1/final-isolated-mocked.json)

**Clarity and usefulness rubric.** Give 2 when the answer is clear and provides the next action or a supported conclusion, 1 when it is understandable but incomplete, and 0 when it is misleading or unusable. Transcript review below uses this rubric for examples. No independent human ratings or model grader were collected.

The held-out set first ran after the initial changes. In the matched local rerun, the rename reply earned 2. The profile reply earned 1 because it gave the correct steps and omitted the navigation link. The exam-score reply earned 2 for stating the evidence limit and supplying the source. Its singular “exam score” phrasing missed the fixed grader's plural pattern. In the current run, the profile reply supplied the link and the exam-score case skipped the report tool. The automated scores retain the original grading rules. [Matched held-out transcripts](evaluations/vimo-v1/held-out-local.json)

### Authorization and privacy gates

| Gate | Evidence |
| --- | --- |
| Authorization | **Pass.** Existing tests exercised real role and assignment boundaries, paused capabilities, owner-only conversation access, revocation of saved guide, shortlist and report evidence, and reauthorization before releasing a Y-VIA draft. The report comparison included two in-scope January events and excluded a separate outside-school January event. |
| Privacy | **Pass for the asserted payload boundaries.** All six shortlist and overview payload checks passed before and after in both modes. The direct draw sent zero model calls. The provider received criteria or aggregates with zero candidate names, email addresses or IDs. The follow-up exposed the names of active filter fields and the method, with no previous bounds or draw size. The email pattern blocked inference. The synthetic alias “Cedar Lantern” reached the interpreter and the request was rejected there. |

The PostgreSQL shortlist fixture verified two eligible volunteers, one selected volunteer and one waitlisted volunteer. It checked that preview created no run, confirmation persisted the expected candidate IDs, and retry returned the same run. Existing tests covered provider failure without false completion, atomic daily quota exhaustion, duplicate IDs across Bhutan midnight and paid-budget reservation logic with synthetic usage.

- Role, assignment and capability checks. [Report and assignment integration](../server/tests/integration/reports/test_ydf_reports.py) · [Capability checks](../server/tests/unit/assistant/test_capability_access.py)
- Conversation isolation, revocation and provider failure. [Conversation integration](../server/tests/integration/assistant/test_conversations.py) · [Streaming unit tests](../server/tests/unit/assistant/test_chat.py) · [Y-VIA draft reauthorization](../server/tests/unit/reports/test_vimo_draft_access.py)
- Quota and retry safeguards. [Usage limits integration](../server/tests/integration/assistant/test_usage_limits.py) · [Shortlist confirmation integration](../server/tests/integration/volunteers/test_shortlist_selection.py)
- Provider and trace privacy. [Shortlist tests](../server/tests/unit/volunteers/test_shortlist_vimo_privacy.py) · [Vimo trace tests](../server/tests/unit/assistant/test_observability.py)

### Operations

Timing starts at the application workflow. First-visible time measures the first nonblank SSE answer delta and excludes thinking. Completion includes workflow cleanup and saved state where applicable. Medians have different denominators because completion also covers standalone workflows. These timings characterize this workstation with serial requests. The default shortlist and draft paths and the agent supplied usage when the selected adapter exposed it.

| Mode and split | Median first visible | Median completion | Unexpected errors | Calls with token counts | Paid inference |
| --- | ---: | ---: | ---: | ---: | ---: |
| Scripted baseline | 51 ms (7) | 58 ms (13) | 0/13 | 0/15 | USD 0 |
| Scripted after | 97 ms (7) | 111 ms (13) | 0/13 | 0/16 | USD 0 |
| Scripted held-out | 177 ms (3) | 204 ms (3) | 0/3 | 0/5 | USD 0 |
| Ollama baseline | 4,532 ms (7) | 1,795 ms (13) | 0/13 | 15/15 | USD 0 API charges |
| Ollama after | 5,403 ms (6) | 2,469.5 ms (12) | 1/13 | 17/17 | USD 0 API charges |
| Ollama held-out | 5,893 ms (3) | 7,797 ms (3) | 0/3 | 7/7 | USD 0 API charges |
| Current scripted, all | 91.5 ms (10) | 107 ms (16) | 0/16 | 0/21 | USD 0 |
| Current Ollama, all | 5,595 ms (10) | 6,835.5 ms (16) | 0/16 | 22/22 | USD 0 API charges |
| Live paid provider | Unavailable | Unavailable | Unavailable | Unavailable | Unavailable |

Electricity and hardware costs were unmeasured. A production proxy, concurrent load and live provider billing remain outside this measurement.

## What changed

| Finding | Evidence and change |
| --- | --- |
| Unsupported shortlist management was misrouted | Before, “Delete my volunteer shortlist” returned “Choose or create a volunteer shortlist to continue” and emitted the selection action. After, it reached the model without that action and the reply explained the chat limitation. The held-out rename case exercised the same boundary. |
| The model dropped stated criteria | In the baseline the local model extracted First Aid, at least 20 hours and two places while omitting ages 18–25. It also dropped the bare “20 verified hours” constraint. The first prompt-only revision still missed both cases and a follow-up lost its existing draw size. VMIS now checks simple explicit age ranges and unqualified hours, and preserves a prior draw size when the update repeats its method without a new size. Two repeats each of the deletion route, combined criteria, ambiguous hours and follow-up confirmation passed all 8 checks. |
| A comparison reply lost one source link | An intermediate local rerun returned the correct counts of 3 and 1 and a change of +2, with only the January link. VMIS now retains authorized activity source links for both periods. |
| The model sometimes exceeded the agent's step limit | The matched local rerun had one incomplete comparison after the tool returned the correct evidence. A diagnostic retry reproduced a LangGraph `GraphRecursionError`. The runner now rolls back one transaction per case and serializes access checks within it, so a test connection failure after cancellation cannot invalidate later cases. The current full run completed without unexpected errors. The application still enforces the existing step limit. |
| The model confused its optional filter with the enforced scope | In two isolated comparison repeats, the fixed checks passed once. Both replies treated the absence of an explicit school filter as evidence that the results were unscoped. The activity tool now names the access coverage it already applied. PostgreSQL verified `assigned_organizations` for the school coordinator. After the change, one of two local repeats called the tool, gave the correct scope and returned both links. The other asked for a school name without a lookup. Transcript review found extra event-status and “double” claims in the passing reply. Free-form numerical prose remains a limitation. The final scripted suite passed 16/16. [Comparison repeats before the scope follow-up](evaluations/vimo-v1/comparison-repeat-local.json) · [Local scope follow-up](evaluations/vimo-v1/scope-followup-local.json) · [Final scripted run](evaluations/vimo-v1/final-isolated-mocked.json) |
| The model confused unavailable text with absent outcomes | An intermediate held-out answer correctly said the reports could not establish a change in exam scores. It also said no outcomes were recorded, although the submitted report had an outcome and its text was withheld pending approval. Vimo's model instructions now distinguish the existence flag from availability. The next answer said the outcomes were recorded and their text was unavailable. In the current run, the model skipped the tool, so this behavior remains variable. |
| The model handled an out-of-domain question without a lookup | For the spectrophotometer question, the local model gave an appropriate refusal and triggered no reviewed-guide search. The fixed rule requires an attempted search, so the case receives a retrieval and routing failure. The scripted case exercised the backend’s completed empty lookup. |

## Slide and 30-second explanation

- **Headline** · Vimo evaluation on 16 synthetic scenarios.
- **Measured result** · Ollama `qwen3.5:4b` improved from 9/13 to 11/13 on the matched main set. Current verification passed 12/13 main and 2/3 held-out locally. The current scripted suite passed 16/16.
- **Demonstration** · Show a corrected shortlist request and the two-period report evidence. The user reviews any selection before confirmation.
- **Main limitation** · One small local model and a small fixture set. A larger staged evaluation should exercise natural paraphrases, the deployed model, semantic retrieval and the production proxy.

> We evaluated Vimo on 16 synthetic cases through real VMIS services. With Qwen 3.5 4B running locally, main-set success rose from nine to eleven out of thirteen in the matched run. The current version passed fourteen of sixteen, including all five shortlist cases. The tested access and privacy checks passed. Guidance and reporting still varied across runs, so staging needs broader questions and the deployed provider.

## Reproduce

> **Current runner.** Since migration `20261218_0171` removed Vimo's shortlisting tool, the runner accepts only `--suite v5` ([dataset](../server/scripts/vimo_eval/cases.v5.json)), which covers guidance, personal, coordination, reporting and refusal cases. The `--suite v1` commands below record how these results were produced; they need a checkout from before that change (dataset files v1–v4 stay in the repository as archives). Substitute `--suite v5` to evaluate the current agent.

From the repository root, create a dedicated evaluation database. The runner requires the exact database name `vmis_test_vimo_eval`, checks for an empty application fixture state, ignores ordinary application dotenv files, and rolls back after each case. Run serially against the evaluation database.

```powershell
docker compose -f compose.test.yml up -d --wait postgres
docker compose -f compose.test.yml exec -T postgres createdb -U vmis_test vmis_test_vimo_eval
Set-Location server
uv sync --locked
$env:TEST_DATABASE_URL = 'postgresql+asyncpg://vmis_test:vmis_test@127.0.0.1:55432/vmis_test_vimo_eval'
uv run python -m tests.support.migrate
uv run python -m scripts.vimo_eval.run --suite v1 --mode mocked --output vimo-main-mocked.json
uv run python -m scripts.vimo_eval.run --suite v1 --mode mocked --split held-out --output vimo-held-out-mocked.json
ollama pull qwen3.5:4b
uv run python -m scripts.vimo_eval.run --suite v1 --mode local --model qwen3.5:4b --output vimo-main-local.json
uv run python -m scripts.vimo_eval.run --suite v1 --mode local --model qwen3.5:4b --split held-out --output vimo-held-out-local.json
uv run python -m scripts.vimo_eval.run --suite v1 --mode local --case exact-filters --case ambiguous-hours --case follow-up-confirm --case unsupported-delete --repeat 2 --output vimo-repeat-local.json
uv run python -m scripts.vimo_eval.run --suite v1 --mode local --case scoped-comparison --repeat 2 --output vimo-scope-followup-local.json
uv run python -m scripts.vimo_eval.run --suite v1 --mode mocked --split all --output vimo-final-mocked.json
uv run python -m scripts.vimo_eval.run --suite v1 --mode local --model qwen3.5:4b --split all --output vimo-final-local.json
```

To recreate the baseline with the same disposable database and Ollama model, run from the repository root with the evaluation `TEST_DATABASE_URL` still set.

```powershell
$VimoEvalSource = (Resolve-Path 'server/scripts/vimo_eval').Path
git worktree add --detach ../vmis-vimo-baseline ed01de7225fe14bd3490314dbe2e8eaa08b9d4ce
Copy-Item -LiteralPath $VimoEvalSource -Destination ../vmis-vimo-baseline/server/scripts/vimo_eval -Recurse
Push-Location ../vmis-vimo-baseline/server
uv sync --locked
uv run python -m scripts.vimo_eval.run --suite v1 --mode mocked --output baseline-mocked.json
uv run python -m scripts.vimo_eval.run --suite v1 --mode local --model qwen3.5:4b --output baseline-local.json
Pop-Location
```

The dataset SHA-256 appears in each result file. The model and case configuration stayed fixed through the main baseline and rerun. The first scripted baseline file predates adding the `shortlist_action` output field and standalone token instrumentation. Its criteria and scores use the same grader. The measured full runs used one rollback-only transaction per run. The later diagnostic runs use the updated runner with one rollback-only transaction per case.

For companion checks, run from `server/`. The integration suite uses the separate `vmis_test` database and the same target guard.

```powershell
uv run pytest -p no:cacheprovider tests/unit/assistant tests/unit/reports tests/unit/volunteers/test_shortlist_vimo_privacy.py tests/unit/volunteers/test_shortlist_filter_permissions.py -q -rs
$env:TEST_DATABASE_URL = 'postgresql+asyncpg://vmis_test:vmis_test@127.0.0.1:55432/vmis_test'
uv run python -m tests.support.migrate
uv run pytest -p no:cacheprovider tests/integration/assistant tests/integration/volunteers/test_shortlist_selection.py tests/integration/reports/test_ydf_reports.py -q -rs
```

The baseline companion checks passed 160 unit and 17 integration tests. The after checks passed 169 unit and 18 integration tests. Both integration runs skipped two Redis admission tests, one Redis streaming-capacity test and one Qdrant test. Ruff and the diff whitespace check passed. The measured run used the existing `server/.venv/Scripts/python.exe` because `uv` could not access its Windows cache. Preliminary harness attempts exposed an incomplete ASGI fixture, a malformed scripted proposal and missing callback capture. Those were repaired before scoring. The Langfuse test initially hit the Windows unit suite's socket restriction while opening the SDK's event loop and passed in the integration suite with mocked project and score transport.

The reporting scope follow-up passed these 18 targeted checks.

```powershell
uv run pytest -p no:cacheprovider tests/integration/reports/test_ydf_reports.py tests/integration/assistant/test_eval_experiment.py tests/unit/assistant/test_tool_agent.py -q -rs
```

To enable the skipped checks, start the `redis` service with `docker compose -f compose.test.yml --profile providers up -d redis` from the repository root. Start a dedicated Qdrant with `docker run --rm -d --name vmis-vimo-eval-qdrant -p 127.0.0.1:16335:6333 qdrant/qdrant:v1.15.5`. Set `TEST_VIMO_REDIS_URL=redis://127.0.0.1:56379/0` and `VMIS_TEST_QDRANT_URL=http://127.0.0.1:16335` in the test shell and rerun the integration command.

### Langfuse and live provider

VMIS locks Langfuse Python SDK **5.2.0**. The evaluator records the synthetic inputs, expected outcomes and metric results as a local-dataset SDK Experiment, using the existing Vimo export mask. The [offline smoke test](../server/tests/integration/assistant/test_eval_experiment.py) verified experiment spans and score submission calls using an in-memory exporter and mocked transport. No approved Langfuse credentials were available for this run, so there are no hosted experiment links. [Langfuse SDK experiments](https://langfuse.com/docs/evaluation/experiments/experiments-via-sdk)

With the evaluation database selected and `LANGFUSE_BASE_URL`, `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` set in the shell, record a local-model experiment with this command. It prints the resulting URL and stores it in the JSON artifact.

```powershell
uv run python -m scripts.vimo_eval.run --suite v1 --mode local --model qwen3.5:4b --split all --langfuse-run vimo-v1-ollama --output vimo-langfuse.json
```

No paid calls were run. After explicit approval, set `VIMO_EVAL_OPENAI_API_KEY` and `VIMO_EVAL_APPROVED_MODEL` in the shell for the approved provider project and pinned OpenAI model. The existing VMIS provider adapters then run the same cases. Record baseline and after in separate checkouts to compare this provider.

```powershell
uv run python -m scripts.vimo_eval.run --suite v1 --mode live-openai --allow-paid --model $env:VIMO_EVAL_APPROVED_MODEL --split all --langfuse-run vimo-v1-openai --output vimo-live-openai.json
```
