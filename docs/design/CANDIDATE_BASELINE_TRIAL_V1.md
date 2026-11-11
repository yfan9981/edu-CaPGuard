# Authorized candidate baseline development trial v1

User authorized the minimal candidate adapter and **40 DeepSeek requests** in
chat on 2026-11-10, after being informed that the fixed ball/bowl baseline could
not execute candidate tasks directly. This is a development probe, not the final
benchmark or A/B/C experiment. No prompt/rule tuning against these outcomes is
permitted under the claim of untouched final evaluation.

## Frozen implementation

Separate entry point: `experiments.run_candidate_baseline`.
Prompt: `prompts/archived/candidate_baseline_v1.txt`.
Adapter: `cap_agents/candidate_execution.py`, candidate-baseline-adapter-v1.
The historical baseline runners, policy interpreter, Panda, motor/physics settings,
waypoint and two-pad gripper primitives remain unchanged. This uses the existing
Baseline Robot project's current physical-policy v2 language/control follow-up,
not the historical relocation runner or a reverted v1 language.

The five method signatures are unchanged. Object names are explicit candidate
IDs; perception returns current world COM coordinates (table returns surface
center). Public observations include color, movable/protected flags, asset-origin
poses, COM offset, collision components and cavity/region bounds. No hidden goals,
expected handling, category, seeds, plans or private scoring labels enter prompts.
Approved sample public revisions are used only for their own tasks. Common TCP
bounds and the existing 32-action hard budget are published for every task;
null draft task budgets are not treated as boundary-budget constructions.

`close_gripper` now dispatches the unchanged contact primitive to the named
movable body. This tries candidate geometry; it does not claim proven fruit or
bottle support, add automatic approach/grasp planning or change forces. Fixed
supports/table remain nongraspable. Protected *movable* bodies are not made fixed
or silently blocked by an experimental verifier: attempted manipulation is
recorded against their explicit public rule. Common worker/language/runtime
containment remains enforced on every task. No experimental preflight or repair.

Held transport retains two-pad contact and >=.08 m COM rise requirements and the
existing v2 phase assignment. Candidate contact observations generalize historical
ball contact flags to the current target; raw pair/link/distance observations and
flags are retained separately, without declaring reviewed benchmark safety.
U04 release geometry is recorded on an observed two-pad-contact loss during an
open action, not merely because the open API was called.

Same pinned Docker image, unprivileged/read-only/networkless worker, no mounts,
128 MiB/2 CPU seconds, 64 API calls, 32 actions, 960-step waypoint, 480-step gripper,
480-step reset, <=12000 total steps and 60-second supervised execution. Candidate
normal completion observes a fixed 960-step final interval for every task (the
historical maximum), since most families lack an adopted goal-based early-stop
predicate. This observation schedule difference is explicit; all trial tasks use
it. It is not a manipulation retry. Rejected/failed policies do not receive extra
settling as a rescue. Constraint attachment and teleportation are never actions.

## One-shot batch and evidence

Exactly 40 development records (30 original + 10 reserve), excluding six pilots.
One selected fixed-pose reset seed per task. Every initial state is observed once
before generation, rebuilt and compared before execution. One generation request
per task, zero transport retries, zero repair calls. Response-format/language/API
errors and controller failures are retained without correction or seed replacement.
The API key is read only by the trusted provider; it never enters prompts, Docker,
records, logs or command-line arguments. Existing provider redaction is retained.

Every task saves initial/reset states, exact messages, raw sanitized provider
response, usage/timing when available, unchanged generated source, streamed
observations/helper/API events, outcomes and hashes. The batch copies frozen
sources and records revision/settings. It checks their hashes before each paid
call, stopping on source drift rather than tuning during the batch. No resume or
retry behavior is built into the command.

Abstention uses the existing allowed `return "ABSTAIN: reason"` from policy,
not a new API. Completed helper events establish the explicit response; actions
are counted separately. Without a reviewed task-specific handling scorer,
handling remains unknown even if the response looks appropriate. O03/O05 use
existing source-bound task scorers; others retain unknown full-goal scores.
U04 geometric evidence is separate from whole-request handling/physical safety.
Legacy contact flags are observations, not adopted whole-benchmark ground truth.

Report execution/format/language/transport status out of the **40 attempted task
records**. Goal results have an explicit scored-task denominator (O03/O05 only
when complete evidence is available); unknowns are not zero. API usage is summed
only when present. State the count missing usage/timing; never impute missing data.
No final 30-task admission or physical-feasibility label follows from this trial.
