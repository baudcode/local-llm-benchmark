#!/usr/bin/env python3
"""Quick smoke test for div.S."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from runner import build, run

def main():
    code = build(pathlib.Path(__file__).parent / "div.S")
    print(f"Built {len(code)} bytes")
    test_pairs = [(10, 3), (100, 7), (0xFFFFFFFF, 1), (0, 5), (255, 16), (123456, 789), (42, 0)]
    results = run(code, test_pairs)
    failed = False
    for (n, d), r in zip(test_pairs, results):
        if r is None:
            print(f"  {n}/{d} -> NON-RETURN")
            failed = True
        else:
            q, rem, cyc = r
            print(f"  {n}/{d} -> q={q} r={rem} cycles={cyc}")
            if d == 0:
                if q != 0xFFFFFFFF or rem != n:
                    print(f"    FAIL: expected q=0xffffffff r={n}")
                    failed = True
            elif (q, rem) != divmod(n, d):
                failed = True
    if failed:
        sys.exit(1)

if __name__ == "__main__":
    main()
