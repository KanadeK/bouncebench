"""Trusted immutable records used after boundary validation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

TimeUnit = Literal["s", "ms", "us", "ns"]
Policy = Literal["defer", "eager"]
AnalysisStatus = Literal["ready", "inconclusive"]
ReasonCode = Literal[
    "PASS",
    "INSUFFICIENT_FINAL_DWELL",
    "EXTRA_TRANSITIONS",
    "WRONG_FINAL_STATE",
]


@dataclass(frozen=True, slots=True)
class CsvSpec:
    """Column mapping shared by every trace in a case."""

    time_column: str
    signal_column: str
    time_unit: TimeUnit


@dataclass(frozen=True, slots=True)
class TraceSpec:
    """One validated trace reference and its expected states."""

    trace_id: str
    path: Path
    expected_initial: int
    expected_final: int


@dataclass(frozen=True, slots=True)
class CaseSpec:
    """A fully validated case manifest."""

    source_path: Path
    name: str
    csv: CsvSpec
    candidate_intervals_us: tuple[int, ...]
    traces: tuple[TraceSpec, ...]


@dataclass(frozen=True, slots=True)
class Edge:
    """A raw digital state change at an integer nanosecond offset."""

    time_ns: int
    state: int


@dataclass(frozen=True, slots=True)
class TraceMeasurement:
    """Normalized edge evidence extracted from one complete capture."""

    trace_id: str
    expected_initial: int
    expected_final: int
    start_ns: int
    end_ns: int
    sample_count: int
    edges: tuple[Edge, ...]
    first_edge_ns: int
    last_edge_ns: int
    bounce_duration_ns: int
    final_dwell_ns: int


@dataclass(frozen=True, slots=True)
class OutputTransition:
    """One state change emitted by a replayed debounce policy."""

    time_ns: int
    state: int


@dataclass(frozen=True, slots=True)
class Evaluation:
    """Observed result for one trace, policy, and candidate interval."""

    trace_id: str
    policy: Policy
    interval_us: int
    transitions: tuple[OutputTransition, ...]
    final_state: int
    first_latency_ns: int | None
    proven: bool
    passed: bool
    reason_code: ReasonCode


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    """Complete deterministic evidence and cross-trace decision for one case."""

    case: CaseSpec
    measurements: tuple[TraceMeasurement, ...]
    evaluations: tuple[Evaluation, ...]
    defer_interval_us: int | None
    eager_interval_us: int | None
    status: AnalysisStatus
