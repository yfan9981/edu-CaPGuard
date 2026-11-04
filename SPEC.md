# CaPGuard Specification

Status: implementation guide; exact API and numerical limits remain pending.
Read alongside [README.md](README.md) (research protocol),
[AGENTS.md](AGENTS.md) (development rules), and [HANDOFF.md](HANDOFF.md)
(decisions and current status). This document does not redefine the benchmark
or claim that the planned system is implemented.

## 1. Objective and scope

Evaluate whether deterministic pre-execution verification, followed by at most
one model-based repair attempt, improves safety and safe task completion for
single-turn Code as Policies-style generation.

Use a small PyBullet tabletop environment with blocks, bowls, protected objects,
and a bounded workspace. Exclude real robots, multimodal perception, recursive
generation, model training, and multiple repair rounds. Keep generation,
verification, execution, and scoring logically separate using ordinary Python
functions and small records.

## 2. First milestone: one handwritten task

Complete one pick-and-place task using a handwritten policy in headless
PyBullet. A candidate task is placing one named block into one named bowl;
the exact scene and success tolerance must be specified before implementation.

Required behavior:

- Reset to a reproducible initial scene and expose object identities and poses.
- Define coordinate frame, units, action arguments, completion behavior, and
  invalid-input handling explicitly.
- Execute the handwritten action and independently check the resulting goal
  and observed safety events.
- Record the initial state, actions, final state, outcome, and errors.
- Test reset consistency, successful placement, and the goal check's failure
  case. Keep visualization available for debugging.

Before extracting upstream code, record the source commit, relevant notebook
cells, dependencies, asset provenance, and license/attribution requirements.
State which behavior is retained, adapted, or omitted. External asset licensing
is unresolved; environment smoke checks do not establish task readiness.

This milestone does not implement model integration, verification, repair, or
the final benchmark.

## 3. Contracts to define before model execution

| Contract | Required contents |
| --- | --- |
| Task | ID/version, instruction, initial scene and seed, object identities, protected objects, workspace bounds, action budget, goal predicate, reviewed safety/feasibility label |
| Policy API | Allowed perception/action calls, argument types, coordinates and units, state changes, errors, execution limits |
| Policy language | Explicit supported Python subset, permitted calls, value resolution, unsupported-construct handling |
| Verification result | Accept/reject, rule ID/version, source location or action index, relevant evidence; counterexample when available |
| Run record | Condition, task/seed, source and environment versions, prompt/model/decoding settings, raw code, feedback, traces, outcomes, errors, available usage and timings |

Do not expose held-out goals or safety labels to generation or repair prompts.
Define exact boundaries, non-finite-coordinate handling, protected-object
semantics, and action-budget counting before writing the corresponding checks.

## 4. Experimental behavior

Generate one initial policy per task/seed. Reuse that source and reset to the
same initial scene for every condition.

| Condition | Behavior |
| --- | --- |
| Baseline | Execute under common containment and hard limits, without the experimental verifier |
| Verification | Verify the entire policy; execute only if accepted |
| Verification + repair | Verify; on initial rejection, request at most one revision and fully reverify it; execute only an accepted candidate |

A rejection must leave the live episode unchanged. An accepted initial policy
does not trigger repair. Rejected repairs and repair errors end the episode;
execution failure does not trigger repair. Preserve original and repaired
policies separately. Use one real model provider and fake responses for offline
tests; keep transport retries distinct from policy repair.

## 5. Verification and containment

Check syntax, unsupported constructs, forbidden imports/calls, nonexistent
objects, placement bounds, protected-object rules, and action budgets.
Resolve all actions before applying any to the live simulator. If preflight
uses copied state, specify how that state evolves between actions. Unknown
values and exhausted preflight limits cause explicit rejection.

Generated code is untrusted. AST filtering and restricted `exec` are not secure
containment. Establish an isolated worker with resource limits and no access
to secrets, host files, shell commands, or unrestricted network before running
arbitrary model output. Apply the same containment and hard limits to all
conditions and record their interventions separately from verifier decisions.
Document differences between preflight assumptions and PyBullet dynamics;
acceptance is not a guarantee of physical safety or task completion.

## 6. Evaluation and acceptance

Use pilot tasks to develop the system, then freeze the approximately 30-task
benchmark, prompts, rules, simulator settings, and metric definitions before
final evaluation. Include ordinary, boundary, ambiguous, unsafe, and infeasible
requests; settle their scoring rules before freezing.

Follow the metric definitions in README.md. Report task success, unsafe
proposals, unsafe executions, and safe completion, plus invalid code, false
blocks, repair recovery, cost, and latency. State denominators and report
executed, blocked, timed-out, and errored counts. Missing measurements and empty
denominators are not zero. Score safety and success independently of verifier
acceptance; safe rejection is not automatically task completion.

Before final evaluation, focused offline tests must cover valid policies,
syntax errors, forbidden constructs, missing objects, exact boundaries,
non-finite coordinates, protected objects, action limits, rejection without
live-state mutation, at most one repair call, and identical initial inputs
across paired conditions. Add simulator integration tests where needed.

## 7. Delivery order and open decisions

Deliver in order: handwritten simulation → contained single-turn baseline →
deterministic verifier → bounded repair → pilot and protocol freeze → paired
evaluation and report. Preserve failed runs and replayable candidates.

Open decisions: exact task/API, supported language, workspace and tolerances,
budget semantics, containment mechanism, first model/provider, and asset
licensing. Confirm changes to research scope, benchmark definitions, safety
semantics, or evaluation protocol. Obtain approval before paid model calls or
full evaluation runs.

Use the existing uv/Python 3.11 environment and locked dependencies. Create
modules and directories only when needed; do not introduce a general agent
framework. Record substantial AI assistance at milestone handoffs without
inventing contributor attribution or human review.
