from __future__ import annotations

import json
import sqlite3
from typing import Any


def as_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


class UserRepository:
    @staticmethod
    def create(connection: sqlite3.Connection, record: dict[str, Any]) -> dict[str, Any]:
        connection.execute(
            "INSERT INTO users (id, name, email, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (record["id"], record["name"], record["email"], record["password_hash"], record["created_at"]),
        )
        return UserRepository.by_id(connection, record["id"])  # type: ignore[return-value]

    @staticmethod
    def by_id(connection: sqlite3.Connection, user_id: str) -> dict[str, Any] | None:
        return as_dict(connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())

    @staticmethod
    def by_email(connection: sqlite3.Connection, email: str) -> dict[str, Any] | None:
        return as_dict(connection.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone())


class ProjectRepository:
    @staticmethod
    def create(connection: sqlite3.Connection, record: dict[str, Any]) -> dict[str, Any]:
        connection.execute(
            """
            INSERT INTO projects (id, slug, name, description, owner_id, archived, version, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 0, 1, ?, ?)
            """,
            (
                record["id"], record["slug"], record["name"], record["description"],
                record["owner_id"], record["created_at"], record["updated_at"],
            ),
        )
        connection.execute(
            "INSERT INTO project_members (project_id, user_id, role, created_at) VALUES (?, ?, 'owner', ?)",
            (record["id"], record["owner_id"], record["created_at"]),
        )
        return ProjectRepository.by_id(connection, record["id"])  # type: ignore[return-value]

    @staticmethod
    def by_id(connection: sqlite3.Connection, project_id: str) -> dict[str, Any] | None:
        row = connection.execute(
            """
            SELECT p.*, u.name AS owner_name, u.email AS owner_email
            FROM projects p JOIN users u ON u.id = p.owner_id WHERE p.id = ?
            """,
            (project_id,),
        ).fetchone()
        return as_dict(row)

    @staticmethod
    def list_for_user(
        connection: sqlite3.Connection,
        user_id: str,
        *,
        include_archived: bool,
        limit: int,
        offset: int,
    ) -> list[dict[str, Any]]:
        archived_filter = "" if include_archived else "AND p.archived = 0"
        rows = connection.execute(
            f"""
            SELECT p.*, pm.role AS membership_role
            FROM projects p JOIN project_members pm ON pm.project_id = p.id
            WHERE pm.user_id = ? {archived_filter}
            ORDER BY p.updated_at DESC LIMIT ? OFFSET ?
            """,
            (user_id, limit, offset),
        ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def count_for_user(connection: sqlite3.Connection, user_id: str, *, include_archived: bool) -> int:
        archived_filter = "" if include_archived else "AND p.archived = 0"
        row = connection.execute(
            f"""
            SELECT COUNT(*) AS total FROM projects p
            JOIN project_members pm ON pm.project_id = p.id
            WHERE pm.user_id = ? {archived_filter}
            """,
            (user_id,),
        ).fetchone()
        return int(row["total"])

    @staticmethod
    def membership_role(connection: sqlite3.Connection, project_id: str, user_id: str) -> str | None:
        row = connection.execute(
            "SELECT role FROM project_members WHERE project_id = ? AND user_id = ?",
            (project_id, user_id),
        ).fetchone()
        return str(row["role"]) if row else None

    @staticmethod
    def upsert_member(
        connection: sqlite3.Connection,
        project_id: str,
        user_id: str,
        role: str,
        created_at: str,
    ) -> None:
        connection.execute(
            """
            INSERT INTO project_members (project_id, user_id, role, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(project_id, user_id) DO UPDATE SET role = excluded.role
            """,
            (project_id, user_id, role, created_at),
        )

    @staticmethod
    def members(connection: sqlite3.Connection, project_id: str) -> list[dict[str, Any]]:
        rows = connection.execute(
            """
            SELECT u.id, u.name, u.email, pm.role, pm.created_at
            FROM project_members pm JOIN users u ON u.id = pm.user_id
            WHERE pm.project_id = ?
            ORDER BY CASE pm.role WHEN 'owner' THEN 0 WHEN 'manager' THEN 1 WHEN 'contributor' THEN 2 ELSE 3 END,
                     u.name
            """,
            (project_id,),
        ).fetchall()
        return [dict(row) for row in rows]


class TaskRepository:
    @staticmethod
    def create(connection: sqlite3.Connection, record: dict[str, Any]) -> dict[str, Any]:
        connection.execute(
            """
            INSERT INTO tasks (
                id, project_id, title, description, status, priority, assignee_id,
                reporter_id, due_date, version, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                record["id"], record["project_id"], record["title"], record["description"],
                record["status"], record["priority"], record["assignee_id"], record["reporter_id"],
                record["due_date"], record["created_at"], record["updated_at"],
            ),
        )
        return TaskRepository.by_id(connection, record["id"])  # type: ignore[return-value]

    @staticmethod
    def by_id(connection: sqlite3.Connection, task_id: str) -> dict[str, Any] | None:
        row = connection.execute(
            """
            SELECT t.*, a.name AS assignee_name, r.name AS reporter_name
            FROM tasks t
            LEFT JOIN users a ON a.id = t.assignee_id
            JOIN users r ON r.id = t.reporter_id
            WHERE t.id = ?
            """,
            (task_id,),
        ).fetchone()
        return as_dict(row)

    @staticmethod
    def list_for_project(
        connection: sqlite3.Connection,
        project_id: str,
        *,
        status: str | None,
        assignee_id: str | None,
        search: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[dict[str, Any]], int]:
        clauses = ["t.project_id = ?"]
        params: list[Any] = [project_id]
        if status:
            clauses.append("t.status = ?")
            params.append(status)
        if assignee_id:
            clauses.append("t.assignee_id = ?")
            params.append(assignee_id)
        if search:
            clauses.append("(t.title LIKE ? OR t.description LIKE ?)")
            needle = f"%{search}%"
            params.extend([needle, needle])
        where = " AND ".join(clauses)
        total = int(
            connection.execute(f"SELECT COUNT(*) AS total FROM tasks t WHERE {where}", params).fetchone()["total"]
        )
        rows = connection.execute(
            f"""
            SELECT t.*, a.name AS assignee_name, r.name AS reporter_name
            FROM tasks t
            LEFT JOIN users a ON a.id = t.assignee_id
            JOIN users r ON r.id = t.reporter_id
            WHERE {where}
            ORDER BY
                CASE t.priority WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
                COALESCE(t.due_date, '9999-12-31'), t.created_at DESC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()
        return [dict(row) for row in rows], total


class CommentRepository:
    @staticmethod
    def create(connection: sqlite3.Connection, record: dict[str, Any]) -> dict[str, Any]:
        connection.execute(
            "INSERT INTO comments (id, task_id, author_id, body, created_at) VALUES (?, ?, ?, ?, ?)",
            (record["id"], record["task_id"], record["author_id"], record["body"], record["created_at"]),
        )
        row = connection.execute(
            """
            SELECT c.*, u.name AS author_name, u.email AS author_email
            FROM comments c JOIN users u ON u.id = c.author_id WHERE c.id = ?
            """,
            (record["id"],),
        ).fetchone()
        return dict(row)

    @staticmethod
    def list_for_task(connection: sqlite3.Connection, task_id: str) -> list[dict[str, Any]]:
        rows = connection.execute(
            """
            SELECT c.*, u.name AS author_name, u.email AS author_email
            FROM comments c JOIN users u ON u.id = c.author_id
            WHERE c.task_id = ? ORDER BY c.created_at
            """,
            (task_id,),
        ).fetchall()
        return [dict(row) for row in rows]


class AuditRepository:
    @staticmethod
    def record(
        connection: sqlite3.Connection,
        actor_id: str | None,
        action: str,
        resource_type: str,
        resource_id: str,
        metadata: dict[str, Any],
        created_at: str,
    ) -> None:
        connection.execute(
            """
            INSERT INTO audit_logs (actor_id, action, resource_type, resource_id, metadata_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (actor_id, action, resource_type, resource_id, json.dumps(metadata, sort_keys=True), created_at),
        )

