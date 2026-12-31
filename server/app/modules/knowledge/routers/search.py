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
    QuestionInput,
    QuestionResult,
    SectionFound,
)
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
        result = await search(
            lambda: nullcontext(files.db),
            files.settings,
            client,
            data.question,
            # Everyone who may read the Knowledge Base sees every published document.
            role_ids=None,
            vector=await question_vector(files.settings, client, data.question),
        )
    return ApiResponse(
        data=QuestionResult(
            sections=[
                SectionFound.model_validate(item, from_attributes=True)
                for item in result.sections
            ],
            by_meaning=result.by_meaning,
        )
    )
