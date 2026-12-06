"""Helpers that more than one test module uses."""

import json
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from llm_bench.models import ModelDef


def sandbox_works() -> bool:
    """Return True when this process can start the macOS sandbox."""
    try:
        return subprocess.run(["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)", "/usr/bin/true"], capture_output=True).returncode == 0
    except OSError:
        return False


def tool_reply(name: str, args: dict[str, object], prompt_tokens: int) -> dict[str, object]:
    """Build a Chat Completions reply with one tool call."""
    call = {"id": "c1", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
    return {"choices": [{"message": {"role": "assistant", "content": "", "tool_calls": [call]}}], "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": 10}}


class Endpoint:
    """A local HTTP server that gives one fixed chat reply for each request, and counts tokens as 4 characters each."""

    def __init__(self, replies: list[dict[str, object]], context_tokens: int = 0) -> None:
        self.replies = list(replies)
        self.requests: list[dict[str, object]] = []
        endpoint = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path.endswith("/tokenize"):
                    reply = {"tokens": [0] * (len(request["content"]) // 4)}
                else:
                    endpoint.requests.append(request)
                    reply = endpoint.replies.pop(0)
                body = json.dumps(reply).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args: object) -> None:
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.model = ModelDef(name="fake", base_url=f"http://127.0.0.1:{self.server.server_address[1]}/v1", model_id="fake", context_tokens=context_tokens)

    def close(self) -> None:
        """Stop the server."""
        self.server.shutdown()
        self.server.server_close()
