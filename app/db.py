"""
ChromaDB-backed data store.

Every entity (users, patients, health logs, interventions, care plans) lives in its own
persistent Chroma collection. Record fields are stored as Chroma metadata, which makes them
filterable with `where` clauses. Records use a small deterministic placeholder vector, so the
core store never depends on an embedding model being available.

Semantic search is handled by a separate, best-effort collection (`patient_index`) that embeds
a text profile of each patient with Chroma's default embedding model (all-MiniLM-L6-v2).
If that model cannot be loaded, search transparently falls back to keyword matching.
"""

from __future__ import annotations

import hashlib
import logging
import re
import threading
from typing import Any, Iterable

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import settings

log = logging.getLogger("healthguard.db")

# ── Schemas: field -> python type. Order defines column order in exports. ──────────────
SCHEMAS: dict[str, dict[str, type]] = {
    "users": {
        "user_id": str, "username": str, "email": str, "password_hash": str,
        "full_name": str, "role": str, "created_at": str, "last_login": str,
    },
    "patients": {
        "patient_id": str, "caregiver_id": str, "full_name": str, "age": int,
        "gender": str, "contact": str, "address": str, "conditions": str,
        "medications": str, "emergency_contact": str, "registered_at": str,
    },
    "health_logs": {
        "log_id": str, "patient_id": str, "caregiver_id": str, "timestamp": str,
        "heart_rate": float, "blood_pressure_sys": float, "blood_pressure_dia": float,
        "temperature": float, "oxygen_saturation": float, "glucose_level": float,
        "weight": float, "pain_level": float, "notes": str,
        "risk_score": float, "risk_label": str,
    },
    "interventions": {
        "intervention_id": str, "patient_id": str, "caregiver_id": str,
        "timestamp": str, "trigger": str, "recommendation": str, "status": str,
    },
    "care_plans": {
        "plan_id": str, "patient_id": str, "caregiver_id": str, "created_at": str,
        "risk_label": str, "risk_score": float,
        "diagnosis": str, "goals": str, "medications": str, "diet": str,
        "exercise": str, "monitoring": str, "follow_up": str, "ai_notes": str,
    },
}

ID_FIELD = {
    "users": "user_id", "patients": "patient_id", "health_logs": "log_id",
    "interventions": "intervention_id", "care_plans": "plan_id",
}
ID_FORMAT = {  # prefix, zero-pad width
    "users": ("U", 4), "patients": ("P", 4), "health_logs": ("L", 5),
    "interventions": ("I", 5), "care_plans": ("CP", 4),
}

_EMBED_DIM = 8
_lock = threading.RLock()
_client: chromadb.api.ClientAPI | None = None


def client() -> chromadb.api.ClientAPI:
    global _client
    if _client is None:
        settings.chroma_dir.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(
            path=str(settings.chroma_dir),
            settings=ChromaSettings(anonymized_telemetry=False, allow_reset=False),
        )
    return _client


def _collection(name: str):
    return client().get_or_create_collection(name=name, metadata={"hnsw:space": "l2"})


def _placeholder_vector(record_id: str) -> list[float]:
    """Deterministic, well-spread vector derived from the id (keeps the HNSW index healthy)."""
    digest = hashlib.sha256(record_id.encode()).digest()
    return [b / 255.0 for b in digest[:_EMBED_DIM]]


# ── (de)serialisation ────────────────────────────────────────────────────────────────

def _clean(value: Any, typ: type) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and value != value:  # NaN
        return None
    try:
        if typ is str:
            s = str(value).strip()
            return None if s.lower() in ("", "nan", "none", "nat") else s
        if typ is int:
            return int(float(value))
        if typ is float:
            return float(value)
    except (TypeError, ValueError):
        return None
    return value


def _to_metadata(name: str, record: dict) -> dict:
    meta = {}
    for key, typ in SCHEMAS[name].items():
        v = _clean(record.get(key), typ)
        if v is not None:
            meta[key] = v
    return meta


def _from_metadata(name: str, meta: dict | None) -> dict:
    meta = meta or {}
    out = {}
    for key, typ in SCHEMAS[name].items():
        v = meta.get(key)
        if v is None:
            out[key] = "" if typ is str else None
        else:
            out[key] = v
    return out


# ── Generic CRUD ─────────────────────────────────────────────────────────────────────

def next_id(name: str) -> str:
    prefix, width = ID_FORMAT[name]
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    ids = _collection(name).get(include=[])["ids"]
    max_n = 0
    for i in ids:
        m = pattern.match(i)
        if m:
            max_n = max(max_n, int(m.group(1)))
    existing = set(ids)
    n = max_n + 1
    while f"{prefix}{n:0{width}d}" in existing:
        n += 1
    return f"{prefix}{n:0{width}d}"


def insert(name: str, record: dict) -> dict:
    with _lock:
        id_key = ID_FIELD[name]
        if not record.get(id_key):
            record = {**record, id_key: next_id(name)}
        return upsert(name, record)


def upsert(name: str, record: dict) -> dict:
    return upsert_many(name, [record])[0]


def upsert_many(name: str, records: list[dict], batch_size: int = 500) -> list[dict]:
    id_key = ID_FIELD[name]
    with _lock:
        col = _collection(name)
        cleaned = []
        for r in records:
            meta = _to_metadata(name, r)
            if not meta.get(id_key):
                raise ValueError(f"{name}: record without {id_key}")
            cleaned.append(meta)
        for start in range(0, len(cleaned), batch_size):
            chunk = cleaned[start:start + batch_size]
            ids = [m[id_key] for m in chunk]
            col.upsert(
                ids=ids,
                metadatas=chunk,
                embeddings=[_placeholder_vector(i) for i in ids],
                documents=[_document_for(name, m) for m in chunk],
            )
    result = [_from_metadata(name, m) for m in cleaned]
    if name == "patients":
        index_patients(result)
    return result


def _document_for(name: str, meta: dict) -> str:
    if name == "patients":
        return patient_profile_text(meta)
    return " ".join(str(meta.get(k, "")) for k in list(SCHEMAS[name])[:4])


def get(name: str, record_id: str) -> dict | None:
    res = _collection(name).get(ids=[record_id], include=["metadatas"])
    if not res["ids"]:
        return None
    return _from_metadata(name, res["metadatas"][0])


def _where(filters: dict[str, Any] | None) -> dict | None:
    if not filters:
        return None
    clauses = []
    for k, v in filters.items():
        if v is None:
            continue
        if isinstance(v, (list, tuple, set)):
            clauses.append({k: {"$in": list(v)}})
        else:
            clauses.append({k: v})
    if not clauses:
        return None
    return clauses[0] if len(clauses) == 1 else {"$and": clauses}


def find(name: str, **filters) -> list[dict]:
    """Return all records matching equality filters (None values are ignored)."""
    where = _where(filters)
    res = _collection(name).get(where=where, include=["metadatas"])
    return [_from_metadata(name, m) for m in res["metadatas"]]


def count(name: str, **filters) -> int:
    where = _where(filters)
    if where is None:
        return _collection(name).count()
    return len(_collection(name).get(where=where, include=[])["ids"])


def delete(name: str, ids: Iterable[str] | None = None, **filters) -> None:
    with _lock:
        col = _collection(name)
        ids = list(ids or [])
        if ids:
            col.delete(ids=ids)
        where = _where(filters)
        if where:
            col.delete(where=where)
        if name == "patients" and ids:
            unindex_patients(ids)


# ── Semantic patient index ───────────────────────────────────────────────────────────

_semantic_ready = False
_semantic_failed = False
_semantic_lock = threading.Lock()


def patient_profile_text(p: dict) -> str:
    parts = [
        p.get("full_name", ""),
        f"{p.get('age', '')} year old {p.get('gender', '')}".strip(),
        f"conditions: {p.get('conditions', '')}" if p.get("conditions") else "",
        f"medications: {p.get('medications', '')}" if p.get("medications") else "",
        f"lives in {p.get('address', '')}" if p.get("address") else "",
    ]
    return ". ".join(x for x in parts if x)


def _index_collection():
    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
    return client().get_or_create_collection(
        name="patient_index",
        embedding_function=DefaultEmbeddingFunction(),
        metadata={"hnsw:space": "cosine"},
    )


def semantic_available() -> bool:
    return settings.semantic_search and _semantic_ready and not _semantic_failed


def index_patients(patients: list[dict]) -> None:
    if not settings.semantic_search or _semantic_failed or not _semantic_ready or not patients:
        return
    try:
        col = _index_collection()
        col.upsert(
            ids=[p["patient_id"] for p in patients],
            documents=[patient_profile_text(p) for p in patients],
            metadatas=[{"caregiver_id": p.get("caregiver_id") or ""} for p in patients],
        )
    except Exception as exc:  # pragma: no cover - best effort
        log.warning("Semantic index update failed: %s", exc)


def unindex_patients(ids: list[str]) -> None:
    if not semantic_available():
        return
    try:
        _index_collection().delete(ids=ids)
    except Exception as exc:  # pragma: no cover
        log.warning("Semantic index delete failed: %s", exc)


def build_semantic_index() -> None:
    """Load the embedding model and (re)index any patients missing from the index.
    Runs in a background thread at startup."""
    global _semantic_ready, _semantic_failed
    if not settings.semantic_search:
        return
    with _semantic_lock:
        try:
            col = _index_collection()
            all_patients = find("patients")
            indexed = set(col.get(include=[])["ids"])
            missing = [p for p in all_patients if p["patient_id"] not in indexed]
            stale = indexed - {p["patient_id"] for p in all_patients}
            if stale:
                col.delete(ids=list(stale))
            for start in range(0, len(missing), 200):
                chunk = missing[start:start + 200]
                col.upsert(
                    ids=[p["patient_id"] for p in chunk],
                    documents=[patient_profile_text(p) for p in chunk],
                    metadatas=[{"caregiver_id": p.get("caregiver_id") or ""} for p in chunk],
                )
            _semantic_ready = True
            log.info("Semantic patient index ready (%d patients, %d newly embedded)",
                     len(all_patients), len(missing))
        except Exception as exc:
            _semantic_failed = True
            log.warning("Semantic search disabled (embedding model unavailable): %s", exc)


def semantic_search_patients(query: str, caregiver_id: str | None, limit: int = 25) -> list[tuple[str, float]]:
    """Returns [(patient_id, similarity 0..1)] best-first. Empty list if unavailable."""
    if not semantic_available() or not query.strip():
        return []
    try:
        col = _index_collection()
        total = col.count()
        if total == 0:
            return []
        res = col.query(
            query_texts=[query],
            n_results=min(limit, total),
            where={"caregiver_id": caregiver_id} if caregiver_id else None,
            include=["distances"],
        )
        ids = res["ids"][0]
        dists = res["distances"][0]
        return [(i, max(0.0, 1.0 - d)) for i, d in zip(ids, dists)]
    except Exception as exc:
        log.warning("Semantic search failed: %s", exc)
        return []
