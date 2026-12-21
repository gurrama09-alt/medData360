from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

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
    allow_origins=list(
        dict.fromkeys(
            settings.cors_origin_list
            + [
                "http://localhost:3000",
                "http://127.0.0.1:3000",
                "http://localhost:8000",
                "http://127.0.0.1:8000",
            ]
        )
    ),
    allow_origin_regex=r"https://.*\.vercel\.app|http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(privacy.router)
app.include_router(clinical.router)
app.include_router(integration.router)
app.include_router(reports.router)


FRONTEND_OUT_DIR = Path(__file__).resolve().parent.parent.parent / "frontend" / "out"


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
        "database_mode": "supabase" if supabase_db.is_configured else "local_memory",
        "single_server_ui": FRONTEND_OUT_DIR.exists(),
        "disclaimer": PLATFORM_DISCLAIMER,
    }


if FRONTEND_OUT_DIR.exists():
    next_assets = FRONTEND_OUT_DIR / "_next"
    if next_assets.exists():
        app.mount("/_next", StaticFiles(directory=str(next_assets)), name="next-assets")


@app.get("/{full_path:path}", include_in_schema=False)
def serve_frontend(full_path: str):
    if full_path.startswith("api/") or full_path in {"docs", "redoc", "openapi.json"}:
        raise HTTPException(status_code=404, detail="Not Found")

    if not FRONTEND_OUT_DIR.exists():
        if full_path == "":
            return {
                "status": "ok",
                "service": settings.app_name,
                "docs": "/docs",
                "health": "/api/health",
                "disclaimer": PLATFORM_DISCLAIMER,
            }
        raise HTTPException(status_code=404, detail="Frontend build not found. Run 'npm run build' in frontend/.")

    clean = full_path.strip("/")
    if clean == "":
        return FileResponse(str(FRONTEND_OUT_DIR / "index.html"))

    direct = FRONTEND_OUT_DIR / clean
    if direct.is_file():
        return FileResponse(str(direct))

    html_file = FRONTEND_OUT_DIR / f"{clean}.html"
    if html_file.is_file():
        return FileResponse(str(html_file))

    nested_index = direct / "index.html"
    if nested_index.is_file():
        return FileResponse(str(nested_index))

    not_found = FRONTEND_OUT_DIR / "404.html"
    if not_found.is_file():
        return FileResponse(str(not_found), status_code=404)
    raise HTTPException(status_code=404, detail="Page not found")
