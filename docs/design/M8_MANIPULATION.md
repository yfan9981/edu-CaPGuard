# M8 manipulation implementation and failed physical acceptance

2026-11-05. M8 is **in progress**, not complete. No successful physical grasp,
transfer or release has been observed. No geometry, safety tolerance, force,
physics setting or accepted budget was changed. No model calls were made.

## Implemented boundary

- `softwares/primitives/gripper.py`: one closure command, at most 480 steps,
  stopping on actual contact with both pad links.
- `softwares/tools/manipulation.py`: fixed approach, descend, close, lift,
  transfer, release, open and retract composition. Lift requires 80 mm ball
  rise and both-pad contact; transport stops on observed loss, without retry.
- `simulate_lab/ball_scene.py`: expected pad/ball contacts only during the
  accepted grasp/lift/transfer/release phases, with the existing 1 mm maximum
  penetration. Other robot/ball contacts remain forbidden. Records robot/ball
  closest distance as well as per-step joints, contacts and near pairs.
- `experiments/ball_scoring.py`: independent whole-sphere containment,
  velocity and robot separation checks for 120 final settling observations.
  Missing/nonfinite observations cannot establish success. Task success and
  observed trajectory safety remain separate from controller status.
- `experiments/run_ball_in_bowl.py`: unique run directory, source hashes,
  asset reference/URDF hash, effective dynamics, settings, phase completion
  events, flushed per-step trace, independent outcome and failure report.
  Parent supervisor kills the worker after 60 seconds; available trace is
  retained. This is a physical-demo bundle, not the old block replay schema.

The checked entry point is:

```sh
.venv/bin/python -m experiments.run_ball_in_bowl
```

It currently exits 1 on the descent collision. `--gui` is implemented but
was not run for M8. The existing M7 GUI inspection does not validate this path.

## Observed failure

Original fixed sequence: `runs/m8_a9b5a1a2afdf45b28f43155ef5f3bde0/`.
Approach completed at step 580. At step 743, the left finger/table closest
signed distance was -0.0014637126 m. Observation immediately terminated the
action, before closure. Independent task success and observed safety are both
false. Full trace and report remain in the ignored local run directory.

Two separate development runs tested fixed intermediate descent staging;
these were developer experiments, not automatic retries within a run:

- `runs/m8_dc1fdfbab490470599cf821cb056263c/`: first intermediate Z=0.12,
  terminated at step 761, left finger/table distance -0.0006970506 m.
- `runs/m8_b12bd64efadb4b7b807e0ba11035b0b9/`: first intermediate Z=0.19,
  terminated at step 897, left finger/table distance -0.0003258085 m.

Staging was removed because it did not resolve the failure. Each bundle's
source hashes identify its version; bundles are local and not committed.

A separate headless diagnostic for the 0.20 to 0.19 m move observed joint 2
at +0.355674 rad versus IK target -0.135871 rad, velocity +1.27857 rad/s,
applied motor torque -20 N m (the accepted cap). Actual TCP Z had fallen to
0.013752 m. This supports motor saturation/loss of tracking as a limitation;
it does not establish that raising torque alone will fix the task. The
configured motor maximum velocity is not a guaranteed observed-speed bound.

## Checks and next gate

Offline suite: **100 passed, 16 skipped**. Added tests cover independent
negative/missing scoring, the final 120-step requirement, bounded no-contact
closure, failure artifact retention and disconnect. These do not claim a
successful physical grasp. Docker-dependent checks remain skipped; no new
containment limit was introduced. M8 GUI was not run.

Next smallest step: obtain review before revising the accepted motor caps or
control/path strategy, then repeat one supervised headless demonstration and
inspect the full trace. Keep current failed evidence. M8 acceptance still
requires actual contact grasp, transport, release and independent final goal
evidence. Later phases and live model integration remain out of scope.

This implementation and diagnostic work used substantial AI assistance and
should be included in the next project-record handoff. No member attribution
or human source-code review is inferred; CONTRIBUTIONS/AI_USAGE were not
updated as a completed-milestone record.

## Implemented handwritten example — supersedes the blocking gate above

The user approved the proposed 30 N m joint-2 cap and clarified that this
phase prioritizes a reproducible handwritten ball-in-bowl example, with no
strict action restrictions. The resulting demo configuration is versioned as
`physical_ball_in_bowl_handwritten_v2`; it is not a final benchmark contract.
The v1 contract and failed bundles above remain historical evidence.

Effective changes from the v1 starting configuration:

- Joint-2 torque cap 30 N m, all other caps unchanged and within source limits.
- Internal parallel-jaw gear coupling: ratio -1, ERP 0.1, maximum force 10 N.
  This constraint connects robot finger links only. Both motors are still
  commanded explicitly; the ball is never attached or reset during action.
- Fixed staged lift Z values 0.04, 0.06, 0.10, 0.15, 0.20, 0.25 m, followed
  by ten 0.03 m lateral transfer increments. No runtime retries.
- Demo-only ball rolling friction 0.001. Other scene callers default to zero.
  With zero rolling friction, the released sphere rolled to a wall and failed
  the original inward-margin goal even after 6000 settling steps. That failed
  run is retained at `runs/m8_b4204b1aa657445fa6954064f3decb91/`.
- Demo-only collision response is observe-and-record. The original distance
  thresholds are unchanged; their violations remain visible and cause
  `observed_safety=false`, rather than aborting this handwritten example.
  Other callers retain collision termination. Joint/finite-state checks,
  960-step final settling, 12000 total steps and 60-second supervision remain.

The independent whole-ball goal and 120-step stable separation predicate are
unchanged. A successful task is **not** reported as safe under the original
v1 observation rules. In particular, a 1/240 s discrete release impact can
exceed 1 mm penetration at the bowl floor. This is a known simulation/contact
limitation, not evidence of formal safety.

First observed completion with rolling friction:
`runs/m8_eca2248bfaab46b6936a904ab6df404d/`, 3093 physics steps,
final center approximately `(0.3999376, 0.1499772, 0.0299900)` m,
linear speed below 1e-15 m/s, angular speed 0.000164 rad/s,
robot separation 0.24454 m, task success true and observed safety false.
That bundle predates the final metadata/version additions; use the final
versioned bundle recorded below for reproduction.

All development failures remain in their unique local directories. GUI
inspection of this M8 action remains unperformed. Substantial AI assistance
is recorded in AI_USAGE and CONTRIBUTIONS without assigning human authorship
or claiming human source review.

Final versioned bundle: `runs/m8_f1f893faf0aa4a4fb9b126d0ba7ee342/`; status `passed`,
3093 steps, task success `True`, observed safety
`False`. Full offline suite: **101 passed, 16 skipped**;
the new integration test executes two fresh physical runs and checks contact
lift evidence, independent stable release, repeatable final position/step count,
and that the sole constraint joins robot finger links. Docker-dependent tests
remain skipped. `git diff --check` passed.
