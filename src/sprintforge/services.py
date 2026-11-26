from __future__ import annotations

import sqlite3
import uuid
from typing import Any

from .config import Settings
from .database import Database
from .errors import ConflictError, ForbiddenError, NotFoundError, UnauthorizedError, ValidationError
from .repositories import AuditRepository, CommentRepository, ProjectRepository, TaskRepository, UserRepository
from .security import create_token, hash_password, verify_password
from .validation import (
    optional_string,
    require_string,
    utc_now,
    validate_choice,
    validate_due_date,
    validate_email,
    validate_password,
    validate_slug,
)


PROJECT_WRITE_ROLES = {"owner", "manager", "contributor"}
PROJECT_ADMIN_ROLES = {"owner", "manager"}
TASK_STATUSES = ("backlog", "in_progress", "blocked", "done")
TASK_PRIORITIES = ("low", "medium", "high", "critical")
MEMBER_ROLES = ("manager", "contributor", "viewer")


def public_user(user: dict[str, Any]) -> dict[str, Any]:
    return {key: user[key] for key in ("id", "name", "email", "created_at")}


class SprintForgeService:
    def __init__(self, database: Database, settings: Settings):
        self.database = database
        self.settings = settings

    def _new_id(self, prefix: str) -> str:
        return f"{prefix}_{uuid.uuid4().hex[:20]}"

    def register(self, payload: dict[str, Any]) -> dict[str, Any]:
        name = require_string(payload, "name", min_length=2, max_length=100)
        email = validate_email(require_string(payload, "email", max_length=254))
        password = validate_password(require_string(payload, "password", min_length=1, max_length=128))
        now = utc_now()
        user_record = {
            "id": self._new_id("usr"),
            "name": name,
            "email": email,
            "password_hash": hash_password(password),
            "created_at": now,
        }
        try:
            with self.database.transaction() as connection:
                user = UserRepository.create(connection, user_record)
                AuditRepository.record(connection, user["id"], "user.registered", "user", user["id"], {}, now)
        except sqlite3.IntegrityError as exc:
            raise ConflictError("An account with this email already exists") from exc
        return self._session_response(user)

    def login(self, payload: dict[str, Any]) -> dict[str, Any]:
        email = validate_email(require_string(payload, "email", max_length=254))
        password = require_string(payload, "password", min_length=1, max_length=128)
        with self.database.connection() as connection:
            user = UserRepository.by_email(connection, email)
        if not user or not verify_password(password, user["password_hash"]):
            raise UnauthorizedError("The email or password is incorrect")
        return self._session_response(user)

    def _session_response(self, user: dict[str, Any]) -> dict[str, Any]:
        return {
            "access_token": create_token(
                user["id"], user["email"], self.settings.token_secret, self.settings.token_ttl_seconds
            ),
            "token_type": "Bearer",
            "expires_in": self.settings.token_ttl_seconds,
            "user": public_user(user),
        }

    def user_by_id(self, user_id: str) -> dict[str, Any]:
        with self.database.connection() as connection:
            user = UserRepository.by_id(connection, user_id)
        if not user:
            raise UnauthorizedError("The account for this token no longer exists")
        return user

    def create_project(self, actor_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        name = require_string(payload, "name", min_length=3, max_length=120)
        slug = validate_slug(require_string(payload, "slug", min_length=3, max_length=80))
        description = optional_string(payload, "description", max_length=2000) or ""
        now = utc_now()
        record = {
            "id": self._new_id("prj"), "slug": slug, "name": name, "description": description,
            "owner_id": actor_id, "created_at": now, "updated_at": now,
        }
        try:
            with self.database.transaction() as connection:
                project = ProjectRepository.create(connection, record)
                AuditRepository.record(connection, actor_id, "project.created", "project", project["id"], {"slug": slug}, now)
        except sqlite3.IntegrityError as exc:
            raise ConflictError("A project with this slug already exists") from exc
        return project

    def list_projects(
        self, actor_id: str, *, include_archived: bool, page: int, page_size: int
    ) -> dict[str, Any]:
        offset = (page - 1) * page_size
        with self.database.connection() as connection:
            items = ProjectRepository.list_for_user(
                connection, actor_id, include_archived=include_archived, limit=page_size, offset=offset
            )
            total = ProjectRepository.count_for_user(connection, actor_id, include_archived=include_archived)
        return {"items": items, "page": page, "page_size": page_size, "total": total}

    def get_project(self, actor_id: str, project_id: str) -> dict[str, Any]:
        with self.database.connection() as connection:
            project = self._require_project(connection, project_id)
            role = self._require_member(connection, project_id, actor_id)
            members = ProjectRepository.members(connection, project_id)
        return {**project, "membership_role": role, "members": members}

    def update_project(self, actor_id: str, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        expected_version = payload.get("version")
        if not isinstance(expected_version, int) or expected_version < 1:
            raise ValidationError("version must be a positive integer", {"field": "version"})
        allowed_fields: dict[str, Any] = {}
        if "name" in payload:
            allowed_fields["name"] = require_string(payload, "name", min_length=3, max_length=120)
        if "description" in payload:
            allowed_fields["description"] = optional_string(payload, "description", max_length=2000) or ""
        if "archived" in payload:
            if not isinstance(payload["archived"], bool):
                raise ValidationError("archived must be a boolean", {"field": "archived"})
            allowed_fields["archived"] = 1 if payload["archived"] else 0
        if not allowed_fields:
            raise ValidationError("At least one editable field is required")
        now = utc_now()
        with self.database.transaction() as connection:
            self._require_project(connection, project_id)
            self._require_role(connection, project_id, actor_id, PROJECT_ADMIN_ROLES)
            assignments = ", ".join(f"{field} = ?" for field in allowed_fields)
            cursor = connection.execute(
                f"UPDATE projects SET {assignments}, version = version + 1, updated_at = ? WHERE id = ? AND version = ?",
                [*allowed_fields.values(), now, project_id, expected_version],
            )
            if cursor.rowcount != 1:
                raise ConflictError("The project was changed by another request; reload it and retry")
            AuditRepository.record(connection, actor_id, "project.updated", "project", project_id, allowed_fields, now)
            project = ProjectRepository.by_id(connection, project_id)
        return project  # type: ignore[return-value]

    def add_member(self, actor_id: str, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        email = validate_email(require_string(payload, "email", max_length=254))
        role = validate_choice(payload.get("role"), "role", MEMBER_ROLES)
        now = utc_now()
        with self.database.transaction() as connection:
            self._require_project(connection, project_id)
            self._require_role(connection, project_id, actor_id, PROJECT_ADMIN_ROLES)
            user = UserRepository.by_email(connection, email)
            if not user:
                raise NotFoundError("User")
            if user["id"] == actor_id:
                raise ConflictError("The project owner role cannot be changed through this endpoint")
            ProjectRepository.upsert_member(connection, project_id, user["id"], role, now)
            AuditRepository.record(
                connection, actor_id, "project.member_upserted", "project", project_id,
                {"user_id": user["id"], "role": role}, now,
            )
            members = ProjectRepository.members(connection, project_id)
        return {"project_id": project_id, "members": members}

    def create_task(self, actor_id: str, project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        title = require_string(payload, "title", min_length=3, max_length=160)
        description = optional_string(payload, "description", max_length=5000) or ""
        status = validate_choice(payload.get("status", "backlog"), "status", TASK_STATUSES)
        priority = validate_choice(payload.get("priority", "medium"), "priority", TASK_PRIORITIES)
        assignee_id = payload.get("assignee_id")
        if assignee_id is not None and not isinstance(assignee_id, str):
            raise ValidationError("assignee_id must be a string or null", {"field": "assignee_id"})
        due_date = validate_due_date(payload.get("due_date"))
        now = utc_now()
        record = {
            "id": self._new_id("tsk"), "project_id": project_id, "title": title,
            "description": description, "status": status, "priority": priority,
            "assignee_id": assignee_id, "reporter_id": actor_id, "due_date": due_date,
            "created_at": now, "updated_at": now,
        }
        with self.database.transaction() as connection:
            self._require_project(connection, project_id)
            self._require_role(connection, project_id, actor_id, PROJECT_WRITE_ROLES)
            self._validate_assignee(connection, project_id, assignee_id)
            task = TaskRepository.create(connection, record)
            AuditRepository.record(connection, actor_id, "task.created", "task", task["id"], {"project_id": project_id}, now)
        return task

    def list_tasks(
        self,
        actor_id: str,
        project_id: str,
        *,
        status: str | None,
        assignee_id: str | None,
        search: str | None,
        page: int,
        page_size: int,
    ) -> dict[str, Any]:
        if status:
            status = validate_choice(status, "status", TASK_STATUSES)
        if search and len(search) > 100:
            raise ValidationError("search must not exceed 100 characters")
        with self.database.connection() as connection:
            self._require_project(connection, project_id)
            self._require_member(connection, project_id, actor_id)
            items, total = TaskRepository.list_for_project(
                connection, project_id, status=status, assignee_id=assignee_id, search=search,
                limit=page_size, offset=(page - 1) * page_size,
            )
        return {"items": items, "page": page, "page_size": page_size, "total": total}

    def get_task(self, actor_id: str, task_id: str) -> dict[str, Any]:
        with self.database.connection() as connection:
            task = self._require_task(connection, task_id)
            self._require_member(connection, task["project_id"], actor_id)
            comments = CommentRepository.list_for_task(connection, task_id)
        return {**task, "comments": comments}

    def update_task(self, actor_id: str, task_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        expected_version = payload.get("version")
        if not isinstance(expected_version, int) or expected_version < 1:
            raise ValidationError("version must be a positive integer", {"field": "version"})
        with self.database.transaction() as connection:
            task = self._require_task(connection, task_id)
            self._require_role(connection, task["project_id"], actor_id, PROJECT_WRITE_ROLES)
            changes: dict[str, Any] = {}
            if "title" in payload:
                changes["title"] = require_string(payload, "title", min_length=3, max_length=160)
            if "description" in payload:
                changes["description"] = optional_string(payload, "description", max_length=5000) or ""
            if "status" in payload:
                changes["status"] = validate_choice(payload["status"], "status", TASK_STATUSES)
            if "priority" in payload:
                changes["priority"] = validate_choice(payload["priority"], "priority", TASK_PRIORITIES)
            if "assignee_id" in payload:
                assignee_id = payload["assignee_id"]
                if assignee_id is not None and not isinstance(assignee_id, str):
                    raise ValidationError("assignee_id must be a string or null", {"field": "assignee_id"})
                self._validate_assignee(connection, task["project_id"], assignee_id)
                changes["assignee_id"] = assignee_id
            if "due_date" in payload:
                changes["due_date"] = validate_due_date(payload["due_date"])
            if not changes:
                raise ValidationError("At least one editable field is required")
            now = utc_now()
            assignments = ", ".join(f"{field} = ?" for field in changes)
            cursor = connection.execute(
                f"UPDATE tasks SET {assignments}, version = version + 1, updated_at = ? WHERE id = ? AND version = ?",
                [*changes.values(), now, task_id, expected_version],
            )
            if cursor.rowcount != 1:
                raise ConflictError("The task was changed by another request; reload it and retry")
            AuditRepository.record(connection, actor_id, "task.updated", "task", task_id, changes, now)
            updated = TaskRepository.by_id(connection, task_id)
        return updated  # type: ignore[return-value]

    def add_comment(self, actor_id: str, task_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = require_string(payload, "body", min_length=1, max_length=3000)
        now = utc_now()
        with self.database.transaction() as connection:
            task = self._require_task(connection, task_id)
            self._require_member(connection, task["project_id"], actor_id)
            record = {
                "id": self._new_id("cmt"), "task_id": task_id, "author_id": actor_id,
                "body": body, "created_at": now,
            }
            comment = CommentRepository.create(connection, record)
            AuditRepository.record(connection, actor_id, "comment.created", "task", task_id, {"comment_id": comment["id"]}, now)
        return comment

    def analytics(self, actor_id: str, project_id: str) -> dict[str, Any]:
        with self.database.connection() as connection:
            project = self._require_project(connection, project_id)
            self._require_member(connection, project_id, actor_id)
            status_rows = connection.execute(
                "SELECT status, COUNT(*) AS count FROM tasks WHERE project_id = ? GROUP BY status", (project_id,)
            ).fetchall()
            priority_rows = connection.execute(
                "SELECT priority, COUNT(*) AS count FROM tasks WHERE project_id = ? GROUP BY priority", (project_id,)
            ).fetchall()
            overdue = int(connection.execute(
                """
                SELECT COUNT(*) AS count FROM tasks
                WHERE project_id = ? AND due_date < date('now') AND status != 'done'
                """,
                (project_id,),
            ).fetchone()["count"])
            total = int(connection.execute(
                "SELECT COUNT(*) AS count FROM tasks WHERE project_id = ?", (project_id,)
            ).fetchone()["count"])
        by_status = {status: 0 for status in TASK_STATUSES}
        by_status.update({row["status"]: int(row["count"]) for row in status_rows})
        by_priority = {priority: 0 for priority in TASK_PRIORITIES}
        by_priority.update({row["priority"]: int(row["count"]) for row in priority_rows})
        completion = round((by_status["done"] / total * 100), 1) if total else 0.0
        return {
            "project": {"id": project["id"], "name": project["name"], "slug": project["slug"]},
            "total_tasks": total, "completion_percent": completion, "overdue_tasks": overdue,
            "tasks_by_status": by_status, "tasks_by_priority": by_priority,
        }

    def _require_project(self, connection: sqlite3.Connection, project_id: str) -> dict[str, Any]:
        project = ProjectRepository.by_id(connection, project_id)
        if not project:
            raise NotFoundError("Project")
        return project

    def _require_task(self, connection: sqlite3.Connection, task_id: str) -> dict[str, Any]:
        task = TaskRepository.by_id(connection, task_id)
        if not task:
            raise NotFoundError("Task")
        return task

    def _require_member(self, connection: sqlite3.Connection, project_id: str, user_id: str) -> str:
        role = ProjectRepository.membership_role(connection, project_id, user_id)
        if not role:
            raise ForbiddenError("You are not a member of this project")
        return role

    def _require_role(
        self, connection: sqlite3.Connection, project_id: str, user_id: str, allowed: set[str]
    ) -> str:
        role = self._require_member(connection, project_id, user_id)
        if role not in allowed:
            raise ForbiddenError("Your project role does not allow this action")
        return role

    def _validate_assignee(
        self, connection: sqlite3.Connection, project_id: str, assignee_id: str | None
    ) -> None:
        if assignee_id is None:
            return
        if not UserRepository.by_id(connection, assignee_id):
            raise NotFoundError("Assignee")
        if not ProjectRepository.membership_role(connection, project_id, assignee_id):
            raise ValidationError("assignee_id must identify a project member", {"field": "assignee_id"})
