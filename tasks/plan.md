# Implementation plan: BounceBench v0.1.0

## Overview

Deliver one vertical workflow: manifest plus real CSV traces -> validated edge
records -> eager/defer replay -> cross-trace decision -> deterministic reports
-> packaged installed CLI. Each behavioral slice starts with a failing test and
leaves the repository runnable.

## Architecture decisions

- Standard-library Python runtime with locked development/build tooling.
- Strict JSON and CSV boundary; immutable internal dataclasses.
- Streaming trace reduction followed by deterministic event simulation.
- One `scripts/check.py` command is the local and CI release gate.
- GitHub Release, not PyPI, is the v0.1.0 distribution channel.

## Dependency graph

```text
public manifest/CSV contract
        |
        +--> validated models --> trace edges --> policy replay
                                      |              |
                                      +--------------+--> decision
                                                             |
                                                             +--> JSON/CSV/HTML
                                                             +--> CLI exit status

package metadata --> installed console entry --> clean-install acceptance
local gate -------> CI ------------------------> release evidence
```

## Task list

### Phase 1: Contract and package foundation

- [ ] Task 1: Add package metadata, immutable model/error types, and model tests.
- [ ] Task 2: Add streaming trace ingestion after failing boundary tests.

### Checkpoint: validated inputs

- [ ] Focused tests pass and an actual CSV becomes an edge record.
- [ ] Invalid input creates no requested output directory.

### Phase 2: Core evidence engine

- [ ] Task 3: Implement defer and eager replay after failing algorithm tests.
- [ ] Task 4: Implement cross-trace recommendations and reason codes.
- [ ] Task 5: Render deterministic JSON, CSV, and HTML reports.

### Checkpoint: end-to-end core

- [ ] Ready and inconclusive cases produce inspectable real reports.
- [ ] Output is deterministic, escaped, and formula-safe.

### Phase 3: User and release surfaces

- [ ] Task 6: Add CLI commands, demo generation, and CLI integration tests.
- [ ] Task 7: Add committed examples, README, repair guide, license, and changelog.
- [ ] Task 8: Add the single gate, CI, release asset build, and clean-install test.

### Checkpoint: local release candidate

- [ ] Full `scripts/check.py` gate passes once on changed code.
- [ ] Final diff review resolves all required findings.
- [ ] Worktree, author, package version, and release metadata are clean.

### Phase 4: Remote release and notification

- [ ] Task 9: Move the independent checkout to `D:\我的\GitHub\bouncebench`,
  create the public repository, push final `main`, and verify CI.
- [ ] Task 10: Create annotated tag and formal Release with wheel, sdist, and
  demo asset; verify the tag and assets publicly.
- [ ] Task 11: Download the remote wheel into a clean environment, run a real
  example, verify unauthenticated access, and send the Gmail self-notification.

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Eager semantics are underspecified | Wrong policy result | Pin the v0.1.0 event contract in the spec and test unlock reconciliation explicitly; cite QMK only for the high-level eager/defer distinction |
| Short captures look falsely safe | Misleading recommendation | Require final dwell at least equal to each passing interval; otherwise mark the evaluation unproven and the case inconclusive |
| Vendor CSV variation | Users cannot import data | Map exact header names and time unit in the manifest; ignore unrelated columns; keep vendor adapters out of v0.1.0 |
| Large oscilloscope export | Excess memory/time | Stream rows and retain only first/last times plus state changes |
| GitHub authentication remains invalid | Remote closure blocked | Finish all local work, then use the official `gh auth login -h github.com -p https -w` flow once; never extract credentials |
| GitHub/network transient failure | Incomplete remote evidence | Preserve the exact error, distinguish auth/network/CI/release causes, and retry through a materially different safe path |

## Review policy

The owner explicitly delegated routine choices, so specification and plan
review are performed against the stated Definition of Done without pausing for
confirmation. Any finding that would expand scope or authority still stops the
work.

