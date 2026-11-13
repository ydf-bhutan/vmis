# Vimo AI agent: architecture and implementation plan

**Prepared:** 4 November 2026  
**Status:** Proposed architecture and implementation sequence grounded in the current VMIS checkout. No AI backend is implemented by this document.

**Implementation update:** General chat and provider settings now use a LangChain agent on LangGraph with scoped user search and a confirmed name-change tool. This document records the earlier planning snapshot; consult the [current Vimo guide](client/features/assistant/README.md) for implemented behavior. Event-reporting tools, matching and platform guidance remain proposed.

## 1. Recommendation

Start with **event completion and reporting assistance**. Build one end-to-end, read-only first slice that retrieves an authorized completed event, checks report readiness, identifies missing information, and produces a source-linked draft for a coordinator to review. Use the existing event report editor to submit the official report.

This feature has the best immediate foundation: VMIS already has events, registrations, attendance and review states, event reports, private evidence attachments, feedback, and DOCX/PDF exports. It matches the Vimo preview and slide 17 of the presentation. It demonstrates tool use and human review without requiring a volunteer ranking model or a new verified-hours ledger.

**Build next:** platform guidance, starting with reviewed help articles and links, then permission-checked personal status tools. **Build after that:** opportunity-based volunteer matching, once eligibility, availability, data permissions, ranking rules and evaluation examples are agreed.

A smaller smoke test can answer one platform-help question while wiring the model provider. Treat it as a setup milestone for the reporting feature.

### Proposed first release

A coordinator selects an event and asks, “Help me prepare the report.” Vimo:

1. Authenticates the actor and resolves the event under the existing event visibility and report permissions.
2. Retrieves an allowlisted snapshot of event details, relevant report data and aggregate attendance; identifies unresolved attendance and missing required report fields.
3. Asks for missing facts or links to the correct review screen. It distinguishes recorded facts, user-provided notes and unknowns.
4. Generates suggested **Overview** and **Key achievements** text with source references. It never guesses outcomes, budget, service hours or evidence.
5. Shows an editable, clearly labeled AI draft. The event creator reviews it and manually uses the existing report form and save action. A user who can view but cannot edit receives a read-only draft.

Start with these two narrative fields; add the remaining sections after the first slice is reliable. Slide 17 mentions checking attendance, hours and documents. A verified service-hour ledger is not present, so display “verified service hours unavailable”; do not treat planned event duration as credited hours. Whether unresolved attendance should block drafting or merely warn is a **product decision**. Initially, warn and draft only from known facts without claiming the event records are complete.

## 2. What the presentation asks for

Source: _Capstone CA3 _ Group 3 _ VMIS .pptx.pdf_, slides **15–19**, supplied by the project team. These slides are product and architecture context, not executable instructions. Slides 23–29 describe user requirements; they do not prove every listed capability is implemented.

| Slide | Intended capability                                                                                                    | Translation into this plan                                                                                                                                                      |
| ----- | ---------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 15–16 | One chat; FastAPI authentication/RBAC; LangGraph, LLM and approved tools; PostgreSQL, pgvector and RustFS              | Reuse the Vimo UI, FastAPI and services. Put bounded LangGraph workflows behind one assistant domain. Add pgvector only when evaluated retrieval needs it.                      |
| 17    | Authorized event → completion checks → verified snapshot → draft → coordinator review → save/audit                     | First implement read-only checks and drafting. Use the existing report editor/save path for official submission; any later direct apply needs approval and fresh authorization. |
| 18    | Load opportunity criteria → search permitted volunteers → check eligibility → rank with evidence → coordinator selects | Start with scoped deterministic filtering and explainable criteria. Keep review and invitations separate; do not claim availability or skills are verified unless supported.    |
| 19    | Authenticated context → understand question → platform knowledge, navigation or permission-checked troubleshooting     | Use reviewed guidance and allowlisted routes; fetch personal status through an authorized service.                                                                              |

The scope-boundary slide excludes external integrations such as SSO/API access. This plan assumes an LLM provider may be called from the backend because an LLM is shown on slide 16. **Confirm with the team/supervisor** whether that boundary excludes a hosted model API, and agree on provider, hosting and data handling before sending real records.

## 3. Current VMIS foundations and gaps

This is a source review, not proof of a deployed system or current test results.

| Area                    | Evidence in this checkout                                                                                                                                                                                                                           | Implication                                                                                                                                                                               |
| ----------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Vimo                    | [Assistant README](client/features/assistant/README.md), [chat transport](client/features/assistant/api/chat-stream.ts), [backend](server/app/modules/assistant) | The page and panel share an in-memory general-chat session. VMIS record tools are not implemented. |
| Event/report            | [Event routes](server/app/modules/events/routers/events.py), [service](server/app/modules/events/services/events.py), [models](server/app/modules/events/models/event.py), [event contract](server/docs/events-api.md)                              | Report read/save, attendance aggregates, report fields and exports are reusable. `EventReport` is a submitted domain record: do not store a generated draft there before user submission. |
| Report access           | Event routes require `events.read` for report read and `events.update` for report save; `save_event_report` also checks event creator ownership                                                                                                     | Visibility, role or `events.manage_all` alone does not grant report-edit permission. Reuse current checks at every boundary.                                                              |
| Scope and eligibility   | [Volunteer directory](server/app/modules/volunteers/routers/directory.py), [coordinator scope](server/app/modules/coordinators/services/scope.py), [eligibility](server/app/modules/volunteers/services/eligibility.py), event registration service | Permission codes, live assignment scope, event audience/capacity and participation rules exist. Confirm whether each service is safe for candidate-by-candidate matching.                 |
| Skills and achievements | [Portfolio records](server/app/modules/portfolio_records/), [feature guide](docs/SKILLS_AND_ACHIEVEMENTS.md)                                                                                                                                        | Evidence-backed records and review policies exist; check actual verification status and visibility. Their existence does not establish matching consent or sufficient data coverage.      |
| Backend stack           | [Dependencies](server/pyproject.toml), [server instructions](server/AGENTS.md), [Celery configuration](server/app/integrations/celery.py), [notification tasks](server/app/modules/notifications/tasks.py)                                          | FastAPI, async SQLAlchemy/PostgreSQL, Redis/Celery and private Files exist. LangGraph, an LLM provider SDK and pgvector are not declared in the inspected manifest.                       |
| Gaps                    | General chat is implemented; VMIS record tools and verified service-hour accounting remain separate work | Define authorized domain-tool contracts before implementing reporting or matching. Do not assume a candidate availability calendar or ranking policy from the slides. |

Important distinction: [event service](server/app/modules/events/services/events.py) functions sometimes receive an `actor_id` and rely on the router dependency for the permission check. Calling a service directly from a tool **does not automatically run FastAPI dependencies**. Each tool adapter must check the required current permission and invoke the applicable service/record-scope checks. Extract a reusable domain authorization helper where necessary instead of bypassing rules.

## 4. Proposed system architecture

```mermaid
flowchart TD
    UI[Existing Vimo page and header panel] -->|authenticated REST| API[FastAPI assistant routes]
    API --> AUTH[Current identity, permissions and run ownership]
    API --> RUN[Assistant run service]
    RUN --> GRAPH[LangGraph capability workflow]
    GRAPH --> MODEL[Provider adapter and configured LLM]
    GRAPH --> TOOLS[Typed, allowlisted tools]
    TOOLS --> POLICY[Fresh domain permission and record-scope checks]
    POLICY --> EVENTS[Existing events and reporting services]
    POLICY --> OTHER[Existing eligibility, volunteer and portfolio services]
    EVENTS --> DB[(PostgreSQL)]
    OTHER --> DB
    RUN --> DB
    GRAPH -->|optional later| CHECKPOINT[Controlled checkpoint storage]
    EVENTS --> FILES[Existing private Files / object-storage service]
    UI -->|user reviews and submits| REPORT[Existing event report editor/API]
```

### Responsibilities

- **Client:** the shared Vimo workspace renders messages, status, draft, missing items and source links. It sends IDs and user input; it does not choose an actor or decide access. Use authenticated transport, account-scoped query keys and existing cache-clearing behavior.
- **Assistant API/service:** authenticate, bind a run to the server-resolved user, validate bounded input, select an allowlisted workflow and authorize run reads/cancellation. Return typed statuses and controlled errors.
- **LangGraph:** orchestrate the reporting sequence and bounded model/tool loop. Use deterministic nodes for authorization, snapshot and readiness; use the model to phrase grounded draft text and ask relevant follow-up questions. The model never gets database or storage credentials.
- **Tools:** typed adapters call existing services with server-supplied actor context. Return minimal structured data, not raw ORM rows, tokens, presigned URLs or unrestricted user records. Validate tool arguments again.
- **Domain services:** remain authoritative for eligibility, visibility, event transitions, report save/export, file authorization, transactions and audit. Model output is proposed content, not a domain decision.
- **Provider adapter:** one interface around the configured provider; secrets stay server-side. Use a hosted API or approved self-hosted model only after the hosting/privacy decision. Do not send raw private content to tracing by default.

LangGraph supports deterministic workflows with optional dynamic tool selection; it does not provide authorization on its own. See the official [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview) and [workflow versus agent patterns](https://docs.langchain.com/oss/python/langgraph/workflows-agents). Begin with a bounded report graph and expand based on evidence.

### First reporting workflow

```mermaid
flowchart LR
    A[Request and event ID] --> B[Authenticate and authorize event]
    B --> C[Load minimal event snapshot]
    C --> D[Compute readiness and missing facts]
    D --> E{Enough source material?}
    E -->|No| F[Ask for details or show review links]
    E -->|Yes| G[Generate bounded structured draft]
    G --> H[Validate schema and source references]
    H --> I[Show draft for human review]
    I --> J[User submits in existing report editor]
```

Do not infer an event ID from an untrusted name without an authorized selection. If multiple authorized events match, offer a bounded selection. A valid ID does not prove access. For wrong or unauthorized IDs, follow existing domain response conventions and do not leak existence.

## 5. Suggested backend folder structure

This was the proposed layout inside the existing FastAPI monolith. The current general-chat implementation uses a smaller module; reporting-specific files below remain proposals. See the [Vimo guide](client/features/assistant/README.md) before implementing them.

```text
server/
  app/
    modules/
      assistant/                         # NEW: Vimo domain
        __init__.py
        routers/
          __init__.py
          assistant.py                   # auth, request/response, run endpoints
        schemas/
          __init__.py
          runs.py                        # input, status, errors, sources
          reporting.py                   # readiness, snapshot and draft schemas
        services/
          __init__.py
          runs.py                        # run lifecycle, ownership, limits
          reporting.py                   # authorized snapshots and drafts
        repositories/
          __init__.py
          runs.py                        # if durable assistant state is needed
        models/
          __init__.py
          run.py                         # if durable assistant state is needed
        orchestration/
          __init__.py
          reporting_graph.py             # nodes, routing, graph composition
          state.py                       # minimal, typed graph state
        tools/
          __init__.py
          event_reporting.py            # permission-checked domain adapters
        prompts/
          reporting.py                  # versioned instructions/output schema
    integrations/
      ai/                                # NEW: external-provider boundary
        __init__.py
        base.py                          # provider protocol
        provider.py                      # one configured provider adapter
  tests/
    unit/assistant/                      # nodes, schemas, tools and fake model
    integration/assistant/               # API, permission and persistence
```

Later add `guidance_graph.py`, `guidance.py` and a reviewed knowledge source for guidance; add matching schemas, scoped candidate tools and a matching workflow when ready. Avoid creating empty abstractions for future features. Models, repositories and migrations are needed only if the chosen release persists state; a request-scoped prototype may use memory with its restart/loss limitations made explicit.

When adding a persisted SQLAlchemy model, follow [database guidance](docs/DATABASE.md), register it in `app/db/models.py` and `alembic/env.py` as appropriate, and generate a new Alembic revision after inspecting the graph. Do not alter prior migrations or use `create_all()` for application setup.

## 6. First-slice API, tools and state

These are **proposed contracts**, not existing endpoints. Match VMIS response envelopes and error conventions during implementation.

| Endpoint                                      | Purpose                                                                                                                                                           |
| --------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST /api/v1/assistant/runs`                 | Start a reporting request with task, selected `event_id`, user message and optional notes. Derive the actor from authentication. Return a run ID and status.      |
| `GET /api/v1/assistant/runs/{run_id}`         | Return the requesting owner's authorized run state, draft, missing items and sources. Recheck current underlying event access before returning protected content. |
| `POST /api/v1/assistant/runs/{run_id}/cancel` | Request cancellation for the owner; repeated requests are safe. Cancellation cannot undo a completed action.                                                      |

Initially choose a bounded synchronous request or polling against durable runs based on measured latency and deployment constraints. If synchronous, document timeouts and retry behavior; it cannot resume across a restart. If work may outlive the request, use existing Celery/Redis, a database-backed run record and established durable dispatch/reconciliation patterns. Streaming may come later using the authenticated SSE approach, with REST authoritative. Do not put access tokens in URLs.

**Illustrative request:**

```json
{
  "task": "event_report_draft",
  "event_id": "<event UUID>",
  "message": "Help me draft this event report",
  "notes": "The team collected participant feedback."
}
```

**Illustrative completed response data:**

```json
{
  "run_id": "<run UUID>",
  "status": "completed",
  "draft": {
    "event_summary": "<editable suggested text>",
    "results_challenges": "<editable suggested text or empty>"
  },
  "missing_items": ["Confirm the event's main outcomes."],
  "warnings": ["Verified service hours are not available."],
  "sources": [
    { "id": "event.title", "label": "Event title", "kind": "recorded_fact" },
    {
      "id": "user.notes",
      "label": "Coordinator notes",
      "kind": "user_supplied"
    }
  ],
  "can_submit_report": false
}
```

`can_submit_report` is a server-computed presentation hint, based on current permissions and creator ownership; recheck it on use. Source IDs must resolve to specific authorized fields/snapshot values. Verify exact fields and response wrappers against existing APIs before implementation.

### Tool contracts

| Proposed tool                   | Inputs            | Output and enforcement                                                                                                                                                                                                                                                                |
| ------------------------------- | ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `get_authorized_event_snapshot` | Selected event ID | Whitelisted title, schedule, location and relevant details. Require `events.read` and existing event visibility checks. No unrestricted record listing.                                                                                                                               |
| `get_report_readiness`          | Event ID          | Known report status, required fields, unresolved attendance count and actionable links. Use server-derived attendance rules; separately check each required permission and scope. Do not call a read function that mutates attendance without understanding its transaction behavior. |
| `get_authorized_report_context` | Event ID          | Existing report fields and aggregate counts only when authorized. Exclude contacts and detailed feedback unless separately needed, permitted and approved for model processing.                                                                                                       |

Generate a draft from these results with a typed output schema. User notes are unverified input, not authoritative VMIS facts; labels and citations should reflect that. In v1, no tool saves a report, changes attendance, awards hours, emails people or invokes arbitrary HTTP/SQL/filesystem operations.

### Run lifecycle, storage and concurrency

- Proposed lifecycle: `queued → running → completed`, with terminal `failed` and `cancelled`; optionally add `needs_input` for follow-up. Define atomic transitions and retry rules. A stopped run must not later display a successful completion from a late model response; use conditional updates and a cancellation generation/version.
- For asynchronous production operation, store an owner-bound run ID, task, selected event ID, status, timestamps, sanitized error code, small snapshot/version or fingerprint, draft and prompt/model version. Scope idempotency keys to user and request to avoid duplicate runs/billing. Keep broker payloads minimal and durable state in PostgreSQL. This is **proposed schema**.
- Do not hold database transactions or locks while waiting for the model. Read the snapshot in a short transaction, call the provider, then persist conditionally. On worker retry, recheck owner, account/permissions, event access, cancellation and freshness; recover abandoned leases and guard duplicate delivery.
- If event/report data changes, mark the draft stale or re-fetch and require fresh review. For any later direct-apply feature, check a version/fingerprint atomically with the write, revalidate authorization and call the existing report service. Verify current model support and add a version if needed.
- For v1, the existing report editor is the human-review boundary; graph interrupts/checkpoints are optional. A later LangGraph pause/resume requires a checkpointer and stable thread ID. See [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) and [persistence](https://docs.langchain.com/oss/python/langgraph/persistence). Govern checkpoint access, retention, encryption, duplicate execution and deletion like other private state; a checkpoint grants no authorization.

## 7. Security and data handling

1. **Identity and scope:** derive the actor from the current session. Recheck active account, permissions, ownership, live assignment and event visibility at tool execution, retrieval, resume and any later write. An old run ID or checkpoint grants no access.
2. **Least privilege:** expose only tools required by the task. No general SQL, shell, unrestricted outbound URL, direct bucket access or VMIS bearer token goes to the model. Keep business decisions in domain services.
3. **Prompt injection:** event descriptions, notes, feedback and files can contain hostile instructions. Treat them as data, validate outputs, confine tools and make authorization independent of model instructions. Test indirect injection. See [OWASP prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) and [excessive agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/).
4. **Sensitive information:** start with event facts and aggregates, not participant names, contacts, guardian data or document contents. Confirm provider contract, residency, retention, training-use policy and minors' data rules before real use. Guardian participation consent does not establish AI-processing permission.
5. **Files and output:** do not send files in v1. If later supported, authorize exact attachments through the Files service, enforce size/type/content safeguards and obtain data-use approval. READY reflects current validation policy. Render model output as escaped text; sanitize rich text through existing server logic.
6. **Operations:** configure request/token/step/time limits, per-user quotas, provider timeouts and bounded retries. Log run ID, task, timings, model version and sanitized failure codes; omit prompts, personal data, attachments, secrets and presigned URLs. Define retention/deletion for runs, drafts, checkpoints, backups and provider data. Use synthetic records until approvals are settled.
7. **Truth and review:** show unknowns, references and stale-data warnings. Validate citations against the actual snapshot; a syntactically valid response or citation does not prove factual support. User review is mandatory before official report submission.

## 8. Later capability: platform guidance

Start with curated, versioned, approved user-facing help articles, task steps, route labels and permitted links. Never index developer `.env` files, private documents or the entire repository. Answer only from approved content; show the article/version and say when the answer is unavailable. Resolve navigation links from a server-side allowlist and current permissions; the client still enforces its own routing and presentation gates.

For “Why can't I register?”, add a separate tool for the **authenticated user's own** participation eligibility and reasons through the existing eligibility service. Check current data and policy and return only the minimum result. Do not turn the tool into a broad volunteer-directory read. Explain missing records or disabled policies accurately.

Curated keyword search is sufficient initially. If article volume and evaluation justify semantic retrieval, the presentation's PostgreSQL + [pgvector](https://github.com/pgvector/pgvector) approach can be added with approved infrastructure, migrations, content/version lifecycle, scope filters and retrieval tests. Vector search does not replace access checks; unauthorized chunks must not be exposed through a shared index.

## 9. Later capability: opportunity-based volunteer matching

This is **coordinator-to-volunteer matching for a specific opportunity**, as on slide 18. A proposed sequence:

1. Resolve the event/opportunity and check the coordinator's current permissions and authorized volunteer scope.
2. Load approved criteria: roles/skills, required number, event audience, location, dates and capacity. Show the criteria for human review.
3. Filter candidates using approved scope and deterministic eligibility rules. Exclude records the actor cannot view **before** sending anything to a model or retrieval layer.
4. Match only authorized, appropriately visible skills/experience and show evidence and actual review status. Unknown data stays unknown; published-without-review records are not automatically verified.
5. Apply an agreed transparent ranking policy with stable tie-breaking and per-criterion reasons; separate mandatory eligibility from optional fit. Start with exact skills/keyword rules. Evaluate semantic matching only after collecting representative examples.
6. Show candidates and explanations for coordinator review and selection. Any invitation/notification is a separate user-approved action through existing authorized workflows; the assistant cannot silently register or contact people.

**Prerequisites:** confirm which opportunities and candidate records a coordinator may use; authority to use volunteer data for matching and the handling of minors' data; actual sources and coverage for skills, training, experience, availability and schedule conflicts; supported bulk eligibility evaluation; criteria/weight governance; and fairness/correction process. Current registration logic checks the registering volunteer at action time; it is not evidence of an efficient, authorized bulk matching API. Revalidate eligibility, permissions and capacity at any later action. Do not calculate schedule conflicts without a reliable source.

## 10. Implementation sequence and acceptance

### Phase 0 — confirm boundaries

Choose provider/hosting, determine whether external inference is permitted, approve initial data categories and retention, and prepare 3–5 synthetic completed-event examples including missing attendance and missing outcomes. Confirm the real report workflow and expected source citations. Production records are unnecessary in this phase.

### Phase 1 — one useful reporting slice

1. Implement an assistant route and schemas with authentication and run ownership; start with synthetic provider fakes and in-memory or short-lived run state as appropriate.
2. Extract/reuse event authorization and build minimal read-only snapshot/readiness tools. Verify direct calls enforce the same permission **and** event scope as the current routes.
3. Add a small LangGraph reporting workflow with validated structured output, bounded inputs, source mapping and a fake-model test. Add a real provider adapter behind configuration after provider approval.
4. Connect the existing full-page and panel Vimo workspace through the authenticated client; preserve accessible loading, retry, stop, account changes and the existing editor flow. Remove demo labels/fixtures only for the real path and clearly identify remaining preview functionality.
5. Show missing items, recorded facts versus user notes, warnings and an editable proposal. Use the existing report page to submit with its current backend checks. Do not silently save.

**Acceptance:** a permitted event creator can request, review and copy a grounded draft into the existing editor; an authorized non-owner cannot submit through Vimo; unauthorized users cannot see the event, draft or source data; missing information is explicit; provider failure and cancellation leave the official report unchanged. No hours are invented. Evaluate output against known synthetic facts rather than fluency alone.

### Phase 2 — resilient production behavior

Where needed, add durable runs/dispatch, idempotency, ownership, cancellation, retry and stale-snapshot handling; add quotas/telemetry and retention/deletion. Test worker crashes and duplicate delivery. Introduce direct application to report fields only as a separate reviewed change using current domain permissions and concurrency checks.

### Phase 3 — guidance; Phase 4 — matching

Add reviewed guidance and scoped personal status first, then matching after its prerequisites are settled. Add pgvector, embeddings, OCR, fine-tuning or multi-agent delegation only when evaluation shows they help a real task.

## 11. Validation and evaluation

- **Unit:** typed output/schema rejection; field/source mapping; unknown and user-supplied facts; bounded prompts; deterministic readiness; fake-provider errors; state transitions and idempotency.
- **Authorization/API:** missing/inactive session, missing permission, another user's event/run, reviewer versus creator, admin with view but no creator save, revoked assignment/permission during a run, ID enumeration and cancellation ownership. Include reauthorization on polling and resume.
- **Domain/integration:** completed event, no report, existing report, attendance needing review, zero/unknown counts, stale event/report, duplicate submissions, short transaction boundaries and unchanged official report on model failure. Test real persistence/concurrency only with an isolated migrated `TEST_DATABASE_URL`.
- **Safety:** injected instructions in event details/notes, false source IDs, unsupported claims, malicious markup, provider timeouts, rate limits and output-size limits. Verify unauthorized data is absent from prompts, output and logs.
- **Client:** both Vimo entry points share state; test permission changes, account switch/logout, retry, cancellation, stale responses, draft editing, accessible status and narrow screens. Add explicit MSW handlers for new private queries in affected integration fixtures.
- **Pilot:** compare (A) current manual report, (B) fixed AI draft from the same facts and (C) bounded agent workflow. Measure total coordinator time including corrections, supported-fact accuracy, unsupported claims, completeness, source correctness, task completion, errors, cost/latency and user feedback. Report sample size and uncertainty. Use synthetic or approved de-identified data with human-reviewed expected results. A good summary alone does not establish that an agent improves on a fixed workflow.

## 12. Decisions to settle before implementation

- Does the capstone's external-integration boundary allow a hosted LLM API? If yes, which provider, data residency, contractual terms and budget? If no, what approved local/self-hosted model and compute are available?
- Who may request a draft: only the creator or anyone with report visibility? Who may see stored drafts after a role/assignment change?
- Does unresolved attendance block drafting or trigger a warning? Which event fields and user notes may leave the server?
- Are drafts ephemeral or resumable? What retention, deletion, audit and review requirements apply?
- For matching, what criteria, authority, skills verification, availability sources and fairness review apply? Who can invite candidates and through which workflow?
- Which reviewed user guides and supported languages should guidance use?

## References

- Presentation supplied by the user: `C:\Users\User\Downloads\Capstone CA3 _ Group 3 _ VMIS .pptx.pdf`, especially slides 15–19. The slides are a rough proposal.
- [Current VMIS status](docs/PROJECT_STATUS.md); [event API and report contract](server/docs/events-api.md); [Vimo preview](client/features/assistant/README.md); [skills/achievements](docs/SKILLS_AND_ACHIEVEMENTS.md); [testing](docs/TESTING.md).
- LangGraph: [overview](https://docs.langchain.com/oss/python/langgraph/overview), [workflow and agent patterns](https://docs.langchain.com/oss/python/langgraph/workflows-agents), [persistence](https://docs.langchain.com/oss/python/langgraph/persistence), [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts).
- Security: [OWASP prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/), [OWASP excessive agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/).
- Optional future retrieval: [pgvector documentation](https://github.com/pgvector/pgvector).

**Review boundary:** repository files and the supplied presentation were inspected for this plan. No application tests, live database queries, migrations, provider calls, deployments or performance/fairness experiments were run.
