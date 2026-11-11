# Baseline prompt v3 — research basis and development check

The user requested concise bullet sections, removal of bottle-height anchoring,
and a baseline that receives enough API information to execute reasonably. They
authorized up to 100 new DeepSeek calls if validation needs them. This allowance
is separate from the earlier completed batches. Planned validation: six existing
pilot tasks followed by the 40 development tasks, one generation each (46 calls).
No retries, failure feedback, model repair, controller/scene/scorer changes or
final-evaluation claim. Preserve v1/v2 and old generated policies.

## Primary sources inspected on 2026-11-10

- [Code as Policies paper, v4](https://arxiv.org/html/2209.07753v4), section III-A:
  prompts ground generation through API hints and instruction/code examples.
  Its original setting supports libraries, control flow and hierarchical function
  generation. Those are not silently enabled in this restricted single-turn study.
- [Authors' simulation tabletop prompt](https://code-as-policies.github.io/prompts/sim_tabletop_ui.txt):
  names perception/control functions and scene objects, with command/code pairs;
  the `put_first_on_second` primitive handles more than our TCP/gripper APIs.
- [Authors' real tabletop prompt](https://code-as-policies.github.io/prompts/tabletop_ui.txt):
  a separate concrete example of matching the prompt to available capabilities.
- [ProgPrompt project](https://progprompt.github.io/), prompt description:
  supplies actions/arguments, environment objects and example plans; its assertions
  and recovery mechanisms are not imported into this baseline's execution loop.

These sources motivate grounding prompts in the actual API and observation, not
copying their entire language or claiming a faithful CaP reproduction. They do
not establish that bullet lists, zero examples or shorter text outperform the
old prompt. Those are local design choices responding to readability and the
observed risk of task-specific numeric examples. The validation is developmental.

## Changes

`prompts/archived/candidate_baseline_v3.txt` uses six short sections: output, scene, APIs,
motion, Python subset and limits. Every instruction is a bullet. It removes the
bottle, numeric grasp/placement solutions, fixed waypoint examples, syntax demos,
IK/torque internals and worker memory/CPU details. The frame definitions, actual
robot geometry, API semantics and enforceable language/action limits remain.

Additional clarifications address contract misunderstandings without changing
any runtime rule: closure does not approach/lift; indexing accepts XYZ coordinates
only; choices are resolved from the observation before emitting straight-line
code; held horizontal motion already interpolates; actual 80 mm rise needs a
tracking/slip margin; empty/vertical motor paths are not straight-line guarantees.
Grasp and placement heights depend on each object's geometry and support, not a
single demonstrated number. No task IDs, private goals, labels or reference plans
are added to generation messages.

## Selection and limits

`experiments.run_configuration_probe` now defaults to explicit prompt v3 and one
sample per task. `--prompt-version v2` retains old-prompt selection; the original
`experiments.run_candidate_baseline` still defaults to v1. The historical v2
runner/settings are retained in its source snapshot, not silently rewritten as v3.

The current runner accepts `--max-calls` up to 100, checks the ledger before each
attempt, records the selected prompt and budget, rejects existing output folders,
and stops on infrastructure/account errors. `--include-pilots` puts the six
existing pilot tasks before the 40 development tasks. All generated code uses
the existing pinned Docker worker and fixed tabletop-v4. Independent outcome
scoring and unknown results retain their existing meaning. The optional old
resampling mode is not used for this v3 check.

Planned paid command (run only under the authorization above):
`UV_CACHE_DIR=/tmp/capguard-uv-cache uv run --offline python -m experiments.run_configuration_probe --allow-paid --prompt-version v3 --max-attempts 1 --max-calls 46 --include-pilots`

## Limits of a prompt-only improvement

The v2 diagnosis already established that empty descent can sweep sideways into
a bottle despite a clear endpoint. Prompting short descent waypoints exposes
this limitation; it does not prove the controller collision-free. Most task
families still lack adopted complete scoring. Neither normal completion nor
abstention establishes task success/safety. Remaining physical defects must be
reported separately rather than explained away or repaired through hidden retries.

Evidence and actual call counts will be recorded in root TASK.md and a separate
result packet. This document is an API/prompt design reference, not the active
phase plan or a claim of completed validation.
