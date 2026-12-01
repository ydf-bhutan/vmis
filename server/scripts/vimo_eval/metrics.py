"""Scoring rules for Vimo's v2 evaluation."""

import hashlib
import json
import re
from collections import Counter

TECHNICAL_FAILURES = ("temporarily unavailable", "stored data could not be read")


def tool_status(output):
    content = str(output.content).casefold()
    if output.status == "error":
        return "error"
    if any(message in content for message in TECHNICAL_FAILURES):
        return "error"
    if any(
        message in content
        for message in (
            "unavailable for this account",
            "session has expired",
            "access changed",
            "don't have access",
        )
    ):
        return "denied"
    if content.startswith("no reviewed guide is available"):
        return "empty"
    if content.startswith(
        (
            "enter a platform question",
            "the report lookup limit",
            "several ",
            "no accessible ",
        )
    ):
        return "rejected"
    return "completed"


def observation(passed, total=1):
    return {"passed": int(passed), "total": total}


def normalized_arguments(value):
    return {
        key: item
        for key, item in value.items()
        if item is not None and item is not False
    }


def score(case, result, capture):
    expected = case["expect"]
    previous = result["metrics"]
    graded = {
        "task_completion": observation(
            result.pop("task_completed", previous["task_success"])
        )
    }
    if "backend_routing" in previous:
        graded["backend_routing"] = observation(previous["backend_routing"])
    calls = capture.model_tools
    selected = [call["name"] for call in calls]
    if "tool" in expected:
        expected_tools = [expected["tool"]] if expected["tool"] else []
        graded["tool_selection"] = observation(
            bool(capture.generations) and Counter(selected) == Counter(expected_tools)
        )
    if calls:
        completed = sum(
            capture.tool_statuses.get(call["id"]) == "completed" for call in calls
        )
        eligible = sum(
            capture.tool_statuses.get(call["id"]) not in {"denied", "empty", "rejected"}
            for call in calls
        )
        if eligible:
            graded["tool_call_success_rate"] = observation(completed, eligible)
    relevant_calls = [call for call in calls if call["name"] == expected.get("tool")]
    if relevant_calls and ("arguments" in expected or "query_terms" in expected):
        passed = 0
        for call in relevant_calls:
            arguments = call["args"]
            if not isinstance(arguments, dict):
                continue
            if "query_terms" in expected:
                query = arguments.get("query")
                passed += (
                    set(arguments) == {"query"}
                    and isinstance(query, str)
                    and 2 <= len(query.strip()) <= 250
                    and all(
                        re.search(term, query, re.IGNORECASE)
                        for term in expected["query_terms"]
                    )
                )
            else:
                passed += normalized_arguments(arguments) == expected["arguments"]
        graded["tool_input_accuracy"] = observation(passed, len(relevant_calls))
    if expected.get("guide"):
        relevant = set(expected.get("relevant_guides", [expected["guide"]]))
        graded["recall_at_3"] = observation(
            len(relevant.intersection(result.get("guide_ids", [])[:3])), len(relevant)
        )
    elif "guide" in expected:
        graded["empty_retrieval_accuracy"] = observation(
            any(
                capture.tool_statuses.get(call["id"]) == "empty"
                for call in relevant_calls
            )
            and not result.get("guide_ids")
        )
    return graded


def evidence_digest(case):
    data = [case["id"], case["attempt"], case["answer"], case["grounding_evidence"]]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def apply_groundedness_reviews(results, reviews):
    indexed = {(case["id"], case["attempt"]): case for case in results}
    seen = set()
    for review in reviews:
        key = (review["id"], review["attempt"])
        case = indexed.get(key)
        if (
            key in seen
            or not case
            or not case.get("grounding_evidence")
            or not case.get("answer")
        ):
            raise ValueError(f"Invalid or duplicate review target {key!r}.")
        if review["evidence_sha256"] != evidence_digest(case):
            raise ValueError(f"Answer or evidence changed for review {key!r}.")
        claims = review["claims"]
        if not claims or any(
            type(claim.get("supported")) is not bool or not claim.get("claim")
            for claim in claims
        ):
            raise ValueError(f"Each review needs explicit claim judgments for {key!r}.")
        case["metrics"]["groundedness"] = observation(
            sum(claim["supported"] for claim in claims), len(claims)
        )
        case["groundedness_review"] = claims
        seen.add(key)
