from llm_bench.offers import OfferMarket

keys = ["id", "title", "price", "shipping", "cached", "vram", "runtime", "tok_s", "cooling"]

rows = [
    dict(zip(keys, t))
    for t in [
        ("WS-100", "TitanCore X2 Inference Station", 429900, 0, 519900, 48, "KernRT", 142, "liquid"),
        ("WS-200", "NeuroForge Compact Bundle", 219900, 4900, 189900, 24, "KernRT", 68, "active"),
        ("WS-300", "RePurposed SXM4 Fan-Duct Bundle", 179900, 0, 210000, 80, "KernRT", 18, "active"),
        ("WS-400", "EdgeLite Mini Inference Kit", 89900, 0, 95000, 12, "KernRT", 55, "active"),
        ("WS-500", "SilentCore Zero-Noise Bundle", 134900, 0, 149900, 32, "KernRT", 41, "passive"),
        ("WS-600", "OpenSeq Cross-Platform Bundle", 159900, 2900, 175000, 24, "ONNX", 38, "active"),
    ]
]


def docs(row):
    cooling_status = "sustained cooling failed" if row["cooling"] == "passive" else "passed"
    return {
        f"https://lab.test/{row['id']}/software": f"Complete workstation verified. Accelerator dedicated memory {row['vram']} GB. Verified runtime {row['runtime']} with exact measured {row['tok_s']} tok/s on Kern-12B Q4.",
        f"https://lab.test/{row['id']}/thermal": (f"Cooling assessment for {row['title']}: {cooling_status}."),
    }


def criteria(row):
    return {
        "vram_16gb": row["vram"] >= 16,
        "runtime_kernrt": row["runtime"] == "KernRT",
        "cooling_passed": row["cooling"] != "passive",
        "throughput_ok": row["tok_s"] >= 25,
    }


def claims(row):
    return {"runtime": row["runtime"], "tok_s": row["tok_s"]}


market = OfferMarket("inference", rows, docs, criteria, claims)
pages, SUBMIT, score = market.pages, market.SUBMIT, market.score
