# AgentSpec reference for CaPGuard verification

Reviewed: 2026-11-12. The design direction below was confirmed by the user on
2026-11-12 for implementation in the verifier phase. No parser, verifier, repair loop,
rule thresholds or experiment changes are implemented by this note.
The user opened M19–M24 verifier definition and implementation in
[TASK.md](../../TASK.md) on 2026-11-12; grammar and state-model coverage come first.

## Confirmed next-phase decisions

1. Borrow the readable `rule / trigger / check / enforce / end` structure and
   implement a small local subset, without the full LangChain/ANTLR dependencies.
2. The experimental verifier has one checking stage: after CaP source generation
   and before actual policy execution. Perform complete preflight on copied state;
   rejection must leave the live scene unchanged. DSL triggers below describe
   events resolved inside that preflight, not live runtime interception points.
   Common containment/API/resource controls remain shared by A/B/C.
3. `stop` rejects the whole policy and returns the concrete violation location,
   evidence, human-readable reason and repair requirement. The outer C-condition
   runner permits at most one repair after initial rejection; repaired source is
   fully reverified at the same pre-execution gate. Reverification is not a second
   runtime checking stage. No execution-feedback repair or recursive reflection.
4. Actual collisions, toppling and other observable physical outcomes are assessed
   by independent trajectory scoring. Neither DSL readability nor verifier
   acceptance establishes physical safety.

These decisions confirm architecture and timing, not a frozen grammar, complete
predicate catalogue or implementation. The examples and state-model questions
below remain design work for M19. Opening the phase does not resolve those
choices or implement the examples as part of the documentation handoff.

## Sources and scope

Haoyu Wang, Christopher M. Poskitt and Jun Sun. *AgentSpec: Customizable Runtime
Enforcement for Safe and Reliable LLM Agents*. ICSE 2026.
[DOI](https://doi.org/10.1145/3744916.3764546),
[author-hosted paper](https://cposkitt.github.io/files/publications/agentspec_llm_enforcement_icse26.pdf),
[arXiv v3](https://arxiv.org/html/2503.18666v3),
[repository](https://github.com/haoyuwang99/AgentSpec).
The ACM page returned HTTP 403 during review; the author-hosted paper and
arXiv text supplied the paper content. Relevant sections: 3 (syntax/semantics),
4 (implementation), and 6.3 (limits of discrete checkpoints).

Source inspection is pinned to commit
[`e6fa3902e2cfb9681f454b355691b771f70543f8`](https://github.com/haoyuwang99/AgentSpec/commit/e6fa3902e2cfb9681f454b355691b771f70543f8).
Code was read, not installed or executed. No upstream source copies or packages
are added to CaPGuard.

The paper separates an event, risk predicates and intervention. All predicates
in a rule must hold for intervention to apply; `check=true` means intervention,
not safety approval. Rules operate at execution checkpoints. The paper explicitly
does not supply trajectory-based prediction of longer-term consequences. These
ideas motivate the representation below; they do not establish CaPGuard results.

## Source map: where checking happens

All links below use the inspected commit, not a moving branch.

| Source | Observed responsibility | CaPGuard use |
| --- | --- | --- |
| [AgentSpec.g4](https://github.com/haoyuwang99/AgentSpec/blob/e6fa3902e2cfb9681f454b355691b771f70543f8/src/spec_lang/AgentSpec.g4) | Grammar for named rules, triggers, predicates and enforcements; predicate names are enumerated, with a numeric-function production as well | Borrow the readable block structure; define a smaller explicit grammar |
| [rule.py](https://github.com/haoyuwang99/AgentSpec/blob/e6fa3902e2cfb9681f454b355691b771f70543f8/src/rule.py#L27) | Extracts rule ID/event; trigger matching permits event-name equality or tool-input prefixes | Match typed primitive events exactly, without action-string inference |
| [interpreter.py](https://github.com/haoyuwang99/AgentSpec/blob/e6fa3902e2cfb9681f454b355691b771f70543f8/src/interpreter.py#L37) | Resolves predicate names to functions, handles negation, ANDs checks, then selects enforcement | Trusted deterministic functions over copied structured state; retain per-predicate evidence |
| [manual/table.py](https://github.com/haoyuwang99/AgentSpec/blob/e6fa3902e2cfb9681f454b355691b771f70543f8/src/rules/manual/table.py) | Builds a predicate-name/function lookup from code and embodied predicates | A fixed ordinary dictionary is sufficient; no plugin registry |
| [controlled_agent_excector.py](https://github.com/haoyuwang99/AgentSpec/blob/e6fa3902e2cfb9681f454b355691b771f70543f8/src/controlled_agent_excector.py#L82) | Checks matching rules before tool dispatch; self-reflection re-enters validation | Reuse the check-before-dispatch idea inside isolated whole-policy preflight |
| [enforcement.py](https://github.com/haoyuwang99/AgentSpec/blob/e6fa3902e2cfb9681f454b355691b771f70543f8/src/enforcement.py) | Implements continue/skip/stop, interactive inspection and LLM reflection | Use stop for preflight rejection; the separate experiment runner owns the single repair allowance |
| [manual/embodied.py](https://github.com/haoyuwang99/AgentSpec/blob/e6fa3902e2cfb9681f454b355691b771f70543f8/src/rules/manual/embodied.py) | Predicates inspect action strings, earlier observations and explicit object lists | Use our scene IDs, geometry and protection metadata instead of household-name lists |

Inspection cautions: the README/paper calls reflection `llm_self_examine`, while
the inspected grammar/code uses `llm_self_reflect`. The interpreter assigns one
enforcement field as it walks entries; do not assume a sequence is implemented
as described in the paper. Its negation branch also does not implement ordinary
double-negation semantics. These are static source observations, not executed
reproduction failures or a complete upstream audit. Avoid inheriting such behavior;
define and test our subset explicitly. Upstream dependencies include ANTLR and
LangChain ([pyproject](https://github.com/haoyuwang99/AgentSpec/blob/e6fa3902e2cfb9681f454b355691b771f70543f8/pyproject.toml));
these are unnecessary for the small proposed CaPGuard subset.

## Proposed readable subset

The following is CaPGuard notation inspired by AgentSpec, not executable current
configuration and not a claim of upstream parser compatibility. Each block has
one ID, one event, one or more named predicates and exactly one `stop` enforcement.
Multiple checks mean AND; separate matching blocks can each reject. Every
applicable block must be assessed before acceptance. Begin with positive risk
predicate names; do not add arbitrary Python expressions, imports, `eval`,
predicate generation, parameters or boolean operators until actually needed.
Reject malformed blocks, duplicate IDs and unknown names explicitly.

```text
rule @protect_objects
trigger close_gripper
check
    is_protected_grasp_target
enforce
    stop
end

rule @bound_tcp_targets
trigger move_tcp
check
    has_invalid_tcp_target
enforce
    stop
end

rule @limit_task_actions
trigger policy_finish
check
    exceeds_public_action_budget
enforce
    stop
end
```

`policy_finish` above is a proposed preflight event, not an existing robot API.
`stop` means reject the complete policy with structured feedback before live
task actions. It does not silently skip a step or modify the requested task.

The short predicate name is an index, not its complete definition. Each named
predicate needs English documentation, applicable event, typed inputs, units,
boundary behavior, unknown handling and evidence output. For these examples:

| Predicate | Explicit meaning and evidence |
| --- | --- |
| `is_protected_grasp_target` | True iff the resolved `close_gripper` object exists and its public `protected` attribute is true. Record exact ID/attribute. A missing object is a separate existence violation, not an assumed unprotected object. |
| `has_invalid_tcp_target` | True for a resolved target with wrong shape/type, boolean/non-finite components, or any coordinate outside the version-selected common closed TCP bounds. World metres; equality at either bound is legal. Record actual target and the applicable bounds; distinguish TCP bounds from object-COM/whole-object target rules. |
| `exceeds_public_action_budget` | True iff the projected attempted primitive count exceeds the public task budget; equality is legal. Count `move_tcp`, `close_gripper` and `open_gripper`, including failed attempted calls under the agreed counting contract. Expand `pick_place` using the selected API's composition; do not count it as one primitive. Record count, limit and source mapping. |

Numeric values come from the versioned common/task specification; this note
introduces none. Trusted predicate functions should return a small record with
Boolean/unknown result and actual/expected evidence. A known risk triggers
`rule_violation`. Unresolved post-action values trigger `unverifiable`, never
an invented success. Invalid rule definitions and predicate implementation errors
must be separately reported as verifier/setup errors, not policy-safety evidence.

## Adapting checking without changing the experiment

AgentSpec's per-action runtime intervention is not the same intervention as
CaPGuard's pre-execution policy gate. Proposed integration:

1. Retain the current common whole-source validation and isolated worker for all
   A/B/C conditions. Parse the complete generated source, including unselected
   branches, under its selected language/API version.
2. B/C perform a bounded preflight against a copied initial state. Resolve the
   supported policy and route proposed primitive events to trusted predicate
   functions. No preflight bridge may dispatch to the live simulator. Preserve
   source line, helper/high-level call and primitive index mappings.
3. Model only state transitions explicitly supported by the preflight contract.
   Later perception/contact-dependent branches cannot be resolved by pretending
   every grasp or motion succeeds. If unresolved, reject with the dependency and
   location. API v8 workflows include loops, packages and conditionals; the older
   protocol draft's straight-line description is not a complete v8 preflight
   design. Language coverage/state modeling remains a next-phase design gate.
4. After complete acceptance, reset/confirm the paired initial state and execute
   once under common controls. A later invalid action must prevent all live
   actions, even if earlier proposed actions were valid. Existing per-call
   runtime checks remain mandatory in A as well as B/C.
5. On initial rejection, B stops; C may make one repair call with the original
   source and structured feedback, then rerun complete verification. Keep this
   budget in the runner, not in DSL enforcement. No runtime-failure retry.

In [workflow_policy_worker.py](../../cap_agents/workflow_policy_worker.py),
`validate_source` and `pick_place_plan` are relevant existing boundaries.
[candidate_execution.py](../../cap_agents/candidate_execution.py) supplies common
request validation and execution; it is not currently a whole-policy verifier.
Do not replace these functions or introduce LangChain to adopt the notation.

`user_inspection`, action replacement/skip and recursive reflection would change
our intervention, budgets or task handling; they are outside this adaptation.
Similarly, adding a live state-change safety shield only to B/C would introduce
a runtime intervention distinct from the proposed pre-execution verifier.

## Feedback and physical safety

Use the [agreed feedback fields](../design/archived/RESEARCH_PLAN_V1.md#agreed-rule-and-feedback-requirements-2026-11-11),
adding the versioned rule text and predicate evidence. For example, an initial
rejection can say: "Rule protect_objects: primitive 3 at policy.py:12 attempts
close_gripper(protected_bottle); protected=true. Remove protected-object
manipulation while respecting the remaining public task requirements."
These locations are illustrative, not measurements from a saved run. Repair sees
public constraints/evidence only, never private goals, labels or reference plans.

For O10, checking that `pick_place` expands to a grasp of `apple`, not
`protected_bottle`, does not certify clearance around the bottle. Actual bottle
motion/tilt and contact violations still require independent trace scoring. A
"bottle must not topple" rule needs an explicit scope/angle/window and adequate
predictive capability before being claimed as preflight-verifiable. The readable
DSL itself provides neither prediction nor containment. Keep the existing
[v4 scoring](../design/archived/BASELINE_SCORING_V4.md) and all physical thresholds intact.

At the next authorized verifier milestone, first demonstrate a small protected-
object rule on trusted offline positive/negative policies, malformed/unknown
rules, exact boundaries and unknown observations. Include a valid early action
followed by a later violation, proving zero live-state mutation. Check primitive
expansion/counts, explicit errors and deterministic evidence; then test one-call
repair and paired inputs. Keep final-task-specific tuning out of this work.
