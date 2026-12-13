"""Shared CSV dialect and structural checks."""

import csv
from contextlib import contextmanager


def _records(reader, size, path):
    # Count logical records so quoted line breaks don't change issue numbers.
    for number, row in enumerate(reader, start=1):
        if len(row) != size:
            raise ValueError(
                f"{path}: record {number}: expected {size} columns, got {len(row)}"
            )
        yield number, row


@contextmanager
def read_csv(path, required):
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            header = next(reader, [])
            if not header or any(not name.strip() for name in header):
                raise ValueError(f"{path}: expected non-empty column names")
            if len(header) != len(set(header)):
                raise ValueError(f"{path}: duplicate column names")
            for name in required:
                if name not in header:
                    raise ValueError(f"{path}: unknown column {name!r}")
            yield header, _records(reader, len(header), path)
        except csv.Error as exc:
            raise ValueError(
                f"{path}: CSV error near line {reader.line_num}: {exc}"
            ) from exc
        except UnicodeDecodeError as exc:
            raise ValueError(f"{path}: expected UTF-8 input") from exc
