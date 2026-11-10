# Offline baseline motion diagnosis — 2026-11-10

**The historical control still succeeds. Candidate failures are not a clean
measurement of baseline task ability.** Three representative descent failures
are explained by single-call IK convergence; the transfer-rise example is a
real path-height drop, not a missing initial lift; one failed grasp is a policy
that never descended. No model/API request was made and no production controller,
scene, safety margin or policy was modified in this diagnostic work.

Evidence: [historical control](historical-control.json),
[reproductions and reconstructed traces](motion-report.json),
[implementation hashes](sources.json). Original failed trials remain untouched.

## 1. Historical control — no reproduced regression

Replayed the saved successful policy from
`runs/20261109T055758Z-0e39cec4e5ca4a80a6090ccaf649f2b3`, using the existing
contained physical-policy replay path. New run:
`runs/20261110T133145Z-06c85689f55b4e4e9c2123a70395dcbe`.

Status completed; final state, outcome and status match the saved run (state
comparison tolerance 1e-6). Independent task success is true; observed contact
safety remains **false**, exactly as historically recorded. Generation invocations
are zero. This establishes the old task's behavior, not general collision freedom
or support for the candidate assets. The baseline robot is not uniformly broken.

## 2. O01/O02/O05 — single-call IK convergence, not proven unreachability

For each task, rebuilt its unchanged candidate scene, settled it, and reproduced
only the first trusted numeric approach waypoint from the retained call log.
At the identical resulting joint seed, repeated the IK/FK analysis in separate
shadow clients. No IK test reset live joints or applied its result to the task
scene; snapshots and joint positions before/after are checked equal.

| Task | Saved descent TCP (m) | Position error, 200 iterations | Position error, 1000 iterations |
| --- | --- | --- | --- |
| O01 | approximately (.300,-.180,.020) | 5.598 mm | .0960 mm |
| O02 | approximately (.300,-.180,.018) | 5.002 mm | .0974 mm |
| O05 | approximately (.320,-.180,.045) | 4.008 mm | .0974 mm |

The 200-iteration errors exactly reproduce the original errors. All 1000-iteration
solutions satisfy the **unchanged** source joint limits, <=2 mm position error
and <=.035 rad orientation error. The 2000-iteration check provides no further
improvement in these cases because the existing residual stopping condition is
already reached. No multi-seed search/retry, threshold relaxation or live descent
is introduced. This is kinematic evidence; it does not prove collision-free motor
convergence or successful grasp. COM-to-TCP offsets may still need validation
once an actual grasp is attempted; they did not cause these initial FK rejections.

## 3. B03 — lift succeeded, joint-space transfer dipped

Reconstructed the saved TCP from joint traces in a separate client and computed
object COM from asset-origin pose plus the rotated documented COM offset.
No policy was re-executed for this analysis.

| Saved moment | TCP Z | Object COM Z | Required object COM Z |
| --- | --- | --- | --- |
| Lift completion, step 1258 | .199915 m | .198372 m | .097990 m |
| Transfer failure, step 1686 | .098609 m | .097217 m | .097990 m |

The requested TCP endpoints were approximately (.320,-.180,.200) and
(.520,-.180,.200). The motor primitive commands a final **joint configuration**;
it does not constrain the TCP's intermediate Cartesian path. TCP height dipped
by about 101 mm during the nominally horizontal move, so the existing rise guard
correctly tripped. This example is not evidence that the lift phase was wrongly
classified or that the 80 mm check should be disabled. The final error alone also
is not proof of pad slippage: the TCP itself descended. Other transfer failures
must be checked individually before generalizing this reconstruction to them.

## 4. RO01 — real missing descent in the generated policy

The saved source commands TCP Z=.120 m, immediately calls `close_gripper`, then
tries to lift. It never descends toward the block's approximately .018 m COM.
A shadow reconstruction of the final joint state places the lowest finger
collision extent **72.848 mm above the block's top**. Both fingers close near
zero without acquiring the block; the 480-step two-pad failure is expected.
Do not make `close_gripper` silently approach or teleport to rescue this policy.
This case is a genuine policy/primitive-contract failure distinct from the IK
convergence issue. The original generated source is retained unedited.

## Reviewable next changes — not yet applied

1. **Small IK-only version first:** introduce an explicit controller profile with
   one IK call capped at 1000 iterations rather than 200, retaining residual
   threshold, FK acceptance, joint/force/speed limits, worker isolation, action/
   physics/wall budgets. Historical replay must retain its 200-iteration profile.
   Reuse the same O01/O02/O05 policies offline from fresh identical states and
   retain every failure; no new model call or adaptive solver retry. A kinematic
   pass alone must not be reported as physical completion.
2. **Transport diagnostic using existing primitives:** write a clearly labelled
   trusted reference with explicit intermediate Cartesian waypoints (as in the
   historical handwritten example), retaining common total/action budgets and
   contact/rise guards. This is a new handwritten diagnostic source, not repair
   of a saved model policy. Check TCP/COM path height and actual pad contact.
   If a Cartesian-interpolating `move_tcp` is later desired, that is a separate
   public API/controller revision requiring review; no hidden interpolation here.
3. Leave missing-descent and malformed/unsupported model programs as original
   failures. Do not tune prompts on these trials while calling them untouched
   final evaluation. Do not rerun all 40 or spend more model calls at this stage.

Production controller changes need confirmation: the authorized candidate batch
explicitly retained unchanged primitives/controller, and repository AGENTS.md
requires asking before research/protocol changes. This packet makes the proposed
change concrete; it does not apply it or presume approval.

## Validation and limits

`UV_CACHE_DIR=/tmp/capguard-uv-cache uv run --offline python -m pytest -q
 tests/test_motion_diagnostics.py tests/test_candidate_baseline.py
 tests/test_panda_support.py`: **14 passed, 1 skipped** (Docker opt-in unset).
The historical control itself was run in Docker separately and matched all three
comparisons. The diagnostic command was actually run:
`UV_CACHE_DIR=/tmp/capguard-uv-cache uv run --offline python -m
experiments.diagnose_candidate_motion`. It writes a fresh directory and does not
call a provider. Local original traces are required; tests explicitly skip the
trace-dependent integrations if those raw artifacts are absent.

Current complete diagnostic bundle:
`runs/motion-diagnostic-20261110T133438Z-d27bbb06ac1c`.
The earlier three-descent/B03-only diagnostic remains separately retained at
`runs/motion-diagnostic-20261110T133237Z-2e7ef99af371`.
Source hashes confirm the Panda, waypoint and gripper files match the 40-task
batch exactly. No production patch is necessary to reproduce these findings.
M16/M17/M18 admission gates remain open and no new task feasibility label or
benchmark performance result is established. Substantial AI assistance: diagnostic
code, shadow analysis, replay, tests and proposals; no human source review inferred.
