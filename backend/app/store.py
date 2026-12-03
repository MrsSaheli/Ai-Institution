"""Persistence. Supabase (PostgREST over HTTPS) when SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY are set,
otherwise an in-memory store so the demo and the tests run with no setup.

Writes are best-effort: a database hiccup is logged and never breaks a live conversation.
"""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from typing import Any

import httpx

from app.config import settings

log = logging.getLogger("adamas.store")


def _jsonable(row: dict[str, Any]) -> dict[str, Any]:
    return json.loads(json.dumps(row, default=str))


class MemoryStore:
    kind = "memory"

    def __init__(self) -> None:
        self.tables: dict[str, list[dict[str, Any]]] = {}
        self.lock = threading.Lock()

    def insert(self, table: str, row: dict[str, Any]) -> dict[str, Any]:
        row = _jsonable({"id": row.get("id") or uuid.uuid4().hex, "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **row})
        with self.lock:
            self.tables.setdefault(table, []).append(row)
        return row

    def upsert(self, table: str, row: dict[str, Any], key: str = "id") -> dict[str, Any]:
        row = _jsonable(row)
        with self.lock:
            rows = self.tables.setdefault(table, [])
            for i, r in enumerate(rows):
                if r.get(key) == row.get(key):
                    rows[i] = {**r, **row}
                    return rows[i]
            row.setdefault("created_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
            rows.append(row)
            return row

    def select(self, table: str, where: dict[str, Any] | None = None, limit: int = 500, order: str | None = "created_at.desc") -> list[dict[str, Any]]:
        with self.lock:
            rows = list(self.tables.get(table, []))
        if where:
            rows = [r for r in rows if all(r.get(k) == v for k, v in where.items())]
        if order:
            col, _, direction = order.partition(".")
            rows.sort(key=lambda r: str(r.get(col) or ""), reverse=direction == "desc")
        return rows[:limit]

    def count(self, table: str, where: dict[str, Any] | None = None) -> int:
        return len(self.select(table, where, limit=10**9, order=None))


class SupabaseStore(MemoryStore):
    kind = "supabase"

    def __init__(self, url: str, key: str) -> None:
        super().__init__()
        self.base = url.rstrip("/") + "/rest/v1"
        self.client = httpx.Client(timeout=6.0, headers={
            "apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"})

    def _ok(self, r: httpx.Response) -> Any:
        if r.status_code >= 300:
            raise RuntimeError(f"Supabase {r.status_code}: {r.text[:300]}")
        return r.json() if r.content else None

    def insert(self, table: str, row: dict[str, Any]) -> dict[str, Any]:
        row = _jsonable(row)
        try:
            out = self._ok(self.client.post(f"{self.base}/{table}", json=row, headers={"Prefer": "return=representation"}))
            return out[0] if out else row
        except Exception as e:  # noqa: BLE001
            log.warning("insert %s failed: %s", table, e)
            return super().insert(table, row)

    def upsert(self, table: str, row: dict[str, Any], key: str = "id") -> dict[str, Any]:
        row = _jsonable(row)
        try:
            out = self._ok(self.client.post(f"{self.base}/{table}?on_conflict={key}", json=row,
                                            headers={"Prefer": "resolution=merge-duplicates,return=representation"}))
            return out[0] if out else row
        except Exception as e:  # noqa: BLE001
            log.warning("upsert %s failed: %s", table, e)
            return super().upsert(table, row, key)

    def select(self, table: str, where: dict[str, Any] | None = None, limit: int = 500, order: str | None = "created_at.desc") -> list[dict[str, Any]]:
        params: dict[str, Any] = {"select": "*", "limit": limit}
        if order:
            params["order"] = order
        for k, v in (where or {}).items():
            params[k] = f"eq.{v}"
        try:
            return self._ok(self.client.get(f"{self.base}/{table}", params=params)) or []
        except Exception as e:  # noqa: BLE001
            log.warning("select %s failed: %s", table, e)
            return super().select(table, where, limit, order)

    def count(self, table: str, where: dict[str, Any] | None = None) -> int:
        params: dict[str, Any] = {"select": "id"}
        for k, v in (where or {}).items():
            params[k] = f"eq.{v}"
        try:
            r = self.client.head(f"{self.base}/{table}", params=params, headers={"Prefer": "count=exact"})
            return int(r.headers.get("content-range", "*/0").split("/")[-1])
        except Exception:  # noqa: BLE001
            return super().count(table, where)


def make_store() -> MemoryStore:
    if settings.supabase_url and settings.supabase_key:
        log.info("Using Supabase store")
        return SupabaseStore(settings.supabase_url, settings.supabase_key)
    log.info("Using in-memory store (set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY to persist)")
    return MemoryStore()


store = make_store()
