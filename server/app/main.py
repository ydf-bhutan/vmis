from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.health import router as health_router
from app.core.rate_limit import RateLimiter, RateLimitMiddleware
from app.core.read_cache import ReadCache
from app.db.session import check_database_connection, close_database_connection
from app.integrations.object_storage import get_object_storage
from app.integrations.object_storage.exceptions import (
    MultipartUploadFailed,
    ObjectChanged,
    ObjectNotFound,
    ObjectStorageError,
)
from app.modules.announcements.routers import router as announcements_router
from app.modules.assistant.routers import router as assistant_router
from app.modules.assistant.services.runtime import AssistantRuntime
from app.modules.audit.routers.audit_logs import router as audit_router
from app.modules.audit.routers.retention import (
    router as audit_retention_router,
)
from app.modules.audit.services.request import audit_request
from app.modules.auth.routers.auth import router as auth_router
from app.modules.badge_rules.routers import router as badge_rules_router
from app.modules.catalogs.routers import router as public_catalogs_router
from app.modules.coordinators.routers import router as coordinators_router
from app.modules.emails.routers.jobs import router as emails_router
from app.modules.emails.routers.settings import router as email_settings_router
from app.modules.event_types.routers import router as event_types_router
from app.modules.events.routers import router as events_router
from app.modules.events.routers.public import router as public_events_router
from app.modules.feedback.routers.feedback import router as feedback_router
from app.modules.files.routers import router as files_router
from app.modules.files.services.logging import configure_file_logging
from app.modules.focus_areas.routers import router as focus_areas_router
from app.modules.gnh_pillars.routers import router as gnh_pillars_router
from app.modules.knowledge.routers import router as knowledge_router
from app.modules.locations.routers.admin import router as admin_locations_router
from app.modules.locations.routers.public import router as locations_router
from app.modules.notifications.routers.notifications import (
    router as notifications_router,
)
from app.modules.notifications.services.runtime import app_notification_workers
from app.modules.occupations.routers import router as occupations_router
from app.modules.onboarding.routers.onboarding import router as onboarding_router
from app.modules.onboarding.routers.review_policy import router as review_policy_router
from app.modules.organizations.routers import router as organizations_router
from app.modules.permissions.routers import router as permissions_router
from app.modules.portfolio_records.routers.portfolio_records import (
    router as portfolio_records_router,
)
from app.modules.portfolios.routers.portfolios import router as portfolios_router
from app.modules.public_coordinators.routers.public_coordinators import (
    router as public_coordinators_router,
)
from app.modules.qualifications.routers import router as qualifications_router
from app.modules.reports.routers import router as reports_router
from app.modules.reports.routers.programme import router as programme_reports_router
from app.modules.resource_categories.routers import router as resource_categories_router
from app.modules.resources.routers.public import router as public_resources_router
from app.modules.resources.routers.resources import router as resources_router
from app.modules.roles.routers import router as roles_router
from app.modules.sdgs.routers import router as sdgs_router
from app.modules.service_hours.routers.service_hours import (
    router as service_hours_router,
)
from app.modules.skills.routers import router as skills_router
from app.modules.testimonials.routers import router as testimonials_router
from app.modules.users.routers.account import router as account_router
from app.modules.users.routers.lookups import router as lookups_router
from app.modules.users.routers.management import router as users_router
from app.modules.volunteer_shortlists.routers.shortlists import (
    router as volunteer_shortlists_router,
)
from app.modules.volunteers.routers import router as volunteer_onboarding_router
from app.shared import ApiResponse

settings = get_settings()


@asynccontextmanager
async def lifespan(application: FastAPI):
    if settings.app_env != "test":
        await check_database_connection()
    configure_file_logging()
    storage = None
    configured = get_settings()
    if configured.storage_enabled:
        storage = get_object_storage()
        if configured.storage_auto_create_buckets:
            try:
                await storage.health_check(configured.s3_private_bucket or "")
            except ObjectStorageError:
                await storage.create_development_bucket(
                    configured.s3_private_bucket or ""
                )
    assistant_runtime = AssistantRuntime(configured)
    application.state.assistant_runtime = assistant_runtime
    read_cache = (
        ReadCache.from_settings(configured) if configured.read_cache_enabled else None
    )
    application.state.read_cache = read_cache
    rate_limiter = None
    try:
        rate_limiter = RateLimiter.from_settings(configured)
        application.state.rate_limiter = rate_limiter
        async with app_notification_workers(configured):
            yield
    finally:
        try:
            try:
                try:
                    if rate_limiter is not None:
                        await rate_limiter.close()
                finally:
                    if read_cache is not None:
                        await read_cache.close()
            finally:
                await assistant_runtime.close()
        finally:
            await close_database_connection()
            if storage:
                await storage.close()
                get_object_storage.cache_clear()


# Hiding only the pages would still leave the full schema downloadable.
api_docs_enabled = settings.app_env != "production"

app = FastAPI(
    title="VMIS API",
    description="Backend API for the Volunteer Management Information System",
    version="1.0.0",
    docs_url="/docs" if api_docs_enabled else None,
    redoc_url="/redoc" if api_docs_enabled else None,
    openapi_url="/openapi.json" if api_docs_enabled else None,
    lifespan=lifespan,
)

app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    expose_headers=["Retry-After"],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Idempotency-Key",
        "X-Turnstile-Token",
    ],
    max_age=3600,
)

app.include_router(users_router)
app.include_router(announcements_router)
app.include_router(assistant_router)
app.include_router(account_router)
app.include_router(portfolios_router)
app.include_router(lookups_router)
app.include_router(event_types_router)
app.include_router(events_router)
app.include_router(public_events_router)
app.include_router(feedback_router)
app.include_router(badge_rules_router)
app.include_router(skills_router)
app.include_router(portfolio_records_router)
app.include_router(occupations_router)
app.include_router(gnh_pillars_router)
app.include_router(sdgs_router)
app.include_router(service_hours_router)
app.include_router(focus_areas_router)
app.include_router(testimonials_router)
app.include_router(resource_categories_router)
app.include_router(resources_router)
app.include_router(knowledge_router)
app.include_router(reports_router)
app.include_router(programme_reports_router)
app.include_router(public_resources_router)
app.include_router(public_catalogs_router)
app.include_router(qualifications_router)
app.include_router(auth_router)
app.include_router(files_router)
app.include_router(organizations_router)
app.include_router(volunteer_onboarding_router)
app.include_router(coordinators_router)
app.include_router(volunteer_shortlists_router)
app.include_router(public_coordinators_router)
app.include_router(emails_router)
app.include_router(email_settings_router)
app.include_router(notifications_router)
app.include_router(onboarding_router)
app.include_router(review_policy_router)
app.include_router(audit_router)
app.include_router(audit_retention_router)
app.include_router(health_router)
app.include_router(roles_router)
app.include_router(permissions_router)
app.include_router(locations_router)
app.include_router(admin_locations_router)


@app.exception_handler(RequestValidationError)
async def credential_validation_error(request: Request, exc: RequestValidationError):
    if request.url.path.startswith(
        (
            "/api/v1/auth",
            "/api/v1/assistant",
            "/api/v1/admin/assistant-settings",
            "/api/v1/admin/notifications",
            "/api/v1/admin/email-settings",
            "/api/v1/announcements",
            "/api/v1/resources",
            "/api/v1/knowledge",
            "/api/v1/testimonials",
            "/api/v1/me/account/delete",
        )
    ):
        # FastAPI's default includes rejected input, which may contain passwords.
        return JSONResponse(
            status_code=422,
            content={
                "detail": [
                    {key: error[key] for key in ("type", "loc", "msg")}
                    for error in exc.errors()
                ]
            },
        )
    return await request_validation_exception_handler(request, exc)


app.middleware("http")(audit_request)


@app.middleware("http")
async def file_cache_control(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith(
        (
            "/api/v1/files",
            "/api/v1/users",
            "/api/v1/auth",
            "/api/v1/assistant",
            "/api/v1/event-types",
            "/api/v1/events",
            "/api/v1/badge-rules",
            "/api/v1/admin/notifications",
            "/api/v1/announcements",
            "/api/v1/resources",
            "/api/v1/knowledge",
            "/api/v1/public/resources",
            "/api/v1/testimonials",
            "/api/v1/skills",
            "/api/v1/occupations",
            "/api/v1/roles",
            "/api/v1/permissions",
            "/api/v1/me",
            "/api/v1/coordinator",
            "/api/v1/admin",
            "/api/v1/organization-registration-requests",
            "/api/v1/coordinator-applications",
            "/api/v1/auth/email-verification",
        )
    ):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(ObjectStorageError)
async def storage_exception(request: Request, exc: ObjectStorageError):
    code = (
        409
        if isinstance(exc, (ObjectChanged, ObjectNotFound, MultipartUploadFailed))
        else 503
    )
    if isinstance(exc, ObjectChanged):
        detail = "Object changed during verification; upload again"
    elif isinstance(exc, MultipartUploadFailed):
        detail = "Multipart upload failed; verify the uploaded parts"
    elif isinstance(exc, ObjectNotFound):
        detail = "Storage object or multipart session is missing"
    else:
        detail = "Object storage is unavailable or the operation failed"
    return JSONResponse(
        status_code=code,
        content={"detail": detail},
        headers={"Cache-Control": "no-store"},
    )


@app.get("/")
async def root() -> ApiResponse[str]:
    return ApiResponse[str](message="API is available", data="Hello from VMIS API")
