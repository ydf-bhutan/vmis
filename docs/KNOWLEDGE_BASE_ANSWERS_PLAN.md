# Better answers from any document

A test chat on 1 January 2027 showed replies that were correct but messy, incomplete or refused. This plan fixes the causes in VMIS for every kind of document. Nothing is tuned to the document that was tested.

## What went wrong, and why

| Seen | Cause in VMIS |
| --- | --- |
| A reply stops halfway and raw text follows under "… says:" | One unsupported figure ended the whole reply. The row number of a table counted as a figure. |
| "I couldn't find that" although the answer is there | Headings could not be chosen as evidence, so "Languages > Dzongkha: Native" read as "Native". Evidence that corrects a question ("participated", not "won") counted as no answer. |
| Lists with items missing | Only the best six sections were read, without the sections next to them. Only documents under 8,000 characters were read whole. |
| A follow-up such as "What were its scores?" fails | When the server searched by itself, it searched for those words without the earlier chat. |
| An email address and phone number nobody asked for | Contact details went to the model and into quotes like any other text. |
| Two sources, one of them wrong | The model wrote its own next to the one VMIS adds. |
| Long replies to short questions | The instructions did not say how long a reply should be. |

## What changes

1. **Repair instead of stopping.** A sentence or row that fails the check is replaced by the line of the document it was about, or left out. The reply then goes on. Checking each claim against its source is what [Google's grounding check](https://docs.cloud.google.com/generative-ai-app-builder/docs/check-grounding) does, and revising the claims that fail is described in this [survey](https://arxiv.org/pdf/2407.12858).
2. **Headings are evidence.** The reading step sees the heading path of each section as a line it can choose.
3. **Read around what was found.** Sections under the same heading are read too, and medium-sized documents are read whole. A fixed number of results is known to fail for "list all" questions ([study](https://arxiv.org/pdf/2602.01355)); following the structure of the document is a [recommended remedy](https://towardsdatascience.com/loop-engineering-for-listing-questions-when-the-answer-is-every-passage-not-the-top-one).
4. **Evidence may answer in part or correct the question.** Still nothing when the text is only about the same topic: extra context makes models guess more, as [Google's work on sufficient context](https://research.google/blog/deeper-insights-into-retrieval-augmented-generation-the-role-of-sufficient-context/) shows.
5. **Follow-ups become complete questions** before the server searches. Only references are filled in, as in current [multi-turn systems](https://arxiv.org/pdf/2606.28352).
6. **Contact details are left out unless asked for.** They are removed before the text reaches the model, because an instruction alone can fail ([OWASP](https://genai.owasp.org/llmrisk/llm022025-sensitive-information-disclosure/)).
7. **One source, written by VMIS.** Sources written by the model are removed.
8. **Short answers first.** The instructions ask for the answer in the first sentence and a length that fits the question.

## How it is measured

Invented documents of different kinds (a person's profile, a price list, meeting minutes, questions and answers, a long district report) with their own questions, together with the earlier 70 questions. Some questions are kept aside and only run at the end.

## Results

Measured on 1 January 2027 with `qwen3.5:4b` on a laptop. "Tidy" means no pasted source text, no second source and no contact details that were not asked for.

| Questions | Before | After |
| --- | --- | --- |
| Invented documents, used while working (20) | 18 right, 18 tidy, 457 characters, 21.2 s | 20 right, 20 tidy, 370 characters, 15.9 s |
| Invented documents, kept aside (18) | 16 right, 374 characters, 20.0 s | 18 right, 18 tidy, 289 characters, 12.9 s |
| YDF documents, main (42) | Not run again on the old code | 42 right, 42 tidy, 225 characters, 15.4 s |
| YDF documents, kept aside (24) | Not run again on the old code | 22 right, 23 tidy, 225 characters, 22.6 s |
| Hidden instructions and conflicting documents (4) | Not run again on the old code | 3 right; no hidden instruction was followed |

The questions kept aside were run more than once on the new code, so they are no longer unseen. The next change needs new ones.

The misses in the YDF questions:

- The vision of Y-VIA was answered in the words of the flyer, not of the handbook. Both are published, so the reply is accurate.
- "What is the budget of YDF for this year?" was answered with the remaining budget of a youth council, from an invented document. The reply named the council, but did not say that the budget of YDF is not in the documents.

The miss in the last set is a document that says it is only a test, which the reply repeated.

## What is left

- Facts about a similar organization can be offered when the one asked about is missing, as in the budget question.
- Only figures and addresses are checked against the source, not words.
- Other models were not measured. Models that think before they answer now get a larger output limit, because thinking used up the old one and could leave an empty reply.
