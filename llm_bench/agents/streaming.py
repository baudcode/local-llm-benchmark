"""Read streamed model replies and enforce the task's absolute deadline."""

import http.client
import json
import socket
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator

IDLE_TIMEOUT_S = 900
Delta = Callable[[str, str], None]


class TaskDeadline(TimeoutError):
    """The remaining task time expired while waiting for a model reply."""


def remaining_time(deadline: float | None) -> float:
    if deadline is None:
        return IDLE_TIMEOUT_S
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TaskDeadline("task time limit reached during model request")
    return remaining


def _interrupt_read(response) -> None:
    """Wake a blocking urllib HTTP(S) response read at the task deadline."""
    # urllib wraps the socket in a buffered file. Shutting down the socket
    # wakes the reader without waiting for the buffered file's read lock.
    raw = getattr(getattr(response, "fp", None), "raw", None)
    sock = getattr(raw, "_sock", None)
    if sock is not None:
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def sse_events(response, deadline: float | None) -> Iterator[dict | str]:
    """Decode SSE events, including data split over multiple lines."""
    data = []
    for line in response:
        remaining_time(deadline)
        line = line.decode("utf-8").rstrip("\r\n")
        if line.startswith("data:"):
            data.append(line[5:].removeprefix(" "))
        elif not line and data:
            payload = "\n".join(data)
            data.clear()
            yield "[DONE]" if payload == "[DONE]" else json.loads(payload)
    remaining_time(deadline)
    if data:
        payload = "\n".join(data)
        yield "[DONE]" if payload == "[DONE]" else json.loads(payload)


def _chat_stream(events: Iterator[dict | str], on_delta: Delta) -> dict:
    """Assemble text, reasoning, indexed function-call fragments and final usage."""
    message: dict = {"role": "assistant", "content": ""}
    calls: dict[int, dict] = {}
    result: dict = {}
    finish = None
    done = False
    for event in events:
        if event == "[DONE]":
            done = True
            break
        if not isinstance(event, dict) or event.get("error"):
            raise ValueError("the endpoint returned an invalid Chat Completions stream event")
        for field in ("usage", "timings"):
            if event.get(field) is not None:
                result[field] = event[field]
        for choice in event.get("choices") or []:
            if choice.get("index", 0) != 0:
                continue
            delta = choice.get("delta") or {}
            for field, names in (("content", ("content",)), ("reasoning_content", ("reasoning_content", "reasoning", "thinking"))):
                value = next((delta[name] for name in names if isinstance(delta.get(name), str) and delta[name]), "")
                if value:
                    message[field] = message.get(field, "") + value
                    on_delta(field, value)
            for position, part in enumerate(delta.get("tool_calls") or []):
                index = part.get("index", position)
                call = calls.setdefault(index, {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                if part.get("id") and part["id"] != call["id"]:
                    call["id"] += part["id"]
                for key in ("name", "arguments"):
                    value = (part.get("function") or {}).get(key)
                    if value:
                        call["function"][key] += value
                        on_delta("tool_call", value)
            if choice.get("finish_reason"):
                finish = choice["finish_reason"]
    if not (done or finish):
        raise ValueError("the Chat Completions stream ended before the reply completed")
    if calls:
        message["tool_calls"] = [calls[index] for index in sorted(calls)]
    return result | {"choices": [{"message": message, "finish_reason": finish}]}


def _responses_stream(events: Iterator[dict | str], on_delta: Delta) -> dict:
    """Read live Responses deltas and use the final response for tool calls and usage."""
    for event in events:
        if event == "[DONE]":
            break
        if not isinstance(event, dict):
            raise ValueError("the endpoint returned an invalid Responses stream event")
        kind = event.get("type", "")
        if kind in ("error", "response.failed"):
            raise ValueError("the endpoint returned a failed Responses stream")
        delta = event.get("delta")
        if isinstance(delta, str) and delta:
            if kind == "response.output_text.delta":
                on_delta("content", delta)
            elif "reasoning" in kind:
                on_delta("reasoning_content", delta)
            elif kind == "response.function_call_arguments.delta":
                on_delta("tool_call", delta)
        if kind in ("response.completed", "response.incomplete"):
            return event["response"]
    raise ValueError("the Responses stream ended before the reply completed")


def request_reply(url: str, body: dict, headers: dict, *, deadline: float | None = None,
                  on_delta: Delta | None = None, responses: bool = False, require_stream: bool = False) -> dict:
    """Read an SSE reply when requested, falling back to ordinary JSON when returned.

    The socket timeout limits inactivity, while the independent deadline also
    interrupts a continuously active or silent stream when the task runs out of time.
    Use require_stream for endpoints that mandate SSE but omit its content type.
    """
    if require_stream:
        on_delta = on_delta or (lambda *_: None)
    if on_delta is not None:
        body = body | {"stream": True}
        if not responses:
            body["stream_options"] = {"include_usage": True}
    try:
        return _read_reply(url, body, headers, deadline, on_delta, responses, require_stream)
    except urllib.error.HTTPError as exc:
        if on_delta is None or exc.code not in (400, 422):
            raise
        detail = exc.read().decode(errors="replace")
        exc.close()
        if "stream_options" in detail and "stream_options" in body:
            # Some OpenAI-compatible servers stream deltas but reject this
            # optional usage setting. Request the same stream without it.
            body.pop("stream_options")
            return _read_reply(url, body, headers, deadline, on_delta, responses, require_stream)
        raise ValueError(f"HTTP {exc.code}: {detail[:600]}") from exc


def _read_reply(url: str, body: dict, headers: dict, deadline: float | None,
                on_delta: Delta | None, responses: bool, require_stream: bool) -> dict:
    request = urllib.request.Request(url, json.dumps(body).encode(), headers)
    try:
        with urllib.request.urlopen(request, timeout=min(IDLE_TIMEOUT_S, remaining_time(deadline))) as response:
            timer = None
            if deadline is not None:
                timer = threading.Timer(remaining_time(deadline), _interrupt_read, args=(response,))
                timer.daemon = True
                timer.start()
            try:
                if on_delta is not None and (require_stream or response.headers.get_content_type() == "text/event-stream"):
                    events = sse_events(response, deadline)
                    reply = _responses_stream(events, on_delta) if responses else _chat_stream(events, on_delta)
                else:
                    reply = json.load(response)
                remaining_time(deadline)
                return reply
            finally:
                if timer is not None:
                    timer.cancel()
    except http.client.HTTPException as exc:
        remaining_time(deadline)
        raise ValueError(f"the endpoint interrupted the reply: {exc}") from exc
    except (OSError, ValueError):
        remaining_time(deadline)
        raise
