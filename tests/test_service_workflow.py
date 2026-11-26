import tempfile
import unittest
from pathlib import Path

from sprintforge.config import Settings
from sprintforge.database import Database
from sprintforge.errors import ConflictError, ForbiddenError
from sprintforge.services import SprintForgeService


class ServiceWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        settings = Settings(database_path=Path(self.temp_dir.name) / "test.db", token_secret="test-secret")
        database = Database(settings.database_path)
        database.initialize()
        self.service = SprintForgeService(database, settings)
        self.owner = self.service.register(
            {"name": "Project Owner", "email": "owner@example.com", "password": "OwnerPass123"}
        )["user"]
        self.member = self.service.register(
            {"name": "Team Member", "email": "member@example.com", "password": "MemberPass123"}
        )["user"]

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_complete_project_task_comment_and_analytics_workflow(self):
        project = self.service.create_project(
            self.owner["id"],
            {"slug": "launch-api", "name": "Launch API", "description": "Release planning"},
        )
        membership = self.service.add_member(
            self.owner["id"], project["id"], {"email": self.member["email"], "role": "contributor"}
        )
        self.assertEqual(len(membership["members"]), 2)

        task = self.service.create_task(
            self.member["id"],
            project["id"],
            {
                "title": "Publish API documentation",
                "priority": "high",
                "assignee_id": self.member["id"],
                "due_date": "2030-01-15",
            },
        )
        updated = self.service.update_task(
            self.member["id"], task["id"], {"version": task["version"], "status": "done"}
        )
        self.assertEqual(updated["status"], "done")
        self.assertEqual(updated["version"], 2)

        comment = self.service.add_comment(
            self.owner["id"], task["id"], {"body": "Reviewed and approved."}
        )
        self.assertEqual(comment["author_name"], "Project Owner")

        detail = self.service.get_task(self.member["id"], task["id"])
        self.assertEqual(len(detail["comments"]), 1)
        analytics = self.service.analytics(self.owner["id"], project["id"])
        self.assertEqual(analytics["total_tasks"], 1)
        self.assertEqual(analytics["completion_percent"], 100.0)

    def test_viewer_cannot_create_tasks(self):
        project = self.service.create_project(
            self.owner["id"], {"slug": "view-only", "name": "View Only", "description": ""}
        )
        self.service.add_member(
            self.owner["id"], project["id"], {"email": self.member["email"], "role": "viewer"}
        )
        with self.assertRaises(ForbiddenError):
            self.service.create_task(self.member["id"], project["id"], {"title": "Not allowed"})

    def test_optimistic_concurrency_rejects_stale_update(self):
        project = self.service.create_project(
            self.owner["id"], {"slug": "versioned", "name": "Versioned Project", "description": ""}
        )
        self.service.update_project(
            self.owner["id"], project["id"], {"version": 1, "description": "First change"}
        )
        with self.assertRaises(ConflictError):
            self.service.update_project(
                self.owner["id"], project["id"], {"version": 1, "description": "Stale change"}
            )


if __name__ == "__main__":
    unittest.main()

