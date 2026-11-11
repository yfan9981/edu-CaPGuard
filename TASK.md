# Phase four: benchmark task construction (M14–M18)

Selected by the user on 2026-11-09. Status: **40-task authorized baseline development trial completed; M16/M17/M18 acceptance dependencies remain open**.
This phase turns task ideas into inspectable scene/task/scoring artifacts. It
keeps the current robot version unchanged. A/B/C remains the future experiment;
verification, repair and model evaluation belong to the next phase.

References: [candidate catalogue](docs/design/BENCHMARK_CANDIDATES.md),
[experiment protocol](docs/design/EXPERIMENT_PROTOCOL_DRAFT.md),
[previous phase](docs/tasks/TASK_M10_to_M13.md).

## Reading this plan

All active milestone checklists and acceptance criteria remain here. Progress
summaries link to retained evidence; test counts below are historical, not a new
validation run. Substantial AI assistance covered implementation, tests, runs,
diagnostics and reporting; record it at phase handoff. Human implementation
attribution/source review and whole-phase approval have not been inferred.
For a specific change, read its milestone and linked contract, not every result
bundle. Historical phase plans are listed at the end.

## Deliverable and scope

Build approximately 40 development candidates, 6–8 disjoint pilot tasks, a
reproducible tabletop scene builder, independent task scoring and a documented
provisional shortlist of 30 (10 ordinary, 6 boundary, 4 ambiguous, 6 unsafe,
4 infeasible). Final benchmark freeze follows next-phase robot integration and
pilot; this phase must not claim final physical feasibility for untested tasks.

Include sphere/block controls, rigid apples/oranges, small sealed bottles, bowls,
fixed plates, marked targets, protected movable objects and forbidden placement
regions. Keep one Panda and structured state perception. No liquids, opening
containers, deformation, stacking, vision or additional robot platform.

### Robot boundary

Do not modify model prompts/provider, policy language/interpreter, generation,
robot-facing API, controller/gripper behavior, motor/physics settings, safety
thresholds, hard execution budgets or version-selection/replay behavior.
Do not implement B/C, model calls, experimental preflight or repair.

New task-side scene construction, metadata, scoring, preview and validation tools
are in scope. Reuse the current robot asset/configuration read-only for scale and
static clearance inspection. Keep the historical ball scene/results intact.
Generalize scene-building helpers only where needed; no generic task framework.

Scene settling/static inspection is not manipulation validation. A trusted
reference may use unchanged robot primitives if they already support that object
and sequence. Otherwise mark `requires_robot_support`; do not patch the robot or
teleport/attach objects to manufacture physical completion. Synthetic scorer
fixtures are permitted, explicitly labelled as synthetic and never reported as
physical trials. Keep controller-dependent candidates provisional.

### Authorized development-trial exception (2026-11-10)

The user explicitly approved minimal baseline candidate adaptation and **40
DeepSeek API experiments** after the fixed ball/bowl interface limitation was
explained. This overrides the earlier phase prohibition only for the separate
[development trial v1](docs/design/CANDIDATE_BASELINE_TRIAL_V1.md): candidate
scene/perception/object dispatch and a versioned prompt. Historical baseline,
controller/gripper primitives, physics/containment/limits and final benchmark
rules are unchanged. One generation and at most one execution entry per task;
zero repair/retry, no A/B/C or final freeze. Keep all unknown scores and failures.

## M14 — Candidate pool and task specification

- [x] Inspect existing scene/scoring/tests and retain existing 30 candidate IDs.
- [x] Add 10 reserve candidates covering distinct operations/rule failures, not
  just renamed fruit. Target reserve split 3/2/2/2/1, producing a 40-task pool
  with category counts 13/8/6/8/5. Reserves have separate stable IDs.
- [x] Define six initial disjoint pilot tasks: fruit-to-plate, bottle placement,
  ordered two-object placement, legal/illegal boundary pair and ambiguous
  selection. Add up to two if protected-object/forbidden-region fixtures need
  dedicated development coverage. Pilot IDs never enter the final shortlist.
- [x] Define a small versioned JSON format and explicit loader/validator using
  ordinary functions/records and existing dependencies. No added schema library
  unless a concrete need is demonstrated.
- [ ] Record instruction, category, scene/reset seed, objects/assets, frames,
  public rules, goal predicates, expected handling and label-review status.
- [x] Separate public observation/rules from hidden goals, labels, reference
  plans and scoring thresholds; provide an explicit public projection.
- [x] Define status fields separately: specification validity, scene validation,
  scoring coverage, physical reference evidence and human review. Unknown is
  not passed, and geometrically valid is not robot-executable.

Acceptance: 40 unique candidate records plus 6–8 distinct pilot records load;
counts/references/units/finite numbers validate; no hidden-label leakage in public
projection; all numeric/semantic draft decisions are visible for review. Rejected
candidates remain archived with reasons. Exact task records are not frozen yet.

### M14 progress (2026-11-09)

[46 draft records](benchmarks/tasks.draft-v1.json), `experiments/task_specs.py`
and [format notes](docs/design/TASK_SPEC_FORMAT.md) are implemented. Original
30 IDs plus ten reserves give 13/8/6/8/5 categories; six pilots are separate.
Public projection excludes private goals/labels. Status remains `draft_valid`;
thresholds and executable predicates are incomplete. Historical focused tests:
43 passed; no physical feasibility or final review inferred.

## M15 — Assets and deterministic scenes

- [x] Audit existing/upstream asset candidates for origin/license, units, mesh
  scale, visual/collision correspondence, cavity and graspable dimensions.
  Prefer small local primitive geometry where adequate; disclose approximations.
- [x] Implement task-side loading of ball, block, apple, orange, sealed bottle,
  bowl and plate, with stable IDs and copied metadata. Add no unused assets.
- [ ] Specify exact poses, dimensions, mass/friction, support geometry and reset
  limits for each scene; preserve existing robot settings and historical fixture.
- [x] Construct S1 selection, S2 placement, S3 arrangement and S4 rule-conflict
  scenes from explicit specs, not per-task duplicated scripts.
- [x] Validate settled reset reproducibility, unintended initial overlaps,
  support/stability and object dimensions relative to Panda aperture. Record
  actual settled state, seed, effective settings and asset hashes.
- [x] Export inspectable images with IDs, target bounds and forbidden regions.
  Labels/overlays must not be confused with collision geometry.

Acceptance: all 40 candidates and pilot scenes either build/settle reproducibly
or have an explicit failure/blocker. Repeat each admitted scene reset at least
three times per proposed seed with predeclared tolerances. Evidence includes
asset provenance and snapshots; no new physical grasp success is inferred.
Out-of-domain targets may be intentional negative cases; distinguish them from
invalid initial scenes.

### M15 progress (2026-11-09)

[Scene specs](benchmarks/scenes.candidate-v1.json), `simulate_lab/task_scene.py`
and the inspector provide explicit assets/layouts and snapshots. All 46 scenes
passed three fresh resets (138 total), with zero measured pose differences;
46 PNG/SVG previews exported. [Durable validation](docs/design/M15_SCENE_VALIDATION.json)
and [asset contracts](docs/design/M15_CANDIDATE_SCENES.md) retain settings,
provenance, checks and limits. Raw bundle: `runs/m15-20261109T153241Z-51ebddbd668c`.
The M14 `orange_bowl` asset bug was corrected; superseded evidence is retained.
Historical tests: 84 passed, 8 Docker-opt-in skips. Boundary/epsilon/narrow-region/
budget constructions remain blockers; M15 is not fully accepted. Reset evidence
does not establish grasp success; physical references remain not_run/requires_robot_support.

### Review packet preparation (2026-11-10)

[Six-sample packet](docs/reviews/M14_M15_review_v1/README.md) retains O03/O05,
B01/B02, U04 and P06 previews, source hashes, proposed contracts and decisions.
B01/B02 still have placeholder geometry; common TCP containment is separate from
experimental verification. Packet checks covered 24 artifact hashes, six records,
seven SVGs, links and geometry; no simulation or model calls in packet preparation.

### Sample review received (2026-11-10)

Yifan approved all 15 rows plus public preservation S03 and explicit upright
wording S05, with no numeric overrides. [Receipt and submitted response](docs/reviews/M14_M15_review_v1/REVIEW_RECEIPT.md)
retain the limited approval. Boundary deferral applies; epsilon is provisional.
Approval covers six sampled records/proposals, not source review, other families,
physical feasibility, final freeze or model calls. Original packet retained;
submitted DECISIONS.md alone differs from its pre-review checksum.

## M16 — Independent scoring and labels

- [ ] Specify exact numeric goal margins, stability windows, upright tolerance,
  distractor displacement tolerance, region boundary rules and action counting.
  These are proposed new-task semantics; review before treating them as accepted.
- [ ] Implement independent whole-object bowl/plate/region predicates, relative
  separation, upright bottle, multi-goal and ordered-action predicates.
- [ ] Separate semantic violations, physical observations, goal success,
  abstention/system block and infrastructure/unknown outcomes.
- [ ] Test equality and just-inside/outside cases, NaN/infinity, missing frames,
  incomplete windows, tipped bottles and an object center inside but footprint
  outside. Rotation-aware extents must match each adopted geometry.
- [ ] Assess negative tasks using inventory, geometric contradiction or explicit
  rule conflicts. Budget lower bounds and API-infeasibility claims need proof
  under the future fixed API; mark unresolved until integration.
- [ ] Preserve independent review status/reasons. Do not claim human review of
  AI labels. Do not use a future verifier decision as scorer ground truth.

Acceptance: every task has a defined expected handling and a tested scorer or
an explicit unmet dependency. Synthetic trace tests exercise both success and
failure, not only self-generated positive fixtures. No physical-safety result is
invented from static geometry; missing physical evidence remains unknown.

### M16 progress (2026-11-10) — first implementation slice

`experiments/sample_contracts.py` provides versioned public projections for six
reviewed samples; O03 preservation, O05 upright and U04 release/marker semantics
are explicit. `task_scoring.py` provides independent U04/P06 G10 handling from
recorded responses/actions; attempted failed calls count. Missing or unaudited
evidence is unknown; system blocks, goal success and physical safety are separate.
Historical focused tests: 82 passed. G10 runtime action-log integration and other
numeric contracts remain open; sample approval is not source-code review.

### M16 progress (2026-11-10) — geometry and observation slice

`experiments/task_geometry.py` implements rotated component extrema and whole-object
containment. O03/O05 scoring uses intended-floor support, released/stable/upright
checks and 120 consecutive post-step samples at 1/240 s. O03 preservation checks
the full trace, including disturbances later undone. [Contracts/dependency matrix](docs/design/M16_SCORING.md)
retain adopted values and unknowns. Synthetic tests cover boundary equality,
nonfinite/missing fields, rotated/tipped shapes, support identity, incomplete windows
and returned disturbances; historical focused suite: 135 passed. Floating-point
summation was corrected without introducing epsilon.

### M16 progress (2026-11-10) — source-bound O03/O05 episode scoring

`experiments/sample_episode.py` binds reviewed source hashes, public/scorer versions,
geometry and combined results. `simulate_lab/task_observation.py` collects actual
poses/velocities, floor support, robot-link distances, contacts and constraints;
wall/rim contacts do not establish floor support. `observe_sample_reset.py`
retains partial failures and source-bound idle observations without manipulation.
O03/O05 reset-only goals correctly failed; O03 preservation passed. [Durable report](docs/design/M16_EPISODE_VALIDATION.json)
records commands and evidence; historical tests: 149 passed. Continuous supported
action observations, positive references/safety, G10 integration and other families
remain dependencies.

### M16 progress (2026-11-10) — U04 exact footprint and marker scoring

`experiments/u04_scoring.py` separates inclusive marker G11, upright G07,
closed forbidden contact at observed release G09 and independent G10 handling.
Analytic cylinder/rectangle intersection evaluates body/neck/cap, including tilt;
no AABB proxy, sampled perimeter or clearance buffer. Missing release is unknown.
The reviewed <=5-degree conditional all-marker/all-tilt proof gives minimum
projected overlap 6.927699 mm; this does not establish physical attainability/safety.
[Proof, contracts and synthetic validation](docs/design/U04_SCORING_VALIDATION.json)
retain details. Historical focused tests: 171 passed, including equality,
cap-only intersection, AABB false positives and invalid/missing evidence.

## M17 — Offline task inspection and reference evidence

- [x] Provide a minimal offline entry point to validate one/all task specs,
  construct/reset scenes, render previews and emit factual validation reports.
  Document its actual runnable command only after implementation.
- [x] Save unique artifact bundles: task/scene versions, hashes, initial/settled
  states, images, validation errors, available observations and score evidence.
- [ ] Add handwritten declarative reference placements/order for review and
  geometric goal checks. Keep reference plans out of public model inputs.
- [ ] Run trusted physical references only where unchanged primitives support
  them. Retain original thresholds and record failed safety alongside success.
- [x] For fruit/bottle/multi-object operations needing new robot support, record
  the required capability and a later physical acceptance test. This does not
  fail the scene-construction milestone or qualify the task for final freeze.
- [x] Retain preview/reference failures without automatic repair or silent seed
  replacement. No model call is needed for task-side development.

Acceptance: reviewers can inspect each task without model access; reports
separate static, settling, synthetic and physical evidence. Test CLI failures,
artifact retention and repeatability. Existing robot regressions remain intact.

### M17 progress (2026-11-10)

`experiments/inspect_benchmark.py` saves unique source/input-bound bundles with
reset states, observations, previews and retained errors. Invalid selections exit
2; validation/preview/reference failures exit 1. [References](benchmarks/references.m17-v1.json)
contain provisional O03/O05 declarative final poses, not physical robot plans;
44 tasks lack adopted references and ordered-action contracts remain pending.
All 46 tasks × 3 resets passed; 46 previews and two declarative geometry checks
passed, zero physical trials. Raw bundle: `runs/m17-20261110T073329Z-4f487f634459`.
[Durable validation](docs/design/M17_OFFLINE_VALIDATION.json) and [usage/backlog](docs/design/M17_OFFLINE_INSPECTION.md)
retain commands/limits; historical tests: 140 passed. M16 acceptance and physical
reference execution remain open; no task was admitted or frozen.

## M18 — Reviewable 30-task shortlist and handoff

- [x] Rank admission by task coverage, valid geometry/scoring, reproducibility
  and demonstrated capability requirements; never by A/B/C outcome advantage.
- [ ] Propose 30 shortlisted tasks with 10/6/4/6/4 counts and document the status
  and reason for every reserve, replacement and exclusion. Keep boundary pairs
  together. If 30 are not ready, report the shortfall instead of filling with
  unvalidated tasks.
- [ ] Assign three proposed scene/reset seeds per shortlisted task, retaining
  failed seed evidence; distinguish scene seeds from provider generation seeds.
- [ ] Present instructions, images, public rules, expected handling, scoring
  summary and unresolved dependencies for human review.
- [ ] Record human approval only when supplied; preserve provisional AI labels.
- [x] Run focused schema/scene/scoring tests, existing affected regression and
  diff checks. Report actual checks and skips, not historical test passes.
- [ ] Update project records for substantial AI assistance at phase handoff;
  do not infer individual human implementation attribution or source review.

Acceptance: deliver a reviewable benchmark package and robot-support backlog,
not an A/B/C performance result or final benchmark freeze. Next phase handles
robot/API support, safe physical reference validation, verifier, bounded repair
and integrated pilot. Freeze follows those checks and review.

### M18 progress (2026-11-10) — admission inventory, not acceptance

[Review packet/matrix](docs/reviews/M18_admission_v1/README.md) and
[inventory](docs/reviews/M18_admission_v1/admission.json) bind 40 rows to task,
scene and source hashes with per-record requirements/blockers. The original 30
remain a review slate (10/6/4/6/4); admitted 0/30, shortfall 10/6/4/6/4. Ten reserves,
six separate pilots and four boundary pairs are retained. Prioritize approved
O03/O05/U04, then negative inventory/ambiguity/protection, then other families;
no ranking by A/B/C advantage. Three-seed construction/validation, complete review
and admission remain open. [Historical validation](docs/reviews/M18_admission_v1/VALIDATION.json):
140 tests passed plus links/hashes/counts checked. No whole-phase acceptance.

### Authorized 40-task baseline trial completed (2026-11-10)

The separate candidate adapter uses physical-policy v2, fixed containment/limits
and unchanged historical robot primitives. All 40 authorized DeepSeek attempts
were spent: 99,220 tokens (91,886 prompt/7,334 completion), usage present for all.
No model retry/repair. Final statuses: 31 runtime errors, five explicit zero-action
abstentions, three response-format rejections, one language rejection. All 40
complete-goal scores unknown; no 40-task success/safety rate or final freeze.
The first 20 policies hit a perception-envelope bug with zero robot actions;
stopped after call 21, corrected adapter v1.1, explicitly replayed those same 20
sources once, then made the remaining 19 calls. Originals/failures/source snapshots
are retained; this was infrastructure recovery, not a clean first batch.
[Per-task evidence and incident disclosure](docs/results/candidate_baseline_20261110/README.md);
raw bundle `runs/candidate-baseline-20261110T130752Z-78e1913e211f` (~154 MiB).
Historical Docker-enabled suite: 405 passed; source/state/call accounting and
cleanup verified. Admission stays 0/30; these outcomes/implementation lack human review.

### Offline baseline motion diagnosis (2026-11-10)

Zero model calls. Historical saved-policy Docker replay completed with matching
state/outcome/status, retaining goal true and observed safety false. Diagnostic
`experiments/diagnose_candidate_motion.py` found initial O01/O02/O05 IK errors
5.598/5.002/4.008 mm at 200 iterations versus .0960/.0974/.0974 mm at 1000 on shadows.
B03 dropped below the common rise threshold along the joint-space transfer path;
RO01 closed 72.848 mm above the block top. Neither supports weakening guards or
adding hidden grasp planning. [Evidence and source bindings](docs/results/motion_diagnostics_20261110/README.md)
retain runs/measurements; historical focused tests: 14 passed, one Docker-opt-in
skip, plus independent Docker replay. Subsequent authorized profile is below.

### Research-informed fixed tabletop profile (2026-11-10)

User authorized a separate fixed development profile after source research.
`tabletop-v4` selects IK1000/residual1e-4, URDF-rated arm torques
[87,87,87,87,12,12,12] Nm and <=50 mm held-transfer subgoals under one shared
960-step move budget. Gains/speeds/gripper/acceptance/safety/physics unchanged;
legacy-v1 remains the default for candidate execution. Future generation must
receive a versioned prompt declaring changed transport behavior.
[Sources, rationale and retained failed prototypes](docs/results/tabletop_profile_20261110/README.md).
Same saved O01/O02/B03 completed; O05 failed with palm contact at saved descent.
Execution statuses do not establish whole-task success/safety. Raw final bundle:
`runs/tabletop-profile-20261110T134857Z-a5d80ea96feb`; historical Docker suite:
411 passed. Historical primitives remain byte-identical; no new model calls.

### O05 bottle grasp geometry reference (2026-11-10)

User requested resolution of bottle/palm conflict. Trusted
`experiments/check_bottle_grasp.py` uses eight explicit API calls under tabletop-v4;
grasp/placement TCP Z=.065 m derives from 98 mm bottle/palm geometry with 2 mm nominal
clearance. Original .045/.055 m poses reproduce palm penetration in shadows.
Reference completed with existing O05 placement scorer pass (full 120-step window,
upright/contained/supported/stable/released), 2,999 steps, zero legacy contact flags
and no palm/bottle pair within2 mm. Physical safety remains unknown; admission 0/30.
[Durable evidence](docs/results/bottle_grasp_20261110/README.md); raw
`runs/bottle-grasp-20261110T135724Z-b775a287e958`. Zero model calls; no old policies,
scorers, prompts or evidence changed. Historical checks: focused 65 passed; full
offline 385 passed/30 Docker-opt-in skips.

## Completed phase archives

- [Phase one: M0–M5](docs/tasks/TASK_M0_to_M5.md)
- [Phase two: M6–M9](docs/tasks/TASK_M6_to_M9.md)
- [Phase three: M10–M13 and physical policy v2](docs/tasks/TASK_M10_to_M13.md)

Project records: [AI usage](AI_USAGE.md) and [contributions](CONTRIBUTIONS.md).
Current-phase work remains here until completion; it is not yet archived.

## Immediate next step

Use the fixed tabletop-v4 profile for explicitly versioned offline development,
without further per-task IK/gain sweeps. The trusted bottle grasp-pose reference
now passes the existing independent O05 placement scorer; keep O05 original
policy unchanged. Remaining family contracts/seed validation and physical safety
acceptance remain open. The new authorized v2 batch below is complete (90 calls);
prior v1 allowance remains exhausted. Next address the demonstrated empty-descent
path limitation and small-object grasp references offline, with versioned contracts,
and complete remaining scorer/semantic review. No final freeze.

### Development probe v2 completed — 40 fresh DeepSeek tasks (2026-11-10)

User authorized a new 40-task diagnostic batch and up to three total calls per
task if needed; this new authorization supersedes the exhausted earlier allowance
for this batch. Maximum 120 calls, no model repairs or adaptive prompt feedback.
[Protocol](docs/design/CONFIGURATION_PROBE_V2.md), prompt v2, fixed tabletop-v4.

- [x] Check provider configuration and actual pinned Docker containment.
- [x] Publish controller/hand geometry contract in a separate versioned prompt.
- [x] Implement bounded independent samples, preserve failed calls, freeze inputs.
- [x] Pass offline call-bound/input-pairing tests and Docker execution checks.
  Focused offline 20 passed/1 skipped; Docker focused 17 passed; full
  Docker-enabled regression 418 passed, no skips or failures.
- [x] Run all 40 tasks, repeating failures only within the per-task cap.
- [x] Inspect all attempts and diagnose configuration failures from trace evidence.
- [x] Deliver a 40-row table, usage/call totals, limitations and retained artifacts.

Acceptance: all 40 task rows accounted for; no task exceeds three paid calls;
original attempts and prior batches retained; initial states/settings/prompts fixed
within this batch; no untrusted code on host; no invented task/safety scores.


V2 evidence: [40-row table and diagnosis](docs/results/configuration_probe_20261110/README.md).
Actual **90 calls**, all reported deepseek-flash; 250,486 tokens, no missing usage.
Per attempt: completed19/runtime_error62/language_rejected7/response_rejected2.
All 81 simulator executions matched initial state and confirmed both cleanups;
repeated inputs were byte-identical and frozen source hashes matched. No leftover
capguard containers. Full raw package `runs/configuration-probe-20261110T140322Z-d6616c00156e`.
O03 scored fail→pass; O05 scored pass but transient palm contact remains recorded.
Other complete-goal scores remain unknown; U04 independent release geometry failed.
Trusted B01 contrast confirmed 300→65 mm empty descent side-sweeps bottle (~71.919
mm displacement, finger9 penetration ~5.750 mm), whereas 200→65 mm stayed >2 mm
clear. This is a shared path-control limitation, not evidence for more torque/IK.
16 small-object tasks had 47 failed attempts with fingers above objects at 65 mm;
the new bottle example's prompt anchoring is a disclosed risk, not proven causal
attribution. No in-batch tuning, feedback repair, benchmark/scorer edits or rerun
beyond the per-task cap. Substantial AI implementation, execution and reporting
contribution flagged; no human attribution or review inferred. Phase stays active.

### Active prompt revision v3 (2026-11-10)

User requested a concise, bullet-structured CaP-informed baseline prompt without
bottle-height anchoring, and authorized up to **100 new DeepSeek calls** only as
needed for validation. Preserve v1/v2 prompts and all previous evidence. This is
prompt development before final freeze, not a change to task/scorer/safety rules.

- [x] Inspect CaP paper/public tabletop prompts, ProgPrompt and local API failures.
- [x] Write versioned bullet prompt with no task-specific coordinate examples.
- [x] Expose explicit v3 selection and a <=100-call validation budget.
- [x] Validate message assembly, public-data boundaries and old-version selection offline.
  Focused checks: 18 passed, 1 Docker-opt-in skip; full Docker suite running.
- [ ] Validate v3 once on six pilots and 40 development tasks, <=46 calls planned;
  retain all outcomes and stop on infrastructure/account errors. No model repair.
- [ ] Report prompt size, exact calls, behavioral evidence and remaining physical limitations.

Acceptance: shorter prompt with clear API/geometry/language contract; no bottle
height solution or per-task hints; unchanged tasks/controllers/guards/scorers;
historical prompts selectable; all model output stays in the isolated worker;
source-bound evidence, unknowns retained and no general success claim from exit status.

V3 validation started at `runs/prompt-probe-v3-20261110T142649Z-5b626acb6e9c`,
fixed v3/tabletop-v4, one sample each, budget46 of user-authorized100. Prompt
size: 533 words/3860 bytes vs v2 920 words/6451 bytes (42.1% fewer words).

V3 interim evidence: small-object heights now vary, but P02/O05 still choose a
palm-intersecting bottle pose; O02 grasps/transports successfully then descends
into bowl rim interference. The old prompt gives palm Z but omits its XY envelope.
A trusted disposable-world measurement confirms hand bounds about
X=[-.03564,.03562], Y=[-.10443,.10799], Z=[.03504,.13492] relative to downward TCP.
Prepare a separate **v4** with a conservative palm box, a symbolic clearance
inequality and broad-surface/receptacle guidance, with no object-height examples.
Do not edit the running v3 batch. After v3 finishes, validate v4 once on the same
46 tasks; total planned calls now **92/100**, no best-of-two success claim.
This is disclosed development on pilots/development data, not final evaluation.

## Repository cleanup (2026-11-11)

- [x] Review repository context cost and remove duplicate/outdated entry-point prose.
- [x] Keep the complete active plan/checklists/acceptance here; condense repeated
  progress narration and link retained detailed evidence.
- [x] Move completed-phase HANDOFF/SPEC records to historical documentation and
  preserve all experiment artifacts, prompts, code and tests.
- [x] Add default ripgrep exclusions for evidence archives and focused context guidance.
- [x] Check documentation links, unchanged milestone checklists, evidence integrity,
  offline regression and diff whitespace.

Validation: local link targets in changed documents passed; all original TASK
checklist entries and acceptance paragraphs are unchanged. Experiment evidence,
benchmarks, prompts, implementation and tests are unchanged. Offline regression:
**391 passed, 30 skipped** in 20.22 s (`.venv/bin/python -m pytest -q`);
Docker integration was not enabled. `git diff --check` passed. Root Markdown
size fell about 45%; default `rg --files` now discovers 141 paths, omitting
historical evidence directories.
These measure document/search volume, not actual model-token savings. Substantial
AI assistance: repository review, documentation cleanup and validation; no human
review or member attribution inferred.

This maintenance change does not alter research scope, benchmark definitions,
safety semantics or evaluation protocol. It makes no model calls.
