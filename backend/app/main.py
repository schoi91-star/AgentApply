"""FastAPI entry point."""
from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.logging_setup import configure_logging

configure_logging()
log = logging.getLogger("agentapply")

settings = get_settings()

app = FastAPI(title="AgentApply API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "anthropic_configured": settings.has_anthropic,
        "supabase_configured": settings.has_supabase,
    }


# Stage 2+: route modules are mounted here as they land.
try:
    from app.routes import resume as resume_routes  # noqa: F401

    app.include_router(resume_routes.router, prefix="/api/resume", tags=["resume"])
except ImportError:
    log.info("resume routes not mounted yet (expected until Stage 2)")

try:
    from app.routes import jd as jd_routes  # noqa: F401

    app.include_router(jd_routes.router, prefix="/api/jd", tags=["jd"])
except ImportError:
    log.info("jd routes not mounted yet (expected until Stage 3)")

try:
    from app.routes import match as match_routes  # noqa: F401

    app.include_router(match_routes.router, prefix="/api/match", tags=["match"])
except ImportError:
    log.info("match routes not mounted yet (expected until Stage 4)")

try:
    from app.routes import rewrite as rewrite_routes  # noqa: F401

    app.include_router(rewrite_routes.router, prefix="/api/rewrite", tags=["rewrite"])
except ImportError:
    log.info("rewrite routes not mounted yet (expected until Stage 5)")

try:
    from app.routes import export as export_routes  # noqa: F401

    app.include_router(export_routes.router, prefix="/api/export", tags=["export"])
except ImportError:
    log.info("export routes not mounted yet (expected until Stage 6)")


@app.on_event("startup")
def _on_startup() -> None:
    log.info(
        "AgentApply API starting (CORS origins: %s)", settings.cors_origins_list
    )
