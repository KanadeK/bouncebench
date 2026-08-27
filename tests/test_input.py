import json
from pathlib import Path

import pytest

from bouncebench.errors import BoundaryError
from bouncebench.input import read_case_manifest


def write_case(tmp_path: Path, **overrides: object) -> Path:
    trace_path = tmp_path / "press.csv"
    trace_path.write_text("time,level\n0,1\n1,0\n", encoding="utf-8")
    data: dict[str, object] = {
        "schema_version": 1,
        "name": "panel switch",
        "csv": {
            "time_column": "time",
            "signal_column": "level",
            "time_unit": "us",
        },
        "candidate_intervals_us": [100, 500, 1000],
        "traces": [
            {
                "id": "press-01",
                "file": "press.csv",
                "expected_initial": 1,
                "expected_final": 0,
            }
        ],
    }
    data.update(overrides)
    case_path = tmp_path / "case.json"
    case_path.write_text(json.dumps(data), encoding="utf-8")
    return case_path


def test_read_case_manifest_returns_resolved_typed_contract(tmp_path: Path) -> None:
    case_path = write_case(tmp_path)

    case = read_case_manifest(case_path)

    assert case.name == "panel switch"
    assert case.candidate_intervals_us == (100, 500, 1000)
    assert case.csv.time_unit == "us"
    assert case.traces[0].path == (tmp_path / "press.csv").resolve()


def test_read_case_manifest_rejects_unknown_fields(tmp_path: Path) -> None:
    case_path = write_case(tmp_path, surprise=True)

    with pytest.raises(BoundaryError, match=r"\[CASE_KEYS\]"):
        read_case_manifest(case_path)


def test_read_case_manifest_rejects_invalid_json(tmp_path: Path) -> None:
    case_path = tmp_path / "case.json"
    case_path.write_text("{", encoding="utf-8")

    with pytest.raises(BoundaryError, match=r"\[CASE_JSON\]"):
        read_case_manifest(case_path)


def test_read_case_manifest_rejects_duplicate_json_fields(tmp_path: Path) -> None:
    case_path = write_case(tmp_path)
    content = case_path.read_text(encoding="utf-8")
    case_path.write_text(
        content.replace('"name":', '"name": "first", "name":', 1), encoding="utf-8"
    )

    with pytest.raises(BoundaryError, match=r"\[CASE_JSON_DUPLICATE\]"):
        read_case_manifest(case_path)


def test_read_case_manifest_rejects_non_utf8_bytes(tmp_path: Path) -> None:
    case_path = tmp_path / "case.json"
    case_path.write_bytes(b"\xff")

    with pytest.raises(BoundaryError, match=r"\[CASE_READ\]"):
        read_case_manifest(case_path)


def test_read_case_manifest_rejects_empty_name(tmp_path: Path) -> None:
    case_path = write_case(tmp_path, name="  ")

    with pytest.raises(BoundaryError, match=r"\[CASE_NAME\]"):
        read_case_manifest(case_path)


def test_read_case_manifest_rejects_unpaired_unicode_surrogate(tmp_path: Path) -> None:
    case_path = write_case(tmp_path, name="\ud800")

    with pytest.raises(BoundaryError, match=r"\[CASE_NAME\]"):
        read_case_manifest(case_path)


def test_read_case_manifest_rejects_invalid_filesystem_path(tmp_path: Path) -> None:
    case_path = write_case(
        tmp_path,
        traces=[
            {
                "id": "press-01",
                "file": "bad\u0000.csv",
                "expected_initial": 1,
                "expected_final": 0,
            }
        ],
    )

    with pytest.raises(BoundaryError, match=r"\[TRACE_PATH\]"):
        read_case_manifest(case_path)


def test_read_case_manifest_rejects_unsorted_or_duplicate_intervals(tmp_path: Path) -> None:
    case_path = write_case(tmp_path, candidate_intervals_us=[100, 100, 50])

    with pytest.raises(BoundaryError, match=r"\[CASE_INTERVALS\]"):
        read_case_manifest(case_path)


def test_read_case_manifest_rejects_trace_path_outside_case_directory(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside.csv"
    outside.write_text("time,level\n0,1\n1,0\n", encoding="utf-8")
    case_path = write_case(
        tmp_path,
        traces=[
            {
                "id": "press-01",
                "file": "../outside.csv",
                "expected_initial": 1,
                "expected_final": 0,
            }
        ],
    )

    with pytest.raises(BoundaryError, match=r"\[TRACE_PATH_OUTSIDE\]"):
        read_case_manifest(case_path)


def test_read_case_manifest_rejects_boolean_states(tmp_path: Path) -> None:
    case_path = write_case(
        tmp_path,
        traces=[
            {
                "id": "press-01",
                "file": "press.csv",
                "expected_initial": True,
                "expected_final": 0,
            }
        ],
    )

    with pytest.raises(BoundaryError, match=r"\[TRACE_STATES\]"):
        read_case_manifest(case_path)
