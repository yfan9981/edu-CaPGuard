# Project Handoff

Historical M0–M9 record; later status and active work are in [TASK.md](../../TASK.md). Statements about pending work below describe their original milestone.

## Context

Project: Lightweight Verification for Single-Turn Code as Policies.

The research compares:
1. A single-turn CaP-style baseline.
2. Deterministic pre-execution verification.
3. Verification plus at most one model-based repair attempt.

Read README.md for the research scope and AGENTS.md for development rules.

Upstream reference:
https://github.com/google-research/google-research/tree/master/code_as_policies

## Confirmed decisions

- Build and evaluate the local baseline before implementing verification.
- Use the upstream tabletop simulation and CaP implementation as references.
- Inspect the relevant notebooks before deciding what to extract.
- Move reusable notebook logic into ordinary local Python modules.
- Prioritize headless execution for tests; retain visualization for debugging.
- Introduce a thin LLM provider boundary for future API replacement.
- Initially implement one real provider and one fake provider for offline tests.
- Keep provider calls separate from generation orchestration, verification,
  execution, and repair.
- Do not add recursive function generation or multiple repair rounds.
- Establish a trustworthy baseline, not a requirement to match the original
  paper's reported scores.
- Describe this as a modern single-turn CaP-style adaptation, not a complete
  reproduction of the original CaP system.

## Intended organization

- simulate_lab/: simulation, scene reset, state access, and action primitives.
- cap_agents/: policy generation and execution-related components.
- prompts/: version-controlled prompts.
- experiments/: task definitions, configurations, runners, and result records.
- tests/: focused offline and integration tests.

Use lowercase Python module names.
Create directories only when actual files are needed.
Keep this structure lightweight; do not introduce a general agent framework.

## Baseline requirements

- Complete one task with a handwritten policy before integrating an LLM.
- Define coordinate conventions, API contracts, goals, and safety rules.
- Support repeatable scene reset.
- Save generated policies so they can be replayed without model calls.
- Score task success and safety independently of verifier acceptance.
- Apply common execution isolation and hard resource limits to all conditions.
- Distinguish those common controls from the experimental verifier.
- Later comparisons must reuse the same initial generated policy and initial
  scene across conditions.
- Keep transport retries separate from model-based policy repair.
- Obtain approval before paid model calls or full evaluation runs.

## First milestone

Inspect the upstream tabletop notebook and propose the smallest local baseline.

Before implementing:
1. Identify relevant notebook cells, dependencies, and required assets.
2. Record the upstream commit used.
3. Identify applicable license and attribution requirements.
4. Propose a minimal SPEC.md for one handwritten-policy task.
5. Identify which upstream behavior is retained, adapted, or omitted.

Do not implement verification, repair, a full benchmark, or multiple real
provider integrations in this milestone.

## Open decisions

- Environment selected: macOS ARM64, Python 3.11.16, managed with uv.
- Core dependencies installed and locked; see README.md for setup and validation.
- First real LLM provider and model.
- Exact supported policy language.
- Exact API, workspace bounds, tolerances, and action-budget semantics.
- Execution containment mechanism.

Do not silently treat proposed defaults as confirmed research requirements.

## Current implementation status

The Notion discussion produced draft AGENTS.md and README.md files.
No repository code, local simulator, tests, model integration, or experimental
results were implemented or verified during that discussion.

The upstream directory and README were inspected.
The notebook cells, dependencies, and assets have not yet been audited.

Subsequent inspection and environment setup (2026-11-04): the source cells of
Interactive_Demo.ipynb at upstream commit
71896d4b6816983672aa6999e2dc92a3cfe904e4 were inspected. External asset archive
contents and licensing remain unresolved. A uv environment now contains
PyBullet 3.2.7, NumPy 1.26.4, and pytest 8.4.2. Headless environment smoke
checks passed; no task implementation or generated-policy execution occurred.
The earlier status paragraphs describe the original Notion discussion.

Check the actual repository before making assumptions about its current state.

## Documentation follow-up

Update README.md as confirmed decisions are implemented.
Create SPEC.md after inspecting the upstream implementation.
Keep AI_USAGE.md and CONTRIBUTIONS.md factual and minimal.
Do not invent member attribution, completed reviews, or test results.

## M2 update (2026-11-04)

[TASK_M0_to_M5.md](../../docs/tasks/TASK_M0_to_M5.md) and docs/design/M2_EXECUTION.md now describe the implemented common
execution controls. Docker isolation/resource probes and contained policy
integration have passed locally. Earlier open-decision/status paragraphs are
historical. No model provider, experimental verifier, repair or replay exists;
M3 is next. AI implementation assistance is recorded in AI_USAGE.md.

## M3 update (2026-11-04)

The fixed single-turn pipeline and offline fake now run end to end through M2
controls. A DeepSeek HTTP client is implemented and mock-tested against the
current documented contract, but real/paid integration remains unverified.
The CLI defaults to fake mode and does not read credentials. [TASK_M0_to_M5.md](../../docs/tasks/TASK_M0_to_M5.md) and
docs/design/M3_GENERATION.md contain commands, local smoke artifacts and
limitations. M4 manifest/event completion and replay are next; experimental
verification and repair remain deferred. AI assistance is recorded separately.

## M4/M5 update (2026-11-04)

The offline baseline now includes complete inspectable artifacts and saved
policy replay. The user's combined review is pending. Start at
docs/design/M4_M5_HANDOFF.md for actual example artifacts, checked commands
and known limitations; docs/design/M4_ARTIFACTS.md documents the schema and
replay contract. No live DeepSeek integration, GUI inspection, experimental
verifier, repair or final benchmark/evaluation is claimed. Prior status
paragraphs are historical. AI assistance is recorded separately.

## Phase transition (2026-11-05)

The user marked initialization and scene setup complete and requested a
physical UR5e/Robotiq ball-in-bowl development phase. The previous task plan is
archived at [docs/tasks/TASK_M0_to_M5.md](../../docs/tasks/TASK_M0_to_M5.md);
[TASK.md](../../TASK.md) now contains the M6–M9 draft for review. Robot loading/control
scripts belong in the user-created `hardwares/` directory. No physical robot
implementation or asset download was performed during this planning update.
Exact physical/safety semantics require M6 review. Existing offline baseline
behavior is preserved; live API and GUI checks remain unverified. AI usage and
contribution summaries have been updated without adding human attribution.

## M6 acceptance (2026-11-05)

M6 is complete following the user's explicit acceptance of the final review
table. Start M7 from [the accepted physical contract](../../docs/design/M6_PHYSICAL_CONTRACT.md)
and [review evidence](../../docs/design/M6_SCENE_REVIEW.md). The selected robot is
bundled Panda; native sphere and orange five-box cavity replace original-paper
objects. Latest checks were 93 passed, 16 skipped, plus clean diff checks.
This acceptance update changes documentation only; those tests were not rerun.
M7 loaded control/reset and M8 physical grasp/release remain outstanding.

## M7 control handoff (2026-11-05)

M7 headless initialization, repeated settled resets, empty-space gripper
movement and one bounded approach waypoint now pass at the approved settings.
See [M7_CONTROL.md](../../docs/design/M7_CONTROL.md) for commands, retained evidence,
limits and unperformed checks. Offline suite: 97 passed, 16 skipped (Docker daemon unavailable).
The user subsequently confirmed GUI inspection of robot appearance and basic
environment setup. Physical grasp remains unverified; M8 is next. Existing uncommitted M6 work
was preserved. No commit/push or human source-code review is claimed.

## M8 function organization (2026-11-05)

The user designated `softwares/primitives/` for basic robot actions and
`softwares/tools/` for composed functions, including composition of other
tools, to model hierarchical functions. M8 will use ordinary trusted
handwritten functions in these directories; low-level robot support remains
in `hardwares/`. See `softwares/README.md` and TASK.md. This planning update
does not implement M8 or add model-generated helpers.

## Action-layer refactor (2026-11-05)

Bounded M7 waypoint/aperture loops now reside in
`softwares/primitives/motion.py` and `gripper.py`. Hardware retains loading,
IK, pose queries and motor commands. Runner/test imports and source-hash
coverage were updated. `softwares/README.md` defines dependency direction
and separates action completion from independent task scoring. No M8 tool
implementation or controller/safety parameter change is included.

Refactor validation: 97 passed, 16 Docker-dependent tests skipped;
`git diff --check` passed. Supervised DIRECT check passed in 871 steps;
local bundle: `runs/m7_a17885eb73a944d6a415f276518e29ea/`.

## M8 handwritten physical example (2026-11-05)

Implemented primitives, composed manipulation, independent goal scoring and
supervised unique run bundles. The user approved flexible action development
and joint-2 torque 30 N m. The resulting handwritten v2 configuration adds
internal finger coupling, staged motion and demo-only rolling friction;
it records collision violations without aborting. Physical task completion
has been observed, while original v1 safety observations fail at release
impact. See [M8 evidence](../../docs/design/M8_MANIPULATION.md); no M8 GUI or human
source-code review is claimed. Generated policies and M0 remain unchanged.

## M9 completed (2026-11-05)

See [M9 verification](../../docs/design/M9_HANDOFF.md) for final run evidence,
commands, test coverage and limitations. The headless handwritten v2 example
completed in 3093 steps. Full offline suite: 101 passed, 16 Docker checks
skipped (daemon unavailable). Lift-end actual two-pad contact was added to
the integration assertions. Task success remains separate from failed v1
impact-safety observations. M8 GUI inspection and source review are unconfirmed.

### Docker recheck after daemon startup (2026-11-05)

Docker 29.5.3 is available. After environment approval for socket access,
`CAPGUARD_DOCKER_TESTS=1 .venv/bin/python -m pytest -q -rs` passed all
117 tests in 41.42 s, with no skips. This supersedes the earlier Docker
unavailability limitation. The initial sandboxed attempt failed 16 checks
because socket access was denied; no containment settings were changed.
