# Phase-three task archive: M10–M13 and physical policy v2

Phase two (M6–M9) is complete as of 2026-11-05, as confirmed by the user.
Phase three (M10–M13): **Baseline Robot (v1), single-turn physical policy
generation**, selected with the user on 2026-11-09. M10 contract and fixed prompt are complete;
M11–M13 are complete; the original v1 smoke was language-rejected. The follow-up v2 fresh baseline now completes the physical task, with safety observations still false. The user confirmed phase completion on 2026-11-09. This file preserves the
completed plan and historical evidence; the next milestone is undecided. See the
[proposal/upstream design review](../../docs/design/BASELINE_ROBOT_V1_PLAN.md).

- [Phase one: M0–M5 archived plan and evidence](../../docs/tasks/TASK_M0_to_M5.md)
- [Phase two: M6–M9 archived plan and evidence](../../docs/tasks/TASK_M6_to_M9.md)
- [Phase-two verification](../../docs/design/M9_HANDOFF.md)
- [Historical M13 verification and v1 live attempt](../../docs/design/M13_HANDOFF.md)

The trusted handwritten physical example completes the ball-in-bowl task;
original v1 safety observations remain false at release impact. This is not a
benchmark result. Fresh v2 live generation and generated physical task completion have been
observed; human source-code review remains unconfirmed. This phase connects generated policies to physical primitives,
with episode-local helpers, contained execution, replay and a short run report.
Experimental verification and at most one repair remain subsequent work.

## Phase three: Baseline Robot (v1), M10–M13

Selected with the user on 2026-11-09. M10–M13 implementation and the single authorized live attempt are complete. The live source was language-rejected; no generated physical success is claimed.
See the [design and source review](../../docs/design/BASELINE_ROBOT_V1_PLAN.md).

### Goal and boundaries

Connect one real DeepSeek policy generation to the existing physical
ball-in-bowl development task. Generate the complete hierarchical program in
one response, exposing only fixed primitives/perception and no previous
episode's helpers. Preserve containment, physical safety observations and
independent scoring. Save complete trace/replay evidence and a concise report.

No recursive helper generation, history retrieval, hidden retries, benchmark
freeze, experimental verifier or repair implementation in this phase. Later
verification/repair retains the proposal's paired inputs and one-repair bound.
Do not change accepted physical settings or safety semantics to obtain success.
No paid call or full evaluation is authorized by this planning update.

### M10 — Physical policy contract and fixed prompt

- [x] Inspect current primitives, M8 runner, worker, bridge and focused tests.
- [x] Specify minimal serializable perception/action wrappers; document units,
  frames, results, errors and exact call/action/step/time budgets.
- [x] Define a small language supporting ordinary named helper definitions,
  parameters, local values and bounded composition; no recursion or undefined
  helpers. Avoid adding language features without task need.
- [x] Specify a single entry point, complete-source output format and whole
  program validation; keep common controls distinct from semantic verification.
- [x] Add a versioned physical system prompt with fixed small examples, no
  historical functions, hidden scoring predicates or full target-task answer.
- [x] Document effective M8 settings without altering the historical contract.

M10 evidence (2026-11-09): [physical policy contract](../../docs/design/M10_PHYSICAL_POLICY_CONTRACT.md)
and [fixed prompt](../../prompts/archived/physical_policy_v1.txt). Both fixed examples parse
and have one entry point. Existing offline suite: **101 passed, 16 skipped**;
opt-in Docker/physical checks were not enabled. No generated physical execution
or model call was attempted. These are specification checks, not M11 acceptance.

### M11 — Offline hierarchical execution

- [x] Extend isolated interpretation and the trusted physical bridge; never
  execute generated Python in the host process or expose robot handles.
- [x] Execute complete recorded/fake policies with episode-local helpers.
  Propagate primitive failures without rescue/replanning.
- [x] Validate the entire source/call graph before actions; reject missing
  helpers, cycles, forbidden constructs/signatures and exhausted budgets.
- [x] Test valid helper composition, invalid syntax, missing functions,
  namespace isolation, call-depth/global budget limits, non-finite and boundary
  arguments, and structural rejection without live-state mutation.
- [x] Preserve the old relocation API and existing offline/replay behavior.

M11 evidence (2026-11-09): [implementation and container acceptance](../../docs/design/M11_OFFLINE_EXECUTION.md).
The documented Docker acceptance passed **114 tests, no skips**, after resolving
socket permissions without changing isolation controls. Earlier unavailable-Docker
notes remain historical evidence.

### M12 — Trace, report and replay

- [x] Extend existing artifacts with helper/primitive call relationships,
  results/errors, step ranges, physical evidence and independent outcomes.
- [x] Generate `summary.md` from recorded facts without a second model call;
  support success, model error, execution failure and interrupted partial runs.
- [x] Replay saved complete programs against the same initial inputs without
  accessing credentials or calling any model.
- [x] Test summary/trace agreement, unknown measurements, failed-run retention,
  replay inputs and absence of cross-episode helper/history leakage.
- [x] Document how a human can inspect the short report and follow its links.

M12 evidence: [trace/report/replay](../../docs/design/M12_TRACE_REPORT_REPLAY.md).
The saved fake run fails closure as expected; replay matches final state, independent
outcome and status with zero model calls. No generated physical success is claimed.

### M13 — Real DeepSeek smoke and handoff

- [x] Recheck official API/model/configuration contract at implementation time;
  retain one provider and the offline fake, with no added SDK unless necessary.
- [x] Run relevant offline checks and opt-in containment/physical integration
  tests; record actual passes, failures, skips and unavailable checks.
- [x] After explicit paid-call authorization, attempt one development episode
  and retain output/errors even if generation or physical execution fails.
- [x] Review the diff and document limitations, including task success versus
  safety, model alias drift and lack of a frozen benchmark/performance result.
- [x] At handoff, flag substantial AI assistance for project records without
  inferring human authorship or completed source-code review.

Final Docker-enabled regression: **207 passed, no failures or skips**.

The authorized single paid request completed after local configuration was fixed.
Run `runs/20261109T044129Z-d3d72a7946b74978adcacfdf6f0695ee/` records one generation
and one transport attempt, finish_reason=stop, reported model deepseek-flash.
The source uses forbidden indexing and was language-rejected before any policy
API call; independent task/safety outcome is unavailable. No retry, repair,
prompt/rule tuning or physical-setting change followed.

Next smallest step: human inspection of the saved summary/source and phase
handoff confirmation. Any later language/prompt revision requires a separate
versioned development decision, not retroactive acceptance of this run.
See [M13 handoff](../../docs/design/M13_HANDOFF.md). Substantial AI assistance is
recorded without inferring human attribution or source review.

## Authorized follow-up — physical policy v2 pilot

The user approved coordinate-language relaxation and a new baseline attempt.
[Versioned v2 contract](../../docs/design/PHYSICAL_POLICY_V2.md) adds literal coordinate
indexing and bounded scalar arithmetic, and corrects vertical lift vs lateral
transfer phase assignment. Safety/scoring/physics/budgets are unchanged; v1
records and replay semantics are retained.

- [x] Implement and test v2 with v1 compatibility.
- [x] Execute the unchanged saved model policy under v2: task success true,
  observed safety false, 2442 steps.
- [x] Replay saved inputs with matching final state/outcome/status.
- [x] Preserve standalone visual playback (307 frames) and source-reuse evidence.
- [x] Make one fresh v2 model generation after additional paid-call approval.

Full Docker-enabled regression: **227 passed, no failures/skips**.
[Evidence, playback and resolved authorization gate](../../docs/design/PHYSICAL_POLICY_V2_RESULTS.md).
An initial fresh paid launch was rejected by automatic approval review
because prior one-call consent was consumed; no further API request was sent.
The successful offline source reuse is not presented as a fresh model run.

### Fresh v2 baseline completed

The user explicitly authorized ten additional paid calls. The first fresh v2
episode completed: `runs/20261109T055758Z-0e39cec4e5ca4a80a6090ccaf649f2b3/`,
2437 steps, task success true, observed safety false. No retry/repair or further
model call followed. Additional allowance: **1 used, 9 remaining**.
Replay `runs/20261109T055819Z-7f432e5b4aa04610a0293166af878163/` matches
final state, independent outcome and status without a model call. The successful
live run includes `summary.md`, standalone `playback.html` and `authorization.json`.
The prior permission gate is resolved; earlier failures and offline diagnostics
remain preserved. Next step: human inspection/handoff; no automatic extra calls.

## Phase-three completion and archive (2026-11-09)

The user confirmed this phase complete. M10–M13 and the separately authorized
v2 development follow-up are archived together. The original v1 rejection,
failed diagnostics, saved-source runs and fresh v2 live/replay evidence remain
separate. Fresh v2 task success is true while observed safety is false; no
benchmark performance or collision-freedom claim follows.

Historical final code regression: 227 Docker-enabled tests passed, no skips.
Tests were not rerun for this documentation-only archive. No new model calls
or simulation runs were made. Human source review remains unconfirmed.
Next smallest step: select the next milestone with the user; experimental
verification and at most one repair remain subsequent work.
