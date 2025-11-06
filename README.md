# Task Management API (FastAPI)

A production-lean Task Management REST API built with **FastAPI**, **SQLAlchemy**, and **JWT auth**.  
Supports tasks, subtasks, collaborators, dependencies, bulk updates, filtering with AND/OR logic, and analytics.

## Core Requirements Covered
- Task CRUD with relational data model (subtasks & collaborators)
- Authentication & Authorization with JWT + RBAC (roles: `admin`, `manager`, `user`)
- Database schema via SQLAlchemy (SQLite by default; Postgres via `DATABASE_URL`)
- Fast response basics: indexes, pagination, lean payloads
- Bulk update endpoint for multiple tasks

## Product Features (Picked 3 of 4)
We implemented the following three because they offer high utility in daily workflows and are straightforward to evaluate:

1. **Advanced filtering with AND/OR logic** — filter by status, priority, assignees, date range, and free-text search.
2. **Task dependencies** — mark a task as blocked by another (e.g., Task 2 depends on Task 1).
3. **Analytics: Task distribution & overdue** — see counts by status per user and overdue totals; plus `GET /api/analytics/my/overdue` for self.

> The fourth optional feature (timeline of task changes) is omitted to keep the scope focused, but the schema is ready to add an `events` table if needed.

## Quickstart

### 1) Local (SQLite, no Docker)
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env 
uvicorn app.main:app --reload
```
Open Swagger at: `http://localhost:8000/docs`

### 2) Docker (with Postgres)
```bash
docker compose up --build
```

### Default Admin
On first run the app seeds an admin:
- Email: `ADMIN_EMAIL` (default: `admin@example.com`)
- Password: `ADMIN_PASSWORD` (default: `Admin@123`)

## API Overview

### Auth
- `POST /api/auth/register` — Admin/Manager can invite users, or self-signup for demos
- `POST /api/auth/login` — returns JWT

### Users
- `GET /api/users/me` — current user
- `GET /api/users/` — list users (admin/manager)

### Tasks
- `POST /api/tasks/` — create (admin/manager)
- `GET /api/tasks/{id}` — get (visible if collaborator or elevated role)
- `GET /api/tasks/` — list with filters:
  - `status`, `priority`, `assignee_ids` (repeatable), `due_before`, `due_after`, `logic=and|or`, `search`
  - pagination: `skip`, `limit`
- `PATCH /api/tasks/{id}` — update (owners, managers, admins). Normal users can only update `status`, `priority`, `description`.
- `DELETE /api/tasks/{id}` — delete (admin/manager)
- `POST /api/tasks/bulk` — bulk update (admin/manager). Body: `[{ "id": 1, "data": {...} }]`

### Dependencies
- `POST /api/tasks/dependencies` — add dependency `{task_id, depends_on_id}`
- `DELETE /api/tasks/dependencies` — remove dependency

### Analytics
- `GET /api/analytics/distribution` — per-user counts by status + overdue (admin/manager)
- `GET /api/analytics/my/overdue` — current user's overdue count

## Data Model

- **users**: `id`, `email`, `full_name`, `hashed_password`, `role`, `created_at`
- **tasks**: `id`, `title`, `description`, `status`, `priority`, `due_date`, `parent_id`, timestamps
- **task_assignments**: many-to-many (task ↔ user) + `is_owner` flag
- **task_dependencies**: `task_id` depends on `depends_on_id`

Subtasks use `tasks.parent_id` referencing `tasks.id`.

## RBAC

- **admin/manager**: full visibility; can create, assign, delete, bulk update.
- **user**: can see only tasks they are assigned to; can update their task `status`, `priority`, `description`.

## Performance Notes

- Indices on common filters (`status`, `priority`, `due_date`, `title`).
- Pagination in list endpoint.
- Lean Pydantic responses.

## Running Tests

```bash
pytest -q
```

## Example cURL

```bash
# Login as admin
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"admin@example.com","password":"Admin@123"}' | jq -r .access_token)

# Create a user
curl -s -X POST http://localhost:8000/api/auth/register -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"email":"user1@example.com","full_name":"User One","password":"Pass@123","role":"user"}'

# Create a task
curl -s -X POST http://localhost:8000/api/tasks/ -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"title":"Design API","description":"Draft endpoints","priority":"high","assignee_ids":[2],"owner_id":1}'
```

## Why These Choices?

- **FastAPI + SQLAlchemy** are industry-standard, fast, and well-documented.
- **JWT** for stateless auth; simple RBAC via `role` field.
- **SQLite by default** for portability; **Postgres via `docker-compose`** for production realism.
- **Extensibility**: tags, comments, timeline events can be added with new tables and routers without breaking API.

---

