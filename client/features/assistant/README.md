# Vimo assistant

`/dashboard/assistant` and the **Ask Vimo** dashboard panel share private conversations saved in PostgreSQL. Open **Conversation history** to continue a saved chat after reloading or signing in from another device. **New chat** starts with its own context. Vimo saves a conversation when it accepts its first message. Users can load earlier messages and delete a conversation with its transcript and summary. Conversation history has no automatic expiry. Unsent drafts and chats from the former browser-only session are unavailable after that session ends.

Use **History** to search saved chat titles and reopen a conversation. Each row has actions to rename or delete it. On desktop, drag the divider beside Vimo or focus it and use the arrow keys to adjust the panel width.

Type `/` in an empty message, or use **Show commands**, to list the chat commands. Arrow keys choose, Enter runs, Tab completes the name and Escape closes the list.

| Command | What it does |
|---|---|
| `/new` | Starts a new chat. |
| `/compact` | Summarizes older messages now and keeps the latest two exchanges word for word. It uses one Vimo request and can be stopped. |
| `/clear` | Makes Vimo forget the messages so far. They stay in the chat and in history. It uses no request. |
| `/history` | Opens earlier chats. |
| `/copy` | Copies Vimo's last reply. |
| `/brief`, `/schedule`, `/find`, `/hours`, `/events`, `/compare` | Ask a common question. Each appears only with the matching permission. |

The names live in [suggestions.ts](lib/suggestions.ts) and [assistant-workspace.tsx](components/assistant-workspace.tsx). Other text starting with a slash is sent as an ordinary message. `/compact` and `/clear` show their progress and result as a wavy divider in the chat. Automatic summaries show the same divider. It is saved with the chat, so it is still there after a reload.

While a reply is on its way, a status line names what Vimo is doing, such as “Checking your events”, beside the elapsed time. Finished lookups are ticked off above it, then “Putting your answer together” shows until the answer starts and replaces the list. With no lookup to name, the wording changes as the wait grows. The labels are written by the server in [events.py](../../../server/app/modules/assistant/agent/events.py), so they never carry record text. You can type the next question while a reply arrives and send it afterwards. A new chat centers the message box above suggestion cards: one large card for the most relevant question and smaller ones beside it, decorated with the pelyab pattern. Once a chat has messages, the box becomes one slim line at the bottom and grows as you type. The welcome screen suggests up to four questions that match your permissions and the open page.

Vimo keeps the duration on the finished reply when timing is available. Model reasoning never leaves the server: it is not streamed, shown or saved, though development tracing can record it. The system prompt also tells Vimo not to describe its tools, instructions or model. Saved durations use turn times recorded with migration `20261130_0135`.

Vimo is a single tool-calling agent with five capabilities: platform guidance, personal assistance, event coordination, reporting and confirmed changes. Each capability has its own **Use Vimo** permission and system-wide switch. For each turn the server offers the model only the tools the user's grants, capabilities and current page allow. Every tool authenticates the user again, reloads permissions and calls the owning domain service, so record scope, state and audit rules are the same as on the matching page. On wide screens the dashboard resizes beside Vimo. On smaller screens Vimo fills the available width.

Vimo no longer selects volunteers. Shortlists, automatic selection, waitlists and roster PDFs remain on the shortlist pages with their existing permissions.

### Personal assistance

Ask "What's on my schedule this week?", "How many service hours have I verified?", "Find volunteer events I can join" or "Do I have unread notifications?". Vimo reads the user's own records:

- Event opportunities and event details.
- Registrations, participation and attendance.
- Service progress and certificates.
- Notifications and announcements, including the full text of one announcement published to them.
- Active Resource Library items.

Each record type keeps its usual permission. Ask "Brief me" for a short summary of upcoming events, unread notifications and announcements, plus coordination counts for coordinators. Replies link to the matching dashboard page. Contact details, file URLs and meeting links are excluded from tool results.

When Vimo is opened from a recognised page, the client sends the page path. The server turns known shapes into a short hint, such as "an event's participant page" with that event, and ignores any other path. The raw path never reaches the model.

### Event coordination

Coordinators and staff with event access can ask Vimo to list the events they manage, summarize an event's status, approval and attendance, summarize feedback, or prepare an event report outline. Vimo uses the same visibility rule as event pages and records which events an answer relied on. Reopening the conversation rechecks that each event is still visible. Ratings and counts can go to any configured provider. Written feedback answers are summarized only when the active provider is a loopback Ollama model; otherwise Vimo reports counts and ratings only.

### Confirmed changes

Vimo can offer a change but never makes one itself. When the model calls a change tool, the server:

1. Validates the arguments against current records.
2. Stores a pending offer for 15 minutes.
3. Shows a confirmation card in the reply.

Only the user's **Confirm** request runs the change, through `POST /api/v1/assistant/actions/{id}/confirm`. **Cancel** uses `/cancel`. Confirmation checks the user's current permissions and the actions capability again, claims the offer under a row lock and calls the owning domain service. Repeated clicks return the recorded outcome, and a change never runs twice. Offers from a reply that fails or stops are withdrawn. A reply can offer up to three changes.

The available changes are:

- Register for an event or join its waitlist.
- Withdraw from an event, with an optional reason.
- Save or unsave an event.
- Mark all notifications as read.
- Save an announcement draft for review in the announcement editor.
- Submit event feedback, using only the answers the user gives. The card lists every answer because submitted feedback cannot be changed.
- Close or reopen registration for an event the user manages. This also needs the event coordination capability.

Each change also needs its usual permission. Cards show their status when the conversation is reopened, and later replies know whether an offer was confirmed, cancelled or expired. Deploy migration `20261218_0171` before serving this version.

### Reporting

Open **Ask Vimo** in the header on a Reports page to carry the selected dates and filters into the current chat. On programme report pages, the selected Y-VIA or UPSHIFT tab provides the report context. Reporting staff can also ask from the full Vimo page. Try “Compare verified participation last month with the month before”, “Which UPSHIFT check-ins have discrepancies with linked session evidence?” or “Draft a Y-VIA briefing with sources”.

The `read_vmis_reports` tool reads scoped activity totals, comparisons, report evidence and workflow status, saved Y-VIA and UPSHIFT reports, and administrator work plans. Replies link to VMIS source views. Vimo drafts text in chat for review. Saving and submitting reports use the existing forms and permissions.

Online providers receive structured facts, catalog labels and topic mentions derived from source fields. A loopback Ollama provider can also receive bounded excerpts for qualitative synthesis. The tool excludes volunteer rosters, contact fields, file contents and private file URLs. Saved report replies are rechecked when opened and excluded from model memory and compaction. Report follow-ups reuse filters only while Vimo reporting and the underlying scope are available. Before returning a standalone Y-VIA draft, the API reloads the user's access and checks that the report is still editable at the same version.

## Development tracing with Langfuse Cloud

Chat tracing is opt-in and runs only in development with `LANGFUSE_ENABLED=true`. Set `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, and `LANGFUSE_BASE_URL` for the project region, then restart the backend. Export failures do not fail chat.

Eligible chat turns are recorded as `vimo-chat`. Turns with reporting enabled skip Langfuse content tracing. Traced turns include the user's message, assistant response, provider-supplied thinking when present, LangChain agent and model/tool inputs and outputs, model identity and provider-supplied token usage when available. A nested `platform-guide-retrieval` observation contains the authorized guides, Qdrant/keyword ranks and whether embeddings were available. Pseudonymized conversation identifiers group turns when users reopen a chat. The standalone compaction model call runs with external tracing disabled. Traces export asynchronously and are flushed on worker shutdown.

**This is full-content development tracing.** Prompts, answers, user names, tool arguments and approved guide content may be sent to Langfuse Cloud and remain there according to the project's access/deletion policy. Use synthetic test data. Export-time masking redacts known configured secrets and common credential and signed-URL patterns, but cannot reliably detect every secret or personal detail in free text. Never enter passwords or private documents into chat. Disabling tracing or revoking access in VMIS does not delete existing Langfuse traces; manage access and deletion in Langfuse.

To inspect a test, open your Langfuse project's Traces view and select `vimo-chat`, then expand the model and tool calls and `platform-guide-retrieval`. Use Sessions to group the turns in a conversation. To evaluate changes, add synthetic question/expected-answer examples to a Langfuse dataset and compare traces or experiments. The application does not currently create datasets, run dataset experiments, or submit automated quality scores. Langfuse model/token/cost data depends on what the chosen provider returns.

The separate [Vimo evaluation](../../../docs/VIMO_EVALUATION.md) runs a versioned synthetic dataset through VMIS workflows and can record the results in an approved Langfuse project.

## Platform guidance

Vimo explains VMIS from a reviewed [guide catalog](../../../server/app/modules/assistant/guidance/catalog.py) that ships with the code. It covers accounts, onboarding, profiles and portfolios, events and attendance, service hours and recognition, people and Organizations / Institutions, reporting, communication, resources, feedback, Categories & Frameworks and administration.

Administrators change a guide's title and steps, or switch it off, on **Knowledge Base > Platform guides**. Only the change is stored in PostgreSQL. The linked page and the permissions a guide needs stay in the code. See the [Knowledge Base](../knowledge/README.md).

One search covers guides and uploaded documents, by words and by meaning. Live permissions are checked before and after it. The question and guide text go to the configured Ollama embedding service; the guides that match go to the selected chat provider. Keep passwords and verification codes out of chat. Check generated steps against the cited guide and linked page.

When a workflow changes, update the matching guide's steps and version in the code. Use a stable guide ID and an allowlisted route, and match its permissions to the workflow. An edited guide then shows **Newer text available**, and keeps the administrator's text until someone decides.

Nothing needs to be published by hand: the worker computes the meaning of new texts within about a minute, and until then a guide is found by its words. To set up search by meaning locally, install [Ollama](https://ollama.com), pull `nomic-embed-text:v1.5` and, for uploaded documents, start Qdrant from `server/`:

```powershell
docker compose -f compose.vimo.yml up -d
```

This binds Qdrant to `127.0.0.1:6333` and keeps its data in a Docker volume. Alternatively, set `VIMO_QDRANT_URL` and `VIMO_QDRANT_API_KEY`; remote instances require HTTPS and a key. Set `VIMO_OLLAMA_BASE_URL` for a different Ollama address. The production Compose stack runs both privately and downloads the model with a one-shot job. Only use chat models that support tool calling. See the [deployment guide](../../../docs/DEPLOYMENT.md).

## Configure

**Capability access** in **Settings > Vimo Settings** can pause platform guidance, personal assistance, event coordination, reporting and confirmed changes system-wide. Saving uses the same version check and audit trail as other Vimo settings. In **Roles & Permissions**, grant **Use Vimo** (guidance, personal assistance and confirmed changes) or **Use Vimo for staff work** (event coordination and reporting) to each eligible role. The backend also checks the underlying workflow permissions and live record scope. A reporting pause includes Y-VIA AI overview drafting. Pausing confirmed changes also blocks confirming offers already shown.

Migration `20261218_0171` adds the personal, coordination and actions permissions and the `assistant_actions` table. It grants personal assistance and confirmed changes to roles that already use platform guidance, and event coordination to roles that can organize events. It retires the shortlisting permission and switch. Review the new grants through **Roles & Permissions** to narrow AI access for any role. Downgrading restores the shortlisting permission for roles with volunteer or coordinator directory access, as migration `20261129_0131` granted it.

1. Use the [database guide](../../../docs/DATABASE.md) to migrate the intended target through `20261130_0133` before deploying this version. Vimo settings require `assistant.settings.read` to view and `assistant.settings.update` to change. Custom roles need explicit grants for those settings.
2. In **Settings > Vimo Settings**, select a provider to configure its model ID and API key. Save an inactive provider without changing chat, or select **Save and use this provider** to make it active. One provider is active at a time. Each provider's model and encrypted key are retained when switching; keys are never returned to the browser and can be replaced or removed. Updates require `assistant.settings.update`, use optimistic versioning and record an audit entry without the key.
3. Keep `JWT_SECRET_KEY` stable and securely backed up: it protects saved keys by default. Optionally set a separate stable `VIMO_CREDENTIAL_ENCRYPTION_KEY` of at least 32 characters **before saving keys**, and back it up separately from the database. Changing either the configured encryption key or its fallback makes previously saved keys unreadable; replace them in settings after a rotation. All server instances must use the same encryption key. Existing provider-specific environment keys remain supported as a fallback when no saved key exists.
4. For a generic OpenAI-compatible service, the operator sets `VIMO_COMPATIBLE_BASE_URL` including its version path. Ollama defaults to `http://127.0.0.1:11434` and can be changed with `VIMO_OLLAMA_BASE_URL`. Remote custom endpoints require HTTPS. Restart the server after changing environment settings. OpenRouter and Groq have built-in endpoints and need no base URL configuration.

Supported protocols: OpenAI Responses streaming, Anthropic Messages streaming, Gemini `streamGenerateContent`, Ollama `/api/chat`, and OpenAI-compatible chat completions (including OpenRouter and Groq). Compatible services vary; verify their protocol and model behavior. No provider availability or account entitlement is implied by the settings page.

Protocol references: [OpenAI](https://developers.openai.com/api/docs/guides/streaming-responses), [Anthropic](https://platform.claude.com/docs/en/build-with-claude/streaming), [Gemini](https://ai.google.dev/api/generate-content), and [Ollama](https://docs.ollama.com/api/streaming).

## Streaming and boundaries

### How a reply appears

Replies are shown while they are written. Text with nothing to check is passed on as it arrives. Replies built on documents or reports are released one sentence, list item or table row at a time, after `services/live_reply.py` has checked it. A part that fails is replaced by the line of the source it was about, and the reply goes on. Two cases wait:

- A lookup found nothing. The text is held, because it is replaced unless it repeats what the user said earlier.
- The model answers without a lookup. VMIS searches the Knowledge Base while the model writes. If nothing is found, the text appears and continues live. Otherwise the model answers again with what was found.

`hooks/use-typed-text.ts` reveals each piece at a steady pace, so a sentence that arrives at once does not pop in. Saved replies, and all replies under reduced motion, appear at once. Time before the first words is model thinking and lookups; the chat shows the lookup in progress.

### Usage limits

**Vimo Settings → Usage limits** supports a daily request allowance per user and a deployment-wide monthly paid inference budget in USD. Both fields start blank after migration so the administrator can choose values for the pilot. A blank field disables that cap. A monthly budget of zero pauses paid inference. Changes apply immediately to new admissions and reservations. Existing usage stays in the current period and an already-reserved call can finish. Daily and monthly periods reset at midnight Bhutan time.

One accepted chat turn or standalone Y-VIA draft consumes one daily request. Confirming or cancelling a change uses no request. Requests refused before acceptance leave the daily balance intact. An accepted operation counts even if the provider later refuses, fails, or hits the spending ceiling. Chat tool calls and automatic compaction share the parent request for daily accounting; `/compact` counts as its own request. Chat history and manual VMIS workflows remain available independently of these controls.

Persistent chat uses its turn ID. Stateless chat accepts a UUID `request_id`; standalone drafts accept an `Idempotency-Key` UUID header. A daily cap requires a request ID. Replay uses the same ID and original payload. An accepted ID never starts a second operation, even across midnight. In-flight and finished duplicates return conflict outcomes and a changed payload returns an ID conflict. A finished chat can be recovered from history. Standalone responses are not cached in the ledger. Start a new operation deliberately if another draft is needed. The ledger stores request IDs and keyed fingerprints rather than user inputs. Keep it for as long as you need duplicate protection. Older clients without IDs remain supported while the daily cap is off and their requests are omitted from the daily counter.

For metered inference, configure `VIMO_OPENAI_MODEL_PRICES` as a JSON object keyed by approved, pinned OpenAI model ID. Each profile requires `max_input_tokens`, `max_output_tokens`, `input_micros_per_million`, and `output_micros_per_million`. Use the provider's full per-call input bound, including context, instructions, tool schemas and tool results. Set the output bound to at least the requested output ceiling of 2,048 tokens, which includes reasoning tokens on OpenAI. Use undiscounted upper-bound prices for the API project and service tier. One USD is 1,000,000 micros. Keep the same pricing configuration on every API worker and update it when provider terms change. [OpenAI token accounting](https://developers.openai.com/api/docs/guides/token-counting)

The app reserves a full upper bound for each priced call, including agent follow-ups and compaction. A response with verified input and output usage settles the reservation at those undiscounted rates. Calls with unknown usage retain the bound in the month they started. The settings figure includes those amounts and can be above actual billing. The ceiling covers priced inference from VMIS under the configured bounds. Account fees, taxes and usage elsewhere in the provider account are outside its scope. Use a dedicated provider project and an independently enforceable provider ceiling where available, and compare VMIS totals with its billing records.

With a monthly cap enabled, paid inference currently supports direct OpenAI Responses calls for configured models. Other paid adapters are blocked until their cost bounds and usage accounting are supported. Loopback Ollama and the private deployment Ollama host run under the request and concurrency limits. Remote Ollama guidance falls back to keyword search while the spending cap is enabled. Approved OpenAI calls are recorded even while the app ceiling is off.

`POST /api/v1/assistant/chat/stream` requires a bearer token. The dashboard sends a `conversation_id`, unique `turn_id`, `content`, `create` on the first turn and, when available, the dashboard `page_path`. The endpoint also accepts the older stateless `messages` payload, which runs without tools. It returns SSE `start`, `progress`, `composing`, `delta`, `action`, `done`, and sanitized `error` events, with keep-alives. An `action` event carries a pending confirmation card; nothing has changed when it arrives. For a saved turn, `start` follows the prompt commit and `done` follows the reply commit. Duplicate turn IDs and overlapping writes are rejected. PostgreSQL holds a short-lived conversation lease and releases it on completion or cleanup. Expired leases allow recovery from worker crashes.

The conversation list and turn list are paginated and owner-only. Reopening a chat rechecks permissions for the underlying records. Vimo also checks its capability switches and grants before reusing saved guide content, report filters or event summaries in a model request. Answers that depended on events the user can no longer see are shown as restricted. Saved turns list their confirmation cards with the current status. Answers built on tool results are excluded from compaction; for answers that used only platform guides, the user's question is kept. Deleting a conversation also deletes its offers; changes already confirmed stay in place.

Vimo receives the recent turns word for word, each text up to 4,000 bytes, and a rolling summary of the earlier ones. A long chat is summarized automatically:

| When | Limit | What happens |
| --- | --- | --- |
| After a reply | 16,000 bytes of unsummarized text (about 4,000 tokens) or 20 turns | A background task makes the summary within 90 seconds. Nobody waits, and the next question can be sent at once. |
| Before a reply | 24,000 bytes or 30 turns | Only if the background summary did not happen. The reply waits up to 20 seconds. |

The latest turns stay word for word: up to 6,000 bytes or eight turns, and always at least two. The limits are in [memory.py](../../../server/app/modules/assistant/services/memory.py) and the background task is in [background_memory.py](../../../server/app/modules/assistant/services/background_memory.py). A worker runs at most four at a time. If the chat is cleared or compacted meanwhile, the older result is dropped. If the server stops, the summary is made after a later reply.

A summary uses completed turns without tool-derived evidence, plus the questions from guide-only turns. Summary calls to Ollama run without thinking, which would otherwise use up the output limit, and an overlong summary is shortened. The complete transcript remains available through pagination. `/compact` works through every older turn in the same batches, with up to 90 seconds per batch and 150 seconds in total, and saves after each batch. If time runs out or a later batch fails, the finished part is kept and the response says some turns remain. Stopping, reloading or leaving the page cancels the provider call and frees the chat. A deployed proxy needs a read timeout above 150 seconds on this route. If automatic compaction fails, Vimo shows no divider, preserves the previous summary and cursor, uses recent turns, and waits at least one minute before trying again on that conversation. Interrupted turns retain the user's prompt in the transcript. Partial replies and provider thinking are excluded from saved history and future model context.

The backend closes its authentication database session before contacting a provider, rechecks the bearer session and active settings during long streams, bounds output and time, and closes upstream work on cancellation. A PostgreSQL-backed per-user request limit defaults to 20 per minute. A Redis lease permits one active Vimo request per user and up to `VIMO_MAX_ACTIVE_STREAMS` (default 50) across workers sharing the same Redis, `VIMO_STREAM_NAMESPACE`, and limit value. Chat and Y-VIA drafting share this budget. Compaction uses the parent chat lease. Standalone generation retains its existing two-call per-worker limits for each feature. Admission fails closed when Redis is unavailable. OpenAI, Groq, OpenRouter and compatible integrations reuse the worker HTTP pool. Anthropic, Gemini and Ollama currently use request-scoped SDK clients.

Leases use Redis server time and expire after 240 seconds, exceeding the 180-second stream timeout. A worker crash can therefore temporarily occupy capacity until expiry. Active streams stop when periodic lease validation fails. Redis state loss or failover can temporarily weaken the concurrency guarantee until existing streams detect lost leases; provision a private, dedicated/no-eviction Redis deployment with appropriate availability and monitor it. These defaults are not capacity claims.

Assistant backend code lives in `server/app/modules/assistant/`:

- `agent/`: the runner, per-turn context and live authorization, prompt sections, page hints and middleware.
- `tools/`: one module per tool family, each declaring its tools in a `ToolSpec` registry.
- `actions/`: change handlers, the proposal and confirmation lifecycle, and their schemas.
- `routers/`: chat, conversations, actions and settings.
- `services/`: streaming, memory, admission and usage.
- `providers/`: provider configuration.

The agent is compiled per request; its graph keeps no conversation state between requests. Each tool call is limited by a per-turn budget of 10 calls and a 15-second timeout, and failures return safe messages instead of internal details. To add a tool, declare a `ToolSpec` with its capability and permissions and call permission-checked domain services. To add a change, implement an `ActionHandler` with `prepare` (read-only validation and preview) and `execute`, and register it.

The client uses memory-only access tokens, retries authentication before streaming and handles split UTF-8/SSE frames. If it loses the stream, it checks the saved turn before offering a retry. The browser cannot select arbitrary provider URLs.

Stream completion logs contain the provider, outcome, elapsed time, time to first chunk, time to first answer text, and output size. Standalone admission and provider logs record the operation, outcome and elapsed time. Compaction logs record the provider, outcome and elapsed time. These diagnostics exclude messages and credentials. Monitor admission failures, timeouts and provider errors alongside Redis, database, connection-pool and provider capacity. SSE response buffering and idle timeouts must also be configured at the deployed proxy.

## Verification

Run the assistant admission, streaming-capacity, and conversation integration tests with disposable PostgreSQL and Redis. The mixed-admission case uses separate Redis clients to exercise busy responses, cancellation and release after a provider timeout. The conversation test measures time to first answer text on normal turns, a failed compaction turn, and the next turn during the cooldown. Use the report, guidance and action suites to verify expected facts, source links, confirmation and keyword fallback.

Before rollout, repeat representative cases with synthetic records through the chosen staging model and proxy. Verify tool calls, confirmation cards and draft outputs, report claims against fixture values and citations, and streaming under mixed load. Confirm provider data handling, conversation retention and deletion, and trace access with the organization before using real data.

Backend unit tests: `python -m pytest tests/unit/assistant -q` from `server/`, using synthetic credentials and mock transports. The admission and capacity integration tests require `TEST_VIMO_REDIS_URL=redis://127.0.0.1:56379/0` pointing to disposable Redis; the capacity test also requires a migrated disposable `TEST_DATABASE_URL` following the test guide. They exercise concurrent admission, socket streaming and disconnect cleanup with a synthetic provider, not production capacity. Frontend: `pnpm test:unit features/assistant`, `pnpm typecheck`, targeted ESLint/Prettier and `node scripts/verify-assistant.cjs` from `client/`. Browser fixtures mock the provider/backend; live models, real credentials, production deployment and database migration are separate checks.
