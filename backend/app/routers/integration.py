from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response

from app.config import settings
from app.data.sample_data import generate_synthetic_medical_images
from app.models.schemas import (
    AIReadinessReport,
    ImageManifestItem,
    LabelUpdateRequest,
    SplitRequest,
    SplitSummary,
    StandardiseRequest,
)
from app.services.integration_service import (
    ALLOWED_IMAGE_EXTS,
    build_readiness_report,
    detect_duplicates,
    ingest_image_bytes,
    ingest_zip_bytes,
    split_dataset_leakage_free,
    standardise_images,
    update_labels,
)
from app.services.supabase_service import supabase_db
from app.state import state

router = APIRouter(prefix="/api/integration", tags=["Image Integration & AI Readiness"])


def _recompute_readiness() -> AIReadinessReport:
    exact, near = detect_duplicates(state.integration_images)
    split_sum = SplitSummary(**state.last_split) if state.last_split else None
    report = build_readiness_report(state.integration_images, exact, near, split_sum)
    state.last_readiness = report.model_dump()
    return report


@router.post("/upload")
async def upload_images(files: List[UploadFile] = File(...)) -> Dict[str, Any]:
    t0 = time.perf_counter()
    added: List[Dict[str, Any]] = []
    skipped = 0
    for file in files:
        if not file.filename:
            continue
        if "__MACOSX" in file.filename or Path(file.filename).name.startswith("."):
            skipped += 1
            continue
        ext = Path(file.filename).suffix.lower()
        if ext != ".zip" and ext not in ALLOWED_IMAGE_EXTS:
            skipped += 1
            continue
        raw = await file.read()
        if len(raw) > settings.max_upload_bytes:
            raise HTTPException(status_code=413, detail=f"{file.filename} exceeds {settings.max_upload_mb} MB limit.")
        if ext == ".zip":
            recs = ingest_zip_bytes(raw)
            for r in recs:
                state.integration_images[r["image_id"]] = r
                added.append(r)
        else:
            r = ingest_image_bytes(file.filename, raw)
            state.integration_images[r["image_id"]] = r
            added.append(r)

    if not added:
        raise HTTPException(
            status_code=400,
            detail="No supported image files found. Allowed formats: JPG, JPEG, PNG, BMP, or ZIP.",
        )

    state.last_split = None
    report = _recompute_readiness()
    for r in added:
        supa_path = None
        if not r.get("is_corrupted") and Path(r["storage_ref"]).exists():
            supa_path = supabase_db.upload_bytes(
                f"images/{r['image_id']}_{r['filename']}",
                Path(r["storage_ref"]).read_bytes(),
                "application/octet-stream",
            )
        supabase_db.upsert_row(
            "meddata_integration_images",
            {
                "image_id": r["image_id"],
                "filename": r["filename"],
                "storage_ref": r["storage_ref"],
                "supabase_storage_path": supa_path,
                "label": r["label"],
                "width": r["width"],
                "height": r["height"],
                "format": r["format"],
                "color_mode": r["color_mode"],
                "file_size_bytes": r["file_size_bytes"],
                "is_corrupted": r["is_corrupted"],
                "sha256": r.get("sha256"),
                "phash": r.get("phash"),
                "duplicate_group_id": r.get("duplicate_group_id"),
                "standardised": r.get("standardised", False),
            },
        )
    dur = (time.perf_counter() - t0) * 1000.0
    state.log_activity("integration", "Images Uploaded", f"Ingested {len(added)} image(s) (skipped {skipped})", dur)
    return {
        "added_count": len(added),
        "skipped_count": skipped,
        "manifest": [ImageManifestItem(**r) for r in state.integration_images.values()],
        "readiness": report,
    }


@router.post("/load-sample")
def load_sample_images() -> Dict[str, Any]:
    t0 = time.perf_counter()
    samples = generate_synthetic_medical_images()
    added_samples: List[Dict[str, Any]] = []
    for fname, label, raw in samples:
        r = ingest_image_bytes(fname, raw, explicit_label=label)
        state.integration_images[r["image_id"]] = r
        added_samples.append(r)

    state.last_split = None
    report = _recompute_readiness()
    for r in added_samples:
        supa_path = None
        if not r.get("is_corrupted") and Path(r["storage_ref"]).exists():
            supa_path = supabase_db.upload_bytes(
                f"images/{r['image_id']}_{r['filename']}",
                Path(r["storage_ref"]).read_bytes(),
                "application/octet-stream",
            )
        supabase_db.upsert_row(
            "meddata_integration_images",
            {
                "image_id": r["image_id"],
                "filename": r["filename"],
                "storage_ref": r["storage_ref"],
                "supabase_storage_path": supa_path,
                "label": r["label"],
                "width": r["width"],
                "height": r["height"],
                "format": r["format"],
                "color_mode": r["color_mode"],
                "file_size_bytes": r["file_size_bytes"],
                "is_corrupted": r["is_corrupted"],
                "sha256": r.get("sha256"),
                "phash": r.get("phash"),
                "duplicate_group_id": r.get("duplicate_group_id"),
                "standardised": r.get("standardised", False),
            },
        )
    dur = (time.perf_counter() - t0) * 1000.0
    state.log_activity("integration", "Synthetic Images Loaded", f"Loaded {len(samples)} synthetic test images", dur)
    return {
        "added_count": len(samples),
        "manifest": [ImageManifestItem(**r) for r in state.integration_images.values()],
        "readiness": report,
    }


@router.get("/inventory")
def get_inventory() -> Dict[str, Any]:
    report = _recompute_readiness()
    return {
        "manifest": [ImageManifestItem(**r) for r in state.integration_images.values()],
        "readiness": report,
    }


@router.get("/image/{image_id}")
def get_integration_image(image_id: str) -> Response:
    rec = state.integration_images.get(image_id)
    if not rec or rec.get("is_corrupted"):
        raise HTTPException(status_code=404, detail="Image not found or corrupted.")
    p = Path(rec["storage_ref"])
    if not p.exists():
        raise HTTPException(status_code=404, detail="Image file missing from storage.")
    fmt = rec.get("format", "PNG").lower()
    media = "image/jpeg" if fmt in {"jpg", "jpeg"} else f"image/{fmt}"
    return Response(content=p.read_bytes(), media_type=media)


@router.post("/standardise")
def run_standardisation(req: StandardiseRequest) -> Dict[str, Any]:
    t0 = time.perf_counter()
    if not state.integration_images:
        raise HTTPException(status_code=400, detail="No images in inventory.")
    count = standardise_images(state.integration_images, req)
    report = _recompute_readiness()
    dur = (time.perf_counter() - t0) * 1000.0
    state.log_activity(
        "integration",
        "Images Standardised",
        f"Standardised {count} images to {req.target_width}x{req.target_height} ({req.target_format})",
        dur,
    )
    return {
        "standardised_count": count,
        "manifest": [ImageManifestItem(**r) for r in state.integration_images.values()],
        "readiness": report,
    }


@router.post("/labels")
def update_image_labels(req: LabelUpdateRequest) -> Dict[str, Any]:
    t0 = time.perf_counter()
    updated = update_labels(state.integration_images, req)
    report = _recompute_readiness()
    dur = (time.perf_counter() - t0) * 1000.0
    state.log_activity("integration", "Labels Updated", f"Updated labels on {updated} image(s)", dur)
    return {
        "updated_count": updated,
        "manifest": [ImageManifestItem(**r) for r in state.integration_images.values()],
        "readiness": report,
    }


@router.get("/labels/export")
def export_label_mappings() -> Response:
    classes: Dict[str, Dict[str, Any]] = {}
    for rec in state.integration_images.values():
        lbl = rec.get("label", "Unlabelled")
        if lbl not in classes:
            classes[lbl] = {
                "label": lbl,
                "snomed_code": rec.get("snomed_code", ""),
                "icd_o_code": rec.get("icd_o_code", ""),
                "count": 0,
            }
        classes[lbl]["count"] += 1
    payload = json.dumps({"label_mappings": list(classes.values())}, indent=2).encode("utf-8")
    return Response(
        content=payload,
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="label_mappings.json"'},
    )


@router.post("/split")
def create_split(req: SplitRequest) -> Dict[str, Any]:
    t0 = time.perf_counter()
    if not state.integration_images:
        raise HTTPException(status_code=400, detail="No images in inventory.")
    summary = split_dataset_leakage_free(state.integration_images, req)
    state.last_split = summary.model_dump()
    report = _recompute_readiness()
    dur = (time.perf_counter() - t0) * 1000.0
    state.log_activity(
        "integration",
        "Dataset Split Created",
        f"Train={summary.train_count}, Val={summary.val_count}, Test={summary.test_count} (leakage={summary.leakage_detected})",
        dur,
    )
    return {"split": summary, "readiness": report}


@router.get("/readiness", response_model=AIReadinessReport)
def get_readiness() -> AIReadinessReport:
    return _recompute_readiness()


@router.delete("/clear")
def clear_inventory() -> Dict[str, str]:
    state.integration_images.clear()
    state.last_split = None
    state.last_readiness = None
    state.log_activity("integration", "Inventory Cleared", "Cleared image integration workspace", 0.0)
    return {"status": "cleared"}
