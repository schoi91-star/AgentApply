"""FastAPI entry point."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.config import get_settings
from app.logging_setup import configure_logging
from app.rate_limit import limiter
from app.routes import export as export_routes
from app.routes import jd as jd_routes
from app.routes import match as match_routes
from app.routes import resume as resume_routes
from app.routes import rewrite as rewrite_routes

configure_logging()
log = logging.getLogger("agentapply")

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info(
        "AgentApply API starting (CORS origins: %s)", settings.cors_origins_list
    )
    yield
    log.info("AgentApply API shutting down")


app = FastAPI(title="AgentApply API", version="0.1.0", lifespan=lifespan)

# slowapi: shared Limiter + exception handler + middleware
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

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


app.include_router(resume_routes.router, prefix="/api/resume", tags=["resume"])
app.include_router(jd_routes.router, prefix="/api/jd", tags=["jd"])
app.include_router(match_routes.router, prefix="/api/match", tags=["match"])
app.include_router(rewrite_routes.router, prefix="/api/rewrite", tags=["rewrite"])
app.include_router(export_routes.router, prefix="/api/export", tags=["export"])
