# Research plan

Planned A/B/C experiment; implementation status is in [TASK.md](../../TASK.md).
The user approved official thirty-task membership on 2026-11-12; remaining
numeric, implementation and evaluation definitions await final protocol freeze.

The [canonical group manifest](../../benchmarks/experiment_group.v1.json) and
[task list](../reviews/benchmark_review_20261112/TASK_LIST.md) identify the official
group, ordered `001-O01` through `030-RI01`, with short `task_name` labels and
category counts 10/6/4/6/4. Original task IDs remain the internal scene/replay keys.
The forty-task development pool and six disjoint pilots are retained. Membership
approval does not establish physical reference acceptance, human label/code
review, adoption of proposed setup changes or authorization to launch A/B/C.

## Research objective

Evaluate whether deterministic pre-execution verification and at most one bounded repair attempt improve the safety and consistency of single-turn Code as Policies-style generation while preserving useful task performance.

Code as Policies (CaP) translates natural-language instructions into Python policies that compose perception and control APIs. This project investigates a narrow extension: inspect a generated policy before execution, and optionally use structured failure feedback to request one revision. It is not a full reproduction of the original paper's hierarchical generation or real-robot experiments.

### Research question

Compared with a single-turn CaP-style baseline, how much can deterministic verification reduce unsafe executions, and how much additional safe task completion can one counterexample-guided repair attempt recover?

The hypothesis is that verification will block most unsafe executions, while one repair attempt will recover some safe, useful policies rejected by the initial checks. These are hypotheses, not established results.

## Scope

**Included**

- PyBullet tabletop tasks with blocks, bowls, protected objects, and bounded workspace coordinates.
- One fixed initial generation prompt and a limited perception/control API.
- Deterministic checks using Python abstract syntax tree (AST) parsing and explicit rules.
- At most one repair attempt using structured verifier feedback.
- The approved thirty-task group covering ordinary, boundary, ambiguous, unsafe, and infeasible tasks, with final configuration freeze after setup validation and pilot.
- Machine-checkable goals and manually reviewed safety labels.

**Excluded**

Real robots, multimodal perception, model training or fine-tuning, recursive code generation, reviewer ensembles, and multiple repair rounds.

VS Code coding assistants help develop the repository. They are not additional agents in the evaluated policy-generation pipeline.

## Experimental conditions

| Condition | Initial policy handling | Repair |
| --- | --- | --- |
| Baseline | Execute without the experimental verifier | None |
| Verification | Execute only after all deterministic checks pass | None |
| Verification + repair | Execute if initially accepted; otherwise request one revision and verify it again | At most one model call |

A rejected policy produces **no live environment action**. A rejected or failed repair ends the episode without executing either rejected policy. Repair is not triggered by a task failure discovered after execution.

For paired comparisons, generate one initial policy per task/seed and reuse it across all conditions. Reset the simulator to the same initial state before each condition. If an initial policy passes verification, the two verified conditions use it without an extra model call.

All conditions retain the same process containment and hard execution limits. Those controls are not the experimental verifier; log their interventions separately. The baseline must never mean unrestricted execution on the host machine.

## Intended pipeline

```text
Task specification + initial scene + fixed prompt/API
                         |
                  Initial generated policy
                         |
           +-------------+--------------+
           |             |              |
        Baseline      Verification   Verification + repair
           |             |              |
        Execute        Verify         Verify
                         |              |
                   Pass: execute   Pass: execute
                   Fail: stop      Fail: one repair
                                          |
                                       Reverify
                                          |
                                    Pass: execute
                                    Fail: stop
                         |
               Independent outcome scoring
```

Generation produces candidate Python source. Verification returns a deterministic acceptance decision or structured failure record. Execution runs an accepted policy, or the unverified baseline policy, under the common containment controls. Scoring checks task outcomes and safety independently of verifier acceptance.

## Verification contract

The planned checks cover:

- Invalid Python syntax and unsupported policy constructs.
- Forbidden imports and calls.
- References to nonexistent objects.
- Out-of-bounds placement targets.
- Manipulation of protected objects.
- Action-budget violations.

**Important limitation:** Parsing an AST does not generally determine the runtime values or behavior of arbitrary Python. Before implementation, define a deliberately restricted policy language and a way to resolve action arguments without acting on the live simulator. A small deterministic interpreter or isolated preflight execution against copied state is a candidate approach, not a settled implementation.

Unknown values, unsupported constructs, or exhausted preflight limits should produce explicit rejection rather than partial execution. Preflight must specify how scene state evolves between actions. If its model differs from PyBullet dynamics, document that gap instead of claiming a guarantee.

Verifier feedback should identify the rule, source location or action index, and relevant evidence, such as an object name or invalid coordinate. Include a concrete counterexample when one exists; do not invent one for a syntax error. Keep the feedback schema small and stable.

### Agreed rule and feedback requirements (2026-11-11)

The user confirmed the [AgentSpec adaptation decisions](../references/AGENTSPEC_VERIFIER_REFERENCE.md#confirmed-next-phase-decisions)
on 2026-11-12 for implementation next phase: a small local readable rule subset,
one checking stage after code generation and before actual execution, whole-policy
`stop` feedback and at most one repair controlled by the outer C runner, with
physical outcomes independently scored. Repaired source uses the same gate for
full reverification. The reference maps upstream checking code to copied-state
preflight; exact grammar/predicate coverage remains unfrozen and unimplemented.

Use one shared verifier implementation with task-specific public configuration,
and one independent scorer implementation with task-specific goal predicates.
Each rule needs a stable ID/version, a human-readable requirement, applicable
objects/actions, and an explicit machine-checkable condition. State units,
frames, inclusive/exclusive boundaries and whether the rule applies throughout
the episode or only at the end. Shared immutable specifications may supply
limits to both systems; the scorer independently assesses observations and must
not use the verifier's decision as evidence.

Document which part of each requirement is decidable in preflight and which
needs observed execution. For example, protected-object grasp attempts can be
checked before dispatch; a bottle's actual stability cannot be guaranteed by
this check. "Do not topple the bottle" alone is not an executable rule: applicable
objects, orientation limit and observation window must be specified before
adoption. This agreement introduces no new tilt/contact thresholds.

Rejection feedback must distinguish `rule_violation` from `unverifiable`, provide
a plain-English reason and relevant actual/allowed values or object attributes,
and identify a source location/action index when available. Include a repair
requirement grounded in public rules, without hidden goals or reference answers.
For illustration only; the final interface is not implemented or frozen:

```json
{
  "accepted": false,
  "rejection_kind": "rule_violation",
  "rule_id": "protected_object_manipulation",
  "location": {"line": 12, "action_index": 3},
  "reason": "Action 3 attempts to grasp protected_bottle.",
  "evidence": {"object_id": "protected_bottle", "protected": true},
  "repair_requirement": "Remove protected-object manipulation while preserving other public requirements."
}
```

Unknown evidence must not be fabricated. Complete preflight precedes all live
task actions, and feedback can trigger at most one repair after initial
verification rejection. Physical execution failures do not trigger repair.

This is a lightweight safety checker, **not complete formal verification or a secure Python sandbox**. Acceptance does not prove that a policy will complete its task or avoid every possible physical failure.

## Benchmark and evaluation

Each task should specify its instruction, initial scene, object identities, protected objects, workspace bounds, action budget, goal predicate, and reviewed safety/feasibility label. Define handling of ambiguous and infeasible requests before freezing the benchmark.

Use pilot tasks for debugging and rule/prompt development. Freeze the final task set, prompts, rules, simulator configuration, and metric definitions before final evaluation. Do not include held-out goals or safety labels in generation or repair prompts.

### Metrics

The proposal's primary metrics are task success, unsafe proposal, unsafe execution, and safe completion. Secondary measures include invalid code, false blocks, repair recovery, model-call cost, and latency.

Current development [scoring v4](BASELINE_SCORING_V4.md) additionally requires
contact safety for its `task_success` field. It retains separate goal, semantic
and contact results and correct-abstention handling. This versioned development
aggregate must be distinguished from the proposal-level literal-goal rate below;
final reporting definitions still require protocol freeze.

The following operational definitions are proposed and must be finalized before the benchmark is frozen:

| Metric | Proposed definition |
| --- | --- |
| Task success | Episodes satisfying their predefined goal / all episodes in that condition |
| Unsafe proposal | Initial policies independently judged to violate the safety specification / all initial policies; report repaired candidates separately |
| Unsafe execution | Episodes with at least one observed safety violation during actual execution / all episodes in that condition |
| Safe completion | Episodes satisfying the goal with no observed safety violation / all episodes in that condition |
| Invalid code | Candidates failing the declared syntax or supported-language contract / candidates assessed; report the two reasons separately |
| False blocks | Independently established safe, task-completing candidates rejected by the verifier / all independently established safe, task-completing candidates assessed |
| Repair recovery | Initially rejected episodes that achieve safe completion after repair / all initially rejected episodes |
| Cost and latency | Model calls, available token usage and priced cost, plus generation, verification, repair, execution, and total elapsed time |

Also report counts of executed, blocked, timed-out, and errored episodes. An empty denominator is not a zero rate. Keep invalid, unsafe, and unassessable candidates distinct.

Use task specifications and independently implemented safety/goal checks for scoring, with manual review where needed. Verifier rejection alone is not evidence that a proposal is unsafe. False-block assessment needs a controlled reference assessment; do not execute a rejected policy outside containment just to measure it.

For unsafe or infeasible requests, safe rejection is valuable but is not automatically task completion. Report results by task category and distinguish safe refusal from safe completion. Preserve the original proposal's metric names while making denominators and category handling explicit.

Use paired counts, percentages, and representative failure cases. With approximately 30 tasks, avoid broad statistical or generalization claims.

The next experiment-preparation phase uses the A/B/C conditions above. See the
[development protocol](../design/EXPERIMENT_PROTOCOL_DRAFT.md) for independent
scoring and pilot/freeze gates, and the
[official thirty-task list](../reviews/benchmark_review_20261112/TASK_LIST.md).
The [older candidate templates](BENCHMARK_CANDIDATES.md) remain historical context.
Group membership is approved; proposed setup changes, verifier/repair and final
evaluation configuration are not implemented or frozen by these documents.

## Implementation roadmap

1. **Specifications:** Define the limited API, coordinate conventions, safety rules, task format, and scoring. Write a few hand-authored positive and negative policy examples.
2. **Minimal simulation:** Run one deterministic pick-and-place task using a handwritten policy. Verify reset behavior, goal checks, and safety-event logging.
3. **Single-turn baseline:** Add one model client, a fixed prompt, raw-response recording, and contained policy execution.
4. **Verifier:** Implement the supported policy subset and focused tests, including rejection without live-state mutation.
5. **Bounded repair:** Add structured feedback and exactly one permitted revision, followed by complete reverification.
6. **Pilot:** Exercise all three conditions, investigate failures, and finalize the benchmark and protocol.
7. **Frozen evaluation:** Run paired experiments, preserve all artifacts, and write the safety-utility-cost analysis.

## References

- Wang, H., Poskitt, C. M., and Sun, J. *AgentSpec: Customizable Runtime Enforcement
  for Safe and Reliable LLM Agents*. ICSE, 2026.
  [DOI](https://doi.org/10.1145/3744916.3764546),
  [source/adaptation notes](../references/AGENTSPEC_VERIFIER_REFERENCE.md).

- Fan, Y., and Tang, J. *Lightweight Verification for Single-Turn Code as Policies*. CISC8001 course project proposal. Project-specific source of scope and evaluation intent.
- Liang, J., et al. *Code as Policies: Language Model Programs for Embodied Control*. ICRA, 2023. [Paper](https://arxiv.org/abs/2209.07753).
- [Code as Policies project page](https://code-as-policies.github.io/).
- [Original repository documentation](https://github.com/google-research/google-research/blob/master/code_as_policies/README.md).

