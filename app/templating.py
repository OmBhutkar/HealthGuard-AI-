import json

from fastapi.templating import Jinja2Templates
from markupsafe import Markup

from app.config import APP_DIR, settings

templates = Jinja2Templates(directory=str(APP_DIR / "templates"))

ICONS: dict[str, str] = json.loads((APP_DIR / "static" / "icons.json").read_text(encoding="utf-8"))


def icon(name: str, size: int = 18, cls: str = "") -> Markup:
    body = ICONS.get(name, ICONS["info"])
    return Markup(
        f'<svg class="icon {cls}" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">{body}</svg>'
    )


def _asset_version() -> str:
    """Changes whenever a static file changes, so browsers never run stale JS/CSS."""
    static = APP_DIR / "static"
    latest = max((f.stat().st_mtime for f in static.rglob("*") if f.is_file()), default=0)
    return f"{settings.version}-{int(latest)}"


templates.env.globals.update(
    app_name=settings.app_name,
    version=settings.version,
    asset_v=_asset_version(),
    icon=icon,
    icons_json=Markup(json.dumps(ICONS)),
    emergency_number=settings.emergency_number,
)
