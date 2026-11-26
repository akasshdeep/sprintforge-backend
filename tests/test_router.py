import json
import tempfile
import unittest
from pathlib import Path

from sprintforge.config import Settings
from sprintforge.database import Database
from sprintforge.router import Request, Router
from sprintforge.services import SprintForgeService


class RouterTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        settings = Settings(database_path=Path(self.temp_dir.name) / "router.db", token_secret="router-secret")
        database = Database(settings.database_path)
        database.initialize()
        self.router = Router(SprintForgeService(database, settings))

    def tearDown(self):
        self.temp_dir.cleanup()

    def request(self, method, target, body=None, token=None):
        headers = {"content-type": "application/json"}
        if token:
            headers["authorization"] = f"Bearer {token}"
        return self.router.dispatch(
            Request(method, target, headers, json.dumps(body).encode() if body is not None else b"")
        )

    def test_health_and_authenticated_project_creation(self):
        self.assertEqual(self.request("GET", "/health").status, 200)
        registration = self.request(
            "POST",
            "/api/v1/auth/register",
            {"name": "API User", "email": "api@example.com", "password": "ApiPassword123"},
        )
        self.assertEqual(registration.status, 201)
        token = registration.payload["data"]["access_token"]
        created = self.request(
            "POST",
            "/api/v1/projects",
            {"name": "API Project", "slug": "api-project", "description": "Created via router"},
            token,
        )
        self.assertEqual(created.status, 201)
        listing = self.request("GET", "/api/v1/projects?page=1&page_size=10", token=token)
        self.assertEqual(listing.payload["data"]["total"], 1)

    def test_missing_token_is_rejected(self):
        response = self.request("GET", "/api/v1/projects")
        self.assertEqual(response.status, 401)
        self.assertEqual(response.payload["error"]["code"], "unauthorized")

    def test_invalid_json_is_a_validation_error(self):
        response = self.router.dispatch(
            Request("POST", "/api/v1/auth/register", {"content-type": "application/json"}, b"not-json")
        )
        self.assertEqual(response.status, 422)


if __name__ == "__main__":
    unittest.main()

