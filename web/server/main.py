"""Job Suite Web — FastAPI app serving the vanilla frontend + JSON API on :8502.

Run:  make web   (or: venv/bin/uvicorn web.server.main:app --port 8502 --reload --reload-dir web)
"""
from . import deps  # noqa: F401  (must be first: wires sys.path for suite imports)

import importlib
import logging

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .deps import STATIC_DIR

log = logging.getLogger("web")
app = FastAPI(title="Job Suite Web", version="0.1.0", docs_url="/api/docs", redoc_url=None)

# One router module per page. A module that fails to import only disables its own API
# (logged loudly) instead of taking the whole server down.
ROUTE_MODULES = ("jobs", "analytics", "config", "scraper", "cv", "import_")
for name in ROUTE_MODULES:
    try:
        mod = importlib.import_module(f"{__package__}.routes.{name}")
        app.include_router(mod.router)
    except Exception as exc:  # noqa: BLE001
        log.error("route module %r failed to load: %s", name, exc, exc_info=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/healthz")
def healthz():
    # app.routes wraps included routers (no .path on FastAPI >= 0.141); the OpenAPI schema is flat.
    paths = app.openapi().get("paths", {})
    return {"ok": True, "routes": sorted(p for p in paths if p.startswith("/api"))}


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-store"})
