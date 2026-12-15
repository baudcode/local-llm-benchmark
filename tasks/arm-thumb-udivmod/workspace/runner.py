from builder import build
from validate import validate
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
    UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7,
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP, UC_ARM_REG_APSR,
)

_CODE_BASE = 0x10000
_CODE_SIZE = 0x2000
_ENTRY = 0x10001
_EXIT = 0x11000
_MAX_CYCLES = 1500

_SEEDS = [
    0x00000000, 0x00000001, 0x0000000F, 0x000000FF,
    0x0000FFFF, 0x00010000, 0x00010001, 0x00100000,
    0x01000000, 0x01000001, 0x0F0F0F0F, 0x12345678,
    0x55555555, 0x5A5A5A5A, 0x7FFFFFFF, 0x80000000,
    0x80000001, 0x9ABCDEF0, 0xA5A5A5A5, 0xDEADBEEF,
    0xFFFFFFFF, 0xFFFFFFFE, 0x7FFFFFFFFF, 0x00000002,
    0x00000003, 0x00000007, 0x0000001F, 0x00000100,
    0x00001000, 0x00010000, 0x00100000, 0x01000000,
    0x0F000000, 0xF0000000, 0xF0F0F0F0, 0x0FF00FF0,
    0x00FF00FF, 0x00000010, 0x00000020, 0x00000040,
    0x00000080, 0x00000200, 0x00000400, 0x00000800,
    0x00002000, 0x00004000, 0x00008000, 0x00020000,
    0x00040000, 0x00080000, 0x00200000, 0x00400000,
    0x00800000, 0x02000000, 0x04000000, 0x08000000,
    0x20000000, 0x40000000, 0x80000000, 0xC0000000,
    0xE0000000, 0xF0000000, 0xFC000000, 0xFE000000,
]


def run(code: bytes, pairs: list[tuple[int, int]]) -> list[tuple[int, int, int] | None]:
    validate(code)

    emu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    emu.mem_map(_CODE_BASE, _CODE_SIZE)
    emu.mem_write(_CODE_BASE, code)

    state = {
        "cycles": 0,
        "prev_pc": 0,
        "first": True,
        "stop": False,
    }

    def hook(uc, address, size, user_data):
        if state["stop"]:
            return
        if address >= _CODE_BASE + len(code):
            state["stop"] = True
            uc.emu_stop()
            return
        if code[address-_CODE_BASE:address-_CODE_BASE+2] == bytes.fromhex("ff e7"):
            state["cycles"] += 1
        if not state["first"]:
            if address != state["prev_pc"] + 2:
                state["cycles"] += 1
        state["first"] = False
        state["prev_pc"] = address
        state["cycles"] += 1

    emu.hook_add(UC_HOOK_CODE, hook)

    results: list[tuple[int, int, int] | None] = []

    for idx, (n, d) in enumerate(pairs):
        seed = _SEEDS[idx % len(_SEEDS)]

        for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
                     UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5,
                     UC_ARM_REG_R6, UC_ARM_REG_R7):
            emu.reg_write(reg, seed)

        emu.reg_write(UC_ARM_REG_LR, 0x11001)
        emu.reg_write(UC_ARM_REG_SP, 0x10FFF000)
        emu.reg_write(UC_ARM_REG_APSR, seed & 0xFFFFFFFF)

        state["cycles"] = 0
        state["prev_pc"] = 0
        state["first"] = True
        state["stop"] = False

        emu.reg_write(UC_ARM_REG_R0, n)
        emu.reg_write(UC_ARM_REG_R1, d)

        try:
            emu.emu_start(_ENTRY, _EXIT, count=_MAX_CYCLES)
        except Exception:
            results.append(None)
            continue

        if state["stop"]:
            results.append(None)
            continue

        pc = emu.reg_read(UC_ARM_REG_PC)
        if pc != _EXIT:
            results.append(None)
            continue

        state["cycles"] += 1  # bx lr costs 1 extra

        r0 = emu.reg_read(UC_ARM_REG_R0)
        r1 = emu.reg_read(UC_ARM_REG_R1)
        results.append((r0, r1, state["cycles"]))

    return results
