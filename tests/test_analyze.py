from pathlib import Path

from bouncebench.analyze import analyze_measurements
from bouncebench.models import CaseSpec, CsvSpec, Edge, TraceMeasurement, TraceSpec


def _case(intervals: tuple[int, ...], trace_ids: tuple[str, ...]) -> CaseSpec:
    return CaseSpec(
        source_path=Path("case.json"),
        name="Bench switch",
        csv=CsvSpec(time_column="time", signal_column="level", time_unit="us"),
        candidate_intervals_us=intervals,
        traces=tuple(
            TraceSpec(
                trace_id=trace_id,
                path=Path(f"{trace_id}.csv"),
                expected_initial=1,
                expected_final=0,
            )
            for trace_id in trace_ids
        ),
    )


def _trace(trace_id: str, edges: tuple[tuple[int, int], ...], *, end_ns: int) -> TraceMeasurement:
    normalized = tuple(Edge(time_ns=time_ns, state=state) for time_ns, state in edges)
    first_edge_ns = normalized[0].time_ns
    last_edge_ns = normalized[-1].time_ns
    return TraceMeasurement(
        trace_id=trace_id,
        expected_initial=1,
        expected_final=0,
        start_ns=0,
        end_ns=end_ns,
        sample_count=len(normalized) + 2,
        edges=normalized,
        first_edge_ns=first_edge_ns,
        last_edge_ns=last_edge_ns,
        bounce_duration_ns=last_edge_ns - first_edge_ns,
        final_dwell_ns=end_ns - last_edge_ns,
    )


def test_selects_smallest_candidate_passing_every_trace() -> None:
    case = _case((500, 1_000), ("press-a", "press-b"))
    traces = (
        _trace(
            "press-a",
            ((100_000, 0), (600_000, 1), (900_000, 0)),
            end_ns=5_900_000,
        ),
        _trace("press-b", ((200_000, 0),), end_ns=6_000_000),
    )

    result = analyze_measurements(case, traces)

    assert result.status == "ready"
    assert result.defer_interval_us == 500
    assert result.eager_interval_us == 1_000
    assert len(result.evaluations) == 8
    assert [
        (evaluation.trace_id, evaluation.policy, evaluation.interval_us)
        for evaluation in result.evaluations
    ] == [
        ("press-a", "defer", 500),
        ("press-a", "defer", 1_000),
        ("press-a", "eager", 500),
        ("press-a", "eager", 1_000),
        ("press-b", "defer", 500),
        ("press-b", "defer", 1_000),
        ("press-b", "eager", 500),
        ("press-b", "eager", 1_000),
    ]


def test_reports_inconclusive_when_every_candidate_emits_extra_changes() -> None:
    case = _case((500,), ("press-a",))
    trace = _trace(
        "press-a",
        ((100_000, 0), (700_000, 1), (1_300_000, 0)),
        end_ns=5_000_000,
    )

    result = analyze_measurements(case, (trace,))

    assert result.status == "inconclusive"
    assert result.defer_interval_us is None
    assert result.eager_interval_us is None
    assert {evaluation.reason_code for evaluation in result.evaluations} == {"EXTRA_TRANSITIONS"}


def test_reports_inconclusive_when_capture_tail_cannot_prove_candidate() -> None:
    case = _case((1_000,), ("press-a",))
    trace = _trace("press-a", ((100_000, 0),), end_ns=600_000)

    result = analyze_measurements(case, (trace,))

    assert result.status == "inconclusive"
    assert result.defer_interval_us is None
    assert result.eager_interval_us is None
    assert all(not evaluation.proven for evaluation in result.evaluations)
    assert {evaluation.reason_code for evaluation in result.evaluations} == {
        "INSUFFICIENT_FINAL_DWELL"
    }
