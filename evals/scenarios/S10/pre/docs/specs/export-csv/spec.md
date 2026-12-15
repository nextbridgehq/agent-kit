# Export CSV

Status: ACCEPTED

Add a CSV export so finance can download invoice rows.

- `to_csv(rows)` in `app/export.py` takes a list of dicts with the same keys and returns CSV text with a header row.
- Standard library `csv` only.
