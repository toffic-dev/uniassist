"""UniAssist API (FastAPI). Run locally with:  uvicorn app.main:app --reload"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from . import db as dbmod
from .config import get_settings
from .limiter import limiter
from .routers import admin, public
from .services.retention import purge_old_data
from .state import build_state

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(state=None) -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        dbmod.init_db()
        app.state.uniassist = state or build_state(settings)
        with dbmod.SessionLocal() as db:
            purge_old_data(db, settings.chat_retention_days, settings.enquiry_retention_days)
            app.state.uniassist.retriever.rebuild(db)
        yield

    app = FastAPI(title="UniAssist API", version="1.0.0", lifespan=lifespan,
                  description="AI virtual assistant for KNUST admissions and student support services.")
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=False,
                       allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Authorization",
                                                                                         "Content-Type"])
    app.include_router(public.router)
    app.include_router(admin.router)
    return app


app = create_app()
