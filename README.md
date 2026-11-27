# Task Manager API

A REST API built with Django, Django REST Framework, and PostgreSQL for managing tasks and single-level subtasks. It converts plain-English text into structured tasks behind a swappable parser function, supports task breakdown into subtasks, enforces safe retries via `Idempotency-Key`, returns one consistent error shape across error responses, and supports filtering, search, ordering, and pagination.

## Overview

- **CRUD & Single-Level Subtasks:** Create, retrieve, update, and delete tasks, and list or add subtasks under a parent task (`parent` self-referential foreign key with cascade delete). A subtask cannot have subtasks or be broken down further.
- **Natural-Language Creation & Breakdown:** `POST /api/tasks/from-text/` parses natural-language text (such as `"Remind me to pay rent on the 1st of every month"`) and `POST /api/tasks/{id}/breakdown/` breaks a task into subtasks. Both validate output with DRF serializers before saving and return `502` without saving anything when parsing or output validation fails.
- **Idempotency & Consistent Error Shape:** Supports an optional `Idempotency-Key` header on creation and AI endpoints, and returns a consistent `{"error": {"code": "...", "message": "...", "details": [...]}}` envelope across error statuses (`400`, `404`, `422`, `502`, `503`).

## Setup Instructions

### 1. Create Virtual Environment & Install Dependencies

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt


DJANGO_SECRET_KEY=replace-with-a-strong-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

DB_NAME=task_manager
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=localhost
DB_PORT=5432

# Optional: only required if you swap in an LLM-backed implementation
LLM_API_KEY=docker compose up -d

python manage.py makemigrations
python manage.py migrate
python manage.py runserver

