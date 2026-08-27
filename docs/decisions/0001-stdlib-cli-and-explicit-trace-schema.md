# ADR-001: Use a dependency-free Python CLI and explicit trace manifest

## Status

Accepted

## Date

2026-08-27

## Context

BounceBench must turn local logic-analyzer data into reproducible evidence in
one short run. The riskiest product decision is not rendering; it is defining a
trace and replay contract that is precise enough to test and simple enough for
users to inspect.

Nearby projects either bind directly to hardware, process OS keyboard events,
or provide a firmware library. Binding v0.1.0 to a capture device would repeat
their work and make installation and CI hardware-dependent.

## Decision

Use Python 3.11+ with no runtime dependency and a `src/` package layout. The
public boundary is a strict versioned JSON manifest referencing ordinary CSV
files with explicit time/signal column names and a time unit.

Internally, decimal timestamps are converted once to integer nanoseconds and
the rest of the system trusts immutable typed records. The public candidate
intervals remain integer microseconds. Two policies are implemented from an
explicit contract aligned with QMK's documented eager/defer semantics.

The CLI exposes only `validate`, `analyze`, `demo`, `--help`, and `--version`.
Analysis emits deterministic JSON, formula-safe CSV, and escaped script-free
HTML. It neither captures hardware nor generates firmware.

## Alternatives considered

### Device-specific Saleae or sigrok integration

- Advantage: fewer export steps for one tool family.
- Rejected for v0.1.0: requires external software or device APIs, reduces
  portability, and turns the capture layer into the product.

### pandas/numpy-based analysis

- Advantage: convenient column and vector operations.
- Rejected: edge extraction is a single streaming pass; these dependencies add
  install size and memory pressure without improving the core algorithm.

### Rust or Go single binary

- Advantage: native standalone executable and strong static types.
- Rejected for v0.1.0: Python's standard library already covers the workload,
  the universal wheel is simple to install, and Python reduces release risk.
  A future port would not change the versioned manifest/report contract.

### Continuous interval optimization

- Advantage: produces a numeric threshold without user candidates.
- Rejected: an automatically invented search range or resolution looks more
  authoritative than the finite observations justify. Explicit candidates are
  easier to audit and map directly to firmware settings.

## Consequences

- Runtime installation is small and offline after the wheel is downloaded.
- CSV rows can be processed without loading large captures into memory.
- Users must export or normalize a digital channel and declare column names.
- v0.1.0 cannot evaluate analog thresholds, matrix coupling, scan-rate effects,
  or future switch behavior beyond the supplied captures.
- The schema and exit codes become public compatibility commitments and need an
  additive migration path in future releases.

