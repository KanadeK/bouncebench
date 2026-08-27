# Specification: BounceBench v0.1.0

## Objective

BounceBench is an offline command-line tool for keyboard builders, embedded
developers, and electronics makers who already have digital switch captures.
It converts a case manifest and real CSV samples into measured bounce evidence,
eager/defer policy simulations, and a smallest observed passing interval for
each policy.

Success means a user can run a committed or generated example in under 60
seconds and inspect deterministic JSON, CSV, and HTML that came from the actual
sample stream. Invalid input must fail with a code, explanation, and repair;
valid but insufficient evidence must be reported as inconclusive rather than
silently treated as success.

## Assumptions

1. Each CSV represents one observed actuation of one digital signal.
2. The CSV has a header and user-declared time and signal columns.
3. Signal samples are exactly `0` or `1`; analog threshold selection is outside
   v0.1.0.
4. Candidate debounce intervals are positive integer microseconds supplied by
   the user. BounceBench does not invent a hardware-safe upper bound.
5. The owner delegated routine product and technical choices for this release;
   no additional selection checkpoint is required unless scope or authority
   changes.

## Authoritative behavior sources

- QMK's debounce documentation defines **eager** as reporting a change
  immediately and ignoring further input for the debounce period, and
  **defer** as waiting for no changes for the debounce period:
  <https://docs.qmk.fm/features/debounce_type>
- Saleae's official automation API confirms that Logic 2 exports selected raw
  digital channels as CSV:
  <https://docs.saleae.com/automation/api/automation/Capture#export_raw_data_csv>
- PyPA documents the `src/` layout and `[project.scripts]` console entry point:
  <https://packaging.python.org/en/latest/guides/creating-command-line-tools/>
- uv documents locked syncing and running in GitHub Actions:
  <https://docs.astral.sh/uv/concepts/projects/sync/> and
  <https://docs.astral.sh/uv/guides/integration/github/>

These sources define neighboring formats and semantics. BounceBench's exact
single-channel replay contract below is its own versioned public interface.

## Tech stack

- Python 3.11 or newer; local development pin: Python 3.11.
- Standard library only at runtime: `argparse`, `csv`, `dataclasses`, `decimal`,
  `html`, `json`, `pathlib`, `tempfile`, and `zipfile` as needed.
- `hatchling` build backend.
- uv 0.11.20 locally; `uv.lock` is the authoritative exact dependency set.
- Development tools, locked in `uv.lock`: Ruff, mypy, pytest, pytest-cov,
  build tooling, and pip-audit.
- GitHub Actions with commit-pinned checkout/setup actions and the same single
  acceptance command used locally.

No runtime dependency is justified for CSV parsing, CLI parsing, simulation,
JSON/CSV/HTML rendering, or packaging metadata access.

## Commands

```text
Bootstrap:  uv sync --locked --dev
Focused:    uv run --no-sync pytest tests/test_simulate.py -q
Full gate:  uv run --no-sync python scripts/check.py
Build:      uv build
CLI:        uv run --no-sync bouncebench --help
Demo:       uv run --no-sync bouncebench demo --out build/demo
Validate:   uv run --no-sync bouncebench validate CASE.json
Analyze:    uv run --no-sync bouncebench analyze CASE.json --out NEW_DIRECTORY
```

On this Windows machine only, commands set `UV_CACHE_DIR` to the repository's
ignored `.uv-cache` because the profile's default uv cache path is unusable.
That environment workaround is not part of the public CLI contract.

## Public input contract

### Case manifest

The JSON object is strict: unknown keys fail validation.

```json
{
  "schema_version": 1,
  "name": "panel switch sample",
  "csv": {
    "time_column": "Time [s]",
    "signal_column": "Button",
    "time_unit": "s"
  },
  "candidate_intervals_us": [500, 1000, 2000, 5000],
  "traces": [
    {
      "id": "press-01",
      "file": "press-01.csv",
      "expected_initial": 1,
      "expected_final": 0
    }
  ]
}
```

Rules:

- `schema_version` is exactly `1`.
- `name` is a non-empty display string.
- column names are non-empty and different.
- `time_unit` is exactly `s`, `ms`, `us`, or `ns`.
- `candidate_intervals_us` contains unique positive integers in ascending order.
- `traces` is a non-empty array with unique non-empty IDs.
- trace `file` values are relative paths that resolve inside the manifest's
  directory; absolute and escaping paths fail.
- expected states are `0` or `1` and must differ.

### Trace CSV

- UTF-8 with a header row.
- Required named columns are taken from the case manifest; unrelated columns
  are ignored.
- time values are finite, non-negative decimal numbers and must increase
  strictly after conversion to signed 64-bit integer nanoseconds.
- conversion uses decimal arithmetic and half-up rounding to the nearest
  nanosecond.
- signal values are exactly the text `0` or `1` after surrounding whitespace is
  removed.
- the first and last samples must equal the declared expected states.
- the trace must contain at least one state transition.

## Core processing contract

1. Stream each CSV and collapse adjacent samples with the same signal into a
   raw edge series while retaining the first and last sample times.
2. Measure:
   - first edge time;
   - last edge time;
   - observed bounce duration (`last_edge - first_edge`);
   - observed final dwell (`capture_end - last_edge`);
   - raw edge count.
3. Replay every trace for each declared interval under two policies:
   - `defer`: an input state is emitted only after it has remained unchanged
     for the whole interval; any edge restarts the timer.
   - `eager`: the first eligible change is emitted immediately; input changes
     are ignored until the interval expires, after which the current raw state
     is reconciled if it differs from output. A reconciliation emission starts
     a new lockout. Otherwise the lockout is half-open: an edge exactly at the
     expiry time is handled after reconciliation and is eligible to start a new
     output transition.
4. An evaluation passes only if it emits exactly one output transition, ends
   in the expected final state, and the capture observes the final raw state
   for at least the candidate interval after the last raw edge.
5. For each policy, select the smallest candidate that passes every trace.
6. Overall status is `ready` only when `defer` has a recommendation. QMK calls
   defer noise-resistant; eager results remain visible as a latency trade-off.
   Otherwise status is `inconclusive`.

“Observed passing” refers only to the supplied traces. It is not a claim about
all future switch actuations, electrical safety, component health, or a
particular firmware scan loop.

## Public output contract

`analyze` writes a previously nonexistent directory containing exactly:

- `report.json`: schema version, tool version, normalized case summary, overall
  status, policy recommendations, per-trace measurements, every evaluation,
  findings, and limitations.
- `evaluations.csv`: one row per trace/policy/interval with measurements,
  emitted transitions, final state, proof status, and reason code.
- `report.html`: escaped, self-contained, script-free human report with the
  decision, candidate table, per-trace evidence, and repair guidance.

Outputs contain no current timestamp and use deterministic ordering. CSV text
cells beginning with `=`, `+`, `-`, or `@` are prefixed with an apostrophe.
All user-controlled HTML text is escaped.

The requested directory is created only after all external input has been read
and validated. Files are assembled in a temporary sibling and moved into place
so input or rendering failure does not leave a misleading partial report.

## Exit and error semantics

| Exit | Meaning | Output behavior |
| ---: | --- | --- |
| 0 | manifest and traces valid; `validate` succeeded, or `analyze` is `ready` | analysis writes all three reports |
| 1 | manifest and traces valid but no defer interval has enough passing evidence | analysis still writes all three reports with `inconclusive` status and repairs |
| 2 | CLI usage, JSON/CSV/schema/path, or filesystem boundary error | no requested analysis directory is created |

Every handled boundary error prints `[CODE] message` followed by `repair:` and
one user-executable next action. Unexpected internal errors are not converted
to success or hidden behind a fallback.

## Project structure

```text
src/bouncebench/       application package
  cli.py               argparse boundary and exit semantics
  errors.py            typed boundary errors
  models.py            validated internal data contracts
  trace.py             streaming CSV normalization and edge extraction
  simulate.py          eager/defer replay
  analyze.py           cross-trace decision logic
  render.py            deterministic JSON/CSV/HTML output
tests/                  unit and CLI integration tests
examples/               committed ready/inconclusive/invalid cases
scripts/check.py        single local/CI acceptance command
docs/                   research, specification, decisions, repairs
tasks/                  implementation plan and live checklist
.github/workflows/ci.yml exact gate on main, pull requests, and release tags
```

## Code style

Use explicit immutable records, integer time values with unit suffixes, and one
validated boundary before trusting internal types:

```python
@dataclass(frozen=True, slots=True)
class Edge:
    time_ns: int
    state: int


def bounce_duration_ns(edges: tuple[Edge, ...]) -> int:
    return edges[-1].time_ns - edges[0].time_ns
```

- `snake_case` functions/variables, `PascalCase` types, uppercase constants.
- Type every public and internal function; strict mypy is required.
- Avoid generic helpers and abstractions until a second real caller needs them.
- Comments explain policy semantics or evidence boundaries, not obvious syntax.

## Testing strategy

- Unit tests cover JSON validation, streamed trace normalization, rounding,
  edge measurements, defer replay, eager reconciliation, recommendation
  selection, escaping, and formula-safe CSV.
- Integration tests invoke the installed-style console entry point for ready,
  inconclusive, invalid, existing-output, and demo paths.
- Real temporary files are preferred to mocks; no network or hardware is mocked
  as proof of the core product.
- Branch coverage must be at least 90%; no skipped or disabled tests.
- The full gate builds wheel and sdist, installs the wheel in a new virtual
  environment without source import leakage, and runs ready, inconclusive, and
  invalid behavior through the installed `bouncebench` executable.

## Threat model and security boundaries

Trust boundaries are the manifest, referenced CSV files, CLI paths, and all
text later rendered into CSV/HTML. Assets are local file confidentiality,
output integrity, and predictable resource use.

- Reject manifest trace paths outside the manifest directory.
- Never invoke a shell or interpret CSV fields as code.
- Escape HTML and neutralize spreadsheet formula prefixes.
- Refuse to overwrite an existing output path.
- Stream CSV rows so capture size does not become proportional memory use.
- Keep runtime dependency-free; lock and audit development/build dependencies.
- Commit no secrets, credentials, telemetry, or outbound endpoints.

## Boundaries

### Always

- Write a failing test before each behavior implementation.
- Validate only at the JSON/CSV/CLI/filesystem boundaries, then trust internal
  dataclasses.
- Run the focused test after each slice and the full gate before release.
- Keep reports deterministic and limitations visible.

### Already authorized within this goal

- Add the minimum development/build dependencies, CI configuration, release
  assets, tag, and public repository needed for v0.1.0.
- Make routine product choices that do not expand the single core workflow.

### Never

- Add analog inference, hardware control, firmware flashing, accounts, cloud
  services, telemetry, or a GUI in v0.1.0.
- Skip a failing test, weaken an assertion, hide an exception, or fabricate
  output to pass a gate.
- read or commit credentials, modify another local project, or initialize the
  outer `D:\我的\GitHub` collection as this repository.

## Success criteria

### Local product and release gate

- Ready, boundary/inconclusive, and invalid examples behave as specified.
- Ruff formatting/lint, strict mypy, tests with branch coverage, dependency
  audit, build, package contents, clean wheel install, installed CLI, README
  commands, and CI-command parity all pass through `scripts/check.py`.
- README includes the problem, audience, install, 60-second quick start,
  input/output, limitations, and troubleshooting.
- Final diff review finds no unresolved correctness, security, architecture, or
  maintenance issue; worktree and author/contributor state are clean.

### Remote Definition of Done

- Public GitHub repository and final default branch are reachable.
- GitHub CI passes on the final commit and release tag.
- Annotated `v0.1.0` points to that final commit.
- A non-draft, non-prerelease GitHub Release contains wheel, sdist, and demo
  asset.
- A newly downloaded remote wheel installs in a clean environment and the
  installed CLI analyzes a real example successfully.
- Repository and Release are accessible through unauthenticated public HTTP.
- Capability limits remain visible in README and Release notes.
- Gmail self-notification containing evidence and links is sent only after all
  prior checks succeed.

## Open questions

No unresolved question changes v0.1.0 scope. Automatic interval generation,
analog thresholding, and matrix/global policy replay are explicit future
possibilities, not commitments.
