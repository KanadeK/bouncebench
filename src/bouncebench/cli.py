"""Command-line boundary for validation, analysis, and the real demo."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NoReturn, cast

from bouncebench import __version__
from bouncebench.analyze import analyze_case
from bouncebench.demo import create_demo
from bouncebench.errors import BoundaryError
from bouncebench.input import read_case_manifest
from bouncebench.models import AnalysisResult
from bouncebench.render import render_reports
from bouncebench.trace import read_trace


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise BoundaryError(
            code="CLI_USAGE",
            message=message,
            repair=f"Run '{self.prog} --help' and use one of the documented command forms.",
        )


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="bouncebench",
        description="Turn digital switch captures into observed debounce evidence.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subcommands = parser.add_subparsers(dest="command", required=True)

    validate = subcommands.add_parser(
        "validate", help="validate a case manifest and every referenced CSV"
    )
    validate.add_argument("case", type=Path, help="path to schema-version-1 case JSON")

    analyze = subcommands.add_parser(
        "analyze", help="analyze a case and create deterministic evidence reports"
    )
    analyze.add_argument("case", type=Path, help="path to schema-version-1 case JSON")
    analyze.add_argument("--out", required=True, type=Path, help="new report directory")

    demo = subcommands.add_parser("demo", help="create and analyze a self-contained real demo")
    demo.add_argument("--out", required=True, type=Path, help="new demo directory")
    return parser


def _print_analysis(result: AnalysisResult, report_path: Path) -> None:
    defer = (
        "none observed" if result.defer_interval_us is None else f"{result.defer_interval_us} us"
    )
    eager = (
        "none observed" if result.eager_interval_us is None else f"{result.eager_interval_us} us"
    )
    print(f"status: {result.status}")
    print(f"defer: {defer}")
    print(f"eager: {eager}")
    print(f"report: {report_path.absolute()}")


def _run(args: argparse.Namespace) -> int:
    command = cast(str, args.command)
    if command == "validate":
        case = read_case_manifest(cast(Path, args.case))
        for trace in case.traces:
            read_trace(trace, case.csv)
        trace_label = "trace" if len(case.traces) == 1 else "traces"
        interval_label = "interval" if len(case.candidate_intervals_us) == 1 else "intervals"
        print(
            f"valid: {len(case.traces)} {trace_label}, "
            f"{len(case.candidate_intervals_us)} candidate {interval_label}"
        )
        return 0
    if command == "analyze":
        output = cast(Path, args.out)
        result = analyze_case(read_case_manifest(cast(Path, args.case)))
        render_reports(result, output)
        _print_analysis(result, output)
        return 0 if result.status == "ready" else 1

    output = cast(Path, args.out)
    result = create_demo(output)
    _print_analysis(result, output / "report")
    return 0 if result.status == "ready" else 1


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and convert only expected boundary failures to exit 2."""

    try:
        return _run(_parser().parse_args(argv))
    except BoundaryError as error:
        print(error, file=sys.stderr)
        return 2
