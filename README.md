# Data Quality Toolkit

[![Tests](https://github.com/gndakota/data-quality-toolkit/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/gndakota/data-quality-toolkit/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/gndakota/data-quality-toolkit)](https://github.com/gndakota/data-quality-toolkit/releases/latest)

Check a contact list before a CRM import or reconcile a payment export with a downstream report.
`dqtool` runs locally on Python 3.11+ with no runtime dependencies. It writes JSON for automation
and a self-contained HTML report for review.

## Try the two examples

From a checkout, run the demo without installing anything beyond Python.

```sh
git clone https://github.com/gndakota/data-quality-toolkit.git
cd data-quality-toolkit
python -m examples.demo
```

Open **`reports/contacts.html`** and **`reports/payments.html`** in a browser.
The demo also writes matching JSON files, verifies both results and exits with 0.
All examples are synthetic. Re-running the demo replaces these four reports.

| What the demo catches | What to investigate |
| --- | --- |
| 1 missing email and 3 invalid cells in 8 contact records | Check the email in record 2, the signup date in 3, and the order count and consent flag in 7. |
| 2 repeated contact IDs, including 1 exact row duplicate | Records 3 and 4 disagree on the signup date. Records 5 and 6 match exactly. Resolve each pair before importing. |
| Payment `002` changed status | Check the two export times before treating this as an error. |
| Payment `003` is absent from the report | Check the reporting window and filters. |
| Payment `004` occurs twice in the report and never in the payment export | Verify the source and look for a join that multiplies rows before using the report totals. |

## Run your own checks

Run `python -m pip install .` in an activated virtual environment from the repository root.
Use `dqtool --version` to verify installation. You can also replace `dqtool` with
`python -m dqtool` when working from the checkout.

### Check one export

```sh
dqtool check examples/contacts.csv --key contact_id --type email=email --type signup_date=date --type orders=integer --type lifetime_value=decimal --type opted_in=boolean --html contacts.html --json contacts.json
```

- `check FILE` checks all columns for empty or whitespace-only cells and groups identical rows.
- `--key COLUMN` also groups repeated nonblank identifiers. Blank keys count as missing.
- Each `--type COLUMN=TYPE` adds one rule. Missing cells skip type checks.
  Values are never trimmed or converted. Columns without rules accept any nonblank text.
- A header with no records produces a finding. Record 1 is the first data record.
  A quoted value spanning several lines stays in one record.

| Type | Accepted input |
| --- | --- |
| `integer` | ASCII digits with an optional sign, such as `+12` or `001` |
| `decimal` | An integer or a signed or unsigned number with digits on both sides of the decimal point. Exponents, NaN and infinity fail. |
| `date` | A valid calendar date in `YYYY-MM-DD` form |
| `boolean` | `true` or `false` in any letter case, or `1` or `0` |
| `email` | A basic format check for a local part, one `@`, a dotted domain and no whitespace. It cannot verify delivery. |

The JSON contains `rows`, `key`, and a `columns` array with the name, type, and lists of
`missing` and `invalid` record numbers. Each entry in `duplicate_rows` or `duplicate_keys`
lists **all** records in a group, including the first. The groups may overlap.

### Compare two exports

```sh
dqtool compare examples/payments.csv examples/report.csv --key id --html payments.html
```

The left file is the reference. Both files need the same column names and a nonblank key
on every row. Row and column order do not matter. Values are exact strings, so `001` differs
from `1` and `10.00` differs from `10`. A key repeated on either side is excluded from field
comparisons. It can still appear in a one-sided list.

```json
{
  "changed": {"002": ["status"]},
  "duplicates_left": {},
  "duplicates_right": {"004": 2},
  "only_left": ["003"],
  "only_right": ["004"]
}
```

## Use in a pipeline

| Exit | Meaning |
| --- | --- |
| 0 | All checks pass or the exports match |
| 1 | Review the findings. Both example commands above intentionally return 1. |
| 2 | Invalid command, invalid input or file error. Read stderr. |

JSON goes to stdout unless you specify `--json PATH`. Add `--html PATH` for a standalone
report with embedded styles and escaped text. Existing report files are replaced.
Use distinct paths in existing folders. Check the exit code before reading a saved report,
since a failed run may leave an older report in place.

## Data handling and limits

- Supply UTF-8 comma-separated CSV files with a header. A BOM, quoted commas and quoted
  newlines are supported. Blank or duplicate headers and rows of the wrong width are errors.
- Inputs and reports must fit in memory. The Python CSV parser's field size limit applies.
- The tool reads local files and makes no network requests. Checks omit cell values.
  Comparisons include identifiers and changed column names. HTML also shows file names.
  Review reports for sensitive information before sharing.
- Two matching header-only files compare equal. Use `check` to detect empty exports.
  The tool does not infer a schema, modify records or decide which duplicate to keep.

## Development

```sh
python -m unittest discover -s tests -v
python -m examples.demo
python -m pip install build
python -m build
python tests/smoke_install.py
```

The smoke test expects one wheel in `dist/`. It installs that wheel into a fresh environment
without contacting a package index, then runs the CLI outside the checkout.
GitHub Actions runs the tests, demo, build and installation on Linux and Windows.
