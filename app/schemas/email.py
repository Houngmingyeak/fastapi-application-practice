from typing import Any

from pydantic import BaseModel, EmailStr, Field, model_validator


class PlainEmailRequest(BaseModel):
    """Validated payload for sending a plain-text email (with optional attachment)."""

    recipients: list[EmailStr] = Field(
        ...,
        min_length=1,
        description="List of valid recipient email addresses.",
        examples=[["mingyeak@example.com"]],
    )
    subject: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Email subject line.",
        examples=["Monthly Report"],
    )
    body: str = Field(
        ...,
        min_length=1,
        description="Plain-text email body.",
        examples=["Please find the attached report."],
    )


class TemplateEmailRequest(BaseModel):
    """Validated payload for sending an HTML email rendered from a Jinja2 template."""

    recipients: list[EmailStr] = Field(
        ...,
        min_length=1,
        description="List of valid recipient email addresses.",
        examples=[["student@example.com"]],
    )
    subject: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Email subject line.",
        examples=["Welcome to FastAPI Email Service!"],
    )
    template_name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Template filename without .html extension (e.g. welcome, notification, reset_password).",
        examples=["welcome"],
    )
    context: dict[str, Any] = Field(
        default_factory=dict,
        description="Variables passed into the Jinja2 HTML template.",
        examples=[
            {
                "name": "Houng Mingyeak",
                "company_name": "FastAPI Email Service",
                "message": "Your account has been created successfully.",
                "action_url": "http://localhost:8000/docs",
                "action_text": "Open Swagger UI",
            }
        ],
    )


class BulkRecipient(BaseModel):
    """Individual recipient item for bulk email sending."""

    email: EmailStr = Field(..., examples=["user1@example.com"])
    name: str = Field(default="User", min_length=1, max_length=100, examples=["Sokha"])
    context: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional per-recipient overrides merged into the template context.",
    )


class BulkEmailRequest(BaseModel):
    """Validated payload for queuing bulk emails via FastAPI BackgroundTasks."""

    recipients: list[BulkRecipient] = Field(
        ...,
        min_length=1,
        max_length=100,
        description="List of recipients (1 to 100 per request).",
        examples=[
            [
                {"email": "user1@example.com", "name": "Dara"},
                {"email": "user2@example.com", "name": "Bopha"},
            ]
        ],
    )
    subject: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Email subject line.",
        examples=["System Maintenance Notice"],
    )
    template_name: str | None = Field(
        default="notification",
        max_length=100,
        description="Optional Jinja2 template name (without .html). If omitted, plain text `body` is used.",
        examples=["notification"],
    )
    body: str | None = Field(
        default=None,
        description="Plain-text body used when `template_name` is null.",
        examples=[None],
    )
    context: dict[str, Any] = Field(
        default_factory=dict,
        description="Shared Jinja2 template variables applied to all recipients.",
        examples=[
            {
                "title": "System Update",
                "message": "Our email service will undergo scheduled maintenance tonight.",
            }
        ],
    )

    @model_validator(mode="after")
    def validate_content_source(self) -> "BulkEmailRequest":
        """Ensure either template_name or body is provided."""
        has_template = bool(self.template_name and self.template_name.strip())
        has_body = bool(self.body and self.body.strip())
        if not has_template and not has_body:
            raise ValueError("Either 'template_name' or 'body' must be provided.")
        return self


class EmailResponse(BaseModel):
    """Standard response returned after sending an email."""

    status: str = Field(..., examples=["sent"])
    recipients: list[EmailStr]
    subject: str
    attachment_filename: str | None = None
    template_used: str | None = None
    message: str


class BulkEmailResponse(BaseModel):
    """Response returned when bulk emails are queued into BackgroundTasks."""

    status: str = Field(..., examples=["queued"])
    total_recipients: int
    recipients: list[EmailStr]
    subject: str
    template_used: str | None = None
    message: str
