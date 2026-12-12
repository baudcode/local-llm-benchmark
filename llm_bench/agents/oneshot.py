"""Agent with no tools: one request, and the files of the reply go to the work folder.

The prompt holds INSTRUCTION.md and the small text files of the work folder. The model
replies with the complete content of each file that it writes. The agent cannot run
commands, so it fits only tasks that the model can do from the given files. Use it for
models that cannot make tool calls.
"""

import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from llm_bench.agents.base import Limits, Progress, Reserve, RunStats, outputs_note
from llm_bench.agents.builtin import _record_timings, write_file
from llm_bench.models import AgentDef, ModelDef, count_tokens
from llm_bench.sandbox import Workspace

AGENT_VERSION = 1
RESERVE = Reserve(reply=2048, work=0, margin=256)
MAX_FILE_CHARS = 20_000
CHARS_PER_TOKEN = 2.5

SYSTEM_PROMPT = """You are a coding assistant. You cannot run commands. You get a task and the files of a folder, and you reply one time.

Write each file that you create or change in this format, with the complete content of the file:

FILE: path/relative/to/the/folder
```
complete file content
```

Rules:
- Write the complete content of each file, not only the changed lines.
- Use paths relative to the folder. Do not write files that do not change.
- No person will answer questions. Give your best answer in this one reply.
"""

FILE_BLOCK = re.compile(r"FILE:\s*[*`]*([^\s*`]+)[*`]*[^\n]*\n+```[^\n]*\n(.*?)\n```", re.DOTALL)
CODE_BLOCK = re.compile(r"```[^\n]*\n(.*?)\n```", re.DOTALL)


def folder_text(workdir: Path, budget_chars: int) -> tuple[str, list[str]]:
    """Return the text files of the work folder as prompt text, and the names of the files that were left out.

    Args:
        workdir: Work folder of the run.
        budget_chars: Maximum number of characters of all files together.
    """
    parts, left_out, used = [], [], 0
    for path in sorted(p for p in workdir.rglob("*") if p.is_file()):
        name = path.relative_to(workdir).as_posix()
        if name == "INSTRUCTION.md" or any(part.startswith(".") for part in path.relative_to(workdir).parts):
            continue
        try:
            text = path.read_text()
        except (UnicodeDecodeError, OSError):
            left_out.append(name)
            continue
        if len(text) > MAX_FILE_CHARS or used + len(text) > budget_chars:
            left_out.append(name)
            continue
        used += len(text)
        parts.append(f"FILE: {name}\n```\n{text}\n```")
    return "\n\n".join(parts), left_out


def build_prompt(space: Workspace, limits: Limits) -> str:
    """Build the one user message: the instruction, the folder files and the answer files."""
    instruction = (space.workdir / "INSTRUCTION.md").read_text()
    budget = int((limits.context_tokens - RESERVE.reply - RESERVE.margin) * CHARS_PER_TOKEN) - len(SYSTEM_PROMPT) - len(instruction)
    files, left_out = folder_text(space.workdir, max(budget, 0))
    listed = "\n".join(p.relative_to(space.workdir).as_posix() for p in sorted(space.workdir.rglob("*")) if p.is_file())
    sections = [f"# Task\n\n{instruction}", f"# Files of the folder\n\n{listed}"]
    if files:
        sections.append(f"# File contents\n\n{files}")
    if left_out:
        sections.append(f"These files are not shown because they are too large or not text: {', '.join(left_out)}")
    return "\n\n".join(sections) + outputs_note(space)


def reply_files(content: str, outputs: tuple[str, ...]) -> list[tuple[str, str]]:
    """Find the files of a reply.

    Args:
        content: Text of the reply.
        outputs: Answer files of the task. When the reply has no ``FILE:`` line, the task has one answer
            file and the reply has a code block, the last code block is that file.

    Returns:
        Path and content of each file, in the order of the reply.
    """
    found = [(path, text + "\n") for path, text in FILE_BLOCK.findall(content)]
    if found or len(outputs) != 1:
        return found
    blocks = CODE_BLOCK.findall(content)
    return [(outputs[0], blocks[-1] + "\n")] if blocks else []


def chat(model: ModelDef, messages: list[dict[str, object]]) -> dict[str, object]:
    """Request one Chat Completions reply without tools."""
    body = {"model": model.model_id, "messages": messages, "max_tokens": RESERVE.reply}
    if model.reasoning_effort:
        body["reasoning_effort"] = model.reasoning_effort
    request = urllib.request.Request(model.base_url + "/chat/completions", json.dumps(body).encode(), model.headers())
    with urllib.request.urlopen(request, timeout=900) as response:
        return json.load(response)


def run_once(space: Workspace, model: ModelDef, limits: Limits, transcript: Path, progress: Progress) -> RunStats:
    """Send the task in one request and write the files of the reply.

    Args:
        space: Work folder and answer files of the run.
        model: Model whose endpoint gets the request.
        limits: Only the context size is used; the folder files are cut to fit it.
        transcript: File that gets one JSON line with the request and the reply.
        progress: Receiver of each written file and each problem.

    Returns:
        Counters of the run. ``tool_calls`` counts the written files.
    """
    stats = RunStats()
    start = time.time()
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": build_prompt(space, limits)}]
    with transcript.open("w") as log:
        try:
            reply = chat(model, messages)
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            stats.api_errors = 1
            stats.stop_reason = "api_error"
            detail = exc.read().decode(errors="replace")[:600] if isinstance(exc, urllib.error.HTTPError) else ""
            log.write(json.dumps({"api_error": str(exc)[:300], "detail": detail}) + "\n")
            progress.note(f"endpoint error: {str(exc)[:200]}", warn=True)
            stats.seconds = round(time.time() - start, 1)
            return stats
        stats.steps = 1
        usage = reply.get("usage") or {}
        stats.prompt_tokens = stats.max_prompt_tokens = int(usage.get("prompt_tokens", 0))
        stats.completion_tokens = int(usage.get("completion_tokens", 0))
        _record_timings(stats, reply.get("timings"))
        message = (reply.get("choices") or [{}])[0].get("message") or {}
        content = message.get("content") or ""
        detail = f"reply 1 · prompt {stats.prompt_tokens:,} tokens"
        files = reply_files(content, space.outputs)
        if not files:
            progress.note(f"the reply has no files: {content[:300]}", warn=True)
        for path, text in files:
            stats.tool_calls += 1
            progress.action(f"write {path} ({len(text)} characters)", detail)
            result = write_file(path, text, space.workdir)
            progress.outcome(result, not result.startswith("error"))
        log.write(json.dumps({"step": 1, "messages": messages, "reply": content, "reasoning": message.get("reasoning_content"), "usage": usage}) + "\n")
    missing = space.missing_outputs()
    stats.stop_reason = "missing_outputs" if missing else "finish"
    if missing:
        progress.note(f"these answer files do not exist: {', '.join(missing)}", warn=True)
    stats.seconds = round(time.time() - start, 1)
    return stats


class OneshotAgent:
    """Agent without tools for models that cannot make tool calls."""

    reserve = RESERVE
    preflight_need = "the model must answer with text"

    def __init__(self, definition: AgentDef) -> None:
        self.name = definition.name

    def version(self) -> str:
        """Return the version of the prompt and the reply format."""
        return str(AGENT_VERSION)

    def overhead_tokens(self, model: ModelDef) -> tuple[int, bool]:
        """Count the system prompt."""
        return count_tokens(SYSTEM_PROMPT, model)

    def preflight(self, model: ModelDef, probe: Workspace) -> list[str]:
        """Check that the endpoint answers a plain chat request with text."""
        try:
            reply = chat(model, [{"role": "user", "content": "Reply with the word: ok"}])
        except (OSError, ValueError) as exc:
            return [f"endpoint: {exc}"]
        if ((reply.get("choices") or [{}])[0].get("message") or {}).get("content"):
            return []
        return ["endpoint: the model did not answer a chat request with text"]

    def run(self, space: Workspace, model: ModelDef, limits: Limits, transcript: Path, progress: Progress) -> RunStats:
        """Send the task one time and write the files of the reply."""
        return run_once(space, model, limits, transcript, progress)
