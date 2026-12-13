"""Run both synthetic cases from the repository root with python -m examples.demo."""

import json
from pathlib import Path
from subprocess import run
from sys import executable

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "reports"


def example(name, *args):
    html = OUTPUT / f"{name}.html"
    data = OUTPUT / f"{name}.json"
    result = run(
        [executable, "-m", "dqtool", *args, "--html", html, "--json", data],
        cwd=ROOT,
        check=False,
    )
    if result.returncode != 1:
        raise SystemExit(f"{name}: expected findings (exit 1), got {result.returncode}")
    print(f"Generated reports/{html.name} and reports/{data.name}")
    return json.loads(data.read_text(encoding="utf-8"))


def main():
    OUTPUT.mkdir(exist_ok=True)
    contacts = example(
        "contacts",
        "check",
        "examples/contacts.csv",
        "--key",
        "contact_id",
        "--type",
        "email=email",
        "--type",
        "signup_date=date",
        "--type",
        "orders=integer",
        "--type",
        "lifetime_value=decimal",
        "--type",
        "opted_in=boolean",
    )
    issues = {
        c["name"]: (c["missing"], c["invalid"])
        for c in contacts["columns"]
        if c["missing"] or c["invalid"]
    }
    if (
        contacts["rows"] != 8
        or contacts["duplicate_rows"] != [[5, 6]]
        or contacts["duplicate_keys"] != [[3, 4], [5, 6]]
        or issues
        != {
            "email": ([2], []),
            "signup_date": ([], [3]),
            "orders": ([], [7]),
            "opted_in": ([], [7]),
        }
    ):
        raise SystemExit("Unexpected contact findings")
    payments = example(
        "payments",
        "compare",
        "examples/payments.csv",
        "examples/report.csv",
        "--key",
        "id",
    )
    if payments != {
        "only_left": ["003"],
        "only_right": ["004"],
        "duplicates_left": {},
        "duplicates_right": {"004": 2},
        "changed": {"002": ["status"]},
    }:
        raise SystemExit("Unexpected payment differences")
    print("Both examples match the expected findings.")


if __name__ == "__main__":
    main()
