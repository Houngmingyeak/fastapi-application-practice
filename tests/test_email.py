from io import BytesIO
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app
from app.routers.email import get_email_service
from app.services.email_service import EmailService


@pytest.fixture
def test_settings() -> Settings:
    """Return isolated settings with SUPPRESS_SEND enabled for unit tests."""
    return Settings(
        SUPPRESS_SEND=True,
        MAX_ATTACHMENT_SIZE_MB=1,
    )


@pytest.fixture
def client(test_settings: Settings):
    """FastAPI TestClient with overridden EmailService dependency."""
    service = EmailService(settings=test_settings)
    app.dependency_overrides[get_email_service] = lambda: service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_health_check(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


def test_send_plain_email_without_attachment(client: TestClient) -> None:
    response = client.post(
        "/email/send",
        data={
            "recipients": "alice@example.com, bob@example.com",
            "subject": "Hello Team",
            "body": "This is a plain email test.",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "sent"
    assert data["recipients"] == ["alice@example.com", "bob@example.com"]
    assert data["attachment_filename"] is None


def test_send_plain_email_with_attachment(client: TestClient) -> None:
    file_content = BytesIO(b"Sample attachment bytes for testing.")
    response = client.post(
        "/email/send",
        data={
            "recipients": "mingyeak@example.com",
            "subject": "Report Attached",
            "body": "Please check the attached text file.",
        },
        files={"attachment": ("report.txt", file_content, "text/plain")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "sent"
    assert data["attachment_filename"] == "report.txt"


def test_send_plain_email_empty_attachment_returns_400(client: TestClient) -> None:
    response = client.post(
        "/email/send",
        data={
            "recipients": "mingyeak@example.com",
            "subject": "Empty File",
            "body": "Testing empty file validation.",
        },
        files={"attachment": ("empty.txt", BytesIO(b""), "text/plain")},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_send_plain_email_oversized_attachment_returns_400(client: TestClient) -> None:
    too_big = BytesIO(b"x" * (1024 * 1024 + 10))
    response = client.post(
        "/email/send",
        data={
            "recipients": "mingyeak@example.com",
            "subject": "Too Large",
            "body": "Testing max size validation.",
        },
        files={"attachment": ("large.bin", too_big, "application/octet-stream")},
    )
    assert response.status_code == 400
    assert "exceeds" in response.json()["detail"].lower()


def test_send_plain_email_invalid_recipient_returns_422(client: TestClient) -> None:
    response = client.post(
        "/email/send",
        data={
            "recipients": "not-an-email",
            "subject": "Invalid Email",
            "body": "Should fail validation.",
        },
    )
    assert response.status_code == 422


def test_send_template_email_success(client: TestClient) -> None:
    response = client.post(
        "/email/send-template",
        json={
            "recipients": ["student@example.com"],
            "subject": "Welcome!",
            "template_name": "welcome",
            "context": {
                "name": "Houng Mingyeak",
                "company_name": "FastAPI Email Service",
                "message": "Welcome aboard!",
                "action_url": "http://localhost:8000/docs",
            },
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "sent"
    assert data["template_used"] == "welcome.html"


def test_send_template_email_missing_template_returns_404(client: TestClient) -> None:
    response = client.post(
        "/email/send-template",
        json={
            "recipients": ["student@example.com"],
            "subject": "Missing Template",
            "template_name": "does_not_exist",
            "context": {},
        },
    )
    assert response.status_code == 404


def test_send_template_email_invalid_name_returns_400(client: TestClient) -> None:
    response = client.post(
        "/email/send-template",
        json={
            "recipients": ["student@example.com"],
            "subject": "Path Traversal",
            "template_name": "../secret",
            "context": {},
        },
    )
    assert response.status_code == 400


def test_send_template_email_invalid_email_returns_422(client: TestClient) -> None:
    response = client.post(
        "/email/send-template",
        json={
            "recipients": ["bad-email"],
            "subject": "Bad Email",
            "template_name": "welcome",
            "context": {},
        },
    )
    assert response.status_code == 422


def test_bulk_email_queued_with_background_tasks(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = EmailService(settings=test_settings)
    mock_send = AsyncMock()
    monkeypatch.setattr(service.fastmail, "send_message", mock_send)

    app.dependency_overrides[get_email_service] = lambda: service
    try:
        with TestClient(app) as client:
            response = client.post(
                "/email/bulk",
                json={
                    "recipients": [
                        {"email": "dara@example.com", "name": "Dara"},
                        {"email": "bopha@example.com", "name": "Bopha"},
                    ],
                    "subject": "Class Reminder",
                    "template_name": "notification",
                    "context": {
                        "title": "Microservice Demo",
                        "message": "Your presentation starts at 2:00 PM.",
                    },
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "queued"
    assert data["total_recipients"] == 2
    assert data["template_used"] == "notification.html"
    assert mock_send.await_count == 2


def test_bulk_email_missing_content_returns_422(client: TestClient) -> None:
    response = client.post(
        "/email/bulk",
        json={
            "recipients": [{"email": "dara@example.com", "name": "Dara"}],
            "subject": "Empty Content",
            "template_name": None,
            "body": None,
        },
    )
    assert response.status_code == 422


def test_bulk_email_missing_template_returns_404(client: TestClient) -> None:
    response = client.post(
        "/email/bulk",
        json={
            "recipients": [{"email": "dara@example.com", "name": "Dara"}],
            "subject": "Missing Template",
            "template_name": "unknown_template",
        },
    )
    assert response.status_code == 404


def test_smtp_error_returns_502(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = EmailService(settings=test_settings)
    monkeypatch.setattr(
        service.fastmail,
        "send_message",
        AsyncMock(side_effect=ConnectionRefusedError("SMTP server unavailable")),
    )

    app.dependency_overrides[get_email_service] = lambda: service
    try:
        with TestClient(app) as client:
            response = client.post(
                "/email/send-template",
                json={
                    "recipients": ["student@example.com"],
                    "subject": "SMTP Down",
                    "template_name": "welcome",
                    "context": {"name": "Test"},
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 502
    assert "smtp" in response.json()["detail"].lower()
