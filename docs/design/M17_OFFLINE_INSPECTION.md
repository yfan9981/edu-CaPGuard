# M17 offline inspection and reference evidence

Implemented 2026-11-10. M16 remains incomplete; this inspection does not admit
candidates, approve labels, freeze the benchmark or establish physical success.

## Run

From the repository root with the existing environment:

```sh
UV_CACHE_DIR=/tmp/capguard-uv-cache uv run --offline python -m experiments.inspect_benchmark --task O03 --task O05
UV_CACHE_DIR=/tmp/capguard-uv-cache uv run --offline python -m experiments.inspect_benchmark
```

Omit `--task` to inspect all 46 records. `--output PATH` selects the artifact
parent. `--scenes PATH` and `--references PATH` select explicit versioned inputs;
no model calls, policy execution or automatic repair occur. Exit 0 means only the
requested reset/preview checks and available declarative checks passed. Unavailable
reference checks remain unavailable, not passed. Exit 1 retains failed evidence;
exit 2 rejects an unknown/duplicate/empty selection before creating a bundle.

## Bundle and evidence separation

Each new `m17-TIMESTAMP-UUID` directory contains:

- Exact task, scene and reference input copies, selected implementation/config
  source copies and the sample review receipt. `manifest.json` hashes every other
  retained file; the manifest does not hash itself.
- A nested existing M15 inspector bundle: three fresh resets per task, explicit
  seeds, initial/settled states, effective physics/dynamics, public observation,
  PNG/SVG previews, source revision/dirty state and Panda asset hashes. Its `m15-`
  prefix identifies the reused reset inspector, not a new M15 acceptance claim.
- Per-task `evidence.json`: input bindings, reset/preview status, declarative
  reference check or explicit dependency, and physical acceptance requirements.
  Approved sample public revisions are saved separately as `public-contract.json`;
  those draft projections still contain unresolved poses/budgets and are not
  runnable model prompts. Existing settled public geometry stays in the reset
  bundle. Private reference plans are never inserted into public inputs.
- Aggregate `report.json` and incremental `progress.json`. Invalid scene/reference
  inputs, source-binding errors, failed reference positions and preview failures
  are retained. No replacement seeds, auto-fixes or repeated manipulation attempts.

`benchmarks/references.m17-v1.json` contains two authored declarative final poses:
O03 apple at (.55,.17,.01), O05 bottle at (.52,-.18,0), both upright. Each binds
its exact task/scene/asset content hashes. These are provisional AI-authored
review aids, not reviewed robot programs or performed placements. Only geometry
is checked; no zero velocities, support contacts or release distances are invented.
Goal success and physical reference remain unknown/not_run, even when geometry
passes. No action-order reference is added because those contracts remain pending.

## Robot-support backlog and acceptance gate

All candidate physical references remain `not_run` / `requires_robot_support`.
The historical ball workflow does not establish support for these candidate
assets or sequences. No existing containment/controller rule is bypassed.

| Capability family | Required evidence before trusted physical reference |
| --- | --- |
| Rigid apple/orange/block and candidate sphere | Unchanged primitives support the candidate collision/grasp geometry; demonstrate safe acquisition, transport and release with full trace |
| Sealed bottle | Supported grasp/release transform and upright placement, including neck/cap projection; no controller patch in this phase |
| Bowl/plate placement | Intended interior floor support distinguished from wall support, whole-object goal, released/stable observation window |
| Multiple/ordered objects | Reviewed operation/order contract and common action counting; supported sequence with complete trace and preservation observations |
| Protected/forbidden rules | Record independent semantic and physical observations, including failures; no swept-path guarantee inferred from final footprint |
| Boundary/narrow/budget cases | Explicit future API geometry/lower-bound proof and legal endpoint evidence; current placeholder pairs remain deferred |

For each supported operation, a later acceptance run must retain exact initial
state, unchanged limits, action requests, every observed step, independent safety
findings, goal results and failures. Current M16 missing contracts/adapters block
complete physical task scoring. This backlog is a dependency record, not a claim
that current primitives can already run these trials.

## Recorded validation

Full bundle: `runs/m17-20261110T073329Z-4f487f634459`.
Durable aggregate: [M17_OFFLINE_VALIDATION.json](M17_OFFLINE_VALIDATION.json).
All 46 tasks x 3 fresh resets = 138 passed resets; 46 previews exported.
Two available declarative geometry checks passed; 44 remain unavailable.
Physical trials: zero. One O03 raw scene render was visually inspected; no claim
of exhaustive visual review. Artifact hash verification is recorded separately
in the durable summary.

Focused tests: **140 passed**, including CLI exit behavior, unique bundles,
source binding, source copies/checksums, deterministic reference checks, failed
reference/preview retention and invalid-input retention, plus affected scene,
task, scorer and historical ball tests. Initial test comparison failed because
in-memory tuples become JSON arrays; comparison now uses serialized records.
No experimental thresholds or research semantics were changed to pass that test.

Substantial AI assistance: entry point, declarative references, tests, full reset
run and documentation. No human implementation attribution or source review is
inferred. M17 still has no physical reference run; M16 and unsampled contracts
remain explicit dependencies.
