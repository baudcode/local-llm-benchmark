"""Check public benchmark artifacts before sharing them."""

import re
import subprocess
import sys

RULES = {
    "local path": r"(?i)/(?:mnt|home|media|Users|Volumes|root|run/user)/|[A-Z]:[\\/]+Users[\\/]",
    "private network": r'(?<!version = ")(?<!cu12-)\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))(?:\.\d{1,3}){2}\b',
    "credential": r"""(?i)\b(?:api[_-]?key|password|access_token|secret|authorization)["']?\s*[:=]\s*\S|Bearer\s+\S+|-----BEGIN [\w ]*PRIVATE KEY|\b(?:ghp_|github_pat_|hf_|sk-)[\w-]{16,}""",
    "sensitive URL": r"""https?://[^\s'"]*(?:@|[?#](?!download=1(?:\s|$)))""",
    "non-local endpoint": r"""(?i)\bbase_url\s*=\s*["'](?!https?://(?:127\.0\.0\.1|localhost|\[::1\])[:/])""",
    "email": r"[\w.+-]+@(?!users\.noreply\.github\.com\b)[\w.-]+\.\w+",
}
PATTERNS = {name: re.compile(pattern) for name, pattern in RULES.items()}


def findings(content: str):
    for number, line in enumerate(content.splitlines(), 1):
        for name, pattern in PATTERNS.items():
            if pattern.search(line):
                yield f"line {number} ({name})"


def git(*args):
    return subprocess.check_output(["git", *args], text=True)


def check(revisions: str) -> bool:
    clean = True
    for commit in git("rev-list", revisions).splitlines():
        changes = git("diff-tree", "--root", "-m", "-r", "--no-commit-id", "--name-only", "-z",
                      "--diff-filter=AMT", commit, "--", "config", "docs/results", "docs/leaderboard.md")
        if not changes:
            continue
        metadata = git("show", "-s", "--format=%ae%n%ce%n%B", commit)
        files = {"commit metadata": metadata}
        for path in changes.rstrip("\0").split("\0"):
            files[path] = git("show", f"{commit}:{path}")
        for path, content in files.items():
            for issue in findings(content):
                print(f"{commit[:10]} {path}: {issue}", file=sys.stderr)
                clean = False
    return clean


if __name__ == "__main__":
    sys.exit(0 if check(sys.argv[1]) else 1)
