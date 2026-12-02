from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.schemas.email import (
    BulkEmailRequest,
    BulkEmailResponse,
    EmailResponse,
    PlainEmailRequest,
    TemplateEmailRequest,
)
from app.services.email_service import EmailService

router = APIRouter(prefix="/email", tags=["Email"])


def get_email_service(settings: Settings = Depends(get_settings)) -> EmailService:
    """Dependency provider for EmailService."""
    return EmailService(settings=settings)


@router.post(
    "/send",
    response_model=EmailResponse,
    status_code=status.HTTP_200_OK,
    summary="Send a plain email with an optional attachment",
)
async def send_plain_email(
    recipients: str = Form(
        ...,
        description="Comma-separated recipient email addresses (e.g. user1@example.com,user2@example.com).",
        examples=["mingyeak@example.com"],
    ),
    subject: str = Form(
        ...,
        description="Email subject line.",
        examples=["Project Report"],
    ),
    body: str = Form(
        ...,
        description="Plain-text email body.",
        examples=["Hello! Please find the attached file."],
    ),
    attachment: UploadFile | None = File(
        default=None,
        description="Optional file attachment.",
    ),
    service: EmailService = Depends(get_email_service),
) -> EmailResponse:
    """Send a plain-text email with an optional file attachment using multipart/form-data."""
    parsed_recipients = [item.strip() for item in recipients.split(",") if item.strip()]
    try:
        payload = PlainEmailRequest(
            recipients=parsed_recipients,
            subject=subject,
            body=body,
        )
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc

    return await service.send_plain_email(payload=payload, attachment=attachment)


@router.post(
    "/send-template",
    response_model=EmailResponse,
    status_code=status.HTTP_200_OK,
    summary="Send an HTML email rendered from a Jinja2 template",
)
async def send_template_email(
    payload: TemplateEmailRequest,
    service: EmailService = Depends(get_email_service),
) -> EmailResponse:
    """Render a Jinja2 HTML email template with context variables and send it."""
    return await service.send_template_email(payload=payload)


@router.post(
    "/bulk",
    response_model=BulkEmailResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue bulk emails to multiple recipients using BackgroundTasks",
)
async def send_bulk_emails(
    payload: BulkEmailRequest,
    background_tasks: BackgroundTasks,
    service: EmailService = Depends(get_email_service),
) -> BulkEmailResponse:
    """Validate recipients/template and queue bulk email delivery in the background."""
    resolved_template = service.validate_bulk_template(payload)
    background_tasks.add_task(service.send_bulk_emails, payload, resolved_template)

    return BulkEmailResponse(
        status="queued",
        total_recipients=len(payload.recipients),
        recipients=[item.email for item in payload.recipients],
        subject=payload.subject,
        template_used=resolved_template,
        message=f"Queued {len(payload.recipients)} email(s) for background delivery.",
    )
