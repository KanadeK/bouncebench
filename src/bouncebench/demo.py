"""Self-contained real input data for the installed 60-second demonstration."""

from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from bouncebench.analyze import analyze_case
from bouncebench.errors import BoundaryError
from bouncebench.input import read_case_manifest
from bouncebench.models import AnalysisResult
from bouncebench.render import render_reports

_TRACES = {
    "press-a.csv": (
        "time_us,level,note\n0,1,start\n100,0,edge\n240,1,bounce\n430,0,settled\n5430,0,end\n"
    ),
    "press-b.csv": (
        "time_us,level,note\n0,1,start\n120,0,edge\n180,1,bounce\n310,0,settled\n5310,0,end\n"
    ),
    "release-a.csv": (
        "time_us,level,note\n0,0,start\n80,1,edge\n150,0,bounce\n260,1,settled\n5260,1,end\n"
    ),
}


def _manifest() -> str:
    payload = {
        "schema_version": 1,
        "name": "BounceBench demo switch",
        "csv": {
            "time_column": "time_us",
            "signal_column": "level",
            "time_unit": "us",
        },
        "candidate_intervals_us": [500, 1000, 2000],
        "traces": [
            {
                "id": "press-a",
                "file": "traces/press-a.csv",
                "expected_initial": 1,
                "expected_final": 0,
            },
            {
                "id": "press-b",
                "file": "traces/press-b.csv",
                "expected_initial": 1,
                "expected_final": 0,
            },
            {
                "id": "release-a",
                "file": "traces/release-a.csv",
                "expected_initial": 0,
                "expected_final": 1,
            },
        ],
    }
    return json.dumps(payload, indent=2) + "\n"


def create_demo(output_dir: Path) -> AnalysisResult:
    """Atomically write demo inputs and reports after running the real pipeline."""

    output_dir = output_dir.absolute()
    if os.path.lexists(output_dir):
        raise BoundaryError(
            code="OUTPUT_EXISTS",
            message=f"demo output path already exists: {output_dir}",
            repair="Choose a new --out directory or move the existing path aside.",
        )
    if not output_dir.parent.is_dir():
        raise BoundaryError(
            code="OUTPUT_PARENT",
            message=f"demo output parent does not exist: {output_dir.parent}",
            repair="Create the parent directory, then run demo again.",
        )

    try:
        with TemporaryDirectory(prefix=f".{output_dir.name}-", dir=output_dir.parent) as root:
            assembled = Path(root) / output_dir.name
            traces_dir = assembled / "traces"
            traces_dir.mkdir(parents=True)
            for filename, content in _TRACES.items():
                (traces_dir / filename).write_text(content, encoding="utf-8", newline="\n")
            case_path = assembled / "case.json"
            case_path.write_text(_manifest(), encoding="utf-8", newline="\n")
            result = analyze_case(read_case_manifest(case_path))
            render_reports(result, assembled / "report")
            assembled.replace(output_dir)
    except OSError as error:
        raise BoundaryError(
            code="DEMO_WRITE",
            message=f"cannot create demo directory {output_dir}: {error}",
            repair="Check parent-directory permissions and available space, then use a new path.",
        ) from error
    return result
