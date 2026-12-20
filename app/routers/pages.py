"""HTML page routes. Pages render a shell; data is loaded through the JSON API."""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.config import SIGNUP_ROLES, settings
from app.security import _load_user, page_user, scope_of
from app.services import repo
from app.templating import templates

router = APIRouter(include_in_schema=False)

NAV = [
    ("dashboard", "Dashboard", "/", "layout-dashboard"),
    ("patients", "Patients", "/patients", "users"),
    ("monitoring", "Monitoring", "/monitoring", "activity"),
    ("care-plans", "Care Plans", "/care-plans", "clipboard"),
    ("analytics", "Analytics", "/analytics", "bar-chart"),
    ("assistant", "AI Assistant", "/assistant", "sparkles"),
]


def _render(request: Request, template: str, user: dict, active: str, title: str, **ctx) -> HTMLResponse:
    return templates.TemplateResponse(request, template, {
        "user": user, "active": active, "title": title, "nav": NAV,
        "ai_enabled": settings.ai_enabled, **ctx,
    })


@router.get("/login", response_class=HTMLResponse)
@router.get("/signup", response_class=HTMLResponse)
def auth_page(request: Request):
    if _load_user(request):
        return RedirectResponse("/", status_code=303)
    mode = "signup" if request.url.path == "/signup" else "login"
    return templates.TemplateResponse(request, "auth.html", {"mode": mode, "roles": SIGNUP_ROLES})


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, user: dict = Depends(page_user)):
    return _render(request, "dashboard.html", user, "dashboard", "Dashboard")


@router.get("/patients", response_class=HTMLResponse)
def patients(request: Request, user: dict = Depends(page_user)):
    return _render(request, "patients.html", user, "patients", "Patients")


@router.get("/patients/{patient_id}", response_class=HTMLResponse)
def patient_detail(patient_id: str, request: Request, user: dict = Depends(page_user)):
    patient = repo.get_patient(scope_of(user), patient_id)
    return _render(request, "patient_detail.html", user, "patients", patient["full_name"], patient=patient)


@router.get("/monitoring", response_class=HTMLResponse)
def monitoring(request: Request, user: dict = Depends(page_user)):
    return _render(request, "monitoring.html", user, "monitoring", "Remote Monitoring")


@router.get("/care-plans", response_class=HTMLResponse)
def care_plans(request: Request, user: dict = Depends(page_user)):
    return _render(request, "care_plans.html", user, "care-plans", "Care Plans")


@router.get("/analytics", response_class=HTMLResponse)
def analytics(request: Request, user: dict = Depends(page_user)):
    return _render(request, "analytics.html", user, "analytics", "Analytics")


@router.get("/assistant", response_class=HTMLResponse)
def assistant(request: Request, user: dict = Depends(page_user)):
    return _render(request, "assistant.html", user, "assistant", "AI Assistant")


@router.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, user: dict = Depends(page_user)):
    return _render(request, "settings.html", user, "settings", "Settings",
                   model=settings.groq_model)


@router.get("/admin", response_class=HTMLResponse)
def admin(request: Request, user: dict = Depends(page_user)):
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Administrator access required.")
    return _render(request, "admin.html", user, "admin", "Admin")
