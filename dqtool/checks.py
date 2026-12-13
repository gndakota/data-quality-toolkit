"""Column rules and duplicate detection for a single CSV export."""

import re
from collections import defaultdict
from datetime import date

from .reader import read_csv


def _is_date(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


VALIDATORS = {
    "integer": re.compile(r"[+-]?[0-9]+").fullmatch,
    "decimal": re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?").fullmatch,
    "date": _is_date,
    "boolean": lambda value: value.lower() in {"true", "false", "1", "0"},
    "email": re.compile(r"[^@\s]+@[^@.\s]+(?:\.[^@.\s]+)+").fullmatch,
}


def _duplicates(index):
    return [numbers for numbers in index.values() if len(numbers) > 1]


def check(path, key=None, types=None):
    """Report one-based data record numbers, without returning any cell values."""
    types = types or {}
    for kind in types.values():
        if kind not in VALIDATORS:
            raise ValueError(
                f"unknown type {kind!r}, choose from {', '.join(VALIDATORS)}"
            )

    required = list(types)
    if key is not None:
        required.append(key)
    by_row = defaultdict(list)
    by_key = defaultdict(list)
    count = 0
    with read_csv(path, required) as (header, rows):
        columns = [
            {"name": name, "type": types.get(name), "missing": [], "invalid": []}
            for name in header
        ]
        key_index = header.index(key) if key is not None else None
        for count, row in rows:
            by_row[tuple(row)].append(count)
            if key_index is not None and row[key_index].strip():
                by_key[row[key_index]].append(count)
            for column, value in zip(columns, row):
                if not value.strip():
                    column["missing"].append(count)
                elif column["type"] and not VALIDATORS[column["type"]](value):
                    column["invalid"].append(count)
    return {
        "rows": count,
        "key": key,
        "columns": columns,
        "duplicate_rows": _duplicates(by_row),
        "duplicate_keys": _duplicates(by_key),
    }


def has_findings(report):
    """A header alone cannot demonstrate a successful export."""
    return (
        report["rows"] == 0
        or bool(report["duplicate_rows"] or report["duplicate_keys"])
        or any(c["missing"] or c["invalid"] for c in report["columns"])
    )
