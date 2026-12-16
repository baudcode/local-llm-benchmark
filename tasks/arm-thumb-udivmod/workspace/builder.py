import pathlib
import re
import subprocess
import tempfile

_ALLOWED_LINE = re.compile(
    r"""
    (?:
        \.thumb_func
        |
        \.thumb
        |
        \.text
        |
        \.syntax\s+unified
        |
        \.global\s+[A-Za-z_][A-Za-z0-9_]*
        |
        [A-Za-z_][A-Za-z0-9_]*\s*:\s*
        |
        \.L[A-Za-z0-9_]+\s*:\s*
        |
        [0-9]+\s*:\s*
        |
        [A-Za-z]+\s+[A-Za-z0-9_.,#\-+\s]*
        |
        [A-Za-z]+
    )
    $
    """,
    re.VERBOSE,
)


_FORBIDDEN = re.compile(r'[;\\/*\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')


def build(path: pathlib.Path) -> bytes:
    src = path.read_text('ascii')
    if len(src) > 65536:
        raise ValueError('Source exceeds 64 KB')


    lines = []
    for raw in src.splitlines():
        line = re.sub(r'(@|//).*', '', raw).strip()
        if not line:
            continue
        if not _ALLOWED_LINE.match(line):
            raise ValueError(f'Invalid line: {line!r}')
        lines.append(line)

    asm = '\n'.join(lines) + '\n'

    if _FORBIDDEN.search(asm):
        raise ValueError('Forbidden character in source')

    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        s_file = td / 'div.S'
        o_file = td / 'div.o'
        bin_file = td / 'div.bin'
        s_file.write_text(asm, 'ascii')

        try:
            subprocess.run(
                ['clang', '--target=armv6m-none-eabi',
                 '-mcpu=cortex-m0plus', '-mthumb',
                 '-x', 'assembler', '-c',
                 str(s_file), '-o', str(o_file)],
                capture_output=True, timeout=30, check=True,
            )
        except subprocess.CalledProcessError as e:
            raise ValueError(
                f'Compilation failed:\n{e.stderr.decode(errors="replace")}'
            )
        except subprocess.TimeoutExpired:
            raise ValueError('Compilation timed out')

        try:
            subprocess.run(
                ['ld.lld', '--oformat=binary',
                 '-Ttext=0x10000',
                 str(o_file), '-o', str(bin_file)],
                capture_output=True, timeout=30, check=True,
            )
        except subprocess.CalledProcessError as e:
            raise ValueError(
                f'Link failed:\n{e.stderr.decode(errors="replace")}'
            )
        except subprocess.TimeoutExpired:
            raise ValueError('Link timed out')

        code = bin_file.open('rb').read(65537)
    if not code:
        raise ValueError('Output is empty')
    if len(code) % 2 != 0:
        raise ValueError('Output length is not even')
    if len(code) > 1024:
        raise ValueError(f'Output {len(code)} bytes exceeds 1024')

    return code
