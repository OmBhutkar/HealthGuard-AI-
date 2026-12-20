"""
HealthGuard AI — FastAPI application entry point.

Run:  python run.py        (or)  uvicorn app.main:app --reload
"""

from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app import db
from app.config import APP_DIR, settings
from app.routers import api_ai, api_auth, api_data, api_patients, pages
from app.security import LoginRequired
from app.services import data_io, rag
from app.services.ai import AIUnavailable
from app.templating import templates

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
logging.getLogger("chromadb").setLevel(logging.WARNING)
log = logging.getLogger("healthguard")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.client()
    migrated = data_io.migrate_legacy_excel()
    if migrated:
        log.info("Legacy Excel data imported: %s", migrated)
    def _warm_ai_indexes():
        rag.seed_builtin()          # loads the embedding model + indexes the clinical guides
        db.build_semantic_index()   # semantic patient search

    threading.Thread(target=_warm_ai_indexes, name="ai-indexes", daemon=True).start()
    if not settings.ai_enabled:
        log.warning("GROQ_API_KEY is not set — AI features will be unavailable.")
    yield


app = FastAPI(title=settings.app_name, version=settings.version, lifespan=lifespan,
              docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")

app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(SessionMiddleware, secret_key=settings.secret_key, session_cookie="hg_session",
                   max_age=settings.session_max_age, same_site="lax", https_only=False)

app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")

app.include_router(pages.router)
app.include_router(api_auth.router)
app.include_router(api_patients.router)
app.include_router(api_data.router)
app.include_router(api_ai.router)


# ── Error handling ───────────────────────────────────────────────────────────────────

def _wants_json(request: Request) -> bool:
    return request.url.path.startswith("/api/")


@app.exception_handler(LoginRequired)
async def _login_required(request: Request, _: LoginRequired):
    nxt = request.url.path
    target = "/login" if nxt in ("/", "") else f"/login?next={quote(nxt)}"
    return RedirectResponse(target, status_code=303)


@app.exception_handler(AIUnavailable)
async def _ai_unavailable(_: Request, exc: AIUnavailable):
    return JSONResponse({"detail": str(exc)}, status_code=503)


@app.exception_handler(RequestValidationError)
async def _validation(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    msg = "Please check the highlighted fields."
    fields = {}
    for e in errors:
        loc = [str(x) for x in e.get("loc", []) if x not in ("body", "query", "path")]
        if loc:
            fields[loc[-1]] = e.get("msg", "Invalid value").replace("Value error, ", "")
    if len(fields) == 1:
        (k, v), = fields.items()
        msg = f"{k.replace('_', ' ').capitalize()}: {v}"
    return JSONResponse({"detail": msg, "fields": fields}, status_code=422)


@app.exception_handler(HTTPException)
async def _http_error(request: Request, exc: HTTPException):
    if _wants_json(request):
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)
    return templates.TemplateResponse(request, "error.html", {
        "status": exc.status_code,
        "message": exc.detail if isinstance(exc.detail, str) else "Something went wrong.",
    }, status_code=exc.status_code)


@app.exception_handler(404)
async def _not_found(request: Request, exc):
    if _wants_json(request):
        return JSONResponse({"detail": "Not found."}, status_code=404)
    return templates.TemplateResponse(request, "error.html",
                                      {"status": 404, "message": "We couldn't find that page."}, status_code=404)


@app.get("/api/health", include_in_schema=False)
def health():
    return {"status": "ok", "version": settings.version, "ai": settings.ai_enabled,
            "semantic_search": db.semantic_available(), "knowledge_base": rag.available()}
