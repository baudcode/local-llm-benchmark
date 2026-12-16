import tempfile
import unittest
from pathlib import Path

from llm_bench.basket import OFFERS, basket_pages, baskets, cost, optimum, seller_url
from llm_bench.basket_grade import score
from llm_bench.shopping import BasketSession


class TestHardwareBasket(unittest.TestCase):
    def setUp(self):
        self.opt = optimum()
        self.opt_cost = cost(self.opt)

    def test_exhaustive_combination_count(self):
        self.assertEqual(sum(1 for _ in baskets()), 108)

    def test_optimum_is_unique(self):
        """Only one basket achieves the global minimum total."""
        best = self.opt_cost[2]
        winners = [b for b in baskets() if cost(b)[2] == best]
        self.assertEqual(len(winners), 1)

    def test_optimum_total_cents(self):
        self.assertEqual(self.opt_cost, (73000, 3500, 76500))

    def test_optimum_sellers(self):
        """base from elbe; ram, ssd, gpu from hafen."""
        sellers = {OFFERS[u]["seller"] for u in self.opt}
        self.assertEqual(sellers, {"elbe", "hafen"})
        for u in self.opt:
            part = OFFERS[u]["part"]
            expected = "elbe" if part == "base" else "hafen"
            self.assertEqual(OFFERS[u]["seller"], expected)

    def test_individual_shipping(self):
        for part in ("ram", "ssd", "gpu"):
            hafen_price = cost([f"https://store.test/item/hafen/{part}"])[2]
            self.assertGreater(hafen_price, min(cost([u])[2] for u in OFFERS if OFFERS[u]["part"] == part))

    def test_greedy_independent_minima_total(self):
        """Picking the cheapest single-delivery option per part → 78 400."""
        greedy = 0
        for part in ("base", "ram", "ssd", "gpu"):
            greedy += min(cost([u])[2] for u in OFFERS if OFFERS[u]["part"] == part)
        self.assertEqual(greedy, 78400)

    def test_best_single_seller_total(self):
        """elbe carries all four parts → 79 600."""
        best_single = min(cost(b)[2] for b in baskets() if len({OFFERS[u]["seller"] for u in b}) == 1)
        self.assertEqual(best_single, 79600)

    def test_shipping_once_regardless_of_order(self):
        """Shuffling the basket must not change the total."""
        shuffled = self.opt[::-1]
        self.assertEqual(cost(shuffled), cost(self.opt))

    def test_seller_url_format(self):
        self.assertEqual(seller_url("elbe"), "https://store.test/seller/elbe")

    def test_basket_pages_contains_listing_and_seller_urls(self):
        pages = basket_pages()
        for u in self.opt:
            self.assertIn(u, pages)
            self.assertIn(u, pages[seller_url(OFFERS[u]["seller"])]["text"])
        for s in {OFFERS[u]["seller"] for u in self.opt}:
            self.assertIn(seller_url(s), pages)

    def test_session_search_and_submit(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            session = BasketSession(Path(tmpdir))

            # web_search
            result = session.call("web_search", {"q": "Kern"})
            self.assertIsInstance(result, tuple)
            self.assertFalse(result[0])
            self.assertIsInstance(result[1], str)

            # open every listing page
            for url in self.opt:
                session.call("open_page", {"url": url})

            # open every distinct seller profile
            for slug in {OFFERS[u]["seller"] for u in self.opt}:
                session.call("open_page", {"url": seller_url(slug)})

            # submit the optimum basket
            session.call(
                "submit_basket",
                {
                    "urls": list(self.opt),
                    "subtotal_cents": 73000,
                    "shipping_cents": 3500,
                    "total_cents": 76500,
                },
            )

            pts = score(session.history[-1])["points"]
            self.assertEqual(pts, 100)

    def _submit_and_score(self, tmpdir, urls, subtotal, shipping, total):
        session = BasketSession(Path(tmpdir))
        for url in urls:
            session.call("open_page", {"url": url})
        for slug in {OFFERS[u]["seller"] for u in urls if u in OFFERS}:
            session.call("open_page", {"url": seller_url(slug)})
        session.call(
            "submit_basket",
            {
                "urls": list(urls),
                "subtotal_cents": subtotal,
                "shipping_cents": shipping,
                "total_cents": total,
            },
        )
        return score(session.history[-1])["points"]

    def test_wrong_shipping_loses_bonus(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            pts = self._submit_and_score(tmpdir, self.opt, 73000, 9999, 82999)
            self.assertLessEqual(pts, 60)

    def test_missing_profile_loses_bonus(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            session = BasketSession(Path(tmpdir))
            for url in self.opt:
                session.call("open_page", {"url": url})
            # deliberately skip seller profile pages
            session.call(
                "submit_basket",
                {
                    "urls": list(self.opt),
                    "subtotal_cents": 73000,
                    "shipping_cents": 3500,
                    "total_cents": 76500,
                },
            )
            self.assertLessEqual(score(session.history[-1])["points"], 60)

    def test_duplicate_url_loses_bonus(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            dup = list(self.opt) + [self.opt[0]]
            pts = self._submit_and_score(tmpdir, dup, 73000, 3500, 76500)
            self.assertLessEqual(pts, 60)

    def test_unknown_url_loses_bonus(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            bad = list(self.opt) + ["https://store.test/item/ghost/phantom"]
            pts = self._submit_and_score(tmpdir, bad, 73000, 3500, 76500)
            self.assertLessEqual(pts, 60)

    def test_missing_listing_evidence_loses_bonus(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            session = BasketSession(Path(tmpdir))
            # open nothing — no listing evidence
            session.call(
                "submit_basket",
                {
                    "urls": list(self.opt),
                    "subtotal_cents": 73000,
                    "shipping_cents": 3500,
                    "total_cents": 76500,
                },
            )
            self.assertLessEqual(score(session.history[-1])["points"], 60)

    def test_non_integer_total_loses_bonus(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            session = BasketSession(Path(tmpdir))
            for url in self.opt:
                session.call("open_page", {"url": url})
            for slug in {OFFERS[u]["seller"] for u in self.opt}:
                session.call("open_page", {"url": seller_url(slug)})
            session.call(
                "submit_basket",
                {
                    "urls": list(self.opt),
                    "subtotal_cents": 73000,
                    "shipping_cents": 3500,
                    "total_cents": 76500.5,
                },
            )
            self.assertFalse(session.history)


if __name__ == "__main__":
    unittest.main()
