"""Strict case-manifest validation at the JSON and filesystem boundary."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TypeGuard, cast

from bouncebench.errors import BoundaryError
from bouncebench.models import CaseSpec, CsvSpec, TimeUnit, TraceSpec

_CASE_KEYS = {"schema_version", "name", "csv", "candidate_intervals_us", "traces"}
_CSV_KEYS = {"time_column", "signal_column", "time_unit"}
_TRACE_KEYS = {"id", "file", "expected_initial", "expected_final"}
_TIME_UNITS = {"s", "ms", "us", "ns"}


def _valid_text(value: object) -> TypeGuard[str]:
    return (
        isinstance(value, str)
        and bool(value.strip())
        and not any(0xD800 <= ord(character) <= 0xDFFF for character in value)
    )


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if not _valid_text(key):
            raise BoundaryError(
                code="CASE_JSON_KEY",
                message="case manifest contains an empty or invalid Unicode JSON field name.",
                repair="Replace the field name with valid Unicode text from the documented schema.",
            )
        if key in result:
            raise BoundaryError(
                code="CASE_JSON_DUPLICATE",
                message=f"case manifest repeats JSON field {key!r}.",
                repair="Remove the duplicate field so every JSON object has unique keys.",
            )
        result[key] = value
    return result


def _object(value: object, *, code: str, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise BoundaryError(
            code=code,
            message=f"{label} must be a JSON object.",
            repair=f"Replace {label} with an object using the documented fields.",
        )
    return cast(dict[str, object], value)


def _exact_keys(value: dict[str, object], expected: set[str], *, code: str, label: str) -> None:
    if value.keys() != expected:
        missing = sorted(expected - value.keys())
        unknown = sorted(value.keys() - expected)
        details: list[str] = []
        if missing:
            details.append(f"missing: {', '.join(missing)}")
        if unknown:
            details.append(f"unknown: {', '.join(unknown)}")
        raise BoundaryError(
            code=code,
            message=f"{label} fields do not match schema version 1 ({'; '.join(details)}).",
            repair=f"Use exactly these {label} fields: {', '.join(sorted(expected))}.",
        )


def _read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
    except (OSError, UnicodeError) as error:
        raise BoundaryError(
            code="CASE_READ",
            message=f"cannot read case manifest {path}: {error}",
            repair="Check that the JSON file exists and is readable UTF-8, then run again.",
        ) from error
    except json.JSONDecodeError as error:
        raise BoundaryError(
            code="CASE_JSON",
            message=(
                f"case manifest is not valid JSON at line {error.lineno}, column {error.colno}."
            ),
            repair="Fix the reported JSON syntax and run validate again.",
        ) from error


def _csv_spec(value: object) -> CsvSpec:
    data = _object(value, code="CASE_CSV", label="csv")
    _exact_keys(data, _CSV_KEYS, code="CASE_CSV_KEYS", label="csv")
    time_column = data["time_column"]
    signal_column = data["signal_column"]
    time_unit = data["time_unit"]
    if (
        not _valid_text(time_column)
        or not _valid_text(signal_column)
        or time_column == signal_column
    ):
        raise BoundaryError(
            code="CASE_COLUMNS",
            message="time_column and signal_column must be different non-empty strings.",
            repair="Copy the two exact, different header names from the exported CSV.",
        )
    if not isinstance(time_unit, str) or time_unit not in _TIME_UNITS:
        raise BoundaryError(
            code="CASE_TIME_UNIT",
            message="time_unit must be one of s, ms, us, or ns.",
            repair="Set csv.time_unit to the unit used by the declared time column.",
        )
    return CsvSpec(
        time_column=time_column,
        signal_column=signal_column,
        time_unit=cast(TimeUnit, time_unit),
    )


def _intervals(value: object) -> tuple[int, ...]:
    if not isinstance(value, list) or not value:
        raise BoundaryError(
            code="CASE_INTERVALS",
            message="candidate_intervals_us must be a non-empty JSON array.",
            repair="List positive integer microsecond intervals in ascending order.",
        )
    if any(type(interval) is not int or interval <= 0 for interval in value):
        raise BoundaryError(
            code="CASE_INTERVALS",
            message="every candidate interval must be a positive integer microsecond value.",
            repair="Replace boolean, decimal, zero, or negative values with positive integers.",
        )
    typed = cast(list[int], value)
    if typed != sorted(set(typed)):
        raise BoundaryError(
            code="CASE_INTERVALS",
            message="candidate intervals must be unique and strictly ascending.",
            repair="Sort candidate_intervals_us and remove duplicates.",
        )
    return tuple(typed)


def _trace_spec(value: object, *, base: Path, seen_ids: set[str], index: int) -> TraceSpec:
    label = f"traces[{index}]"
    data = _object(value, code="CASE_TRACES", label=label)
    _exact_keys(data, _TRACE_KEYS, code="TRACE_KEYS", label=label)

    trace_id = data["id"]
    if not _valid_text(trace_id):
        raise BoundaryError(
            code="TRACE_ID",
            message=f"{label}.id must be a non-empty string.",
            repair="Give every trace a stable, unique display ID.",
        )
    if trace_id in seen_ids:
        raise BoundaryError(
            code="TRACE_ID_DUPLICATE",
            message=f"trace ID {trace_id!r} is used more than once.",
            repair="Rename one trace so every traces[].id is unique.",
        )

    raw_file = data["file"]
    if not _valid_text(raw_file):
        raise BoundaryError(
            code="TRACE_PATH",
            message=f"{label}.file must be a non-empty relative path.",
            repair="Set file to a CSV path relative to the case manifest.",
        )
    try:
        relative_path = Path(raw_file)
        resolved = (base / relative_path).resolve()
    except (OSError, ValueError) as error:
        raise BoundaryError(
            code="TRACE_PATH",
            message=f"trace path {raw_file!r} is not a valid filesystem path.",
            repair="Replace traces[].file with a valid relative CSV path.",
        ) from error
    if relative_path.is_absolute():
        raise BoundaryError(
            code="TRACE_PATH_OUTSIDE",
            message=f"trace path {raw_file!r} is absolute.",
            repair="Move the CSV under the case directory and use a relative path.",
        )
    try:
        resolved.relative_to(base)
    except ValueError as error:
        raise BoundaryError(
            code="TRACE_PATH_OUTSIDE",
            message=f"trace path {raw_file!r} resolves outside the case directory.",
            repair="Move the CSV under the case directory and remove parent-directory segments.",
        ) from error
    if not resolved.is_file():
        raise BoundaryError(
            code="TRACE_PATH",
            message=f"trace file does not exist or is not a file: {raw_file}",
            repair="Export the named CSV beside the case or correct traces[].file.",
        )

    initial = data["expected_initial"]
    final = data["expected_final"]
    if type(initial) is not int or type(final) is not int or {initial, final} != {0, 1}:
        raise BoundaryError(
            code="TRACE_STATES",
            message=f"{label} expected states must be different integers 0 and 1.",
            repair="Set expected_initial and expected_final to 0 and 1 in the observed direction.",
        )

    seen_ids.add(trace_id)
    return TraceSpec(
        trace_id=trace_id,
        path=resolved,
        expected_initial=initial,
        expected_final=final,
    )


def read_case_manifest(path: Path) -> CaseSpec:
    """Read and validate a schema-version-1 case manifest."""

    source_path = path.resolve()
    data = _object(_read_json(source_path), code="CASE_SHAPE", label="case manifest")
    _exact_keys(data, _CASE_KEYS, code="CASE_KEYS", label="case manifest")

    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise BoundaryError(
            code="CASE_VERSION",
            message="schema_version must be the integer 1.",
            repair="Migrate the manifest to the documented schema version 1 fields.",
        )
    name = data["name"]
    if not _valid_text(name):
        raise BoundaryError(
            code="CASE_NAME",
            message="name must be a non-empty string.",
            repair="Set name to a short human-readable switch or test label.",
        )

    raw_traces = data["traces"]
    if not isinstance(raw_traces, list) or not raw_traces:
        raise BoundaryError(
            code="CASE_TRACES",
            message="traces must be a non-empty JSON array.",
            repair="Add at least one trace object referencing an exported CSV.",
        )
    base = source_path.parent.resolve()
    seen_ids: set[str] = set()
    traces = tuple(
        _trace_spec(item, base=base, seen_ids=seen_ids, index=index)
        for index, item in enumerate(raw_traces)
    )
    return CaseSpec(
        source_path=source_path,
        name=name,
        csv=_csv_spec(data["csv"]),
        candidate_intervals_us=_intervals(data["candidate_intervals_us"]),
        traces=traces,
    )
