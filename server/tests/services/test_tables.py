"""Reading tables and calculating with them."""

import pytest

from app.services.tables import TableError, analyze_table, decode_text, read_table

SALES = """Region,Date,Amount
North,2026-01-05,"1,200.50"
South,2026-01-06,300
North,2026-02-01,$99.5
,2026-02-02,n/a
"""


def _result(text=SALES, **options):
    result = analyze_table(read_table(text), **options)
    return result["columns"], result["rows"], result


def test_groups_calculate_and_sort():
    metrics = [{"function": "sum", "column": "amount"}, {"function": "average", "column": "Amount"}, {"function": "count"}]
    columns, rows, result = _result(group_by=["region"], metrics=metrics, sort_by="Amount", descending=True)
    assert columns == ["Region", "sum of Amount", "average of Amount", "count"]
    # A group without any number stays, and comes last
    assert rows == [["North", 1300, 650, 2], ["South", 300, 300, 1], ["", None, None, 1]]
    assert result["cells_without_a_number"] == {"Amount": 1}
    assert _result(metrics=[{"function": "count_unique", "column": "Region"}])[1] == [[2]]
    assert _result(metrics=[{"function": "max", "column": "Date"}])[1] == [["2026-02-02"]]


@pytest.mark.parametrize(
    ("operator", "value", "count"),
    [
        ("greater_than", "300", 1), ("at_least", "300", 2), ("less_than", "300", 1), ("at_most", 300, 2),
        ("equals", "1200.5", 1), ("not_equals", "300", 3), ("contains", "N/", 1),
    ],
)  # fmt: skip
def test_filters_compare_numbers(operator, value, count):
    rule = {"column": "Amount", "operator": operator, "value": value}
    assert _result(filters=[rule])[2]["matching_rows"] == count


def test_filters_on_dates_and_empty_cells():
    assert _result(filters=[{"column": "Date", "operator": "at_least", "value": "2026-02-01"}])[2]["matching_rows"] == 2
    assert _result(filters=[{"column": "Region", "operator": "is_empty"}])[2]["matching_rows"] == 1
    nothing = [{"column": "Region", "operator": "equals", "value": "West"}]
    assert _result(filters=nothing, metrics=[{"function": "sum", "column": "Amount"}])[1] == [[None]]


@pytest.mark.parametrize(
    ("cells", "total"),
    [
        (["1.234,50", "2"], 1236.5),
        (["1,00,000", "1,234"], 101234),
        (["0,5", "1.500"], 1500.5),
        (["(12)", "10%", "1e2"], 98),
        (["0.1", "0.2"], 0.3),
    ],
)
def test_number_notations(cells, total):
    text = "n\tx\n" + "\n".join(f"{cell}\ta" for cell in cells)
    assert _result(text, metrics=[{"function": "sum", "column": "n"}])[1] == [[total]]


def test_overview_and_unusual_files():
    table = read_table("Name;;name\n\nA;1\nB;2;x;extra\n")
    assert table.columns == ["Name", "Column 2", "name (2)", "Column 4"]
    assert table.rows == [["A", "1", "", ""], ["B", "2", "x", "extra"]]
    overview = analyze_table(table)
    assert overview["row_count"] == 2
    assert overview["columns"][1] == {
        "name": "Column 2", "empty": 0, "unique": 2, "type": "number", "min": 1, "max": 2, "average": 1.5,
    }  # fmt: skip
    assert decode_text("Größe".encode("cp1252")) == decode_text("Größe".encode("utf-16")) == "Größe"


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"group_by": ["Country"]}, "Region, Date, Amount"),
        ({"metrics": [{"function": "sum", "column": "Region"}]}, "no numbers"),
        ({"metrics": [{"function": "sum"}]}, "Name the column"),
        ({"metrics": [{"function": "eval", "column": "Amount"}]}, "does not exist"),
        ({"group_by": ["Region"], "sort_by": "Date"}, "Cannot sort"),
    ],
)
def test_mistakes_are_explained(options, message):
    with pytest.raises(TableError, match=message):
        _result(**options)
    with pytest.raises(TableError, match="empty"):
        read_table(" \n")
