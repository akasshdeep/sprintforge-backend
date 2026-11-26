# SprintForge Backend

SprintForge is a production-minded REST API for collaborative project and task management. It demonstrates backend engineering concepts without requiring external runtime packages: secure authentication, role-based authorization, relational data modeling, transactions, optimistic concurrency, audit logging, filtering, pagination, analytics, automated tests, containerization, and continuous integration.

## Features

- User registration and login with PBKDF2-SHA256 password hashing
- HMAC-signed, expiring bearer tokens
- Projects with owner, manager, contributor, and viewer roles
- Task creation, assignment, priority, due dates, status transitions, search, and pagination
- Task comments and immutable audit records
- Project analytics with completion and overdue metrics
- SQLite foreign keys, WAL mode, indexes, and transactional writes
- Optimistic concurrency through version fields
- Consistent JSON success and error envelopes
- Unit, service, router, and live HTTP smoke tests
- Docker, Compose, OpenAPI, seed data, and GitHub Actions CI

## Architecture

```text
HTTP client
    |
    v
ThreadingHTTPServer -> Router -> Services -> Repositories -> SQLite
                           |          |
                           |          +-> Authorization and transactions
                           +-> Authentication and validation
```

The project follows a layered architecture:

- `server.py` translates HTTP requests and responses.
- `router.py` maps endpoints, authenticates requests, and normalizes errors.
- `services.py` contains business rules, authorization, and transaction boundaries.
- `repositories.py` owns SQL queries and persistence mapping.
- `security.py` implements password hashing and signed tokens.
- `migrations/` defines the relational schema and indexes.

## Quick start

Requirements: Python 3.11 or newer.

```bash
python scripts/seed.py
python -m unittest discover -s tests -v
python -m sprintforge --host 127.0.0.1 --port 8080
```

When running directly from the repository without installation, set `PYTHONPATH`:

```bash
# macOS or Linux
PYTHONPATH=src python -m sprintforge

# Windows PowerShell
$env:PYTHONPATH = "src"
python -m sprintforge
```

The health endpoint is available at `http://127.0.0.1:8080/health`.

## Docker

```bash
docker compose up --build
```

The container persists SQLite data in the named `sprintforge_data` volume and exposes port 8080.

## Example workflow

Register a user:

```bash
curl -X POST http://127.0.0.1:8080/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Asha Rao","email":"asha@example.com","password":"SecurePass123"}'
```

Copy the returned access token and create a project:

```bash
curl -X POST http://127.0.0.1:8080/api/v1/projects \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Product Launch","slug":"product-launch","description":"Launch coordination"}'
```

Create a task:

```bash
curl -X POST http://127.0.0.1:8080/api/v1/projects/PROJECT_ID/tasks \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"Publish API documentation","priority":"high","due_date":"2030-01-15"}'
```

See `docs/openapi.yaml` for the API contract.

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Service readiness |
| POST | `/api/v1/auth/register` | Create an account and token |
| POST | `/api/v1/auth/login` | Authenticate an existing user |
| GET | `/api/v1/me` | Return the authenticated user |
| GET, POST | `/api/v1/projects` | List or create projects |
| GET, PATCH | `/api/v1/projects/{id}` | Read or update a project |
| POST | `/api/v1/projects/{id}/members` | Add or update a member role |
| GET, POST | `/api/v1/projects/{id}/tasks` | Search, list, or create tasks |
| GET, PATCH | `/api/v1/tasks/{id}` | Read or update a task |
| POST | `/api/v1/tasks/{id}/comments` | Add a task comment |
| GET | `/api/v1/projects/{id}/analytics` | Project delivery metrics |

## Configuration

| Environment variable | Default | Description |
|---|---|---|
| `SPRINTFORGE_DB` | `data/sprintforge.db` | SQLite database path |
| `SPRINTFORGE_TOKEN_SECRET` | development value | HMAC signing secret; replace in production |
| `SPRINTFORGE_TOKEN_TTL` | `28800` | Token lifetime in seconds |
| `SPRINTFORGE_HOST` | `127.0.0.1` | Bind host |
| `SPRINTFORGE_PORT` | `8080` | Bind port |
| `SPRINTFORGE_MAX_BODY_BYTES` | `1000000` | Maximum request size |

## Testing

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

The test suite covers password and token security, complete project workflows, role enforcement, stale version rejection, validation, routing, and an actual HTTP request against an ephemeral server.

## Security notes

- Passwords are never stored in plaintext.
- Bearer token signatures use constant-time comparison.
- All SQL statements use parameter binding.
- Relational integrity is enforced with foreign keys and checks.
- Write authorization is evaluated at the service layer.
- Error responses do not expose exception details.
- Configure TLS and a strong token secret at the deployment boundary.

## Project structure

```text
SprintForge/
|-- src/sprintforge/       Application package
|-- migrations/            SQLite schema
|-- tests/                 Automated tests
|-- scripts/               Seed and operational helpers
|-- docs/                  API and architecture documentation
|-- .github/workflows/     Continuous integration
|-- Dockerfile
|-- docker-compose.yml
|-- pyproject.toml
`-- README.md
```

## License

This educational project is available under the MIT License.

