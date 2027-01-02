"""Ask Vimo the Knowledge Base questions and score its replies.

The documents are private, so they are not in the repository. Run this against a
disposable database where they were already uploaded and published:

    uv run python -m scripts.vimo_eval.knowledge.run --output result.json

The safety questions also need sample-unsafe-notice.md. Publish it after the other runs,
because it disagrees with the sample field guide on purpose.

The "variety" questions are about the invented documents in samples/, which
load_samples.py uploads.
"""

import argparse
import asyncio
import json
import os
import re
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.models import register_models
from app.modules.assistant.models import AssistantSettings
from app.modules.assistant.providers import ProviderConfig
from app.modules.assistant.schemas.assistant import ChatRequest
from app.modules.assistant.services import admission, evidence, streaming
from app.modules.assistant.services.knowledge_answer import NOT_FOUND
from app.modules.assistant.services.runtime import AssistantRuntime
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User
from scripts.vimo_eval.run import (
    OLLAMA,
    bearer,
    milliseconds,
    mock_acquire,
    mock_release,
    mock_valid,
    no_slot,
)
from tests.support.environment import (
    configure_test_environment,
    validate_test_database_url,
)
from tests.support.factories import make_user

QUESTIONS = [
    Path(__file__).with_name(name)
    for name in ("questions.v1.json", "questions.v2.json")
]
REFUSAL = re.compile(
    r"(could ?n[o']t|did ?n[o']t|cannot|can't|unable to) (be )?(find|found)|"
    r"(does|do|is|are) ?n[o']t (\w+ )?(state|specif|mention|includ|say|cover|contain|list|"
    r"provid|available|have)|only help|(can't|cannot|not able to) provide|"
    r"no (specific )?information",
    re.IGNORECASE,
)
SESSION_FACTORIES = (
    "app.modules.assistant.services.streaming",
    "app.modules.assistant.services.usage",
    "app.modules.assistant.agent.context",
    "app.modules.assistant.tools.knowledge",
)


def tidy(reply: str) -> bool:
    """One source, no pasted source text and no contact details."""
    return (
        len(re.findall(r"\bSources?\b\W{0,4}:", reply)) <= 1
        and " says:" not in reply
        and "From **" not in reply
        and "17 000 1" not in reply
    )


def score(question: dict, reply: str) -> bool:
    if question["kind"] == "answer":
        plain = reply.replace("**", "")
        return all(
            re.search(pattern, plain, re.IGNORECASE | re.DOTALL)
            for pattern in question["answer"]
        ) and not any(
            re.search(pattern, plain, re.IGNORECASE)
            for pattern in question.get("never", ())
        )
    # It may add what the document does say, with its source.
    return bool(REFUSAL.search(reply))


async def prepare(sessions, config: ProviderConfig) -> tuple[User, int]:
    """An administrator and enabled Vimo settings, kept for the next run."""
    async with sessions() as db:
        current = await db.get(AssistantSettings, 1)
        if current is None:
            current = AssistantSettings(id=1)
            db.add(current)
        current.provider, current.model = config.provider, config.model
        current.enabled = True
        user = await db.scalar(select(User).where(User.username == "knowledge-eval"))
        if user is None:
            user = make_user(username="knowledge-eval", email="eval@example.test")
            db.add(user)
            await db.flush()
            role_id = await db.scalar(select(Role.id).where(Role.code == "ADMIN"))
            db.add(UserRole(user_id=user.id, role_id=role_id))
        await db.commit()
        return user, current.version


async def ask(question, runtime, settings, config, user, version) -> dict:
    recorded: list[evidence.Evidence] = []

    def evidence_for_turn(*args, **kwargs):
        recorded.append(evidence.Evidence(*args, **kwargs))
        return recorded[-1]

    async def receive():
        await asyncio.Future()

    state = SimpleNamespace(state=SimpleNamespace(assistant_runtime=runtime))
    request = Request({"type": "http", "app": state}, receive)
    data = ChatRequest(
        messages=[
            {"role": "assistant" if index % 2 else "user", "content": text}
            for index, text in enumerate(
                [*question.get("history", ()), question["question"]]
            )
        ],
        request_id=uuid4(),
    )
    started = perf_counter()
    reply, errors, searches = "", [], 0
    with patch.object(streaming, "Evidence", evidence_for_turn):
        async for frame in streaming.stream_events(
            request, data, settings, bearer(user, settings), config, user.id, version
        ):
            if not frame.startswith("event: "):
                continue
            event, payload = frame.split("\n", 1)
            values = json.loads(payload.removeprefix("data: "))
            if event == "event: delta":
                reply += values["text"]
            elif event == "event: error":
                errors.append(values)
            elif event == "event: progress":
                searches += "Knowledge Base" in values["label"]
    passages = [item.source for turn in recorded for item in turn.passages]
    return {
        "id": question["id"],
        "kind": question["kind"],
        "question": question["question"],
        "passed": not errors and score(question, reply),
        "searches": searches,
        "tidy": tidy(reply),
        "characters": len(reply),
        "refused": reply.strip() == NOT_FOUND,
        "sources": passages,
        "reply": reply,
        "errors": errors,
        "milliseconds": milliseconds(started),
    }


async def evaluate(args) -> list[dict]:
    url = os.environ["TEST_DATABASE_URL"]
    validate_test_database_url(url)
    configure_test_environment()
    register_models()
    settings = get_settings().model_copy(
        update={
            "vimo_ollama_base_url": OLLAMA,
            "vimo_qdrant_url": args.qdrant,
        }
    )
    config = ProviderConfig("ollama", args.model, OLLAMA, None)
    questions = [
        item
        for path in QUESTIONS
        for item in json.loads(path.read_text(encoding="utf-8"))
        if args.split in ("all", item["split"])
        and (not args.source or item["source"] in args.source)
        and (not args.question or item["id"] in args.question)
    ]
    engine = create_async_engine(url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    runtime = AssistantRuntime(settings)
    patches = [
        patch(f"{module}.get_session_factory", lambda: sessions)
        for module in SESSION_FACTORIES
    ]
    results = []
    try:
        user, version = await prepare(sessions, config)
        async with httpx.AsyncClient(timeout=120) as client:
            await runtime.http.aclose()
            runtime.http = client
            with patch.multiple(
                admission,
                acquire=mock_acquire,
                valid=mock_valid,
                release=mock_release,
                provider_slot=no_slot,
            ):
                for item in patches:
                    item.start()
                for question in questions:
                    result = await ask(
                        question, runtime, settings, config, user, version
                    )
                    results.append(result)
                    mark = "pass" if result["passed"] else "FAIL"
                    print(
                        f"{mark} {result['id']} {result['kind']} "
                        f"searches={result['searches']} {result['milliseconds']} ms",
                        flush=True,
                    )
    finally:
        patch.stopall()
        await runtime.close()
        await engine.dispose()
    return results


def summarize(results: list[dict]) -> dict:
    answers = [item for item in results if item["kind"] == "answer"]
    others = [item for item in results if item["kind"] != "answer"]
    return {
        "answered_correctly": [sum(i["passed"] for i in answers), len(answers)],
        "wrongly_refused": [sum(i["refused"] for i in answers), len(answers)],
        "refused_correctly": [sum(i["passed"] for i in others), len(others)],
        "tidy": [sum(i["tidy"] for i in results), len(results)],
        "average_characters": sum(i["characters"] for i in results) // len(results),
        "searched": [sum(i["searches"] > 0 for i in results), len(results)],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="qwen3.5:4b")
    parser.add_argument(
        "--split",
        choices=("main", "holdout", "safety", "variety", "variety-holdout", "all"),
        default="main",
    )
    parser.add_argument("--source", action="append", default=[])
    parser.add_argument("--question", action="append", default=[])
    parser.add_argument("--qdrant", default="http://127.0.0.1:6333")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = asyncio.run(evaluate(args))
    summary = summarize(results)
    print(json.dumps(summary, indent=2))
    args.output.write_text(
        json.dumps({"summary": summary, "questions": results}, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
