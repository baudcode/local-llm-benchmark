#!/usr/bin/env python3
"""Grader for CORDIC design."""
import sys, os, re, json, math, random, subprocess, tempfile
from pathlib import Path


def _emit(checks, metrics, points):
    result = {"checks": checks, "metrics": metrics, "points": points,
              "score": metrics["gates"]}
    out = json.dumps(result)
    print(out)
    rf = os.environ.get("RESULT_FILE")
    if rf:
        Path(rf).write_text(out)


def _safe_int(v):
    try:
        return int(v)
    except (ValueError, TypeError):
        return None


def _check_val(v, expected, tol=5):
    n = _safe_int(v)
    if n is None:
        return False
    return abs(n - expected) <= tol


def _validate_source(raw):
    if '"' in raw or '\\' in raw or '`' in raw:
        raise ValueError("forbidden character")
    if re.search(r'\binitial\b', raw):
        raise ValueError("initial keyword")
    if re.search(r'\breal\b', raw):
        raise ValueError("real keyword")
    for m in re.finditer(r'\(\s*\*', raw):
        rest = raw[m.end():]
        if not re.match(r'\s*\)', rest):
            raise ValueError("attribute (* ...)")
    for m in re.finditer(r'\$', raw):
        rest = raw[m.start():]
        if not re.match(r'\$(signed|unsigned)\b', rest):
            raise ValueError("dollar usage")


def _check_ports(top):
    expected = [("clk", "input", 1), ("rst", "input", 1),
                ("start", "input", 1), ("phase", "input", 16),
                ("done", "output", 1), ("sin_out", "output", 16),
                ("cos_out", "output", 16)]
    actual = []
    for pname, pdata in top.get("ports", {}).items():
        d = pdata.get("direction", "?")
        bits = pdata.get("bits", [0, 0])
        width = len(bits)
        actual.append((pname, d, width))
    if sorted(actual) != sorted(expected):
        raise ValueError(f"port mismatch: {sorted(actual)}")


def _gen_phases():
    random.seed(42)
    phases = []
    for i in range(16):
        base = i * 4096
        for off in range(-3, 4):
            phases.append((base + off) % 65536)
    while len(phases) < 512:
        phases.append(random.randint(0, 65535))
    return phases[:512]


def _run_yosys(raw, tmp):
    (tmp / "cordic.v").write_text(raw)
    script = ("read_verilog -noautowire cordic.v; hierarchy -check -top cordic; "
              "proc; flatten; opt; check -assert; "
              "select -assert-none t:$mul t:$div t:$mod; "
              "synth -top cordic -flatten -noabc; abc -g simple; clean; "
              "check -assert; write_json gates.json; write_verilog -noattr gates.v")
    subprocess.run(["yosys", "-q", "-p", script],
                   check=True, timeout=25, cwd=str(tmp),
                   text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    gates_json = json.loads((tmp / "gates.json").read_text())
    top = gates_json["modules"]["cordic"]
    for c in top["cells"].values():
        if not c["type"].startswith("$_"):
            raise ValueError(f"non-std cell {c['type']}")
    has_dff = any("DFF" in cell["type"] for cell in top["cells"].values())
    if not has_dff:
        raise ValueError("Mapped design contains no D flip-flops")
    _check_ports(top)
    return len(top["cells"])


def _run_sim(tmp, tb_path):
    subprocess.run(["iverilog", "-g2005", "-s", "tb", "-o", "sim",
                    str(tmp / "gates.v"), str(tb_path)],
                   check=True, timeout=25, cwd=str(tmp),
                   text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    r = subprocess.run(["vvp", "sim"], check=True, timeout=25,
                       cwd=str(tmp), text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return r.stdout.strip().splitlines()


def main():
    ws = Path(sys.argv[1]).resolve()
    vf = ws / "cordic.v"

    checks = {"synthesis": False, "reset": False, "protocol": False,
              "sine": False, "cosine": False}
    metrics = {"gates": 0, "protocol_correct": 0, "sin_correct": 0,
               "cos_correct": 0, "both_correct": 0}
    points = 0

    try:
        if vf.is_symlink() or not vf.is_file():
            raise ValueError("cordic.v missing or not a file")
        if vf.stat().st_size > 65536:
            raise ValueError("cordic.v too large")

        raw = vf.read_text(errors="replace")
        raw = re.sub(r'//[^\n]*|/\*.*?\*/', ' ', raw, flags=re.DOTALL)
        _validate_source(raw)

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            metrics["gates"] = _run_yosys(raw, tmp)
            checks["synthesis"] = True
            points = 5

            phases = _gen_phases()
            (tmp / "phase.hex").write_text(
                "\n".join(f"{p:04x}" for p in phases) + "\n")

            tb_path = Path(__file__).resolve().parent / "tb.v"
            if not tb_path.is_file():
                raise FileNotFoundError("tb.v not found")

            lines = _run_sim(tmp, tb_path)
            if not lines:
                raise ValueError("no output from vvp")

            # Check RESET
            for line in lines:
                if line.startswith("RESET"):
                    parts = line.split()
                    if len(parts) >= 2:
                        checks["reset"] = (parts[1] == "1")
                    break

            # Exact sequence validation of RESULT lines
            results = [line for line in lines if line.startswith("RESULT")]
            if len(results) != len(phases):
                raise ValueError(f"expected {len(phases)} RESULT lines, got {len(results)}")

            pc = sc = cc = bc = 0
            for i, line in enumerate(results):
                parts = line.split()
                if len(parts) < 5:
                    raise ValueError(f"malformed RESULT line {i}: {line}")
                idx = int(parts[1])
                if idx != i:
                    raise ValueError(f"index mismatch: expected {i}, got {idx}")
                proto_ok = parts[2] == "1"
                sin_v = parts[3]
                cos_v = parts[4]

                if proto_ok:
                    pc += 1

                ph = phases[idx]
                exp_sin = round(16384 * math.sin(2 * math.pi * ph / 65536))
                exp_cos = round(16384 * math.cos(2 * math.pi * ph / 65536))

                sin_ok = _check_val(sin_v, exp_sin)
                cos_ok = _check_val(cos_v, exp_cos)

                if sin_ok:
                    sc += 1
                if cos_ok:
                    cc += 1
                if sin_ok and cos_ok:
                    bc += 1

            metrics["protocol_correct"] = pc
            metrics["sin_correct"] = sc
            metrics["cos_correct"] = cc
            metrics["both_correct"] = bc
            checks["protocol"] = (pc == len(phases))
            checks["sine"] = (sc == len(phases))
            checks["cosine"] = (cc == len(phases))

            points = 5 * checks["synthesis"] + 5 * checks["reset"]
            points += 10 * pc / len(phases)
            points += 25 * sc / len(phases)
            points += 25 * cc / len(phases)
            if all(checks.values()):
                points += 30 * max(0, min(1, (4000 - metrics["gates"]) / 3000))

    except subprocess.CalledProcessError as e:
        print(f"DIAG: {e}", file=sys.stderr)
        if e.stderr:
            print(e.stderr, file=sys.stderr)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as e:
        print(f"DIAG: {e}", file=sys.stderr)

    _emit(checks, metrics, int(round(points)))
    sys.exit(0 if all(checks.values()) else 1)



if __name__ == "__main__":
    main()
