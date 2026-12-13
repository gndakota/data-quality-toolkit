"""Command-line entry point."""

import argparse
import json
from contextlib import ExitStack
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import __version__, check, compare
from .checks import VALIDATORS, has_findings
from .report import render_check, render_compare


def _parse_types(rules):
    types = {}
    for rule in rules:
        column, _, kind = rule.rpartition("=")
        if not column or not kind:
            raise ValueError(f"expected COLUMN=TYPE, got {rule!r}")
        if column in types:
            raise ValueError(f"multiple type rules for {column!r}")
        types[column] = kind
    return types


def _save(outputs, inputs):
    # Check every target before replacing anything, including aliases and hard links.
    paths = list(inputs)
    for target in outputs:
        if target.is_dir():
            raise ValueError(f"{target}: expected a file")
        if any(
            target.resolve() == path.resolve()
            or (target.exists() and path.exists() and target.samefile(path))
            for path in paths
        ):
            raise ValueError("input and output files must have distinct paths")
        paths.append(target)

    with ExitStack() as cleanup:
        staged = []
        for target, content in outputs.items():
            with NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                dir=target.parent,
                delete=False,
            ) as stream:
                temp = Path(stream.name)
                cleanup.callback(temp.unlink, missing_ok=True)
                stream.write(content)
            staged.append((temp, target))
        for temp, target in staged:
            temp.replace(target)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="dqtool", description="Audit UTF-8 CSV exports locally."
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    audit = commands.add_parser("check", help="Find missing, repeated and invalid data")
    audit.add_argument("file", type=Path)
    audit.add_argument("--key", help="Column expected to contain unique IDs")
    audit.add_argument(
        "--type",
        dest="rules",
        action="append",
        default=[],
        metavar="COLUMN=TYPE",
        help=f"Repeat for each rule. Types: {', '.join(VALIDATORS)}",
    )
    diff = commands.add_parser("compare", help="Compare two CSV exports by exact key")
    diff.add_argument("left", type=Path)
    diff.add_argument("right", type=Path)
    diff.add_argument("--key", required=True, help="Unique ID column")
    for command in (audit, diff):
        command.add_argument(
            "--html", type=Path, metavar="PATH", help="Save an offline HTML report"
        )
        command.add_argument(
            "--json",
            type=Path,
            metavar="PATH",
            help="Write JSON here instead of stdout",
        )
    args = parser.parse_args(argv)

    try:
        if args.html and args.html == args.json:
            raise ValueError("HTML and JSON need distinct paths")
        outputs = {}
        if args.command == "check":
            inputs = [args.file]
            report = check(args.file, args.key, _parse_types(args.rules))
            findings = has_findings(report)
            if args.html:
                outputs[args.html] = render_check(report, args.file.name)
        else:
            inputs = [args.left, args.right]
            report = compare(args.left, args.right, args.key)
            findings = any(report.values())
            if args.html:
                outputs[args.html] = render_compare(
                    report, args.left.name, args.right.name, args.key
                )

        payload = json.dumps(report, indent=2, sort_keys=True)
        if args.json:
            outputs[args.json] = payload + "\n"
        _save(outputs, inputs)
        if not args.json:
            print(payload)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return int(findings)


if __name__ == "__main__":
    raise SystemExit(main())
