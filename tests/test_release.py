import tomllib
from pathlib import Path

import pytest

from bouncebench.analyze import analyze_case
from bouncebench.errors import BoundaryError
from bouncebench.input import read_case_manifest

ROOT = Path(__file__).resolve().parents[1]
CI_GATE = "uv run --no-sync python scripts/check.py"


def test_release_metadata_has_one_runtime_entry_and_no_dependencies() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]

    assert project["name"] == "bouncebench"
    assert project["version"] == "0.1.0"
    assert project["readme"] == "README.md"
    assert project["dependencies"] == []
    assert project["scripts"] == {"bouncebench": "bouncebench.cli:main"}
    assert project["authors"] == [
        {"name": "KanadeK", "email": "121669563+KanadeK@users.noreply.github.com"}
    ]


def test_ci_uses_pinned_official_actions_and_the_single_gate() -> None:
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    assert "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1" in workflow
    assert "astral-sh/setup-uv@c771a70e6277c0a99b617c7a806ffedaca235ff9" in workflow
    assert 'version: "0.11.20"' in workflow
    assert workflow.count(CI_GATE) == 1
    assert "contents: read" in workflow
    assert "persist-credentials: false" in workflow


def test_readme_exposes_required_first_run_and_failure_contract() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    for required in (
        "## 60-second quick start",
        "bouncebench demo --out bouncebench-demo",
        "bouncebench validate case.json",
        "bouncebench analyze case.json --out switch-report",
        "## Known limitations",
        "[TRACE_SIGNAL]",
        "[OUTPUT_EXISTS]",
        CI_GATE,
    ):
        assert required in readme


def test_committed_examples_produce_ready_inconclusive_and_invalid() -> None:
    ready = analyze_case(read_case_manifest(ROOT / "examples" / "ready" / "case.json"))
    inconclusive = analyze_case(
        read_case_manifest(ROOT / "examples" / "inconclusive" / "case.json")
    )

    assert ready.status == "ready"
    assert ready.defer_interval_us == 500
    assert inconclusive.status == "inconclusive"
    with pytest.raises(BoundaryError, match=r"\[TRACE_SIGNAL\]"):
        analyze_case(read_case_manifest(ROOT / "examples" / "invalid" / "case.json"))
