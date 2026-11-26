from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .router import Request, Response, Router


class SprintForgeHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: tuple[str, int], router: Router, max_body_bytes: int):
        self.router = router
        self.max_body_bytes = max_body_bytes
        super().__init__(address, SprintForgeRequestHandler)


class SprintForgeRequestHandler(BaseHTTPRequestHandler):
    server: SprintForgeHTTPServer
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:  # noqa: N802
        self._handle()

    def do_POST(self) -> None:  # noqa: N802
        self._handle()

    def do_PATCH(self) -> None:  # noqa: N802
        self._handle()

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._write(Response(204, {}))

    def _handle(self) -> None:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length > self.server.max_body_bytes:
            self._write(Response(413, {"error": {"code": "payload_too_large", "message": "Request body is too large"}}))
            return
        body = self.rfile.read(content_length) if content_length else b""
        request = Request(
            method=self.command,
            target=self.path,
            headers={key.lower(): value for key, value in self.headers.items()},
            body=body,
        )
        self._write(self.server.router.dispatch(request))

    def _write(self, response: Response) -> None:
        body = b"" if response.status == 204 else response.to_json_bytes()
        self.send_response(response.status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, OPTIONS")
        for key, value in response.headers.items():
            self.send_header(key, value)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        print(f"{self.address_string()} - {format % args}")


def serve(router: Router, host: str, port: int, max_body_bytes: int) -> SprintForgeHTTPServer:
    server = SprintForgeHTTPServer((host, port), router, max_body_bytes)
    print(f"SprintForge listening on http://{host}:{server.server_address[1]}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Shutting down SprintForge")
    finally:
        server.server_close()
    return server

