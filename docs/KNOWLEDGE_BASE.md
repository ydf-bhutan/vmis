# Knowledge Base

Vimo answers questions about YDF, Y-VIA and VMIS from documents that staff upload and from the platform guides that ship with VMIS. This guide is for developers and operators. Staff can use the [one-page guide](KNOWLEDGE_BASE_STAFF_GUIDE.md). Research, reasons and test results are in the [plan](KNOWLEDGE_BASE_PLAN.md).

## How it works

```mermaid
flowchart LR
    staff["Staff upload a document"] --> worker["Knowledge worker reads and splits it"]
    worker --> review["Staff check and publish"]
    review --> db[("PostgreSQL · text and vectors")]
    db --> index[("Qdrant · rebuildable index")]
    question["Question to Vimo"] --> search["Search by words and by meaning"]
    db --> search
    index --> search
    search --> check["Model picks the lines that answer"]
    check -->|"Lines found"| answer["Answer with its source"]
    check -->|"None"| unknown["Vimo says it could not find it"]
```

| Part | Where |
| --- | --- |
| Pages | [client/features/knowledge](../client/features/knowledge/README.md) |
| PDF columns and reading order | [columns.py](../server/app/modules/knowledge/readers/columns.py) |
| API, jobs, file readers and search | [server/app/modules/knowledge](../server/app/modules/knowledge) |
| Vimo's search tool | [tools/knowledge.py](../server/app/modules/assistant/tools/knowledge.py) |
| Choosing the lines that answer | [knowledge_evidence.py](../server/app/modules/assistant/services/knowledge_evidence.py) |
| Checks on the finished reply | [knowledge_answer.py](../server/app/modules/assistant/services/knowledge_answer.py) |
| Search when the model did not | [unsearched.py](../server/app/modules/assistant/agent/unsearched.py) |
| Platform guides in the code | [guidance](../server/app/modules/assistant/guidance) |

## How a PDF is read

A PDF stores letters with positions, not paragraphs. The reader rebuilds the text without an AI model, so the same file always gives the same result.

1. **Level the page.** Values typed into a form become ordinary text. Text printed sideways is turned. A page that is only a picture is read with Tesseract, also when it was scanned on its side.
2. **Find tables** drawn with lines, and keep each one whole.
3. **Cut the page at its empty strips** until every area holds one column. A strip is ignored when the text beside it forms the rows of a table.
4. **Build headings, paragraphs and lists** in each area. Headings are larger or heavier than the text of that document. Dots drawn as small shapes count as bullets.
5. **Join** sentences that continue in the next column or page, and words cut at a line end.
6. **Read clear text inside pictures** and place it after the page's own text.

Staff see a warning for the pages where a mistake is most likely: columns, scans, tables without lines and text in pictures.

## Correct the text of a file

**Edit text** opens what Vimo reads from a file, as formatted text or as Markdown. Saving makes a new version, marked as corrected, with the name of the person who did it.

- The file never changes and stays available for download. The published version keeps answering until the corrected one is published.
- Replacing the file starts from the new file. Corrections do not carry over, and the form says so.
- Page numbers are kept as markers such as `<!-- page 3 -->` or `<!-- pages 3-5 -->`. A page that the file does not have is refused.
- Saving needs the version that was opened. When somebody saved a newer one, the server refuses, so no work is overwritten.
- Text that only looks like Markdown, such as a line that starts with `#`, is escaped for the editor and read back unchanged.
- Text above 30,000 characters is edited in parts. When the formatted view could lose something, that part opens as Markdown.
- Links, lists, tables and headings are kept. Pictures and colors are not. A table cell holds one line, and merged cells that are pasted are repeated in every row or column.

[editable.py](../server/app/modules/knowledge/readers/editable.py) writes this text, [markdown.py](../server/app/modules/knowledge/readers/markdown.py) reads it, and [editor](../client/features/knowledge/editor) shows it. Change the three together.

## What Vimo receives

| Step | Limit |
| --- | --- |
| Chunk, used for searching | 1,600 characters |
| Section, used for reading | 4,000 characters |
| Candidates from each of the two searches | 30 chunks |
| Checked for lines that answer | 6 sections, or up to 24,000 characters with whole short documents, and 6 platform guides |
| A document up to 20,000 characters | Checked for the answer as a whole, while there is room |
| A longer document | Sections under the same heading as a match are checked too, nearest first, while there is room |
| A document up to 8,000 characters | Given to the model as a whole |
| Given to the model for its reply | Every line that answers, the text around those lines up to 14,000 characters, the short documents, and 3 guides |

The headings above a section count as its first line, because often only they say what the text is about. A follow-up such as "What were its scores?" is written out as a complete question before the search.

## Rules the code enforces

These do not depend on the AI model.

- Only published documents are searched, and only those the person's roles allow. Access is checked again after the search, before any text reaches the reply.
- The model names line numbers; the server copies the lines. A quote cannot be invented.
- When nothing answers the question and no other lookup was made, the reply says it could not be found. Only sentences that repeat what the person said earlier in the same chat are still shown.
- In a reply built on documents, a figure, web address or email address that is not in the sources is never shown. Each sentence, list item and table row is checked before it appears, while the rest is still being written. A part that fails is replaced by the line of the source it was about, and the reply goes on. If no line clearly matches, the part is left out and the reply ends with the lines that hold the figures. Replies built only on platform guides are not checked this way.
- Saved answers are hidden when the person loses access to a document they used, or when it changes.
- Email addresses and phone numbers in documents are left out before the text reaches the model, unless the question asks how to reach someone. This is a pattern check: unusual formats can slip through, so keep private contact details out of documents.
- Only VMIS names the source. A source written by the model is removed.
- An empty reply from the evidence step is an error, not "nothing found".
- Document text is data. It cannot grant a permission or start a change.

The model still writes the sentence around the facts, so it can leave out a condition, miss a line or use a word such as "lead" that the source does not. Only figures and addresses are checked. A total that the model counted itself counts as unsupported. See the [measured results](KNOWLEDGE_BASE_PLAN.md#step-7-measure-and-tune).

## Operate it

The `knowledge-worker` container reads documents one at a time. The maintenance worker hands it work every few seconds. In development, the API starts this worker when `NOTIFICATIONS_ENABLED` and `NOTIFICATIONS_WORKER_IN_APP` are on; scanned pages also need Tesseract.

| Sign | Meaning | What to do |
| --- | --- | --- |
| `knowledge_worker` is `stale` in `/health/worker` | The worker has not reported for 30 minutes. A long document can take 25. | Check the container and its log, then restart it. Interrupted documents start again. |
| Log: `knowledge_backlog` | A job waited for 30 minutes or failed 6 times. | Check the worker, object storage, Ollama and Qdrant. Jobs retry by themselves. |
| Log: `knowledge_search_words_only` | Ollama or Qdrant did not answer. Vimo still searches by words. | Restore the service. |
| Log: `vimo_evidence_unavailable` | The AI model failed while choosing lines. | Check the provider. Vimo tells the user to try again. |
| Container stopped with `OOMKilled` | The worker used more than its memory limit. | Raise `KNOWLEDGE_WORKER_CONTAINER_MEMORY` or split the document. |

### Rebuild the index

PostgreSQL holds the text and the vectors, so Qdrant needs no backup of its own. If its data is lost, run this in the API or worker container:

```sh
python -m app.scripts.rebuild_knowledge_index
```

It queues every document and is safe to repeat. Vimo keeps searching by words until the worker has finished. In a test, 16 documents took 7 seconds.

### Read documents again after an update

When an update improves the reader, stored documents keep their old text. Run this in the API or worker container to read them again:

```sh
python -m app.scripts.reread_knowledge
```

It is safe to repeat and skips documents that are up to date. A published document stays in use while it is read. Its text changes without a new review, so look at the documents with warnings afterwards.

### Back up and restore

Back up PostgreSQL and the private storage bucket together. The bucket holds the original files, and PostgreSQL holds everything Vimo reads. After a restore, run the rebuild command.

### Change the embedding model

Change `MODEL` and `DIMENSIONS` in [embeddings.py](../server/app/modules/assistant/guidance/embeddings.py), download the model and run the rebuild command. The new model gets its own collection. Measure first: the current results belong to the current model.

## Test it

```sh
cd server
uv run pytest tests/unit/knowledge tests/unit/assistant tests/integration/knowledge
uv run python -m scripts.vimo_eval.knowledge.load_samples --qdrant http://127.0.0.1:6333
uv run python -m scripts.vimo_eval.knowledge.run --split variety --output variety.json
uv run python -m scripts.vimo_eval.knowledge.run --split main --output result.json
uv run python -m scripts.vimo_eval.knowledge.layouts score --details
```

The last command scores the reader on 24 invented page layouts and needs no services. To add one, describe it as HTML in [layouts.py](../server/scripts/vimo_eval/knowledge/layouts.py) and run `make <name>`; the unit tests then include it. The evaluation needs a disposable database with the test documents, Qdrant and a local model. The YDF documents are private, so they are not in the repository.

`load_samples` adds five invented documents of different kinds (a person's profile, a price list, meeting minutes, questions and answers, and a long district report). The `variety` and `variety-holdout` questions are about them, so anyone can run those two sets. Work with `variety` and keep `variety-holdout` for the end, so that a change is not fitted to its questions. The `main`, `holdout` and `safety` questions need the private YDF documents. The results are in the [answers plan](KNOWLEDGE_BASE_ANSWERS_PLAN.md).

## Limits

- English only. Dzongkha, websites, spreadsheets and picture files are not read.
- Charts, photographs, handwriting and formulas are not understood.
- Text inside pictures is read on the first 60 pages that have pictures.
- A corrected text has at most 1,000,000 characters. Replace the file of a longer one.
- 20 MB per file, 300 pages per PDF and 20 minutes of reading per document.
- Only the local model `qwen3.5:4b` was measured. Run the test questions again before using another model with real users.
