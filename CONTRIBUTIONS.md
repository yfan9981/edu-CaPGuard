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
  next phase, currently drafted for review in [TASK.md](TASK.md).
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
