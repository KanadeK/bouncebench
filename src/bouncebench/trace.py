"""Streaming normalization of one validated digital CSV trace."""

from __future__ import annotations

import csv
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from decimal import Overflow as DecimalOverflow

from bouncebench.errors import BoundaryError
from bouncebench.models import CsvSpec, Edge, TraceMeasurement, TraceSpec

_NANOSECONDS_PER_UNIT = {
    "s": Decimal(1_000_000_000),
    "ms": Decimal(1_000_000),
    "us": Decimal(1_000),
    "ns": Decimal(1),
}
_MAX_TIME_NS = Decimal(2**63 - 1)


def _time_ns(raw: str, *, csv_spec: CsvSpec, trace_id: str, line: int) -> int:
    try:
        value = Decimal(raw.strip())
    except InvalidOperation as error:
        raise BoundaryError(
            code="TRACE_TIME",
            message=f"trace {trace_id!r} line {line} has a non-decimal time value {raw!r}.",
            repair="Export finite numeric timestamps and check csv.time_column.",
        ) from error
    if not value.is_finite() or value < 0:
        raise BoundaryError(
            code="TRACE_TIME",
            message=f"trace {trace_id!r} line {line} has a negative or non-finite time.",
            repair="Export finite timestamps at or after zero.",
        )
    try:
        scaled = value * _NANOSECONDS_PER_UNIT[csv_spec.time_unit]
    except DecimalOverflow as error:
        raise BoundaryError(
            code="TRACE_TIME",
            message=f"trace {trace_id!r} line {line} has a time outside the supported range.",
            repair="Export timestamps that fit within signed 64-bit integer nanoseconds.",
        ) from error
    rounded = scaled.to_integral_value(rounding=ROUND_HALF_UP)
    if not rounded.is_finite() or rounded > _MAX_TIME_NS:
        raise BoundaryError(
            code="TRACE_TIME",
            message=f"trace {trace_id!r} line {line} has a time outside the supported range.",
            repair="Export timestamps that fit within signed 64-bit integer nanoseconds.",
        )
    return int(rounded)


def _signal(raw: str, *, trace_id: str, line: int) -> int:
    normalized = raw.strip()
    if normalized not in {"0", "1"}:
        raise BoundaryError(
            code="TRACE_SIGNAL",
            message=f"trace {trace_id!r} line {line} has non-binary signal {raw!r}.",
            repair="Export or convert the channel to digital 0/1 samples before analysis.",
        )
    return int(normalized)


def _read_rows(
    spec: TraceSpec, csv_spec: CsvSpec
) -> tuple[int, int, int, int, int, tuple[Edge, ...]]:
    try:
        with spec.path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            fields = reader.fieldnames
            if (
                fields is None
                or fields.count(csv_spec.time_column) != 1
                or fields.count(csv_spec.signal_column) != 1
            ):
                raise BoundaryError(
                    code="TRACE_COLUMNS",
                    message=(
                        f"trace {spec.trace_id!r} must contain exactly one "
                        f"{csv_spec.time_column!r} and {csv_spec.signal_column!r} column."
                    ),
                    repair=(
                        "Set the manifest column names to the exact CSV headers or re-export them."
                    ),
                )

            first_time: int | None = None
            first_state: int | None = None
            previous_time: int | None = None
            previous_state: int | None = None
            sample_count = 0
            edges: list[Edge] = []
            for row in reader:
                line = reader.line_num
                raw_time = row.get(csv_spec.time_column)
                raw_signal = row.get(csv_spec.signal_column)
                if raw_time is None or raw_signal is None:
                    raise BoundaryError(
                        code="TRACE_ROW",
                        message=f"trace {spec.trace_id!r} line {line} is missing a declared value.",
                        repair="Re-export the CSV without short or blank records.",
                    )
                time_ns = _time_ns(raw_time, csv_spec=csv_spec, trace_id=spec.trace_id, line=line)
                state = _signal(raw_signal, trace_id=spec.trace_id, line=line)
                if previous_time is not None and time_ns <= previous_time:
                    raise BoundaryError(
                        code="TRACE_TIME_ORDER",
                        message=(
                            f"trace {spec.trace_id!r} line {line} is not later than the prior "
                            "sample after nanosecond rounding."
                        ),
                        repair="Export chronological rows at nanosecond-or-coarser resolution.",
                    )
                if first_time is None:
                    first_time = time_ns
                    first_state = state
                elif state != previous_state:
                    edges.append(Edge(time_ns=time_ns, state=state))
                previous_time = time_ns
                previous_state = state
                sample_count += 1
    except (OSError, UnicodeError, csv.Error) as error:
        raise BoundaryError(
            code="TRACE_READ",
            message=f"cannot read trace {spec.trace_id!r} from {spec.path}: {error}",
            repair="Check that the CSV is readable UTF-8 with a valid header and rows.",
        ) from error

    if first_time is None or first_state is None or previous_time is None or previous_state is None:
        raise BoundaryError(
            code="TRACE_EMPTY",
            message=f"trace {spec.trace_id!r} contains no data rows.",
            repair="Export a capture containing the initial state, actuation, and final dwell.",
        )
    return first_time, first_state, previous_time, previous_state, sample_count, tuple(edges)


def read_trace(spec: TraceSpec, csv_spec: CsvSpec) -> TraceMeasurement:
    """Stream a trace into normalized edge evidence."""

    start_ns, initial, end_ns, final, sample_count, edges = _read_rows(spec, csv_spec)
    if initial != spec.expected_initial:
        raise BoundaryError(
            code="TRACE_INITIAL_STATE",
            message=(
                f"trace {spec.trace_id!r} starts at {initial}, expected {spec.expected_initial}."
            ),
            repair="Correct expected_initial or export the trace with its stable initial sample.",
        )
    if final != spec.expected_final:
        raise BoundaryError(
            code="TRACE_FINAL_STATE",
            message=f"trace {spec.trace_id!r} ends at {final}, expected {spec.expected_final}.",
            repair="Extend the capture through the final state or correct expected_final.",
        )
    first_edge_ns = edges[0].time_ns
    last_edge_ns = edges[-1].time_ns
    return TraceMeasurement(
        trace_id=spec.trace_id,
        expected_initial=spec.expected_initial,
        expected_final=spec.expected_final,
        start_ns=start_ns,
        end_ns=end_ns,
        sample_count=sample_count,
        edges=edges,
        first_edge_ns=first_edge_ns,
        last_edge_ns=last_edge_ns,
        bounce_duration_ns=last_edge_ns - first_edge_ns,
        final_dwell_ns=end_ns - last_edge_ns,
    )
