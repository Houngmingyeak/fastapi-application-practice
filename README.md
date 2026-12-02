# FastAPI Email Service with HTML Templates

A RESTful microservice built with **FastAPI**, **fastapi-mail**, **Jinja2**, and **Pydantic**, designed for sending plain emails with attachments, rendering responsive HTML email templates, and dispatching bulk emails asynchronously via `BackgroundTasks`. Includes **Mailpit** via Docker Compose for local SMTP testing and visual email inspection.

**Author:** Houng Mingyeak

---

## Project Structure

```text
fastapi-application/
├── app/
│   ├── __init__.py
│   ├── main.py                     # FastAPI application entry point & health check
│   ├── config.py                   # Pydantic BaseSettings (.env configuration)
│   ├── routers/
│   │   ├── __init__.py
│   │   └── email.py                # APIRouter (/email/send, /email/send-template, /email/bulk)
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── email.py                # Pydantic request/response models & validation
│   ├── services/
│   │   ├── __init__.py
│   │   └── email_service.py        # fastapi-mail integration, attachment & template handling
│   └── templates/
│       └── email/
│           ├── base.html           # Shared base HTML layout
│           ├── welcome.html        # Welcome email template
│           ├── notification.html   # General notification template
│           └── reset_password.html # Password reset template
├── tests/
│   ├── __init__.py
│   └── test_email.py               # Automated pytest test suite
├── docker-compose.yml              # Mailpit SMTP & Web UI container
├── .env.example                    # Example environment variables
├── requirements.txt
└── README.md
```

---

## Prerequisites

- Python 3.11+
- Docker & Docker Compose (for running Mailpit locally)

---

## Setup & Installation

1. **Clone the repository and enter the project directory**

   ```bash
   git clone <your-repo-url>
   cd fastapi-application
   ```

2. **Create and activate a virtual environment**

   On Windows (PowerShell):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   On macOS / Linux:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**

   ```powershell
   Copy-Item .env.example .env
   ```
   *(On macOS/Linux: `cp .env.example .env`)*

   The default `.env.example` values are already configured for local Mailpit (`localhost:1025`).

5. **Start Mailpit using Docker Compose**

   ```bash
   docker compose up -d
   ```

   - **SMTP Server:** `localhost:1025`
   - **Mailpit Web UI:** [http://localhost:8025](http://localhost:8025)

6. **Run the FastAPI application**

   Using FastAPI CLI (development mode):
   ```bash
   fastapi dev app/main.py
   ```

   Or using Uvicorn directly:
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

7. **Open Swagger UI & Mailpit**

   - **Swagger UI (`/docs`):** [http://localhost:8000/docs](http://localhost:8000/docs)
   - **Mailpit Inbox:** [http://localhost:8025](http://localhost:8025)

---

## API Endpoints & Example Requests

### 1. `POST /email/send` — Plain Email with Optional Attachment

Sends a plain-text email (`multipart/form-data`) with an optional file attachment (max 5 MB by default).

```bash
curl -X POST "http://localhost:8000/email/send" \
  -F "recipients=student@example.com" \
  -F "subject=Monthly Report" \
  -F "body=Hello! Please find the attached file." \
  -F "attachment=@./requirements.txt"
```

**Response (`200 OK`):**
```json
{
  "status": "sent",
  "recipients": ["student@example.com"],
  "subject": "Monthly Report",
  "attachment_filename": "requirements.txt",
  "template_used": null,
  "message": "Plain email sent successfully."
}
```

---

### 2. `POST /email/send-template` — HTML Email from Jinja2 Template

Renders one of the Jinja2 HTML templates in `app/templates/email/` (`welcome`, `notification`, `reset_password`) using `context` variables.

```bash
curl -X POST "http://localhost:8000/email/send-template" \
  -H "Content-Type: application/json" \
  -d '{
    "recipients": ["mingyeak@example.com"],
    "subject": "Welcome to Our Service!",
    "template_name": "welcome",
    "context": {
      "name": "Houng Mingyeak",
      "company_name": "FastAPI Email Service",
      "message": "Your account has been created successfully.",
      "action_url": "http://localhost:8000/docs",
      "action_text": "Open Swagger UI"
    }
  }'
```

**Response (`200 OK`):**
```json
{
  "status": "sent",
  "recipients": ["mingyeak@example.com"],
  "subject": "Welcome to Our Service!",
  "attachment_filename": null,
  "template_used": "welcome.html",
  "message": "HTML email sent successfully using template 'welcome.html'."
}
```

---

### 3. `POST /email/bulk` — Bulk Emails via `BackgroundTasks`

Validates all recipients and template upfront, then queues personalized email delivery in the background and immediately returns `202 Accepted`.

```bash
curl -X POST "http://localhost:8000/email/bulk" \
  -H "Content-Type: application/json" \
  -d '{
    "recipients": [
      {"email": "dara@example.com", "name": "Dara"},
      {"email": "bopha@example.com", "name": "Bopha"}
    ],
    "subject": "System Maintenance Notice",
    "template_name": "notification",
    "context": {
      "title": "Scheduled Maintenance",
      "message": "Our email service will be updated tonight at 11:00 PM."
    }
  }'
```

**Response (`202 Accepted`):**
```json
{
  "status": "queued",
  "total_recipients": 2,
  "recipients": ["dara@example.com", "bopha@example.com"],
  "subject": "System Maintenance Notice",
  "template_used": "notification.html",
  "message": "Queued 2 email(s) for background delivery."
}
```

---

## Validation & Error Handling

| Status Code | Scenario |
| :--- | :--- |
| `422 Unprocessable Entity` | Invalid email format, missing required field, or empty `body`/`template_name` in bulk request |
| `400 Bad Request` | Empty/oversized file attachment, or invalid characters/path traversal in `template_name` |
| `404 Not Found` | Requested Jinja2 template file does not exist in `app/templates/email/` |
| `502 Bad Gateway` | SMTP server (e.g. Mailpit) is unreachable or failed to accept the message |

---

## Running Tests

```bash
pytest -v
```
