"""Self-contained reports. All data enters the markup as escaped text."""

from html import escape
from importlib.resources import files

from . import __version__
from .checks import has_findings


def _text(value):
    return f"<code>{escape(value)}</code>"


def _table(headers, rows):
    head = "".join(f'<th scope="col">{escape(h)}</th>' for h in headers)
    body = ""
    for row in rows:
        cells = "".join(
            f'<td data-label="{escape(label)}"><div>{cell}</div></td>'
            for label, cell in zip(headers, row, strict=True)
        )
        body += f"<tr>{cells}</tr>"
    return f"<div class='scroll'><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def _page(title, source, status, metrics, body):
    css = files("dqtool").joinpath("report.css").read_text(encoding="utf-8")
    cards = "".join(
        f"<div><dt>{escape(label)}</dt><dd>{count:,}</dd></div>"
        for label, count in metrics
    )
    badge = "warn" if status else "pass"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{title} | Data Quality Toolkit</title>
<style>{css}</style>
</head>
<body>
<main>
<header><strong><span aria-hidden="true">✓</span> Data Quality Toolkit</strong>
<small>Offline report &nbsp; / &nbsp; v{__version__}</small></header>
<div class="intro"><h1>{title}</h1><b class="{badge}">{status or "Passed"}</b></div>
<p class="source">{source}</p>
<dl>{cards}</dl>
{body}
<footer>Data Quality Toolkit &nbsp; / &nbsp; Generated locally. Review identifiers and file names before sharing.</footer>
</main>
</body>
</html>
"""


def _numbers(numbers):
    if not numbers:
        return '<span class="muted">—</span>'
    return ", ".join(str(n) for n in numbers)


def render_check(report, filename):
    columns = report["columns"]
    count = report["rows"]
    key = report["key"]
    source = f"Source {_text(filename)}"
    if key is not None:
        source += f" &nbsp; / &nbsp; Key {_text(key)}"
    metrics = [
        ("Records", count),
        ("Missing cells", sum(len(c["missing"]) for c in columns)),
        ("Invalid cells", sum(len(c["invalid"]) for c in columns)),
        ("Repeated rows¹", len(report["duplicate_rows"])),
    ]
    if key is not None:
        metrics.append(("Repeated keys¹", len(report["duplicate_keys"])))
    status = "Review needed" if has_findings(report) else ""
    if not count:
        body = "<section><h2>Empty export</h2><p>Only the header was found. Check the export filters and date range.</p></section>"
    else:
        rows = []
        for column in columns:
            missing = column["missing"]
            filled = count - len(missing)
            coverage = (
                f'<meter min="0" max="{count}" value="{filled}" aria-label="Filled records"></meter>'
                f" {filled / count:.1%}"
            )
            rows.append(
                (
                    _text(column["name"]),
                    escape(column["type"] or "Any"),
                    coverage,
                    _numbers(missing),
                    _numbers(column["invalid"]),
                )
            )
        body = (
            "<section><h2>Column checks</h2>"
            "<p>Record numbers start at 1 after the header. Missing cells skip type checks.</p>"
            + _table(
                ["Column", "Rule", "Filled", "Missing · records", "Invalid · records"],
                rows,
            )
            + "</section>"
        )
        groups = [
            (
                "Exact row",
                _numbers(group),
                "All fields match. Verify before removing a copy.",
            )
            for group in report["duplicate_rows"]
        ]
        groups.extend(
            (
                "Same key",
                _numbers(group),
                f"Check which record to keep for this {_text(key)}.",
            )
            for group in report["duplicate_keys"]
        )
        if groups:
            body += (
                "<section><h2>Duplicate groups</h2>"
                + _table(["Match", "Records", "Review"], groups)
                + "</section>"
            )
    body += '<p class="note">¹ Each distinct repeated row or key counts once. The same records can appear in both groups.</p>'
    return _page("CSV quality check", source, status, metrics, body)


def render_compare(report, left_name, right_name, key):
    source = f"Left {_text(left_name)} &nbsp; / &nbsp; Right {_text(right_name)} &nbsp; / &nbsp; Key {_text(key)}"
    left = set(report["only_left"])
    right = set(report["only_right"])
    dup_left = report["duplicates_left"]
    dup_right = report["duplicates_right"]
    repeated = dup_left.keys() | dup_right.keys()
    changed = report["changed"]
    metrics = [
        ("Left only", len(left)),
        ("Right only", len(right)),
        ("Changed keys", len(changed)),
        ("Repeated keys", len(repeated)),
    ]
    rows = []
    for identifier in sorted(left | right | repeated | changed.keys()):
        if identifier in repeated:
            detail = "Repeated key · field comparison skipped"
        elif identifier in changed:
            detail = "Changed " + ", ".join(_text(name) for name in changed[identifier])
        else:
            detail = "Missing on right" if identifier in left else "Missing on left"
        rows.append(
            (
                _text(identifier),
                dup_left.get(identifier, int(identifier not in right)),
                dup_right.get(identifier, int(identifier not in left)),
                detail,
            )
        )
    if rows:
        body = (
            "<section><h2>Keys to review</h2>"
            "<p>Left and right counts show how often each key occurs. A one-sided key can also be repeated.</p>"
            + _table(["Key", "Left count", "Right count", "Finding"], rows)
            + "</section>"
        )
    else:
        body = "<section><h2>Exports match</h2><p>No differences or repeated keys found.</p></section>"
    body += '<p class="note">Keys and fields use exact text. Row and column order do not affect the results.</p>'
    return _page(
        "Export comparison", source, "Review needed" if rows else "", metrics, body
    )
