"""Deterministic, atomic JSON, CSV, and script-free HTML reports."""

from __future__ import annotations

import csv
import io
import json
import os
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

from bouncebench import __version__
from bouncebench.errors import BoundaryError
from bouncebench.models import AnalysisResult, Evaluation, TraceMeasurement

_LIMITATIONS = (
    "Recommendations describe only the supplied captures, not every future actuation.",
    "Each CSV must contain one digital 0/1 channel and one observed actuation.",
    "BounceBench does not capture hardware, threshold analog signals, or model matrix coupling.",
    (
        "Candidate intervals are integer microseconds; imported times are rounded to integer "
        "nanoseconds."
    ),
    "The eager replay contract may differ from a particular firmware scan-loop implementation.",
)


def _measurement_json(measurement: TraceMeasurement) -> dict[str, object]:
    return {
        "trace_id": measurement.trace_id,
        "expected_initial": measurement.expected_initial,
        "expected_final": measurement.expected_final,
        "start_ns": measurement.start_ns,
        "end_ns": measurement.end_ns,
        "sample_count": measurement.sample_count,
        "raw_edge_count": len(measurement.edges),
        "first_edge_ns": measurement.first_edge_ns,
        "last_edge_ns": measurement.last_edge_ns,
        "bounce_duration_ns": measurement.bounce_duration_ns,
        "final_dwell_ns": measurement.final_dwell_ns,
        "edges": [{"time_ns": edge.time_ns, "state": edge.state} for edge in measurement.edges],
    }


def _evaluation_json(evaluation: Evaluation) -> dict[str, object]:
    return {
        "trace_id": evaluation.trace_id,
        "policy": evaluation.policy,
        "interval_us": evaluation.interval_us,
        "transitions": [
            {"time_ns": transition.time_ns, "state": transition.state}
            for transition in evaluation.transitions
        ],
        "final_state": evaluation.final_state,
        "first_latency_ns": evaluation.first_latency_ns,
        "proven": evaluation.proven,
        "passed": evaluation.passed,
        "reason_code": evaluation.reason_code,
    }


def _findings(result: AnalysisResult) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    if result.defer_interval_us is not None:
        findings.append(
            {
                "code": "OBSERVED_DEFER_RECOMMENDATION",
                "message": (
                    "The smallest defer candidate passing every supplied trace is "
                    f"{result.defer_interval_us} us."
                ),
                "repair": "Capture more representative actuations before changing firmware.",
            }
        )
    else:
        has_short_tail = any(
            evaluation.policy == "defer" and evaluation.reason_code == "INSUFFICIENT_FINAL_DWELL"
            for evaluation in result.evaluations
        )
        findings.append(
            {
                "code": "NO_DEFER_RECOMMENDATION",
                "message": "No declared defer interval passed every supplied trace with proof.",
                "repair": (
                    "Extend each capture beyond the largest candidate interval and analyze again."
                    if has_short_tail
                    else "Add larger candidate intervals or inspect the extra emitted transitions."
                ),
            }
        )
    if result.eager_interval_us is not None:
        findings.append(
            {
                "code": "OBSERVED_EAGER_TRADEOFF",
                "message": (
                    "The smallest eager candidate passing every supplied trace is "
                    f"{result.eager_interval_us} us."
                ),
                "repair": "Confirm the target firmware uses the same eager lockout semantics.",
            }
        )
    return findings


def _report_json(result: AnalysisResult) -> str:
    payload = {
        "schema_version": 1,
        "tool": {"name": "BounceBench", "version": __version__},
        "case": {
            "name": result.case.name,
            "source_file": result.case.source_path.name,
            "csv": {
                "time_column": result.case.csv.time_column,
                "signal_column": result.case.csv.signal_column,
                "time_unit": result.case.csv.time_unit,
            },
            "candidate_intervals_us": list(result.case.candidate_intervals_us),
        },
        "status": result.status,
        "recommendations": {
            "defer_us": result.defer_interval_us,
            "eager_us": result.eager_interval_us,
        },
        "measurements": [_measurement_json(measurement) for measurement in result.measurements],
        "evaluations": [_evaluation_json(evaluation) for evaluation in result.evaluations],
        "findings": _findings(result),
        "limitations": list(_LIMITATIONS),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def _csv_text(value: str) -> str:
    return f"'{value}" if value.startswith(("=", "+", "-", "@")) else value


def _report_csv(result: AnalysisResult) -> str:
    measurements = {measurement.trace_id: measurement for measurement in result.measurements}
    fieldnames = (
        "trace_id",
        "policy",
        "interval_us",
        "raw_edge_count",
        "bounce_duration_ns",
        "final_dwell_ns",
        "transition_count",
        "transitions",
        "final_state",
        "first_latency_ns",
        "proven",
        "passed",
        "reason_code",
    )
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    for evaluation in result.evaluations:
        measurement = measurements[evaluation.trace_id]
        writer.writerow(
            {
                "trace_id": _csv_text(evaluation.trace_id),
                "policy": evaluation.policy,
                "interval_us": evaluation.interval_us,
                "raw_edge_count": len(measurement.edges),
                "bounce_duration_ns": measurement.bounce_duration_ns,
                "final_dwell_ns": measurement.final_dwell_ns,
                "transition_count": len(evaluation.transitions),
                "transitions": "|".join(
                    f"{transition.time_ns}:{transition.state}"
                    for transition in evaluation.transitions
                ),
                "final_state": evaluation.final_state,
                "first_latency_ns": (
                    "" if evaluation.first_latency_ns is None else evaluation.first_latency_ns
                ),
                "proven": str(evaluation.proven).lower(),
                "passed": str(evaluation.passed).lower(),
                "reason_code": evaluation.reason_code,
            }
        )
    return stream.getvalue()


def _recommendation(value: int | None) -> str:
    return "none observed" if value is None else f"{value} us"


def _report_html(result: AnalysisResult) -> str:
    measurement_rows = "\n".join(
        "<tr>"
        f"<td>{escape(measurement.trace_id)}</td>"
        f"<td>{len(measurement.edges)}</td>"
        f"<td>{measurement.bounce_duration_ns}</td>"
        f"<td>{measurement.final_dwell_ns}</td>"
        "</tr>"
        for measurement in result.measurements
    )
    evaluation_rows = "\n".join(
        "<tr>"
        f"<td>{escape(evaluation.trace_id)}</td>"
        f"<td>{evaluation.policy}</td>"
        f"<td>{evaluation.interval_us}</td>"
        f"<td>{len(evaluation.transitions)}</td>"
        f"<td>{str(evaluation.proven).lower()}</td>"
        f"<td>{evaluation.reason_code}</td>"
        "</tr>"
        for evaluation in result.evaluations
    )
    finding_items = "\n".join(
        f"<li><strong>{finding['code']}</strong>: {escape(finding['message'])} "
        f"<span>{escape(finding['repair'])}</span></li>"
        for finding in _findings(result)
    )
    limitation_items = "\n".join(f"<li>{escape(limitation)}</li>" for limitation in _LIMITATIONS)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>BounceBench report — {escape(result.case.name)}</title>
  <style>
    :root {{ color-scheme: light dark; font-family: system-ui, sans-serif; }}
    body {{ max-width: 72rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.5; }}
    .decision {{ border-left: .4rem solid #5b8c5a; padding: .75rem 1rem; background: #5b8c5a18; }}
    table {{ width: 100%; border-collapse: collapse; margin: 1rem 0 2rem; }}
    th, td {{ border: 1px solid #8888; padding: .45rem; text-align: left; }}
    code {{ font-family: ui-monospace, monospace; }}
  </style>
</head>
<body>
  <header>
    <p>BounceBench {__version__}</p>
    <h1>{escape(result.case.name)}</h1>
  </header>
  <section class="decision">
    <h2>Status: {result.status}</h2>
    <p>Defer: <strong>{_recommendation(result.defer_interval_us)}</strong> ·
       Eager: <strong>{_recommendation(result.eager_interval_us)}</strong></p>
  </section>
  <h2>Trace evidence</h2>
  <table>
    <thead><tr>
      <th>Trace</th><th>Raw edges</th><th>Bounce ns</th><th>Final dwell ns</th>
    </tr></thead>
    <tbody>{measurement_rows}</tbody>
  </table>
  <h2>Candidate evaluations</h2>
  <table>
    <thead><tr>
      <th>Trace</th><th>Policy</th><th>Interval us</th><th>Outputs</th>
      <th>Proven</th><th>Reason</th>
    </tr></thead>
    <tbody>{evaluation_rows}</tbody>
  </table>
  <h2>Findings and next actions</h2>
  <ul>{finding_items}</ul>
  <h2>Limitations</h2>
  <ul>{limitation_items}</ul>
</body>
</html>
"""


def render_reports(result: AnalysisResult, output_dir: Path) -> None:
    """Atomically create the three public reports in a new directory."""

    output_dir = output_dir.absolute()
    if os.path.lexists(output_dir):
        raise BoundaryError(
            code="OUTPUT_EXISTS",
            message=f"output path already exists: {output_dir}",
            repair="Choose a new --output directory or move the existing path aside.",
        )
    if not output_dir.parent.is_dir():
        raise BoundaryError(
            code="OUTPUT_PARENT",
            message=f"output parent directory does not exist: {output_dir.parent}",
            repair="Create the parent directory, then run analyze again.",
        )

    try:
        with TemporaryDirectory(prefix=f".{output_dir.name}-", dir=output_dir.parent) as root:
            assembled = Path(root) / output_dir.name
            assembled.mkdir()
            (assembled / "report.json").write_text(
                _report_json(result), encoding="utf-8", newline="\n"
            )
            (assembled / "evaluations.csv").write_text(
                _report_csv(result), encoding="utf-8", newline="\n"
            )
            (assembled / "report.html").write_text(
                _report_html(result), encoding="utf-8", newline="\n"
            )
            assembled.replace(output_dir)
    except OSError as error:
        raise BoundaryError(
            code="OUTPUT_WRITE",
            message=f"cannot create report directory {output_dir}: {error}",
            repair="Check parent-directory permissions and available space, then use a new path.",
        ) from error
