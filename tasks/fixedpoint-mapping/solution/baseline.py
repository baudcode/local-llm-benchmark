"""Generate the sparse Q30/Q28 direct-form arithmetic baseline."""

import json
from pathlib import Path
import sys


def baseline(params):
    ops = []

    def op(name, action, width, *args):
        ops.append([name, action, width, *args])
        return name

    def rounded_shift(name, value, shift):
        biased = op(name + "_bias", "add", 64, value, 1 << (shift - 1))
        return op(name, "shr", 64, biased, shift)

    def q30(value):
        return round(value * (1 << 30))

    positive = op("positive", "ge", 32, "s3", 0)
    bit = op("bit", "select", 32, positive, 1, -1)
    feed_product = op("feed_product", "mul", 64, "u", q30(params["B1"][0]))
    feed = rounded_shift("feed", feed_product, 17)
    limit = 1 << 30
    updates = []
    for i, row in enumerate(params["A"]):
        terms = []
        for j, coefficient in enumerate(row):
            if coefficient == 1:
                terms.append(op(f"a{i}{j}", "shl", 64, f"s{j}", 30))
            elif coefficient:
                terms.append(op(f"a{i}{j}", "mul", 64, f"s{j}", q30(coefficient)))
        acc, *more = terms
        for j, term in enumerate(more):
            acc = op(f"sum{i}_{j}", "add", 64, acc, term)
        state = rounded_shift(f"state{i}", acc, 30)
        if params["B1"][i]:
            state = op(f"with_feed{i}", "add", 64, state, feed)
        feedback = q30(params["B2"][i])
        feedback_term = op(f"feedback{i}", "select", 32, positive,
                           (feedback + 2) >> 2, (-feedback + 2) >> 2)
        state = op(f"with_feedback{i}", "add", 64, state, feedback_term)
        high = op(f"is_high{i}", "ge", 64, state, limit)
        upper = op(f"clip_high{i}", "select", 64, high, limit, state)
        low = op(f"is_in_range{i}", "ge", 64, upper, -limit)
        updates.append(op(f"clip_low{i}", "select", 64, low, upper, -limit))
    return {"state_bits": [32] * 4, "ops": ops, "next": updates, "output": bit}


if __name__ == "__main__":
    workspace = Path(sys.argv[1])
    params = json.loads((Path(__file__).resolve().parents[1] / "workspace/arch_params.json").read_text())
    (workspace / "mapping.json").write_text(json.dumps(baseline(params), indent=2) + "\n")
