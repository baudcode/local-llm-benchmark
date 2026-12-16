import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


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


def check_output(lines):
    for line in lines:
        if line.startswith("ERROR "):
            print(line)
    rows = [line for line in lines if line.startswith("VALUE ")]
    mismatches = 0
    printed = 0
    for i, line in enumerate(rows):
        label, index, sine, cosine = line.split()
        if int(index) != i:
            raise ValueError(f"Index mismatch at row {i}: got index {index}")
        exp_s = round(16384 * math.sin(math.tau * i / 65536))
        exp_c = round(16384 * math.cos(math.tau * i / 65536))
        try:
            s_val, c_val = int(sine), int(cosine)
            ok = abs(s_val - exp_s) <= 5 and abs(c_val - exp_c) <= 5
        except ValueError:
            ok = False
        if not ok:
            mismatches += 1
            if printed < 3:
                print(f"MISMATCH row {i}: got ({sine},{cosine}) expected ({exp_s},{exp_c})")
                printed += 1
    protocol_errors = next((int(line.split()[1]) for line in lines if line.startswith("ERRORS ")), None)
    if protocol_errors is None or protocol_errors != 0 or len(rows) != 65536 or mismatches > 0:
        raise ValueError(f"rows={len(rows)}, mismatches={mismatches}, protocol_errors={protocol_errors}")


def run_simulation(tmp):
    script_dir = Path(__file__).resolve().parent
    sim_bin = tmp / "sim"
    subprocess.run(
        ["iverilog", "-g2005", "-s", "verify", "-o", str(sim_bin),
         str(tmp / "cordic.v"), str(script_dir / "verify.v")],
        check=True, timeout=30, cwd=str(tmp),
    )
    result = subprocess.run(
        ["vvp", str(sim_bin)], check=True, timeout=30,
        cwd=str(tmp), text=True, capture_output=True,
    )
    check_output(result.stdout.splitlines())


def main():
    script_dir = Path(__file__).resolve().parent
    cordic_path = script_dir / "cordic.v"
    if not cordic_path.exists() or cordic_path.is_symlink() or not cordic_path.is_file():
        print(f"ERROR: {cordic_path} invalid")
        sys.exit(1)
    if os.path.getsize(cordic_path) > 65536:
        print(f"ERROR: {cordic_path} exceeds 65536 bytes")
        sys.exit(1)
    raw = cordic_path.read_text(encoding="utf-8", errors="replace")
    cleaned = re.sub(r"/\*.*?\*/|//[^\n]*", " ", raw, flags=re.DOTALL)
    _validate_source(cleaned)
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        gate_count = _run_yosys(cleaned, tmp)
        print(f"Gates: {gate_count}")
        run_simulation(tmp)
    print(f"PASS gates={gate_count}")
    if gate_count < 1500:
        print("Call finish now")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print(f"ERROR: subprocess failed (rc={exc.returncode})")
        if exc.stderr:
            print(exc.stderr)
        sys.exit(1)
    except ValueError as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)
    except FileNotFoundError as exc:
        print(f"ERROR: required tool not found: {exc}")
        sys.exit(1)
    except OSError as exc:
        print(f"ERROR: OS error: {exc}")
        sys.exit(1)
    except Exception as exc:
        print(f"ERROR: unexpected error: {exc}")
        sys.exit(1)
