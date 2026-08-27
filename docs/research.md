# BounceBench selection research

Research date: 2026-08-27

## Research question

How might we ship a public OSS tool that solves one concrete problem in under
60 seconds, has a real input-to-output algorithm, and does not repeat the local
portfolio or the closest GitHub projects?

This is a bounded prior-art review, not a claim that all of GitHub has been
searched or that no similar software can ever exist.

## Local and prior-work inventory

The top level of `D:\我的\GitHub` contained 228 project-like directories after
excluding hidden caches, the outer `.git` directory, and generic holding
directories. The inventory included the previously released or developed
BalloonOrder, SofaPilot, MeshReady, TeachGraph, ReapCheck, Query Quilt,
Data XRay Local, README Flightcheck, and ManualCare, plus recent projects such
as BinderShift, CallItWrap, ChoirWeave, ClassCarry, DewWait, ExhibitDose,
FundRoute, MountScribe, PlateProof, and TrayTurn.

The recent projects were inspected at their README front sections, not inferred
from directory names. Their product jobs cover physical collection layout,
film handoff reconciliation, choral breath assignment, school-bag logistics,
condensation waiting estimates, museum light exposure, restricted-fund
allocation, perspective-correct drilling templates, microplate layout risk,
and propagation-resource scheduling.

A case-insensitive scan of readable local READMEs for `debounce`, `contact
bounce`, `switch bounce`, `logic analyzer`, `oscilloscope`, and `GPIO` found no
matching project. One nested pet-release directory denied recursive access;
the top-level directory inventory and all plausibly related project roots were
still readable. No local project name, README, or remembered proposal described
the BounceBench workflow.

## Three candidates from different domains

Scores are 1 (weak) through 5 (strong). The seven columns follow the owner's
selection criteria: real problem, substantive difference, real core rather
than a shell, 60-second demonstration, v0.1.0 feasibility, simple install and
clear result, and maintenance cost.

| Candidate | Domain and job | Problem | Difference | Real core | Demo | Feasible | Install | Maintain | Total |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **BounceBench** | Embedded hardware: turn captured switch traces into measured bounce evidence and simulated debounce intervals | 4 | 5 | 5 | 5 | 5 | 5 | 4 | **33** |
| LoopWeld | Audio: detect and repair loop seams in WAV files | 4 | 2 | 3 | 5 | 4 | 4 | 3 | 25 |
| GlyphRoute | Typography: find a minimal ordered font fallback chain for a real text corpus | 4 | 3 | 4 | 4 | 3 | 3 | 3 | 24 |

### Why the other candidates were rejected

- **LoopWeld:** [AutoLooper](https://github.com/YoshimiKudo/AutoLooper)
  already detects and edits loop markers for game music;
  [seamlessloop](https://github.com/schollz/seamlessloop) and
  [Signet](https://github.com/SamWindell/Signet) already create seamless or
  crossfaded loops. An evidence report would not create enough product-level
  separation for this release.
- **GlyphRoute:** [FontScan](https://github.com/grokify/fontscan) already checks
  real documents for missing glyphs and recommends installed fonts;
  [Range Proof](https://github.com/typedev/range-proof) and
  [Reglyph](https://github.com/brrd/reglyph) already expose detailed font
  coverage. Optimizing a multi-font chain is different, but correct shaping,
  collections, emoji sequences, and platform fallback behavior make the first
  complete version materially riskier.

## Closest BounceBench projects and README-level differences

The following README pages were opened and read. Search snippets alone were not
used as the comparison basis.

| Project | What its README says it does | Material difference from BounceBench |
| --- | --- | --- |
| [Sinity/intercept-bounce](https://github.com/Sinity/intercept-bounce) | Filters live Linux `input_event` keyboard events and reports dropped-event and near-miss statistics | Operates after the keyboard/OS boundary on runtime events; it does not ingest raw electrical traces, reconstruct contact bounce, or compare candidate eager/defer filters against the same captures |
| [thomasfredericks/Bounce2](https://github.com/thomasfredericks/Bounce2) | Provides Arduino debouncer classes with stable, lock-out, and prompt-detection algorithms | It is firmware/runtime code that requires the user to choose an interval; BounceBench is an offline measurement and parameter-evidence tool and emits no firmware |
| [joelspadin/keyboard-latency-tester](https://github.com/joelspadin/keyboard-latency-tester) | Uses a Raspberry Pi and optocoupler to measure end-to-end keyboard latency and stores measurements as CSV | Measures total device-to-host latency, not the raw contact transition series or whether a debounce policy emits extra transitions |
| [gusmanb/logicanalyzer](https://github.com/gusmanb/logicanalyzer) | Supplies logic-analyzer hardware/software for capture, visualization, protocol analysis, and export | Captures and displays general digital signals; it does not compile switch captures into bounce durations, policy simulations, or an interval decision |
| [seamusdemora/LTspice-PWLfiles](https://github.com/seamusdemora/LTspice-PWLfiles) | Thins oscilloscope CSV contact-bounce captures into LTspice PWL input | Converts file formats for circuit simulation; it does not evaluate debounce behavior or produce a multi-trace decision report |
| [qmk/qmk_firmware](https://github.com/qmk/qmk_firmware/blob/master/docs/feature_debounce_type.md) | Documents eager/defer and global/per-row/per-key firmware debounce algorithms | Defines and implements keyboard firmware behavior; BounceBench replays one-channel observed traces offline and makes the pass/fail evidence inspectable |

The nearest projects are complementary: a logic analyzer produces the input,
QMK or Bounce2 consumes a chosen setting, and BounceBench supplies the missing
evidence step between them.

## Search coverage

Multiple keyword groups were used, including:

- `switch bounce analyzer logic analyzer CSV debounce measurement`
- `contact bounce visualization sigrok CSV`
- `button bounce analysis python CSV`
- `switch debounce testing tool capture trace`
- `raw switch traces debounce`
- `audio seamless loop finder WAV crossfade CLI`
- `detect loop points WAV audio`
- `font fallback chain glyph coverage CLI missing glyphs`
- `unicode text font coverage audit CLI fallback fonts`
- exact-name checks for `BounceBench`, `BounceProof`, and `DebounceLab`

No indexed exact-name collision for **BounceBench** was found during this pass.
That is a time-specific search result, not a reservation or trademark opinion.

## Selected direction

Build **BounceBench**, an offline Python CLI that reads a versioned JSON case
and referenced digital CSV traces, reconstructs electrical edges, measures each
observed bounce window, simulates defer and eager debounce policies over a
declared interval set, and emits deterministic JSON, CSV, and script-free HTML
evidence.

The differentiator is the end-to-end job:

> raw measured traces -> normalized edges -> policy replay -> smallest observed
> passing interval per policy -> auditable report with uncertainty

The tool will say “inconclusive” when the capture tail is too short or no
declared interval passes. It will not claim electrical safety, switch lifetime,
or universal reliability outside the supplied captures.

