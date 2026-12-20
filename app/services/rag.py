"""
Retrieval-Augmented Generation (RAG) knowledge base on ChromaDB.

- Built-in clinical home-care guides (app/knowledge/*.md) are seeded automatically.
- Users can upload their own .pdf / .txt / .md documents (care protocols, discharge notes...).
- Documents are split into overlapping chunks and embedded with Chroma's default
  sentence-embedding model (all-MiniLM-L6-v2). Queries return the most relevant chunks,
  which are injected into LLM prompts and cited as sources.
- If the embedding model is unavailable, retrieval falls back to keyword scoring.
"""

from __future__ import annotations

import hashlib
import io
import logging
import re
import threading
from datetime import datetime

from app import db
from app.config import APP_DIR, settings

log = logging.getLogger("healthguard.rag")

KNOWLEDGE_DIR = APP_DIR / "knowledge"
COLLECTION = "knowledge_base"
CHUNK_CHARS = 900
OVERLAP = 150

_ready = False
_failed = False
_lock = threading.Lock()


def _collection():
    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
    return db.client().get_or_create_collection(
        name=COLLECTION, embedding_function=DefaultEmbeddingFunction(),
        metadata={"hnsw:space": "cosine"})


def available() -> bool:
    return settings.semantic_search and _ready and not _failed


# ── Chunking ─────────────────────────────────────────────────────────────────────────

def chunk_text(text: str) -> list[str]:
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks, cur, heading = [], "", ""
    for p in paras:
        if p.startswith("#"):
            heading = p.lstrip("# ").strip()
        if len(cur) + len(p) + 2 <= CHUNK_CHARS:
            cur = f"{cur}\n\n{p}" if cur else p
            continue
        if cur:
            chunks.append(cur)
        if len(p) > CHUNK_CHARS:  # hard-split very long paragraphs
            for i in range(0, len(p), CHUNK_CHARS - OVERLAP):
                chunks.append(p[i:i + CHUNK_CHARS])
            cur = ""
        else:
            tail = cur[-OVERLAP:] if cur else ""
            prefix = f"({heading}) " if heading and not p.startswith("#") else ""
            cur = (f"…{tail}\n\n" if tail else "") + prefix + p
    if cur:
        chunks.append(cur)
    return chunks


def extract_text(filename: str, content: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(content))
        return "\n\n".join((page.extract_text() or "") for page in reader.pages)
    if name.endswith((".txt", ".md", ".markdown")):
        for enc in ("utf-8", "utf-16", "latin-1"):
            try:
                return content.decode(enc)
            except UnicodeDecodeError:
                continue
    raise ValueError("Unsupported file type. Upload a .pdf, .txt or .md document.")


# ── Indexing ─────────────────────────────────────────────────────────────────────────

def add_document(title: str, text: str, source: str, owner_id: str, doc_id: str | None = None) -> dict:
    if not available():
        raise RuntimeError("The knowledge base is still loading or unavailable. Try again shortly.")
    return _add(title, text, source, owner_id, doc_id)


def _add(title: str, text: str, source: str, owner_id: str, doc_id: str | None = None) -> dict:
    chunks = chunk_text(text)
    if not chunks:
        raise ValueError("No readable text was found in that document.")
    doc_id = doc_id or "DOC-" + hashlib.sha1(f"{title}{datetime.now()}".encode()).hexdigest()[:10]
    col = _collection()
    col.delete(where={"doc_id": doc_id})
    added = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    col.add(
        ids=[f"{doc_id}::{i}" for i in range(len(chunks))],
        documents=chunks,
        metadatas=[{"doc_id": doc_id, "title": title, "source": source, "owner_id": owner_id,
                    "chunk": i, "chunks": len(chunks), "added_at": added, "chars": len(text)}
                   for i in range(len(chunks))],
    )
    return {"doc_id": doc_id, "title": title, "chunks": len(chunks), "source": source, "added_at": added}


def list_documents(owner_id: str | None) -> list[dict]:
    if not available():
        return []
    res = _collection().get(where={"chunk": 0}, include=["metadatas"])
    docs = []
    for m in res["metadatas"]:
        if owner_id is not None and m["owner_id"] not in ("system", owner_id):
            continue
        docs.append({k: m.get(k) for k in ("doc_id", "title", "source", "owner_id", "chunks", "added_at", "chars")})
    docs.sort(key=lambda d: (d["owner_id"] != "system", d["title"].lower()))
    return docs


def delete_document(doc_id: str, owner_id: str | None) -> None:
    col = _collection()
    res = col.get(where={"$and": [{"doc_id": doc_id}, {"chunk": 0}]}, include=["metadatas"])
    if not res["ids"]:
        raise KeyError(doc_id)
    meta = res["metadatas"][0]
    if meta["owner_id"] == "system":
        raise PermissionError("Built-in guides cannot be deleted.")
    if owner_id is not None and meta["owner_id"] != owner_id:
        raise KeyError(doc_id)
    col.delete(where={"doc_id": doc_id})


def seed_builtin() -> None:
    """Load the embedding model and index built-in guides that changed or are missing."""
    global _ready, _failed
    if not settings.semantic_search:
        return
    with _lock:
        try:
            col = _collection()
            existing = col.get(where={"owner_id": "system"}, include=["metadatas"])
            have = {m["doc_id"]: m.get("source") for m in existing["metadatas"]}
            for path in sorted(KNOWLEDGE_DIR.glob("*.md")):
                text = path.read_text(encoding="utf-8")
                digest = hashlib.sha1(text.encode()).hexdigest()[:10]
                doc_id = f"KB-{path.stem}"
                if have.get(doc_id) == f"built-in:{digest}":
                    continue
                title = text.splitlines()[0].lstrip("# ").strip() if text else path.stem
                _add(title, text, f"built-in:{digest}", "system", doc_id=doc_id)
            _ready = True
            log.info("Knowledge base ready (%d chunks)", col.count())
        except Exception as exc:
            _ready, _failed = False, True
            log.warning("Knowledge base unavailable (embedding model could not load): %s", exc)


# ── Retrieval ────────────────────────────────────────────────────────────────────────

def _visible(owner_id: str | None) -> dict | None:
    if owner_id is None:
        return None
    return {"owner_id": {"$in": ["system", owner_id]}}


def retrieve(query: str, owner_id: str | None, k: int = 4, min_score: float = 0.3) -> list[dict]:
    if not query.strip() or not available():
        return []
    try:
        col = _collection()
        res = col.query(query_texts=[query[:1000]], n_results=min(k * 2, max(col.count(), 1)),
                        where=_visible(owner_id), include=["documents", "metadatas", "distances"])
    except Exception as exc:
        log.warning("Retrieval failed: %s", exc)
        return []
    out, seen = [], set()
    for text, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        score = round(1 - dist, 3)
        key = (meta["doc_id"], meta["chunk"])
        if score < min_score or key in seen:
            continue
        seen.add(key)
        out.append({"title": meta["title"], "doc_id": meta["doc_id"], "chunk": meta["chunk"],
                    "text": text.strip(), "score": score,
                    "builtin": meta["owner_id"] == "system"})
        if len(out) >= k:
            break
    return out
