"""Validate CSV exports and reconcile them by exact string keys."""

from collections import Counter

from .checks import check
from .reader import read_csv

__all__ = ["check", "compare"]
__version__ = "0.1.0"


def _load(path, key):
    records = {}
    counts = Counter()
    with read_csv(path, [key]) as (header, rows):
        for number, row in rows:
            record = dict(zip(header, row))
            identifier = record[key]
            if not identifier.strip():
                raise ValueError(f"{path}: record {number}: empty key")
            counts[identifier] += 1
            records[identifier] = record
    return set(header), records, counts


def compare(left, right, key):
    """Report differences without choosing a winner for duplicate keys."""
    columns, a, ca = _load(left, key)
    other, b, cb = _load(right, key)
    if columns != other:
        raise ValueError("CSV column names differ")
    changed = {}
    for identifier in sorted(a.keys() & b.keys()):
        if ca[identifier] != 1 or cb[identifier] != 1:
            continue
        fields = sorted(c for c in columns if a[identifier][c] != b[identifier][c])
        if fields:
            changed[identifier] = fields
    return {
        "only_left": sorted(a.keys() - b.keys()),
        "only_right": sorted(b.keys() - a.keys()),
        "duplicates_left": {k: v for k, v in ca.items() if v > 1},
        "duplicates_right": {k: v for k, v in cb.items() if v > 1},
        "changed": changed,
    }
