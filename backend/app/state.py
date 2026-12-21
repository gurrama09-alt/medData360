from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.models.schemas import ActivityItem
from app.services.supabase_service import supabase_db


class PlatformState:
    """Thread-safe in-memory state for MedData360 processing sessions."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        # Module 1: Privacy datasets
        self.datasets: Dict[str, Dict[str, Any]] = {}
        self.last_anonymisation: Optional[Dict[str, Any]] = None

        # Module 2: Clinical analyses & uploaded cases & analyzed images
        self.clinical_analyses: Dict[str, Dict[str, Any]] = {}
        self.custom_cases: List[Dict[str, Any]] = []
        self.clinical_images: Dict[str, Dict[str, Any]] = {}

        # Module 3: Image integration inventory & splits
        self.integration_images: Dict[str, Dict[str, Any]] = {}
        self.last_split: Optional[Dict[str, Any]] = None
        self.last_readiness: Optional[Dict[str, Any]] = None

        # Activity log & metrics
        self.activities: List[ActivityItem] = []
        self.total_entities_extracted: int = 0
        self.total_records_analysed: int = 0

    def log_activity(
        self,
        module: str,
        action: str,
        detail: str,
        duration_ms: float = 0.0,
    ) -> ActivityItem:
        item = ActivityItem(
            id=str(uuid.uuid4())[:8],
            module=module,  # type: ignore[arg-type]
            action=action,
            detail=detail,
            timestamp=datetime.now(timezone.utc).isoformat(),
            duration_ms=round(duration_ms, 2),
        )
        with self._lock:
            self.activities.insert(0, item)
            self.activities = self.activities[:50]
        supabase_db.run_in_background(
            lambda: supabase_db.upsert_row(
                "meddata_activities",
                {
                    "id": item.id,
                    "module": item.module,
                    "action": item.action,
                    "detail": item.detail,
                    "duration_ms": item.duration_ms,
                    "created_at": item.timestamp,
                },
            )
        )
        return item

    def get_dashboard_stats(self) -> Dict[str, Any]:
        with self._lock:
            datasets_count = len(self.datasets)
            records_analysed = self.total_records_analysed
            risk_reduction = 0.0
            if self.last_anonymisation:
                orig_score = self.last_anonymisation.get("original_risk", {}).get("reidentification_risk_score", 0.0)
                anon_score = self.last_anonymisation.get("anonymised_risk", {}).get("reidentification_risk_score", 0.0)
                if orig_score > 0:
                    risk_reduction = round(max(0.0, ((orig_score - anon_score) / orig_score) * 100.0), 1)

            images_count = len(self.integration_images) + len(self.clinical_images)
            dup_count = sum(
                1 for img in self.integration_images.values() if img.get("duplicate_group_id") is not None
            )
            readiness_score = 0.0
            if self.last_readiness:
                readiness_score = float(self.last_readiness.get("readiness_score", 0.0))

            return {
                "total_datasets_processed": datasets_count,
                "total_records_analysed": records_analysed,
                "privacy_risk_reduction_pct": risk_reduction,
                "medical_entities_extracted": self.total_entities_extracted,
                "images_processed": images_count,
                "duplicate_images_detected": dup_count,
                "ai_readiness_score": readiness_score,
                "recent_activities": list(self.activities[:15]),
            }


state = PlatformState()
