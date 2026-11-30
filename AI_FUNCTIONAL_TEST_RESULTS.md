# VMIS Agentic AI Functional Test Results

**Run scope:** VMIS backend assistant and volunteer-shortlisting unit/integration tests plus frontend assistant/shortlisting unit tests. Tests ran against mocks/synthetic fixtures and the repository’s disposable PostgreSQL, Redis and Qdrant services. No implementation code was changed. Coverage is test instrumentation, not a quality metric.

## Results at a glance

| Layer / unique test scope | Passed | Failed | Skipped in final result | Test time |
|---|---:|---:|---:|---:|
| Backend unit: assistant + shortlist privacy/filter/deletion (123) | 123 | 0 | 0 | 5.97 s |
| Backend integration: assistant, shortlist selection, report drafting and shortlist domain cases (23 unique) | 22 | 1 | 0 | 47.33 s* |
| Frontend unit: assistant + volunteer shortlisting (39) | 39 | 0 | 0 | 3.51 s |
| **Unique tests (185)** | **184** | **1** | **0** | **56.81 s** |

\*Backend integration duration sums pytest-reported durations: the assistant/selection run (5.97 s), report/shortlist domain run (41.28 s), and separately enabled Qdrant test (0.08 s). The test command for the failed case was rerun once and failed again in 0.32 s. These are pytest test durations, not setup/migration or total wall-clock time.

The first integration run reported **15 passed, 1 failed, 1 skipped**. The skipped case was the opt-in Qdrant integration due to missing `VMIS_TEST_QDRANT_URL`; I then started a disposable Qdrant on its required loopback port and that same test passed. Therefore the final unique-case total has no skip. The Ollama protocol-streaming failure reproduced on an isolated rerun.

## Feature coverage and actual outcomes

### Backend unit tests — 123 passed

Command: `uv run pytest tests/unit/assistant tests/unit/volunteers/test_shortlist_vimo_privacy.py tests/unit/volunteers/test_shortlist_filter_permissions.py tests/unit/volunteers/test_shortlist_deletion.py --cov=app.modules.assistant --cov=app.modules.volunteer_shortlists --cov-report=term-missing -q`

| Feature | Test cases exercised |
|---|---|
| Agent/provider orchestration (`test_agent.py`, `test_tool_agent.py`, `test_chat_models.py`) | Provider-specific graph construction/streaming, reasoning vs answer, sanitized failures, cancellation cleanup, credential serialization, explicit shortlisting routing and denial, reporting-tool routing, tool availability, and Qwen/Ollama reasoning behavior. |
| Chat/API stream (`test_chat.py`, `test_providers.py`, `test_runtime.py`) | Authenticated incremental events, SSE graph success/failure, admission failure, lease loss, disconnect cleanup, settings changes, provider stream normalization/truncation and error sanitization. |
| Guidance (`test_guidance.py`) | Guide links, representative keyword matches, permission and stale-index filtering, embedding validation, keyword fallback, safe Qdrant endpoint requirements, index publication and revocation recheck. |
| Observability (`test_observability.py`) | Opt-in/configuration gates, secret/signed-URL masking, sanitized trace behavior, guide retrieval nesting and graceful callback failure. |
| Shortlist intent/privacy (`test_shortlist_vimo_privacy.py`) | Structured filter proposals/catalog resolution, common identifier rejection, follow-up edits, ambiguous skill/hours, permission bypass attempts, invalid model outputs and multiple provider proposal adapters. |
| Shortlist policy/deletion (`test_shortlist_filter_permissions.py`, `test_shortlist_deletion.py`) | Sensitive filter permissions, Organization / Institution scope, candidate filtering, age ranges, ownership/version checks and rollback on audit failure. |

**Outcome:** 123 passed, no failures or skips; pytest reported 5.97 s. These are mostly synthetic/mock-boundary tests and do not measure live-provider answer quality.

### Backend integration tests — 22 passed, 1 failed

Commands covered:

- `tests/integration/assistant/` plus `tests/integration/volunteers/test_shortlist_selection.py` using disposable PostgreSQL and Redis.
- Selected report and domain shortlisting cases in `tests/integration/reports/test_ydf_reports.py` and `tests/integration/events/test_event_workflows.py`.
- `tests/integration/assistant/test_guidance_qdrant.py` against disposable Qdrant.

| Feature | Actual result |
|---|---|
| Settings/provider credentials (`test_settings.py`) | Settings authorization/version/audit, encrypted write-only keys, provider switching and mock-provider auth/stream cases passed except the Ollama protocol server case below. |
| Conversations/report evidence (`test_conversations.py`) | Live-source report tool/history rechecks, shortlist capability persistence/recheck, conversation compaction/evidence revocation and lease/concurrent-writer behavior passed. |
| Admission/capacity (`test_admission.py`, `test_streaming_capacity.py`) | Redis shared limit/stale lease and concurrent SSE capacity/cancellation cases passed with disposable Redis. |
| Qdrant (`test_guidance_qdrant.py`) | Initially skipped without its opt-in URL; passed after running against a temporary isolated instance. It verified upsert repeatability and permission-filtered semantic retrieval. |
| Shortlist domain (`test_shortlist_selection.py`, selected event workflow tests) | Criteria catalog resolution, persisted reviewed selection, shortlist owner scope, coordinator scope, approved skill/verified-hour filters, current location/membership, age and qualification filters passed. |
| Y-VIA report draft (`test_ydf_reports.py`) | Report endpoint evidence and mocked-provider draft behavior passed, along with scoped report workflow assertions. |

**Reproducible failure:** `tests/integration/assistant/test_settings.py::test_chat_streams_from_a_real_local_ollama_protocol_server` failed twice. It expected SSE text chunks `live` and ` stream`, but received `start` followed by the sanitized error “The response could not be completed. Please try again.” The test’s local mock server logged `ConnectionResetError: Connection lost` while draining a response chunk. The failure was reproduced with the test isolated; the surfaced application log was `vimo_stream_unexpected_failure provider=ollama`. The underlying exception is hidden by the application’s sanitized stream error, so this run does not establish its root cause.

### Frontend unit tests — 39 passed

Command: `pnpm test:unit features/assistant features/volunteer-shortlisting`

Eight files passed, covering assistant SSE parsing, assistant hook/conversation state, Markdown links/actions, shortlist API and shortlist page/form/selection/Vimo criteria flows. No failures or skips; Vitest reported 3.51 s. A second coverage-instrumented invocation also passed the same 39 tests in 3.22 s; it is not counted again in the unique-test totals.

No dedicated client integration-test files for assistant/Vimo/shortlisting were found under `client/tests/integration/`; the executed frontend evidence is unit tests only.

## Coverage

- **Backend:** pytest-cov reported **82% total coverage** across `app.modules.assistant` and `app.modules.volunteer_shortlists` after the selected backend unit/integration runs (including the failing test’s executed code). The report contained 2,782 statements and 812 branch arcs; the aggregate figure is coverage.py’s branch-aware `Cover` column, not a model-quality score. Coverage is scoped to those two packages, not the full backend.
- **Frontend:** V8 reported **51.81% statements, 49.56% branches, 43.75% functions, 53.06% lines** for assistant and volunteer-shortlisting source files included in the coverage override. UI pages/workspaces not directly exercised account for some uncovered code. This is feature-scoped instrumentation, not whole-client coverage.

## Environment and reproducibility notes

The documented test setup was used: `compose.test.yml` disposable PostgreSQL/Redis, guarded `TEST_DATABASE_URL` on local port 55432, `TEST_VIMO_REDIS_URL` on local port 56379, and temporary Qdrant on local port 16335. The isolated PostgreSQL database was migrated using `python -m tests.support.migrate` before integration tests. All temporary containers were stopped/removed after execution. The initial uv cache permission issue was resolved by using a task-scoped cache under `/private/tmp`; it did not affect test results.

Client test command was run from `client/`; backend commands from `server/`. No production database, live LLM account, or real user/volunteer data was used. The local Ollama protocol test uses a synthetic local HTTP server; it is not a real Ollama model evaluation.

## Interpretation

The unit and integration suites verify meaningful workflow, permission, persistence, retrieval, provider-adapter and failure-handling behaviors. The sole observed failed test concerns local Ollama protocol streaming and reproduced twice. These results do not measure real-model accuracy, groundedness, cost, fairness, semantic retrieval relevance or AI-assisted versus manual user performance.
