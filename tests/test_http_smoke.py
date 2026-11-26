import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from sprintforge.config import Settings
from sprintforge.database import Database
from sprintforge.router import Router
from sprintforge.server import SprintForgeHTTPServer
from sprintforge.services import SprintForgeService


class HTTPSmokeTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        settings = Settings(database_path=Path(self.temp_dir.name) / "http.db", token_secret="http-secret")
        database = Database(settings.database_path)
        database.initialize()
        router = Router(SprintForgeService(database, settings))
        self.server = SprintForgeHTTPServer(("127.0.0.1", 0), router, settings.max_body_bytes)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp_dir.cleanup()

    def test_health_endpoint_over_http(self):
        with urllib.request.urlopen(f"{self.base_url}/health", timeout=3) as response:
            payload = json.loads(response.read())
        self.assertEqual(response.status, 200)
        self.assertEqual(payload["data"]["status"], "ok")


if __name__ == "__main__":
    unittest.main()

