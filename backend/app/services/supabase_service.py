from __future__ import annotations

import logging
import threading
from typing import Any, Callable, Dict, Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class SupabasePersistenceService:
    """
    Lightweight Supabase PostgreSQL (PostgREST) and Storage client.
    Gracefully becomes a no-op when SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY is unset.
    Supports background execution so slow/unreachable Supabase never blocks API responses.
    """

    def run_in_background(self, fn: Callable[[], Any]) -> None:
        if not self.is_configured:
            return
        threading.Thread(target=fn, daemon=True).start()

    @property
    def is_configured(self) -> bool:
        return bool(settings.supabase_url.strip() and settings.supabase_service_role_key.strip())

    def _headers(self, content_type: str = "application/json") -> Dict[str, str]:
        key = settings.supabase_service_role_key.strip()
        return {
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": content_type,
            "Prefer": "resolution=merge-duplicates,return=minimal",
        }

    def _rest_url(self, table: str) -> str:
        base = settings.supabase_url.rstrip("/")
        return f"{base}/rest/v1/{table}"

    def _storage_url(self, object_path: str) -> str:
        base = settings.supabase_url.rstrip("/")
        bucket = settings.supabase_storage_bucket.strip() or "meddata360-files"
        clean_path = object_path.lstrip("/")
        return f"{base}/storage/v1/object/{bucket}/{clean_path}"

    def upsert_row(self, table: str, payload: Dict[str, Any]) -> bool:
        if not self.is_configured:
            return False
        try:
            resp = httpx.post(
                self._rest_url(table),
                headers=self._headers(),
                json=payload,
                timeout=5.0,
            )
            return resp.status_code in (200, 201, 204)
        except Exception as exc:
            logger.warning("Supabase upsert failed on %s: %s", table, exc)
            return False

    def upload_bytes(self, object_path: str, data: bytes, content_type: str = "application/octet-stream") -> Optional[str]:
        if not self.is_configured:
            return None
        try:
            key = settings.supabase_service_role_key.strip()
            headers = {
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": content_type,
                "x-upsert": "true",
            }
            resp = httpx.post(
                self._storage_url(object_path),
                headers=headers,
                content=data,
                timeout=15.0,
            )
            if resp.status_code in (200, 201):
                return f"{settings.supabase_storage_bucket}/{object_path.lstrip('/')}"
        except Exception as exc:
            logger.warning("Supabase storage upload failed for %s: %s", object_path, exc)
        return None


supabase_db = SupabasePersistenceService()
