"""Colors, bars and tables for terminal output, with the standard library only."""

import os
import re
from dataclasses import dataclass
from typing import TextIO

CODES = {"bold": "1", "dim": "2", "red": "31", "green": "32", "yellow": "33", "blue": "34", "magenta": "35", "cyan": "36"}
ANSI = re.compile(r"\x1b\[[0-9;]*m")
RESET = "\x1b[0m"
PART_CELLS = " ▏▎▍▌▋▊▉"
GUTTER = "  "


@dataclass(frozen=True)
class Painter:
    """Adds color codes to text, or returns the text unchanged when color is off."""

    color: bool

    def __call__(self, text: str, *styles: str) -> str:
        """Return the text in the given styles, for example ``"green", "bold"``."""
        if not self.color or not styles:
            return text
        return f"\x1b[{';'.join(CODES[style] for style in styles)}m{text}{RESET}"


@dataclass(frozen=True)
class Column:
    """One table column. A narrow terminal drops the column with the highest ``drop_order`` first; 0 is never dropped."""

    title: str
    align: str = "left"
    drop_order: int = 0


def is_terminal(stream: TextIO) -> bool:
    """Return True when the output goes to a person, not to a file or a pipe."""
    return bool(os.environ.get("FORCE_COLOR")) or stream.isatty()


def use_color(stream: TextIO) -> bool:
    """Return True when the output can have colors. ``NO_COLOR`` turns them off and ``FORCE_COLOR`` turns them on."""
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return stream.isatty() and os.environ.get("TERM") != "dumb"


def strip(text: str) -> str:
    """Remove the color codes from a text."""
    return ANSI.sub("", text)


def visible_len(text: str) -> int:
    """Return the number of terminal cells that a text fills."""
    return len(strip(text))


def pad(text: str, width: int, align: str) -> str:
    """Fill a text with spaces to a width in terminal cells."""
    space = " " * (width - visible_len(text))
    return space + text if align == "right" else text + space


def flow(parts: list[str], separator: str, width: int) -> list[str]:
    """Join parts into lines that fit a width; a part is never cut."""
    lines: list[str] = []
    for part in parts:
        if lines and visible_len(lines[-1]) + visible_len(separator) + visible_len(part) <= width:
            lines[-1] += separator + part
        else:
            lines.append(part)
    return lines


def bar(share: float, cells: int, paint: Painter, style: str) -> str:
    """Draw a bar for a share of a limit. A share above 1 fills the bar.

    Args:
        share: Part of the limit that is used; 1.0 is the limit.
        cells: Width of the bar in terminal cells.
        paint: Painter of the output.
        style: Color of the filled part.

    Returns:
        The bar, with a resolution of one eighth of a cell.
    """
    filled = min(max(share, 0.0), 1.0) * cells
    full = int(filled)
    part = PART_CELLS[int((filled - full) * 8)].strip()
    empty = cells - full - len(part)
    return paint("█" * full + part, style) + paint("░" * empty, "dim")


def _kept(columns: list[Column], widths: list[int], width: int) -> list[int]:
    """Return the indexes of the columns that fit a terminal width."""
    kept = list(range(len(columns)))
    while sum(widths[i] for i in kept) + len(GUTTER) * (len(kept) - 1) > width:
        droppable = [i for i in kept if columns[i].drop_order]
        if not droppable:
            break
        kept.remove(max(droppable, key=lambda i: columns[i].drop_order))
    return kept


def render_table(columns: list[Column], rows: list[list[str]], paint: Painter, width: int) -> list[str]:
    """Build the lines of a table with aligned columns.

    Args:
        columns: Title, alignment and drop order of each column.
        rows: Cells of each row; a cell can have color codes.
        paint: Painter of the output.
        width: Width of the terminal in cells.

    Returns:
        The title line, a rule and one line for each row. All lines have the same width.
    """
    widths = [max(map(visible_len, [column.title, *(row[i] for row in rows)])) for i, column in enumerate(columns)]
    kept = _kept(columns, widths, width)
    lines = [GUTTER.join(paint(pad(columns[i].title, widths[i], columns[i].align), "bold") for i in kept)]
    lines.append(GUTTER.join(paint("─" * widths[i], "dim") for i in kept))
    lines += [GUTTER.join(pad(row[i], widths[i], columns[i].align) for i in kept) for row in rows]
    return lines
