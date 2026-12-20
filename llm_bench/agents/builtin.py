"""Minimal coding agent for OpenAI-compatible Chat Completions and Responses endpoints.

The agent has the tools ``bash``, ``write_file``, ``edit_file`` and ``finish``,
and it works in one folder. Shell commands run in the harness sandbox.
"""

import json
import math
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from llm_bench.agents.base import MAX_REPLY_TOKENS, PROMPT_MARGIN_TOKENS, Limits, Progress, RunStats, outputs_note
from llm_bench.models import AgentDef, ModelDef, count_tokens
from llm_bench.sandbox import CUT_MARK, Workspace, run_bash

AGENT_VERSION = 7
WARN_REPLIES_LEFT = 10
WARN_SECONDS_LEFT = 180
WARN_BUDGET_SHARE = 0.15
START_CHARS_PER_TOKEN = 2.5
REMOVED_NOTE = "\n(Older steps were removed to save space. Look at the files in the folder to see your progress.)"

SYSTEM_PROMPT = """You are a coding agent. You work alone in one folder on a macOS machine.

The task is in the file INSTRUCTION.md in the current folder. Read it first.

Tools:
- bash: run a shell command in the work folder. Use it to read files, run programs and test your work.
- write_file: write a complete text file. Use it for new files; it is safer than a shell heredoc.
- edit_file: replace one exact piece of text in a file. Use it to change an existing file.
- finish: call it when the task is complete.

Rules:
- Work only in the current folder. You cannot write to other folders.
- Each reply must call one tool. Do not ask questions; no person will answer.
- Check your result before you call finish.
- A long output is cut in the middle, and a TOOL NOTE shows which lines are hidden. The note is not file content. Read the hidden lines with: sed -n '100,180p' FILE
- Do not write a long existing file again from memory. Change it with edit_file.
"""

ENV_NOTE = """
Python: the commands `python` and `python3` are the pinned environment that the instruction describes. You cannot install packages.
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "bash",
            "description": "Run a shell command in the work folder and return its output.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                    "timeout_s": {"type": "integer", "description": "Time limit in seconds, default 120, maximum 900."},
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write a text file. The path is relative to the work folder.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace old_text with new_text in a file. old_text must occur exactly one time in the file.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"}},
                "required": ["path", "old_text", "new_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finish",
            "description": "Stop: the task is complete.",
            "parameters": {"type": "object", "properties": {"summary": {"type": "string"}}},
        },
    },
]

BAD_ARGS = "error: the tool arguments were not valid JSON. The reply was probably cut at the token limit. Send a smaller call, for example edit_file with a short old_text."


def write_file(path: str, content: str, workdir: Path) -> str:
    """Write a file inside the work folder."""
    target = (workdir / path).resolve()
    if not target.is_relative_to(workdir.resolve()):
        return "error: the path is outside the work folder"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content)
    return f"wrote {len(content)} characters to {path}"


def edit_file(path: str, old_text: str, new_text: str, workdir: Path) -> str:
    """Replace one exact occurrence of a text in a file inside the work folder."""
    target = (workdir / path).resolve()
    if not target.is_relative_to(workdir.resolve()):
        return "error: the path is outside the work folder"
    if not target.is_file():
        return f"error: {path} is not a file"
    text = target.read_text()
    count = text.count(old_text) if old_text else 0
    if count != 1:
        return f"error: old_text occurs {count} times in {path}; it must occur exactly one time. Copy it exactly, with its indentation."
    target.write_text(text.replace(old_text, new_text))
    return f"edited {path}"


def call_tool(name: str, args: dict[str, object], space: Workspace) -> str:
    """Execute one tool call."""
    if name == "bash":
        timeout_s = min(int(args.get("timeout_s") or 120), 900)
        return run_bash(str(args.get("command", "")), space, timeout_s)
    if name == "write_file":
        return write_file(str(args.get("path", "")), str(args.get("content", "")), space.workdir)
    if name == "edit_file":
        return edit_file(str(args.get("path", "")), str(args.get("old_text", "")), str(args.get("new_text", "")), space.workdir)
    return f"error: unknown tool {name}"


EXIT_MARK = re.compile(r"\[exit code (-?\d+)\]\s*$")
TIME_MARK = re.compile(r"\[(time limit of \d+ s reached), command stopped\]\s*$")


def describe_call(name: str, args: dict[str, object]) -> str:
    """Build the short text that shows a tool call in the progress output."""
    if name == "bash":
        return f"$ {args.get('command', '')}"
    if name == "write_file":
        return f"write {args.get('path', '')} ({len(str(args.get('content', '')))} characters)"
    if name == "edit_file":
        return f"edit {args.get('path', '')}"
    return name


def describe_result(name: str, result: str) -> tuple[str, bool]:
    """Build the short text that shows a tool result, and say if the tool call was successful."""
    if name != "bash":
        return result.splitlines()[0] if result else "", not result.startswith("error")
    timed_out = TIME_MARK.search(result)
    if timed_out:
        return timed_out.group(1), False
    found = EXIT_MARK.search(result)
    if not found:
        return "no exit code", False
    code = int(found.group(1))
    last = [line.strip() for line in result[: found.start()].splitlines() if line.strip()][-1:]
    return (f"exit {code}", True) if code == 0 else (" · ".join([f"exit {code}", *last]), False)


def history_chars(messages: list[dict[str, object]]) -> int:
    """Return the size of the history as JSON characters."""
    return sum(len(json.dumps(m)) for m in messages)


def shorten_old(messages: list[dict[str, object]], budget: int) -> None:
    """Shorten tool results, tool arguments and replies that are older than the last four messages."""
    for message in messages[2:-4]:
        if history_chars(messages) <= budget:
            return
        content = message.get("content")
        if isinstance(content, str) and len(content) > 400:
            message["content"] = content[:300] + "\n[older text removed]"
        for call in message.get("tool_calls") or []:
            if len(call["function"]["arguments"]) > 600:
                call["function"]["arguments"] = json.dumps({"note": "older arguments removed"})


def drop_oldest(messages: list[dict[str, object]], budget: int) -> None:
    """Remove the oldest steps, each with its tool results, until the history fits."""
    while history_chars(messages) > budget and len(messages) > 8:
        messages.pop(2)
        while len(messages) > 8 and messages[2].get("role") != "assistant":
            messages.pop(2)
        if not str(messages[1]["content"]).endswith(REMOVED_NOTE):
            messages[1]["content"] = str(messages[1]["content"]) + REMOVED_NOTE


def fit_history(messages: list[dict[str, object]], budget: int) -> None:
    """Make the history fit a character budget.

    Args:
        messages: Chat history, changed in place. The first two messages stay.
        budget: Maximum size in JSON characters.
    """
    shorten_old(messages, budget)
    drop_oldest(messages, budget)
    for message in messages[2:]:
        content = message.get("content")
        if history_chars(messages) > budget and isinstance(content, str) and len(content) > 2400:
            message["content"] = content[:1200] + "\n[... removed ...]\n" + content[-1200:]


def chat(model: ModelDef, messages: list[dict[str, object]]) -> dict[str, object]:
    """Request a reply in the agent loop's Chat Completions format."""
    if model.api == "responses":
        return responses(model, messages)
    body = {"model": model.model_id, "messages": messages, "tools": TOOLS, "max_tokens": MAX_REPLY_TOKENS}
    if model.reasoning_effort:
        body["reasoning_effort"] = model.reasoning_effort
    request = urllib.request.Request(model.base_url + "/chat/completions", json.dumps(body).encode(), model.headers())
    with urllib.request.urlopen(request, timeout=900) as response:
        return json.load(response)


def responses(model: ModelDef, messages: list[dict[str, object]]) -> dict[str, object]:
    """Translate the local conversation to stateless Responses requests."""
    items = []
    for message in messages:
        role = message["role"]
        if role == "tool":
            items.append({"type": "function_call_output", "call_id": message["tool_call_id"], "output": message["content"]})
            continue
        if message["content"] or role != "assistant":
            items.append({"role": role, "content": message["content"]})
        for call in message.get("tool_calls", []):
            items.append({"type": "function_call", "call_id": call["id"], **call["function"]})
    body = {
        "model": model.model_id,
        "input": items,
        "tools": [{"type": "function", **tool["function"], "strict": False} for tool in TOOLS],
        "max_output_tokens": MAX_REPLY_TOKENS,
        "store": False,
    }
    if model.reasoning_effort:
        body["reasoning"] = {"effort": model.reasoning_effort}
    request = urllib.request.Request(model.base_url + "/responses", json.dumps(body).encode(), model.headers())
    with urllib.request.urlopen(request, timeout=900) as response:
        reply = json.load(response)
    if not isinstance(reply, dict) or reply.get("error") or not isinstance(reply.get("output"), list):
        raise ValueError("the endpoint returned an invalid Responses result")
    calls = []
    content = []
    for item in reply["output"]:
        if item.get("type") == "function_call":
            call_id, name, arguments = item.get("call_id"), item.get("name"), item.get("arguments")
            if not all(isinstance(value, str) for value in (call_id, name, arguments)) or not call_id:
                raise ValueError("the endpoint returned an invalid function call")
            calls.append({"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments}})
        elif item.get("type") == "message":
            content.extend(part.get("text", "") for part in item.get("content", []) if part.get("type") == "output_text")
    usage = reply.get("usage") or {}
    return {
        "choices": [{"message": {"content": "\n".join(content), "tool_calls": calls}}],
        "usage": {"prompt_tokens": usage.get("input_tokens", 0), "completion_tokens": usage.get("output_tokens", 0)},
        "timings": reply.get("timings"),
    }


def _positive_number(value: object) -> bool:
    return type(value) in (int, float) and value > 0 and math.isfinite(value)


def _record_timings(stats: RunStats, timings: object) -> None:
    """Accumulate the measured phases of a llama.cpp reply when available."""
    if not isinstance(timings, dict):
        return
    prompt_n, prompt_ms = timings.get("prompt_n"), timings.get("prompt_ms")
    if type(prompt_n) is int and prompt_n > 0 and _positive_number(prompt_ms):
        stats.prefill_tokens += prompt_n
        stats.prefill_ms += prompt_ms
    decode_rate, decode_ms = timings.get("predicted_per_second"), timings.get("predicted_ms")
    if _positive_number(decode_rate) and _positive_number(decode_ms):
        # Weight the server's own decode rate by its measured time to preserve its token-count convention.
        stats.decode_tokens += decode_rate * (decode_ms / 1000)
        stats.decode_ms += decode_ms


def parse_args(raw: str) -> dict[str, object] | None:
    """Parse tool arguments; return None when they are not a JSON object."""
    try:
        parsed = json.loads(raw or "{}")
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def handle_reply(message: dict[str, object], messages: list[dict[str, object]], space: Workspace, stats: RunStats, progress: Progress, detail: str) -> bool:
    """Run the tool calls of one reply and report each one. Return True when the agent finished."""
    calls = message.get("tool_calls") or []
    if not calls:
        progress.note(f"reply {stats.steps} has no tool call: {message.get('content') or ''}", warn=True)
        messages.append({"role": "assistant", "content": message.get("content") or ""})
        missing = space.missing_outputs()
        need = f" These answer files do not exist: {', '.join(missing)}." if missing else ""
        messages.append({"role": "user", "content": f"Call a tool. If the task is complete, call finish.{need}"})
        return False
    parsed = [parse_args(call.get("function", {}).get("arguments", "")) for call in calls]
    for call, args in zip(calls, parsed, strict=True):
        if args is None:
            call["function"]["arguments"] = "{}"
    messages.append({"role": "assistant", "content": message.get("content") or "", "tool_calls": calls})
    finished = False
    for call, args in zip(calls, parsed, strict=True):
        name = call.get("function", {}).get("name", "")
        stats.tool_calls += 1
        progress.action(describe_call(name, args or {}), detail)
        if name == "finish":
            missing = space.missing_outputs()
            finished = not missing
            stats.finish_rejections += bool(missing)
            result = "finished" if finished else f"error: the task is not complete. These answer files do not exist: {', '.join(missing)}. Write them, then call finish."
            progress.outcome("finished" if finished else f"refused: these answer files do not exist: {', '.join(missing)}", finished)
        else:
            result = BAD_ARGS if args is None else call_tool(name, args, space)
            stats.cut_outputs += CUT_MARK in result
            progress.outcome(*describe_result(name, result))
        messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": result})
    return finished


def add_user_text(messages: list[dict[str, object]], text: str) -> None:
    """Add a user message, or extend the last message when it is a user message."""
    if messages[-1].get("role") == "user":
        messages[-1]["content"] = f"{messages[-1]['content']}\n{text}"
    else:
        messages.append({"role": "user", "content": text})


def budget_left(limits: Limits, stats: RunStats, seconds: float) -> str:
    """Return what is left of the budget as text when a part of it is almost used, or an empty string.

    The time is almost used when the larger of 3 minutes and 15 % of the time limit is left. The replies are almost
    used when 10 or fewer are left, and the tokens when 15 % or less, or less than two of the largest prompts, are left.
    """
    minutes_left = max(0.0, limits.max_minutes * 60 - seconds) / 60
    replies_left = None if limits.max_steps is None else limits.max_steps - stats.steps
    used = stats.prompt_tokens + stats.completion_tokens
    tokens_left = None if limits.max_tokens is None else max(0, limits.max_tokens - used)
    low = minutes_left * 60 <= max(WARN_SECONDS_LEFT, WARN_BUDGET_SHARE * limits.max_minutes * 60)
    low = low or (replies_left is not None and replies_left <= WARN_REPLIES_LEFT)
    token_window = max(WARN_BUDGET_SHARE * (limits.max_tokens or 0), 2 * stats.max_prompt_tokens)
    low = low or (tokens_left is not None and tokens_left <= token_window)
    if not low:
        return ""
    parts = [f"{max(1, round(minutes_left))} minutes"]
    if replies_left is not None:
        parts.append(f"{replies_left} replies")
    if tokens_left is not None:
        parts.append(f"{tokens_left:,} tokens")
    return " or ".join(parts)


def budget_warning(space: Workspace, left: str) -> str:
    """Build the one-time warning that the budget is almost used."""
    files = f" The task needs these answer files: {', '.join(space.outputs)}." if space.outputs else ""
    return f"Warning: approximately {left} are left.{files} Save your result now, then call finish."


def run_agent(space: Workspace, model: ModelDef, limits: Limits, transcript: Path, progress: Progress) -> RunStats:
    """Run the agent loop until it finishes or a limit is reached.

    Args:
        space: Work folder, Python environment and answer files of the run.
        model: Model whose endpoint gets the requests.
        limits: Time limit, token and reply limits, and context size. The history is kept below the context, with room for one reply.
        transcript: File that gets one JSON line for each reply.
        progress: Receiver of each tool call, its result and each problem.

    Returns:
        Counters of the run.
    """
    max_steps, max_minutes, max_tokens = limits.max_steps, limits.max_minutes, limits.max_tokens
    prompt_target = limits.context_tokens - MAX_REPLY_TOKENS - PROMPT_MARGIN_TOKENS
    stats = RunStats()
    start = time.time()
    messages: list[dict[str, object]] = [
        {"role": "system", "content": SYSTEM_PROMPT + (ENV_NOTE if space.env_dir else "")},
        {"role": "user", "content": f"Work folder: {space.workdir}\nStart with: cat INSTRUCTION.md" + outputs_note(space)},
    ]
    silent = 0
    chars_per_token = START_CHARS_PER_TOKEN
    with transcript.open("w") as log:
        while True:
            if max_steps is not None and stats.steps >= max_steps:
                stats.stop_reason = "max_steps"
                break
            if time.time() - start > max_minutes * 60:
                stats.stop_reason = "time_limit"
                break
            if max_tokens is not None and stats.prompt_tokens + stats.completion_tokens >= max_tokens:
                stats.stop_reason = "token_limit"
                break
            left = "" if stats.budget_warning else budget_left(limits, stats, time.time() - start)
            if left:
                stats.budget_warning = True
                progress.note(f"budget warning sent to the model: approximately {left} are left", warn=True)
                add_user_text(messages, budget_warning(space, left))
            fit_history(messages, int(prompt_target * chars_per_token))
            sent_chars = history_chars(messages)
            try:
                reply = chat(model, messages)
            except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                stats.api_errors += 1
                detail = exc.read().decode(errors="replace")[:600] if isinstance(exc, urllib.error.HTTPError) else ""
                log.write(json.dumps({"api_error": str(exc)[:300], "detail": detail}) + "\n")
                progress.note(f"endpoint error {stats.api_errors} of 5: {str(exc)[:200]}", warn=True)
                if stats.api_errors > 4:
                    stats.stop_reason = "api_error"
                    break
                chars_per_token *= 0.7
                time.sleep(3)
                continue
            stats.steps += 1
            usage = reply.get("usage") or {}
            stats.prompt_tokens += int(usage.get("prompt_tokens", 0))
            stats.max_prompt_tokens = max(stats.max_prompt_tokens, int(usage.get("prompt_tokens", 0)))
            if int(usage.get("prompt_tokens", 0)) > 2000:
                chars_per_token = min(chars_per_token, sent_chars / int(usage["prompt_tokens"]))
            stats.completion_tokens += int(usage.get("completion_tokens", 0))
            _record_timings(stats, reply.get("timings"))
            message = (reply.get("choices") or [{}])[0].get("message") or {}
            before = len(messages)
            done = handle_reply(message, messages, space, stats, progress, f"reply {stats.steps} · prompt {int(usage.get('prompt_tokens', 0)):,} tokens")
            log.write(json.dumps({"step": stats.steps, "reasoning": message.get("reasoning_content"), "new_messages": messages[before:], "usage": usage}) + "\n")
            log.flush()
            if done:
                stats.stop_reason = "finish"
                break
            silent = 0 if message.get("tool_calls") else silent + 1
            if silent >= 3:
                stats.stop_reason = "no_tool_calls"
                break
    stats.seconds = round(time.time() - start, 1)
    return stats


class BuiltinAgent:
    """The agent of the harness."""

    uses_token_and_reply_limits = True

    def __init__(self, definition: AgentDef) -> None:
        self.name = definition.name

    def version(self) -> str:
        """Return the version of the agent loop and its prompt."""
        return str(AGENT_VERSION)

    def overhead_tokens(self, model: ModelDef) -> tuple[int, bool]:
        """Count the system prompt and the tool definitions."""
        return count_tokens(SYSTEM_PROMPT + ENV_NOTE + json.dumps(TOOLS), model)

    def preflight(self, model: ModelDef, probe: Workspace) -> list[str]:
        """Check that the endpoint answers a tool-call request with a tool call."""
        ask = [{"role": "user", "content": "Call the bash tool with the command: echo ok"}]
        try:
            reply = chat(model, ask)
        except (OSError, ValueError) as exc:
            return [f"endpoint: {exc}"]
        if ((reply.get("choices") or [{}])[0].get("message") or {}).get("tool_calls"):
            return []
        return ["endpoint: the model did not answer a tool-call request with a tool call"]

    def run(self, space: Workspace, model: ModelDef, limits: Limits, transcript: Path, progress: Progress) -> RunStats:
        """Run the agent loop."""
        return run_agent(space, model, limits, transcript, progress)
