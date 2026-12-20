from fastapi import APIRouter

from app.config import PLATFORM_DISCLAIMER
from app.models.schemas import DashboardStats
from app.state import state

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStats)
def get_dashboard_stats() -> DashboardStats:
    stats = state.get_dashboard_stats()
    return DashboardStats(**stats, disclaimer=PLATFORM_DISCLAIMER)
