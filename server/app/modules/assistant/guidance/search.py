"""Permission-filtered semantic and lexical search over reviewed guides."""

import re

import httpx

from app.core.config import Settings
from app.modules.assistant.guidance import qdrant
from app.modules.assistant.guidance.catalog import GUIDES, ROUTES, Guide

STOPWORDS = {
    "a",
    "an",
    "and",
    "can",
    "do",
    "how",
    "i",
    "in",
    "is",
    "me",
    "my",
    "of",
    "on",
    "or",
    "please",
    "the",
    "to",
    "what",
    "where",
}


def allowed(guide: Guide, permissions: set[str]) -> bool:
    return permissions.issuperset(guide.permissions) and (
        not guide.any_permissions or not permissions.isdisjoint(guide.any_permissions)
    )


async def search_guides(
    client: httpx.AsyncClient | None,
    settings: Settings,
    query: str,
    permissions: set[str],
    vector: list[float] | None,
    diagnostics: dict | None = None,
) -> list[dict]:
    eligible = [guide for guide in GUIDES if allowed(guide, permissions)]
    by_point = {qdrant.point_id(guide.id): guide for guide in eligible}
    semantic: dict[str, int] = {}
    semantic_scores: dict[str, float] = {}
    semantic_status = "not_requested" if vector is None else "unavailable"
    if client is not None and vector is not None and by_point:
        try:
            response = await qdrant.request(
                client,
                settings,
                "POST",
                f"/collections/{qdrant.COLLECTION}/points/query",
                body={
                    "query": vector,
                    "filter": {"must": [{"has_id": list(by_point)}]},
                    "limit": 12,
                    "score_threshold": 0.58,
                    "with_payload": True,
                },
            )
            response.raise_for_status()
            points = response.json()["result"]["points"]
            if not isinstance(points, list):
                raise TypeError
            semantic_status = "ok"
            for point in points:
                guide = by_point.get(str(point["id"]))
                payload = point.get("payload") or {}
                if (
                    guide
                    and payload.get("guide_id") == guide.id
                    and payload.get("version") == guide.version
                    and payload.get("catalog_hash") == qdrant.CATALOG_HASH
                ):
                    semantic.setdefault(guide.id, len(semantic))
                    score = point.get("score")
                    if isinstance(score, (float, int)):
                        semantic_scores[guide.id] = float(score)
        except (
            qdrant.QdrantUnavailable,
            httpx.HTTPError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
        ):
            pass  # Reviewed catalog remains searchable when Qdrant is unavailable.
    tokens = set(re.findall(r"[\w]+", query.casefold())) - STOPWORDS
    lexical = []
    for guide in eligible:
        title_terms = set(re.findall(r"[\w]+", guide.title.casefold()))
        content_terms = set(re.findall(r"[\w]+", guide.content.casefold()))
        # A single generic overlap in a multi-term query can yield an unrelated guide.
        if len(tokens) >= 3 and len(tokens & (title_terms | content_terms)) < 2:
            continue
        score = len(tokens & content_terms) + 2 * len(tokens & title_terms)
        if score:
            lexical.append((guide.id, score))
    lexical.sort(key=lambda item: (-item[1], item[0]))
    lexical_rank = {guide_id: rank for rank, (guide_id, _) in enumerate(lexical)}

    # Reciprocal rank fusion rewards agreement without equating incomparable scores.
    def rank(guide: Guide) -> tuple[float, str]:
        score = 1 / (60 + semantic[guide.id] + 1) if guide.id in semantic else 0
        score += (
            1 / (60 + lexical_rank[guide.id] + 1) if guide.id in lexical_rank else 0
        )
        return (-score, guide.id)

    matches = [
        guide for guide in eligible if guide.id in semantic or guide.id in lexical_rank
    ]
    matches.sort(key=rank)
    if diagnostics is not None:
        diagnostics.update(
            {
                "semantic_status": semantic_status,
                "semantic_scores": semantic_scores,
                "keyword_ranks": lexical_rank,
                "collection": qdrant.COLLECTION,
            }
        )
    return [
        {
            "id": guide.id,
            "version": guide.version,
            "title": guide.title,
            "content": guide.content,
            "url": ROUTES[guide.route_key],
        }
        for guide in matches[:3]
    ]
