"""CSV and TSV files — single responsibility: turning them into columns, rows and numbers."""

import csv
import io
import re
from dataclasses import dataclass
from decimal import Decimal

MAX_ROWS = 200_000
MAX_COLUMNS = 500
_DELIMITERS = (",", ";", "\t", "|")
_LINES_TO_JUDGE = 20

_DECORATION = re.compile(r"[\s\u00a0\u202f'’€$£¥₹%]")
_PLAIN = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d{1,3})?")
# 1,234.50 and the Indian 1,00,000
_COMMA_GROUPS = re.compile(r"[+-]?\d{1,3}(,\d{2,3})*,\d{3}(\.\d+)?")
_DECIMAL_COMMA = re.compile(r"[+-]?(\d+|\d{1,3}(\.\d{3})+)(,\d+)?")
# These cannot mean anything else, so they decide for the whole column
_SURELY_DECIMAL_COMMA = re.compile(r"[+-]?(\d+,(\d{1,2}|\d{4,})|\d{1,3}(\.\d{3})+,\d+)")


class TableError(ValueError):
    """Raised with a message for the user when a table cannot be read or analyzed."""


@dataclass
class Table:
    columns: list[str]
    rows: list[list[str]]

    def index_of(self, name: str) -> int:
        wanted = str(name).strip().casefold()
        for index, column in enumerate(self.columns):
            if column.casefold() == wanted:
                return index
        raise TableError(f"There is no column '{name}'. The columns are: {', '.join(self.columns)}.")

    def cells(self, index: int) -> list[str]:
        return [row[index] for row in self.rows]


def decode_text(data: bytes) -> str:
    """Text of a file; spreadsheet programs on Windows often save without UTF-8."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _delimiter_of(text: str) -> str:
    """The delimiter that splits the first lines into the most columns of the same number."""
    lines = [line for line in text[:100_000].splitlines() if line.strip()][:_LINES_TO_JUDGE]

    def score(delimiter: str) -> tuple[int, int]:
        widths = [len(row) for row in csv.reader(lines, delimiter=delimiter) if row]
        width = widths[0] if widths else 1
        return (sum(other == width for other in widths) if width > 1 else 0, width)

    return max(_DELIMITERS, key=score)


def _column_names(header: list[str]) -> list[str]:
    names: list[str] = []
    taken: set[str] = set()
    for position, cell in enumerate(header, start=1):
        base = name = " ".join(cell.split()) or f"Column {position}"
        number = 2
        while name.casefold() in taken:
            name = f"{base} ({number})"
            number += 1
        taken.add(name.casefold())
        names.append(name)
    return names


def read_table(text: str) -> Table:
    """The first line with content holds the names of the columns."""
    try:
        lines = csv.reader(io.StringIO(text, newline=""), delimiter=_delimiter_of(text))
        rows = []
        for row in lines:
            if any(cell.strip() for cell in row):
                rows.append([cell.strip() for cell in row])
            if len(rows) > MAX_ROWS + 1:
                raise TableError(f"The table has more than {MAX_ROWS:,} rows.")
    except csv.Error as error:
        raise TableError(f"The table cannot be read: {error}.") from error
    if not rows:
        raise TableError("The table is empty.")
    width = max(len(row) for row in rows)
    if width > MAX_COLUMNS:
        raise TableError(f"The table has more than {MAX_COLUMNS} columns.")
    padded = [row + [""] * (width - len(row)) for row in rows]
    return Table(_column_names(padded[0]), padded[1:])


def _bare(cell: str) -> str:
    bare = _DECORATION.sub("", cell).replace("−", "-")
    return f"-{bare[1:-1]}" if bare.startswith("(") and bare.endswith(")") else bare


def numbers_of(cells: list[str]) -> list[Decimal | None]:
    """Every cell of a column as a number, or None. The whole column is read in the same notation."""
    bare_cells = [_bare(cell) for cell in cells]
    has_decimal_comma = any(_SURELY_DECIMAL_COMMA.fullmatch(cell) for cell in bare_cells)

    def number(cell: str) -> Decimal | None:
        if has_decimal_comma and _DECIMAL_COMMA.fullmatch(cell):
            return Decimal(cell.replace(".", "").replace(",", "."))
        if _PLAIN.fullmatch(cell):
            return Decimal(cell)
        if not has_decimal_comma and _COMMA_GROUPS.fullmatch(cell):
            return Decimal(cell.replace(",", ""))
        return None

    return [number(cell) for cell in bare_cells]
