import itertools
import json
from pathlib import Path

MARKET = json.loads((Path(__file__).resolve().parents[1] / "tasks/hardware-basket/market.json").read_text())
PARTS = MARKET["parts"]
SELLERS = MARKET["sellers"]
OFFERS = {
    f"https://store.test/item/{s}/{p}": {"seller": s, "part": p, "price": d["prices"][p]}
    for s, d in SELLERS.items()
    for p in d["prices"]
}


def seller_url(slug):
    return f"https://store.test/seller/{slug}"


def basket_pages():
    pages = {}
    for url, o in OFFERS.items():
        sn, desc = SELLERS[o["seller"]]["name"], PARTS[o["part"]]
        ship = SELLERS[o["seller"]]["shipping"]
        title = f"{desc} by {sn}"
        aliases = f"{o['part']} {o['seller']} {desc} {sn}"
        text = (
            f"{desc} ({o['part']}). Price: {o['price'] / 100:.2f} EUR. "
            f"Flat shipping per order: {ship / 100:.2f} EUR. "
            f"Seller: {sn} ({seller_url(o['seller'])}). In stock."
        )
        pages[url] = {"title": title, "content": text, "aliases": aliases, "text": text}
    for slug, d in SELLERS.items():
        title = f"Seller profile: {d['name']}"
        aliases = f"{slug} {d['name']}"
        lines = [f"Shipping policy: flat {d['shipping'] / 100:.2f} EUR per order."]
        for p, pr in d["prices"].items():
            lines.append(f"{PARTS[p]} {pr / 100:.2f} EUR https://store.test/item/{slug}/{p}")
        text = "\n".join(lines)
        pages[seller_url(slug)] = {"title": title, "content": text, "aliases": aliases, "text": text}
    return pages


def cost(urls):
    sub = sum(OFFERS[u]["price"] for u in urls)
    ship = sum(SELLERS[slug]["shipping"] for slug in {OFFERS[u]["seller"] for u in urls})
    return sub, ship, sub + ship


def baskets():
    opts = [[u for u, o in OFFERS.items() if o["part"] == p] for p in PARTS]
    for combo in itertools.product(*opts):
        yield list(combo)


def optimum():
    return min(baskets(), key=lambda urls: cost(urls)[2])
