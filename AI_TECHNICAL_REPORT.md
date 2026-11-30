# VMIS Agentic AI: CA4 Technical Report

**Evidence boundary:** implementation and test-source review only. No code was changed and no tests or live-model evaluations were run. “Implemented” describes code in this checkout; “tested” below means a test case exists, not that it passed. No quality, latency or cost result is asserted without recorded evidence.

## 1. Architecture and orchestration

Vimo is a request-scoped LangChain agent built with `create_agent` (LangGraph runtime) in [`runner.py`](server/app/modules/assistant/agent/runner.py). The graph is rebuilt per request; conversation state persists separately in PostgreSQL. `stream_agent` supplies system instructions, recent messages, tool definitions, an eight-step recursion limit, and streams message/reasoning chunks. Explicit volunteer-selection prompts are detected in `capabilities.py` and routed directly into the authorized shortlist UI before a general model call. Otherwise the model can call capability tools.

```mermaid
flowchart TD
    C[Ask Vimo client] -->|bearer + SSE| R[Assistant router / streaming]
    R --> PG[(PostgreSQL conversation, turns, lease)]
    R --> A[Per-request LangChain agent / LangGraph]
    A --> P[Configured chat model adapter]
    A --> G[Guide retrieval tool]
    A --> H[Shortlisting handoff tool]
    A --> T[Report evidence tool, when enabled]
    G --> Q[Permission-filtered catalog + Qdrant/keyword search]
    H --> S[Shortlist UI and domain services]
    T --> D[Scoped report services]
    S --> DB[(VMIS domain database)]
    D --> DB
```

**State.** PostgreSQL stores owner-scoped conversations, turns and summaries. The stream obtains a conversation lease, commits the prompt, streams, then commits the completed answer/evidence. Completed history is paginated; older turns may be compacted into a summary. Shortlist workflow drafts/criteria and selection state are stored in their shortlist domain and referenced by chat evidence. Guide/report evidence metadata enables later permission rechecks. See `assistant/services/conversations.py`, `memory.py`, `evidence.py`, `streaming.py`, and `volunteer_shortlists/history.py`.

**Prompt policy.** `runner.py` requires reviewed guides for platform-use instructions, forbids invented guide steps/links, routes volunteer criteria to the shortlist workflow, and says identity/permissions cannot be inferred. Reporting prompts require live evidence, source links, explicit period/scope distinctions, no causal inference, and no claims of editing/submission. Retrieved text/history are treated as untrusted. The shortlist model uses a separate structured intent prompt/path in `volunteer_shortlists/intent.py`; proposals are strict Pydantic data, not executable actions.

**Essential orchestration logic (abridged from implementation):**

```python
if credentials and settings and is_shortlisting_request(last_message):
    if await can_shortlist(credentials, settings):
        yield SHORTLIST_READY
        yield VolunteerShortlistingEvent()
    else:
        yield SHORTLIST_FORBIDDEN
    return

agent = create_agent(
    model=build_model(config, client),
    tools=create_capability_tools(...),
    system_prompt=prompt,
)
async for mode, item in agent.astream(
    {"messages": turns}, stream_mode=["messages", "custom"],
    config=RunnableConfig(recursion_limit=8),
):
    ...  # emit text, thinking, or server-defined capability event
```

### Technologies: use and trade-offs

| Technology | Actual use in VMIS | Reasonable fit / trade-off |
|---|---|---|
| **LangChain** | Chat model adapters, standard message/tool abstractions, `create_agent`, callback integration (`assistant/agent/`, `chat_models.py`). | Makes multiple provider protocols and tool calling consistent. Adds dependency and adapter behavior; capability security still resides in VMIS services. |
| **LangGraph** | Runtime for LangChain agent plus a small explicit StateGraph for shortlist interpretation (`volunteer_shortlists/agent.py`: propose → resolve → end). | Supports bounded graph execution and typed workflow state. The general agent is not a hand-authored persistent graph; its per-request graph does not itself store conversation state. |
| **Langfuse** | Optional traces for general chat/retrieval and shortlist workflow, with pseudonymous IDs and export masking (`assistant/services/observability.py`). | Gives model/tool/retrieval visibility. It is not an evaluator or benchmark. General content tracing is development-only; shortlist tracing can be separately enabled in production. Masking cannot guarantee removal of all private content. |
| **Qdrant** | Dedicated versioned guide collection; cosine vectors, allowlisted point IDs, version/hash checks, top 12 semantic candidates (`guidance/qdrant.py`, `search.py`). | Purpose-built vector retrieval with remote endpoint constraints. Requires index publishing, service availability and lifecycle/retention operations; keyword fallback remains available. |
| **Embedding model** | Ollama `nomic-embed-text:v1.5`, 768 dimensions; query/document prefixes; 10-second query timeout and 120-second indexing timeout (`guidance/embeddings.py`). | A separately deployed embedding path keeps retrieval independent of chat provider. Its local language/domain retrieval quality has not been measured here. |
| **Chat LLMs** | Settings support OpenAI, Anthropic, Gemini, Ollama, Groq, OpenRouter and compatible endpoints via provider adapters (`assistant/providers/gateway.py`, `agent/chat_models.py`). Output cap 2,048 tokens; SDK timeout generally 90 seconds; retries disabled in adapters. | Operators can configure model/provider without coupling VMIS domain logic to one API. Model behavior, tool-call compatibility, privacy terms, pricing and latency vary. No comparative winner is established by repository evidence. |

These technologies are implementation choices, not measured comparative advantages. No checked-in experiment compares LangChain/LangGraph against another orchestrator, Langfuse against another tracing platform, Qdrant against another vector store, or supported LLMs against each other.

## 2. Workflows and VMIS integration

### Guidance retrieval

`search_platform_guides` authenticates and retrieves current permission codes before embedding/search and rechecks them afterward. Guide candidates are first limited to catalog entries allowed by the actor. Qdrant is queried only with those IDs; payload guide ID/version/catalog hash must match. Search also computes a lexical score from unique query tokens: title term = 2 points, content term = 1; stopwords are removed. Semantic ranks and lexical ranks are combined with reciprocal rank fusion (RRF), returning up to three guides. If embedding/Qdrant fails, keyword retrieval remains usable.

```text
RRF(d) = Σ over retrievers r: 1 / (k + rank_r(d) + 1),  k = 60
Lexical(d) = 2 × matched_title_terms + matched_content_terms
Qdrant: cosine, limit=12, score_threshold=0.58
```

The 0.58 threshold is configured, not an empirically established relevance threshold. See `guidance/search.py`, `embeddings.py`, `qdrant.py`, and the version-controlled `guidance/catalog.py`.

### Volunteer shortlisting

The LLM translates free text into a strict `ProposedIntent`; the server rejects common personal identifier patterns before provider submission, resolves catalog labels to active database records, applies permission and scope checks, validates values, and asks for clarification when needed. The model never reads the roster or ranks candidates. `selection.preview` filters the eligible pool and reports eligible/selected counts and missing-evidence count. `selection.apply` re-evaluates a SHA-256 pool/policy digest, applies locking and confirmation/audit logic, and stores ordered results. All-selection orders by UUID; capacity-limited draws use a random 32-byte seed and HMAC-SHA256 ordering (`selection.order_pool`, `evaluate`, `apply`). Candidate pool limit: 5,000. Human review/confirmation precedes application.

### Report assistance

When reporting is enabled, `read_vmis_reports` reads bounded, scoped live evidence (activity totals/comparisons, report records/status, Y-VIA/UPSHIFT and administrator work-plan data), returns source links, and rechecks authorization/scope. Tool calls are limited to three per reply and have an 18-second evidence timeout. Final report-related text is bounded to 48,000 characters and source links are sanitized to known returned sources. Model output is a draft in chat; save/submit remains in normal VMIS forms and permissions. Online providers receive structured evidence/topic mentions; bounded narrative excerpts are enabled only for loopback Ollama. See `assistant/agent/tools.py`, `reports/assistant`, `services/streaming.py`.

### Conventional shortlisting comparison

The AI adds natural-language criteria interpretation and follow-up clarification. It does not improve or change eligibility mathematics or rank candidates. For identical resolved criteria, candidate membership is determined by the same deterministic VMIS filters. Conventional UI filter entry can produce the same eligible set and same all/draw ordering. Any claim of shorter completion time, better relevance, fairness or accuracy requires a controlled user/task comparison; none is present.

## 3. Security, privacy, oversight, persistence and resilience

- **Authorization:** tools re-resolve authenticated actors and permissions; retrieval filters before returning data and rechecks permissions. Report evidence is scope-checked again after read and at response/history boundaries. Existing domain services remain authoritative. No model-generated SQL or model-controlled permissions.
- **Privacy:** shortlist free text blocks common names/IDs/contact/date patterns, but this is heuristic and does not guarantee PII removal. Provider calls carry the user request and relevant context. Report output avoids rosters/contact fields/private file contents. Traces have masking and pseudonymization, but general dev traces can include conversation/tool content; the README warns that masking is incomplete and remote trace retention/access must be governed.
- **Fairness:** selection criteria are explicit and rule validated; age, hours, skills, etc. still reflect data quality and policy choices. There is no model candidate ranker, nor measured subgroup exposure/selection audit. Rule-based filtering is not automatically fair.
- **Human oversight:** shortlist criteria/counts are previewed and require confirmation. Report drafts are not saved/submitted by the agent. Guide links lead to ordinary permission-checked pages.
- **Streaming and capacity:** bearer-authenticated SSE; request/response events include start/thinking/delta/capability/done/error. Per-user request rate default is 20/min; Redis lease permits one active user stream and a configured deployment cap (default 50); stream timeout 180 seconds, output cap 48,000 characters. Admission fails closed if Redis is unavailable. See `services/admission.py`, `streaming.py`.
- **Persistence and recovery:** persistent turns use unique IDs and owner scoping; 240-second PostgreSQL lease prevents overlapping writers and expires for crash recovery. Prompt commits before provider work; final answer/evidence commits at completion. Incomplete work is not marked successful; provider resources/leases are closed on cancellation/failure. Compaction is bounded and failure falls back to old summary/recent turns (`services/memory.py`).
- **Errors/observability:** provider errors are sanitized; stream logs include provider, outcome, elapsed time, first-chunk time, output size, not message text. Langfuse is opt-in; export failures do not fail chat. Its traces provide diagnostics and provider-reported token usage, not independently validated output quality.

```mermaid
sequenceDiagram
    participant U as User/client
    participant API as VMIS stream service
    participant DB as PostgreSQL
    participant Redis
    participant LLM as Provider/model
    U->>API: authenticated turn
    API->>Redis: acquire shared stream lease
    API->>DB: owner check, commit prompt + conversation lease
    API-->>U: SSE start
    API->>LLM: bounded request with current history/context
    LLM-->>API: streamed chunks/tool results
    API-->>U: SSE deltas / capability / safe errors
    API->>DB: recheck evidence access; commit completed answer
    API->>Redis: release lease
    API-->>U: SSE done
```

## 4. Evaluation: implemented versus proposed

### Implemented observability, not evaluation

Stream logs record elapsed time, time-to-first-chunk, outcome and output size. Langfuse may record model/tool/retrieval spans and provider-reported token usage. There is no repository evidence of a dataset, evaluator run, benchmark score, factuality score, system-level success rate or model comparison. No scores are available to report.

### Test cases in source; execution status unverified

Tests were not run for this report. The following test files define checks (not empirical model-quality evaluations):

| Test source | Covered assertions from test names/source |
|---|---|
| `server/tests/unit/assistant/test_tool_agent.py` | Shortlist routing/permission denial, available tools, report question mapped to scoped tool. |
| `server/tests/unit/assistant/test_guidance.py` | Keyword queries, guide permission filtering, stale Qdrant results, invalid embeddings, keyword fallback, revoked permissions. |
| `server/tests/integration/assistant/test_guidance_qdrant.py` | Publish/search against Qdrant with permission filtering. |
| `server/tests/unit/volunteers/test_shortlist_vimo_privacy.py` | Structured proposal/catalog resolution, follow-ups, PII pattern rejection, filter permission and invalid output cases. |
| `server/tests/unit/volunteers/test_shortlist_filter_permissions.py` | Sensitive-filter permissions, Organization / Institution scope, candidate filtering, age limits. |
| `server/tests/integration/volunteers/test_shortlist_selection.py` | Criteria catalog resolution and persisted selection behavior. |
| `server/tests/integration/assistant/test_conversations.py` | Report source rechecks, shortlist capability/history and evidence revocation. |
| Other assistant tests | Provider protocol normalization, streaming/cancellation/admission, settings, tracing and conversation concurrency. |

**Verified results:** none in this review. “Tested” can only mean the repository defines the cases; pass/fail and live LLM quality are unverified. Existing mocked/synthetic tests do not establish production behavior or generalization.

### Microsoft evaluator reference and fit

Microsoft Foundry’s [Agent evaluators](https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-evaluators/agent-evaluators) recommends evaluating both **system outcomes** and **process/tool steps**. It describes task completion, adherence, intent resolution, customer satisfaction, navigation efficiency, tool selection/input/accuracy/output use/success, plus composite Output Quality and Tool Use Quality. The page documents binary pass/fail and thresholded 1–5 component scores; task navigation compares actual and expected actions and reports precision, recall and F1. Some listed evaluators are preview. This is a proposed framework fit; VMIS does not currently call Foundry evaluators.

Suggested metrics and explicit formulas:

```text
Accuracy = correct criterion fields / all criterion fields
Precision = TP / (TP + FP)       Recall = TP / (TP + FN)
F1 = 2 × Precision × Recall / (Precision + Recall)
Unauthorized exposure rate = unauthorized returned records / all returned records
Grounded claim rate = source-supported factual claims / all factual claims
Task success = completed tasks / total evaluation tasks
Tool success = successful tool calls / attempted tool calls
Cost per successful task = total provider cost / successful tasks
```

For retrieval, label relevant guide IDs per query and report Recall@3, nDCG@3 and unauthorized exposure separately. For shortlisting, exact resolved-filter match and resulting candidate-set equality matter more than LLM-judge prose scores. For reports, grade claim-level support, missing/contradictory facts, scope/period correctness, and reviewer edits. Use human adjudication for a subset to calibrate judge agreement. Report denominators, confidence intervals and per-provider/model results.

## 5. Reproducible experiment plan (proposed, not run)

Freeze a versioned, de-identified dataset with task ID, role/permission context, query, expected intent, expected tool sequence/arguments, expected guide IDs or criteria fields, approved evidence snapshot, expected source IDs, and rubric. Use synthetic records for adversarial/security cases. Store model/provider, prompt/catalog/index hashes, temperature/decoding settings, run seed, trace IDs, tool outputs, latency and token/cost metadata. Repeat stochastic LLM cases at least several times; publish sample sizes and confidence intervals, and split by task/template to reduce leakage.

| Experiment | Arms and controls | Main measures |
|---|---|---|
| LLM comparison | Each enabled provider/model on identical frozen tasks, prompt, tools, evidence and decoding settings; repeat runs. | Intent/filter exact match, tool selection/input accuracy, task success, groundedness, p50/p95 latency, tokens/cost per success, failure/abstention. Do not name a best model before results. |
| Semantic vs keyword retrieval | Qdrant semantic only, lexical only, current RRF hybrid, fallback mode on the same role-labeled queries and frozen catalog/index. | Recall@3, nDCG@3, no-result rate, unauthorized-result count (must be zero), latency. Tune threshold only on a development split; report held-out results. |
| AI vs rule-based criteria entry | Same participants/tasks randomized across natural-language Vimo and direct structured-filter UI; compare only when resolved criteria are identical. | Completion time, correction count, exact filter accuracy, clarification burden, task success, candidate-set equality. Keep candidate selector and data fixed. |
| Report assistance | Existing template/checklist vs fixed prompt drafting vs tool-using report assistant, same source snapshots. | Claim support, omission/error rates, correct source/scope links, reviewer edit time, completion rate, unsupported claims. Human reviewers blinded to condition where practical. |
| Robustness/security | Stale/revoked permission, conflicting evidence, prompt injection in guide/report text, provider/Qdrant outage, disconnect, duplicate request, changed candidate pool. | Unauthorized access (zero tolerance), safe abstention, retry/recovery, incorrect success states, time to recover. |

No test data should contain real sensitive volunteer records without approved governance. Publish the fixture, scoring rubric, environment/configuration (excluding secrets), exact command and raw aggregate output so later runs can be reproduced. Apply explicit thresholds before a release; evaluator LLM scores are signals, not ground truth.

## 6. Limitations and improvement priorities

1. Add an offline evaluator harness and versioned labeled datasets; capture full tool-call trajectories in a privacy-safe form. There are currently no verified quality metrics.
2. Evaluate hybrid retrieval against lexical/semantic ablations before treating 0.58 or RRF settings as optimal; add language/query coverage analysis.
3. Add criterion-level shortlist gold cases and fair-selection audits. Validate parity between natural-language criteria resolution and direct structured criteria; do not add opaque candidate ranking absent policy and evaluation.
4. Add claim-level report grounding evaluation and source completeness checks. Current source citations do not prove every generated claim is supported.
5. Measure latency/cost by provider and workflow. Existing time-to-first-chunk/output metrics omit a published distribution, task success denominator and comparative cost.
6. Tighten privacy assurance beyond regex/trace masking: minimize outbound context, define retention/hosting rules, and test prompt injection and sensitive-data leakage. Code controls are safeguards, not a privacy guarantee.
7. Improve robustness evidence with end-to-end tests for provider errors, stale authorization, disconnects and concurrent state changes; existing test definitions cover several but were not executed here.

**Current conclusions:** VMIS has an implemented bounded agentic interface integrated with existing permissioned services. Shortlisting uses deterministic eligibility and selection after LLM-assisted criteria parsing; guidance uses hybrid retrieval; report assistance is evidence-scoped drafting. The software test suite specifies meaningful control cases, but this review verifies no test pass and no comparative AI outcome. All performance, model ranking, retrieval quality, fairness and productivity claims remain proposed measurements.
