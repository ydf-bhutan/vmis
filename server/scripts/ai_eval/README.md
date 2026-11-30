# VMIS CA4 AI evaluation

This package keeps evaluation separate from production logic. It generates 100
synthetic scenarios, validates their source-backed ground truth, runs the
cost-free lexical retrieval arm, uploads an approved dataset to Langfuse, runs
optional DeepEval judges, and exports normalized JSON/CSV/SVG artifacts.

Paid calls and Langfuse uploads fail closed until the dataset rows are marked
`owner_approved` and the caller supplies `--approved`. Target-model execution
must use an isolated VMIS test deployment so the real agent, permissions,
catalog resolution, tools, Redis admission, and persistence paths are measured.
Normalize each observed run as documented by `score_runs.py`; do not insert
guessed scores or synthetic timings.

From `server/`:

```sh
PYTHONPATH=. python -m scripts.ai_eval.prepare_dataset
PYTHONPATH=. python -m scripts.ai_eval.ground_truth
PYTHONPATH=. python -m scripts.ai_eval.cost_estimate
PYTHONPATH=. python -m scripts.ai_eval.retrieval_eval --repeats 3
PYTHONPATH=. python -m scripts.ai_eval.make_graphs
```

The complete paid matrix is 100 scenarios × 3 repeats × each approved target
model under identical prompts, tool fixtures, permissions, temperature and
limits. Retrieval uses the same 40 qrels for keyword, semantic-only, and hybrid
arms. The conventional shortlisting comparator is the existing structured form
against the same eligibility fixture; it is not a simulated user study and must
not be reported as one.
