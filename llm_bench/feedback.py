"""Feedback helper for builtin agents."""

import time

from llm_bench.regex_grade import assess, read_answer


class Feedback:
    """Collects agent submissions and provides public feedback."""

    def __init__(self, kind):
        self.kind = kind
        self._start = time.monotonic()
        self.history = []

    def submit(self, workdir, final=False):
        source = read_answer(self.kind, workdir)
        self.history.append({"source": source, "seconds": round(time.monotonic() - self._start, 3)})
        result, text = assess(self.kind, source, public=True, first=len(self.history) == 1)
        if result["checks"] and all(result["checks"].values()):
            return True, "PASS"
        if final and len(self.history) > 1:
            return True, text
        return False, text + "\n\nCall finish again to check revision or summary 'final' to end."

    def finalize(self, workdir, result, transcript):
        import json

        transcript.with_suffix(".submissions.json").write_text(json.dumps(self.history))

        # The CURRENT source is what result was produced from; it may differ from
        # the last submission when a run timed out.
        current_source = read_answer(self.kind, workdir)
        cache = {
            current_source: {
                "checks": result.checks,
                "points": result.points or 0,
            }
        }

        graded = []
        for h in self.history:
            source = h["source"]
            if source not in cache:
                cache[source] = assess(self.kind, source)[0]
            entry = cache[source]
            graded.append({
                "seconds": h["seconds"],
                "points": entry["points"],
                "passed": bool(entry["checks"]) and all(entry["checks"].values()),
                "checks": entry["checks"],
            })

        initial = graded[0] if graded else None
        first_repair = graded[1] if len(graded) > 1 else None
        first_pass_s = next((g["seconds"] for g in graded if g["passed"]), None)
        solved_at = next((i + 1 for i, g in enumerate(graded) if g["passed"]), None)

        final = {
            "points": result.points or 0,
            "passed": result.passed,
            "checks": result.checks,
        }
        best = max(graded + [final], key=lambda g: g["points"])

        # Regressions are measured against the best-known checks before they are dropped.
        regressions = sum(
            1
            for k, v in ((best or {}).get("checks") or {}).items()
            if v and not (result.checks or {}).get(k, False)
        )

        for g in graded:
            g.pop("checks", None)

        initial_pts = initial["points"] if initial else None
        first_repair_pts = first_repair["points"] if first_repair else None
        best_pts = best["points"] if best else 0
        final_pts = final["points"]

        tiers = {
            "initial": initial_pts,
            "first_repair": first_repair_pts,
            "best": best_pts if best else None,
            "final": final_pts,
            "improvement": final_pts - initial_pts if initial_pts is not None else None,
            "lost": best_pts - final_pts,
            "regressions": regressions,
            "submissions": len(self.history),
            "first_pass_s": first_pass_s,
            "solved_at": solved_at,
            "history": graded,
        }

        result.metrics = result.metrics or {}
        result.metrics["tiers"] = tiers
