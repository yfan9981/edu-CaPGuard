# Contributions

- Yifan Fan: leads project design, as confirmed by the user on 2026-11-04.
- AI assistance, including the M0–M5 offline baseline implementation, is
  recorded in [AI_USAGE.md](AI_USAGE.md). No other member attribution or
  completed human code review is asserted here.

## Phase-one handoff (2026-11-05)

- Completed project deliverable: the M0–M5 offline baseline, including the
  simplified scene/action API, isolated single-turn execution, provider fake
  and transport implementation, independent scoring, artifacts, replay and
  offline/containment tests. See [the archived plan](docs/tasks/TASK_M0_to_M5.md)
  and [handoff evidence](docs/design/M4_M5_HANDOFF.md).
- Substantial Codex implementation, testing and documentation assistance is
  detailed in [AI_USAGE.md](AI_USAGE.md). This deliverable summary does not
  assign individual implementation credit to a human member.
- Live API and GUI verification remain outstanding. The existing action uses
  relocation followed by dynamics; physical arm/gripper manipulation is the
  next phase, currently drafted for review in [the archived M6–M9 plan](docs/tasks/TASK_M6_to_M9.md).
- Yifan Fan's confirmed design-lead attribution remains unchanged. Additional
  member contributions and completed human review require confirmation before
  recording; neither is inferred from project membership or phase completion.

## M6 design and asset handoff (2026-11-05)

- Completed deliverable: audited native Panda asset selection, inspectable
  static scene evidence, focused geometry checks and a user-accepted physical
  starting contract. See [M6 review](docs/design/M6_SCENE_REVIEW.md).
- Substantial AI audit, diagnostic implementation, testing and documentation
  assistance is recorded in AI_USAGE.md. Existing member attribution remains
  unchanged. User design approval does not assert human source-code review.
- Loaded robot control and physical grasp/transfer/release remain M7/M8 work.

## M7 control deliverable (2026-11-05)

- Completed headless trusted Panda initialization, repeat-reset checks,
  bounded empty-space gripper/waypoint control and inspectable failure records;
  see [M7 handoff](docs/design/M7_CONTROL.md).
- Substantial Codex code/testing/documentation assistance is recorded in
  AI_USAGE.md. Existing human attribution is unchanged; human code review
  is not asserted. Physical grasp and GUI inspection remain outstanding.

## M8 preparation and GUI observation (2026-11-05)

- The user confirmed manual GUI inspection of robot appearance and basic
  environment setup; no physical grasp validation or source-code review is
  inferred from that observation.
- The user specified `softwares/primitives/` for basic actions and
  `softwares/tools/` for hierarchical composition. Codex documented these
  boundaries and updated the task/handoff; M8 implementation remains pending.
  This record adds no named member attribution.

## M8 handwritten example (2026-11-05)

- User approved the joint-2 torque change and clarified flexible action scope
  for a reproducible physical handwritten example.
- Codex supplied substantial implementation, diagnostic, test and documentation
  assistance for contact grasp/transfer/release and independent run evidence.
- No individual member attribution or human source review is inferred.
  Physical task success is distinct from failed original safety observations;
  see [M8 evidence](docs/design/M8_MANIPULATION.md).

## M9 handoff (2026-11-05)

Codex provided test/evidence review, actual lift-contact test assertions,
headless rerun and documentation assistance. The user requested milestone
completion; no member authorship or human source review is inferred.
See [M9 handoff](docs/design/M9_HANDOFF.md) for actual checks and limitations.

M9 follow-up: Codex reran Docker checks after user startup and environment
permission approval; 117 tests passed with no skips. This replaces the prior
unavailable-Docker limitation without changing containment controls.

## Phase-two handoff (2026-11-05)

- Completed project deliverable: the M6–M9 trusted handwritten physical
  ball-in-bowl example, including audited Panda/native assets, accepted
  physical contract, fixed scene/reset, bounded robot control, basic and
  composed actions, contact-based manipulation, independent scoring,
  inspectable run artifacts and regression checks. See
  [the archived plan](docs/tasks/TASK_M6_to_M9.md) and
  [M9 evidence](docs/design/M9_HANDOFF.md).
- Substantial Codex audit, implementation, diagnostic, testing and
  documentation assistance is detailed in [AI_USAGE.md](AI_USAGE.md).
  The user confirmed phase completion and previously approved design/scope
  decisions; these do not establish individual human implementation credit
  or source-code review. Yifan Fan's confirmed design-lead attribution is
  unchanged.
- Historical final Docker-enabled regression: 117 passed, no skips. The
  physical example achieves task success while original safety observations
  remain false at release impact. No benchmark success rate is claimed.
  Tests were not rerun for this archive update.
- The user's M7 appearance/environment GUI inspection is confirmed; M8 GUI
  validation and live model integration remain unconfirmed. Generated-policy
  integration, experimental verification and repair are subsequent work;
  the next milestone has not been selected.

## 2026-11-09 — M10–M13 implementation and live attempt

Codex provided substantial contract/prompt, isolated interpreter, physical bridge,
trace/report/replay implementation, focused tests and documentation assistance.
M11 container acceptance passed after user Docker startup and environment
permission approval. M12 retains failed physical fake runs and reproduces their
state/outcome/status without model access. M13 official API review and offline
readiness were followed by one explicitly authorized paid request. Generation
succeeded but forbidden indexing caused pre-action language rejection. Original
source/response and unknown task/safety outcome are retained; no retry, repair
or prompt/rule tuning followed. An earlier configuration failure sent no API request.
Final Docker-enabled regression: 207 passed with no failures or skips.
See [M13 handoff](docs/design/M13_HANDOFF.md) for actual checks and limitations.
No individual human implementation attribution or human source review is inferred.

## 2026-11-09 — Physical policy v2 development follow-up

Codex implemented bounded coordinate operations, versioned v1/v2 replay selection,
corrected vertical-lift phase sequencing, and added recorded-pose HTML playback.
The original saved model source completes the task under v2; task success and
failed safety observations remain separate. Actual source-reuse/replay evidence
and 227 passing Docker-enabled tests are recorded in
[the v2 results](docs/design/PHYSICAL_POLICY_V2_RESULTS.md).
A fresh paid launch was rejected by automatic permission review before any API
request; additional paid authorization remains pending. This does not represent
a fresh model-generation result or infer human authorship/source review.

### Fresh v2 live follow-up

After the user explicitly authorized ten additional paid calls, Codex ran one
fresh v2 generation. Physical task success was true, observed safety false;
replay matched final state/outcome/status, and a 306-frame standalone pose
playback was saved. One additional call was used, nine remain. No retry/repair
or further request followed success. Evidence is in
[the v2 results](docs/design/PHYSICAL_POLICY_V2_RESULTS.md). Only records changed
after the last 227-pass regression; no human attribution/review is inferred.

## Phase-three completion and archive (2026-11-09)

The user confirmed phase completion. The completed deliverable connects
single-turn physical policy generation to contained execution, episode-local
composition, independent scoring, trace/report/replay and standalone pose
playback. Substantial Codex assistance covered M10–M13 contracts/prompts,
interpreter/bridge and artifact implementation, focused tests, v2 coordinate
operations and phase sequencing, diagnostics and handoff documentation.
See [the archived plan](docs/tasks/TASK_M10_to_M13.md) and
[v2 results](docs/design/PHYSICAL_POLICY_V2_RESULTS.md).

The original v1 live rejection and failed diagnostics remain preserved. The
fresh v2 live run completed in 2437 steps with task success true and observed
safety false; replay matched final state/outcome/status without a model call.
The additional ten-call allowance used one call, leaving nine at handoff; no
extra call was made for this archive. No retry/repair or benchmark evaluation
is claimed. Historical final code regression: 227 Docker-enabled tests passed,
no failures/skips; this documentation update did not rerun those tests.

Codex consolidated project records, archived TASK.md and repaired archive links.
The user's phase-completion confirmation does not establish human source-code
review or individual implementation credit. Yifan Fan's confirmed design-lead
attribution is unchanged; no additional member attribution is inferred.
The next milestone is undecided; experimental verification and bounded repair
remain subsequent work.
