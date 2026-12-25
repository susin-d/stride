"""Texts for the tool that calculates with tables."""

TABLE_DESCRIPTIONS = {
    "analyze_table": (
        "Calculate with a CSV or TSV file: filter, group, sum, average and sort, with an optional chart. "
        "Always use it for numbers from a table instead of calculating yourself. "
        "Call it with only the source first to see the columns."
    ),
    "analyze_table.source": "Workspace path such as uploads/sales.csv, or a web address",
    "analyze_table.filters": "Only rows that match all of these",
    "analyze_table.group_by": "One result row for each value of these columns",
    "analyze_table.metrics": "What to calculate, for each group or for all rows. count needs no column.",
    "analyze_table.sort_by": "A column of the result, such as 'sum of Amount'",
    "analyze_table.limit": "Most rows to return, up to 100",
    "analyze_table.chart": "Draws the first calculation for each group. The user sees the chart in the chat.",
}
