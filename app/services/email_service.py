import logging
import re
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from fastapi_mail import ConnectionConfig, FastMail, MessageSchema, MessageType

from app.config import Settings
from app.schemas.email import (
    BulkEmailRequest,
    EmailResponse,
    PlainEmailRequest,
    TemplateEmailRequest,
)

logger = logging.getLogger(__name__)

_VALID_TEMPLATE_PATTERN = re.compile(r"^[A-Za-z0-9_-]+(\.html)?$")


def build_mail_config(settings: Settings) -> ConnectionConfig:
    """Create a fastapi-mail ConnectionConfig from application settings."""
    return ConnectionConfig(
        MAIL_USERNAME=settings.MAIL_USERNAME,
        MAIL_PASSWORD=settings.MAIL_PASSWORD,
        MAIL_FROM=settings.MAIL_FROM,
        MAIL_FROM_NAME=settings.MAIL_FROM_NAME,
        MAIL_PORT=settings.MAIL_PORT,
        MAIL_SERVER=settings.MAIL_SERVER,
        MAIL_STARTTLS=settings.MAIL_STARTTLS,
        MAIL_SSL_TLS=settings.MAIL_SSL_TLS,
        USE_CREDENTIALS=settings.USE_CREDENTIALS,
        VALIDATE_CERTS=settings.VALIDATE_CERTS,
        SUPPRESS_SEND=1 if settings.SUPPRESS_SEND else 0,
        TEMPLATE_FOLDER=settings.TEMPLATE_FOLDER,
    )


def resolve_template_filename(template_name: str, template_folder: Path) -> str:
    """Validate template name, prevent path traversal, and verify the file exists."""
    cleaned = template_name.strip()
    if not cleaned or not _VALID_TEMPLATE_PATTERN.match(cleaned):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Invalid template name. Use only letters, numbers, underscores, "
                "hyphens, and an optional '.html' suffix."
            ),
        )

    filename = cleaned if cleaned.endswith(".html") else f"{cleaned}.html"
    template_path = (template_folder / filename).resolve()

    if template_path.parent != template_folder.resolve() or not template_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Email template '{filename}' was not found.",
        )

    return filename


async def validate_attachment(
    attachment: UploadFile | None, max_size_mb: int
) -> UploadFile | None:
    """Verify uploaded attachment is non-empty and within the configured size limit."""
    if attachment is None or not attachment.filename:
        return None

    content = await attachment.read()
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded attachment file cannot be empty.",
        )

    max_bytes = max_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Attachment exceeds maximum allowed size of {max_size_mb} MB.",
        )

    await attachment.seek(0)
    return attachment


class EmailService:
    """Service layer wrapping fastapi-mail and Jinja2 template email operations."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.fastmail = FastMail(build_mail_config(settings))

    async def _dispatch(
        self, message: MessageSchema, template_name: str | None = None
    ) -> None:
        """Send a MessageSchema via FastMail and translate SMTP failures to HTTP 502."""
        try:
            await self.fastmail.send_message(message, template_name=template_name)
        except Exception as exc:
            logger.exception("SMTP dispatch failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to deliver email via SMTP server: {exc}",
            ) from exc

    async def send_plain_email(
        self,
        payload: PlainEmailRequest,
        attachment: UploadFile | None = None,
    ) -> EmailResponse:
        """Send a plain-text email with an optional file attachment."""
        validated_file = await validate_attachment(
            attachment, self.settings.MAX_ATTACHMENT_SIZE_MB
        )
        attachments = [validated_file] if validated_file is not None else []

        message = MessageSchema(
            subject=payload.subject,
            recipients=payload.recipients,
            body=payload.body,
            attachments=attachments,
            subtype=MessageType.plain,
        )
        await self._dispatch(message)

        return EmailResponse(
            status="sent",
            recipients=payload.recipients,
            subject=payload.subject,
            attachment_filename=validated_file.filename if validated_file else None,
            message="Plain email sent successfully.",
        )

    async def send_template_email(
        self, payload: TemplateEmailRequest
    ) -> EmailResponse:
        """Render a Jinja2 HTML template and send it to the requested recipients."""
        filename = resolve_template_filename(
            payload.template_name, self.settings.TEMPLATE_FOLDER
        )
        message = MessageSchema(
            subject=payload.subject,
            recipients=payload.recipients,
            template_body=payload.context,
            subtype=MessageType.html,
        )
        await self._dispatch(message, template_name=filename)

        return EmailResponse(
            status="sent",
            recipients=payload.recipients,
            subject=payload.subject,
            template_used=filename,
            message=f"HTML email sent successfully using template '{filename}'.",
        )

    def validate_bulk_template(self, payload: BulkEmailRequest) -> str | None:
        """Validate bulk template synchronously before scheduling a background task."""
        if payload.template_name and payload.template_name.strip():
            return resolve_template_filename(
                payload.template_name, self.settings.TEMPLATE_FOLDER
            )
        return None

    async def send_bulk_emails(
        self, payload: BulkEmailRequest, resolved_template: str | None
    ) -> None:
        """Background task that sends personalized emails to each recipient in the list."""
        for recipient in payload.recipients:
            try:
                if resolved_template is not None:
                    merged_context = {
                        **payload.context,
                        "name": recipient.name,
                        **recipient.context,
                    }
                    message = MessageSchema(
                        subject=payload.subject,
                        recipients=[recipient.email],
                        template_body=merged_context,
                        subtype=MessageType.html,
                    )
                    await self.fastmail.send_message(
                        message, template_name=resolved_template
                    )
                else:
                    personalized_body = f"Hello {recipient.name},\n\n{payload.body}"
                    message = MessageSchema(
                        subject=payload.subject,
                        recipients=[recipient.email],
                        body=personalized_body,
                        subtype=MessageType.plain,
                    )
                    await self.fastmail.send_message(message)
            except Exception as exc:
                logger.error(
                    "Failed to send bulk email to %s: %s", recipient.email, exc
                )
