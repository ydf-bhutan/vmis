# Vimo presentation guide

**Vimo is the artificial intelligence (AI) assistant in the Volunteer Management Information System (VMIS).** It helps people find reviewed platform instructions, describe criteria for a volunteer shortlist, and turn authorized reporting evidence into an explanation or draft. VMIS checks who can access the data and handles any changes the user confirms.

## What an AI agent is

An AI agent uses a language model to interpret a request and can call tools to complete part of the task. The **model** interprets language and generates text. A **tool** is a specific function the application makes available, such as searching approved guides. In Vimo, the backend defines the tools, checks access, and decides how their results can be used.

## Why VMIS uses Vimo

VMIS supports the Bhutan Youth Development Fund (YDF) and Young Volunteers in Action (Y-VIA). People can ask how to use the platform in their own words. Authorized staff can also describe eligibility criteria or ask questions about programme activity without first knowing which filters or reports to open. One conversational agent is sufficient for these related tasks. It calls specialized services that already know the VMIS rules for volunteers, reports, and approvals. [VMIS project context](PROJECT_CONTEXT.md) · [Vimo agent runner](../server/app/modules/assistant/agent/runner.py)

## Architecture and request flow

```mermaid
flowchart TD
    user["Signed-in user"] --> ui["Next.js dashboard · Ask Vimo"]
    ui --> api["FastAPI · Authentication, permissions and usage checks"]
    api -->|"Streamed reply"| ui
    api <--> redis[("Redis · Active request limits")]
    api <--> db[("PostgreSQL · VMIS records, chat and usage")]
    api --> agent["LangChain and LangGraph · Conversational agent"]
    api --> workflow["Shortlist review and Y-VIA draft endpoints"]
    agent <-->|"Model calls and tool requests"| model["Configured language model"]
    agent --> guides["Reviewed guidance search"]
    guides --> catalog["VMIS guide catalog · Keyword fallback"]
    guides <--> retrieval["Ollama embeddings and Qdrant search"]
    agent --> reports["Scoped report evidence"]
    reports --> db
    agent -.->|"Offers shortlist workflow in chat"| ui
    workflow -->|"Interpret criteria or draft text"| model
    workflow -->|"Scope checks, evidence and confirmed selections"| db
```

The dashboard sends an authenticated request to the FastAPI backend. Chat replies arrive incrementally through **Server-Sent Events (SSE)**. The agent can request a tool while generating a reply. Explicit shortlist requests can enter the review workflow directly. The standalone shortlist and reporting endpoints also enforce their own access and usage checks. [Chat API](../server/app/modules/assistant/router.py) · [Streaming service](../server/app/modules/assistant/services/streaming.py)

## Capabilities and tools

| Agent tool                    | What it does                                                                                                                                                                                                 |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `search_platform_guides`      | Finds reviewed instructions and approved VMIS links for workflows the user can access.                                                                                                                       |
| `open_volunteer_shortlisting` | Offers the shortlist workflow in chat after checking access. The workflow endpoints handle criteria, preview, and confirmation.                                                                              |
| `read_vmis_reports`           | Reads authorized reporting evidence for questions, comparisons, and drafts. It can use activity summaries, Y-VIA and UPSHIFT reports, and work plans where permitted. Replies link to relevant VMIS records. |

In shortlisting, a user selects or creates a shortlist and describes criteria such as a skill or minimum verified hours. The model proposes structured filters or asks for clarification. VMIS resolves filters against its catalogs, applies current permissions and scope, and computes eligibility. The user previews the eligible pool and confirms the selection. VMIS saves the result and supports a PDF export. For reporting, the user reviews drafted text and uses the existing report form to save or submit it. [Agent tools](../server/app/modules/assistant/agent/tools.py) · [Shortlist selection](../server/app/modules/volunteer_shortlists/selection.py) · [Reporting](../client/features/assistant/README.md#reporting)

## Implementation details to know

- **Provider configuration.** Vimo Settings selects one active provider and model. Adapters cover OpenAI, Anthropic, Gemini, Ollama, and OpenAI-compatible options including Groq and OpenRouter. Model support for tools and structured outputs varies. Ollama can also serve a local chat model. [Provider setup](../client/features/assistant/README.md#configure)
- **Retrieval.** Ollama turns guide text and questions into numeric representations called embeddings. Qdrant searches the authorized guide index by similarity. Vimo combines these matches with keyword results from its reviewed catalog. Keyword search remains available when embeddings or Qdrant are unavailable. [Guidance search](../server/app/modules/assistant/guidance/search.py)
- **History and memory.** PostgreSQL stores each user's private conversations. For a reply, Vimo uses bounded excerpts from up to six recent turn pairs and, when available, a rolling summary. Compaction summarizes older completed turns without tool-derived evidence. Report and shortlist answers stay out of general model memory. Saved answers remain subject to current record access, and enabled capabilities govern reuse of saved guide content and report filters. [Conversation access](../server/app/modules/assistant/services/conversations.py) · [Memory and compaction](../server/app/modules/assistant/services/memory.py)

## Security and usage limits

The backend applies the user's VMIS role permissions, Vimo capability grant, and relevant assignment or record scope. A user with **Manage Vimo settings** can pause guidance, shortlisting, and reporting separately and configure usage limits. Provider keys are encrypted server-side and kept out of browser responses. Shortlist criteria are screened for common personal identifiers before inference. Remote reporting providers receive structured evidence with private contacts, rosters, and file contents excluded from the report tool payload. Prompts and other permitted context can still reach the configured provider. [Capability checks](../server/app/modules/assistant/services/capability_access.py) · [Settings authorization](../server/app/modules/assistant/router.py) · [Credential handling](../server/app/modules/assistant/credentials.py) · [Vimo data handling](../client/features/assistant/README.md#reporting)

| Control                  | Current behavior                                                                                                                                                                                                                                                                                 |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Request rate             | Defaults to 20 requests per minute per user.                                                                                                                                                                                                                                                     |
| Concurrency              | Redis allows one active Vimo request per user and defaults to 50 across API workers.                                                                                                                                                                                                             |
| Daily quota              | One configurable per-user allowance covers chat, AI shortlist interpretation, and Y-VIA drafting. It resets at midnight Bhutan time. An accepted operation uses one unit even if the model fails afterward. Retrying it with the same request ID and payload avoids another charge or model run. |
| Monthly inference budget | One configurable deployment-wide budget in US dollars resets at the start of each month in Bhutan time. Vimo reserves an upper-bound amount before each priced call, including follow-ups and compaction, and settles it from reported usage. Unknown usage keeps the reservation.               |

The daily and monthly limit fields start blank after migration. The monthly ceiling supports explicitly priced direct OpenAI models. Unsupported paid adapters are blocked while it is enabled. Local Ollama remains subject to request and concurrency controls. Chat history and manual VMIS workflows remain available according to their own access rules. [Usage settings and billing boundaries](../client/features/assistant/README.md#usage-limits) · [Admission and capacity](../server/app/modules/assistant/services/admission.py)

## Production considerations

The repository implements the workflows and includes tests for authorization, shortlist selection, retrieval fallback, streaming, and quota enforcement. Before rollout, apply the migrations through `20261130_0133`, verify the live model's tool use and outputs with synthetic records, and test streaming and mixed traffic through the deployed proxy. The deployment needs shared Redis and decisions on conversation retention, deletion, and tracing access. For paid inference, verify the configured token bounds and prices against the approved provider and compare Vimo's totals with provider billing. Fees, taxes, and inference outside VMIS fall outside the app budget. [Usage migration](../server/alembic/versions/20261130_0133_vimo_usage_limits.py) · [Vimo verification](../client/features/assistant/README.md#verification) · [Deployment guide](DEPLOYMENT.md)

## Questions judges may ask

| Question                                         | Short answer                                                                                                                                                                        |
| ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **What makes Vimo an agent?**                    | The model can choose among specific VMIS tools and use their results to respond or open an authorized workflow.                                                                     |
| **Why use one agent?**                           | The tasks share one conversation interface. Existing backend services already handle the domain rules, so adding more agents would add coordination without a clear benefit here.   |
| **Can Vimo pick volunteers itself?**             | The model interprets criteria. VMIS computes eligibility, and the user reviews and confirms the selection before it is saved.                                                       |
| **How do you reduce incorrect answers?**         | Guidance uses reviewed sources, and reports use scoped evidence and source links. The model can still misinterpret evidence, so users review the answer or draft.                   |
| **What happens when permissions change?**        | VMIS checks current access when tools run and when users reopen history. It restricts saved answers whose underlying records are no longer accessible.                              |
| **How do you control costs?**                    | Rate and concurrency limits bound short-term use. The daily allowance limits user requests, and the monthly reservation checks remaining paid budget before each priced model call. |
| **What if a service is down?**                   | Guidance can fall back to keyword search. A model outage interrupts AI generation. Redis failure blocks new AI admission. Users can still use authorized manual workflows.          |
| **Does local Ollama mean all data stays local?** | Ollama can run embeddings locally while a separate provider handles chat. Where data goes depends on the deployed configuration and the selected chat provider.                     |
