"""Read bounded, authorized reporting evidence for Vimo."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.schemas.assistant import ReportContext, ReportQuestion
from app.modules.reports.services.annual_work_plan import business_today
from app.modules.reports.services.assistant_access import ReportAccess
from app.modules.reports.services.assistant_activity import activity
from app.modules.reports.services.assistant_filters import date_window, filters_for
from app.modules.reports.services.assistant_programmes import program_reports, work_plan


async def read_reporting_evidence(
    db: AsyncSession,
    access: ReportAccess,
    question: ReportQuestion,
    context: ReportContext | None,
    *,
    include_excerpt: bool = False,
) -> dict:
    if question.dataset == "work_plan":
        year = question.year or (
            context.year if context and context.dataset == "work_plan" else None
        )
        return await work_plan(
            db, access, year or business_today().year, include_excerpt
        )
    window = date_window(question, context)
    filters = await filters_for(db, access, question, context, window)
    if question.dataset == "activity":
        return await activity(db, access, question, filters, include_excerpt)
    result = await program_reports(
        db, access, question.dataset, filters, include_excerpt, question.include_records
    )
    if question.compare_with:
        result["comparison"] = await program_reports(
            db,
            access,
            question.dataset,
            filters.model_copy(update=question.compare_with.model_dump()),
            include_excerpt,
            question.include_records,
        )
    return result
