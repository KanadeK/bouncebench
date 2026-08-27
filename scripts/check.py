"""Single local and CI acceptance gate for BounceBench v0.1.0."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tarfile
import venv
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK_ROOT = ROOT / ".check"
DIST = ROOT / "dist"
VERSION = "0.1.0"
CI_GATE = "uv run --no-sync python scripts/check.py"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"CHECK FAILED: {message}")


def run(
    label: str,
    command: list[str],
    *,
    expected: tuple[int, ...] = (0,),
    capture: bool = False,
) -> subprocess.CompletedProcess[str]:
    print(f"\n==> {label}", flush=True)
    print("$ " + " ".join(command), flush=True)
    completed = subprocess.run(
        command,
        cwd=ROOT,
        check=False,
        capture_output=capture,
        text=True,
        encoding="utf-8",
    )
    if capture:
        if completed.stdout:
            print(completed.stdout, end="")
        if completed.stderr:
            print(completed.stderr, end="", file=sys.stderr)
    require(
        completed.returncode in expected,
        f"{label} exited {completed.returncode}; expected one of {expected}",
    )
    return completed


def remove_generated(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def inspect_packages(wheel: Path, sdist: Path) -> None:
    with zipfile.ZipFile(wheel) as archive:
        wheel_files = set(archive.namelist())
        required_modules = {
            "bouncebench/__init__.py",
            "bouncebench/__main__.py",
            "bouncebench/analyze.py",
            "bouncebench/cli.py",
            "bouncebench/demo.py",
            "bouncebench/errors.py",
            "bouncebench/input.py",
            "bouncebench/models.py",
            "bouncebench/render.py",
            "bouncebench/simulate.py",
            "bouncebench/trace.py",
        }
        require(required_modules <= wheel_files, "wheel is missing runtime modules")
        require(
            not any(name.startswith(("tests/", "examples/", "docs/")) for name in wheel_files),
            "wheel contains repository-only files",
        )
        entry_points = next(name for name in wheel_files if name.endswith("entry_points.txt"))
        metadata = next(name for name in wheel_files if name.endswith("METADATA"))
        require(
            "bouncebench = bouncebench.cli:main" in archive.read(entry_points).decode("utf-8"),
            "wheel console entry is wrong",
        )
        metadata_text = archive.read(metadata).decode("utf-8")
        require("Name: bouncebench" in metadata_text, "wheel name metadata is wrong")
        require(f"Version: {VERSION}" in metadata_text, "wheel version metadata is wrong")
        require("Requires-Python: >=3.11" in metadata_text, "wheel Python floor is wrong")
        require(
            "Requires-Dist:" not in metadata_text, "wheel unexpectedly has runtime dependencies"
        )
        require(
            any(name.endswith("/licenses/LICENSE") for name in wheel_files),
            "wheel is missing its license file",
        )

    prefix = f"bouncebench-{VERSION}/"
    with tarfile.open(sdist, mode="r:gz") as archive:
        sdist_files = set(archive.getnames())
    for relative in (
        "README.md",
        "LICENSE",
        "CHANGELOG.md",
        "pyproject.toml",
        "scripts/check.py",
        "examples/ready/case.json",
        "examples/inconclusive/case.json",
        "examples/invalid/case.json",
        "tests/test_cli.py",
    ):
        require(prefix + relative in sdist_files, f"sdist is missing {relative}")


def write_demo_zip(source: Path, destination: Path) -> None:
    prefix = Path(f"bouncebench-{VERSION}-demo")
    with zipfile.ZipFile(destination, mode="w") as archive:
        for path in sorted(item for item in source.rglob("*") if item.is_file()):
            name = (prefix / path.relative_to(source)).as_posix()
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(
                info,
                path.read_bytes(),
                compress_type=zipfile.ZIP_DEFLATED,
                compresslevel=9,
            )


def venv_commands(environment: Path) -> tuple[Path, Path]:
    if os.name == "nt":
        return environment / "Scripts" / "python.exe", environment / "Scripts" / "bouncebench.exe"
    return environment / "bin" / "python", environment / "bin" / "bouncebench"


def main() -> None:
    os.chdir(ROOT)
    remove_generated(CHECK_ROOT)
    remove_generated(DIST)
    CHECK_ROOT.mkdir()

    uv = shutil.which("uv")
    dev_console = shutil.which("bouncebench")
    if uv is None:
        raise SystemExit("CHECK FAILED: uv is not on PATH")
    if dev_console is None:
        raise SystemExit("CHECK FAILED: editable bouncebench console is not on PATH")

    run("locked dependency graph", [uv, "lock", "--check"])
    run("format check", [uv, "run", "--no-sync", "ruff", "format", "--check", "."])
    run("lint", [uv, "run", "--no-sync", "ruff", "check", "."])
    run("strict types", [uv, "run", "--no-sync", "mypy", "src", "tests", "scripts"])
    run(
        "tests and branch coverage",
        [
            uv,
            "run",
            "--no-sync",
            "pytest",
            "--cov=bouncebench",
            "--cov-report=term-missing",
            "--cov-fail-under=90",
            "--basetemp",
            str(CHECK_ROOT / "pytest"),
            "-o",
            f"cache_dir={CHECK_ROOT / 'pytest-cache'}",
            "-q",
        ],
    )
    run(
        "locked environment vulnerability audit",
        [
            uv,
            "run",
            "--no-sync",
            "pip-audit",
            "--local",
            "--skip-editable",
            "--progress-spinner",
            "off",
            "--cache-dir",
            str(CHECK_ROOT / "audit-cache"),
        ],
    )

    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    require(workflow.count(CI_GATE) == 1, "CI does not invoke the single gate exactly once")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    require(CI_GATE in readme, "README does not document the single gate")

    run("README validate", [dev_console, "validate", "examples/ready/case.json"])
    run(
        "README ready analysis",
        [
            dev_console,
            "analyze",
            "examples/ready/case.json",
            "--out",
            str(CHECK_ROOT / "readme-ready"),
        ],
    )
    run(
        "README inconclusive analysis",
        [
            dev_console,
            "analyze",
            "examples/inconclusive/case.json",
            "--out",
            str(CHECK_ROOT / "readme-inconclusive"),
        ],
        expected=(1,),
    )
    invalid = run(
        "README invalid example",
        [dev_console, "validate", "examples/invalid/case.json"],
        expected=(2,),
        capture=True,
    )
    require("[TRACE_SIGNAL]" in invalid.stderr, "invalid example did not expose TRACE_SIGNAL")

    run("build wheel and sdist", [uv, "build", "--out-dir", str(DIST)])
    wheel = DIST / f"bouncebench-{VERSION}-py3-none-any.whl"
    sdist = DIST / f"bouncebench-{VERSION}.tar.gz"
    require(wheel.is_file(), "expected wheel was not built")
    require(sdist.is_file(), "expected sdist was not built")
    inspect_packages(wheel, sdist)

    demo_source = CHECK_ROOT / "release-demo"
    run("release demo", [dev_console, "demo", "--out", str(demo_source)])
    demo_zip = DIST / f"bouncebench-{VERSION}-demo.zip"
    write_demo_zip(demo_source, demo_zip)
    with zipfile.ZipFile(demo_zip) as archive:
        demo_files = set(archive.namelist())
    demo_prefix = f"bouncebench-{VERSION}-demo/"
    require(demo_prefix + "case.json" in demo_files, "demo ZIP is missing case.json")
    require(
        demo_prefix + "report/report.html" in demo_files,
        "demo ZIP is missing the rendered HTML report",
    )

    clean_environment = CHECK_ROOT / "clean-venv"
    print("\n==> create isolated installation", flush=True)
    venv.EnvBuilder(with_pip=True).create(clean_environment)
    clean_python, installed_console = venv_commands(clean_environment)
    run(
        "install built wheel without an index",
        [str(clean_python), "-m", "pip", "install", "--no-index", "--no-deps", str(wheel)],
    )
    run("installed version", [str(installed_console), "--version"])
    run(
        "installed demo",
        [str(installed_console), "demo", "--out", str(CHECK_ROOT / "installed-demo")],
    )
    run(
        "installed real analysis",
        [
            str(installed_console),
            "analyze",
            "examples/ready/case.json",
            "--out",
            str(CHECK_ROOT / "installed-ready"),
        ],
    )
    run(
        "installed inconclusive path",
        [
            str(installed_console),
            "analyze",
            "examples/inconclusive/case.json",
            "--out",
            str(CHECK_ROOT / "installed-inconclusive"),
        ],
        expected=(1,),
    )
    invalid_output = CHECK_ROOT / "installed-invalid"
    installed_invalid = run(
        "installed invalid path",
        [
            str(installed_console),
            "analyze",
            "examples/invalid/case.json",
            "--out",
            str(invalid_output),
        ],
        expected=(2,),
        capture=True,
    )
    require("[TRACE_SIGNAL]" in installed_invalid.stderr, "installed failure lost its error code")
    require(not invalid_output.exists(), "installed invalid path created an output directory")
    release_files = {path.name for path in DIST.iterdir()} - {".gitignore"}
    require(
        release_files
        == {
            wheel.name,
            sdist.name,
            demo_zip.name,
        },
        "dist contains unexpected or missing release assets",
    )

    print("\nBOUNCEBENCH_CHECK=PASS")
    print("tests: pytest with branch coverage >= 90%")
    print(f"wheel: {wheel}")
    print(f"sdist: {sdist}")
    print(f"demo: {demo_zip}")
    print("clean install: installed console ran ready, inconclusive, invalid, and demo paths")


if __name__ == "__main__":
    main()
