from pathlib import Path

import pytest

from bouncebench.errors import BoundaryError
from bouncebench.models import CsvSpec, TraceSpec
from bouncebench.trace import read_trace


def trace_spec(path: Path, *, initial: int = 1, final: int = 0) -> TraceSpec:
    return TraceSpec(
        trace_id="press-01",
        path=path,
        expected_initial=initial,
        expected_final=final,
    )


def test_read_trace_streams_samples_into_edges_and_measurements(tmp_path: Path) -> None:
    path = tmp_path / "press.csv"
    path.write_text(
        "time,level,ignored\n0,1,a\n100,0,b\n150,1,c\n350,0,d\n5350,0,e\n",
        encoding="utf-8",
    )

    trace = read_trace(
        trace_spec(path),
        CsvSpec(time_column="time", signal_column="level", time_unit="us"),
    )

    assert [(edge.time_ns, edge.state) for edge in trace.edges] == [
        (100_000, 0),
        (150_000, 1),
        (350_000, 0),
    ]
    assert trace.bounce_duration_ns == 250_000
    assert trace.final_dwell_ns == 5_000_000
    assert trace.sample_count == 5


def test_read_trace_rejects_times_that_collide_after_nanosecond_rounding(tmp_path: Path) -> None:
    path = tmp_path / "rounded.csv"
    path.write_text("time,level\n0.1,1\n0.2,0\n", encoding="utf-8")

    with pytest.raises(BoundaryError, match=r"\[TRACE_TIME_ORDER\]"):
        read_trace(
            trace_spec(path),
            CsvSpec(time_column="time", signal_column="level", time_unit="ns"),
        )


def test_read_trace_rejects_time_outside_integer_nanosecond_range(tmp_path: Path) -> None:
    path = tmp_path / "huge.csv"
    path.write_text("time,level\n0,1\n1e999999,0\n", encoding="utf-8")

    with pytest.raises(BoundaryError, match=r"\[TRACE_TIME\]"):
        read_trace(
            trace_spec(path),
            CsvSpec(time_column="time", signal_column="level", time_unit="s"),
        )


def test_read_trace_rejects_missing_declared_column(tmp_path: Path) -> None:
    path = tmp_path / "missing.csv"
    path.write_text("time,other\n0,1\n1,0\n", encoding="utf-8")

    with pytest.raises(BoundaryError, match=r"\[TRACE_COLUMNS\]"):
        read_trace(
            trace_spec(path),
            CsvSpec(time_column="time", signal_column="level", time_unit="us"),
        )


def test_read_trace_rejects_non_binary_signal_with_repair(tmp_path: Path) -> None:
    path = tmp_path / "analog.csv"
    path.write_text("time,level\n0,1\n100,0.4\n", encoding="utf-8")

    with pytest.raises(BoundaryError) as caught:
        read_trace(
            trace_spec(path),
            CsvSpec(time_column="time", signal_column="level", time_unit="us"),
        )

    assert caught.value.code == "TRACE_SIGNAL"
    assert "digital 0/1" in caught.value.repair


def test_read_trace_rejects_expected_state_mismatch(tmp_path: Path) -> None:
    path = tmp_path / "release.csv"
    path.write_text("time,level\n0,0\n100,1\n200,1\n", encoding="utf-8")

    with pytest.raises(BoundaryError, match=r"\[TRACE_INITIAL_STATE\]"):
        read_trace(
            trace_spec(path, initial=1, final=0),
            CsvSpec(time_column="time", signal_column="level", time_unit="us"),
        )


def test_read_trace_rejects_empty_capture(tmp_path: Path) -> None:
    path = tmp_path / "empty.csv"
    path.write_text("time,level\n", encoding="utf-8")

    with pytest.raises(BoundaryError, match=r"\[TRACE_EMPTY\]"):
        read_trace(
            trace_spec(path),
            CsvSpec(time_column="time", signal_column="level", time_unit="us"),
        )


def test_read_trace_rejects_final_state_mismatch(tmp_path: Path) -> None:
    path = tmp_path / "unfinished.csv"
    path.write_text("time,level\n0,1\n100,0\n200,1\n", encoding="utf-8")

    with pytest.raises(BoundaryError, match=r"\[TRACE_FINAL_STATE\]"):
        read_trace(
            trace_spec(path),
            CsvSpec(time_column="time", signal_column="level", time_unit="us"),
        )
