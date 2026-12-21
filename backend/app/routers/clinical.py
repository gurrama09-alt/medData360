from __future__ import annotations

import io
import json
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response

from app.config import settings
from app.data.sample_data import SYNTHETIC_CLINICAL_CASES
from app.models.schemas import (
    ClinicalAnalysisResponse,
    ClinicalTextRequest,
    ImageAnalysisResponse,
    ImageTextMatchRequest,
    ImageTextMatchResponse,
    SimilarCaseQuery,
    SimilarCaseResponse,
)
from app.services.clinical_service import (
    analyze_clinical_text,
    analyze_medical_image,
    match_images_to_text,
    search_similar_cases,
)
from app.services.supabase_service import supabase_db
from app.state import state

router = APIRouter(prefix="/api/clinical", tags=["Clinical Interpretation"])

ALLOWED_IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp"}


@router.get("/samples")
def get_sample_cases() -> Dict[str, Any]:
    return {"cases": SYNTHETIC_CLINICAL_CASES, "is_synthetic": True}


@router.post("/analyze", response_model=ClinicalAnalysisResponse)
def analyze_text(req: ClinicalTextRequest) -> ClinicalAnalysisResponse:
    res = analyze_clinical_text(req.text)
    state.clinical_analyses[res.analysis_id] = res.model_dump()
    state.total_entities_extracted += len(res.entities)
    analysis_payload = {
        "analysis_id": res.analysis_id,
        "input_preview": req.text[:250],
        "entities": [e.model_dump() for e in res.entities],
        "assertion_counts": res.assertion_counts,
        "structured_form": res.structured_form.model_dump(),
        "explanations": res.explanations.model_dump(),
        "processing_duration_ms": res.processing_duration_ms,
    }
    supabase_db.run_in_background(
        lambda: supabase_db.upsert_row("meddata_clinical_analyses", analysis_payload)
    )
    state.log_activity(
        "interpretation",
        "Clinical Text Analysed",
        f"Extracted {len(res.entities)} entities (Present: {res.assertion_counts.get('Present', 0)}, Absent: {res.assertion_counts.get('Absent', 0)})",
        res.processing_duration_ms,
    )
    return res


@router.post("/upload-cases")
async def upload_cases(file: UploadFile = File(...)) -> Dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    raw = await file.read()
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit.")

    lower = file.filename.lower()
    added: List[Dict[str, str]] = []
    if lower.endswith(".txt"):
        text = raw.decode("utf-8", errors="ignore")
        for i, block in enumerate([b.strip() for b in text.split("\n\n") if b.strip()], start=1):
            added.append({"case_id": f"USR-{len(state.custom_cases)+i}", "title": f"{file.filename} #{i}", "text": block})
    elif lower.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(raw))
        text_col = next((c for c in df.columns if c.lower() in {"text", "note", "clinical_text", "description", "case"}), df.columns[0])
        for i, row in df.iterrows():
            added.append({"case_id": f"USR-{len(state.custom_cases)+int(i)+1}", "title": f"{file.filename} Row {int(i)+1}", "text": str(row[text_col])})
    elif lower.endswith(".json"):
        data = json.loads(raw.decode("utf-8"))
        items = data if isinstance(data, list) else data.get("cases", [data])
        for i, item in enumerate(items):
            txt = item.get("text") or item.get("note") or json.dumps(item)
            added.append({"case_id": f"USR-{len(state.custom_cases)+i+1}", "title": item.get("title", f"{file.filename} #{i+1}"), "text": str(txt)})
    else:
        raise HTTPException(status_code=400, detail="Upload .txt, .csv, or .json clinical cases.")

    state.custom_cases.extend(added)
    state.log_activity("interpretation", "Clinical Cases Uploaded", f"Added {len(added)} custom cases from {file.filename}", 0.0)
    return {"added_count": len(added), "total_custom_cases": len(state.custom_cases)}


@router.post("/similar-cases", response_model=SimilarCaseResponse)
def similar_cases(req: SimilarCaseQuery) -> SimilarCaseResponse:
    t0 = time.perf_counter()
    res = search_similar_cases(req.query, req.top_k, extra_cases=state.custom_cases)
    dur = (time.perf_counter() - t0) * 1000.0
    state.log_activity("interpretation", "Similar Case Search", f"Top {len(res.results)} matches for query", dur)
    return res


@router.post("/analyze-image", response_model=ImageAnalysisResponse)
async def analyze_image(file: UploadFile = File(...)) -> ImageAnalysisResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_IMG_EXTS:
        raise HTTPException(status_code=400, detail="Supported image formats: JPG, JPEG, PNG, BMP.")
    raw = await file.read()
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit.")

    try:
        res = analyze_medical_image(file.filename, raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid or corrupted image: {exc}") from exc

    state.clinical_images[res.image_id] = {
        "image_id": res.image_id,
        "filename": res.filename,
        "label": res.predicted_category,
        "image_type": res.image_type,
        "caption": res.generated_caption,
        "raw": raw,
        "content_type": file.content_type or "image/png",
        "preview_url": f"/api/clinical/image/{res.image_id}",
    }
    state.log_activity("interpretation", "Medical Image Analysed", f"{file.filename} -> {res.predicted_category}", res.processing_duration_ms)
    return res


@router.get("/image/{image_id}")
def get_clinical_image(image_id: str) -> Response:
    rec = state.clinical_images.get(image_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Image not found.")
    return Response(content=rec["raw"], media_type=rec.get("content_type", "image/png"))


@router.post("/image-text-match", response_model=ImageTextMatchResponse)
def image_text_match(req: ImageTextMatchRequest) -> ImageTextMatchResponse:
    combined: List[Dict[str, Any]] = list(state.clinical_images.values())
    for img in state.integration_images.values():
        if not img.get("is_corrupted"):
            combined.append(
                {
                    "image_id": img["image_id"],
                    "filename": img["filename"],
                    "label": img.get("label", "Unlabelled"),
                    "image_type": img.get("format", ""),
                    "caption": f"{img.get('label', '')} medical image ({img.get('width')}x{img.get('height')})",
                    "preview_url": img.get("preview_url", ""),
                }
            )
    return match_images_to_text(req.query, req.top_k, combined)
