"""validate.py – Thumb halfword validator for a constrained subset."""


def validate(code: bytes) -> None:
    """Raise ValueError if *code* contains any disallowed little-endian
    Thumb halfword.  The length of *code* must be even."""

    n = len(code)
    if n % 2:
        raise ValueError("code length must be even")

    # Decode all halfwords up front (little-endian)
    hw = [int.from_bytes(code[i:i + 2], "little") for i in range(0, n, 2)]

    for offset in range(0, n, 2):
        h = hw[offset // 2]
        # ---- unconditional branch (B <imm11>) 0xE000..0xE7FF ----
        if 0xE000 <= h <= 0xE7FF:
            imm11 = h & 0x7FF
            if imm11 & 0x400:
                imm11 -= 0x800
            target = offset + 4 + 2 * imm11
            if not (0 <= target < n):
                raise ValueError(
                    f"0x{offset:04X}: branch target 0x{target:04X} out of code")
            continue

        # ---- conditional branch (B<cond>) 0xD000..0xDDFF ----
        if 0xD000 <= h <= 0xDDFF:
            imm8 = h & 0xFF
            if imm8 == 0xFF:
                raise ValueError(
                    f"0x{offset:04X}: conditional branch imm8=0xFF rejected")
            if imm8 & 0x80:
                imm8 -= 0x100
            target = offset + 4 + 2 * imm8
            if not (0 <= target < n):
                raise ValueError(
                    f"0x{offset:04X}: branch target 0x{target:04X} out of code")
            continue

        # ---- 0xDE00..0xDFFF rejected ----
        if 0xDE00 <= h <= 0xDFFF:
            raise ValueError(
                f"0x{offset:04X}: 0x{h:04X} in rejected range 0xDE00..0xDFFF")

        # ---- 0x0000..0x43FF allowed, except 0x4340..0x437F (MUL) ----
        if 0x0000 <= h <= 0x43FF:
            if 0x4340 <= h <= 0x437F:
                raise ValueError(f"0x{offset:04X}: MUL 0x{h:04X} disallowed")
            continue

        # ---- 0x4400..0x46FF: only if bits 6 AND 7 are both clear ----
        if 0x4400 <= h <= 0x46FF:
            if (h >> 6) & 0x3:
                raise ValueError(
                    f"0x{offset:04X}: 0x{h:04X} has bits 6/7 set")
            continue

        # ---- 0x4770 (BX LR) ----
        if h == 0x4770:
            continue

        # ---- 0xB200..0xB2FF ----
        if 0xB200 <= h <= 0xB2FF:
            continue

        # ---- 0xBA00..0xBAFF except 0xBA80..0xBABF ----
        if 0xBA00 <= h <= 0xBAFF:
            if 0xBA80 <= h <= 0xBABF:
                raise ValueError(
                    f"0x{offset:04X}: 0x{h:04X} in excluded range")
            continue

        # ---- 0xBF00 (NOP / hint space) ----
        if h == 0xBF00:
            continue

        # ---- anything else ----
        raise ValueError(f"0x{offset:04X}: 0x{h:04X} not in allowed set")
