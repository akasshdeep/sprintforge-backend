# SprintForge Architecture

## Context

SprintForge provides a small team with a single service for project planning, task delivery, comments, and progress analytics. The design emphasizes correctness, auditability, and portability over framework-specific features.

## Components

1. The HTTP adapter uses `ThreadingHTTPServer` and translates network input into typed request objects.
2. The router matches paths, authenticates bearer tokens, and creates stable success or error envelopes.
3. The service layer enforces role permissions, validation, transaction boundaries, and optimistic concurrency.
4. Repositories execute parameterized SQL and map SQLite rows into dictionaries.
5. SQLite stores users, projects, memberships, tasks, comments, and audit records.

## Data ownership

A project owns memberships and tasks. A task owns comments. User deletion is intentionally restricted when ownership or historical authorship must remain valid. Membership and task records are cascaded when a project is deleted at the database level, although the public API currently uses archival instead of destructive deletion.

## Consistency model

Writes use `BEGIN IMMEDIATE` to serialize conflicting SQLite operations. Project and task updates require a `version` supplied by the client. The update succeeds only when the stored version matches; otherwise the API returns HTTP 409 so clients cannot silently overwrite a concurrent edit.

## Security boundaries

Authentication establishes user identity. Authorization is recalculated from current project membership for each protected operation. Password hashes use salted PBKDF2-SHA256. Tokens are signed with HMAC-SHA256 and expire after a configurable interval. SQL values are parameterized, request bodies are limited, and internal exception data is not returned to clients.

## Scalability path

The repository interface isolates SQLite-specific logic. A production evolution can move persistence to PostgreSQL, add Redis-backed rate limiting, introduce a reverse proxy for TLS, and publish domain events without changing the external API contract.

