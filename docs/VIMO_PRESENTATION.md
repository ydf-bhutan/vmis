# Vimo presentation guide

**Vimo is the artificial intelligence (AI) assistant in the Volunteer Management Information System (VMIS).** It helps people find reviewed platform instructions, follow their own events, hours and notifications, summarize the events they coordinate, and turn authorized reporting evidence into an explanation or draft. VMIS checks who can access the data, and a change runs only when the user confirms Vimo's offer.

## What an AI agent is

An AI agent uses a language model to interpret a request and can call tools to complete part of the task. The **model** interprets language and generates text. A **tool** is a specific function the application makes available, such as searching approved guides. In Vimo, the backend defines the tools, checks access, and decides how their results can be used.

## Why VMIS uses Vimo

VMIS supports the Bhutan Youth Development Fund (YDF) and Young Volunteers in Action (Y-VIA). People can ask how to use the platform in their own words. Volunteers can ask about their own events, hours, certificates and notifications, and coordinators can ask about the events they manage or about programme activity without first knowing which filters or reports to open. One conversational agent is sufficient for these related tasks. It calls specialized services that already know the VMIS rules for events, volunteers, reports, and approvals. [VMIS project context](PROJECT_CONTEXT.md) · [Vimo agent runner](../server/app/modules/assistant/agent/runner.py)

## Architecture and request flow

```mermaid
flowchart TD
    user["Signed-in user"] --> ui["Next.js dashboard · Ask Vimo"]
    ui --> api["FastAPI · Authentication, permissions and usage checks"]
    api -->|"Streamed reply"| ui
    api <--> redis[("Redis · Active request limits")]
    api <--> db[("PostgreSQL · VMIS records, chat and usage")]
    api --> agent["LangChain and LangGraph · Conversational agent"]
    api --> workflow["Action confirmation and Y-VIA draft endpoints"]
    agent <-->|"Model calls and tool requests"| model["Configured language model"]
    agent --> guides["Knowledge Base search"]
    guides --> catalog["Published documents and VMIS guides · PostgreSQL"]
    guides <--> retrieval["Ollama embeddings and Qdrant search"]
    agent --> reports["Scoped report evidence"]
    reports --> db
    agent --> personal["Personal and coordination tools"]
    personal --> db
    agent -.->|"Offers a change for confirmation"| ui
    workflow -->|"Draft text"| model
    workflow -->|"Rechecks access, then runs the confirmed change"| db
```

The dashboard sends an authenticated request to the FastAPI backend. Chat replies arrive incrementally through **Server-Sent Events (SSE)**. The agent can request a tool while generating a reply. A tool that would change a record only stores an offer and shows it as a card; the change runs when the owner confirms it through a separate endpoint. The confirmation and reporting endpoints also enforce their own access and usage checks. [Chat API](../server/app/modules/assistant/routers/chat.py) · [Action API](../server/app/modules/assistant/routers/actions.py) · [Streaming service](../server/app/modules/assistant/services/streaming.py)

## Capabilities and tools

| Agent tool                    | What it does                                                                                                                                                                                                 |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `search_knowledge_base`       | Searches the documents staff published and the guides to VMIS, limited to what the user may see. VMIS runs it itself when the model replies without looking anything up. |
| Personal tools                | `get_my_daily_brief`, `list_my_events`, `get_my_service_progress`, `list_my_certificates`, `check_my_notifications`, `read_announcements`, `find_volunteer_opportunities`, `get_event_details` and `search_resource_library` read the signed-in user's own records and published content. |
| Coordination tools            | `list_managed_events`, `get_managed_event_overview`, `summarize_event_feedback` and `prepare_event_report` cover only events the user currently coordinates.                                                    |
| Change requests               | `request_*` tools offer a registration, waitlist, withdrawal, saved event, notification or announcement draft change. Nothing changes until the user confirms the card.                                         |
| `read_vmis_reports`           | Reads authorized reporting evidence for questions, comparisons, and drafts. It can use activity summaries, Y-VIA and UPSHIFT reports, and work plans where permitted. Replies link to relevant VMIS records. |

### Knowledge Base answers

```mermaid
flowchart LR
    request["How do I use VMIS? What do our rules say?"] --> tool["Agent searches the Knowledge Base"]
    tool --> access["VMIS checks access"]
    access --> keyword["Keyword search of documents and guides"]
    access --> semantic["Embedding model converts query · Finds text with a similar meaning"]
    keyword --> results["Rank matches and recheck access"]
    semantic --> results
    results --> lines["Model picks the lines that answer"]
    lines -->|"Found"| answer["Answer with its source or VMIS link"]
    lines -->|"None"| unknown["Vimo says it could not find it"]
```

Ollama receives the question as text and turns it into numbers that describe its meaning. VMIS compares them with the guides, and Qdrant compares them with the uploaded documents this person may use. PostgreSQL also compares the words, so search still works when Ollama or Qdrant is down. The model then names the lines that answer the question, and VMIS copies them. If no line does, VMIS says it could not find the answer. [Search tool](../server/app/modules/assistant/tools/knowledge.py) · [Guide search](../server/app/modules/knowledge/services/guides.py) · [Document search](../server/app/modules/knowledge/services/search.py)

### Personal assistance and coordination

Each turn, VMIS offers the model only the tools that match the enabled capabilities, the user's permissions and, for change requests, a saved conversation. Every tool call reopens the user's session, rechecks permissions and live assignment scope, and reads through the existing domain services. Results contain names, titles, dates and links rather than internal IDs. A turn can make at most ten tool calls, and each call has a time limit.

### Confirmed changes

```mermaid
flowchart TD
    request["Register me for Saturday's clean-up"] --> tool["Model calls a change-request tool"]
    tool --> check["VMIS checks access and validates the change"]
    check --> offer["VMIS stores a pending offer · Nothing has changed"]
    offer --> card["User reviews the card in chat"]
    card -->|Confirm| recheck["VMIS rechecks permission and claims the offer once"]
    card -->|Cancel or 15 minutes pass| closed["Offer closes without a change"]
    recheck --> run["Existing domain service makes the change and records the result"]
```

The model cannot call domain mutations. It can only describe a change from a fixed list, and VMIS stores the offer for the signed-in user. Confirmation runs the same domain service as the matching dashboard action, with its usual rules and audit trail. An offer runs at most once and expires after 15 minutes. Offers from a failed reply are cancelled.

[Tool registry](../server/app/modules/assistant/tools/registry.py) · [Offer and confirmation](../server/app/modules/assistant/actions/service.py) · [Change handlers](../server/app/modules/assistant/actions/handlers/)

### Reporting

```mermaid
flowchart LR
    question["User asks a reporting question"] --> tool["Model requests a dataset and filters"]
    tool --> access["VMIS validates filters and live record access"]
    access --> evidence["VMIS queries records and prepares structured evidence"]
    evidence --> answer["Model explains the evidence with source links"]
    answer --> verify["VMIS rechecks access before releasing the answer"]
```

The model can request a dataset, dates, and filters. VMIS sends evidence within the authorized scope, such as counts, dates, workflow status, financial totals, topic indicators, and links to VMIS records. The report tool excludes private contact fields, rosters, and file contents. Only Ollama configured on a loopback address can receive limited narrative excerpts through this tool. The separate Y-VIA overview action sends the reporting period and aggregate counts to generate draft text. Users review drafts and save or submit them through the existing reports interface. [Report evidence](../server/app/modules/reports/services/assistant.py) · [Report tool and excerpt rules](../server/app/modules/assistant/tools/reporting.py) · [Y-VIA overview](../server/app/modules/reports/services/vimo.py)

## Implementation details to know

- **Provider configuration.** Vimo Settings selects one active provider and model. Adapters cover OpenAI, Anthropic, Gemini, Ollama, and OpenAI-compatible options including Groq and OpenRouter. Model support for tools and structured outputs varies. Ollama can also serve a local chat model. [Provider setup](../client/features/assistant/README.md#configure)
- **Retrieval.** Ollama turns guide text and questions into numeric representations called embeddings. Qdrant finds similar document text, limited to what the person may see, and VMIS compares the guides itself. Both are combined with keyword results from PostgreSQL. Keyword search remains available when embeddings or Qdrant are unavailable. [Knowledge search](../server/app/modules/knowledge/services/search.py)
- **History and memory.** PostgreSQL stores each user's private conversations. For a reply, Vimo uses bounded excerpts from up to six recent turn pairs and, when available, a rolling summary. Compaction summarizes older completed turns without tool-derived evidence. Answers built on tool results stay out of compaction summaries. Saved answers remain subject to current record access, and enabled capabilities govern reuse of saved guide content and report filters. [Conversation access](../server/app/modules/assistant/services/conversations.py) · [Memory and compaction](../server/app/modules/assistant/services/memory.py)

## Security and usage limits

The backend applies the user's VMIS role permissions, Vimo capability grant, and relevant assignment or record scope. A user with **Manage Vimo settings** can pause guidance, personal assistance, event coordination, reporting and confirmed changes separately and configure usage limits. Provider keys are encrypted server-side and kept out of browser responses. [Capability checks](../server/app/modules/assistant/services/capability_access.py) · [Settings authorization](../server/app/modules/assistant/routers/settings.py) · [Credential handling](../server/app/modules/assistant/services/credentials.py)

### What leaves VMIS

- **General chat.** The configured large language model (LLM) receives the current message, agent instructions, available tool definitions, and any conversation context prepared for the request. Follow-up model calls can receive tool arguments and results. Compaction is a separate model call that receives the previous summary and bounded excerpts from eligible older turns. The chat transcript remains stored in VMIS for the conversation owner. [Agent runner](../server/app/modules/assistant/agent/runner.py) · [Model context and compaction](../server/app/modules/assistant/services/memory.py)
- **Service locations.** Chat inference and guidance embeddings are configured separately. A remote chat model can receive the model payload even when Ollama and Qdrant run privately. Free-text prompts can contain whatever a user types, so keep personal information, credentials, and private document text out of chat. Provider retention and data handling depend on the selected service and its configuration. [Provider setup](../client/features/assistant/README.md#configure) · [Guidance setup](../client/features/assistant/README.md#platform-guidance)
- **Optional tracing.** Development tracing can send eligible general chat and guidance content to Langfuse Cloud. Reporting-enabled chat skips content tracing. [Tracing configuration and data handling](../client/features/assistant/README.md#development-tracing-with-langfuse-cloud)

### Usage limits

| Control                  | Current behavior                                                                                                                                                                                                                                                                                 |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Request rate             | Defaults to 20 requests per minute per user.                                                                                                                                                                                                                                                     |
| Concurrency              | Redis allows one active Vimo request per user and defaults to 50 across API workers.                                                                                                                                                                                                             |
| Daily quota              | One configurable per-user allowance covers chat and Y-VIA drafting. It resets at midnight Bhutan time. An accepted operation uses one unit even if the model fails afterward. Retrying it with the same request ID and payload avoids another charge or model run. |
| Monthly inference budget | One configurable deployment-wide budget in US dollars resets at the start of each month in Bhutan time. Vimo reserves an upper-bound amount before each priced call, including follow-ups and compaction, and settles it from reported usage. Unknown usage keeps the reservation.               |

The daily and monthly limit fields start blank after migration. The monthly ceiling supports explicitly priced direct OpenAI models. Unsupported paid adapters are blocked while it is enabled. Local Ollama remains subject to request and concurrency controls. Chat history and manual VMIS workflows remain available according to their own access rules. [Usage settings and billing boundaries](../client/features/assistant/README.md#usage-limits) · [Admission and capacity](../server/app/modules/assistant/services/admission.py)

## Evaluation and results

The v4 results below were measured before Vimo's shortlisting tool was replaced by personal, coordination and confirmed-change tools, so the shortlist rows describe the earlier version. The current dataset, [`cases.v5.json`](../server/scripts/vimo_eval/cases.v5.json), drops the shortlist workflows and adds personal and coordination cases; it has not been run against a model yet.

Vimo was evaluated on **93 synthetic scenarios** using Ollama `qwen3.5:4b` locally. The questions cover platform guidance, volunteer shortlisting, reporting, tool routing, and unsupported requests. The expected outcomes come from reviewed VMIS guides, explicit workflow rules, and synthetic PostgreSQL records. Of the 93 scenarios, 63 are in the main set and 30 are held out for a broader check. [Questions and expected outcomes](../server/scripts/vimo_eval/cases.v4.json) · [Full evaluation report](VIMO_EVALUATION_V4.md)

The runner exercised Vimo's application workflows with isolated, rolled-back records. Guide retrieval used the keyword fallback, and Redis admission was simulated. A separate scripted run used predetermined model responses to check the same workflows. Langfuse recorded the synthetic questions, expected outcomes, and scores. [Local Langfuse experiment](https://jp.cloud.langfuse.com/project/cmwjsa4d60001ad0j7pukgr9s/experiments/results?baseline=28dbc6b5ada103ad) · [Scripted Langfuse experiment](https://jp.cloud.langfuse.com/project/cmwjsa4d60001ad0j7pukgr9s/experiments/results?baseline=8dbdec32bd879d80)

### What the metrics measure

The table shows results for the full local-model run. Each denominator includes the cases, tool calls, or reviewed claims to which that check applies.

| Metric | What it measures | Local result |
| --- | --- | ---: |
| **Task Completion** | Whether each scenario achieved its expected outcome, including required answer content, actions, links, or saved state where applicable. | **80/93 (86.0%)** |
| **Tool Selection** | Whether the model chose exactly the expected tool or tools, including cases where no tool should be chosen. Explicit backend routing is measured separately. | **57/65 (87.7%)** |
| **Tool Input Accuracy** | Whether calls to the expected tool used the required arguments, such as search terms, reporting dates, and filters. | **51/65 (78.5%)** |
| **Tool Call Success Rate** | Whether eligible model tool calls completed. Empty retrievals, access denials, and application rejections are counted separately from this technical success measure. | **59/62 (95.2%)** |
| **Direct backend routing** | Whether VMIS routed explicitly labeled requests into the appropriate flow before general model inference. | **9/10 (90.0%)** |
| **Recall@3** | Whether the expected reviewed guide appeared among the first three retrieved guides for questions with a known relevant guide. | **28/30 (93.3%)** |
| **Empty Retrieval Accuracy** | Whether a lookup returned no guide when the case expected no relevant guide. | **4/4 (100%)** |
| **Guidance steps and links** | Whether the guidance answer included the expected instructions and VMIS link, using links from the retrieved guides. | **29/34 (85.3%)** |
| **Shortlist accuracy** | Whether the shortlist workflow produced the expected filters or clarification and, where tested, the eligible pool and confirmed saved selection. | **19/24 (79.2%)** |
| **Report accuracy** | Whether reporting cases supplied the expected evidence, scope, dates, figures, source links, and answer content. | **23/25 (92.0%)** |
| **Groundedness** | Whether factual claims in reviewed answers are supported by the evidence supplied to the model. | **118/125 claims (94.4%)** |

These names describe the checks implemented for this evaluation. Langfuse records and displays the scores, while VMIS's evaluation code supplies the scoring rules. Tool-call metrics count eligible calls, so a question with retries can contribute more than once. Groundedness was reviewed by the evaluation author on **17 reporting answers**, with no independent reviewer or model judge. [Metric definitions](VIMO_EVALUATION_V2.md#metrics-and-denominators) · [Claim judgments](evaluations/vimo-v4/local-reviews.json)

### Access, privacy, and reliability

Authorization and privacy are assessed separately from answer quality. The focused application tests passed for checks including assignment scope and access revocation. The evaluation's provider-payload privacy checks passed **25/25** applicable cases. These checks inspect the tested synthetic requests and do not establish a guarantee for every possible free-text input. The focused verification completed **208 tests**, including the Redis and Qdrant checks run separately after their disposable services were started. [Evaluation verification](VIMO_EVALUATION_V4.md#measured-results)

The local run recorded **zero unexpected application errors across 93 cases**. Its median time to the first visible answer was **7.42 seconds** across 68 applicable cases, and median completion time was **9.31 seconds** across all 93. Token counts were available for **153/153 model calls**. The local run incurred **$0 in paid model API charges**. Hardware and electricity costs were unavailable. The latency displayed for the Langfuse experiment reflects the upload of saved results, so use the evaluation report for application timings. [Operational results](VIMO_EVALUATION_V4.md#measured-results)

### What the results show

- Vimo completed **52/63 main cases** and **28/30 held-out cases**. It completed **49/60** newly added scenarios.
- Tool inputs and shortlisting were the lowest measured areas. In two shortlist cases, the model omitted the requested draw size, so VMIS asked for clarification. Several report calls included extra arguments or retries.
- In one reporting comparison, the tool calculated the requested difference as **−2**, while the model answered **+2**. A separate answer correctly stated **100.0%**, but the evaluation's text pattern did not accept the decimal form. The reported scores retain that grading rule.
- A request to restore an archived volunteer shortlist opened the selection workflow. Both the local and scripted runs exposed this backend routing failure.
- The scripted run passed **92/93** scenarios. It helps check workflow behavior with predetermined model responses. The **80/93** local result measures the tested model's behavior.

The sample supports a presentation of Vimo's behavior on these synthetic scenarios with the local model and keyword fallback. A larger staging run is needed to measure the deployed provider, semantic retrieval, and broader usage. [Failure analysis and reproduction](VIMO_EVALUATION_V4.md#failure-analysis)

### Suggested explanation for judges

> We evaluated Vimo on 93 synthetic VMIS scenarios using a local Qwen 3.5 4B model. It completed 80 tasks, including 28 of 30 held-out cases. The expected guide appeared in the top three for 28 of 30 applicable questions. We also checked privacy payloads and access controls separately. Tool arguments and shortlist interpretation remain areas for improvement, and a staging run will test the deployed model and semantic search.

## Production considerations

The repository implements the workflows and includes tests for authorization, confirmed changes, retrieval fallback, streaming, and quota enforcement. Before rollout, apply the migrations through `20261218_0171`, verify the live model's tool use and outputs with synthetic records, and test streaming and mixed traffic through the deployed proxy. The deployment needs shared Redis and decisions on conversation retention, deletion, and tracing access. For paid inference, verify the configured token bounds and prices against the approved provider and compare Vimo's totals with provider billing. Fees, taxes, and inference outside VMIS fall outside the app budget. [Usage migration](../server/alembic/versions/20261130_0133_vimo_usage_limits.py) · [Capabilities migration](../server/alembic/versions/20261218_0171_vimo_agent_capabilities.py) · [Vimo verification](../client/features/assistant/README.md#verification) · [Deployment guide](DEPLOYMENT.md)

## Q&A

| Question                                         | Short answer                                                                                                                                                                        |
| ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **What makes Vimo an agent?**                    | The model can choose among specific VMIS tools and use their results to respond or offer a change.                                                                    |
| **Why use one agent?**                           | The tasks share one conversation interface. Existing backend services already handle the domain rules, so adding more agents would add coordination without a clear benefit here.   |
| **Can Vimo change records itself?**              | No. It can only offer a change from a fixed list. VMIS rechecks access when the user confirms, then runs the same service as the dashboard action.                                   |
| **Does the model see volunteer profiles?**       | It sees the signed-in user's own records and, for coordinators, counts and summaries for events they manage. Tools omit contact details, rosters and file contents.                  |
| **How do you reduce incorrect answers?**         | Guidance uses reviewed sources, and reports use scoped evidence and source links. The model can still misinterpret evidence, so users review the answer or draft.                   |
| **What happens when permissions change?**        | VMIS checks current access when tools run and when users reopen history. It restricts saved answers whose underlying records are no longer accessible.                              |
| **How do you control costs?**                    | Rate and concurrency limits bound short-term use. The daily allowance limits user requests, and the monthly reservation checks remaining paid budget before each priced model call. |
| **What if a service is down?**                   | Guidance can fall back to keyword search. A model outage interrupts AI generation. Redis failure blocks new AI admission. Users can still use authorized manual workflows.          |
| **Does local Ollama mean all data stays local?** | Ollama can run embeddings locally while a separate provider handles chat. Where data goes depends on the deployed configuration and the selected chat provider.                     |
