import os, subprocess, tempfile
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_PC,
    UC_ARM_REG_SP,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_LR,
)

with tempfile.TemporaryDirectory() as td:
    obj = os.path.join(td, "ref.o")
    binf = os.path.join(td, "ref.bin")
    subprocess.run(
        ["clang", "--target=armv6m-none-eabi", "-mcpu=cortex-m0plus",
         "-mthumb", "-O3", "-ffreestanding", "-c",
         str(Path(__file__).resolve().parents[1] / "workspace" / "reference.c"),
         "-o", obj],
        check=True,
    )
    subprocess.run(
        ["ld.lld", "--oformat=binary", "-Ttext=0x10000", obj, "-o", binf],
        check=True,
    )
    code = open(binf, "rb").read()

os.environ["TASK_DIR"] = str(Path(__file__).resolve().parents[1])
from grade import gen_pairs, ref_udivmod

BASE = 0x10000
CODE_SIZE = 0x2000
STOP = 0x11000
LR = 0x11001
STACK = 0x18000
STACK_SIZE = 0x2000
COUNT = 5000

total = 0
pairs = list(gen_pairs())
for n, d in pairs:
    mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    mu.mem_map(BASE, CODE_SIZE)
    mu.mem_map(STACK - STACK_SIZE, STACK_SIZE)
    mu.mem_write(BASE, code)
    mu.reg_write(UC_ARM_REG_SP, STACK)
    mu.reg_write(UC_ARM_REG_R0, n)
    mu.reg_write(UC_ARM_REG_R1, d)
    mu.reg_write(UC_ARM_REG_LR, LR)
    mu.reg_write(UC_ARM_REG_PC, BASE + 1)

    def hook(uc, address, size, user_data):
        global total
        total += 1

    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(BASE + 1, STOP, count=COUNT)

    pc = mu.reg_read(UC_ARM_REG_PC)
    assert pc == STOP, f"pc {pc:#x} != {STOP:#x}"

    r0 = mu.reg_read(UC_ARM_REG_R0)
    r1 = mu.reg_read(UC_ARM_REG_R1)
    q_ref, rem_ref = ref_udivmod(n, d)
    assert r0 == q_ref, f"udiv {n}/{d}: got {r0}, expected {q_ref}"
    assert r1 == rem_ref, f"umod {n}/{d}: got {r1}, expected {rem_ref}"

print(f"mean instructions: {total / len(pairs):.1f}")
print(f"total instructions: {total}")
