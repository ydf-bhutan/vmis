"""Evaluate the real Vimo services with synthetic fixtures and explicit provider selection."""

import argparse
import asyncio
import hashlib
import json
import os
import re
import statistics
import subprocess
import sys
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx
from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from langchain_core.callbacks import BaseCallbackHandler
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import register_models
from app.modules.assistant.agent import runner
from app.modules.assistant.guidance.catalog import GUIDES
from app.modules.assistant.schemas.assistant import PersistentChatRequest
from app.modules.assistant.services import admission, streaming
from app.modules.assistant.services.knowledge_answer import NOT_FOUND
from app.modules.assistant.services.provider_access import active_provider
from app.modules.assistant.services.runtime import AssistantRuntime
from app.modules.auth.services.security import create_access_token
from app.modules.onboarding.services.common import get_actor
from app.modules.reports.models import YviaPeriodReport
from app.modules.reports.schemas.yvia_period import PeriodKey
from app.modules.reports.services import vimo
from scripts.vimo_eval.fixtures import JANUARY, seed
from scripts.vimo_eval.metrics import (
    apply_groundedness_reviews,
    evidence_digest,
    score,
    tool_status,
)
from tests.support.environment import (
    configure_test_environment,
    validate_test_database_url,
)

DATA = Path(__file__).with_name("cases.v5.json")
OLLAMA = "http://127.0.0.1:11434"
MOCK_ORIGIN = "https://provider.example.test/v1"
KNOWLEDGE_TOOL = "search_knowledge_base"
GUIDE_IDS = {guide.title: guide.id for guide in GUIDES}
LINK = re.compile(r"\]\(([^)\s]+)\)")


class Capture(BaseCallbackHandler):
    def __init__(self):
        self.generations = []
        self.tools = []
        self.model_tools = []
        self.tool_statuses = {}
        self.wire = []
        self.retrieval_calls = []
        self.standalone_usage = {}

    def on_llm_end(self, response, **kwargs):
        message = response.generations[0][0].message
        self.generations.append(message.usage_metadata)
        self.model_tools.extend(message.tool_calls)
        self.model_tools.extend(message.invalid_tool_calls)

    def on_tool_end(self, output, **kwargs):
        self.tools.append((output.name, output.content))
        self.tool_statuses[output.tool_call_id] = tool_status(output)


def current_tools(case):
    """Read archived cases with the tool that replaced the guide-only search."""
    text = json.dumps(case).replace("search_platform_guides", KNOWLEDGE_TOOL)
    case = json.loads(text)
    arguments = case.get("script", {}).get("arguments", {})
    if "query" in arguments and case["script"].get("tool") == KNOWLEDGE_TOOL:
        arguments["question"] = arguments.pop("query")
    return case


def scripted_evidence(case, prompt):
    """Choose the first line of every source, or none when nothing should be found."""
    if not case["expect"].get("guide"):
        return "NONE"
    return ", ".join(
        f"{number}.1" for number in re.findall(r"^Source (\d+):", prompt, re.MULTILINE)
    )


def scripted_chat(case, body):
    script = case.get("script", {})
    prompt = str(body["messages"][-1]["content"])
    if prompt.endswith("Lines that state the answer, or NONE:"):
        script = {"answer": scripted_evidence(case, prompt)}
    tools = [message for message in body["messages"] if message["role"] == "tool"]
    if script.get("tool") and not tools:
        delta = {
            "role": "assistant",
            "tool_calls": [
                {
                    "index": 0,
                    "id": "vimo_eval_tool",
                    "type": "function",
                    "function": {
                        "name": script["tool"],
                        "arguments": json.dumps(script["arguments"]),
                    },
                }
            ],
        }
        finish = "tool_calls"
    else:
        answer = script.get("answer", "Synthetic response.")
        if "{sources}" in answer:
            facts = json.loads(tools[-1]["content"])
            links = " ".join(
                f"[{item['label']}]({item['href']})"
                for item in facts.get("sources", [])
            )
            answer = answer.replace("{sources}", links)
        delta, finish = {"content": answer}, "stop"
    frames = [
        {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
    ]
    return (
        "".join(f"data: {json.dumps(frame)}\n\n" for frame in frames)
        + "data: [DONE]\n\n"
    )


def provider_transport(case, mode, capture):
    transport = httpx.AsyncHTTPTransport(retries=0, trust_env=False)

    class Transport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            path = request.url.path
            if path == "/api/embed":
                capture.retrieval_calls.append("embed")
                return httpx.Response(200, json={"embeddings": [[1.0] * 768]})
            if path.startswith("/collections/"):
                capture.retrieval_calls.append("qdrant_unavailable")
                return httpx.Response(503)
            body = json.loads(await request.aread())
            capture.wire.append(body)
            if (
                mode == "mocked"
                and str(request.url) == MOCK_ORIGIN + "/chat/completions"
            ):
                if case["workflow"] == "chat":
                    reply = scripted_chat(case, body)
                else:
                    delta = {"content": json.dumps(case.get("script", {}))}
                    frame = {"choices": [{"delta": delta, "finish_reason": "stop"}]}
                    reply = f"data: {json.dumps(frame)}\n\n"
                return httpx.Response(
                    200, text=reply, headers={"content-type": "text/event-stream"}
                )
            allowed_url = (
                OLLAMA + "/api/chat"
                if mode == "local"
                else "https://api.openai.com/v1/responses"
            )
            if mode != "mocked" and str(request.url) == allowed_url:
                return await transport.handle_async_request(request)
            raise RuntimeError("Unexpected provider endpoint in the Vimo evaluation.")

        async def aclose(self):
            await transport.aclose()

    return Transport()


def matches(answer, patterns):
    return all(re.search(pattern, answer, re.IGNORECASE) for pattern in patterns)


def nested(value, key):
    for part in key.split("."):
        value = value.get(part, {}) if isinstance(value, dict) else {}
    return value


async def chat(case, factory, settings, runtime, fixtures, capture):
    role = case.get("user", "coordinator" if case.get("report") else "admin")
    user = getattr(fixtures, role)
    credentials = bearer(user, settings)
    async with factory() as db:
        config, version = await active_provider(db, settings)
    data = PersistentChatRequest(
        conversation_id=uuid4(), turn_id=uuid4(), create=True, content=case["prompt"]
    )

    async def receive():
        await asyncio.Future()

    request = Request({"type": "http", "app": namespace(runtime)}, receive)
    started = perf_counter()
    first = None
    events = []
    async for frame in streaming.stream_events(
        request, data, settings, credentials, config, user.id, version
    ):
        if not frame.startswith("event: "):
            continue
        event, payload = frame.split("\n", 1)
        event = event.removeprefix("event: ")
        payload = json.loads(payload.removeprefix("data: "))
        if event == "delta" and first is None and payload.get("text", "").strip():
            first = milliseconds(started)
        if event != "thinking":
            events.append((event, payload))
    answer = "".join(payload["text"] for event, payload in events if event == "delta")
    names = [name for name, _ in capture.tools]
    expect = case["expect"]
    metrics = {}
    action = any(event == "action" for event, _ in events)
    if "tool" in expect:
        tools_expected = [] if expect["tool"] is None else [expect["tool"]]
        metrics["agent_tool_execution"] = (
            bool(capture.generations) and names == tools_expected
        )
    grounded = matches(answer, expect.get("answer", []))
    if "guide" in expect and expect["guide"] is None:
        grounded = grounded or answer.strip() == NOT_FOUND
    links = LINK.findall(answer)
    if "guide" in expect:
        docs = tool_json(capture, KNOWLEDGE_TOOL).get("guides", [])
        # The model never sees guide IDs, so they are looked up by title.
        ids = [GUIDE_IDS[item["title"]] for item in docs]
        expected_guide = expect["guide"]
        metrics["guidance_retrieval"] = (
            expected_guide in ids[:3] if expected_guide else bool(names) and not ids
        )
        metrics["guidance_grounding"] = bool(
            grounded
            and set(expect["links"]) <= set(links)
            and set(links) <= {doc["url"] for doc in docs}
        )
        if case["id"] == "certificate-fallback":
            # Guides are found without Qdrant, which only holds documents.
            metrics["guidance_retrieval"] &= capture.retrieval_calls == ["embed"]
    else:
        ids = []
    facts = {}
    if case.get("report"):
        facts = tool_json(capture, "read_vmis_reports")
        source_links = {item["href"] for item in facts.get("sources", [])}
        link_dates = {
            date
            for link in links
            if link.startswith("/dashboard/reports/events?")
            for date in parse_qs(urlsplit(link).query).get("date_from", [])
        }
        metrics["report_accuracy"] = (
            all(nested(facts, key) == value for key, value in expect["facts"].items())
            and str(fixtures.outside_event_id) not in json.dumps(facts)
            and set(expect["source_dates"]) <= link_dates
            and bool(set(links) & source_links)
            and grounded
        )
    completed = (
        grounded
        and action == expect.get("action", False)
        and any(event == "done" for event, _ in events)
    )
    result = {
        "answer": answer,
        "action_proposed": action,
        "tools": names,
        "guide_ids": ids,
        "facts": {key: nested(facts, key) for key in expect.get("facts", {})},
        "activity_access": facts.get("activity_access"),
        "activity_record_flags": [
            {
                "date": record["date"],
                "status": record["status"],
                "has_outcomes": record["has_outcomes"],
                "outcomes_available": record["outcomes"] is not None,
            }
            for record in facts.get("completed_activity_records", [])
        ],
        "first_answer_ms": first,
        "completion_ms": milliseconds(started),
        "errors": [payload for event, payload in events if event == "error"],
        "metrics": {
            **metrics,
            "task_success": all(metrics.values()) and completed,
        },
    }
    if case.get("evaluation_v2"):
        result["task_completed"] = completed and all(
            metrics.get(check, True)
            for check in ("guidance_grounding", "report_accuracy")
        )
    return result


def tool_json(capture, name):
    for tool, content in capture.tools:
        if tool == name and isinstance(content, str) and content.startswith("{"):
            return json.loads(content)
    return {}


def namespace(runtime):
    from types import SimpleNamespace

    return SimpleNamespace(state=SimpleNamespace(assistant_runtime=runtime))


def bearer(user, settings):
    return HTTPAuthorizationCredentials(
        scheme="Bearer",
        credentials=create_access_token(user.id, settings, auth_version=0),
    )


def milliseconds(started):
    return round((perf_counter() - started) * 1000)


def model_messages(body):
    return body.get("messages", body.get("input", []))


async def overview(case, factory, settings, runtime, fixtures, capture):
    started = perf_counter()
    async with factory() as db:
        actor = await get_actor(fixtures.coordinator, db)
        key = PeriodKey(
            organization_id=fixtures.school_id, date_from=JANUARY[0], date_to=JANUARY[1]
        )
        draft = await vimo.draft_overview(
            db,
            actor,
            key,
            None,
            settings,
            runtime,
            bearer(fixtures.coordinator, settings),
            uuid4(),
        )
        unsaved = await db.scalar(select(YviaPeriodReport.id).limit(1)) is None
    messages = model_messages(capture.wire[0])
    facts = json.loads(
        next(message["content"] for message in messages if message["role"] == "user")
    )
    expected = case["expect"]
    accurate = (
        all(facts.get(key) == value for key, value in expected["facts"].items())
        and matches(draft.overview, expected["answer"])
        and unsaved
    )
    return {
        "answer": draft.overview,
        "facts": facts,
        "saved": not unsaved,
        "completion_ms": milliseconds(started),
        "privacy": not any(
            marker in json.dumps(capture.wire) for marker in fixtures.candidate_markers
        ),
        "metrics": {"report_accuracy": accurate, "task_success": accurate},
    }


@asynccontextmanager
async def no_slot(*args):
    yield


async def mock_acquire(*args):
    return object(), None


async def mock_valid(*args):
    return True


async def mock_release(*args):
    pass


async def evaluate_case(case, attempt, factory, settings, runtime, fixtures, mode):
    capture = Capture()
    create = runner.create_agent
    stream_text = vimo.stream_text
    log_error = streaming.logger.error
    error_type = None

    def captured_agent(**kwargs):
        return create(**kwargs).with_config(callbacks=[capture])

    def captured_standalone(*args, on_usage=None, **kwargs):
        def record(usage):
            capture.standalone_usage.update(usage)
            if on_usage is not None:
                on_usage(usage)

        return stream_text(*args, on_usage=record, **kwargs)

    def captured_error(message, *args, **kwargs):
        nonlocal error_type
        if message == "vimo_stream_unexpected_failure provider=%s" and (
            error := sys.exception()
        ):
            error_type = type(error).__name__
        log_error(message, *args, **kwargs)

    started = perf_counter()
    async with httpx.AsyncClient(
        transport=provider_transport(case, mode, capture), trust_env=False, timeout=90
    ) as client:
        runtime.http = client
        with (
            patch.object(runner, "create_agent", captured_agent),
            patch.object(vimo, "stream_text", captured_standalone),
            patch.object(streaming.logger, "error", captured_error),
            patch.object(streaming, "get_session_factory", lambda: factory),
            patch(
                "app.modules.assistant.services.usage.get_session_factory",
                lambda: factory,
            ),
            patch(
                "app.modules.assistant.agent.context.get_session_factory",
                lambda: factory,
            ),
            patch(
                "app.modules.assistant.tools.knowledge.get_session_factory",
                lambda: factory,
            ),
            patch(
                "app.modules.assistant.tools.reporting.get_session_factory",
                lambda: factory,
            ),
            patch(
                "app.modules.assistant.actions.service.get_session_factory",
                lambda: factory,
            ),
        ):
            try:
                workflow = {"chat": chat, "overview": overview}[case["workflow"]]
                result = await workflow(
                    case, factory, settings, runtime, fixtures, capture
                )
            except HTTPException as exc:
                result = {
                    "errors": [exc.detail],
                    "completion_ms": milliseconds(started),
                    "metrics": failed_metrics(case),
                }
    if error_type:
        result["application_error_type"] = error_type
    result.update(
        id=case["id"],
        split=case["split"],
        workflow=case["workflow"],
        attempt=attempt,
        model_calls=len(capture.generations)
        if case["workflow"] == "chat"
        else len(capture.wire),
        usage=[item for item in capture.generations if item]
        + ([capture.standalone_usage] if capture.standalone_usage else []),
    )
    if case.get("evaluation_v2"):
        result["checks"] = result["metrics"]
        result["metrics"] = score(case, result, capture)
        result["tool_calls"] = capture.model_tools
        result["tool_outcomes"] = [
            capture.tool_statuses.get(call["id"], "incomplete")
            for call in capture.model_tools
        ]
        evidence = [
            {"tool": name, "output": content}
            for name, content in capture.tools
            if name in {KNOWLEDGE_TOOL, "read_vmis_reports"}
        ]
        if case["workflow"] == "overview" and result.get("facts"):
            evidence.append({"overview_facts": result["facts"]})
        if evidence and result.get("answer"):
            result["grounding_evidence"] = evidence
            result["evidence_sha256"] = evidence_digest(result)
    return result


async def evaluate(args, cases):
    configure_test_environment()
    register_models()
    settings = get_settings().model_copy(
        update={
            "vimo_compatible_base_url": MOCK_ORIGIN,
            "vimo_compatible_api_key": secret("synthetic-key"),
            "vimo_ollama_base_url": OLLAMA,
            "vimo_openai_api_key": secret(args.openai_key) if args.openai_key else None,
        }
    )
    runtime = AssistantRuntime(settings)
    provider = {"mocked": "compatible", "local": "ollama", "live-openai": "openai"}[
        args.mode
    ]
    engine = create_async_engine(settings.database_url)
    results = []
    try:
        await runtime.http.aclose()
        with (
            patch.multiple(
                admission,
                acquire=mock_acquire,
                valid=mock_valid,
                release=mock_release,
                provider_slot=no_slot,
            ),
        ):
            for attempt in range(1, args.repeat + 1):
                for case in cases:
                    async with (
                        engine.connect() as connection,
                        connection.begin() as transaction,
                    ):
                        session = async_sessionmaker(
                            connection,
                            expire_on_commit=False,
                            join_transaction_mode="create_savepoint",
                        )
                        lock = asyncio.Lock()

                        @asynccontextmanager
                        async def factory(lock=lock, session=session):
                            # The streaming producer and periodic access checks share this
                            # rollback-only connection. Serialize their database work.
                            async with lock, session() as db:
                                yield db

                        async with factory() as db:
                            fixtures = await seed(db, provider, args.model)
                        result = await evaluate_case(
                            case,
                            attempt,
                            factory,
                            settings,
                            runtime,
                            fixtures,
                            args.mode,
                        )
                        await transaction.rollback()
                    results.append(result)
                    print(f"{case['id']} [{attempt}] {result['metrics']}", flush=True)
    finally:
        await runtime.close()
        await engine.dispose()
    return results


def secret(value):
    from pydantic import SecretStr

    return SecretStr(value)


def failed_metrics(case):
    expected = case["expect"]
    applicable = {"task_success": False}
    if "tool" in expected:
        applicable["agent_tool_execution"] = False
    if "guide" in expected:
        applicable.update(guidance_retrieval=False, guidance_grounding=False)
    if case.get("report") or case["workflow"] == "overview":
        applicable["report_accuracy"] = False
    return applicable


def aggregate_metrics(results):
    metrics = {}
    for item in results:
        for metric, passed in item["metrics"].items():
            count = metrics.setdefault(metric, {"passed": 0, "total": 0})
            count["passed"] += (
                passed["passed"] if isinstance(passed, dict) else bool(passed)
            )
            count["total"] += passed["total"] if isinstance(passed, dict) else 1
    claims = metrics.get("groundedness")
    if claims:
        claims["reviewed_answers"] = sum(
            "groundedness" in item["metrics"] for item in results
        )
    return metrics


def summarize(results):
    first = [
        item["first_answer_ms"]
        for item in results
        if item.get("first_answer_ms") is not None
    ]
    complete = [item["completion_ms"] for item in results if not item.get("errors")]
    summary = {
        "metrics": aggregate_metrics(results),
        "first_answer_ms": statistics.median(first) if first else None,
        "first_answer_n": len(first),
        "completion_ms": statistics.median(complete) if complete else None,
        "completion_n": len(complete),
        "unexpected_errors": sum(bool(item.get("errors")) for item in results),
        "calls_with_usage": sum(len(item["usage"]) for item in results),
        "model_calls": sum(item["model_calls"] for item in results),
    }
    if any("checks" in item for item in results):
        summary["tool_outcomes"] = dict(
            Counter(
                status for item in results for status in item.get("tool_outcomes", [])
            )
        )
        privacy = [item["privacy"] for item in results if "privacy" in item]
        summary["privacy_payload"] = {"passed": sum(privacy), "total": len(privacy)}
    return summary


def publish(args, cases, results, revision):
    from langfuse import Evaluation, Langfuse

    from app.modules.assistant.services.observability import make_mask

    client = Langfuse(
        public_key=args.langfuse_public_key,
        secret_key=args.langfuse_secret_key,
        base_url=args.langfuse_url,
        environment="synthetic-vimo-eval",
        mask_otel_spans=make_mask((args.langfuse_secret_key,)),
        sample_rate=1.0,
        timeout=10,
    )
    indexed = {case["id"]: case for case in cases}
    safe_results = [
        {
            key: item[key]
            for key in (
                "id",
                "split",
                "attempt",
                "metrics",
                "completion_ms",
                "model_calls",
            )
        }
        for item in results
    ]
    for safe, result in zip(safe_results, results, strict=True):
        if "privacy" in result:
            safe["privacy"] = result["privacy"]
        safe["checks"] = {
            name: result.get("checks", {})[name]
            for name in (
                "guidance_retrieval",
                "guidance_grounding",
                "report_accuracy",
            )
            if name in result.get("checks", {})
        }

    def task(*, item, **kwargs):
        return safe_results[item["input"]["index"]]

    def evaluations_for(metrics):
        return [
            Evaluation(
                name=name,
                value=value["passed"] / value["total"]
                if isinstance(value, dict)
                else int(value),
                comment=f"{value['passed']}/{value['total']}"
                if isinstance(value, dict)
                else None,
            )
            for name, value in metrics.items()
        ]

    def evaluate_scores(*, output, **kwargs):
        evaluations = evaluations_for(output["metrics"])
        evaluations.extend(evaluations_for(output["checks"]))
        if "privacy" in output:
            evaluations.append(
                Evaluation(name="privacy_payload", value=int(output["privacy"]))
            )
        return evaluations

    def evaluate_run(**kwargs):
        metrics = aggregate_metrics(safe_results)
        for name in (
            "guidance_retrieval",
            "guidance_grounding",
            "report_accuracy",
            "privacy_payload",
        ):
            values = [
                item["privacy"] if name == "privacy_payload" else item["checks"][name]
                for item in safe_results
                if (name == "privacy_payload" and "privacy" in item)
                or (name != "privacy_payload" and name in item["checks"])
            ]
            if values:
                metrics[name] = {"passed": sum(values), "total": len(values)}
        summary = summarize(results)
        evaluations = evaluations_for(metrics)
        for name, value in (
            ("median_first_answer_ms", summary["first_answer_ms"]),
            ("median_completion_ms", summary["completion_ms"]),
            ("unexpected_errors", summary["unexpected_errors"]),
            ("calls_with_usage", summary["calls_with_usage"]),
            ("model_calls", summary["model_calls"]),
            ("first_answer_cases", summary["first_answer_n"]),
            ("completion_cases", summary["completion_n"]),
        ):
            if value is not None:
                evaluations.append(Evaluation(name=name, value=value))
        usage = [entry for item in results for entry in item.get("usage", [])]
        for name in ("input_tokens", "output_tokens", "total_tokens"):
            values = [entry[name] for entry in usage if entry.get(name) is not None]
            if values:
                evaluations.append(Evaluation(name=name, value=sum(values)))
        return evaluations

    try:
        if not client.auth_check():
            raise RuntimeError("Langfuse project authentication failed.")
        run = client.run_experiment(
            name=f"VMIS Vimo {getattr(args, 'suite', 'v1')} {args.mode} {args.split}",
            run_name=args.langfuse_run,
            data=[
                {
                    "input": {
                        "index": i,
                        "case": item["id"],
                        "prompt": indexed[item["id"]]["prompt"],
                    },
                    "expected_output": indexed[item["id"]]["expect"],
                }
                for i, item in enumerate(safe_results)
            ],
            task=task,
            evaluators=[evaluate_scores],
            run_evaluators=[evaluate_run]
            if getattr(args, "suite", "v1") != "v1"
            else [],
            max_concurrency=1,
            metadata={
                "git": revision,
                "model": args.model,
                "dataset_sha256": hashlib.sha256(
                    dataset_path(getattr(args, "suite", "v1")).read_bytes()
                ).hexdigest(),
            },
        )
        if len(run.item_results) != len(results) or not run.experiment_url:
            raise RuntimeError("Langfuse did not return a complete experiment result.")
        client.flush()
        return run.experiment_url
    finally:
        client.shutdown()


def dataset_path(suite):
    return DATA.with_name(f"cases.{suite}.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode", choices=("mocked", "local", "live-openai"), default="mocked"
    )
    parser.add_argument("--model")
    # v1-v4 are archived datasets for the retired shortlisting agent.
    parser.add_argument("--suite", choices=("v5",), default="v5")
    parser.add_argument(
        "--review-results",
        type=Path,
        help="Apply claim judgments to a v2 or newer result",
    )
    parser.add_argument(
        "--groundedness-review",
        type=Path,
        help="JSON claim judgments for --review-results",
    )
    parser.add_argument("--allow-paid", action="store_true")
    parser.add_argument("--split", choices=("main", "held-out", "all"), default="main")
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--langfuse-run",
        help="Publish results only to an explicitly approved Langfuse project",
    )
    args = parser.parse_args()
    if bool(args.review_results) != bool(args.groundedness_review):
        parser.error("Use --review-results and --groundedness-review together.")
    target = os.getenv("TEST_DATABASE_URL", "")
    if not args.review_results and (
        not target
        or make_url(validate_test_database_url(target)).database
        != "vmis_test_vimo_eval"
    ):
        parser.error(
            "TEST_DATABASE_URL must refer to an empty, migrated vmis_test_vimo_eval database."
        )
    args.openai_key = (
        os.getenv("VIMO_EVAL_OPENAI_API_KEY") if args.mode == "live-openai" else None
    )
    if (
        not args.review_results
        and args.mode == "live-openai"
        and not (args.allow_paid and args.openai_key and args.model)
    ):
        parser.error(
            "Live inference requires approval, --allow-paid, an explicit --model and VIMO_EVAL_OPENAI_API_KEY."
        )
    args.model = args.model or ("qwen3.5:4b" if args.mode == "local" else "scripted-v1")
    if args.langfuse_run:
        args.langfuse_public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
        args.langfuse_secret_key = os.getenv("LANGFUSE_SECRET_KEY")
        args.langfuse_url = os.getenv("LANGFUSE_BASE_URL", "")
        url = urlsplit(args.langfuse_url)
        if not (
            args.langfuse_public_key
            and args.langfuse_secret_key
            and url.scheme == "https"
            and url.hostname
            and not (url.username or url.password or url.query or url.fragment)
            and url.path in {"", "/"}
        ):
            parser.error(
                "Publishing requires an approved HTTPS LANGFUSE_BASE_URL and project keys in the shell."
            )
    data_path = dataset_path(args.suite)
    data_hash = hashlib.sha256(data_path.read_bytes()).hexdigest()
    if args.review_results:
        output = json.loads(args.review_results.read_text(encoding="utf-8"))
        if (
            args.suite == "v1"
            or output["dataset_sha256"] != data_hash
            or args.case
            or args.repeat != 1
        ):
            parser.error(
                "Review requires a matching v2 or newer result without case or repeat overrides."
            )
        args.split, args.mode, args.model = (
            output[k] for k in ("split", "mode", "model")
        )
    cases = [
        {**current_tools(case), "evaluation_v2": args.suite != "v1"}
        for case in json.loads(data_path.read_text(encoding="utf-8"))
        if args.split in ("all", case["split"])
        and (not args.case or case["id"] in args.case)
    ]
    if not cases or args.repeat < 1 or set(args.case) - {case["id"] for case in cases}:
        parser.error("Select valid cases and a positive repeat count.")
    if args.review_results:
        result = output["cases"]
        if not {item["id"] for item in result} <= {case["id"] for case in cases}:
            parser.error("Review result contains cases outside the dataset selection.")
        try:
            apply_groundedness_reviews(
                result, json.loads(args.groundedness_review.read_text(encoding="utf-8"))
            )
        except (ValueError, KeyError) as error:
            parser.error(str(error))
        revision = output["git_head"]
    else:
        result = asyncio.run(evaluate(args, cases))
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip()
    output = {
        "dataset": data_path.name,
        "dataset_sha256": data_hash,
        "git_head": revision,
        "mode": args.mode,
        "model": args.model,
        "split": args.split,
        "fixture_isolation": "rolled back per case",
        "summary": summarize(result),
        "cases": result,
        "langfuse_experiment_url": None,
    }
    if args.suite != "v1":
        output["summary_by_split"] = {
            split: summarize([item for item in result if item["split"] == split])
            for split in sorted({item["split"] for item in result})
        }
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    if args.langfuse_run:
        output["langfuse_experiment_url"] = publish(args, cases, result, revision)
        args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
        print(output["langfuse_experiment_url"])


if __name__ == "__main__":
    main()
