from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.health import router as health_router
from app.db.session import check_database_connection, close_database_connection
from app.integrations.object_storage import get_object_storage
from app.integrations.object_storage.exceptions import (
    MultipartUploadFailed,
    ObjectChanged,
    ObjectNotFound,
    ObjectStorageError,
)
from app.modules.auth.routers.auth import router as auth_router
from app.modules.coordinators.routers import router as coordinators_router
from app.modules.emails.routers import router as emails_router
from app.modules.emails.services.runtime import app_email_worker
from app.modules.files.routers import router as files_router
from app.modules.files.services.logging import configure_file_logging
from app.modules.locations.routers.admin import router as admin_locations_router
from app.modules.locations.routers.public import router as locations_router
from app.modules.lookups.routers import router as lookups_router
from app.modules.onboarding.routers import router as onboarding_router
from app.modules.organizations.routers import router as organizations_router
from app.modules.permissions.routers import router as permissions_router
from app.modules.resources.routers import (
    resource_categories_router,
    volunteer_terms_router,
)
from app.modules.roles.routers import router as roles_router
from app.modules.users.routers.management import router as users_router
from app.modules.users.routers.volunteers import router as volunteers_router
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
    try:
        async with app_email_worker(configured):
            yield
    finally:
        await close_database_connection()
        if storage:
            await storage.close()
            get_object_storage.cache_clear()


app = FastAPI(
    title="VMIS API",
    description="Backend API for the Volunteer Management Information System",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(users_router)
app.include_router(lookups_router)
app.include_router(resource_categories_router)
app.include_router(volunteer_terms_router)
app.include_router(auth_router)
app.include_router(files_router)
app.include_router(organizations_router)
app.include_router(volunteer_onboarding_router)
app.include_router(coordinators_router)
app.include_router(emails_router)
app.include_router(onboarding_router)
app.include_router(health_router)
app.include_router(volunteers_router)
app.include_router(roles_router)
app.include_router(permissions_router)
app.include_router(locations_router)
app.include_router(admin_locations_router)


@app.middleware("http")
async def file_cache_control(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith(
        (
            "/api/v1/files",
            "/api/v1/users",
            "/api/v1/auth",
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
