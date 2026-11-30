from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.middleware import CSRFMiddleware, RateLimitMiddleware, SecurityHeadersMiddleware
from app.routers import (
    academics,
    admin_users,
    analytics,
    attendance,
    auth,
    engagement,
    examinations,
    files,
    finance,
    homework,
    parents,
    students,
    teachers,
    timetable,
)

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    docs_url="/api/docs" if settings.DEBUG else None,
    redoc_url="/api/redoc" if settings.DEBUG else None,
    openapi_url="/api/openapi.json" if settings.DEBUG else None,
)

# Security middlewares (order matters: outer CORS -> SecurityHeaders -> RateLimit -> CSRF)
app.add_middleware(CSRFMiddleware)
app.add_middleware(RateLimitMiddleware, max_requests_per_minute=settings.RATE_LIMIT_REQUESTS_PER_MINUTE)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "X-Requested-With"],
)

API_PREFIX = "/api/v1"
for r in (
    auth.router,
    admin_users.router,
    academics.router,
    students.router,
    teachers.router,
    parents.router,
    attendance.router,
    timetable.router,
    examinations.router,
    homework.router,
    finance.router,
    engagement.router,
    analytics.router,
    files.router,
):
    app.include_router(r, prefix=API_PREFIX)


@app.get(f"{API_PREFIX}/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
    }
