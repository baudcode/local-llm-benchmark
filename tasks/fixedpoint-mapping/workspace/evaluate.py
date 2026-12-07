"""Validate and run an integer mapping, then measure its arithmetic cost and signal quality."""

import cmath
from collections import Counter
import json
import math
from pathlib import Path
import sys


FS = 8_000_000
PUBLIC_TONES = [(65_536, hz, 0.6) for hz in (1000, 5500, 16500, 19000)]
BINARY = {"add": "+", "sub": "-", "mul": "*", "shl": "<<", "shr": ">>", "ge": ">="}
ARITY = {**dict.fromkeys(BINARY, 2), "select": 3}


def signed(value, width):
    if not -(1 << (width - 1)) <= value < (1 << (width - 1)):
        raise ValueError(f"value {value} exceeds signed {width}-bit range")
    return value


def compile_mapping(mapping):
    """Compile only validated operations with internal names. JSON never supplies Python code."""
    if not isinstance(mapping, dict) or set(mapping) != {"state_bits", "ops", "next", "output"}:
        raise ValueError("expected state_bits, ops, next and output")
    widths = mapping["state_bits"]
    updates = mapping["next"]
    ops = mapping["ops"]
    if not isinstance(widths, list) or len(widths) != 4 or any(
        type(width) is not int or not 2 <= width <= 32 for width in widths
    ):
        raise ValueError("state_bits must list four widths from 2 through 32")
    if not isinstance(updates, list) or len(updates) != 4:
        raise ValueError("next must list four state operands")
    if not isinstance(ops, list) or len(ops) > 256:
        raise ValueError("expected at most 256 operations")

    names = {name: (name, 32) for name in ("u", "s0", "s1", "s2", "s3")}
    counts = Counter()

    def operand(value, width):
        if type(value) is int:
            return str(signed(value, width))
        if not isinstance(value, str) or value not in names:
            raise ValueError(f"unknown operand: {value!r}")
        variable, actual = names[value]
        return variable if actual <= width else f"signed({variable}, {width})"

    code = ["def step(u, s0, s1, s2, s3):"]
    for index, row in enumerate(ops):
        if not isinstance(row, list) or len(row) < 3:
            raise ValueError("each operation must be an array of name, opcode, width and operands")
        name, op, width, *args = row
        if not isinstance(name, str) or not name.isidentifier() or name in names:
            raise ValueError(f"invalid or duplicate operation name: {name!r}")
        if not isinstance(op, str) or op not in ARITY or len(args) != ARITY[op]:
            raise ValueError(f"invalid operation: {op!r}")
        if type(width) is not int or width not in (32, 64):
            raise ValueError("operation width must be 32 or 64")
        if op in ("shl", "shr") and (type(args[1]) is not int or not 0 <= args[1] < width):
            raise ValueError("shift count must be a nonnegative literal smaller than the width")
        a, b, *rest = [operand(arg, width) for arg in args]
        if op == "select":
            expr = f"{b} if {a} else {rest[0]}"
        else:
            expr = f"{a} {BINARY[op]} {b}"
        actual = 32 if op == "ge" else width
        if op == "ge":
            expr = f"int({expr})"
        elif op not in ("select", "shr"):
            expr = f"signed({expr}, {width})"
        variable = f"v{index}"
        code.append(f"    {variable} = {expr}")
        names[name] = variable, actual
        counts[f"{op}{width}"] += 1

    output = operand(mapping["output"], 32)
    states = [f"signed({operand(value, 32)}, {width})" for value, width in zip(updates, widths)]
    code.append("    return " + ", ".join([output, *states]))
    namespace = {"signed": signed}
    exec("\n".join(code), namespace)
    cost = sum(count * (8 if name == "mul64" else 2 if name.endswith("64") else 1)
               for name, count in counts.items())
    return namespace["step"], {"cost": cost, "counts": dict(counts), "state_bits": sum(widths)}


def simulate(step, samples):
    state = (0, 0, 0, 0)
    output = []
    for sample in samples:
        bit, *state = step(sample, *state)
        if bit not in (-1, 1):
            raise ValueError(f"quantizer output must be -1 or +1, got {bit}")
        output.append(bit)
    return output


def fft(values):
    """Radix-2 FFT using only the Python standard library."""
    n = len(values)
    data = list(values)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            data[i], data[j] = data[j], data[i]
    size = 2
    roots = [cmath.exp(-2j * math.pi * k / n) for k in range(n // 2)]
    while size <= n:
        half, stride = size // 2, n // size
        for start in range(0, n, size):
            for k in range(half):
                left = data[start + k]
                right = data[start + k + half] * roots[k * stride]
                data[start + k] = left + right
                data[start + k + half] = left - right
        size *= 2
    return data


def measure(step, n, requested_hz, amplitude):
    tone_bin = round(requested_hz * n / FS)
    samples = [round(32767 * amplitude * math.sin(math.tau * tone_bin * i / n)) for i in range(n)]
    output = simulate(step, samples)
    window = [
        0.35875 - 0.48829 * math.cos(angle) + 0.14128 * math.cos(2 * angle)
        - 0.01168 * math.cos(3 * angle)
        for angle in (math.tau * i / n for i in range(n))
    ]
    spectrum = fft([value * weight for value, weight in zip(output, window)])
    power = [abs(value) ** 2 for value in spectrum[:n // 2 + 1]]
    signal = set(range(tone_bin - 4, tone_bin + 5))
    in_band = set(range(math.ceil(20 * n / FS), math.floor(20_000 * n / FS) + 1))
    harmonics = {
        index
        for center in range(2 * tone_bin, math.floor(20_000 * n / FS) + 5, tone_bin)
        for index in range(center - 4, center + 5)
    }
    signal_power = sum(power[index] for index in signal)
    if signal_power <= 0:
        raise ValueError("no signal power at the input tone")
    noise = sum(power[index] for index in in_band - signal - harmonics)
    noise_distortion = sum(power[index] for index in in_band - signal)
    sqnr = 10 * math.log10(signal_power / max(noise, 1e-300))
    sinad = 10 * math.log10(signal_power / max(noise_distortion, 1e-300))
    gain = 2 * abs(spectrum[tone_bin]) / sum(window) / amplitude
    return {
        "hz": round(tone_bin * FS / n, 2), "n": n, "amplitude": amplitude,
        "sqnr_db": round(sqnr, 3), "sinad_db": round(sinad, 3), "gain": round(gain, 6),
        "passed": sqnr >= 112 and 0.98 <= gain <= 1.02,
    }


def evaluate(mapping, tones):
    step, arithmetic = compile_mapping(mapping)
    result = {"arithmetic": arithmetic, "tones": [measure(step, *case) for case in tones]}
    # Require both polarities of an unseen input change to be tracked after settling.
    dc = [10240] * 8192 + [-10240] * 8192 + [4096] * 8192
    output = simulate(step, dc)
    result["tracking"] = all(
        abs(sum(output[end - 4096:end]) / 4096 - dc[end - 1] / 32768) <= 0.005
        for end in (8192, 16384, 24576)
    )
    return result


if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "mapping.json")
    result = evaluate(json.loads(path.read_text()), PUBLIC_TONES)
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["tracking"] and all(case["passed"] for case in result["tones"]) else 1)
