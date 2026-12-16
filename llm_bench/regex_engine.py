"""Regex benchmark evaluation for bre, ere, captures, raw, monitor kinds."""
import json, os, re, resource, shutil, subprocess, sys, tempfile
from pathlib import Path

_GREP = shutil.which("ggrep") or shutil.which("grep") or "grep"
_MAX_PAT = 4096
_TIMEOUT = 1.0
_MON_TIMEOUT = 2.0
_OUT_CAP = 1 << 20
_CAPTURE_KEYS = {"percent", "current", "total", "elapsed", "eta", "rate", "unit"}


def _validate(src):
    if not src:
        return "empty source"
    if len(src) > _MAX_PAT:
        return "pattern exceeds 4096 chars"
    if "\n" in src or "\x00" in src:
        return "embedded newline or NUL"
    return None


def _strip_one_trailing_nl(s):
    return s[:-1] if s.endswith("\n") else s


def _run_grep(src, inp, flags=None):
    cmd = [_GREP] + (flags or []) + ["-e", src]
    try:
        r = subprocess.run(cmd, input=inp.encode("utf-8"), capture_output=True, timeout=_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, "timeout"
    except OSError as e:
        return None, str(e)
    if r.returncode not in (0, 1):
        return None, f"grep error rc={r.returncode}: {r.stderr.decode('utf-8', errors='replace')[:200]}"
    return r, ""


def _eval_bre(src, case):
    inp = case.get("input", "")
    r, err = _run_grep(src, inp, flags=["-o"])
    if err:
        return False, None, err
    out = r.stdout.decode("utf-8", errors="replace")
    out = _strip_one_trailing_nl(out)
    expected = case.get("expected", "")
    return out == expected, out, ""


def _eval_ere(src, case):
    inp = case.get("input", "")
    r, err = _run_grep(src, inp, flags=["-Ex"])
    if err:
        return False, None, err
    actual = r.returncode == 0
    expected = case.get("expected", False)
    return actual == expected, actual, ""


def _worker():
    """Isolated worker: reads JSON from stdin, writes JSON result to stdout."""
    if sys.platform == "linux":
        resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    data = json.loads(sys.stdin.read())
    kind = data["kind"]
    pattern = data["pattern"]
    inp = data["input"]
    try:
        prog = re.compile(pattern)
    except re.error as e:
        print(json.dumps({"error": str(e)}))
        return
    if kind == "captures":
        m = prog.fullmatch(inp)
        if m is None:
            print(json.dumps({"result": None}))
        else:
            gd = m.groupdict()
            filtered = {k: v for k, v in gd.items() if k in _CAPTURE_KEYS}
            print(json.dumps({"result": filtered}))
    elif kind == "raw":
        matches = [m.group() for m in re.finditer(prog, inp)]
        print(json.dumps({"result": matches}))


def _run_python_regex(src, case, kind):
    inp = case.get("input", "")
    payload = json.dumps({"kind": kind, "pattern": src, "input": inp})
    script = os.path.abspath(__file__)
    try:
        r = subprocess.run(
            [sys.executable, "-I", script, "--worker"],
            input=payload.encode("utf-8"), capture_output=True, timeout=_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return False, None, "timeout"
    except OSError as e:
        return False, None, str(e)
    stdout = r.stdout.decode("utf-8", errors="replace")
    if len(stdout) > _OUT_CAP:
        return False, None, "output too large"
    try:
        resp = json.loads(stdout)
    except json.JSONDecodeError:
        return False, None, f"invalid worker output: {stdout[:200]}"
    if "error" in resp:
        return False, None, resp["error"]
    actual = resp.get("result")
    expected = case.get("expected")
    return actual == expected, actual, ""


def _eval_monitor(src, case):
    if not src:
        return False, None, "empty source"
    inp = case.get("input", "")
    expected = case.get("expected")
    try:
        from llm_bench.sandbox import Workspace, sandbox_command, base_env
    except ImportError as e:
        return False, None, f"sandbox import failed: {e}"

    def _preexec():
        if sys.platform == "linux":
            resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
            resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))

    td = None
    try:
        td = tempfile.TemporaryDirectory()
        work = Path(td.name) / "work"
        work.mkdir()
        monitor_path = work / "monitor.py"
        monitor_path.write_text(src, encoding="utf-8")
        cmd = sandbox_command(Workspace(work), ["python3", "-I", "monitor.py"])
        with tempfile.TemporaryFile() as fout, tempfile.TemporaryFile() as ferr:
            r = subprocess.run(
                cmd, input=inp.encode("utf-8"), stdout=fout, stderr=ferr,
                timeout=_MON_TIMEOUT, env=base_env(), cwd=str(work),
                preexec_fn=_preexec,
            )
            if r.returncode != 0:
                ferr.seek(0)
                stderr_text = ferr.read().decode("utf-8", errors="replace")[:400]
                return False, None, f"nonzero returncode {r.returncode}: {stderr_text}"
            fout.seek(0)
            raw_out = fout.read()
    except subprocess.TimeoutExpired:
        return False, None, "timeout"
    except OSError as e:
        return False, None, str(e)
    finally:
        if td:
            td.cleanup()

    if len(raw_out) > _OUT_CAP:
        return False, None, "output too large"
    actual = raw_out.decode("utf-8", errors="replace")
    if expected is None:
        exp_str = ""
    else:
        exp_str = expected + "\n"
    ok = actual == exp_str
    if not ok:
        detail = []
        if actual.endswith("\n") and not exp_str.endswith("\n"):
            detail.append("extra trailing newline")
        elif not actual.endswith("\n") and exp_str.endswith("\n"):
            detail.append("missing trailing newline")
        err = "; ".join(detail) if detail else "output mismatch"
        return False, actual, err
    return True, actual, ""


def evaluate(kind, source, cases):
    """Evaluate *kind* against *source* for each case dict.

    Returns list of (passed, actual, error) aligned with cases.
    """
    if kind not in ("bre", "ere", "captures", "raw", "monitor"):
        return [(False, None, f"unknown kind: {kind}")] * len(cases)
    if kind != "monitor":
        source = _strip_one_trailing_nl(source)
        err = _validate(source)
        if err:
            return [(False, None, err)] * len(cases)
    results = []
    for case in cases:
        if kind == "bre":
            results.append(_eval_bre(source, case))
        elif kind == "ere":
            results.append(_eval_ere(source, case))
        elif kind in ("captures", "raw"):
            results.append(_run_python_regex(source, case, kind))
        elif kind == "monitor":
            results.append(_eval_monitor(source, case))
    return results


if __name__ == "__main__":
    if "--worker" in sys.argv:
        _worker()
