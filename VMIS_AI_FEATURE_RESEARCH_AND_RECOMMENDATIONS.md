# AI feature planning summary

Original research: **9 October 2026**; condensed **4 November 2026**. Planning material only: no model backend, dataset readiness, measured benefits or approved AI deployment is established. Use [current status](docs/PROJECT_STATUS.md) for implemented features; the original assessment predates events, private portfolios and evidence-review additions.

## Recommended scope

Prioritize an **Event Completion and Reporting Assistant** if coordinator interviews confirm report preparation is a recurring bottleneck. It should retrieve authorized event facts, identify incomplete or conflicting evidence, ask focused questions and draft a reviewable report. Deterministic services and authorized humans retain attendance verification, service-hour credit, eligibility and award decisions.

Compare an ordinary VMIS checklist/template, fixed AI drafting, and adaptive tool use before claiming that an agent adds value. Do not introduce AI to compensate for missing core services. Existing event/report workflows are a starting point; verified-hour calculations remain separate work.

| Candidate                       | Start with                                                     | Readiness / evaluation                                                                    |
| ------------------------------- | -------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| Event completion/reporting      | Validated facts, checklist and bounded draft                   | Confirm real templates; measure total effort including corrections and factual errors     |
| Skill normalization/search      | Catalog aliases and keyword/TF-IDF baseline, then embeddings   | Use authorized verified records; assess relevant retrieval and mappings                   |
| Evidence submission help        | OCR/field extraction with owner confirmation                   | Collect representative documents/languages; measure extraction errors and revision effort |
| Duplicate/import reconciliation | Rules, fuzzy/probabilistic candidate linkage                   | Requires actual source samples; never automatically merge identities                      |
| Onboarding guidance             | Existing eligibility reason codes and guided UI                | Add language generation only if it improves completion/support outcomes                   |
| Opportunity/team matching       | Eligibility filters, content matching and explicit constraints | Confirm selection need and data; assess relevance, coverage and exposure fairness         |
| Feedback analysis               | Agreed taxonomy, simple classifier and grounded summaries      | Requires real labeled feedback; evaluate each category and source fidelity                |
| Analytics/demand prediction     | Approved aggregates and simple statistical baselines           | Later, after representative history; use temporal evaluation and calibrated uncertainty   |

## Architecture and controls

Use existing Next.js/shadcn consumers and FastAPI domain services. Start with one bounded runner, a replaceable model adapter and typed allowlisted tools; reuse private Files, durable jobs, audit and notifications. Model choice, semantic-index deployment and OCR are future implementation decisions.

- Enforce current actor permissions, assignment scope and record ownership inside each tool; filter retrieval before exposing content. Recheck state/authorization before writes.
- Treat prompts, documents and retrieved text as untrusted data. No arbitrary SQL, unrestricted URLs, shell access or model-controlled permissions. Test direct/indirect prompt injection and cross-account access.
- Keep generated facts tied to source IDs/versions. Canonical aggregates come from services; unsupported conclusions must be identified or omitted.
- Require explicit human approval for consequential actions. Store a proposed change, validate current state, then apply through normal domain transactions/idempotency. Support cancellation, timeouts, tool failures and draft recovery.
- Minimize personal/guardian data sent to providers, redact traces, define retention and obtain approved data-use/hosting terms. Existing guardian participation consent is not AI-processing authorization.
- OCR does not authenticate evidence; anomaly scores do not establish misconduct. Avoid opaque rankings based on sensitive attributes.

## Delivery and evaluation

1. Confirm the user journey with YDF/supervisor: frequency, baseline effort, approved report template, decision authority and acceptable errors.
2. Verify the chosen workflow works without AI. Define canonical facts, scope, versioning and failure states.
3. Evaluate one enabling component or fixed draft before adaptive orchestration. Keep outputs advisory.
4. Add bounded tools only where variable tasks justify them; test stale records, contradictory evidence, denied access, provider failure and cancellation.
5. Compare equivalent tasks across baseline, fixed-draft and bounded-agent conditions. Measure full user time, corrections, factual/source accuracy, completion, latency, cost and security failures. Report sample size and uncertainty; small pilots do not establish programme-wide impact.

For ML/retrieval, separate training/evaluation by person/event/time as appropriate to prevent leakage. Measure against simple baselines on representative local data and languages; synthetic/public datasets cannot establish Y-VIA performance.

Before implementation, resolve report ownership, provider/data residency and child-data constraints, available historical data, approved hours/award policies, evaluation participants and success thresholds. No deadlines, accuracy targets or achieved gains are implied here.

## Research references (9 October 2026)

All external references were accessed during this review on 9 October 2026. Use the linked source for its actual scope; none establishes achieved benefits in VMIS.

| Source                                                                                                                                   | Relevance                                                         | Limitation                                                                            |
| ---------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| [Official VMIS background](https://vmis.bhutanyouth.org/about-us)                                                                        | Information completeness and coordination context                 | Historical background, not current operational validation                             |
| [Anthropic: Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)                                  | Distinguishing workflows and agents; keeping complexity justified | Engineering guidance; original article dates to 2024 and tooling has evolved          |
| [Yao et al.: ReAct](https://arxiv.org/abs/2210.03629)                                                                                    | Tool use with observations and adaptive steps                     | Benchmark mechanism, not volunteer-management evidence                                |
| [Samanta et al.: SWAM, 2024](https://arxiv.org/html/2408.11510v1)                                                                        | Skill/willingness-aware volunteer assignment                      | Adapted Meetup data and simulated parameters; reported gains do not transfer directly |
| [Samanta and Bhattyacharya: hybrid volunteer matching, 2026](https://arxiv.org/html/2603.15095v1)                                        | Semantic preprocessing separated from interpretable matching      | Preprint with restricted resume and synthetic data; no Y-VIA deployment evidence      |
| [Sentence Transformers: Retrieve and Re-Rank](https://sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html)  | Semantic retrieval and optional reranking                         | Local domain/language performance must be evaluated                                   |
| [scikit-learn: Feature extraction](https://scikit-learn.org/stable/modules/feature_extraction.html#text-feature-extraction)              | Conventional text-feature baselines                               | Does not establish a trained VMIS classifier                                          |
| [Splink: Fellegi–Sunter model](https://github.com/moj-analytical-services/splink/blob/master/docs/topic_guides/theory/fellegi_sunter.md) | Probabilistic linkage and match evidence                          | Identity decisions still require suitable fields and reviewed evaluation              |
| [Tesseract: Improving output quality](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html)                                       | OCR preprocessing and quality dependencies                        | Does not authenticate documents                                                       |
| [Tesseract: Language data](https://tesseract-ocr.github.io/tessdoc/Data-Files-in-different-versions.html)                                | Language/script model availability                                | Model availability is not Dzongkha accuracy evidence                                  |
| [OR-Tools: Assignment example](https://developers.google.com/optimization/assignment/assignment_example)                                 | Explicit constrained assignment                                   | A generic example; VMIS-specific team constraints need design                         |
| [pgvector documentation](https://github.com/pgvector/pgvector)                                                                           | PostgreSQL similarity search and filtered index behaviour         | Deployment support and scoped recall/latency need testing                             |
| [scikit-learn: Outlier detection](https://scikit-learn.org/stable/modules/outlier_detection.html)                                        | Candidate anomaly-detection methods                               | Unusualness is not misconduct or fraud                                                |
| [scikit-learn: Common pitfalls](https://scikit-learn.org/stable/common_pitfalls.html)                                                    | Leakage and preprocessing discipline                              | Task-specific temporal/group splits still require design                              |
| [scikit-learn: TimeSeriesSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html)          | Time-aware evaluation reference                                   | Irregular event histories may need custom splitting                                   |
| [scikit-learn: Probability calibration](https://scikit-learn.org/stable/modules/calibration.html)                                        | Reliability diagrams and probabilistic evaluation                 | Good probabilities do not establish ethical or useful decisions                       |
| [Anthropic: Demystifying evaluations for agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)                 | Repeated trials, outcomes, and mixed grading                      | Evaluation design still needs actual VMIS success criteria                            |
| [OWASP: Prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)                                                       | Direct/indirect injection and retrieved-content risks             | Controls need independent application tests                                           |
| [OWASP: Excessive agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)                                                   | Narrow functionality, permissions, and autonomy                   | A risk taxonomy, not a security certification                                         |
| [UNICEF: Guidance on AI and Children 3.0](https://www.unicef.org/innocenti/reports/policy-guidance-ai-children)                          | Child-centred privacy, fairness, transparency, and accountability | Requires local application and governance; not a legal compliance finding             |
| [NIST: AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework)                                              | Governed risk assessment and ongoing management                   | Voluntary framework; actual controls and outcomes matter                              |

**Local proposal references:** CA2 pp. 7–10 (problem/goals); 16–19 (scope/constraints); 22–26 (functional requirements); 29–34 (user stories); 69–70, 86–87, 106 (evidence review); 92, 103–104 (reporting); 119 (portfolio search/shortlisting); 154–159 (event lifecycle); 160–161 (portfolio verification). Earlier AI plan pp. 20–23 (search/ranking), 35–38 (implementation and estimate assumptions), 40–51 (evaluation), and 55–57 (MVP and single-agent recommendation).
