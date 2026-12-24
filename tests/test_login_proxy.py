"""Tests of the local proxy that adds the ChatGPT login of a Codex home to the requests of a sandboxed Codex."""

import base64
import json
import shutil
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from llm_bench import login_proxy, models
from llm_bench.models import DefinitionError


def token(expires_in_s: float) -> str:
    """Build a text with the form of an access token that expires at a known time."""
    payload = base64.urlsafe_b64encode(json.dumps({"exp": int(time.time() + expires_in_s)}).encode()).decode().rstrip("=")
    return f"header.{payload}.signature"


def write_login(home: Path, access_token: str, mode: str = "chatgpt") -> None:
    """Write the login file of a Codex home."""
    home.mkdir(parents=True, exist_ok=True)
    (home / "auth.json").write_text(json.dumps({"auth_mode": mode, "tokens": {"access_token": access_token, "account_id": "acct-1", "refresh_token": "never-sent"}}))


class Upstream:
    """A local server in the place of the ChatGPT backend. It keeps each request and streams a fixed reply."""

    def __init__(self) -> None:
        self.requests: list[dict[str, object]] = []
        upstream = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers["Content-Length"]))
                upstream.requests.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for part in (b"event: a\n\n", b"event: b\n\n"):
                    self.wfile.write(part)
                    self.wfile.flush()

            def log_message(self, *args: object) -> None:
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/backend-api/codex/responses"

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


class LoginTest(unittest.TestCase):
    """Reading of the login file."""

    def setUp(self) -> None:
        self.home = Path(tempfile.mkdtemp(prefix="bench-test-"))
        self.addCleanup(shutil.rmtree, self.home)

    def test_valid_login(self) -> None:
        write_login(self.home, token(3600))
        login = login_proxy.read_login(self.home)
        self.assertEqual(login.account_id, "acct-1")
        self.assertTrue(login.access_token.startswith("header."))

    def test_no_login_file(self) -> None:
        with self.assertRaisesRegex(DefinitionError, "codex login"):
            login_proxy.read_login(self.home)

    def test_api_key_login_is_refused(self) -> None:
        write_login(self.home, token(3600), mode="apikey")
        with self.assertRaisesRegex(DefinitionError, "ChatGPT login"):
            login_proxy.read_login(self.home)

    def test_expired_login_tells_the_user_to_start_codex(self) -> None:
        write_login(self.home, token(-60))
        with self.assertRaisesRegex(DefinitionError, "expired"):
            login_proxy.read_login(self.home)


class ProxyTest(unittest.TestCase):
    """Requests through the proxy."""

    def setUp(self) -> None:
        self.home = Path(tempfile.mkdtemp(prefix="bench-test-"))
        self.addCleanup(shutil.rmtree, self.home)
        write_login(self.home, token(3600))
        self.upstream = Upstream()
        self.addCleanup(self.upstream.close)
        self.proxy = login_proxy.LoginProxy(self.home, self.upstream.url)
        self.addCleanup(self.proxy.close)

    def post(self, url: str, headers: dict[str, str] | None = None) -> tuple[int, bytes]:
        request = urllib.request.Request(url, b'{"model": "m"}', {"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()

    def test_base_url_is_local_and_has_a_secret_part(self) -> None:
        self.assertRegex(self.proxy.base_url, r"^http://127\.0\.0\.1:\d+/[A-Za-z0-9_-]{20,}/v1$")

    def test_request_gets_the_login_and_the_reply_comes_back(self) -> None:
        status, body = self.post(self.proxy.base_url + "/responses", {"Authorization": "Bearer from-the-sandbox", "originator": "codex_exec"})
        self.assertEqual((status, body), (200, b"event: a\n\nevent: b\n\n"))
        sent = self.upstream.requests[0]
        self.assertEqual(sent["path"], "/backend-api/codex/responses")
        self.assertEqual(sent["body"], b'{"model": "m"}')
        self.assertTrue(sent["headers"]["authorization"].startswith("Bearer header."))
        self.assertEqual(sent["headers"]["chatgpt-account-id"], "acct-1")
        self.assertEqual(sent["headers"]["originator"], "codex_exec")
        self.assertNotIn("never-sent", json.dumps(sent["headers"]))

    def test_login_file_is_read_again_for_each_request(self) -> None:
        self.post(self.proxy.base_url + "/responses")
        write_login(self.home, "new." + token(3600))
        self.post(self.proxy.base_url + "/responses")
        first, second = (request["headers"]["authorization"] for request in self.upstream.requests)
        self.assertNotEqual(first, second)
        self.assertTrue(second.startswith("Bearer new."))

    def test_other_paths_are_refused(self) -> None:
        root = self.proxy.base_url.rsplit("/", 2)[0]
        for url in (f"{root}/wrong-secret/v1/responses", self.proxy.base_url + "/models", self.proxy.base_url.removesuffix("/v1") + "/tokenize"):
            self.assertEqual(self.post(url)[0], 404, url)
        self.assertEqual(self.upstream.requests, [])

    def test_upstream_that_is_down_gives_an_error_reply(self) -> None:
        self.upstream.close()
        status, body = self.post(self.proxy.base_url + "/responses")
        self.assertEqual(status, 502)
        self.assertIn(b"upstream", body)


class DefinitionTest(unittest.TestCase):
    """Model definitions that use a Codex login."""

    TEXT = '[models.astra]\ncodex_login = "~/.codex"\nmodel_id = "gpt-6.2-astra"\ncontext_tokens = 272000\nagent = "codex"\n'

    def test_login_model(self) -> None:
        model = models.parse_definitions(self.TEXT).model("astra")
        self.assertEqual(model.codex_login, str(Path.home() / ".codex"))
        self.assertEqual(model.base_url, "")

    def test_login_model_needs_the_context_size(self) -> None:
        with self.assertRaisesRegex(DefinitionError, "context_tokens"):
            models.parse_definitions(self.TEXT.replace("context_tokens = 272000\n", ""))

    def test_login_model_needs_responses_for_builtin_agent(self) -> None:
        with self.assertRaisesRegex(DefinitionError, "responses"):
            models.parse_definitions(self.TEXT.replace('agent = "codex"\n', ""))
        model = models.parse_definitions(self.TEXT.replace('agent = "codex"', 'agent = "builtin"\napi = "responses"')).model("astra")
        self.assertEqual(model.agent, "builtin")

    def test_login_and_endpoint_do_not_go_together(self) -> None:
        with self.assertRaisesRegex(DefinitionError, "base_url"):
            models.parse_definitions(self.TEXT + 'base_url = "http://h/v1"\n')

    def test_with_endpoint_gives_the_proxy_address_to_a_login_model(self) -> None:
        home = Path(tempfile.mkdtemp(prefix="bench-test-"))
        self.addCleanup(shutil.rmtree, home)
        write_login(home, token(3600))
        model = models.ModelDef(name="astra", base_url="", model_id="gpt-6.2-astra", context_tokens=272000, agent="codex", codex_login=str(home))
        served = login_proxy.with_endpoint(model)
        self.assertRegex(served.base_url, r"^http://127\.0\.0\.1:\d+/")
        plain = models.ModelDef(name="local", base_url="http://h/v1", model_id="local")
        self.assertIs(login_proxy.with_endpoint(plain), plain)


if __name__ == "__main__":
    unittest.main()
