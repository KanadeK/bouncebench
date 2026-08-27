# BounceBench

## Problem statement

How might we help keyboard builders, embedded developers, and electronics
makers choose a debounce interval from their own measured switch behavior,
without requiring them to infer policy behavior by eye from a waveform?

## Recommended direction

Build a small offline compiler for already-captured digital traces. A user
exports one channel per actuation from a logic analyzer or oscilloscope, lists
those CSV files in a case manifest, and supplies the finite interval set they
are willing to test. BounceBench measures the observed bounce, replays both
defer and eager policies, and produces evidence for every trace and interval.

The core insight is that capture software, firmware libraries, and latency
testers each solve a neighboring step, while interval choice is still commonly
left to a fixed default or visual guess. BounceBench does not replace those
tools; it makes the handoff between measurement and firmware explicit.

## Key assumptions to validate

- [x] Raw digital CSV is a practical common denominator. Saleae Logic 2 exposes
  raw digital CSV export, while generic column names keep the tool vendor
  neutral.
- [x] Eager and defer are meaningfully different decisions. QMK documents eager
  as immediate but not noise-resistant and defer as waiting for an unchanged
  interval and noise-resistant.
- [ ] A finite candidate list is sufficient for v0.1.0 users. The demo and
  report will make this visible; automatic continuous optimization is excluded.
- [ ] One-channel, one-actuation traces cover a useful first job. Matrix-level
  interactions are deliberately outside v0.1.0.

## MVP scope

- Versioned JSON manifest plus referenced CSV traces.
- Exact column mapping and `s`, `ms`, `us`, or `ns` time units.
- Boundary validation before any requested output directory is created.
- Edge reconstruction and observed bounce/final-dwell measurements.
- Deterministic eager and defer simulation for declared microsecond intervals.
- Smallest observed passing interval for each policy; defer is the primary
  recommendation only when every trace has enough observed final dwell.
- Stable JSON, formula-safe CSV, and escaped script-free HTML output.
- `validate`, `analyze`, and `demo` commands with exit codes 0/1/2.

## Not doing (and why)

- **No hardware capture or USB control** — device support would dominate the
  release and duplicate logic-analyzer projects.
- **No analog thresholding** — v0.1.0 accepts already-digitalized 0/1 data so
  electrical thresholds are not silently invented.
- **No firmware or C-header generation** — the report is evidence for a human
  decision, not authority to flash a device.
- **No matrix/global multi-key simulation** — each trace is one channel; per-row
  and global coupling need a separate data model.
- **No probabilistic safety claim** — a finite capture set cannot prove all
  future physical behavior.
- **No GUI, account, cloud storage, telemetry, or network calls** — none is
  needed to demonstrate the core job.

## Open questions resolved for v0.1.0

- Use explicit candidate intervals rather than inventing a search range.
- Use integer microseconds in the public manifest and integer nanoseconds
  internally after documented rounding.
- Treat too-short post-bounce observation as inconclusive, never as passing.

