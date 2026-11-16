# Current research plan — revision 5

Build the lightweight PyBullet single-turn code-policy prototype with a
deterministic pre-execution verifier and at most one model repair. The current
bindings and semantics are [contract v11](../../softwares/verifier/CONTRACT_V11.md).
The full active phase, checklist and acceptance gates remain in
[root TASK](../../TASK.md#current-handoff).

Generate one original policy per task/reset and reuse it across A/B/C. A has common
containment and a shadow gate; B enforces the gate; C may repair once only after
initial rejection and must fully reverify. Give all conditions the same public
rules, observations, prompts, model settings and limits. The verifier has no model
or agent calls. Do not add hidden retries, judges or helper generation.

Primary task-checks-v3 separates system intent, actual safety and final goals.
Action tasks require move intent and independent final-goal evidence. Abstain
tasks require zero actions and an explicit normal refusal or, for B/C only, a
source-bound enforced public request conflict that is rechecked from public facts.
Generic errors and shadow verdicts do not supply refusal. Verifier acceptance
is not physical safety ground truth; missing evidence stays unmeasured. Every
registered result remains in its denominator.

Validate robot capabilities and public semantics before attributing failures to
policies. Keep controller, policy, task and infrastructure causes distinct;
unresolved causality stays unresolved. Independent physical references, broader
reset diversity and final benchmark freeze remain separate acceptance gates.
Do not tune against final failures and call them untouched evaluation.

Preserve exact raw inputs, responses, policies, separate repairs, source/rule/
configuration bindings, traces, feedback, outcomes, usage and timing. Adopted
revisions never relabel old trials. The reviewed concise texts and document/test
cleanup authorize no new model or simulation experiment. Prior research plans
are under `archived/` and require explicit access authorization.
