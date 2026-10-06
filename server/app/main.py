from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.shared import ApiResponse
from app.modules.auth.routers.auth import router as auth_router
from app.modules.permissions.routers import router as permissions_router
from app.modules.roles.routers import router as roles_router
from app.modules.users.routers.volunteers import router as volunteers_router
from app.modules.audit_logs.routers import router as audit_logs_router
from app.modules.focus_areas.routers import router as focus_areas_router
from app.modules.gnh_pillars.routers import router as gnh_pillars_router

settings = get_settings()

app = FastAPI(
    title="VMIS API",
    description="Backend API for the Volunteer Management Information System",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router)
app.include_router(volunteers_router)
app.include_router(roles_router)
app.include_router(permissions_router)
app.include_router(audit_logs_router)
app.include_router(focus_areas_router)
app.include_router(gnh_pillars_router)

@app.get("/")
async def root() -> ApiResponse[str]:
    return ApiResponse[str](message="API is available", data="Hello from VMIS API")
