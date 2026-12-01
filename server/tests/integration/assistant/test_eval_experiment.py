"""Verify the locked Langfuse SDK using an in-memory exporter and fake project."""

from types import SimpleNamespace

import httpx
from langfuse import Langfuse
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from scripts.vimo_eval.run import publish


def test_synthetic_results_create_langfuse_experiment_spans_and_scores(monkeypatch):
    exporter = InMemorySpanExporter()
    scores = []

    def project(request):
        assert request.url.path == "/api/public/projects"
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": "synthetic-project",
                        "name": "Synthetic",
                        "organization": {"id": "synthetic-org", "name": "Synthetic"},
                        "metadata": {},
                    }
                ]
            },
        )

    with httpx.Client(transport=httpx.MockTransport(project)) as http:

        def create_client(**kwargs):
            client = Langfuse(
                **kwargs,
                tracer_provider=TracerProvider(),
                span_exporter=exporter,
                httpx_client=http,
            )
            monkeypatch.setattr(
                client, "create_score", lambda **score: scores.append(score)
            )
            return client

        monkeypatch.setattr("langfuse.Langfuse", create_client)
        args = SimpleNamespace(
            langfuse_public_key="pk-lf-synthetic",
            langfuse_secret_key="sk-lf-synthetic",
            langfuse_url="https://langfuse.example.test",
            langfuse_run="offline-smoke",
            suite="v2",
            mode="mocked",
            split="main",
            model="scripted-v1",
        )
        cases = [
            {
                "id": "test",
                "prompt": "Use synthetic records",
                "expect": {"direct": True},
            }
        ]
        results = [
            {
                "id": "test",
                "split": "main",
                "attempt": 1,
                "metrics": {
                    "task_completion": {"passed": 1, "total": 1},
                    "groundedness": {"passed": 2, "total": 3},
                },
                "privacy": True,
                "checks": {"report_accuracy": False, "guidance_grounding": True},
                "completion_ms": 1,
                "model_calls": 0,
                "usage": [],
                "answer": "excluded sample",
            }
        ]
        url = publish(args, cases, results, "synthetic")

    assert url.startswith(
        "https://langfuse.example.test/project/synthetic-project/experiments/results?"
    )
    run_scores = {
        score["name"]: score["value"] for score in scores if "dataset_run_id" in score
    }
    assert run_scores["task_completion"] == 1
    assert run_scores["groundedness"] == 2 / 3
    assert run_scores["privacy_payload"] == 1
    assert run_scores["report_accuracy"] == 0
    assert run_scores["guidance_grounding"] == 1
    assert run_scores["median_completion_ms"] == 1
    item_scores = [score for score in scores if "dataset_run_id" not in score]
    assert any(
        score["name"] == "report_accuracy" and score["value"] == 0
        for score in item_scores
    )
    spans = [
        span
        for span in exporter.get_finished_spans()
        if "langfuse.experiment.id" in span.attributes
    ]
    assert len({span.context.trace_id for span in spans}) == 1
    assert "Use synthetic records" in str([dict(span.attributes) for span in spans])
    assert "excluded sample" not in str([dict(span.attributes) for span in spans])
