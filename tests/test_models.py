from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from bouncebench.errors import BoundaryError
from bouncebench.models import CsvSpec, Edge, TraceSpec


def test_core_records_are_immutable() -> None:
    edge = Edge(time_ns=1_500, state=0)

    with pytest.raises(FrozenInstanceError):
        edge.state = 1  # type: ignore[misc]


def test_trace_spec_keeps_the_resolved_input_contract() -> None:
    csv_spec = CsvSpec(time_column="Time [s]", signal_column="Button", time_unit="s")
    trace = TraceSpec(
        trace_id="press-01",
        path=Path("press-01.csv"),
        expected_initial=1,
        expected_final=0,
    )

    assert csv_spec.time_unit == "s"
    assert trace.expected_initial != trace.expected_final


def test_boundary_error_formats_code_message_and_repair() -> None:
    error = BoundaryError(
        code="TRACE_TIME_ORDER",
        message="trace timestamps must increase",
        repair="Export the trace again with chronological rows.",
    )

    assert str(error) == (
        "[TRACE_TIME_ORDER] trace timestamps must increase\n"
        "repair: Export the trace again with chronological rows."
    )
