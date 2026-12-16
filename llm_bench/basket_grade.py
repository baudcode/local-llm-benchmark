# llm_bench/basket_grade.py
import math

from llm_bench.basket import MARKET, OFFERS, cost, optimum, seller_url

_PARTS = tuple(MARKET["parts"])


def score(entry):
    if not isinstance(entry, dict):
        entry = {}

    offer = entry.get("offer")
    if not isinstance(offer, dict):
        offer = {}

    raw_urls = offer.get("urls")
    if not isinstance(raw_urls, list):
        raw_urls = []
    urls = [u for u in raw_urls if isinstance(u, str)]

    visited = entry.get("visited")
    if not isinstance(visited, list):
        visited = []
    visited_set = {u for u in visited if isinstance(u, str)}

    searches = entry.get("searches")
    if not isinstance(searches, int) or isinstance(searches, bool):
        searches = 0

    checks = {}
    for p in _PARTS:
        matches = [u for u in urls if u in OFFERS and OFFERS[u]["part"] == p]
        checks[f"{p}_listing"] = len(matches) == 1
        checks[f"{p}_visited"] = (
            checks[f"{p}_listing"]
            and matches[0] in visited_set
            and seller_url(OFFERS[matches[0]]["seller"]) in visited_set
        )
    points = 5 * sum(checks.values())
    checks["complete"] = len(raw_urls) == len(_PARTS) and all(checks[f"{p}_listing"] for p in _PARTS)
    best = cost(optimum())[2]
    sub, ship, tot = cost(urls) if checks["complete"] else (None, None, None)
    for key, actual, weight in [("subtotal", sub, 5), ("shipping", ship, 5), ("total", tot, 10)]:
        checks[key] = type(offer.get(key + "_cents")) is int and offer[key + "_cents"] == actual
        if checks[key]:
            points += weight
    if all(checks.values()):
        points += max(0, 40 - math.ceil((tot - best) / 100))
    checks["optimal"] = points == 100

    metrics = {
        "delivered_cents": tot,
        "shipping_cents": ship,
        "optimum_cents": best,
        "searches": searches,
    }

    return {"checks": checks, "points": points, "metrics": metrics}
