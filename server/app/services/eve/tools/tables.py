"""Eve table tool definition — single responsibility: calculations with CSV files."""

from app.services.charts import CHART_TYPES
from app.services.prompts.tables import TABLE_DESCRIPTIONS as D
from app.services.tables.analysis import FILTERS, MAX_RESULT_ROWS, METRICS

_COLUMN = {"type": "string"}

TABLE_TOOLS: list[dict] = [
    {
        "type": "function",
        "name": "analyze_table",
        "description": D["analyze_table"],
        "parameters": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "minLength": 1, "description": D["analyze_table.source"]},
                "filters": {
                    "type": "array",
                    "description": D["analyze_table.filters"],
                    "items": {
                        "type": "object",
                        "properties": {
                            "column": _COLUMN,
                            "operator": {"type": "string", "enum": list(FILTERS)},
                            "value": {"type": "string"},
                        },
                        "required": ["column", "operator"],
                    },
                },
                "group_by": {"type": "array", "items": _COLUMN, "description": D["analyze_table.group_by"]},
                "metrics": {
                    "type": "array",
                    "description": D["analyze_table.metrics"],
                    "items": {
                        "type": "object",
                        "properties": {"function": {"type": "string", "enum": list(METRICS)}, "column": _COLUMN},
                        "required": ["function"],
                    },
                },
                "sort_by": {"type": "string", "description": D["analyze_table.sort_by"]},
                "descending": {"type": "boolean"},
                "limit": {
                    "type": "integer", "minimum": 1, "maximum": MAX_RESULT_ROWS, "description": D["analyze_table.limit"],
                },
                "chart": {
                    "type": "object",
                    "description": D["analyze_table.chart"],
                    "properties": {"type": {"type": "string", "enum": list(CHART_TYPES)}, "title": {"type": "string"}},
                    "required": ["type"],
                },
            },
            "required": ["source"],
            "additionalProperties": False,
        },
        "strict": False,
    }
]
