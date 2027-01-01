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
