from bouncebench.models import Edge, TraceMeasurement
from bouncebench.simulate import simulate


def _trace(
    edges: tuple[tuple[int, int], ...], *, end_ns: int, trace_id: str = "press-a"
) -> TraceMeasurement:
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


def test_defer_restarts_quiet_timer_and_emits_once() -> None:
    trace = _trace(((100_000, 0), (600_000, 1), (900_000, 0)), end_ns=5_900_000)

    evaluation = simulate(trace, "defer", 1_000)

    assert [(transition.time_ns, transition.state) for transition in evaluation.transitions] == [
        (1_900_000, 0)
    ]
    assert evaluation.first_latency_ns == 1_800_000
    assert evaluation.final_state == 0
    assert evaluation.proven is True
    assert evaluation.passed is True
    assert evaluation.reason_code == "PASS"


def test_eager_reconciles_raw_state_after_lockout() -> None:
    trace = _trace(((100_000, 0), (600_000, 1), (900_000, 0)), end_ns=5_900_000)

    evaluation = simulate(trace, "eager", 500)

    assert [(transition.time_ns, transition.state) for transition in evaluation.transitions] == [
        (100_000, 0),
        (600_000, 1),
        (1_100_000, 0),
    ]
    assert evaluation.first_latency_ns == 0
    assert evaluation.proven is True
    assert evaluation.passed is False
    assert evaluation.reason_code == "EXTRA_TRANSITIONS"


def test_eager_accepts_an_edge_exactly_at_unlock_boundary() -> None:
    trace = _trace(((100_000, 0), (1_100_000, 1), (1_200_000, 0)), end_ns=3_000_000)

    evaluation = simulate(trace, "eager", 1_000)

    assert [(transition.time_ns, transition.state) for transition in evaluation.transitions] == [
        (100_000, 0),
        (1_100_000, 1),
        (2_100_000, 0),
    ]
    assert evaluation.reason_code == "EXTRA_TRANSITIONS"


def test_short_final_dwell_is_unproven_even_when_replay_looks_correct() -> None:
    trace = _trace(((100_000, 0),), end_ns=600_000)

    evaluation = simulate(trace, "eager", 1_000)

    assert [(transition.time_ns, transition.state) for transition in evaluation.transitions] == [
        (100_000, 0)
    ]
    assert evaluation.proven is False
    assert evaluation.passed is False
    assert evaluation.reason_code == "INSUFFICIENT_FINAL_DWELL"


def test_one_wrong_transition_reports_wrong_final_state() -> None:
    trace = _trace(((100_000, 0),), end_ns=2_000_000)
    trace = TraceMeasurement(
        trace_id=trace.trace_id,
        expected_initial=trace.expected_initial,
        expected_final=1,
        start_ns=trace.start_ns,
        end_ns=trace.end_ns,
        sample_count=trace.sample_count,
        edges=trace.edges,
        first_edge_ns=trace.first_edge_ns,
        last_edge_ns=trace.last_edge_ns,
        bounce_duration_ns=trace.bounce_duration_ns,
        final_dwell_ns=trace.final_dwell_ns,
    )

    evaluation = simulate(trace, "eager", 1_000)

    assert evaluation.reason_code == "WRONG_FINAL_STATE"
    assert evaluation.passed is False
