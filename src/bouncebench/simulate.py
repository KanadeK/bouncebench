"""Deterministic replay of BounceBench's v0.1.0 debounce policies."""

from __future__ import annotations

from bouncebench.models import (
    Evaluation,
    OutputTransition,
    Policy,
    ReasonCode,
    TraceMeasurement,
)


def _defer(trace: TraceMeasurement, interval_ns: int) -> tuple[OutputTransition, ...]:
    output = trace.expected_initial
    pending_state: int | None = None
    pending_since_ns = 0
    transitions: list[OutputTransition] = []

    for edge in trace.edges:
        if pending_state is not None and pending_since_ns + interval_ns <= edge.time_ns:
            if pending_state != output:
                output = pending_state
                transitions.append(
                    OutputTransition(time_ns=pending_since_ns + interval_ns, state=output)
                )
            pending_state = None

        pending_state = edge.state
        pending_since_ns = edge.time_ns

    if pending_state is not None and pending_since_ns + interval_ns <= trace.end_ns:
        if pending_state != output:
            transitions.append(
                OutputTransition(time_ns=pending_since_ns + interval_ns, state=pending_state)
            )

    return tuple(transitions)


def _eager(trace: TraceMeasurement, interval_ns: int) -> tuple[OutputTransition, ...]:
    raw = trace.expected_initial
    output = trace.expected_initial
    lock_until_ns: int | None = None
    transitions: list[OutputTransition] = []

    for edge in trace.edges:
        while lock_until_ns is not None and lock_until_ns <= edge.time_ns:
            deadline_ns = lock_until_ns
            if raw != output:
                output = raw
                transitions.append(OutputTransition(time_ns=deadline_ns, state=output))
                lock_until_ns = deadline_ns + interval_ns
            else:
                lock_until_ns = None

        raw = edge.state
        if lock_until_ns is None and raw != output:
            output = raw
            transitions.append(OutputTransition(time_ns=edge.time_ns, state=output))
            lock_until_ns = edge.time_ns + interval_ns

    while lock_until_ns is not None and lock_until_ns <= trace.end_ns:
        deadline_ns = lock_until_ns
        if raw != output:
            output = raw
            transitions.append(OutputTransition(time_ns=deadline_ns, state=output))
            lock_until_ns = deadline_ns + interval_ns
        else:
            lock_until_ns = None

    return tuple(transitions)


def _reason(
    *, proven: bool, transitions: tuple[OutputTransition, ...], final_state: int, expected: int
) -> ReasonCode:
    if not proven:
        return "INSUFFICIENT_FINAL_DWELL"
    if len(transitions) != 1:
        return "EXTRA_TRANSITIONS"
    if final_state != expected:
        return "WRONG_FINAL_STATE"
    return "PASS"


def simulate(trace: TraceMeasurement, policy: Policy, interval_us: int) -> Evaluation:
    """Replay one observed trace under an explicit candidate policy."""

    interval_ns = interval_us * 1_000
    transitions = _defer(trace, interval_ns) if policy == "defer" else _eager(trace, interval_ns)
    final_state = transitions[-1].state if transitions else trace.expected_initial
    proven = trace.final_dwell_ns >= interval_ns
    reason_code = _reason(
        proven=proven,
        transitions=transitions,
        final_state=final_state,
        expected=trace.expected_final,
    )

    return Evaluation(
        trace_id=trace.trace_id,
        policy=policy,
        interval_us=interval_us,
        transitions=transitions,
        final_state=final_state,
        first_latency_ns=(transitions[0].time_ns - trace.first_edge_ns if transitions else None),
        proven=proven,
        passed=reason_code == "PASS",
        reason_code=reason_code,
    )
