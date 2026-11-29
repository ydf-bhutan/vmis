# Vimo assistant

`/dashboard/assistant` and the **Ask Vimo** dashboard panel share private conversations saved in PostgreSQL. Open **Conversation history** to continue a saved chat after reloading or signing in from another device. **New chat** starts with its own context. Vimo saves a conversation when it accepts its first message. Users can load earlier messages and delete a conversation with its transcript and summary. Conversation history has no automatic expiry. Unsent drafts and chats from the former browser-only session are unavailable after that session ends.

When a provider supplies thinking text or a summary, it streams separately under a collapsible Thinking control and is excluded from future conversation history. Availability and detail depend on the provider and model. Gemini 2.5/3 requests ask for thought summaries; other adapters show thinking only when their existing configuration returns it.

Vimo supports reviewed platform guidance, volunteer shortlisting and reporting. Ask how to use VMIS for guidance or describe the volunteers you want to shortlist. From the main chat, choose an existing shortlist or create one. The same workflow handles clarification, eligibility preview, confirmation, the saved roster and its PDF. The shortlist page opens the same Ask Vimo sheet as the dashboard header and supplies the current volunteer shortlist. Enter criteria and clarification replies in the main chat composer.

The LangGraph agent exposes `search_platform_guides` and `open_volunteer_shortlisting`. Explicit selection requests enter shortlisting before the general model call. The tool can also open the workflow for model-routed requests. Both entry paths check live shortlist permissions and emit a server-defined chat action. The model cannot select volunteers or read the roster itself. The shortlist API screens criteria text for common personal identifiers before sending it to the configured model. VMIS resolves the model's proposed filters against its catalogs and validates permissions. Keep personal details out of criteria messages. Some provider models do not support tool calling. LangSmith tracing is disabled for these runs.

### Reporting

Open **Ask Vimo** in the header on a Reports page to carry the selected dates and filters into the current chat. On programme report pages, the selected Y-VIA or UPSHIFT tab provides the report context. Reporting staff can also ask from the full Vimo page. Try “Compare verified participation last month with the month before”, “Which UPSHIFT check-ins have discrepancies with linked session evidence?” or “Draft a Y-VIA briefing with sources”.

The `read_vmis_reports` tool reads scoped activity totals, comparisons, report evidence and workflow status, saved Y-VIA and UPSHIFT reports, and administrator work plans. Replies link to VMIS source views. Vimo drafts text in chat for review. Saving and submitting reports use the existing forms and permissions.

Online providers receive structured facts, catalog labels and topic mentions derived from source fields. A loopback Ollama provider can also receive bounded excerpts for qualitative synthesis. The tool excludes volunteer rosters, contact fields, file contents and private file URLs. Saved report replies are rechecked when opened and excluded from model memory and compaction. Authorized report filters are available for follow-up questions.

## Development tracing with Langfuse Cloud

General chat tracing is opt-in and runs in development with `LANGFUSE_ENABLED=true`. Set `LANGFUSE_SHORTLIST_ENABLED=true` to enable shortlist tracing independently in development or production. Set `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, and `LANGFUSE_BASE_URL` for the project region, then restart the backend. Export failures do not fail chat. The shortlist traces group turns, previews, confirmations and report downloads by a pseudonymized shortlist session. They record workflow outcomes, provider and model, and token counts when reported by the provider. Raw chat, catalog values, roster data and PDFs are excluded.

Eligible chat turns are recorded as `vimo-chat`. Turns with reporting enabled skip Langfuse content tracing. Traced turns include the user's message (redacted for explicitly routed shortlisting), assistant response, provider-supplied thinking when present, LangChain agent and model/tool inputs and outputs, model identity and provider-supplied token usage when available. A nested `platform-guide-retrieval` observation contains the authorized guides, Qdrant/keyword ranks and whether embeddings were available. Pseudonymized conversation identifiers group turns when users reopen a chat. The standalone compaction model call runs with external tracing disabled. Traces export asynchronously and are flushed on worker shutdown.

**This is full-content development tracing.** Prompts, answers, user names, tool arguments and approved guide content may be sent to Langfuse Cloud and remain there according to the project's access/deletion policy. Use synthetic test data. Export-time masking redacts known configured secrets and common credential and signed-URL patterns, but cannot reliably detect every secret or personal detail in free text. Never enter passwords or private documents into chat. Disabling tracing or revoking access in VMIS does not delete existing Langfuse traces; manage access and deletion in Langfuse.

To inspect a test, open your Langfuse project's Traces view and select `vimo-chat`, then expand the model and tool calls and `platform-guide-retrieval`. Use Sessions to group the turns in a conversation. To evaluate changes, add synthetic question/expected-answer examples to a Langfuse dataset and compare traces or experiments. The application does not currently create datasets, run dataset experiments, or submit automated quality scores. Langfuse model/token/cost data depends on what the chosen provider returns.

## Platform guidance

Vimo searches a reviewed, version-controlled [VMIS platform guide catalog](../../../server/app/modules/assistant/guidance/catalog.py). The catalog covers accounts, onboarding and participation setup, profiles and portfolios, events and attendance, service hours and recognition, people and Organizations / Institutions, reporting, communication, resources, feedback, Categories & Frameworks and administration.

Vimo combines Qdrant semantic search with keyword search and returns up to three matching guides. It checks live permissions before and after retrieval, restricts Qdrant to eligible point IDs, and returns text and allowlisted routes from the deployed catalog. The linked pages apply their own role, record-scope and state checks. Content and question text go to the configured Ollama embedding service. Returned guides and conversation messages go to the selected chat provider. Keep passwords and verification codes out of chat. Check generated steps against the cited guide and linked page.

When a workflow changes, update the matching guide's steps and version. Use a stable guide ID and an allowlisted route, and match its permission requirements to the workflow.

No PostgreSQL migration or pgvector extension is needed for guidance. To run a private local Qdrant instance with Docker, from `server/`:

```powershell
docker compose -f compose.vimo.yml up -d
```

This binds Qdrant to `127.0.0.1:6333` and persists its data in a Docker volume. Alternatively, configure an existing instance with `VIMO_QDRANT_URL` and, if needed, `VIMO_QDRANT_API_KEY`; remote instances require HTTPS and an API key. Keep Qdrant private and protect its credentials. Install and run Ollama, pull `nomic-embed-text:v1.5` (`ollama pull nomic-embed-text:v1.5`), and set `VIMO_OLLAMA_BASE_URL` for a different origin. The production Compose stack supplies private Ollama and Qdrant services and initializes this index through a one-shot job. The configured chat provider remains independent. See the [deployment guide](../../../docs/DEPLOYMENT.md).

For local setup, publish the catalog from `server/`:

```powershell
uv run python -m app.modules.assistant.guidance.index --apply
```

The command upserts only the dedicated catalog-versioned `vmis_guides_*` collection; it does not delete other collections. Run it again after changing the catalog or embedding model. Older collections are retained for rollback and need an explicit operator retention policy. Keep the same model version across workers and indexing. If the current index, Qdrant or embeddings are unavailable, Vimo can search the reviewed local catalog by keyword, but semantic matching is unavailable. The similarity threshold is a starting point, not an evaluated accuracy guarantee. Only use chat models that support tool calling. No indexing or migration is run automatically.

## Configure

1. Inspect the migration graph and use the [database guide](../../../docs/DATABASE.md) to migrate the intended target through `20261124_0118` before deploying this version. Migration `0085` adds administrator permissions `assistant.settings.read` and `assistant.settings.update`. Custom roles need explicit grants for those settings.
2. In **Settings > Vimo Settings**, select a provider to configure its model ID and API key. Save an inactive provider without changing chat, or select **Save and use this provider** to make it active. One provider is active at a time. Each provider's model and encrypted key are retained when switching; keys are never returned to the browser and can be replaced or removed. Updates require `assistant.settings.update`, use optimistic versioning and record an audit entry without the key.
3. Keep `JWT_SECRET_KEY` stable and securely backed up: it protects saved keys by default. Optionally set a separate stable `VIMO_CREDENTIAL_ENCRYPTION_KEY` of at least 32 characters **before saving keys**, and back it up separately from the database. Changing either the configured encryption key or its fallback makes previously saved keys unreadable; replace them in settings after a rotation. All server instances must use the same encryption key. Existing provider-specific environment keys remain supported as a fallback when no saved key exists.
4. For a generic OpenAI-compatible service, the operator sets `VIMO_COMPATIBLE_BASE_URL` including its version path. Ollama defaults to `http://127.0.0.1:11434` and can be changed with `VIMO_OLLAMA_BASE_URL`. Remote custom endpoints require HTTPS. Restart the server after changing environment settings. OpenRouter and Groq have built-in endpoints and need no base URL configuration.

Supported protocols: OpenAI Responses streaming, Anthropic Messages streaming, Gemini `streamGenerateContent`, Ollama `/api/chat`, and OpenAI-compatible chat completions (including OpenRouter and Groq). Compatible services vary; verify their protocol and model behavior. No provider availability or account entitlement is implied by the settings page.

Protocol references: [OpenAI](https://developers.openai.com/api/docs/guides/streaming-responses), [Anthropic](https://platform.claude.com/docs/en/build-with-claude/streaming), [Gemini](https://ai.google.dev/api/generate-content), and [Ollama](https://docs.ollama.com/api/streaming).

## Streaming and boundaries

`POST /api/v1/assistant/chat/stream` requires a bearer token. The dashboard sends a `conversation_id`, unique `turn_id`, `content`, and `create` on the first turn. The endpoint also accepts the older stateless `messages` payload. It returns SSE `start`, `thinking`, `delta`, `capability`, `done`, and sanitized `error` events, with keep-alives. For a saved turn, `start` follows the prompt commit and `done` follows the reply commit. Duplicate turn IDs and overlapping writes are rejected. PostgreSQL holds a short-lived conversation lease and releases it on completion or cleanup. Expired leases allow recovery from worker crashes.

The conversation list and turn list are paginated and owner-only. Reopening a chat rechecks permissions for guidance and shortlist data. Shortlist messages, clarification replies, previews, and confirmations appear in the same conversation. Reopening it restores the shortlist and the latest saved criteria or pending clarification. Each confirmation links to its specific saved selection and PDF. Shortlisting turns are excluded from general model context and compaction. Deleting a conversation leaves saved shortlist records in place.

Vimo includes up to six recent turn pairs with bounded excerpts and a rolling summary of earlier turns when available. The compactor processes up to six older turns at a time through the configured provider, with a 20-second timeout. It uses completed prompts and replies without tool-derived evidence. The complete transcript remains available through pagination. If compaction fails, Vimo uses the previous summary and recent turns and retries on a later turn. Interrupted turns retain the user's prompt in the transcript. Partial replies and provider thinking are excluded from saved history and future model context.

The backend closes its authentication database session before contacting a provider, rechecks the bearer session and active settings during long streams, bounds output and time, and closes upstream work on cancellation. A PostgreSQL-backed per-user request limit defaults to 20 per minute. A Redis lease limits each user to one active stream and the deployment to `VIMO_MAX_ACTIVE_STREAMS` (default 50), across workers sharing the same Redis, `VIMO_STREAM_NAMESPACE`, and limit value. Redis is required for chat and admission fails closed when unavailable. OpenAI, Groq, OpenRouter and compatible integrations reuse the worker HTTP pool. Anthropic, Gemini and Ollama currently use request-scoped SDK clients.

Leases use Redis server time and expire after 240 seconds, exceeding the 180-second stream timeout. A worker crash can therefore temporarily occupy capacity until expiry. Active streams stop when periodic lease validation fails. Redis state loss or failover can temporarily weaken the concurrency guarantee until existing streams detect lost leases; provision a private, dedicated/no-eviction Redis deployment with appropriate availability and monitor it. These defaults are not capacity claims.

Assistant code is organized into `server/app/modules/assistant/agent/` for the LangChain agent, provider models and tools, `providers/` for provider configuration, and `services/` for streaming, admission, user actions, settings and runtime resources. The agent is compiled per request; its graph does not retain conversation state across requests. Future tools must call permission-checked application services through explicit, typed interfaces.

The client uses memory-only access tokens, retries authentication before streaming and handles split UTF-8/SSE frames. If it loses the stream, it checks the saved turn before offering a retry. The browser cannot select arbitrary provider URLs.

Stream completion logs contain the provider, outcome, elapsed time, time to first chunk and output size, but no messages or credentials. Monitor admission failures, stream outcomes and provider errors alongside Redis, database, connection-pool and provider capacity. SSE response buffering and idle timeouts must also be configured at the deployed proxy.

## Verification

Backend unit tests: `python -m pytest tests/unit/assistant -q` from `server/`, using synthetic credentials and mock transports. The admission and capacity integration tests require `TEST_VIMO_REDIS_URL=redis://127.0.0.1:56379/0` pointing to disposable Redis; the capacity test also requires a migrated disposable `TEST_DATABASE_URL` following the test guide. They exercise concurrent admission, socket streaming and disconnect cleanup with a synthetic provider, not production capacity. Frontend: `pnpm test:unit features/assistant`, `pnpm typecheck`, targeted ESLint/Prettier and `node scripts/verify-assistant.cjs` from `client/`. Browser fixtures mock the provider/backend; live models, real credentials, production deployment and database migration are separate checks.
