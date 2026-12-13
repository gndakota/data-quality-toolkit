"""Install the built wheel offline, then exercise it outside the source tree."""

import json
import os
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    (wheel,) = (ROOT / "dist").glob("data_quality_toolkit-*.whl")
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    with tempfile.TemporaryDirectory() as tmp:
        cwd = Path(tmp)
        venv.EnvBuilder(with_pip=True).create(cwd / "env")
        scripts = cwd / "env" / ("Scripts" if os.name == "nt" else "bin")
        python = scripts / ("python.exe" if os.name == "nt" else "python")
        cli = scripts / ("dqtool.exe" if os.name == "nt" else "dqtool")

        def run(*cmd, expected=0):
            result = subprocess.run(
                cmd, cwd=cwd, env=env, text=True, capture_output=True, check=False
            )
            if result.returncode != expected:
                raise RuntimeError(
                    f"{cmd} exited {result.returncode}\n{result.stdout}\n{result.stderr}"
                )
            return result.stdout

        run(python, "-m", "pip", "install", "--no-index", wheel)
        version = run(cli, "--version").strip()
        metadata = run(
            python,
            "-I",
            "-c",
            "from importlib.metadata import version; print(version('data-quality-toolkit'))",
        ).strip()
        if version != f"dqtool {metadata}":
            raise RuntimeError("CLI and package versions differ")
        examples = ROOT / "examples"
        run(
            cli,
            "check",
            examples / "payments.csv",
            "--type",
            "amount=decimal",
            "--html",
            "clean.html",
        )
        if "Passed" not in (cwd / "clean.html").read_text(encoding="utf-8"):
            raise RuntimeError("Missing HTML result")
        output = run(
            python,
            "-I",
            "-m",
            "dqtool",
            "compare",
            examples / "payments.csv",
            examples / "report.csv",
            "--key",
            "id",
            expected=1,
        )
        if json.loads(output)["changed"] != {"002": ["status"]}:
            raise RuntimeError("Unexpected comparison result")
        run(cli, "check", "missing.csv", expected=2)
        print(f"{version} installed and verified on {sys.platform}")


if __name__ == "__main__":
    main()
