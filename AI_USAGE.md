# AI assistance

## 2026-11-04 — M0 and M1

Codex assisted with environment checks, the pinned upstream source/asset audit,
contract drafting, trusted PyBullet scene and simplified action implementation,
independent scoring, JSON runner, offline tests, and documentation. Yifan Fan
leads design, per user confirmation. The user approved simplified MVP operation;
this record does not claim human line-by-line code review.

Checks and remaining limitations are recorded in TASK.md. No paid model calls
or generated-policy execution occurred. Docker isolation and GUI remain
unverified.

## 2026-11-04 — M2

Codex implemented the restricted policy-language checker/interpreter, pinned
Docker worker launch, validated JSON bridge, supervised simulator execution,
deadline/resource controls, and offline/adversarial Docker tests. Codex also
updated execution documentation and milestone status. Tests use handwritten
candidate sources and trusted isolation probes, without model calls or reading
`.env`. Local checks and containment limitations are recorded in TASK.md and
`docs/design/M2_EXECUTION.md`. This is substantial AI implementation assistance;
no human code review or additional member attribution is claimed.

## 2026-11-04 — M3

Codex checked official DeepSeek documentation and implemented the one-attempt
standard-library transport, offline fake, fixed versioned prompt, strict
response extraction, single-turn orchestration, initial-state consistency
check, CLI, `.env.example`, tests and documentation. Offline success and
malformed-response episodes were saved locally. No real model call was made
and local credentials were not read. This is substantial AI implementation
assistance; member attribution is unchanged and human review is not claimed.
Checks and limitations are recorded in TASK.md and docs/design/M3_GENERATION.md.

## 2026-11-04 — M4/M5 offline handoff

Codex implemented the versioned artifact bundle/manifest, timestamps and action
state trace, interrupted-run checkpoints, credential/header redaction and
offline replay with integrity/initial-state checks. Codex added focused tests,
ran offline and Docker regression/resource/containment checks, generated the
handwritten/fake/failed/replay demonstrations, and updated the review handoff
and project documentation. M2 safety semantics and limits were preserved; no
experimental verifier, repair, benchmark or dependency was added. No local
credentials were read or paid model requests made; GUI was not inspected.
This is substantial AI implementation assistance. Human review remains pending
and member attribution is unchanged. Evidence and limits are recorded in
TASK.md and docs/design/M4_M5_HANDOFF.md.
