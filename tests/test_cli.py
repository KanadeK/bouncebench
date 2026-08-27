import json
import subprocess
import sys
from pathlib import Path


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "bouncebench", *args],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def _write_case(tmp_path: Path, *, inconclusive: bool = False) -> Path:
    trace = tmp_path / "press.csv"
    rows = (
        "time,level\n0,1\n100,0\n700,1\n1300,0\n5000,0\n"
        if inconclusive
        else "time,level\n0,1\n100,0\n250,1\n400,0\n5000,0\n"
    )
    trace.write_text(rows, encoding="utf-8", newline="\n")
    case = tmp_path / "case.json"
    case.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "name": "CLI switch",
                "csv": {
                    "time_column": "time",
                    "signal_column": "level",
                    "time_unit": "us",
                },
                "candidate_intervals_us": [500],
                "traces": [
                    {
                        "id": "press",
                        "file": "press.csv",
                        "expected_initial": 1,
                        "expected_final": 0,
                    }
                ],
            }
        ),
        encoding="utf-8",
        newline="\n",
    )
    return case


def test_version_and_help_are_available_from_module_entrypoint() -> None:
    version = _run("--version")
    help_result = _run("--help")

    assert version.returncode == 0
    assert version.stdout.strip() == "bouncebench 0.1.0"
    assert help_result.returncode == 0
    assert "validate" in help_result.stdout
    assert "analyze" in help_result.stdout
    assert "demo" in help_result.stdout


def test_bad_cli_usage_returns_two_with_actionable_help() -> None:
    result = _run("analyze")

    assert result.returncode == 2
    assert "[CLI_USAGE]" in result.stderr
    assert "bouncebench analyze --help" in result.stderr


def test_validate_reads_manifest_and_real_csv_without_writing(tmp_path: Path) -> None:
    case = _write_case(tmp_path)

    result = _run("validate", str(case))

    assert result.returncode == 0
    assert result.stdout.strip() == "valid: 1 trace, 1 candidate interval"
    assert {path.name for path in tmp_path.iterdir()} == {"case.json", "press.csv"}


def test_analyze_returns_ready_and_writes_real_reports(tmp_path: Path) -> None:
    case = _write_case(tmp_path)
    output = tmp_path / "out"

    result = _run("analyze", str(case), "--out", str(output))

    assert result.returncode == 0
    assert "status: ready" in result.stdout
    assert "defer: 500 us" in result.stdout
    assert {path.name for path in output.iterdir()} == {
        "report.json",
        "evaluations.csv",
        "report.html",
    }


def test_analyze_returns_one_for_valid_but_inconclusive_evidence(tmp_path: Path) -> None:
    case = _write_case(tmp_path, inconclusive=True)
    output = tmp_path / "out"

    result = _run("analyze", str(case), "--out", str(output))

    assert result.returncode == 1
    assert "status: inconclusive" in result.stdout
    assert "defer: none observed" in result.stdout
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    assert report["status"] == "inconclusive"


def test_invalid_input_returns_two_with_repair_and_no_output(tmp_path: Path) -> None:
    output = tmp_path / "out"

    result = _run("analyze", str(tmp_path / "missing.json"), "--out", str(output))

    assert result.returncode == 2
    assert "[CASE_READ]" in result.stderr
    assert "repair:" in result.stderr
    assert not output.exists()


def test_demo_creates_inputs_and_runs_them_through_analysis(tmp_path: Path) -> None:
    output = tmp_path / "demo"

    result = _run("demo", "--out", str(output))

    assert result.returncode == 0
    assert "status: ready" in result.stdout
    assert (output / "case.json").is_file()
    assert len(list((output / "traces").glob("*.csv"))) == 3
    report = json.loads((output / "report" / "report.json").read_text(encoding="utf-8"))
    assert report["status"] == "ready"
    assert len(report["measurements"]) == 3


def test_demo_preserves_an_existing_destination(tmp_path: Path) -> None:
    output = tmp_path / "demo"
    output.mkdir()
    sentinel = output / "keep.txt"
    sentinel.write_text("keep", encoding="utf-8")

    result = _run("demo", "--out", str(output))

    assert result.returncode == 2
    assert "[OUTPUT_EXISTS]" in result.stderr
    assert sentinel.read_text(encoding="utf-8") == "keep"
