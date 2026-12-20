from typing import Any, Dict

from fastapi import APIRouter
from fastapi.responses import Response

from app.services.report_service import (
    build_unified_report,
    export_unified_report_csv,
    export_unified_report_pdf,
)

router = APIRouter(prefix="/api/reports", tags=["Unified Reports"])


@router.get("/unified")
def get_unified_report() -> Dict[str, Any]:
    return build_unified_report()


@router.get("/unified/csv")
def download_unified_csv() -> Response:
    report = build_unified_report()
    csv_bytes = export_unified_report_csv(report)
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="meddata360_unified_report.csv"'},
    )


@router.get("/unified/pdf")
def download_unified_pdf() -> Response:
    report = build_unified_report()
    pdf_bytes = export_unified_report_pdf(report)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="meddata360_unified_report.pdf"'},
    )
