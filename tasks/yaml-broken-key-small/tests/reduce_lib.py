"""Text-level reduction of a large yaml task: keep whole blocks, remove whole blocks.

Each kept block is copied line by line from the large file. A comment changes
only where the caller gives a replacement, because it named a removed service.
"""

import re
from dataclasses import dataclass, field

ENTRY = re.compile(r"^  ([^ #][^:]*):")
TOP_KEY = re.compile(r"^([A-Za-z_][A-Za-z_0-9]*):")
SPLIT_MAPPINGS = ("env_vars", "overrides", "application_env_vars")


@dataclass
class Block:
    """One entry with the comment lines and blank lines in front of it."""

    key: str
    leading: list[str]
    body: list[str]
    extra: dict[str, str] = field(default_factory=dict)


def app_name(module: str, instance: str | None) -> str:
    """Application name of a matrix entry (RULES.md section 2)."""
    if instance:
        return instance
    parts = module.split(".")
    return f"{parts[-3]}_{parts[-2]}"


def block_app(block: Block) -> str:
    """Application name of a matrix block."""
    return app_name(block.key, block.extra.get("instance"))


def split_list(lines: list[str]) -> tuple[list[str], list[Block]]:
    """Split a `services:` list file into its head and one block for each `- name:` entry."""
    start = next(i for i, line in enumerate(lines) if line.startswith("services:"))
    head, blocks, pending, current = lines[: start + 1], [], [], None
    for line in lines[start + 1 :]:
        if line.startswith("  - name:"):
            current = Block(key=line.split("name:")[1].strip(), leading=pending, body=[line])
            blocks.append(current)
            pending = []
        elif line.strip() == "" or line.startswith("  #"):
            pending.append(line)
            current = None
        else:
            assert current is not None, line
            current.body.append(line)
            if "instance_name:" in line:
                current.extra["instance"] = line.split("instance_name:")[1].strip()
    assert not [line for line in pending if line.strip()], pending
    return head, blocks


def split_top(lines: list[str]) -> list[Block]:
    """Split an environment file into its top-level keys, each with its leading comment."""
    keys = [i for i, line in enumerate(lines) if TOP_KEY.match(line)]
    blocks: list[Block] = []
    body_start = 0
    for i in keys:
        lead_start = i
        while lead_start > body_start and (lines[lead_start - 1].strip() == "" or lines[lead_start - 1].startswith("#")):
            lead_start -= 1
        if blocks:
            blocks[-1].body = lines[body_start:lead_start]
        blocks.append(Block(key=TOP_KEY.match(lines[i]).group(1), leading=lines[lead_start:i], body=[]))
        body_start = i
    blocks[-1].body = lines[body_start:]
    return blocks


def split_entries(body: list[str]) -> tuple[str, list[Block], list[str]]:
    """Split the body of a top-level mapping into its key line, its entries and the trailing lines."""
    blocks, pending, current = [], [], None
    for line in body[1:]:
        match = ENTRY.match(line)
        if match:
            current = Block(key=match.group(1), leading=pending, body=[line])
            blocks.append(current)
            pending = []
        elif line.strip() == "" or line.startswith("  #"):
            pending.append(line)
            current = None
        else:
            assert current is not None, line
            current.body.append(line)
    return body[0], blocks, pending


def tidy(lines: list[str]) -> str:
    """Join lines. Collapse runs of blank lines and remove a blank line after a mapping key line."""
    out: list[str] = []
    for line in lines:
        if line.strip() == "" and out and (out[-1].strip() == "" or re.match(r"^[A-Za-z_]+:\s*$", out[-1])):
            continue
        out.append(line)
    while out and out[-1].strip() == "":
        out.pop()
    return "\n".join(out) + "\n"


def reduce_matrix(text: str, keep: list[str], head_edits: dict[str, str], comments: dict[str, list[str]]) -> tuple[str, list[str]]:
    """Keep the matrix entries of the applications in `keep`.

    Args:
        text: The large matrix.
        keep: Application names of the entries to keep.
        head_edits: Line of the head comment -> its replacement.
        comments: Application name -> replacement for the comment in front of its entry.

    Returns:
        The reduced text and the module paths of the kept entries.
    """
    head, blocks = split_list(text.splitlines())
    for old, new in head_edits.items():
        assert sum(old in line for line in head) == 1, old
        head = [line.replace(old, new) for line in head]
    out, modules, seen = list(head), [], set()
    for block in blocks:
        name = block_app(block)
        if name not in keep:
            continue
        seen.add(name)
        modules.append(block.key)
        out += comments.get(name, block.leading) + block.body
    assert seen == set(keep), set(keep) - seen
    assert set(comments) <= seen, set(comments) - seen
    return tidy(out), modules


def reduce_catalog(text: str, modules: list[str]) -> tuple[str, dict[str, list[str]]]:
    """Keep the catalog entries of `modules`. Returns the text and the deployment names of each module."""
    head, blocks = split_list(text.splitlines())
    out, classes = list(head), {}
    for block in blocks:
        if block.key in modules:
            out += block.leading + block.body
            classes[block.key] = [line.split("name:")[1].strip() for line in block.body if line.startswith("      - name:")]
    return tidy(out), classes


def kept_apps(matrix_text: str, catalog_text: str, keep: list[str]) -> dict[str, list[str]]:
    """Kept application name -> its deployment names (empty for a service that the catalog does not have)."""
    _, blocks = split_list(matrix_text.splitlines())
    _, classes = reduce_catalog(catalog_text, [block.key for block in blocks])
    return {block_app(block): classes.get(block.key, []) for block in blocks if block_app(block) in keep}


def reduce_env(
    text: str,
    apps: dict[str, list[str]],
    drop_vars: set[str],
    top_comments: dict[str, list[str]],
    entry_comments: dict[str, list[str]],
) -> tuple[str, dict[str, list[str]]]:
    """Reduce one environment file.

    An `overrides` entry stays when its key names a deployment of a kept application (a bare key:
    a deployment name of a kept application). An `application_env_vars` block stays when its key
    is a kept application. The environment does not matter here, so that a key that is a fault
    in this environment stays a fault.

    Args:
        text: The large environment file.
        apps: Kept application name -> its deployment names.
        drop_vars: Names in the top-level `env_vars` that belong to removed services.
        top_comments: Top-level key -> replacement for its leading comment.
        entry_comments: Entry key in `overrides` -> replacement for its leading comment.

    Returns:
        The reduced text, and the removed entry keys of each top-level mapping.
    """
    classes = {name for names in apps.values() for name in names}

    def keeps(section: str, key: str) -> bool:
        if section == "env_vars":
            return key not in drop_vars
        if section == "application_env_vars":
            return key in apps
        if "/" in key:
            app, deployment = key.split("/", 1)
            return app in apps and deployment in apps[app]
        return key in classes

    out: list[str] = []
    dropped: dict[str, list[str]] = {}
    used = set()
    for top in split_top(text.splitlines()):
        out += top_comments.get(top.key, top.leading)
        used.add(top.key)
        if top.key not in SPLIT_MAPPINGS:
            out += top.body
            continue
        head, entries, trailing = split_entries(top.body)
        out.append(head)
        for entry in entries:
            if not keeps(top.key, entry.key):
                dropped.setdefault(top.key, []).append(entry.key)
                continue
            used.add(entry.key)
            out += entry_comments.get(entry.key, entry.leading) + entry.body
        out += trailing
    assert (set(top_comments) | set(entry_comments)) <= used, (set(top_comments) | set(entry_comments)) - used
    assert drop_vars <= set(dropped.get("env_vars", [])), drop_vars - set(dropped.get("env_vars", []))
    return tidy(out), dropped
