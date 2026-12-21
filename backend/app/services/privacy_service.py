from __future__ import annotations

import io
import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from app.models.schemas import (
    AnonymiseRequest,
    AnonymiseResponse,
    ColumnClassificationItem,
    ColumnRole,
    DistributionItem,
    GroupSizeBucket,
    PrivacyRiskResponse,
    PrivacyVerificationResult,
    UtilityComparison,
)

DIRECT_KEYWORDS = {
    "name", "full_name", "first_name", "last_name", "patient_name",
    "address", "street", "phone", "telephone", "mobile", "telecom",
    "email", "e_mail", "ssn", "mrn", "patient_id", "id", "national_id",
}
QUASI_KEYWORDS = {
    "dob", "date_of_birth", "birthdate", "birth_date", "age", "gender",
    "sex", "zip", "zip_code", "zipcode", "postal", "postal_code", "city", "state",
}
SENSITIVE_KEYWORDS = {
    "diagnosis", "condition", "disease", "bmi", "blood_pressure", "glucose",
    "hba1c", "cholesterol", "medication", "treatment", "outcome", "icd",
    "smoking", "alcohol", "lab_result", "allergy",
}


def parse_tabular_bytes(filename: str, raw: bytes) -> Tuple[pd.DataFrame, str]:
    """Parse CSV, JSON, or FHIR-style JSON into a DataFrame."""
    lower = filename.lower()
    if lower.endswith(".csv"):
        last_err: Optional[Exception] = None
        for enc in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                df = pd.read_csv(io.BytesIO(raw), encoding=enc)
                return df, "csv"
            except Exception as exc:
                last_err = exc
        raise ValueError(f"Could not decode CSV file: {last_err}")

    if lower.endswith(".json"):
        decoded: Optional[str] = None
        for enc in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                decoded = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if decoded is None:
            raise ValueError("Could not decode JSON file.")
        payload = json.loads(decoded)
        # FHIR Bundle detection
        if isinstance(payload, dict) and payload.get("resourceType") == "Bundle" and isinstance(payload.get("entry"), list):
            rows = []
            for entry in payload["entry"]:
                res = entry.get("resource", entry) if isinstance(entry, dict) else {}
                rows.append(_flatten_fhir_resource(res))
            return pd.DataFrame(rows), "fhir_json"
        if isinstance(payload, dict) and payload.get("resourceType") in {"Patient", "Condition", "Observation"}:
            return pd.DataFrame([_flatten_fhir_resource(payload)]), "fhir_json"
        if isinstance(payload, dict) and isinstance(payload.get("records"), list):
            return pd.DataFrame(payload["records"]), "json"
        if isinstance(payload, list):
            return pd.DataFrame(payload), "json"
        if isinstance(payload, dict):
            return pd.DataFrame([payload]), "json"

    raise ValueError("Unsupported file format. Please upload a CSV, JSON, or FHIR JSON file.")


def _flatten_fhir_resource(res: Dict[str, Any]) -> Dict[str, Any]:
    row: Dict[str, Any] = {"resource_id": res.get("id", "")}
    # Name
    names = res.get("name")
    if isinstance(names, list) and names:
        n0 = names[0]
        given = " ".join(n0.get("given", [])) if isinstance(n0.get("given"), list) else ""
        family = n0.get("family", "")
        row["name"] = n0.get("text") or f"{given} {family}".strip()
    # BirthDate & Age
    if "birthDate" in res:
        row["date_of_birth"] = res["birthDate"]
        try:
            year = int(str(res["birthDate"])[:4])
            row["age"] = max(0, datetime.now().year - year)
        except Exception:
            pass
    if "gender" in res:
        row["gender"] = res["gender"]
    # Address / ZIP
    addrs = res.get("address")
    if isinstance(addrs, list) and addrs:
        a0 = addrs[0]
        lines = " ".join(a0.get("line", [])) if isinstance(a0.get("line"), list) else ""
        row["address"] = lines or a0.get("text", "")
        if "postalCode" in a0:
            row["zip_code"] = str(a0["postalCode"])
    # Telecom
    telecoms = res.get("telecom")
    if isinstance(telecoms, list):
        for t in telecoms:
            if t.get("system") == "phone" and "phone" not in row:
                row["phone"] = t.get("value", "")
            elif t.get("system") == "email" and "email" not in row:
                row["email"] = t.get("value", "")
    # Condition / diagnosis
    if "code" in res and isinstance(res["code"], dict):
        row["diagnosis"] = res["code"].get("text") or (
            res["code"].get("coding", [{}])[0].get("display", "")
        )
    if "condition" in res:
        row["condition"] = res["condition"]
    # Copy any simple scalar fields not yet captured
    for k, v in res.items():
        if k not in {"resourceType", "id", "name", "address", "telecom", "code", "birthDate", "gender"} and isinstance(
            v, (str, int, float, bool)
        ):
            row[k] = v
    return row


def classify_columns(df: pd.DataFrame) -> List[ColumnClassificationItem]:
    items: List[ColumnClassificationItem] = []
    for col in df.columns:
        norm = re.sub(r"[^a-z0-9]+", "_", col.strip().lower()).strip("_")
        role: ColumnRole = "other"
        conf = 0.65
        reason = "Defaulted to general attribute"

        if norm in DIRECT_KEYWORDS or any(k in norm for k in ("name", "email", "phone", "address", "ssn", "mrn", "patient_id")):
            role = "direct_identifier"
            conf = 0.96
            reason = "Matches direct identifier pattern"
        elif norm in QUASI_KEYWORDS or any(k in norm for k in ("birth", "dob", "age", "gender", "sex", "zip", "postal")):
            role = "quasi_identifier"
            conf = 0.92
            reason = "Matches quasi-identifier attribute"
        elif norm in SENSITIVE_KEYWORDS or any(k in norm for k in ("diag", "cond", "bmi", "disease", "med", "glucose", "bp")):
            role = "sensitive"
            conf = 0.90
            reason = "Matches clinical/sensitive health attribute"

        items.append(ColumnClassificationItem(column=col, role=role, confidence=conf, reason=reason))
    return items


def compute_privacy_risk(
    dataset_id: str,
    df: pd.DataFrame,
    classifications: Dict[str, ColumnRole],
) -> PrivacyRiskResponse:
    qids = [col for col, role in classifications.items() if role == "quasi_identifier" and col in df.columns]
    n = len(df)
    if n == 0 or not qids:
        return PrivacyRiskResponse(
            dataset_id=dataset_id,
            record_count=n,
            quasi_identifiers=qids,
            unique_qid_combinations=0,
            unique_records_count=0,
            unique_records_pct=0.0,
            min_group_size=n,
            max_group_size=n,
            avg_group_size=float(n),
            reidentification_risk_level="Low" if not qids else "Low",
            reidentification_risk_score=0.0,
            group_size_distribution=[],
        )

    qid_df = df[qids].fillna("<MISSING>").astype(str)
    group_sizes = qid_df.groupby(qids, dropna=False).size()
    unique_combos = int(len(group_sizes))
    unique_records = int((group_sizes == 1).sum())
    unique_pct = round((unique_records / n) * 100.0, 2)
    min_g = int(group_sizes.min())
    max_g = int(group_sizes.max())
    avg_g = round(float(group_sizes.mean()), 2)

    # Prosecutor/journalist-style composite risk indicator (0-100)
    # Higher unique_pct and smaller min_g increase risk
    risk_score = round(min(100.0, (unique_pct * 0.75) + (25.0 / max(1, min_g))), 1)
    if risk_score >= 70:
        level = "Critical"
    elif risk_score >= 45:
        level = "High"
    elif risk_score >= 20:
        level = "Medium"
    else:
        level = "Low"

    buckets = [
        GroupSizeBucket(bucket="1 (Unique)", count=int((group_sizes == 1).sum())),
        GroupSizeBucket(bucket="2–3", count=int(((group_sizes >= 2) & (group_sizes <= 3)).sum())),
        GroupSizeBucket(bucket="4–5", count=int(((group_sizes >= 4) & (group_sizes <= 5)).sum())),
        GroupSizeBucket(bucket="6+", count=int((group_sizes >= 6).sum())),
    ]

    return PrivacyRiskResponse(
        dataset_id=dataset_id,
        record_count=n,
        quasi_identifiers=qids,
        unique_qid_combinations=unique_combos,
        unique_records_count=unique_records,
        unique_records_pct=unique_pct,
        min_group_size=min_g,
        max_group_size=max_g,
        avg_group_size=avg_g,
        reidentification_risk_level=level,  # type: ignore[arg-type]
        reidentification_risk_score=risk_score,
        group_size_distribution=buckets,
    )


def _generalise_age_series(series: pd.Series, bin_size: int) -> pd.Series:
    def _bin(val: Any) -> str:
        try:
            num = float(val)
            if np.isnan(num):
                return "Unknown"
            low = int(num // bin_size) * bin_size
            high = low + bin_size - 1
            return f"{low}-{high}"
        except Exception:
            return str(val)

    return series.apply(_bin)


def _generalise_dob_series(series: pd.Series) -> pd.Series:
    def _year(val: Any) -> str:
        s = str(val).strip()
        m = re.search(r"(\d{4})", s)
        if m:
            y = int(m.group(1))
            decade = (y // 10) * 10
            return f"{decade}s"
        return "****"

    return series.apply(_year)


def _generalise_zip_series(series: pd.Series, prefix_len: int) -> pd.Series:
    def _zip(val: Any) -> str:
        s = re.sub(r"\s+", "", str(val).strip())
        if not s or s.lower() == "nan":
            return "*****"
        if len(s) <= prefix_len:
            return s + "*" * max(0, 5 - len(s))
        return s[:prefix_len] + "*" * (len(s) - prefix_len)

    return series.apply(_zip)


def anonymise_dataset(
    dataset_id: str,
    df: pd.DataFrame,
    classifications: Dict[str, ColumnRole],
    req: AnonymiseRequest,
    duration_start: float,
) -> Tuple[AnonymiseResponse, pd.DataFrame]:
    import time

    working = df.copy()
    if req.selected_columns:
        cols = [c for c in req.selected_columns if c in working.columns]
        if cols:
            working = working[cols]
            classifications = {c: classifications.get(c, "other") for c in cols}

    original_risk = compute_privacy_risk(dataset_id, working, classifications)

    # 1. Remove direct identifiers
    removed_cols = [c for c, role in classifications.items() if role == "direct_identifier" and c in working.columns]
    anon = working.drop(columns=removed_cols, errors="ignore").copy()
    remaining_class = {c: r for c, r in classifications.items() if c in anon.columns}

    # 2. Generalise quasi-identifiers
    generalised_cols: List[str] = []
    qids = [c for c, r in remaining_class.items() if r == "quasi_identifier"]

    def apply_generalisations(frame: pd.DataFrame, bin_size: int, zip_len: int) -> pd.DataFrame:
        out = frame.copy()
        for col in qids:
            norm = col.lower()
            if "age" in norm:
                out[col] = _generalise_age_series(out[col], bin_size)
                if col not in generalised_cols:
                    generalised_cols.append(col)
            elif "dob" in norm or "birth" in norm:
                out[col] = _generalise_dob_series(out[col])
                if col not in generalised_cols:
                    generalised_cols.append(col)
            elif "zip" in norm or "postal" in norm:
                out[col] = _generalise_zip_series(out[col], zip_len)
                if col not in generalised_cols:
                    generalised_cols.append(col)
        return out

    anon = apply_generalisations(anon, req.age_bin_size, req.zip_prefix_length)

    # Iteratively coarsen QIDs if equivalence classes are smaller than k
    if qids and len(anon) > 0:
        sizes = anon[qids].fillna("<MISSING>").astype(str).groupby(qids).transform("size")
        if int(sizes.min()) < req.k_value:
            base = working.drop(columns=removed_cols, errors="ignore")
            anon = apply_generalisations(base, min(25, req.age_bin_size * 2), max(1, req.zip_prefix_length - 2))
            sizes = anon[qids].fillna("<MISSING>").astype(str).groupby(qids).transform("size")
            if int(sizes.min()) < req.k_value:
                # If both DOB and age are QIDs, mask DOB since age bin already captures it, and widen age bin to 25
                anon = apply_generalisations(base, 25, 1)
                for col in qids:
                    if "dob" in col.lower() or "birth" in col.lower():
                        anon[col] = "****"

    # 3. Suppress records failing k-anonymity if enabled
    suppressed_count = 0
    if qids and len(anon) > 0 and req.suppress_outliers:
        sizes = anon[qids].fillna("<MISSING>").astype(str).groupby(qids).transform("size")
        mask = sizes >= req.k_value
        suppressed_count = int((~mask).sum())
        anon = anon.loc[mask].reset_index(drop=True)

    anonymised_risk = compute_privacy_risk(dataset_id, anon, remaining_class)

    # 4. Verify k-anonymity, l-diversity, t-closeness honestly
    notes: List[str] = []
    if len(anon) == 0:
        actual_min_k = 0
        k_satisfied = False
        notes.append("All records were suppressed under the selected k threshold; no records remain to satisfy k-anonymity.")
    elif not qids:
        actual_min_k = len(anon)
        k_satisfied = actual_min_k >= req.k_value
        notes.append("No quasi-identifiers selected; equivalence class size equals total retained records.")
    else:
        eq_sizes = anon[qids].fillna("<MISSING>").astype(str).groupby(qids).size()
        actual_min_k = int(eq_sizes.min())
        k_satisfied = actual_min_k >= req.k_value
        if k_satisfied:
            notes.append(f"Verified: every equivalence class has at least {actual_min_k} records (>= k={req.k_value}).")
        else:
            notes.append(f"Not satisfied: smallest equivalence class has {actual_min_k} records (< k={req.k_value}).")

    # Sensitive attribute selection for l-diversity & t-closeness
    sensitive_cols = [c for c, r in remaining_class.items() if r == "sensitive"]
    # Prefer categorical sensitive column like diagnosis/condition
    sens_col: Optional[str] = None
    for candidate in sensitive_cols:
        if any(k in candidate.lower() for k in ("diag", "cond", "disease")):
            sens_col = candidate
            break
    if sens_col is None and sensitive_cols:
        sens_col = sensitive_cols[0]

    l_satisfied: Optional[bool] = None
    actual_min_l: Optional[int] = None
    t_satisfied: Optional[bool] = None
    actual_max_t: Optional[float] = None

    if sens_col and len(anon) > 0 and qids:
        grouped = anon.groupby(qids, dropna=False)[sens_col]
        distinct_counts = grouped.nunique(dropna=True)
        actual_min_l = int(distinct_counts.min())
        l_satisfied = actual_min_l >= req.l_value
        if l_satisfied:
            notes.append(f"l-diversity verified on '{sens_col}': min distinct values = {actual_min_l} (>= l={req.l_value}).")
        else:
            notes.append(f"l-diversity NOT satisfied on '{sens_col}': min distinct values = {actual_min_l} (< l={req.l_value}).")

        # t-closeness via Total Variation Distance (categorical EMD with equal ground distance)
        global_dist = anon[sens_col].fillna("<MISSING>").astype(str).value_counts(normalize=True)
        max_tvd = 0.0
        for _, grp in anon.groupby(qids, dropna=False):
            grp_dist = grp[sens_col].fillna("<MISSING>").astype(str).value_counts(normalize=True)
            aligned = global_dist.index.union(grp_dist.index)
            p = grp_dist.reindex(aligned, fill_value=0.0)
            q = global_dist.reindex(aligned, fill_value=0.0)
            tvd = float(0.5 * np.abs(p - q).sum())
            if tvd > max_tvd:
                max_tvd = tvd
        actual_max_t = round(max_tvd, 4)
        t_satisfied = actual_max_t <= req.t_threshold
        if t_satisfied:
            notes.append(f"t-closeness verified on '{sens_col}': max distance = {actual_max_t} (<= {req.t_threshold}).")
        else:
            notes.append(f"t-closeness NOT satisfied on '{sens_col}': max distance = {actual_max_t} (> {req.t_threshold}).")
    elif not sens_col:
        notes.append("No sensitive column present to evaluate l-diversity or t-closeness.")

    verification = PrivacyVerificationResult(
        k_requested=req.k_value,
        k_satisfied=k_satisfied,
        actual_min_k=actual_min_k,
        l_requested=req.l_value,
        l_satisfied=l_satisfied,
        actual_min_l=actual_min_l,
        t_threshold=req.t_threshold,
        t_satisfied=t_satisfied,
        actual_max_t=actual_max_t,
        sensitive_column_checked=sens_col,
        notes=notes,
    )

    # 5. Utility Analysis
    orig_n = len(working)
    ret_n = len(anon)
    retention_pct = round((ret_n / orig_n) * 100.0, 2) if orig_n > 0 else 0.0

    age_dist = _compare_age_distribution(working, anon, req.age_bin_size)
    diag_dist = _compare_categorical_distribution(working, anon, sens_col) if sens_col else []

    mean_shift: Dict[str, float] = {}
    for col in anon.columns:
        if pd.api.types.is_numeric_dtype(working[col]) and pd.api.types.is_numeric_dtype(anon[col]):
            m_orig = float(working[col].mean()) if orig_n > 0 else 0.0
            m_anon = float(anon[col].mean()) if ret_n > 0 else 0.0
            mean_shift[col] = round(m_anon - m_orig, 3)

    utility = UtilityComparison(
        records_retained=ret_n,
        records_suppressed=suppressed_count,
        retention_pct=retention_pct,
        missing_values_original=int(working.isna().sum().sum()),
        missing_values_anonymised=int(anon.isna().sum().sum()),
        age_distribution=age_dist,
        diagnosis_distribution=diag_dist,
        mean_numeric_shift=mean_shift,
    )

    duration_ms = round((time.perf_counter() - duration_start) * 1000.0, 2)

    compliance_note = (
        "Informational Note (Not Legal Certification): Removing direct identifiers and generalising "
        "quasi-identifiers aligns with common HIPAA Safe Harbor / GDPR de-identification principles, "
        "but formal compliance requires organizational governance and legal review."
    )

    resp = AnonymiseResponse(
        dataset_id=dataset_id,
        original_risk=original_risk,
        anonymised_risk=anonymised_risk,
        verification=verification,
        utility=utility,
        preview_anonymised=anon.head(25).fillna("").to_dict(orient="records"),
        removed_columns=removed_cols,
        generalised_columns=generalised_cols,
        compliance_note=compliance_note,
        processing_duration_ms=duration_ms,
    )
    return resp, anon


def _compare_age_distribution(orig: pd.DataFrame, anon: pd.DataFrame, bin_size: int) -> List[DistributionItem]:
    age_col = next((c for c in orig.columns if "age" in c.lower()), None)
    if not age_col or age_col not in anon.columns:
        return []
    orig_binned = _generalise_age_series(orig[age_col], bin_size).value_counts(normalize=True) * 100.0
    anon_binned = anon[age_col].astype(str).value_counts(normalize=True) * 100.0
    labels = sorted(set(orig_binned.index).union(set(anon_binned.index)))
    return [
        DistributionItem(
            label=lbl,
            original=round(float(orig_binned.get(lbl, 0.0)), 1),
            anonymised=round(float(anon_binned.get(lbl, 0.0)), 1),
        )
        for lbl in labels
    ]


def _compare_categorical_distribution(orig: pd.DataFrame, anon: pd.DataFrame, col: str) -> List[DistributionItem]:
    if col not in orig.columns or col not in anon.columns:
        return []
    orig_dist = orig[col].fillna("Missing").astype(str).value_counts(normalize=True) * 100.0
    anon_dist = anon[col].fillna("Missing").astype(str).value_counts(normalize=True) * 100.0
    labels = list(orig_dist.index[:10])
    return [
        DistributionItem(
            label=lbl,
            original=round(float(orig_dist.get(lbl, 0.0)), 1),
            anonymised=round(float(anon_dist.get(lbl, 0.0)), 1),
        )
        for lbl in labels
    ]
