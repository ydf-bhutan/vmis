# VMIS AI evaluation — CA4

**Status (30 November 2026): partially executed; paid evaluation awaiting review and approval.** No production data or production logic was changed. No LLM result, user-study result, token count, or cost was fabricated.

## Method

- 100 synthetic, privacy-safe scenarios: 40 guidance retrieval, 25 shortlist criteria, 10 intent/tool routing, 10 report assistance, and 15 robustness/authorization cases. Each expected result is linked to current VMIS source. Dataset SHA-256: `3f44604037551e70ba5145b9a76b01008991ba890ced21615f8d623617151447`.
- Planned matrix: three repeats per scenario and model under identical prompts, permissions, fixtures, temperature, limits, and retrieval corpus.
- System metrics: intent/task accuracy, correctness, groundedness, hallucination, constraint and authorization compliance. Process metrics: tool selection precision/recall/F1, input accuracy, success, and criteria precision/recall/F1. This follows Microsoft's distinction between [system and process agent evaluation](https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-evaluators/agent-evaluators).
- DeepEval implements correctness, faithfulness/groundedness, and hallucination judges. Custom deterministic metrics cover intent, tools, criteria, constraints, authorization, Recall@3, NDCG@3, latency, tokens, and cost. Langfuse dataset upload is fail-closed pending approval.
- The conventional shortlist comparator is the existing structured form over the same synthetic eligibility fixture. It is a system benchmark, not a simulated or claimed user study.

## Executed results

| Evaluation | Runs | Result |
|---|---:|---:|
| Ground-truth validation | 100 scenarios | Valid; all synthetic; owner approval pending |
| Keyword retrieval | 40 × 3 | Recall@3 **0.7750**; NDCG@3 **0.6643** |
| Keyword latency (local function only) | 120 | Mean **0.100 ms**; p95 **0.124 ms** |

Keyword latency excludes HTTP, authentication, embeddings, model generation, and network time. Semantic-only and hybrid results are not reported because Qdrant and Ollama were unavailable.

## Pre-execution cost review

Upper bound assumes 100 scenarios × 3 repeats × 3 target models, at most 4,000 input and 800 output tokens per target call, plus three DeepEval judge calls per output at 2,500 input and 300 output tokens. Standard synchronous list prices checked on 30 November 2026: [GPT-5.4 mini](https://openai.com/index/introducing-gpt-5-4-mini-and-nano/), [Claude Haiku 5.5](https://www.anthropic.com/claude/haiku), and [Gemini 2.5 Flash](https://ai.google.dev/gemini-api/docs/pricing).

| Component | Estimated upper bound (USD) |
|---|---:|
| GPT-5.4 mini target, 300 calls | $1.9800 |
| Claude Haiku 5.5 target, 300 calls | $0.2400 |
| Gemini 2.5 Flash target, 300 calls | $0.9600 |
| GPT-5.4 mini DeepEval judge, 2,700 calls | $8.7075 |
| **Total** | **$11.8875** |

This is a conservative estimate, not spend. It excludes tax, retries, Langfuse hosting, and embedding infrastructure; it also excludes free tiers and cache/batch discounts.

## Blockers

1. The ground truth is source-reviewed but intentionally marked `source_reviewed_pending_owner_approval`; paid calls and Langfuse upload refuse to run until owner approval.
2. No OpenAI, Anthropic, Gemini, or Langfuse credentials are available to this process.
3. Qdrant and Ollama are not running, so semantic/hybrid retrieval cannot be measured.
4. End-to-end tool, authorization, report, and AI-vs-form shortlisting comparisons require an isolated migrated VMIS test deployment with synthetic accounts/catalog/eligibility fixtures and Redis. Production is not a valid evaluation target.

Artifacts are under `server/scripts/ai_eval/data/` and `server/scripts/ai_eval/results/` (JSONL, JSON, CSV, SVG); methodology and commands are in `server/scripts/ai_eval/README.md`.
