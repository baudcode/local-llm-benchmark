"""Local proxy that lets a sandboxed Codex use the ChatGPT login of a Codex home.

The login stays out of the sandbox: Codex in the sandbox sends its requests to this proxy with no
credentials, and the proxy adds them and sends the request to the ChatGPT backend. The proxy reads
the login file for each request and never writes it, so the login of the user stays as it is.
"""

import base64
import dataclasses
import http.client
import json
import secrets
import threading
import time
import urllib.parse
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from llm_bench.models import DefinitionError, ModelDef

UPSTREAM = "https://chatgpt.com/backend-api/codex/responses"
UPSTREAM_TIMEOUT_S = 900
DROPPED_REQUEST_HEADERS = {"host", "authorization", "content-length", "connection", "chatgpt-account-id"}
DROPPED_REPLY_HEADERS = {"transfer-encoding", "connection", "content-length", "set-cookie"}
CHUNK = 65536


@dataclass(frozen=True)
class Login:
    """Credentials of a ChatGPT login."""

    access_token: str
    account_id: str


def _expiry(access_token: str) -> float:
    """Return the expiry time of an access token, or 0 when the token does not give one."""
    try:
        payload = access_token.split(".")[1]
        return float(json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))["exp"])
    except (IndexError, ValueError, KeyError, TypeError):
        return 0.0


def read_login(home: Path) -> Login:
    """Read the ChatGPT login of a Codex home.

    Args:
        home: Codex home folder, usually ``~/.codex``.

    Returns:
        The access token and the account id.

    Raises:
        DefinitionError: No login, a login with an API key, or an expired login.
    """
    path = home / "auth.json"
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise DefinitionError(f"no Codex login in {path}. Run `codex login` first.") from exc
    tokens = data.get("tokens") or {}
    if data.get("auth_mode") != "chatgpt" or not tokens.get("access_token") or not tokens.get("account_id"):
        raise DefinitionError(f"{path} has no ChatGPT login. For an API key, use base_url and api_key_env in models.toml.")
    expiry = _expiry(tokens["access_token"])
    if expiry and expiry < time.time():
        raise DefinitionError(f"the Codex login in {path} is expired. Start `codex` one time; it renews the login.")
    return Login(access_token=tokens["access_token"], account_id=tokens["account_id"])


class LoginProxy:
    """A server on 127.0.0.1 that forwards ``POST <secret>/v1/responses`` to the ChatGPT backend with the login."""

    def __init__(self, home: Path, upstream: str = UPSTREAM) -> None:
        """Start the proxy.

        Args:
            home: Codex home folder whose login the requests get.
            upstream: URL that gets the requests.
        """
        read_login(home)
        self.home = home
        self.upstream = urllib.parse.urlsplit(upstream)
        self.secret = secrets.token_urlsafe(24)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}/{self.secret}/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        """Stop the proxy."""
        self.server.shutdown()
        self.server.server_close()

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        """Build the request handler of this proxy."""
        proxy = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self.send_error(404)

            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                if self.path != f"/{proxy.secret}/v1/responses":
                    self.send_error(404)
                    return
                try:
                    proxy.forward(self, body)
                except (BrokenPipeError, ConnectionResetError):
                    return
                except (OSError, http.client.HTTPException, DefinitionError) as exc:
                    self.send_error(502, explain=f"upstream error: {exc}")

            def log_message(self, *args: object) -> None:
                return

        return Handler

    def forward(self, handler: BaseHTTPRequestHandler, body: bytes) -> None:
        """Send one request to the upstream with the login, and stream the reply back."""
        login = read_login(self.home)
        headers = {name: value for name, value in handler.headers.items() if name.lower() not in DROPPED_REQUEST_HEADERS}
        headers |= {"Authorization": f"Bearer {login.access_token}", "chatgpt-account-id": login.account_id, "Content-Length": str(len(body))}
        connect = http.client.HTTPSConnection if self.upstream.scheme == "https" else http.client.HTTPConnection
        connection = connect(self.upstream.netloc, timeout=UPSTREAM_TIMEOUT_S)
        try:
            connection.request("POST", self.upstream.path, body, headers)
            reply = connection.getresponse()
            handler.send_response(reply.status)
            for name, value in reply.getheaders():
                if name.lower() not in DROPPED_REPLY_HEADERS:
                    handler.send_header(name, value)
            handler.send_header("Connection", "close")
            handler.end_headers()
            while chunk := reply.read1(CHUNK):
                handler.wfile.write(chunk)
                handler.wfile.flush()
        finally:
            connection.close()


def with_endpoint(model: ModelDef) -> ModelDef:
    """Give a model that uses a Codex login the address of a new local proxy. Other models stay as they are.

    The proxy runs in a background thread until the process stops.
    """
    if not model.codex_login:
        return model
    return dataclasses.replace(model, base_url=LoginProxy(Path(model.codex_login)).base_url)
