from __future__ import annotations

import hashlib
import io
import os
import random
import uuid
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

from app.config import PLATFORM_DISCLAIMER, settings
from app.models.schemas import (
    AIReadinessReport,
    ChecklistItem,
    ImageManifestItem,
    LabelUpdateRequest,
    SplitRequest,
    SplitSummary,
    StandardiseRequest,
)

ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp"}


def compute_dhash(img: Image.Image, hash_size: int = 8) -> str:
    """Compute 64-bit difference hash (dHash) for near-duplicate detection."""
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    arr = np.asarray(gray, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    bits = diff.flatten()
    val = 0
    for b in bits:
        val = (val << 1) | int(bool(b))
    return f"{val:016x}"


def hamming_distance_hex(h1: str, h2: str) -> int:
    return (int(h1, 16) ^ int(h2, 16)).bit_count()


def infer_label_from_path(rel_path: str) -> str:
    parts = Path(rel_path).parts
    if len(parts) >= 2 and parts[-2] not in {"", ".", "__MACOSX"}:
        return parts[-2]
    stem = Path(rel_path).stem
    for prefix in ("chest_xray", "Chest_Radiograph", "brain_mri", "Brain_MRI", "skin_lesion", "Skin_Lesion"):
        if prefix.lower() in stem.lower():
            return prefix
    return "Unlabelled"


def ingest_image_bytes(
    filename: str,
    raw: bytes,
    explicit_label: Optional[str] = None,
) -> Dict[str, Any]:
    image_id = str(uuid.uuid4())[:8]
    img_dir = settings.temp_dir / "integration_images"
    img_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(filename).name
    storage_path = img_dir / f"{image_id}_{safe_name}"
    storage_path.write_bytes(raw)

    sha = hashlib.sha256(raw).hexdigest()
    label = explicit_label or infer_label_from_path(filename)

    try:
        with Image.open(io.BytesIO(raw)) as im:
            im.verify()
        with Image.open(io.BytesIO(raw)) as im2:
            width, height = im2.size
            fmt = im2.format or Path(filename).suffix.lstrip(".").upper()
            mode = im2.mode
            phash = compute_dhash(im2)
        return {
            "image_id": image_id,
            "filename": safe_name,
            "storage_ref": str(storage_path),
            "label": label,
            "snomed_code": "",
            "icd_o_code": "",
            "width": width,
            "height": height,
            "format": fmt,
            "color_mode": mode,
            "file_size_bytes": len(raw),
            "is_corrupted": False,
            "error": None,
            "sha256": sha,
            "phash": phash,
            "duplicate_group_id": None,
            "standardised": False,
            "standardised_size": None,
            "preview_url": f"/api/integration/image/{image_id}",
        }
    except Exception as exc:
        return {
            "image_id": image_id,
            "filename": safe_name,
            "storage_ref": str(storage_path),
            "label": label,
            "snomed_code": "",
            "icd_o_code": "",
            "width": 0,
            "height": 0,
            "format": Path(filename).suffix.lstrip(".").upper() or "UNKNOWN",
            "color_mode": "UNKNOWN",
            "file_size_bytes": len(raw),
            "is_corrupted": True,
            "error": f"Corrupted or unreadable image: {exc}",
            "sha256": sha,
            "phash": None,
            "duplicate_group_id": None,
            "standardised": False,
            "standardised_size": None,
            "preview_url": "",
        }


def ingest_zip_bytes(raw_zip: bytes) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            if "__MACOSX" in info.filename:
                continue
            ext = Path(info.filename).suffix.lower()
            if ext not in ALLOWED_IMAGE_EXTS:
                continue
            data = zf.read(info.filename)
            records.append(ingest_image_bytes(info.filename, data))
    return records


def detect_duplicates(images: Dict[str, Dict[str, Any]], hamming_threshold: int = 6) -> Tuple[int, int]:
    """
    Assign duplicate_group_id to exact (SHA-256) and near-duplicate (dHash <= threshold) images.
    Returns (exact_duplicate_count, near_duplicate_count).
    """
    for rec in images.values():
        rec["duplicate_group_id"] = None

    valid = [r for r in images.values() if not r["is_corrupted"] and r.get("phash")]
    n = len(valid)
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri

    exact_pairs = 0
    near_pairs = 0
    sha_seen: Dict[str, int] = {}
    for i, rec in enumerate(valid):
        sha = rec["sha256"]
        if sha in sha_seen:
            union(sha_seen[sha], i)
            exact_pairs += 1
        else:
            sha_seen[sha] = i

    for i in range(n):
        for j in range(i + 1, n):
            if find(i) == find(j):
                continue
            if hamming_distance_hex(valid[i]["phash"], valid[j]["phash"]) <= hamming_threshold:
                union(i, j)
                near_pairs += 1

    groups: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    for i, rec in enumerate(valid):
        groups[find(i)].append(rec)

    grp_idx = 1
    for members in groups.values():
        if len(members) > 1:
            gid = f"DUP-{grp_idx:03d}"
            grp_idx += 1
            for m in members:
                m["duplicate_group_id"] = gid

    return exact_pairs, near_pairs


def standardise_images(images: Dict[str, Dict[str, Any]], req: StandardiseRequest) -> int:
    count = 0
    std_dir = settings.temp_dir / "integration_standardised"
    std_dir.mkdir(parents=True, exist_ok=True)
    ext = "png" if req.target_format == "PNG" else "jpg"

    for rec in images.values():
        if rec["is_corrupted"]:
            continue
        src_path = Path(rec["storage_ref"])
        if not src_path.exists():
            continue
        with Image.open(src_path) as im:
            out = im.convert("RGB") if req.convert_to_rgb else im.copy()
            out = out.resize((req.target_width, req.target_height), Image.Resampling.LANCZOS)
            dest = std_dir / f"{rec['image_id']}_std.{ext}"
            out.save(dest, format=req.target_format)

        rec["width"] = req.target_width
        rec["height"] = req.target_height
        rec["format"] = req.target_format
        rec["color_mode"] = "RGB" if req.convert_to_rgb else rec["color_mode"]
        rec["file_size_bytes"] = dest.stat().st_size
        rec["standardised"] = True
        rec["standardised_size"] = f"{req.target_width}x{req.target_height}"
        rec["storage_ref"] = str(dest)
        count += 1
    return count


def update_labels(images: Dict[str, Dict[str, Any]], req: LabelUpdateRequest) -> int:
    mapping = {m.original_label: m for m in req.mappings}
    updated = 0
    for rec in images.values():
        cur = rec.get("label", "Unlabelled")
        if cur in mapping:
            m = mapping[cur]
            rec["label"] = m.new_label.strip() or cur
            rec["snomed_code"] = m.snomed_code.strip()
            rec["icd_o_code"] = m.icd_o_code.strip()
            updated += 1
    return updated


def split_dataset_leakage_free(images: Dict[str, Dict[str, Any]], req: SplitRequest) -> SplitSummary:
    total_ratio = req.train_ratio + req.val_ratio + req.test_ratio
    tr = req.train_ratio / total_ratio
    va = req.val_ratio / total_ratio

    valid = [r for r in images.values() if not r["is_corrupted"]]
    groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in valid:
        key = r["duplicate_group_id"] or f"SINGLE-{r['image_id']}"
        groups[key].append(r)

    group_keys = list(groups.keys())
    rng = random.Random(req.seed)
    rng.shuffle(group_keys)

    total_valid = len(valid)
    target_train = round(total_valid * tr)
    target_val = round(total_valid * va)

    splits: Dict[str, List[str]] = {"train": [], "val": [], "test": []}
    dup_groups_per_split: Dict[str, set] = {"train": set(), "val": set(), "test": set()}

    for gk in group_keys:
        members = groups[gk]
        if len(splits["train"]) < target_train or (len(splits["train"]) == 0 and total_valid > 0):
            target = "train"
        elif len(splits["val"]) < target_val:
            target = "val"
        else:
            target = "test"

        for m in members:
            splits[target].append(m["image_id"])
            if m.get("duplicate_group_id"):
                dup_groups_per_split[target].add(m["duplicate_group_id"])

    # Verify zero overlap of duplicate groups across splits
    overlap_tv = dup_groups_per_split["train"] & dup_groups_per_split["val"]
    overlap_tt = dup_groups_per_split["train"] & dup_groups_per_split["test"]
    overlap_vt = dup_groups_per_split["val"] & dup_groups_per_split["test"]
    leakage = bool(overlap_tv or overlap_tt or overlap_vt)

    dup_group_count = len({r["duplicate_group_id"] for r in valid if r.get("duplicate_group_id")})
    leakage_details = (
        "Verified: 0 duplicate groups overlap across train/val/test splits."
        if not leakage
        else f"Leakage detected in groups: {overlap_tv | overlap_tt | overlap_vt}"
    )

    return SplitSummary(
        train_count=len(splits["train"]),
        val_count=len(splits["val"]),
        test_count=len(splits["test"]),
        total_valid=total_valid,
        duplicate_groups_count=dup_group_count,
        leakage_detected=leakage,
        leakage_details=leakage_details,
        split_assignments=splits,
    )


def build_readiness_report(
    images: Dict[str, Dict[str, Any]],
    exact_dups: int,
    near_dups: int,
    split_summary: Optional[SplitSummary],
) -> AIReadinessReport:
    all_imgs = list(images.values())
    total = len(all_imgs)
    valid = [r for r in all_imgs if not r["is_corrupted"]]
    corrupted = total - len(valid)
    valid_pct = round((len(valid) / total) * 100.0, 1) if total > 0 else 0.0

    dup_images = sum(1 for r in valid if r.get("duplicate_group_id") is not None)
    missing_labels = sum(1 for r in valid if not r.get("label") or r["label"] == "Unlabelled")

    class_dist: Dict[str, int] = defaultdict(int)
    for r in valid:
        class_dist[r.get("label", "Unlabelled")] += 1

    counts = [v for k, v in class_dist.items() if k != "Unlabelled"]
    imbalance_ratio: Optional[float] = None
    if len(counts) >= 2 and min(counts) > 0:
        imbalance_ratio = round(max(counts) / min(counts), 2)

    std_count = sum(1 for r in valid if r.get("standardised"))
    std_complete = len(valid) > 0 and std_count == len(valid)
    label_complete = len(valid) > 0 and missing_labels == 0
    leakage_verified = split_summary is not None and not split_summary.leakage_detected

    checklist = [
        ChecklistItem(
            name="Image Integrity & Validation",
            passed=total > 0 and corrupted == 0,
            detail=f"{len(valid)}/{total} valid images ({corrupted} corrupted).",
        ),
        ChecklistItem(
            name="Duplicate & Near-Duplicate Audit",
            passed=total > 0,
            detail=f"Detected {exact_dups} exact and {near_dups} near-duplicate pairs ({dup_images} grouped images).",
        ),
        ChecklistItem(
            name="Dimension & RGB Standardisation",
            passed=std_complete,
            detail=f"{std_count}/{len(valid)} valid images standardised.",
        ),
        ChecklistItem(
            name="Class Label Completeness",
            passed=label_complete,
            detail=f"{missing_labels} unlabelled images remaining.",
        ),
        ChecklistItem(
            name="Leakage-Free Dataset Split",
            passed=leakage_verified,
            detail=split_summary.leakage_details if split_summary else "Split not yet generated.",
        ),
    ]

    passed_count = sum(1 for c in checklist if c.passed)
    score = round((passed_count / len(checklist)) * 100.0, 1) if total > 0 else 0.0

    return AIReadinessReport(
        total_images=total,
        valid_images=len(valid),
        corrupted_images=corrupted,
        valid_image_pct=valid_pct,
        exact_duplicates=exact_dups,
        near_duplicates=near_dups,
        total_duplicate_images=dup_images,
        missing_labels_count=missing_labels,
        class_distribution=dict(class_dist),
        class_imbalance_ratio=imbalance_ratio,
        standardisation_complete=std_complete,
        standardised_count=std_count,
        label_mapping_complete=label_complete,
        leakage_verified=leakage_verified,
        readiness_score=score,
        checklist=checklist,
        split_summary=split_summary,
        disclaimer=PLATFORM_DISCLAIMER,
    )
