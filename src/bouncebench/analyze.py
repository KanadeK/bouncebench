"""Cross-trace evaluation and recommendation selection."""

from __future__ import annotations

from bouncebench.models import (
    AnalysisResult,
    CaseSpec,
    Evaluation,
    Policy,
    TraceMeasurement,
)
from bouncebench.simulate import simulate
from bouncebench.trace import read_trace

_POLICIES: tuple[Policy, ...] = ("defer", "eager")


def _recommend(
    policy: Policy, intervals_us: tuple[int, ...], evaluations: tuple[Evaluation, ...]
) -> int | None:
    for interval_us in intervals_us:
        matching = (
            evaluation
            for evaluation in evaluations
            if evaluation.policy == policy and evaluation.interval_us == interval_us
        )
        if all(evaluation.passed for evaluation in matching):
            return interval_us
    return None


def analyze_measurements(
    case: CaseSpec, measurements: tuple[TraceMeasurement, ...]
) -> AnalysisResult:
    """Evaluate every declared trace, policy, and interval in stable order."""

    evaluations = tuple(
        simulate(measurement, policy, interval_us)
        for measurement in measurements
        for policy in _POLICIES
        for interval_us in case.candidate_intervals_us
    )
    defer_interval_us = _recommend("defer", case.candidate_intervals_us, evaluations)
    eager_interval_us = _recommend("eager", case.candidate_intervals_us, evaluations)

    return AnalysisResult(
        case=case,
        measurements=measurements,
        evaluations=evaluations,
        defer_interval_us=defer_interval_us,
        eager_interval_us=eager_interval_us,
        status="ready" if defer_interval_us is not None else "inconclusive",
    )


def analyze_case(case: CaseSpec) -> AnalysisResult:
    """Read every validated trace, then run the complete observed analysis."""

    measurements = tuple(read_trace(trace, case.csv) for trace in case.traces)
    return analyze_measurements(case, measurements)
