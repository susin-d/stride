"""Table handlers — single responsibility: calculations with CSV files, and their charts."""

from typing import Any

from app.db import SqlClient
from app.services.tables import TableError, analyze_table, decode_text, read_table

_OPTIONS = ("filters", "group_by", "metrics", "sort_by", "descending", "limit")


def _draw(user_id: str, result: dict[str, Any], group_by: list[str], chart: dict[str, Any]) -> str:
    from app.services.charts import render_chart
    from app.services.eve.handlers.artifacts import save_media_file

    if not group_by:
        raise TableError("A chart needs 'group_by'.")
    metric = len(group_by)
    points = [row for row in result["rows"] if isinstance(row[metric], (int, float))]
    labels = [" / ".join(row[:metric]) or "(empty)" for row in points]
    title = chart.get("title") or f"{result['columns'][metric]} by {', '.join(group_by)}"
    return save_media_file(user_id, "chart", "png", render_chart(chart["type"], labels, [row[metric] for row in points], title))


def handle_analyze_table(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, str | None, None]:
    from app.services.source_files import fetch_source_bytes

    data, _ = fetch_source_bytes(user_id, arguments["source"])
    options = {name: arguments[name] for name in _OPTIONS if arguments.get(name) is not None}
    result = analyze_table(read_table(decode_text(data)), **options)
    chart = arguments.get("chart")
    if not chart:
        return result, None, None
    result["path"] = _draw(user_id, result, arguments.get("group_by") or [], chart)
    return result, "workspace-files", None
