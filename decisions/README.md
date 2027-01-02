# VMIS architecture decisions

## Audit event delivery

**Accepted.** Stage audit evidence in PostgreSQL in the same transaction as the successful business change. Snapshot the event before a source record can change or disappear. Run final insertion and retention in a dedicated Celery worker. The worker inserts by event ID and consumes the outbox row in one transaction. Existing Celery Beat and Redis supply wake-up signals.

This preserves evidence through broker outages, process restarts and rollbacks. Dashboard visibility follows worker processing, so backlog age and failures need monitoring. All producers have moved and the compatibility writer is gone. Worker-only database grants are available through separate runtime logins. They stay opt-in so that existing deployments keep working until an operator creates the roles.

See the [rollout tracker](../docs/AUDIT_COVERAGE_PLAN.md) and [deployment and recovery steps](../docs/AUDIT_LOGGING.md#data-and-operations).

## Knowledge Base search and document reading

**Accepted, 1 January 2027.** Platform guides and uploaded documents share one Knowledge Base module.

- PostgreSQL holds the text and ranks keywords with BM25 in SQL. Qdrant holds only the meaning index and can be rebuilt. The two rankings are combined by position. On 42 questions this put the right section in the top five every time; keywords alone managed 39 and PostgreSQL's built-in ranking 31.
- `nomic-embed-text:v1.5` stays the embedding model, and every chunk starts with its document title and headings.
- pdfplumber reads PDFs and Tesseract reads scanned pages. Docling is the reserve: it needs several gigabytes of memory that the current server does not have, and it was not tested here.
- A page is cut at its empty strips to find columns and boxes. This needs no AI model and keeps private documents on the server. A stronger reader is considered only for real pages that still fail; see the [reading plan](../docs/KNOWLEDGE_BASE_READING_PLAN.md).
- A document of up to 8,000 characters goes to Vimo as a whole, and a reply can use up to 14,000 characters of knowledge, so that general questions get complete answers.
- A search score never decides whether Vimo knows something. Covered and uncovered questions had overlapping scores, so a separate evidence check decides.
- The server, not the model, makes sure that a search happened. If the model replies without one, the server searches and asks it to answer again.
- Only PostgreSQL and the file storage are backed up. The Qdrant index is rebuilt from PostgreSQL with one command.

See the [plan and measurements](../docs/KNOWLEDGE_BASE_PLAN.md#what-step-0-found).

## Staff correct the text that Vimo reads

**Accepted, 1 January 2027.** A correction is a new version of the whole text, which must be published like a new file.

- Editing stored sections directly was rejected. Reading a document again would undo the change, and nobody could see what Vimo used before.
- The text is kept as Markdown with page markers, so the normal reader splits it and the source still names the page.
- The editor is Tiptap, loaded only on these pages. Its own Markdown package was tested and not used: it is a beta and added characters to tables. `prosemirror-markdown` with `markdown-it` kept the words, headings and pages of 72 test documents.

## Vimo replies appear while they are written

**Accepted, 1 January 2027.** Replies from documents and reports are checked and released one sentence, list item or table row at a time. Checking the whole reply first made people wait for all of it. Streaming without a check was rejected, because an invented figure would be seen before it could be removed.

## Vimo repairs a reply instead of ending it

**Accepted, 1 January 2027.** A sentence or row with a figure or address that the source does not hold is replaced by the line of the source. Ending the reply there and pasting the source gave half an answer and raw text. See the [plan and measurements](../docs/KNOWLEDGE_BASE_ANSWERS_PLAN.md).

- Steps that only pick lines or complete a question run at temperature 0 without a presence penalty. The defaults of `qwen3.5` discourage repeated words, which dropped items from lists of line numbers.
- Models that think get more output tokens, because thinking counts towards the limit. An empty reply from the evidence step is an error, not "nothing found".
- Checking every sentence with a second model call was not added: on the current server it would hold back each part of the reply. It is the next step if invented words, rather than figures, remain a problem.

## Vimo chat memory

**Accepted, 1 January 2027.** Vimo summarizes a chat by its size, in the background after a reply, and keeps the latest turns word for word.

- Size decides, with the number of messages only as a backstop. [Claude](https://platform.claude.com/docs/en/build-with-claude/compaction.md) and [OpenAI](https://developers.openai.com/api/docs/guides/compaction.md) start by tokens. [LangChain](https://docs.langchain.com/oss/python/langchain/middleware/built-in) and [Google ADK](https://adk.dev/context/compaction/) can use tokens or a count. The limit is about 4,000 tokens, as in the LangChain and ADK examples. Each provider's own feature was not used, because VMIS supports several providers and leaves access-controlled answers out of summaries.
- It runs after the reply. Anthropic's [session memory example](https://platform.claude.com/cookbook/misc-session-memory-compaction) also works in the background so that users do not wait.
- It runs in the API process, not in Celery. Losing one is harmless, because it is made again after a later reply, and the chat is checked before saving.
- A structured summary prompt and a longer limit were tested on `qwen3.5:4b` and kept no more facts than the present prompt. Telling the model plainly to answer from the summary did help.

## Pages adapt to the space beside Vimo

**Accepted, 1 January 2027.** Vimo takes up to a third of the window, but breakpoints measured the whole window. Pages kept wide layouts in narrow spaces on laptops.

- Tailwind's breakpoints are redefined once. Beside Vimo they measure the page, which is a CSS container. Without Vimo, and in dialogs and menus, they still measure the window.
- Rewriting every page with container classes was rejected. It would touch most dashboard files, and a new page could easily miss it.
- Opening Vimo over the page on laptops was rejected, because people ask about what is on the page.
- Tables measure whether their columns fit, because that depends on their content. Browsers without style queries scroll the widest tables sideways instead.

## Number cards match the list below them

**Accepted, 2 January 2027.** Some pages showed up to seven numbers and others none, in two designs.

- A page has at most four cards, what needs action first, and only numbers that change what someone does next. Reference lists, settings and forms have none.
- Cards are plain numbers. They first also filtered the list and the chosen one was outlined; the project owner found that confusing, so filtering stays in the menu.
- A card on a list page has the same name as a choice in the filter menu, and its number must equal that list. Each count is built from the conditions of its list, with the same permission and area, and tests compare the two.
- The Volunteers directory counts people without an address or an Organization / Institution, and inactive and active accounts.
- Counting in the list response was rejected. The list would wait for the counts, and they would be repeated for every page and search.
- The pattern follows the kind of card: a part of the knot on numbers, a corner on a card that asks for an action, a spaced row on one that names a person or record.

See the [plan](../docs/STAT_CARDS_PLAN.md).

## Bhutan only

**Accepted, 2 January 2027.** VMIS was built for people and Organizations / Institutions from any country. Y-VIA works in Bhutan, and the country made every address, filter and location rule longer.

- The country was removed from the database, not only hidden. Hiding it would have left every query and form carrying a value that never changes.
- Nationality is not asked. People who live in Bhutan without a Bhutanese CID choose "I don't have a CID".
- An Organization / Institution is identified by its name, type and location. The same name can exist in two Dzongkhags.
- Addresses outside Bhutan are cleared. Such people stay in VMIS, so Volunteers and shortlists show people without an address, and the national total on the public map counts them. Number cards and a filter on Volunteers help find them.
- Phone numbers keep the country code menu, because a parent or guardian may work abroad.

See the [plan](../docs/BHUTAN_ONLY_PLAN.md).
