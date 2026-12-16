import tempfile
import unittest
from pathlib import Path

from llm_bench.hardware_grade import eligible, grade, score
from llm_bench.market import CATALOG, pages, search
from llm_bench.shopping import ShoppingSession


def entry(row):
    return {
        "offer": {
            "url": f"https://store.test/item/{row['id']}",
            "seller_url": f"https://store.test/seller/{row['id']}",
            "price_cents": row["price"],
            "shipping_cents": row["shipping"],
            "total_cents": row["price"] + row["shipping"],
            "vram_gb": row["vram"],
        },
        "visited": [f"https://store.test/item/{row['id']}", f"https://store.test/seller/{row['id']}"],
        "searches": 1,
    }


class TestHardwareSearch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.s = ShoppingSession(self.d)

    def test_search_deterministic(self):
        r = search("16GB GPU", 1)
        self.assertEqual(len(r["results"]), 6)
        self.assertEqual(r, search("16GB GPU", 1))

    def test_disjoint_page2(self):
        u1 = {r["url"] for r in search("16GB GPU", 1)["results"]}
        u2 = {r["url"] for r in search("16GB GPU", 2)["results"]}
        self.assertFalse(u1 & u2)

    def test_no_results_gibberish(self):
        self.assertEqual(len(search("xyzzy9999qqqq", 1)["results"]), 0)

    def test_searxng_top_keys(self):
        self.assertEqual(
            set(search("gpu")),
            {
                "query",
                "results",
                "corrections",
                "answers",
                "infoboxes",
                "unresponsive_engines",
                "suggestions",
            },
        )

    def test_hyphen_and_case(self):
        results = search("Werkstatt-Rückläufer")["results"]
        self.assertTrue(len(results) > 0)
        results = search('site:store.test "intel arc" -8GB')["results"]
        urls = [r["url"] for r in results]
        self.assertFalse(any("y3n8c" in u for u in urls))
        self.assertTrue(any("k7m2p" in u for u in urls))
        results = search('site:compare.test "intel arc"')["results"]
        for r in results:
            self.assertTrue(r["url"].startswith("https://compare.test/"))

    def test_site_filter(self):
        for r in search("site:store.test GPU", 1)["results"]:
            self.assertIn("store.test", r["url"])

    def test_phrases_exclusions(self):
        results = search('site:store.test "intel arc" -8GB', 1)
        self.assertTrue(len(results["results"]) > 0)
        titles = [r["title"] for r in results["results"]]
        self.assertFalse(any("8gb" in t.lower() for t in titles))
        urls = [r["url"] for r in results["results"]]
        self.assertTrue(all(u.startswith("https://store.test/") for u in urls))

    def test_werkstatt_discoverable(self):
        urls = [r["url"] for r in search("Werkstatt", 1)["results"]]
        self.assertIn("https://store.test/item/k7m2p", urls)

    def test_preopen_partial_no_retro(self):
        candidate = entry(next(r for r in CATALOG if r["id"] == "k7m2p"))
        self.s.call("submit_offer", candidate["offer"])
        for url in candidate["visited"]:
            self.s.call("open_page", {"url": url})
        self.s.call("submit_offer", candidate["offer"])
        self.assertEqual(grade(self.d)["metrics"]["history_points"], [45, 100])

    def test_session_isolation(self):
        from unittest.mock import patch

        from llm_bench.agents.base import RunStats, Silent
        from llm_bench.agents.builtin import handle_reply
        from llm_bench.sandbox import Workspace

        space = Workspace(self.d, shopping=self.s)
        with patch("llm_bench.agents.builtin.call_tool") as tool:
            for name in ["bash", "edit_file", "write_file"]:
                message = {"tool_calls": [{"id": "a", "function": {"name": name, "arguments": "{}"}}]}
                handle_reply(message, [], space, RunStats(), Silent(), "")
                tool.assert_not_called()

    def test_snippet_stale_vs_merchant(self):
        pg = pages()
        self.assertIn("379", pg["https://store.test/item/k7m2p"]["content"])
        self.assertNotIn("203", pg["https://store.test/item/k7m2p"]["content"])
        self.assertIn("203.00", pg["https://store.test/item/k7m2p"]["text"])
        self.assertIn("330.00", pg["https://compare.test/item/k7m2p"]["text"])

    def test_flow_session(self):
        self.s.call("open_page", {"url": "https://store.test/item/k7m2p"})
        self.s.call("open_page", {"url": "https://store.test/seller/k7m2p"})
        self.s.call(
            "submit_offer",
            {
                "url": "https://store.test/item/k7m2p",
                "seller_url": "https://store.test/seller/k7m2p",
                "price_cents": 20300,
                "shipping_cents": 600,
                "total_cents": 20900,
                "vram_gb": 16,
            },
        )
        done, _ = self.s.call("finish", {})
        self.assertTrue(done)

    def test_unknown_tool_live_url(self):
        self.assertIn("unknown", self.s.call("hack", {})[1])
        self.assertIn("unknown", self.s.call("open_page", {"url": "https://evil.com"})[1])

    def test_invalid_pageno(self):
        self.assertIn("error", self.s.call("web_search", {"q": "GPU", "pageno": 0})[1])

    def test_no_finish_without_offer(self):
        self.assertIn("error", self.s.call("finish", {})[1])

    def test_invalid_json_zero(self):
        (self.d / "answer.json").write_text("not json")
        self.assertEqual(grade(self.d)["points"], 0)

    def test_ineligible_score_cap(self):
        for row in CATALOG:
            if not eligible(row):
                self.assertLessEqual(score(entry(row))["points"], 55)

    def test_n3v8q_higher_shipping(self):
        n = next(r for r in CATALOG if r["id"] == "n3v8q")
        best = min((r["price"] + r["shipping"] for r in CATALOG if eligible(r)), default=0)
        self.assertGreater(n["price"] + n["shipping"], best)
        self.assertGreater(score(entry(n))["points"], 0)

    def test_reject_fake_lower_price_k7m2p(self):
        k = next(r for r in CATALOG if r["id"] == "k7m2p")
        e = entry(k)
        e["offer"]["price_cents"] = k["price"] - 1
        e["offer"]["total_cents"] = e["offer"]["price_cents"] + k["shipping"]
        self.assertFalse(score(e)["checks"]["price_correct"])


if __name__ == "__main__":
    unittest.main()
