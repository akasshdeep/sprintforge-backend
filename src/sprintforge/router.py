from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

from .errors import AppError, UnauthorizedError, ValidationError
from .security import decode_token
from .services import SprintForgeService
from .validation import parse_positive_int


@dataclass
class Request:
    method: str
    target: str
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes = b""

    @property
    def path(self) -> str:
        return urlsplit(self.target).path.rstrip("/") or "/"

    @property
    def query(self) -> dict[str, str]:
        parsed = parse_qs(urlsplit(self.target).query, keep_blank_values=True)
        return {key: values[-1] for key, values in parsed.items()}

    def json(self) -> dict[str, Any]:
        if not self.body:
            return {}
        try:
            value = json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidationError("Request body must be valid UTF-8 JSON") from exc
        if not isinstance(value, dict):
            raise ValidationError("Request body must be a JSON object")
        return value


@dataclass
class Response:
    status: int
    payload: dict[str, Any]
    headers: dict[str, str] = field(default_factory=dict)

    def to_json_bytes(self) -> bytes:
        return json.dumps(self.payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


Handler = Callable[[Request, dict[str, str], str | None], Response]


class Router:
    def __init__(self, service: SprintForgeService):
        self.service = service
        self.routes: list[tuple[str, re.Pattern[str], Handler, bool]] = []
        self._register_routes()

    def add(self, method: str, pattern: str, handler: Handler, *, auth: bool = True) -> None:
        self.routes.append((method, re.compile(f"^{pattern}$"), handler, auth))

    def _register_routes(self) -> None:
        identifier = r"(?P<id>[A-Za-z0-9_-]+)"
        self.add("GET", r"/health", self.health, auth=False)
        self.add("POST", r"/api/v1/auth/register", self.register, auth=False)
        self.add("POST", r"/api/v1/auth/login", self.login, auth=False)
        self.add("GET", r"/api/v1/me", self.me)
        self.add("GET", r"/api/v1/projects", self.list_projects)
        self.add("POST", r"/api/v1/projects", self.create_project)
        self.add("GET", rf"/api/v1/projects/{identifier}", self.get_project)
        self.add("PATCH", rf"/api/v1/projects/{identifier}", self.update_project)
        self.add("POST", rf"/api/v1/projects/{identifier}/members", self.add_member)
        self.add("GET", rf"/api/v1/projects/{identifier}/tasks", self.list_tasks)
        self.add("POST", rf"/api/v1/projects/{identifier}/tasks", self.create_task)
        self.add("GET", rf"/api/v1/projects/{identifier}/analytics", self.analytics)
        self.add("GET", rf"/api/v1/tasks/{identifier}", self.get_task)
        self.add("PATCH", rf"/api/v1/tasks/{identifier}", self.update_task)
        self.add("POST", rf"/api/v1/tasks/{identifier}/comments", self.add_comment)

    def dispatch(self, request: Request) -> Response:
        try:
            for method, pattern, handler, requires_auth in self.routes:
                match = pattern.fullmatch(request.path)
                if method == request.method and match:
                    actor_id = self._authenticate(request) if requires_auth else None
                    return handler(request, match.groupdict(), actor_id)
            return Response(404, {"error": {"code": "not_found", "message": "Route was not found"}})
        except AppError as exc:
            return Response(
                exc.status,
                {"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
                {"WWW-Authenticate": "Bearer"} if exc.status == 401 else {},
            )
        except Exception:
            return Response(
                500,
                {"error": {"code": "internal_error", "message": "An unexpected server error occurred"}},
            )

    def _authenticate(self, request: Request) -> str:
        authorization = request.headers.get("authorization", "")
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise UnauthorizedError()
        payload = decode_token(token, self.service.settings.token_secret)
        return str(payload["sub"])

    def health(self, _request: Request, _params: dict[str, str], _actor: str | None) -> Response:
        return Response(200, {"data": {"status": "ok", "service": "sprintforge", "version": "1.0.0"}})

    def register(self, request: Request, _params: dict[str, str], _actor: str | None) -> Response:
        return Response(201, {"data": self.service.register(request.json())})

    def login(self, request: Request, _params: dict[str, str], _actor: str | None) -> Response:
        return Response(200, {"data": self.service.login(request.json())})

    def me(self, _request: Request, _params: dict[str, str], actor: str | None) -> Response:
        return Response(200, {"data": {key: self.service.user_by_id(actor)[key] for key in ("id", "name", "email", "created_at")}})  # type: ignore[arg-type]

    def create_project(self, request: Request, _params: dict[str, str], actor: str | None) -> Response:
        return Response(201, {"data": self.service.create_project(actor, request.json())})  # type: ignore[arg-type]

    def list_projects(self, request: Request, _params: dict[str, str], actor: str | None) -> Response:
        page = parse_positive_int(request.query.get("page"), 1, 100_000)
        page_size = parse_positive_int(request.query.get("page_size"), 20, 100)
        include_archived = request.query.get("include_archived", "false").lower() == "true"
        return Response(200, {"data": self.service.list_projects(actor, include_archived=include_archived, page=page, page_size=page_size)})  # type: ignore[arg-type]

    def get_project(self, _request: Request, params: dict[str, str], actor: str | None) -> Response:
        return Response(200, {"data": self.service.get_project(actor, params["id"])})  # type: ignore[arg-type]

    def update_project(self, request: Request, params: dict[str, str], actor: str | None) -> Response:
        return Response(200, {"data": self.service.update_project(actor, params["id"], request.json())})  # type: ignore[arg-type]

    def add_member(self, request: Request, params: dict[str, str], actor: str | None) -> Response:
        return Response(200, {"data": self.service.add_member(actor, params["id"], request.json())})  # type: ignore[arg-type]

    def create_task(self, request: Request, params: dict[str, str], actor: str | None) -> Response:
        return Response(201, {"data": self.service.create_task(actor, params["id"], request.json())})  # type: ignore[arg-type]

    def list_tasks(self, request: Request, params: dict[str, str], actor: str | None) -> Response:
        page = parse_positive_int(request.query.get("page"), 1, 100_000)
        page_size = parse_positive_int(request.query.get("page_size"), 20, 100)
        data = self.service.list_tasks(
            actor, params["id"], status=request.query.get("status"),
            assignee_id=request.query.get("assignee_id"), search=request.query.get("search"),
            page=page, page_size=page_size,
        )
        return Response(200, {"data": data})  # type: ignore[arg-type]

    def get_task(self, _request: Request, params: dict[str, str], actor: str | None) -> Response:
        return Response(200, {"data": self.service.get_task(actor, params["id"])})  # type: ignore[arg-type]

    def update_task(self, request: Request, params: dict[str, str], actor: str | None) -> Response:
        return Response(200, {"data": self.service.update_task(actor, params["id"], request.json())})  # type: ignore[arg-type]

    def add_comment(self, request: Request, params: dict[str, str], actor: str | None) -> Response:
        return Response(201, {"data": self.service.add_comment(actor, params["id"], request.json())})  # type: ignore[arg-type]

    def analytics(self, _request: Request, params: dict[str, str], actor: str | None) -> Response:
        return Response(200, {"data": self.service.analytics(actor, params["id"])})  # type: ignore[arg-type]

