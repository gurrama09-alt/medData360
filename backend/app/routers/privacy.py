from __future__ import annotations

import io
import json
import time
import uuid
from typing import Any, Dict, List

import pandas as pd
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.config import settings
from app.data.sample_data import SYNTHETIC_PATIENT_RECORDS
from app.models.schemas import (
    AnonymiseRequest,
    AnonymiseResponse,
    ColumnRoleUpdateRequest,
    DatasetUploadResponse,
    PrivacyRiskRequest,
    PrivacyRiskResponse,
)
from app.services.privacy_service import (
    anonymise_dataset,
    classify_columns,
    compute_privacy_risk,
    parse_tabular_bytes,
)
from app.services.supabase_service import supabase_db
from app.state import state

router = APIRouter(prefix="/api/privacy", tags=["Privacy & Anonymisation"])


def _get_dataset_or_404(dataset_id: str) -> Dict[str, Any]:
    ds = state.datasets.get(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found. Please upload or load sample data first.")
    return ds


@router.post("/upload", response_model=DatasetUploadResponse)
async def upload_dataset(file: UploadFile = File(...)) -> DatasetUploadResponse:
    t0 = time.perf_counter()
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    lower = file.filename.lower()
    if not (lower.endswith(".csv") or lower.endswith(".json")):
        raise HTTPException(status_code=400, detail="Only .csv and .json (including FHIR JSON) files are supported.")

    raw = await file.read()
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit.")

    try:
        df, fmt = parse_tabular_bytes(file.filename, raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse dataset: {exc}") from exc

    if df.empty:
        raise HTTPException(status_code=400, detail="Uploaded dataset contains 0 records.")

    dataset_id = str(uuid.uuid4())[:8]
    classifications = classify_columns(df)
    role_map = {c.column: c.role for c in classifications}

    state.datasets[dataset_id] = {
        "dataset_id": dataset_id,
        "filename": file.filename,
        "format": fmt,
        "df": df,
        "classifications": role_map,
        "anonymised_df": None,
        "last_result": None,
        "is_synthetic_sample": False,
    }
    state.total_records_analysed += len(df)
    upload_filename = file.filename
    supabase_db.run_in_background(
        lambda: supabase_db.upsert_row(
            "meddata_datasets",
            {
                "dataset_id": dataset_id,
                "filename": upload_filename,
                "format": fmt,
                "row_count": len(df),
                "classifications": role_map,
                "storage_path": supabase_db.upload_bytes(
                    f"datasets/{dataset_id}/{upload_filename}", raw, "application/octet-stream"
                ),
                "is_synthetic_sample": False,
            },
        )
    )
    dur = (time.perf_counter() - t0) * 1000.0
    state.log_activity("privacy", "Dataset Uploaded", f"{file.filename} ({len(df)} records, {fmt})", dur)

    return DatasetUploadResponse(
        dataset_id=dataset_id,
        filename=file.filename,
        format=fmt,
        row_count=len(df),
        columns=list(df.columns),
        preview=df.head(50).fillna("").to_dict(orient="records"),
        classifications=classifications,
        is_synthetic_sample=False,
    )


class DirectRecordsRequest(BaseModel):
    records: List[Dict[str, Any]] = Field(..., min_length=1)
    filename: str = "patient_details_entry.json"


@router.post("/submit-records", response_model=DatasetUploadResponse)
def submit_patient_records(req: DirectRecordsRequest) -> DatasetUploadResponse:
    t0 = time.perf_counter()
    df = pd.DataFrame(req.records)
    if df.empty:
        raise HTTPException(status_code=400, detail="No patient records provided.")

    dataset_id = str(uuid.uuid4())[:8]
    classifications = classify_columns(df)
    role_map = {c.column: c.role for c in classifications}

    state.datasets[dataset_id] = {
        "dataset_id": dataset_id,
        "filename": req.filename,
        "format": "json",
        "df": df,
        "classifications": role_map,
        "anonymised_df": None,
        "last_result": None,
        "is_synthetic_sample": False,
    }
    state.total_records_analysed += len(df)
    raw_json = json.dumps(req.records, indent=2).encode("utf-8")
    req_filename = req.filename
    supabase_db.run_in_background(
        lambda: supabase_db.upsert_row(
            "meddata_datasets",
            {
                "dataset_id": dataset_id,
                "filename": req_filename,
                "format": "json",
                "row_count": len(df),
                "classifications": role_map,
                "storage_path": supabase_db.upload_bytes(
                    f"datasets/{dataset_id}/{req_filename}", raw_json, "application/json"
                ),
                "is_synthetic_sample": False,
            },
        )
    )
    dur = (time.perf_counter() - t0) * 1000.0
    state.log_activity("privacy", "Patient Details Entered", f"{req.filename} ({len(df)} record(s))", dur)

    return DatasetUploadResponse(
        dataset_id=dataset_id,
        filename=req.filename,
        format="json",
        row_count=len(df),
        columns=list(df.columns),
        preview=df.head(50).fillna("").to_dict(orient="records"),
        classifications=classifications,
        is_synthetic_sample=False,
    )


@router.post("/load-sample", response_model=DatasetUploadResponse)
def load_sample_dataset() -> DatasetUploadResponse:
    t0 = time.perf_counter()
    df = pd.DataFrame(SYNTHETIC_PATIENT_RECORDS)
    dataset_id = "sample-20"
    classifications = classify_columns(df)
    role_map = {c.column: c.role for c in classifications}

    state.datasets[dataset_id] = {
        "dataset_id": dataset_id,
        "filename": "synthetic_patients_20.csv",
        "format": "csv",
        "df": df,
        "classifications": role_map,
        "anonymised_df": None,
        "last_result": None,
        "is_synthetic_sample": True,
    }
    state.total_records_analysed += len(df)
    supabase_db.run_in_background(
        lambda: supabase_db.upsert_row(
            "meddata_datasets",
            {
                "dataset_id": dataset_id,
                "filename": "synthetic_patients_20.csv",
                "format": "csv",
                "row_count": len(df),
                "classifications": role_map,
                "is_synthetic_sample": True,
            },
        )
    )
    dur = (time.perf_counter() - t0) * 1000.0
    state.log_activity("privacy", "Synthetic Sample Loaded", "20 synthetic patient records loaded", dur)

    return DatasetUploadResponse(
        dataset_id=dataset_id,
        filename="synthetic_patients_20.csv (Synthetic Demo)",
        format="csv",
        row_count=len(df),
        columns=list(df.columns),
        preview=df.head(50).fillna("").to_dict(orient="records"),
        classifications=classifications,
        is_synthetic_sample=True,
    )


@router.post("/classify")
def update_classifications(req: ColumnRoleUpdateRequest) -> Dict[str, Any]:
    ds = _get_dataset_or_404(req.dataset_id)
    ds["classifications"].update(req.classifications)
    return {"dataset_id": req.dataset_id, "classifications": ds["classifications"]}


@router.post("/risk", response_model=PrivacyRiskResponse)
def assess_privacy_risk(req: PrivacyRiskRequest) -> PrivacyRiskResponse:
    t0 = time.perf_counter()
    ds = _get_dataset_or_404(req.dataset_id)
    df: pd.DataFrame = ds["df"]
    role_map = dict(req.classifications or ds["classifications"])
    if req.selected_columns:
        cols = [c for c in req.selected_columns if c in df.columns]
        if cols:
            df = df[cols]
    res = compute_privacy_risk(req.dataset_id, df, role_map)
    dur = (time.perf_counter() - t0) * 1000.0
    state.log_activity(
        "privacy",
        "Privacy Risk Assessed",
        f"{ds['filename']}: {res.unique_records_pct}% unique records ({res.reidentification_risk_level})",
        dur,
    )
    return res


@router.post("/anonymise", response_model=AnonymiseResponse)
def run_anonymisation(req: AnonymiseRequest) -> AnonymiseResponse:
    t0 = time.perf_counter()
    ds = _get_dataset_or_404(req.dataset_id)
    if req.classifications:
        ds["classifications"].update(req.classifications)

    resp, anon_df = anonymise_dataset(
        dataset_id=req.dataset_id,
        df=ds["df"],
        classifications=ds["classifications"],
        req=req,
        duration_start=t0,
    )
    ds["anonymised_df"] = anon_df
    ds["last_result"] = resp.model_dump()
    state.last_anonymisation = resp.model_dump()

    anon_csv = anon_df.to_csv(index=False).encode("utf-8")
    ds_filename = ds["filename"]
    ds_format = ds["format"]
    ds_row_count = len(ds["df"])
    ds_classes = dict(ds["classifications"])
    ds_result = resp.model_dump()
    ds_synthetic = ds.get("is_synthetic_sample", False)
    ds_id = req.dataset_id
    supabase_db.run_in_background(
        lambda: supabase_db.upsert_row(
            "meddata_datasets",
            {
                "dataset_id": ds_id,
                "filename": ds_filename,
                "format": ds_format,
                "row_count": ds_row_count,
                "classifications": ds_classes,
                "last_result": ds_result,
                "anonymised_storage_path": supabase_db.upload_bytes(
                    f"datasets/{ds_id}/anonymised.csv", anon_csv, "text/csv"
                ),
                "is_synthetic_sample": ds_synthetic,
            },
        )
    )

    state.log_activity(
        "privacy",
        "Dataset Anonymised",
        f"k={req.k_value} ({'verified' if resp.verification.k_satisfied else 'unmet'}), retained {resp.utility.records_retained}/{resp.original_risk.record_count}",
        resp.processing_duration_ms,
    )
    return resp


@router.get("/export/{dataset_id}/csv")
def export_anonymised_csv(dataset_id: str) -> Response:
    ds = _get_dataset_or_404(dataset_id)
    anon_df = ds.get("anonymised_df")
    if anon_df is None:
        raise HTTPException(status_code=400, detail="Run anonymisation before exporting CSV.")
    csv_bytes = anon_df.to_csv(index=False).encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="anonymised_{dataset_id}.csv"'},
    )


@router.get("/export/{dataset_id}/json")
def export_anonymised_json(dataset_id: str) -> Response:
    ds = _get_dataset_or_404(dataset_id)
    anon_df = ds.get("anonymised_df")
    if anon_df is None:
        raise HTTPException(status_code=400, detail="Run anonymisation before exporting JSON.")
    payload = json.dumps(anon_df.fillna("").to_dict(orient="records"), indent=2).encode("utf-8")
    return Response(
        content=payload,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="anonymised_{dataset_id}.json"'},
    )


@router.get("/export/{dataset_id}/report")
def export_privacy_report(dataset_id: str) -> Response:
    ds = _get_dataset_or_404(dataset_id)
    last_res = ds.get("last_result")
    if not last_res:
        raise HTTPException(status_code=400, detail="Run anonymisation before exporting report.")
    payload = json.dumps(last_res, indent=2).encode("utf-8")
    return Response(
        content=payload,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="privacy_report_{dataset_id}.json"'},
    )


@router.get("/export/{dataset_id}/comparison")
def export_comparison_csv(dataset_id: str) -> Response:
    ds = _get_dataset_or_404(dataset_id)
    last_res = ds.get("last_result")
    if not last_res:
        raise HTTPException(status_code=400, detail="Run anonymisation before exporting comparison.")
    orig = last_res["original_risk"]
    anon = last_res["anonymised_risk"]
    ver = last_res["verification"]
    util = last_res["utility"]
    rows = [
        {"metric": "Record Count", "original": orig["record_count"], "anonymised": anon["record_count"]},
        {"metric": "Unique QID Combinations", "original": orig["unique_qid_combinations"], "anonymised": anon["unique_qid_combinations"]},
        {"metric": "Unique Records (%)", "original": orig["unique_records_pct"], "anonymised": anon["unique_records_pct"]},
        {"metric": "Min Group Size", "original": orig["min_group_size"], "anonymised": anon["min_group_size"]},
        {"metric": "Re-identification Risk Score", "original": orig["reidentification_risk_score"], "anonymised": anon["reidentification_risk_score"]},
        {"metric": "Missing Values", "original": util["missing_values_original"], "anonymised": util["missing_values_anonymised"]},
        {"metric": "k-Anonymity Satisfied", "original": "N/A", "anonymised": ver["k_satisfied"]},
        {"metric": "l-Diversity Satisfied", "original": "N/A", "anonymised": ver["l_satisfied"]},
        {"metric": "t-Closeness Satisfied", "original": "N/A", "anonymised": ver["t_satisfied"]},
    ]
    buf = io.StringIO()
    pd.DataFrame(rows).to_csv(buf, index=False)
    return Response(
        content=buf.getvalue().encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="privacy_comparison_{dataset_id}.csv"'},
    )
