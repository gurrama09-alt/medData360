from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import PLATFORM_DISCLAIMER, settings
from app.routers import clinical, dashboard, integration, privacy, reports
from app.services.supabase_service import supabase_db

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Unified Medical Data Intelligence Platform (Demonstration Only)",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(privacy.router)
app.include_router(clinical.router)
app.include_router(integration.router)
app.include_router(reports.router)


@app.get("/")
def root():
    return {
        "status": "ok",
        "service": settings.app_name,
        "docs": "/docs",
        "health": "/api/health",
        "disclaimer": PLATFORM_DISCLAIMER,
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
        "database_mode": "supabase" if supabase_db.is_configured else "local_memory",
        "disclaimer": PLATFORM_DISCLAIMER,
    }
