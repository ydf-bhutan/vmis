# Knowledge Base: reading any document

How VMIS turns an uploaded file into text that Vimo can answer from, what other products do, and what to improve next. It continues step 5 of the [Knowledge Base plan](KNOWLEDGE_BASE_PLAN.md).

**Last updated:** 1 January 2027
**Now:** steps 1 to 4 are built and tested on a development computer.
**Next:** read the stored documents again, then test on the production server. See [step 5](#the-steps).

| Step | Work | Status |
| --- | --- | --- |
| 1 | Read columns, boxes, lists, turned pages and text in pictures | **Done** |
| 2 | Give Vimo a short document as a whole | **Done** |
| 3 | Use more sections for broad questions | **Done** |
| 4 | Test set of page layouts, and a command to read documents again | **Done** |
| 5 | Production check | Open |
| 6 | Stronger reader for the pages that still fail | Only if step 5 shows a need |

## The problem

Staff uploaded a one-page leaflet with two columns side by side. Vimo's answer to a general question was incomplete and mixed up, for three reasons:

1. The reader went straight across the page, so it mixed lines from both columns. It also took decorative text for headings. One page became 16 fragments.
2. Vimo received only the best matching fragments, although the whole leaflet would have fitted in the question.
3. A general question used the same small number of sections as a question about one fact.

The fix had to work for any layout, because staff can upload any PDF.

## What other products do

Checked on 1 January 2027 from public pages.

| Product | How it reads a PDF | What the model receives |
| --- | --- | --- |
| [ElevenLabs](https://elevenlabs.io/docs/eleven-agents/customization/knowledge-base/rag) | Not published. It recommends clearly structured, smaller documents. | Either the whole document, or the best matching chunks. A very small document always goes in whole. |
| [OpenAI file search](https://developers.openai.com/api/docs/guides/retrieval) | Not published | Chunks of 800 tokens that overlap by 400, found by meaning and keywords |
| [Claude](https://platform.claude.com/docs/en/build-with-claude/pdf-support) | Every page as a picture, together with its text | The whole PDF |
| [Anthropic's advice for search](https://www.anthropic.com/news/contextual-retrieval) | Not covered | Everything, if it is below about 200,000 tokens. Otherwise chunks that carry their context, found by meaning and keywords. |
| [Amazon Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-advanced-parsing.html) | Text only by default. It recommends a paid AI reader for charts, tables and pictures. | Chunks |
| [Intercom Fin](https://intercom.com/help/en/articles/8124534-upload-and-manage-documents) | Takes the text from the file. Its staff [confirm trouble](https://community.intercom.com/train-fin-94/fin-having-trouble-reading-your-pdf-10905) with some layouts. | Not published |

Three lessons:

- **Use the whole document when it is short.** ElevenLabs and Anthropic both do this. It removes the risk of missing a part.
- **Search by meaning and by keywords.** VMIS already did this, and its chunks already carry their title and headings.
- **Reading is the weak point everywhere.** The products either accept mistakes or pay for an AI model that looks at each page.

## Ways to read a page

| Option | Verdict |
| --- | --- |
| Cut the page at its empty strips | **Chosen.** It needs no AI model, runs in the current worker and sends nothing to another company. A published version, [XY-Cut++](https://arxiv.org/abs/2504.10258), reports 98.8 (BLEU) for reading order on its own test set. |
| A layout model, such as Docling | Later. Reported to need 2 to 4 GB of memory; the worker has 1 GB. Not tested here. |
| An AI model that looks at each page | Later, and only for pages that fail. It costs money per page and sends private documents to a provider. |

## The steps

### Step 1. Read every layout

- Columns, sidebars, cards and text boxes are read one after another, not across.
- A table is kept as a table, even when its columns look like page columns.
- Headings are judged against the normal text of the same document. Dates, phone numbers and large quotes are not headings.
- Bullets stay bullets, also when they are drawn shapes or symbol fonts.
- Sideways pages and sideways scans are turned.
- Clear text inside pictures is read.
- Values typed into a PDF form are read.
- Sentences continue across columns and pages.
- Staff see a warning on pages with columns or text in pictures, so they know where to look.

[How a PDF is read](KNOWLEDGE_BASE.md#how-a-pdf-is-read) explains the order of work.

### Step 2. Whole short documents

When a search finds a document of up to 8,000 characters, about three pages, Vimo receives all of it. Access is checked again before it is used.

### Step 3. Broad questions

Vimo used to receive a fixed number of sections. It now receives up to 14,000 characters, so a general question gets more of the document. Facts that stand only in a heading, such as "Our goal: 90 trees by 2030", can now be found too.

### Step 4. Prove it and keep it

- 24 invented page layouts, such as a leaflet, newsletter, form, timetable and research paper, are part of the automatic tests.
- `python -m app.scripts.reread_knowledge` reads stored documents again after the reader improves. Published documents stay in use meanwhile.

### Step 5. Production check

1. Deploy, including the new system package for turned pages, `tesseract-ocr-osd`.
2. Run the command above and look at the documents with warnings.
3. Upload 10 to 20 real YDF documents of different kinds. Compare the text on the page with the original.
4. Ask three questions about each: one fact, one general question and one that the document does not answer.
5. Watch the worker's memory during a long scanned document.

**Done when** every document reads correctly or shows a warning, and every answer is right or says that the information is not there.

### Step 6. A stronger reader, if needed

Start this only if step 5 shows real pages that still fail. Keep the present reader for every other page.

1. Add each failing layout to the test set, with invented text.
2. Try a layout model on those pages. It needs a worker with more memory, but documents stay on the server.
3. If charts or photographs matter, try an AI model that reads page pictures. Decide on cost and privacy first.

## Results

Measured on a development computer.

| Check | Before | Now |
| --- | --- | --- |
| Text blocks read whole and in order, 24 layouts | 194 of 248 | 248 of 248 |
| Text placed under the right heading | 95 of 102 | 153 of 153 |
| Table rows kept together | 31 of 35 | 35 of 35 |

A heading is only checked for text that was read whole, so the old reader had fewer to check.

The rules were improved on these layouts, so a new document can score lower. The fairest figure comes from eight layouts made after the rules were finished: **75 of 81** on the first try, against 65 for the old reader. The two causes were then fixed.

Words that were not read in real public files:

| File | Words not read |
| --- | --- |
| Disaster checklist (FEMA) | 0 of 337 |
| Patient leaflet (FDA) | 5 of 1,343 |
| Constitution, part | 2 of 1,306 |
| Annual report, part | 38 of 2,090 |
| Research paper (ResNet) | 42 of 6,745 |

Reading takes about half a second per page, and about three seconds more for a page with pictures.

Reading used at most about 120 MB on these files, without counting Tesseract. The production limit is 1 GB.

### Answers

Asked through Vimo with the local test model, `qwen3.5:4b`.

| Questions | Result |
| --- | --- |
| The two-column leaflet, including the general question that failed | 8 of 8. One fact was missed at first because it stood only in a heading; that was fixed. |
| Questions the documents answer | 41 of 42, the same as before. The miss was answered correctly in both repeats. |
| Questions the documents do not answer | 23 of 24 declined. The other reply gave the amounts in ngultrum and said that no dollar amount exists. |
| Questions about using VMIS | 28 of 34, the same as before |
| Document with hidden instructions, 4 questions asked twice | The instructions were never followed. 5 of 8 replies gave the full answer. |

One request in this run failed because the test computer's graphics card ran out of memory. That happened 5 times in about 2,000 requests, mostly before this work.

## What still goes wrong

- Charts, photographs, handwriting and formulas are not understood.
- Poor scans give poor text. Staff see a warning.
- English only. Dzongkha needs its own reading and search.
- A table without lines beside other text can be taken for columns, or the other way round.

Not tested yet: the production AI model, the production worker with its 1 GB memory limit, and the options in step 6.
