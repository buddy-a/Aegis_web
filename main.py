import logging
import os
from collections.abc import Mapping

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from pathlib import Path

from .prodcheck import enforce_in_production, is_production
from .routers import (
    admin, analytics, auth, cyber, documents, earth, exports, globe, graph, health,
    intel, news, notifications, vault,
)

log = logging.getLogger("aegis")

WEB_DIR = Path(__file__).resolve().parent / "web"
# Strict policy for the web page only. Swagger's docs need their own scripts, so they are left out.
WEB_CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
           "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


def create_app(env: Mapping[str, str]) -> FastAPI:
    """Build the API from settings. In production the docs are off and errors stay generic."""
    enforce_in_production(env)
    prod = is_production(env)
    app = FastAPI(
        title="PROJECT AEGIS API",
        version="1.7.0",
        docs_url=None if prod else "/docs",
        redoc_url=None if prod else "/redoc",
        openapi_url=None if prod else "/openapi.json",
    )

    # Browsers are blocked by default. Only origins in CORS_ORIGINS (comma-separated) may call the API.
    # The phone app is native, so it does not need CORS.
    origins = [o.strip() for o in env.get("CORS_ORIGINS", "").split(",")
               if o.strip() and o.strip() != "*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/web"):
            response.headers["Content-Security-Policy"] = WEB_CSP
        if request.url.path.startswith("/api/"):
            # Vault downloads and account data must not be cached by proxies or browsers.
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Exception)
    async def unhandled_error(request: Request, exc: Exception):
        # Full detail goes to the server log only. Clients get a generic message, nothing about internals.
        log.exception("unhandled error on %s", request.url.path)
        return JSONResponse(status_code=500, content={"detail": "internal error"})

    app.mount("/web", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse(url="/web/")

    for router in (health, auth, admin, intel, globe, documents, cyber, vault, graph,
                   earth, analytics, news, notifications, exports):
        app.include_router(router.router)
    return app


# Schema is managed by Alembic. Run: alembic upgrade head
app = create_app(os.environ)
