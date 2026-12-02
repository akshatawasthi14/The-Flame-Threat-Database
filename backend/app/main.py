from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError

from app.config import http_settings
from app.http import ApiProtection, database_error, invalid_request
from app.routes import admin, analyst, auth, health, investigator, leader, reports

def create_app() -> FastAPI:
    production, origins = http_settings()
    app = FastAPI(
        title="The Flame Threat Database", version="1.0.0",
        docs_url=None if production else "/docs",
        redoc_url=None if production else "/redoc",
        openapi_url=None if production else "/openapi.json",
    )
    app.add_exception_handler(RequestValidationError, invalid_request)
    app.add_exception_handler(SQLAlchemyError, database_error)
    app.add_middleware(ApiProtection, production=production)
    if origins:
        app.add_middleware(
            CORSMiddleware, allow_origins=origins,
            allow_methods=["GET", "POST", "PUT", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
            expose_headers=["Retry-After", "X-Request-ID"],
        )
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(reports.router)
    app.include_router(investigator.router)
    app.include_router(analyst.router)
    app.include_router(leader.router)
    app.include_router(admin.router)
    return app

app = create_app()
