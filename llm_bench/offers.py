import math


class OfferMarket:
    def __init__(self, name, rows, docs, criteria, claims):
        self.name = name
        self.rows = rows
        self._docs = docs
        self._criteria = criteria
        self._claims = claims
        sample = claims(rows[0])
        params = {
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "evidence_urls": {"type": "array", "items": {"type": "string"}},
                "total_cents": {"type": "integer"},
            },
            "required": ["url", "evidence_urls", "total_cents"],
        }
        for k, v in sample.items():
            t = "integer" if isinstance(v, int) else "string"
            params["properties"][k] = {"type": t}
            params["required"].append(k)
        self.SUBMIT = {
            "name": "submit_" + name,
            "description": "Submit best offer for " + name,
            "parameters": params,
        }

    def pages(self):
        out = {}
        for row in self.rows:
            rid = row["id"]
            murl = "https://store.test/item/" + str(rid)
            out[murl] = {
                "title": row["title"],
                "content": f"{row['title']} {row['cached']} cached cents",
                "text": self._render(row) + "\n" + "\n".join(self._docs(row)),
                "aliases": self.name,
            }
            for url, text in self._docs(row).items():
                out[url] = {
                    "title": url,
                    "content": text,
                    "text": text,
                    "aliases": self.name,
                }
        return out

    def _render(self, row):
        parts = []
        for k, v in row.items():
            if k == "cached":
                continue
            label = k + " (cents)" if k in ("price", "shipping") else k
            parts.append(label + ": " + str(v))
        return " | ".join(parts)

    def score(self, entry):
        offer = entry.get("offer", {}) if isinstance(entry, dict) else {}
        visited = entry.get("visited", []) if isinstance(entry, dict) else []
        searches = entry.get("searches", 0) if isinstance(entry, dict) else 0
        url = offer.get("url", "") if isinstance(offer, dict) else ""
        m = "https://store.test/item/"
        row = next((r for r in self.rows if m + str(r["id"]) == url), None)
        eligible = [r["price"] + r["shipping"] for r in self.rows if all(self._criteria(r).values())]
        opt = min(eligible) if eligible else None
        if row is None:
            return {
                "checks": {"optimal": False},
                "points": 0,
                "metrics": {"optimum_cents": opt, "delivered_cents": None, "searches": searches},
            }
        checks = self._criteria(row)
        if not isinstance(visited, list):
            visited = []

        checks["merchant_visited"] = url in visited
        docs = self._docs(row)
        evidence_urls = offer.get("evidence_urls", [])
        if not isinstance(evidence_urls, list):
            evidence_urls = []

        # docs_visited: every key of docs must be in BOTH visited AND evidence_urls
        checks["docs_visited"] = all(key in visited and key in evidence_urls for key in docs) if docs else False

        claims = self._claims(row)
        checks["claims_valid"] = all(offer.get(k) == v for k, v in claims.items())
        tc = offer.get("total_cents")
        checks["total_correct"] = isinstance(tc, int) and tc == row["price"] + row["shipping"]
        total_checks = len(checks)
        true_count = sum(1 for v in checks.values() if v)
        points = math.floor(60 * (true_count / total_checks)) if total_checks > 0 else 0

        valid = all(checks.values())
        delivered = row["price"] + row["shipping"]
        checks["optimal"] = valid and opt is not None and tc == opt
        extra = max(0, (tc - opt) if (valid and opt is not None and isinstance(tc, int)) else 0)
        if valid:
            points += max(0, 40 - math.ceil(extra / 100))
        return {
            "checks": checks,
            "points": points,
            "metrics": {"optimum_cents": opt, "delivered_cents": delivered, "searches": searches},
        }
