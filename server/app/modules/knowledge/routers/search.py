"""Try a question, to see which sections Vimo would find."""

from contextlib import nullcontext

import httpx
from fastapi import APIRouter, Depends

from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    get_file_service,
    require_file_permission,
)
from app.modules.files.services.files import FileService
from app.modules.knowledge.schemas.search import (
    GuideFound,
    QuestionInput,
    QuestionResult,
    SectionFound,
)
from app.modules.knowledge.services.guides import current_guides, search_guides
from app.modules.knowledge.services.search import question_vector, search
from app.shared import ApiResponse

router = APIRouter()


@router.post("/search", response_model=ApiResponse[QuestionResult])
async def try_question(
    data: QuestionInput,
    actor: FileActor = Depends(require_file_permission("knowledge.read")),
    files: FileService = Depends(get_file_service),
):
    async with httpx.AsyncClient(follow_redirects=False) as client:
        vector = await question_vector(files.settings, client, data.question)
        result = await search(
            lambda: nullcontext(files.db),
            files.settings,
            client,
            data.question,
            # Everyone who may read the Knowledge Base sees every published document.
            role_ids=None,
            vector=vector,
        )
    guides = await search_guides(
        files.db,
        [guide for guide in await current_guides(files.db) if guide.is_active],
        data.question,
        vector,
        limit=3,
    )
    return ApiResponse(
        data=QuestionResult(
            sections=[
                SectionFound.model_validate(item, from_attributes=True)
                for item in result.sections
            ],
            guides=[
                GuideFound(id=guide.id, title=guide.title, content=guide.content)
                for guide in guides
            ],
            by_meaning=result.by_meaning,
        )
    )
