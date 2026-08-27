import json
from pathlib import Path

import pytest

from bouncebench.analyze import analyze_measurements
from bouncebench.errors import BoundaryError
from bouncebench.models import AnalysisResult, CaseSpec, CsvSpec, Edge, TraceMeasurement, TraceSpec
from bouncebench.render import render_reports


def _result(
    tmp_path: Path, *, case_name: str = "Bench switch", trace_id: str = "press-a"
) -> AnalysisResult:
    case = CaseSpec(
        source_path=tmp_path / "case.json",
        name=case_name,
        csv=CsvSpec(time_column="time", signal_column="level", time_unit="us"),
        candidate_intervals_us=(500, 1_000),
        traces=(
            TraceSpec(
                trace_id=trace_id,
                path=tmp_path / "press.csv",
                expected_initial=1,
                expected_final=0,
            ),
        ),
    )
    edges = (
        Edge(time_ns=100_000, state=0),
        Edge(time_ns=300_000, state=1),
        Edge(time_ns=450_000, state=0),
    )
    measurement = TraceMeasurement(
        trace_id=trace_id,
        expected_initial=1,
        expected_final=0,
        start_ns=0,
        end_ns=5_450_000,
        sample_count=5,
        edges=edges,
        first_edge_ns=100_000,
        last_edge_ns=450_000,
        bounce_duration_ns=350_000,
        final_dwell_ns=5_000_000,
    )
    return analyze_measurements(case, (measurement,))


def test_renders_three_deterministic_reports_with_complete_evidence(tmp_path: Path) -> None:
    result = _result(tmp_path)
    first = tmp_path / "first"
    second = tmp_path / "second"

    render_reports(result, first)
    render_reports(result, second)

    expected_files = {"report.json", "evaluations.csv", "report.html"}
    assert {path.name for path in first.iterdir()} == expected_files
    assert {path.name for path in second.iterdir()} == expected_files
    for filename in expected_files:
        assert (first / filename).read_bytes() == (second / filename).read_bytes()
        assert b"\r\n" not in (first / filename).read_bytes()

    report = json.loads((first / "report.json").read_text(encoding="utf-8"))
    assert report["schema_version"] == 1
    assert report["tool"] == {"name": "BounceBench", "version": "0.1.0"}
    assert report["status"] == "ready"
    assert report["recommendations"] == {"defer_us": 500, "eager_us": 500}
    assert len(report["measurements"][0]["edges"]) == 3
    assert len(report["evaluations"]) == 4
    assert report["findings"]
    assert report["limitations"]


def test_escapes_html_and_neutralizes_formula_like_csv_text(tmp_path: Path) -> None:
    trace_id = "=2+3</script>"
    result = _result(tmp_path, case_name="<switch & bench>", trace_id=trace_id)
    output = tmp_path / "report"

    render_reports(result, output)

    html = (output / "report.html").read_text(encoding="utf-8")
    csv_text = (output / "evaluations.csv").read_text(encoding="utf-8")
    assert "&lt;switch &amp; bench&gt;" in html
    assert trace_id not in html
    assert "<script" not in html.lower()
    assert "'=2+3</script>" in csv_text


def test_existing_output_is_preserved_and_report_is_not_written(tmp_path: Path) -> None:
    result = _result(tmp_path)
    output = tmp_path / "report"
    output.mkdir()
    sentinel = output / "keep.txt"
    sentinel.write_text("keep", encoding="utf-8")

    with pytest.raises(BoundaryError, match=r"\[OUTPUT_EXISTS\]"):
        render_reports(result, output)

    assert sentinel.read_text(encoding="utf-8") == "keep"
    assert {path.name for path in output.iterdir()} == {"keep.txt"}
