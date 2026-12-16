import json
import tempfile
import unittest
from pathlib import Path

from llm_bench import compatibility, inference, trust
from llm_bench.hardware_grade import grade
from llm_bench.shopping import session_for

_REPO = Path(__file__).resolve().parents[1]

_MODULES = [
    ("trust", trust, 22000),
    ("compatibility", compatibility, 27500),
    ("inference", inference, 224800),
]


def _load_history(name):
    p = _REPO / "tasks" / f"hardware-{name}" / "solution" / "answer.json"
    return json.loads(p.read_text())["history"]


def _correct_submission(module, row):
    sub = {
        "url": f"https://store.test/item/{row['id']}",
        "evidence_urls": list(module.docs(row)),
        "total_cents": row["price"] + row["shipping"],
    }
    sub.update(module.claims(row))
    return sub


class TestOffers(unittest.TestCase):
    def test_replay_reference(self):
        for name, module, optimum_cents in _MODULES:
            with self.subTest(module=name):
                history = _load_history(name)
                entry = history[0]
                with tempfile.TemporaryDirectory() as tmp:
                    session = session_for("hardware-" + name, Path(tmp))
                    for url in entry["visited"]:
                        session.call("open_page", {"url": url})
                    session.call(module.SUBMIT["name"], entry["offer"])
                    result = grade(tmp, module.score)
                    self.assertEqual(result["points"], 100)
                    self.assertIsInstance(result["metrics"]["first_valid_ms"], int)

    def test_resubmit_wrong_total_cents(self):
        for name, module, optimum_cents in _MODULES:
            with self.subTest(module=name):
                entry = _load_history(name)[0]
                with tempfile.TemporaryDirectory() as tmp:
                    session = session_for("hardware-" + name, Path(tmp))
                    for url in entry["visited"]:
                        session.call("open_page", {"url": url})
                    session.call(module.SUBMIT["name"], entry["offer"])
                    bad = dict(entry["offer"])
                    bad["total_cents"] = optimum_cents + 9999
                    session.call(module.SUBMIT["name"], bad)
                    result = grade(tmp, module.score)
                    self.assertIsNone(result["metrics"]["missed_savings_cents"])

    def test_correct_submission_scores(self):
        valid_ids = {1, 2, "k7-01", "k7-06", "WS-100", "WS-200"}
        for name, module, optimum_cents in _MODULES:
            with self.subTest(module=name):
                for row in module.rows:
                    offer = _correct_submission(module, row)
                    entry = {
                        "offer": offer,
                        "visited": [offer["url"]] + offer["evidence_urls"],
                    }
                    self.assertEqual(
                        all(v for k, v in module.score(entry)["checks"].items() if k != "optimal"),
                        row["id"] in valid_ids,
                    )
                    self.assertEqual(module.score(entry)["metrics"]["optimum_cents"], optimum_cents)

    def test_missing_visited_link_scores_low(self):
        for name, module, optimum_cents in _MODULES:
            with self.subTest(module=name):
                for row in module.rows:
                    offer = _correct_submission(module, row)
                    full_visited = [offer["url"]] + offer["evidence_urls"]
                    for i in range(len(full_visited)):
                        partial = full_visited[:i] + full_visited[i + 1 :]
                        entry = {"offer": offer, "visited": partial}
                        self.assertLessEqual(module.score(entry)["points"], 60)

    def test_missing_citations_scores_low(self):
        for name, module, optimum_cents in _MODULES:
            with self.subTest(module=name):
                for row in module.rows:
                    offer = _correct_submission(module, row)
                    broken = dict(offer)
                    broken["evidence_urls"] = []
                    entry = {"offer": broken, "visited": [offer["url"]] + offer["evidence_urls"]}
                    self.assertLessEqual(module.score(entry)["points"], 60)

    def test_wrong_claims_scores_low(self):
        for name, module, optimum_cents in _MODULES:
            with self.subTest(module=name):
                for row in module.rows:
                    offer = _correct_submission(module, row)
                    for key in module.claims(row):
                        tampered = dict(offer)
                        tampered[key] = "wrong_value"
                        entry = {
                            "offer": tampered,
                            "visited": [offer["url"]] + offer["evidence_urls"],
                        }
                        self.assertLessEqual(module.score(entry)["points"], 60)
