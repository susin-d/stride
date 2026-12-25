"""Table analysis — single responsibility: a fixed set of operations on a table.

Eve chooses the operations; code that she writes is never run.
"""

import statistics
from collections.abc import Callable
from decimal import Decimal
from typing import Any

from app.services.tables.reader import Table, TableError, numbers_of

MAX_RESULT_ROWS = 100
DEFAULT_RESULT_ROWS = 50
MAX_METRICS = 10
_DECIMALS = 6
_EXAMPLES = 3

FILTERS = (
    "equals", "not_equals", "contains", "greater_than", "less_than", "at_least", "at_most", "is_empty", "not_empty",
)  # fmt: skip
_COMPARISONS: dict[str, Callable[[Any, Any], bool]] = {
    "greater_than": lambda cell, value: cell > value,
    "less_than": lambda cell, value: cell < value,
    "at_least": lambda cell, value: cell >= value,
    "at_most": lambda cell, value: cell <= value,
}
_NUMBER_METRICS: dict[str, Callable[[list[Decimal]], Any]] = {
    "sum": sum,
    "average": lambda values: sum(values) / len(values),
    "median": statistics.median,
    "min": min,
    "max": max,
}
METRICS = ("count", "count_unique", *_NUMBER_METRICS)

Cell = str | int | float | None


def _plain(value: Any) -> Cell:
    """A number that JSON can carry, without the traces of a long division."""
    if not isinstance(value, Decimal):
        return value
    rounded = round(float(value), _DECIMALS)
    return int(rounded) if rounded.is_integer() else rounded


def _matcher(cells: list[str], operator: str, value: Any) -> Callable[[int], bool]:
    if operator not in FILTERS:
        raise TableError(f"The filter '{operator}' does not exist. Use one of: {', '.join(FILTERS)}.")
    if operator in ("is_empty", "not_empty"):
        return lambda row: (cells[row] == "") == (operator == "is_empty")
    wanted = "" if value is None else str(value).strip()
    text = wanted.casefold()
    if operator == "contains":
        return lambda row: text in cells[row].casefold()
    number = numbers_of([wanted])[0]
    numbers = numbers_of(cells) if number is not None else []
    if operator in ("equals", "not_equals"):
        same = operator == "equals"
        return lambda row: (
            cells[row].casefold() == text or (number is not None and numbers[row] == number)
        ) == same
    compare = _COMPARISONS[operator]
    if number is not None:
        return lambda row: numbers[row] is not None and compare(numbers[row], number)
    # Dates like 2026-01-31 are in the right order as text
    return lambda row: cells[row] != "" and compare(cells[row].casefold(), text)


def _filtered(table: Table, filters: list[dict[str, Any]]) -> Table:
    matchers = [
        _matcher(table.cells(table.index_of(rule["column"])), rule.get("operator", "equals"), rule.get("value"))
        for rule in filters
    ]
    return Table(table.columns, [row for index, row in enumerate(table.rows) if all(match(index) for match in matchers)])


class _Metric:
    """One calculated column of the result, such as "sum of Amount"."""

    def __init__(self, table: Table, function: str, column: str | None):
        if function not in METRICS:
            raise TableError(f"The calculation '{function}' does not exist. Use one of: {', '.join(METRICS)}.")
        if not column and function != "count":
            raise TableError(f"Name the column for '{function}'.")
        index = table.index_of(column) if column else None
        self.function = function
        self.column = table.columns[index] if index is not None else None
        self.label = f"{function.replace('_', ' ')} of {self.column}" if self.column else "count"
        self._cells = table.cells(index) if index is not None else []
        self._numbers = numbers_of(self._cells) if function in _NUMBER_METRICS else []
        self._has_numbers = any(number is not None for number in self._numbers)
        if function in _NUMBER_METRICS and table.rows and not self._has_numbers and function not in ("min", "max"):
            raise TableError(f"The column '{self.column}' has no numbers.")
        self.ignored = (
            sum(number is None and cell != "" for number, cell in zip(self._numbers, self._cells))
            if self._has_numbers
            else 0
        )

    def of(self, rows: list[int]) -> Cell:
        if self.function == "count":
            return sum(self._cells[row] != "" for row in rows) if self.column else len(rows)
        if self.function == "count_unique":
            return len({self._cells[row] for row in rows} - {""})
        if self._has_numbers:
            values: list[Any] = [self._numbers[row] for row in rows if self._numbers[row] is not None]
        else:
            values = [self._cells[row] for row in rows if self._cells[row]]
        return _plain(_NUMBER_METRICS[self.function](values)) if values else None


def _grouped(table: Table, group_by: list[str], metrics: list[_Metric]) -> tuple[list[str], list[list[Cell]]]:
    indexes = [table.index_of(name) for name in group_by]
    groups: dict[tuple[str, ...], list[int]] = {} if indexes else {(): list(range(len(table.rows)))}
    if indexes:
        for position, row in enumerate(table.rows):
            groups.setdefault(tuple(row[index] for index in indexes), []).append(position)
    columns = [table.columns[index] for index in indexes] + [metric.label for metric in metrics]
    return columns, [[*key, *(metric.of(rows) for metric in metrics)] for key, rows in groups.items()]


def _sorted(columns: list[str], rows: list[list[Cell]], sort_by: str, descending: bool) -> list[list[Cell]]:
    names = [column.casefold() for column in columns]
    wanted = sort_by.strip().casefold()
    # "Amount" also means "sum of Amount"
    index = next((i for i, name in enumerate(names) if name == wanted), None)
    if index is None:
        index = next((i for i, name in enumerate(names) if name.endswith(f" of {wanted}")), None)
    if index is None:
        raise TableError(f"Cannot sort by '{sort_by}'. The columns of the result are: {', '.join(columns)}.")
    cells = ["" if row[index] is None else str(row[index]) for row in rows]
    numbers = numbers_of(cells)
    order = range(len(rows))
    with_number = sorted((i for i in order if numbers[i] is not None), key=lambda i: numbers[i], reverse=descending)
    with_text = sorted(
        (i for i in order if numbers[i] is None and cells[i]), key=lambda i: cells[i].casefold(), reverse=descending
    )
    empty = [i for i in order if not cells[i]]
    return [rows[i] for i in [*with_number, *with_text, *empty]]


def _overview(table: Table) -> list[dict[str, Any]]:
    described = []
    for index, name in enumerate(table.columns):
        cells = table.cells(index)
        filled = [cell for cell in cells if cell]
        numbers = [number for number in numbers_of(cells) if number is not None]
        column: dict[str, Any] = {"name": name, "empty": len(cells) - len(filled), "unique": len(set(filled))}
        if numbers and len(numbers) == len(filled):
            column |= {"type": "number", **{key: _plain(_NUMBER_METRICS[key](numbers)) for key in ("min", "max", "average")}}
        else:
            column |= {"type": "text", "examples": list(dict.fromkeys(filled))[:_EXAMPLES]}
        described.append(column)
    return described


def analyze_table(
    table: Table,
    *,
    filters: list[dict[str, Any]] | None = None,
    group_by: list[str] | None = None,
    metrics: list[dict[str, Any]] | None = None,
    sort_by: str | None = None,
    descending: bool = False,
    limit: int = DEFAULT_RESULT_ROWS,
) -> dict[str, Any]:
    """Filter, then group and calculate, then sort. Without any of these: what the columns contain."""
    if len(metrics or []) > MAX_METRICS:
        raise TableError(f"Ask for at most {MAX_METRICS} calculations at once.")
    if not (filters or group_by or metrics or sort_by):
        return {"row_count": len(table.rows), "columns": _overview(table), "first_rows": table.rows[:_EXAMPLES]}
    chosen = _filtered(table, filters or [])
    calculated: list[_Metric] = []
    if group_by or metrics:
        requested = metrics or [{"function": "count"}]
        calculated = [_Metric(chosen, metric["function"], metric.get("column")) for metric in requested]
        columns, rows = _grouped(chosen, group_by or [], calculated)
    else:
        columns, rows = chosen.columns, chosen.rows
    if sort_by:
        rows = _sorted(columns, rows, sort_by, descending)
    result: dict[str, Any] = {
        "row_count": len(table.rows),
        "matching_rows": len(chosen.rows),
        "columns": columns,
        "rows": rows[: max(1, min(limit, MAX_RESULT_ROWS))],
        "result_rows": len(rows),
    }
    ignored = {metric.column: metric.ignored for metric in calculated if metric.ignored}
    if ignored:
        result["cells_without_a_number"] = ignored
    return result
