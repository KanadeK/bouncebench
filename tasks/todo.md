# BounceBench task checklist

## Task 1: Package and typed contracts

**Description:** Establish a buildable package and the internal records that
represent validated cases, traces, edges, evaluations, and findings.

**Acceptance criteria:**

- [ ] `pyproject.toml` exposes the `bouncebench` console entry and locks only
  justified build/development dependencies.
- [ ] Model construction rejects no data internally; all validation is kept at
  the external boundary.
- [ ] Version is exactly `0.1.0` in package metadata and runtime output.

**Verification:** focused model/import tests fail first, then pass; package
imports through the installed/editable environment.

**Dependencies:** None

**Files likely touched:** `pyproject.toml`, `src/bouncebench/__init__.py`,
`src/bouncebench/models.py`, `src/bouncebench/errors.py`, `tests/test_models.py`

## Task 2: Manifest and trace ingestion

**Description:** Parse the strict manifest, stream referenced CSV files, and
produce measured edge traces only after all boundary rules pass.

**Acceptance criteria:**

- [ ] Valid digital CSV is reduced to deterministic edges and measurements.
- [ ] Unknown keys, escaping paths, missing columns, non-binary signals, rounded
  duplicate times, and state mismatches fail with code and repair.
- [ ] Large row counts do not become proportional retained sample objects.

**Verification:** focused ingestion tests include real temporary JSON/CSV files
and begin red.

**Dependencies:** Task 1

**Files likely touched:** `src/bouncebench/input.py`, `src/bouncebench/trace.py`,
`tests/test_input.py`, `tests/test_trace.py`

## Task 3: Policy replay

**Description:** Replay a normalized edge trace under the specified defer and
eager contracts for one candidate interval.

**Acceptance criteria:**

- [ ] Defer restarts its timer on every raw edge.
- [ ] Eager emits immediately, ignores during lockout, and reconciles the raw
  state at unlock.
- [ ] Evaluation records output transitions, final state, first latency, proof
  status, and a stable reason code.

**Verification:** hand-calculated timelines fail before implementation and pass
afterward.

**Dependencies:** Task 2

**Files likely touched:** `src/bouncebench/simulate.py`,
`tests/test_simulate.py`

## Task 4: Cross-trace decision

**Description:** Evaluate all candidates and choose the smallest observed
passing interval per policy without hiding insufficient evidence.

**Acceptance criteria:**

- [ ] Every trace/policy/interval combination is retained.
- [ ] A policy recommendation exists only when every trace passes and is proven.
- [ ] Overall status is ready only with a defer recommendation.

**Verification:** ready with an eager latency trade-off, no-candidate, and
too-short-tail cases begin red and then pass. With the shared final-dwell proof
rule, an eager-only passing candidate is not a valid state: eager passing also
implies defer passing for the same observed trace and interval.

**Dependencies:** Task 3

**Files likely touched:** `src/bouncebench/analyze.py`,
`tests/test_analyze.py`

## Task 5: Reports

**Description:** Compile the decision into deterministic JSON, CSV, and
script-free HTML in a new directory.

**Acceptance criteria:**

- [ ] Three exact files are emitted atomically with no timestamp noise.
- [ ] JSON contains every measurement/evaluation and the limitation boundary.
- [ ] CSV formula prefixes are neutralized and HTML user text is escaped.

**Verification:** byte-equality and hostile display-string tests begin red and
then pass.

**Dependencies:** Task 4

**Files likely touched:** `src/bouncebench/render.py`,
`tests/test_render.py`

## Task 6: CLI and demo

**Description:** Expose `validate`, `analyze`, and `demo` with stable exit codes
and actionable boundary errors.

**Acceptance criteria:**

- [ ] Ready returns 0, inconclusive returns 1 with reports, invalid returns 2
  without the requested report directory.
- [ ] Demo creates actual input files and analyzes them through the same core.
- [ ] Help and version work from the packaged console entry.

**Verification:** subprocess integration tests begin red and then pass.

**Dependencies:** Tasks 2, 4, 5

**Files likely touched:** `src/bouncebench/cli.py`,
`src/bouncebench/__main__.py`, `src/bouncebench/demo.py`,
`tests/test_cli.py`

## Task 7: Examples and user documentation

**Description:** Provide committed ready, inconclusive, and invalid examples
plus complete first-screen and repair documentation.

**Acceptance criteria:**

- [ ] README covers problem, user, install, 60-second start, input/output,
  known limits, and troubleshooting.
- [ ] Example commands produce the documented status and files.
- [ ] MIT license and v0.1.0 changelog are present.

**Verification:** gate runs the README's main commands against committed data.

**Dependencies:** Task 6

**Files likely touched:** `README.md`, `docs/repair.md`, `CHANGELOG.md`,
`LICENSE`, `examples/`

## Task 8: Acceptance gate and CI

**Description:** Make one command prove formatting, lint, types, tests,
examples, build, package contents, clean install, installed CLI, and CI parity.

**Acceptance criteria:**

- [ ] `uv run --no-sync python scripts/check.py` is the only CI quality command.
- [ ] Wheel, sdist, and demo ZIP are produced for release.
- [ ] A fresh venv installs the wheel and runs ready/inconclusive/invalid paths.

**Verification:** run the full gate once after the final code change and inspect
the resulting artifacts.

**Dependencies:** Task 7

**Files likely touched:** `scripts/check.py`, `.github/workflows/ci.yml`,
`tests/test_release.py`, `uv.lock`

## Tasks 9-11: Remote release closure

**Acceptance:** every item in `docs/spec.md` under Remote Definition of Done has
public or command evidence, followed by successful Gmail self-delivery.

**Verification:** exact commit/tag/API/CI/asset queries, clean remote download
and install, unauthenticated HTTP checks, and sent-message confirmation.
