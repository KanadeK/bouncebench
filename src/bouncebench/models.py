"""Trusted immutable records used after boundary validation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

TimeUnit = Literal["s", "ms", "us", "ns"]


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
class Edge:
    """A raw digital state change at an integer nanosecond offset."""

    time_ns: int
    state: int
