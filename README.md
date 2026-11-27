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

Task Creation & Breakdown

Create task with subtasks: Test POST requests creating a task with nested subtasks (such as "Initiate bank transfer" and "Send rent amount via online banking").

Screenshot URL: [screenshots/post.png]
Natural language task parsing: Test natural language task input (post natural text form.png), verifying parser output and handling bad parser output (empty title, wrong type) with a breakpoint in debug mode.

Screenshot URL: [screenshots/post natural text form.png]

Subtask constraints: Verify subtask creation and ensure subtasks of subtasks are rejected/handled properly.

Screenshot URL: [screenshots/creating subtasks.png]

Reading, Filtering, Search, Ordering & Pagination

Get all tasks & single task by ID: Verify GET /api/tasks/ and GET /api/tasks/{id}/, including handling unknown IDs.

Screenshot URL: [screenshots/get request.png]

Get subtasks: Verify retrieving subtasks for a parent task (get subtasks.png).

Screenshot URL: [screenshots/get subtasks.png]

Combined query parameters: Confirm that filtering, search, ordering, and pagination all work together in one request, as well as individually:

Pagination (GET /api/tasks/?page=2, page size 10)

Filter by completion (GET /api/tasks/?completed=true)

Filter by priority (GET /api/tasks/?priority=high)

Search title and description (GET /api/tasks/?search=rent)

Ordering (GET /api/tasks/?ordering=-created_at)

Screenshot URL: [screenshots/filtering, search, ordering, and pagination all.png]

Updates, Deletion, Priority & Idempotency

Update & delete requests: Test PUT and PATCH updates (put request.png, patch request.png) and DELETE requests (delete request.png, delete request by id.png), including empty/invalid input and impossible dates.

Screenshot URL: [screenshots/delete request.png]

Priority endpoint: Test GET /api/tasks/priority/{level}/ (detail=False action) and verify a 400 response for invalid priority levels.

Screenshot URL: [screenshots/filtering, search, ordering, and pagination all.png]
]

Idempotency key: Test sending requests with an idempotency key (idempotency_key.png) and repeating the same key with a different body.

Screenshot URL: [screenshots/Idempotency_Key.png]




# Optional: only required if you swap in an LLM-backed implementation
LLM_API_KEY=docker compose up -d

python manage.py makemigrations
python manage.py migrate
python manage.py runserver

