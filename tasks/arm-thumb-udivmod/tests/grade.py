#!/usr/bin/env python3
"""tests/grade.py – benchmark grader for arm-thumb-udivmod."""

import json, os, random, sys, time
from pathlib import Path

# ── paths ────────────────────────────────────────────────────────────
TASK_DIR = Path(os.environ.get("TASK_DIR", "."))
RESULT_FILE = os.environ.get("RESULT_FILE", "")
sys.path.insert(0, str(TASK_DIR.parent / "arm-thumb-udivmod" / "workspace"))

# ── helpers ──────────────────────────────────────────────────────────
MASK32 = 0xFFFFFFFF

def ref_udivmod(n, d):
    if d == 0:
        return 0xFFFFFFFF, n & MASK32
    return n // d, n % d

def ref_align(n: int, d: int) -> tuple[int, int]:
    """Largest ``d * 2**k <= n`` together with that ``2**k``.

    Pure integer arithmetic: the exponent comes from ``bit_length()`` of the
    integer quotient ``n // d``, so no floats are ever involved.

    >>> ref_align(100, 7)     # 7*16 = 112 > 100, 7*8 = 56 <= 100
    (56, 8)
    >>> ref_align(64, 8)
    (64, 8)
    >>> ref_align(5, 5)
    (5, 1)
    """
    if not isinstance(n, int) or not isinstance(d, int):
        raise TypeError("n and d must be ints")
    if d < 1 or n < d:
        raise ValueError("require 1 <= d <= n")

    q = n // d                 # integer quotient, >= 1
    k = q.bit_length() - 1     # floor(log2(q)), exact for ints
    return d << k, 1 << k      # d * 2**k, 2**k


def ref_stage(n: int, d: int) -> tuple[int, int]:
    """Dispatch to ``ref_align`` for the arm-thumb-align task, else ``ref_udivmod``."""
    if TASK_DIR.name == "arm-thumb-align":
        return ref_align(n, d)
    return ref_udivmod(n, d)


def stage_pairs(stage):
    random.seed(42)
    M = 0xffffffff
    if stage == 'arm-thumb-cases':
        basic = [
            (0, 0),
            (0, 1),
            (1, 1),
            (5, 5),
            (7, 0),
            (3, 1),
            (100, 100),
            (42, 100),
            (1, 0),
            (255, 256),
        ]
        boundary = [
            (2147483648, 0),
            (2147483647, 2147483648),
            (4294967295, 4294967295),
            (4294967294, 4294967295),
            (2147483648, 2147483648),
            (4294967295, 1),
            (2147483647, 1),
            (4294967295, 0),
            (2147483649, 4294967295),
            (3221225472, 4294967295),
            (4294967290, 4294967295),
            (2147483648, 1),
            (2147483648, 4294967295),
            (3006477107, 4294967295),
            (4294967294, 4294967294),
            (2147483646, 2147483647),
            (2147483647, 4294967295),
            (3221225471, 3221225472),
            (4294967288, 4294967295),
            (2147483650, 4294967295),
        ]
        pairs = basic + boundary
        for _ in range(120):                      # d == 0
            pairs.append((random.randrange(M + 1), 0))
        for _ in range(120):                      # d == 1
            pairs.append((random.randrange(M + 1), 1))
        for _ in range(120):                      # n == d
            n = random.randrange(M + 1)
            pairs.append((n, n))
        for _ in range(120):                      # n < d
            n = random.randrange(M)
            pairs.append((n, random.randrange(n + 1, M + 1)))
    elif stage == 'arm-thumb-align':
        basic = [
            (1, 1),
            (10, 5),
            (12, 4),
            (100, 25),
            (255, 15),
            (1000, 125),
            (1024, 32),
            (65535, 15),
            (1048576, 1024),
            (999999, 3),
        ]
        boundary = [
            (2147483648, 2147483648),
            (4294967295, 1),
            (4294967295, 3),
            (4294967295, 5),
            (4294967295, 15),
            (4294967294, 2),
            (4294967292, 4),
            (2147483648, 1024),
            (2147483649, 3),
            (2147483646, 7),
            (3221225472, 3),
            (3221225472, 6),
            (4294967295, 255),
            (4294967295, 65535),
            (4294967295, 65537),
            (2147483648, 2),
            (2147483648, 2147483647),
            (4294967280, 16),
            (2147483648, 65536),
            (4294967295, 4294967295),
        ]
        pairs = basic + boundary
        for _ in range(480):                      # wide bit-length spread
            bd = random.randint(1, 32)
            bn = random.randint(bd, 32)
            d = random.getrandbits(bd) or 1
            n = random.getrandbits(bn)
            if n < d:
                n = d
            pairs.append((n & M, d & M))
    else:
        raise ValueError(stage)
    return pairs[:510]



def gen_pairs():
    pairs = []
    # ── 10 basic ─────────────────────────────────────────────────────
    basic = [
        (0, 1), (1, 1), (7, 3), (10, 5), (100, 7),
        (255, 16), (1000, 10), (65535, 256), (12345, 100), (99999, 9999),
    ]
    pairs.extend(basic)

    # ── 20 boundary (includes d=0 and large values) ──────────────────
    edge = [
        (0xFFFFFFFF, 0), (0, 0),
        (0xFFFFFFFF, 1), (1, 0xFFFFFFFF),
        (0x80000000, 0x80000000), (0x7FFFFFFF, 0x7FFFFFFF),
        (0xFFFFFFFF, 2), (0xFFFFFFFF, 3),
        (0xFFFFFFFE, 0xFFFFFFFD), (0x80000001, 0x80000000),
        (0xFFFFFFFF, 0xFFFFFFFF), (0xFFFFFFFE, 2),
        (0x40000000, 0x3FFFFFFF), (0xC0000000, 0x40000000),
        (0x10000, 0x10000), (0x10001, 0x10000),
        (0xFFFF, 0x10000), (0x10000, 0xFFFF),
        (0xFFFFFFFF, 0x80000000), (0xFFFFFFFF, 0xC0000000),
    ]
    pairs.extend(edge)

    # ── 480 random, seeded, equally split ────────────────────────────
    rng = random.Random(42)
    groups = {
        "uniform": 120,
        "powers_of_two": 120,
        "small_d": 120,
        "large_q": 120,
    }
    for name, count in groups.items():
        for _ in range(count):
            if name == "uniform":
                n = rng.randint(0, 0xFFFFFFFF)
                d = rng.randint(1, 0xFFFFFFFF)
            elif name == "powers_of_two":
                n = rng.randint(0, 0xFFFFFFFF)
                d = 1 << rng.randint(0, 31)
            elif name == "small_d":
                n = rng.randint(0, 0xFFFFFFFF)
                d = rng.randint(1, 256)
            else:  # large_q
                n = rng.randint(0, 0xFFFFFFFF)
                d = rng.randint(1, 65535)
            pairs.append((n, d))

    return pairs

# ── main ─────────────────────────────────────────────────────────────
from runner import build, run
from validate import validate

def main():
    WEIGHTS = [(5, 5), (5, 5), (15, 10)]
    TIMES = [10, 20, 480]
    CATEGORIES = [("basic", 0, 10), ("edge", 10, 30), ("general", 30, 510)]

    checks = {"build": False}
    points = 0
    total_cycles = 0
    num_correct = 0
    all_cycles = []
    code = ""

    try:
        path = Path(sys.argv[1]) / "div.S"
        if not path.exists() or not path.is_file() or path.is_symlink():
            raise ValueError(f"Invalid path: {path}")
        code = build(path)
        validate(code)
    except (ValueError, OSError) as e:
        print(f"Error: {e}")
        output = {
            "checks": {"build": False},
            "points": 0,
            "score": 0,
            "total_cycles": 0,
            "metrics": {
                "bytes": 0,
                "mean_cycles": 0,
                "worst_cycles": 0,
                "num_correct": 0
            }
        }
        with open(RESULT_FILE, "w") as f:
            json.dump(output, f, indent=2)
        print(json.dumps(output, indent=2))
        sys.exit(1)

    checks["build"] = True
    points = 5

    pairs_all = stage_pairs(TASK_DIR.name) if TASK_DIR.name in ("arm-thumb-align", "arm-thumb-cases") else gen_pairs()
    for (cat_name, start, end), (wq, wr), t in zip(CATEGORIES, WEIGHTS, TIMES):
        pairs = pairs_all[start:end]
        results = run(code, pairs)

        returned = sum(1 for r in results if r is not None)
        points += 10 * returned / 510

        q_correct = 0
        r_correct = 0

        for i, (n, d) in enumerate(pairs):
            res = results[i] if results and i < len(results) else None

            if res is None:
                continue

            got_q, got_r, cycles = res
            ref_q, ref_r = ref_stage(n, d)

            q_ok = (got_q == ref_q)
            r_ok = (got_r == ref_r)

            if q_ok:
                q_correct += 1
            if r_ok:
                r_correct += 1
            if q_ok and r_ok:
                num_correct += 1
                all_cycles.append(cycles)
                total_cycles += cycles

        points += wq * (q_correct / t) + wr * (r_correct / t)
        checks[f"{cat_name}_q"] = (q_correct == t)
        checks[f"{cat_name}_r"] = (r_correct == t)

    mean_cycles = sum(all_cycles) / len(all_cycles) if all_cycles else 0
    worst_cycles = max(all_cycles) if all_cycles else 0

    if all(checks.values()):
        threshold, span = {
            "arm-thumb-cases": (40, 33),
            "arm-thumb-align": (220, 155),
        }.get(TASK_DIR.name, (450, 370))
        clamp_val = max(0, min(1, (threshold - mean_cycles) / span))

        points += 40 * clamp_val

    points = round(points)
    score = total_cycles

    metrics = {
        "bytes": len(code),
        "mean_cycles": mean_cycles,
        "worst_cycles": worst_cycles,
        "num_correct": num_correct
    }

    output = {
        "checks": checks,
        "points": points,
        "score": score,
        "total_cycles": total_cycles,
        "metrics": metrics
    }

    with open(RESULT_FILE, "w") as f:
        json.dump(output, f, indent=2)

    print(json.dumps(output, indent=2))
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
