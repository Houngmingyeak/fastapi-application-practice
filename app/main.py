from fastapi import FastAPI

from app.config import get_settings
from app.routers.email import router as email_router

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "RESTful Email Service built with FastAPI, fastapi-mail, and Jinja2 HTML templates. "
        "Supports plain emails with attachments, HTML template rendering, and background bulk delivery."
    ),
)

app.include_router(email_router)


@app.get("/health", tags=["Health"], summary="Service health check")
async def health_check() -> dict[str, str]:
    """Return basic application health and SMTP target metadata."""
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "smtp_server": f"{settings.MAIL_SERVER}:{settings.MAIL_PORT}",
    }
