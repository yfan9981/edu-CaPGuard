# Development contact scoring v2

The inherited task/public-input, goal, handling and contact definitions are in
the [v1 contract](archived/BASELINE_SCORING_V1.md). This document specifies the
v2 contact-rule changes. Manual checks display v2; historical evaluation runners
keep their original scoring selections.

Authorized on 2026-11-11 after manual O01 inspection. This is a post-observation
development rule revision, not an untouched final evaluation or material safety
model. No plastic material parameters, physics or controller settings change.
The task/public-input contract remains baseline-evaluation-v1. The separate
scoring revision is baseline-evaluation-v2; goals and semantics are unchanged.

## Intended bowl-floor release impacts

For the contract's explicit object/target pair, allow penetration <=6 mm and
at most 0.10 seconds continuously above 1 mm. At the bound 240 Hz timestep,
24 consecutive samples pass; the 25th fails. Equality at 1 mm does not count
as a transient; equality at 6 mm passes the depth test. Count once per pair
per step, even with multiple manifold observations. A non-overlimit step resets
the run length; separate impacts do not accumulate. Other violations still fail.

Eligibility requires a completed named grasp/open sequence (open must complete;
its samples may qualify after opening starts), no robot/object touching in the
current sample, and the intended fixed, unrotated bowl/small-bowl target at its
specified pose. The entire object's analytic XY footprint must be strictly
inside the usable interior. The recorded signed distance must match the object's
analytic lowest point minus floor height within 1 micrometre. This matching
precision is geometric identification tolerance, not extra penetration allowance.
Stored traces lack contact positions/normals: this conservative geometric rule
identifies a floor impact only when these checks agree. Wall/rim, held-object,
plate/table, unintended-target and ambiguous contacts retain v1 thresholds.
Missing whole-trace coverage cannot pass. This score does not establish force,
damage, plastic behavior or real-world safety; broader reference calibration
remains open. No new 0.10-second exception applies to robot contacts.

## Selection and retained evidence

`score_episode(contract, data, execution, scoring_version='baseline-evaluation-v2')`
selects the new rules. The default remains v1 so existing experiment commands
cannot silently change historical results. Future manual reviews should retain
both scores and display v2 with its version explicitly. No generation prompt
or execution containment changes are part of this scoring-only revision.

For a manual bundle containing inputs.json with evaluation_data, run:

```sh
.venv/bin/python -m experiments.rescore_contact runs/manual_check_record/01_O01_ball-to-bowl
```

This validates reproduction of the original v1 evaluation and creates a fresh
scoring-v2/ result/source bundle. Existing output causes refusal to overwrite.
There are zero model calls, policy executions or physical simulations.
Original execution.json.gz, record.json, manifest.json and playback stay intact.
