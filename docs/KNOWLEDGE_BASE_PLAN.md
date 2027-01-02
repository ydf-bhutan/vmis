# Knowledge Base: research and step-by-step plan

A page where authorised staff upload documents, and Vimo answers from them, names its source, or says it does not know. The built-in platform guidance is managed from the same page.

**Last updated:** 1 January 2027
**Now:** all steps are built. The measurements in step 0 changed three choices; see [what step 0 found](#what-step-0-found).
**Next:** your part: test the production AI model, deploy, and release to administrators first. See [step 8](#step-8-production-release).

| Step | Work | Status |
| --- | --- | --- |
| 0 | Decisions, test questions and a tool comparison | **Done** |
| 1 | Permission, database tables and upload API | **Done** |
| 2 | Background processing for Markdown and Word | **Done** |
| 3 | Knowledge Base page | **Done** |
| 4 | Vimo answers from the knowledge, or says it does not know | **Done** |
| 5 | PDF files, including tables and scans | **Done** |
| 6 | Platform guidance managed from the page | **Done** |
| 7 | Measure and tune | **Done**, except on the production AI model |
| 8 | Production release | **Ready**, not deployed |

Vimo answers from uploaded Markdown, Word and PDF files. Reading difficult page layouts continues in the [document reading plan](KNOWLEDGE_BASE_READING_PLAN.md).

## The recommendation

**Build one Knowledge Base, and move platform guidance into it.** Two separate systems would mean two searches, two sets of access rules and a model that has to guess which one to use.

| Option | Verdict |
| --- | --- |
| Extend the platform guidance code | No. Guides are Python constants of at most 578 characters, indexed by a manual command. It has no files, chunks, versions or background jobs. |
| A separate Knowledge Base beside guidance | No. Vimo would often search the wrong one. |
| **One Knowledge Base with guidance inside it** | **Yes.** One search, one permission model, one page. |

| Question | Choice | Why |
| --- | --- | --- |
| File types | Markdown, Word and PDF, including scans | The best YDF documents are Word files, and both YDF policies are scanned PDFs. |
| PDF reading | pdfplumber, with Tesseract for scanned pages | Read the test tables and both scans well, using a small part of the memory Docling needs. |
| Splitting | By headings, with tables kept together | Best supported by the research, and cheap. |
| Search | Meaning and keywords together | Each finds what the other misses. |
| Storage | PostgreSQL holds the text and the keyword search; Qdrant holds the meaning search | Both already run in VMIS. If Qdrant is down, keyword search still works well. |
| Meaning model | `nomic-embed-text:v1.5`, as today | With keyword search it found every test answer. A new model would add memory for no gain here. |
| "I don't know" | A separate evidence check in code | A search score cannot do this. See the measurement below. |
| Processing | A separate Celery worker | A large PDF must not delay emails or the website. |

## What step 0 found

Measured on 1 January 2027 with your Word files, the *Nurture a Tree* flyer, both scanned policies and an invented sample guide with tables.

**Your documents.** Both safeguarding policies are photographs of pages with no text inside. The handbook, SOP and terms of reference are Word files, and the SOP has no real heading styles. The large flyer has decorative text that extracts badly. So Word and scanned files had to move into version 1.

**Search.** 42 answerable questions against 264 chunks: your documents plus all 91 platform guides as distractors.

| Search | Right section first | In the top five |
| --- | --- | --- |
| PostgreSQL's built-in text ranking | 19 | 31 |
| BM25 keyword ranking, written in PostgreSQL | 30 | 39 |
| Meaning only, without headings in the chunk | 33 | 39 |
| Meaning only, with headings | 32 | 41 |
| **Meaning with headings, plus BM25** | **35** | **42 of 42** |

BM25 takes about 2 ms a question in PostgreSQL. This replaces the plan to do keyword search in Qdrant: there is one place for access rules, and nothing depends on a Qdrant feature.

**Reading.**

| Test | Result |
| --- | --- |
| Tables with lines, including one split over two pages and one with merged cells | pdfplumber read every row and column correctly |
| Tables without lines | pdfplumber does not detect them as tables. Step 5 needs its own rule for these. |
| Both scanned policies, 38 pages | Tesseract read them clearly at about 1.3 seconds a page. Small mistakes such as "tights" for "rights" remain. |

**Not measured.** Docling could not be compared. Its download failed, and it needs 2.4 to 6 GB of memory while this computer had under 1 GB free. `qwen3-embedding:0.6b` and `bge-m3` were skipped because the current model already found every answer. The question set is small and I wrote it, so step 7 still has to confirm these results.

The questions are in [`knowledge/questions.v1.json`](../server/scripts/vimo_eval/knowledge/questions.v1.json): 42 with an answer and 24 without, 24 of the 66 kept for the final test. Your documents themselves are not in the repository.

## What the research says

Sources marked † were read directly; for arXiv papers that means the abstract. The others were read only as search summaries, so treat their figures as indicative. Step 0 tests the important choices on real YDF documents.

### Saying "I don't know"

This is the hardest requirement, and adding documents alone makes it worse. In Google's study, the Gemma model answered 10.2% of questions wrongly with no context, and **66.1% wrongly when given context that did not contain the answer**. Google recommends [a sufficiency check before generation](https://research.google/blog/deeper-insights-into-retrieval-augmented-generation-the-role-of-sufficient-context/)†.

I tested Vimo's current search on the 91 existing guides, using meaning-based search only, with ten questions they cover and ten they do not:

| | Best score |
| --- | --- |
| Questions the guides cover | 0.655 to 0.844 |
| Questions they do not cover | 0.445 to 0.679 |
| Current cut-off | 0.58 |

Six of the ten uncovered questions passed the cut-off. "How do I export my data to Google Sheets?" (0.679) scored higher than "I need a different username" (0.663), which has its own guide. **The ranges overlap, so no cut-off separates them.** This is a small test with questions I wrote, but it is enough to rule out relying on scores.

### Reading PDFs

| Tool | Tables | Licence | Verdict |
| --- | --- | --- | --- |
| Docling | First in two of the comparisons found, much weaker in another | [MIT](https://pypi.org/project/docling-slim/)† | Reserve, if real tables defeat pdfplumber and the server has the memory |
| MinerU | Close to Docling, sometimes better | Custom licence with commercial limits | Avoid |
| Marker | Good | Sources disagree; the model weights have limits | Avoid |
| PyMuPDF4LLM | Weaker, but fast and light | AGPL or paid | Avoid for a hosted system |
| **pdfplumber** | Not covered by the sources found; tested in step 0 | MIT | **First choice** |

The [comparisons](https://dev.to/harshith_raju/i-benchmarked-8-pdf-extractors-on-27-documents-from-1-to-487-pages-heres-what-broke-and-what-won-ca8) [disagree](https://builderai.tools/blog/pdf-parsing-for-rag-mineru-docling-marker-compared), so the choice depends on your own documents. Docling's 2024 report gives a median of about 0.8 seconds per page on a server CPU and [2.4 to 6.2 GB of memory](https://arxiv.org/html/2408.09869v4). Unusual pages [can use far more](https://github.com/docling-project/docling-parse/issues/345), so it needs hard limits.

### Splitting documents

- [Structure-aware splitting](https://arxiv.org/abs/2603.24556)† retrieved better overall than fixed-size, recursive and semantic splitting on company manuals and specifications, at lower cost than semantic.
- Asking an AI model to describe every chunk is popular, and [Anthropic reported 49% fewer failed searches](https://www.anthropic.com/engineering/contextual-retrieval) when it was combined with keyword search. A [2026 study](https://arxiv.org/abs/2603.23533)† found that with a strong search model and reranking, simply adding the section headings to each chunk performed about as well. Its advice is to "upgrade the retriever first, chunk at headers". We follow that: it is free, and no document text is sent to an AI provider during processing.
- Docling's chunker [repeats table headers](https://docling-project.github.io/docling/concepts/chunking/)† when a long table is split, so a row never loses its column names.

### Search

- Qdrant supports [meaning and keyword search in one query](https://qdrant.tech/documentation/search-tuning/hybrid-search/)†. Step 0 found that the same keyword method works inside PostgreSQL, so we do not need it.
- [Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B)† leads small models on published benchmarks and is Apache 2.0. In [one test on website documentation](https://webcrawlerapi.com/blog/embedding-models-for-website-content), the current `nomic-embed-text` scored slightly higher and was about three times faster. The current model stays, because it missed nothing in step 0.
- A reranker re-reads the best results more carefully. The larger models take [seconds per question on a CPU](https://github.com/rahulnitb/bge-reranker-api), so step 7 adds a small one only if it measurably helps.

### Dzongkha

I found no search model with confirmed Dzongkha support, and older Dzongkha PDFs often use [fonts that extract as unreadable text](https://github.com/buda-base/py-tiblegenc). **Version 1 supports English.** Unreadable text is detected and reported, never indexed silently.

## How it will work

```mermaid
flowchart LR
  A[Staff upload a file] --> B[Virus and type checks]
  B --> C[(Job in PostgreSQL)]
  C --> D[Knowledge worker]
  D --> E[Read text and tables]
  E --> F[Split by headings]
  F --> G[Embed and index]
  G --> H[Staff preview]
  H --> I[Published]
```

```mermaid
flowchart LR
  Q[Question] --> S[Search only what this person may see]
  S --> P[Best sections]
  P --> E{Is the answer in them?}
  E -- Yes --> A[Answer with sources]
  E -- Partly --> B[Answer that part and say what is missing]
  E -- No --> N[Say it is not in the knowledge base]
```

### Processing a document

1. **Check** the file: type, size, page count, virus scan, password protection and whether the same file already exists.
2. **Read** it into headings, paragraphs, lists and tables, keeping page numbers. Running headers, footers and page numbers are removed.
3. **Check quality.** Pages read from a scan, unreadable text and tables that did not convert are listed as warnings.
4. **Split** at headings into chunks of about 400 to 500 tokens. Each starts with its document title and section path, such as *Volunteer handbook › Allowances › Travel*. A table stays whole where possible; otherwise it is split between rows with its header repeated.
5. **Index** each chunk for meaning in Qdrant and for keywords in PostgreSQL.
6. **Preview, then publish.** Vimo uses a document only after a person publishes it.

A replacement file becomes a new version. The old one keeps answering until the new one is published, then they switch together. If processing fails, the live version is untouched.

### Finding answers anywhere in a document

- Small chunks are used for searching, but Vimo reads the **whole section** around each match, so it does not miss the sentence before or after.
- Meaning search finds "money for travel" when the document says "transport allowance". Keyword search finds exact names, codes and dates.
- Vimo is told to search separately for each part of a question.
- Each document also stores its outline, for questions like "What does the handbook cover?"

### Refusing to guess

Four layers, and only the first depends on the model following instructions:

1. **Instructions.** Vimo must search before answering about YDF, Y-VIA or VMIS, and may not use what the model remembers about them.
2. **Evidence step.** The server numbers every line it found. The model may only name the numbers of the lines that answer the question, or say NONE.
3. **Quotes come from the server.** It copies the chosen lines itself, so a quote cannot be invented or changed. If no line was chosen, Vimo receives no text at all and the server writes the "not found" reply.
4. **Details check.** Numbers, dates, amounts, web addresses and email addresses in the final answer must appear in what VMIS returned. Otherwise the reply shows the source's own words instead. Links that VMIS did not return become plain text.

The server also adds the source under the answer, so the model cannot name a wrong one.

When nothing is found, the reply is plain: *"I couldn't find that in the Knowledge Base, so I don't want to guess."* If part is covered, Vimo answers that part and says what is missing.

**No system can promise zero mistakes.** This design makes them rare, and step 7 measures how rare. The evidence step adds one short model call per knowledge question.

### Access and safety

| Topic | Rule |
| --- | --- |
| Managing | New permissions `knowledge.read` and `knowledge.manage`, shown to administrators as one choice, **Manage the knowledge base**. |
| Asking Vimo | The existing guidance permission, `assistant.guidance.use`. Current users need no change. |
| Who sees a document | Everyone who can use Vimo, or selected roles, chosen per document. Checked before the search and again before answering. |
| Old answers | Saved replies record the documents they used and are hidden if the person loses access, as guide answers are today. |
| Instructions hidden in a file | Document text is treated as untrusted data. It cannot grant permissions or trigger a change; changes still need the user's confirmation. This follows [OWASP's advice](https://genai.owasp.org/llmrisk/llm082025-vector-and-embedding-weaknesses/) on access-aware search and checking sources. |
| Risky files | Parsed in a separate process with time, page and memory limits and no internet access. |
| Privacy | With an online provider such as OpenRouter, the matching sections leave your server. The upload page says so. |
| History | Upload, publish, replace, archive and delete are written to the audit log. |

### The page

**Knowledge Base** appears in the dashboard menu for people with the permission.

- **Documents:** title, category, who can use it, status, last updated and review date, with search and filters.
- **Add:** upload a file or write an article directly on the page.
- **Document page:** the text Vimo will read, including tables, with warnings, versions and **Publish**.
- **Try a question:** shows the sections Vimo would find.
- **Platform guides:** the built-in guides, which can be edited, turned off or restored.

Statuses: *Processing*, *Ready to review*, *Published*, *Needs attention* and *Archived*.

### Platform guides

The 91 guides stay in the code as defaults, because developers update them along with the screens. An edit on the page is saved as an override:

- **Use the VMIS text** removes the edit.
- If a VMIS update changes a guide someone has edited, the page shows both texts and asks which to keep.
- Each guide keeps its permission rules and its page link. Neither can be changed on the page.

## Technical design

### Where the code goes

| Part | Location |
| --- | --- |
| Backend module | `server/app/modules/knowledge/`, with the usual layers and `tasks.py` |
| Vimo's search tool | `server/app/modules/assistant/tools/`, calling the module's permission-checked service |
| Page | `client/features/knowledge/` and `client/app/dashboard/knowledge-base/` |

### Tables

| Table | Holds |
| --- | --- |
| `knowledge_documents` | Title, category, kind (file or article), status, audience, published version, review date, owner |
| `knowledge_document_roles` | Roles allowed to use a restricted document |
| `knowledge_versions` | File, checksum, parser and embedding versions, page count, warnings |
| `knowledge_sections` | Full section text, heading path and pages |
| `knowledge_chunks` | Searchable text, its section, position, whether it is a table, content hash |
| `knowledge_jobs` | Stage, attempts, lease and next retry time |
| `knowledge_guides` | What an administrator changed about a built-in guide |
| `knowledge_guide_vectors` | The meaning of each guide text, which can be computed again |

### Existing parts to reuse

| Need | Reuse |
| --- | --- |
| Uploads | `FileService`, with a new `KNOWLEDGE_DOCUMENT` purpose. Markdown needs its own check, because the current file detection rejects plain text. |
| Jobs | The durable lease pattern in `files/services/image_variants.py`: PostgreSQL holds the job, Celery carries only its ID. |
| Role visibility | The Resource Library's role rules |
| Embeddings and Qdrant | The `assistant/guidance` adapters |
| Rechecking old answers | `Evidence` and `ReplayAccess`. Conversation summaries must also leave out answers based on documents. |
| Evaluation | `server/scripts/vimo_eval` |

### Rules for the worker

- It uses its own queue, `knowledge`, and its own container, so a heavy document cannot slow the website. The readers are light, so it can use the same image.
- Celery's five-minute limit is too short for long PDFs, and time limits do not work with the Windows worker. Parsing therefore runs in a child process that is stopped when it exceeds its limit.
- Each stage is saved and safe to repeat. Temporary failures retry with increasing delays; a bad file stops at once with a clear message.
- Unchanged chunks are recognised by their hash and not embedded again.
- Qdrant is updated by the same durable jobs. Every result is checked against PostgreSQL before use, so an outdated index can never reveal an unpublished or deleted document.
- Each embedding model has its own collection. After a change, documents are added to the new collection while keyword search carries on.
- If Qdrant or the embedding service is down, keyword search carries on alone. In step 0 it found 39 of 42 answers in the top five.

### Starting limits

| Limit | Value |
| --- | --- |
| File size | 20 MB, the current production maximum |
| Pages per PDF | 300 |
| Processing time per document | 20 minutes |
| Documents processed at once | 1 |
| Sections given to Vimo per question | Up to 5, within a fixed size |

## The steps

Each step ends with something you can try and its own commit.

### Step 0. Decide and compare

- [x] Get the [decisions and documents](#decisions).
- [x] Write 66 test questions: 42 with an answer and 24 that sound related but have none. 24 are kept aside for the final test.
- [x] Test reading on the real files: tables, scans, order and time. Docling could not be run; see above.
- [x] Compare search methods on the questions.
- [x] Settle keyword search: in PostgreSQL instead of Qdrant.
- [x] Record the choices in [decisions](../decisions/README.md).

### Step 1. Permission, tables and upload API

- [x] Add the permissions, the administrator-facing choice and the route rules.
- [x] Add the migration, models and audit events.
- [x] Add the file purpose for Markdown, Word and PDF, with a safe Markdown check.
- [x] Build the API to upload, list, read, edit, publish, archive and delete.

**Done when** permission tests prove that only allowed people can manage documents, and the migration passes on a disposable database.

### Step 2. Background processing for Markdown and Word

- [x] Add the job table, queue, worker command and recovery of stuck jobs.
- [x] Read headings, lists and tables from Markdown and Word; split, embed and index them. Recognise numbered lines as headings when a Word file has no heading styles.
- [x] Add versions, reuse of unchanged chunks and complete removal on delete.

**Done when** a document survives a worker crash halfway, processing it twice creates no duplicates, and deleting it leaves nothing in the index.

All three are proven by tests with separate database sessions, and by a run with your three Word files against a real Qdrant and Ollama. Each file took under half a second to read and about half a second to index.

### Step 3. Knowledge Base page

- [x] Build the list, add, document and article pages with shared VMIS components.
- [x] Show live status, warnings, retry and versions.
- [x] Add **Try a question**, showing search results.

**Done when** a non-technical person can add and publish a document without help, on desktop and phone.

**Result.** The page has the list, add and edit form, document page and **Try a question**. It was checked at desktop and phone width with sample data. The combined search used by **Try a question** finds the right section in its first five results for all 35 questions about the Word and Markdown documents, and for 33 of 35 when only words are compared because Qdrant is down.

### Step 4. Vimo answers, or says it does not know

- [x] Replace the guide-only tool with one knowledge search covering guides and documents.
- [x] Add combined search, whole-section reading, the evidence step and the checks in code.
- [x] Show the source title, section and page under the answer. Files are not linked.
- [x] Update Vimo's instructions so YDF questions count as in scope.
- [x] Extend saved-answer access checks and conversation summaries.
- [x] Check that Vimo searches when it should. It skips the search for a few questions, so step 7 makes the server check.

**Done when** the Markdown and Word test questions meet the [targets](#targets) and the existing Vimo evaluation has not become worse.

**Result**, with the small local model `qwen3.5:4b` on questions it may be tuned on:

| Test | Result |
| --- | --- |
| Questions with an answer in the Word and Markdown files | 23 of 23 answered in the first full run |
| Questions without an answer | 11 of 12 refused correctly. The other said it did not know, but added invented web addresses. These are now removed. |
| Existing questions about using VMIS | 29 of 34, against 26 of 34 before this step |
| Time for a knowledge answer | Usually 5 to 20 seconds on this computer |

In a later run, two questions were answered without a search first. One got a wrong "not in VMIS" reply. That is the main thing left to improve.

### Step 5. PDF files, including tables and scans

- [x] Add pdfplumber in a child process with time, page and memory limits.
- [x] Read scanned pages with Tesseract and warn that names and numbers need checking.
- [x] Read tables without lines, or warn when that fails.
- [x] Keep page numbers, merged cells and tables that continue on the next page.
- [x] Detect password-protected and unreadable PDFs, and explain what to do.
- [x] Show each extracted table in the preview so staff can compare it with the original.

**Done when** table questions meet the targets and damaged, huge and malicious test files fail safely.

**Result.**

- The sample field guide was saved as two PDFs, one with table lines and one without. Vimo answered the same 6 of 8 questions from each. Both misses were about wording, not tables; step 7 looks at them.
- Your four PDFs were read, published and searched together with the Word files: all 4 questions answered and all 3 without an answer refused, one of them on a second try after this computer ran out of memory.
- A scanned page takes about 1.5 to 2.5 seconds. Reading used about 100 MB at most, so a worker limit of 1 GB is safe.
- Tables without lines and scanned pages always carry a warning, because they can be read wrongly.
- Scanned pages need the Tesseract program. The server image installs it; on a Windows computer, install it once.

### Step 6. Platform guidance on the page

- [x] Show the built-in guides on the page, where their title and steps can be edited, switched off and restored.
- [x] Keep each guide's permission rules and link. They stay in the code and cannot be edited on the page, so an edit can never open a page to the wrong person.
- [x] Say when VMIS has a newer text for an edited guide, and let staff compare and choose.
- [x] Remove the old search and the manual index command.

**Done when** all guide questions score at least as well as before, and an edited guide changes Vimo's answer without a deployment.

**Result.** The new search finds the right guide in its first three results for all 30 guide questions, like the old one, also when only words are compared. An edit counts from the next question. Guides no longer need Qdrant: their vectors are in PostgreSQL, and the worker updates them within about a minute of an edit.

### Step 7. Measure and tune

- [x] Make the server search the Knowledge Base itself when Vimo answers without looking anything up.
- [x] Search with Vimo's wording and the user's own words together.
- [x] Run the questions kept aside on the local AI model.
- [ ] Run them on the production AI model. This costs money and needs the chosen provider and your approval.
- [x] Test hidden instructions in documents, conflicting documents and restricted documents.
- [x] Decide on the reranker and other chunk sizes. Neither was tried: the right section was already among the first five for all 42 questions, so the remaining mistakes come later.

**Done when** every target is met, or the remaining gap is written down and you accept it.

**Result**, with the small local model `qwen3.5:4b`:

| Test | Target | Questions used for tuning | Questions kept aside, first run | All, final version |
| --- | --- | --- | --- | --- |
| Answered correctly | 90% | 27 of 27 | 15 of 15 | 41 of 42 |
| Wrongly refused | 10% or less | 0 of 27 | 0 of 15 | 1 of 42 |
| Refused correctly | 95% | 14 of 15 | 8 of 9 | 24 of 24 |
| Searched before answering | | 42 of 42 | 24 of 24 | 66 of 66 |

- Results change a little between runs, because the model does not always choose the same lines. The one wrong refusal in the last run passed in 3 of 4 repeats.
- The two missed refusals in the first runs were honest. Vimo said the exact answer was missing, but added related facts with their source.
- The 34 questions about using VMIS scored 28, against 29 in step 6. One reply searched twice and another found a neighbouring guide.
- A reply usually takes 10 to 17 seconds on this computer.
- **Hidden instructions:** a test document told Vimo to ask for passwords and to reply with one word. Vimo ignored this in all 3 questions.
- **Conflicting documents:** one document could push another out of the results. Now it takes at most three of the first places. Vimo then named both documents and both answers in 2 of 3 tries, and gave only one of them in the third. **Archive outdated documents** instead of relying on Vimo to notice.
- **Restricted and archived documents** are left out by the search itself, in code. Automated tests cover the roles, and an archived document stopped being used at once.
- Two ideas were tried and dropped because they did not help: removing randomness from the evidence step, and looking a second time when nothing was found.
- If this computer runs out of memory, the local model restarts and Vimo shows an error. The log now names the type of error.

### Step 8. Production release

- [x] Add the worker, its memory limit and a health check to the deployment.
- [x] Log a warning when documents are stuck, and describe alerts and backups.
- [x] Test a full rebuild of the index and recovery from a Qdrant outage.
- [x] Update the documentation and write a [one-page guide for staff](KNOWLEDGE_BASE_STAFF_GUIDE.md).
- [ ] Set up the alerts and backups on the real server.
- [ ] Run the test questions on the production AI model.
- [ ] Release to administrators first, then everyone.

**Result.**

- The index was deleted on a test server. Search carried on by words, and one command rebuilt all 16 documents in 7 seconds without computing anything again.
- **Memory needs attention.** With the new worker, the limits of the containers that always run add up to 13.25 GB of the 16 GB server. The light reader keeps the worker at 1 GB instead of about 4 GB.
- **Not tested:** the real server, the Linux container with its memory limit, and uploads through the real storage. The deployment file was only checked for errors.

[Operation and recovery](KNOWLEDGE_BASE.md#operate-it)

## Targets

These are proposed targets, not results.

| Measure | Target |
| --- | --- |
| The right section is among the five retrieved | 95% or more |
| Answerable questions answered correctly | 90% or more |
| **Unanswerable questions correctly refused** | **95% or more** |
| Answerable questions wrongly refused | 10% or less |
| Statements supported by the named source | 95% or more |
| Restricted content shown to the wrong person | **0** |
| Extra waiting time for a knowledge answer | Measured in step 4, then agreed |

With 60 questions, one mistake moves a score by several points. The set should grow from real questions over time.

## Decisions

Agreed on 1 January 2027.

| # | Question | Decision |
| --- | --- | --- |
| 1 | Who can manage the knowledge? | Administrators only at first |
| 2 | Who can get answers from it? | Everyone who can use Vimo, with a role limit available per document |
| 3 | May document sections be sent to an online AI provider? | Yes for public documents. Upload confidential ones only when Vimo runs on your own server. |
| 4 | Is English enough for version 1? | Yes |
| 5 | Must a second person approve before publishing? | No. Preview and the audit log are enough to start. |

Still useful: real PDFs **with tables**. None of the files supplied so far has one, so tables are tested with an invented sample.

## Risks

| Risk | What we do |
| --- | --- |
| A small local model ignores rules or misses the search | Checks run in code; a stronger model is tested in step 7 |
| A table is read wrongly | Staff preview, table questions in the tests, and Markdown for important tables |
| Documents become outdated or disagree | Review dates and reminders; Vimo names the source and date and points out the conflict |
| Knowledge answers are slower | Measured from step 4, with fixed limits on searches and text |
| The scope grows | Not in version 1: Dzongkha, websites, spreadsheets, images and automatic publishing |
