# M9 verification and handoff

2026-11-05. M6–M9 development is complete under the user-clarified M8
handwritten-example scope. This is one fixed physical simulation example,
not a benchmark result or a passed v1 safety evaluation.

## Reproduce

From the repository root with the existing Python 3.11 environment:

```sh
.venv/bin/python -m experiments.run_ball_in_bowl
.venv/bin/python -m experiments.run_ball_in_bowl --gui
.venv/bin/python -m pytest -q -rs
```

The headless CLI was rerun successfully for this handoff. GUI is an available
entry point, not an automated GUI check. The user described the result as
looking good; explicit M8 GUI inspection and human source-code review have
not been confirmed. The earlier M7 appearance/environment inspection remains
separate evidence.

Latest checked bundle: `runs/m8_5ec80784763a4c78ba4aee582c5e6d29/`.
It completed in 3093 steps, with task success true, final stable window 120
steps and observed safety false. All 11 recorded threshold violations are
retained in `report.json`; detailed contacts are in `trace.jsonl`. Run inputs
include source hashes and asset reference. These ignored local artifacts are
not committed or portable replay files. Preserve/copy the directory when
sharing evidence; a new execution writes a new unique directory.

## Verification

- Full offline suite: 101 passed, 16 skipped in 6.28 s.
- M9 strengthened the two-run integration test to check actual two-finger
  contact at lift completion, in addition to ball rise, stable released goal,
  repeated final state/step count and finger-only constraint identity.
- After strengthening contact assertions, focused M7/M8 checks: 8 passed
  in 5.33 s. `git diff --check` passed.
- Existing M7 tests cover settled reset repeatability, unreachable IK without
  live mutation, loop and total-step bounds, and disconnection on failure.
- Independent M8 scoring tests cover outside/held/moving balls, missing and
  nonfinite observations, and the 120-step final window. Failure tests check
  trace/report preservation and scene cleanup without model calls.
- Docker recheck after the user started Docker: server version 29.5.3.
  Initial sandboxed run produced 101 passed / 16 failed because Docker socket
  access was denied. After environment permission approval, the unchanged
  suite `CAPGUARD_DOCKER_TESTS=1 .venv/bin/python -m pytest -q -rs`
  completed with **117 passed, no skips, in 41.42 s**. All 16 Docker-gated
  checks actually ran. No test, image configuration or containment limit was
  changed to obtain this pass.

## Effective behavior and remaining limits

See [M8 history and configuration](M8_MANIPULATION.md) for failed trials and
`physical_ball_in_bowl_handwritten_v2`. The arm's second joint uses a 30 N m
cap; finger-only gear coupling keeps jaws symmetric; staged motor motion
moves the ball using contact. Demo-only rolling friction is 0.001 and
collision checks observe rather than abort. Other scene callers retain
collision termination. No ball teleportation, attachment, rescue or runtime
retry is used. No model request or generated code is executed.

Whole-ball containment, speed, angular speed and robot separation are scored
independently. Bowl-floor impact exceeds the original 1 mm penetration
threshold on discrete steps, so observed safety is false. This limitation is
not erased by task completion. Repeated local runs establish functionality
under this configuration, not a measured general success rate, calibration,
formal collision freedom or cross-platform determinism. GUI operation,
and live model integration remain unverified here. Docker regression passed
as recorded above.

Next smallest work is to choose the next research milestone explicitly.
Connecting generated policies requires a versioned action API, common
containment and execution budgets, and compatible artifact/scoring contracts;
it is not part of this handoff. AI assistance is recorded without inferring
member attribution or human review. No commit or push was performed.
