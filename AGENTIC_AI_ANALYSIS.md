# VMIS Agentic AI Analysis

**Scope:** source review of the checked-out VMIS implementation and test definitions. No tests were run for this report. “Completed” means implemented in this checkout, not independently verified as deployed or operational.

## Summary and status

| Capability | Status | Evidence / boundary |
|---|---|---|
| Vimo chat agent | **Completed** | LangChain `create_agent` on LangGraph, provider adapters, streamed responses, saved conversations, and explicit capability tools (`server/app/modules/assistant/agent/runner.py`, `tools.py`). |
| Platform guidance | **Completed** | Reviewed guide catalog with permission-filtered keyword and Qdrant semantic retrieval (`guidance/catalog.py`, `search.py`, `qdrant.py`). |
| Volunteer shortlisting | **Completed** | LLM-proposed criteria are resolved and validated by VMIS; preview, confirmation, saved results and PDF are implemented (`volunteer_shortlists/agent.py`, `intent.py`, `selection.py`). |
| VMIS report assistant | **Completed** | Scoped read tool returns report evidence and source links; model drafts in chat. Existing forms retain save/submit authority (`assistant/agent/tools.py`, `reports/assistant`). |
| Model-based candidate ranking | **Unimplemented** | The model does not score candidates or inspect rosters. The application filters eligibility and orders all eligible candidates or draws a limited set. |
| Automated AI quality evaluation | **Unimplemented** | Tests exist for behavior and controls, but there are no checked-in benchmark scores, model-quality metrics, dataset experiments or automated quality graders. |
| Event completion narrative workflow described in older plan | **Incomplete / superseded** | Vimo reporting is implemented for reports, but the earlier proposed event-specific completion checklist and source-linked event report draft are not evidenced as that exact workflow. |

## Architecture and integration

The assistant is a request-scoped agent: `stream_agent` builds a provider-backed chat model and LangGraph/LangChain agent for each request. Conversation persistence is separate; the graph itself retains no cross-request state. Authenticated tools receive bearer credentials and settings. Server services re-resolve the actor and permissions, apply scope checks, and return bounded data. The model has no database credentials or arbitrary SQL facility.

```mermaid
flowchart TD
    UI[Ask Vimo client] -->|bearer-authenticated SSE| API[Assistant router and streaming service]
    API --> STORE[(PostgreSQL conversations)]
    API --> AG[Request-scoped LangGraph agent]
    AG --> LLM[Configured provider adapter]
    AG --> GUIDE[search_platform_guides]
    AG --> SHORT[open_volunteer_shortlisting]
    AG --> REPORT[read_vmis_reports when enabled]
    GUIDE --> AUTH[Fresh identity and permission checks]
    AUTH --> RET[Reviewed catalog + Qdrant / keyword search]
    SHORT --> WF[Authorized shortlist UI and API]
    REPORT --> DOMAIN[Scoped report services and evidence]
    WF --> DB[(VMIS domain database)]
    DOMAIN --> DB
```

The assistant router/streaming path handles identity, conversation lifecycle and SSE. `assistant/agent/capabilities.py` routes explicit shortlisting requests before model invocation and checks current volunteer-read permission. `assistant/agent/tools.py` defines the tools; `runner.py` supplies instructions and streams model output. Reporting availability is injected through `Evidence`; report tool access is checked before and after evidence retrieval (`reports.assistant.get_report_access`, `report_access_is_current`). Source links are retained and checked when saved replies are reopened (see `assistant/services/evidence.py` and conversation tests).

Provider protocol adapters in `assistant/providers/gateway.py` support configured OpenAI Responses, Anthropic Messages, Gemini, Ollama and OpenAI-compatible streaming. Provider selection/settings and credentials are server-managed (`assistant/services/settings.py`, `credentials.py`). This is integration with existing VMIS permissions, reports, volunteer criteria/catalogs and persistence—not an independent decision system.

## Tools and workflows

| Tool / workflow | Implemented behavior |
|---|---|
| `search_platform_guides` | Authenticates, checks permissions, searches reviewed VMIS guides with keyword plus optional embedding/Qdrant retrieval, filters unauthorized or stale hits, and returns guide text and allowlisted routes. Keyword fallback exists when semantic search is unavailable. |
| `open_volunteer_shortlisting` | Emits a server-defined client action after checking current shortlist permissions. It opens the shortlist flow; it does not select people. Explicit selection requests can enter this flow without a general model call. |
| `read_vmis_reports` | When reporting is enabled, reads scoped activity/report evidence, comparisons, workflow status, Y-VIA and UPSHIFT reports, and administrator work-plan data. Calls are bounded; access is rechecked; outputs carry source links. The chat model can draft text from returned evidence but cannot save or submit reports. |
| Shortlist criteria workflow | `volunteer_shortlists.agent` runs a small StateGraph: reject common personal identifiers, ask the configured model for a strict structured proposal, resolve names against live catalogs, check permission/scope, validate criteria, and request clarification as needed. |
| Shortlist preview/apply | `selection.preview` reports eligible/selected counts and missing evidence; `selection.apply` re-evaluates a pool digest before and after locking, then persists the run, roster, audit event and confirmation. PDF/reporting is provided by the shortlist domain. |

```mermaid
flowchart LR
    U[User criteria] --> P[Privacy screen]
    P -->|allowed| M[LLM proposes structured filters]
    M --> R[Resolve catalog labels and validate permissions]
    R -->|unclear / unsupported| C[Ask clarification]
    R -->|valid| V[VMIS eligibility preview]
    V --> H[Human reviews criteria and count]
    H -->|confirm| D[Recheck current pool and criteria]
    D --> S[Rule-based all-selection or seeded draw]
    S --> DB[(Saved roster, run, audit and chat confirmation)]
```

Supported criteria include approved skills, verified participation-hour bounds, age, country, location, qualification, Organization / Institution and affiliation where permitted. Coordinator shortlisting has narrower supported criteria. Common names, contact details, IDs, dates and other patterns are screened before criteria are sent to the provider; this regex is a privacy filter, not complete personal-data detection. Proposed catalog labels are not trusted as identifiers: VMIS resolves them to current records.

## Conventional shortlisting comparison

The implemented system is a **hybrid criteria interface plus conventional selector**, not AI ranking. The model translates free text into proposed filters and supports clarification. Domain code enforces permissions and eligibility. `selection.evaluate` obtains the authorized candidate pool (limited to 5,000), calculates counts and a digest; `selection.apply` rechecks the digest and uses UUID order for “all” or an HMAC-SHA256-seeded draw for capacity-limited selection. A preview must be confirmed, and state changes invalidate the preview.

| Aspect | Current Vimo workflow | Conventional rule-based workflow |
|---|---|---|
| Input | Natural-language criteria translated by an LLM, then resolved/validated | User selects structured filters directly |
| Eligibility | VMIS deterministic filters and permission checks | Same VMIS filters and permission checks |
| Ordering | UUID order for all; seeded draw for a limited number | Can use the same ordering/draw policy |
| AI contribution | Convenience in interpreting criteria and follow-ups | None; requires manual filter entry |
| Ranking quality | No learned relevance score or ranking | No ranking score either |

The code establishes a UX difference, not improved selection quality. No verified head-to-head comparison, time-saving estimate, selection accuracy, fairness analysis or user study is checked in.

## Evaluation, metrics and test evidence

**Implemented operational observations:** stream completion logging records provider, outcome, elapsed time, time to first chunk and output size. Optional Langfuse tracing records selected chat/tool/retrieval or shortlist-step observations; provider-reported token usage may be recorded. Shortlist traces exclude raw chat, catalog values, roster data and PDFs. Tracing is observability, not a quality-evaluation harness. The client guide explicitly states the application does not create datasets, run dataset experiments or submit automated quality scores (`client/features/assistant/README.md`).

**Test cases present in source (not executed for this report):**

- Agent routing and tool behavior: `server/tests/unit/assistant/test_tool_agent.py` covers explicit shortlisting routing, permission denial, tool exposure, report-tool routing and capability events.
- Retrieval: `server/tests/unit/assistant/test_guidance.py` covers representative keyword queries, permission filtering, stale Qdrant points, invalid embeddings, keyword fallback and permission revocation. `tests/integration/assistant/test_guidance_qdrant.py` defines Qdrant integration coverage.
- Criteria interpretation/privacy: `server/tests/unit/volunteers/test_shortlist_vimo_privacy.py` defines cases for natural-language filter interpretation, catalog resolution, follow-up changes, ambiguous criteria, common personal identifiers, unauthorized filters and invalid model output.
- Eligibility/API: `server/tests/unit/volunteers/test_shortlist_filter_permissions.py` covers sensitive filters, Organization / Institution scope, candidate filtering and age validation. `server/tests/integration/volunteers/test_shortlist_selection.py` covers catalog resolution and persisted reviewed selection behavior.
- Authenticated chat/report/history: `server/tests/integration/assistant/test_conversations.py` includes report source/revalidation, shortlist capability/history and evidence revocation. Other assistant tests cover provider protocols, streaming, admission, cancellation, settings and tracing controls.

These tests assert bounded software behavior using fixtures, mocks or synthetic data; their existence does not establish they passed in this review, nor does it measure real-model answer quality. No result artifact, sample size, accuracy/precision/recall, retrieval relevance score, factuality rate, latency distribution, cost comparison or user outcome was located. Exact currently verified test results: **none** (tests were not run, as requested).

## Limitations and missing functionality

- **No AI benchmark:** no curated evaluation questions/expected outputs, repeat-run protocol, graders, dataset experiment or release threshold. Provider/model variability is therefore not characterized.
- **No validated retrieval-quality claim:** the guide search has semantic and keyword machinery and a configured similarity threshold, but no measured recall/precision or language coverage. README calls the threshold unevaluated.
- **No model ranking:** no candidate relevance scoring, learned ranking, availability inference or optimized matching. Skills/criteria depend on existing records and their verification state.
- **Privacy filter is partial:** it catches common identifier patterns but cannot ensure arbitrary free text contains no personal information. Data-handling and child-data implications still require governance; no compliance conclusion follows from code.
- **Provider dependence:** tool use depends on provider/model support; documentation notes some models do not support tool calling. Provider failures and unsupported interpretations can interrupt or narrow functionality.
- **Operational verification absent here:** source review does not verify current production configuration, Qdrant/index freshness, provider credentials, migrations, deployment health or end-to-end behavior with live models.
- **Earlier recommendations remain recommendations:** `VMIS_AI_FEATURE_RESEARCH_AND_RECOMMENDATIONS.md` and `VIMO_AI_AGENT_ARCHITECTURE.md` contain proposed evaluation and future scope. They are not evidence of completed work or results.

## Recommended evaluations (separate from implemented metrics)

1. **Shortlist interpretation:** create a reviewed, privacy-safe set of paraphrases, ambiguous cases, unsupported criteria and follow-ups. Measure exact/field-level criterion resolution, clarification appropriateness, unsupported-request handling and permission/privacy failure rate across repeated runs and supported providers.
2. **Retrieval:** label guide-query relevance by role and workflow; report Recall@k / nDCG@k and unauthorized-result rate for semantic, keyword and fallback modes, including representative English and Dzongkha usage where available.
3. **Selection parity and fairness:** compare AI-assisted criteria entry with direct structured filters using identical resolved criteria; verify resulting eligible sets are identical. Separately audit coverage and selection rates across approved groups for all/draw modes without treating parity alone as proof of fairness.
4. **Report assistance:** use source-grounded synthetic or approved de-identified tasks. Score claim-to-source support, omissions, unsupported claims, correct scope/period handling, and reviewer correction time. Compare checklist/template, fixed drafting and tool-using agent conditions.
5. **Reliability and operations:** across representative providers, measure successful completion, tool-call validity, p50/p95 latency, token/cost where available, cancellation recovery and safe failure under stale permissions, provider outage and changing source data. Predefine sample sizes, confidence intervals and release thresholds.

These evaluations need agreed success criteria and approved representative data; none of the proposed metrics should be read as a current result.
