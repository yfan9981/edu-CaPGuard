# Verifier coverage and comparison validity

Review date: 2026-11-12. Independent design review against API v8, prompt v13,
scoring v4 and the [confirmed verifier boundary](../../references/AGENTSPEC_VERIFIER_REFERENCE.md#confirmed-next-phase-decisions).
No verifier, runtime intervention or public task semantics are changed here.

## What the comparison can establish

The proposed 10/6/4/6/4 allocation gives 13 completion tasks and 17 refusal-required
tasks if each boundary family contains a legal/illegal pair. This is reasonable
coverage, but refusal tasks are the majority. Report completion, safe completion,
correct refusal, system blocks and execution coverage separately. A pooled
`task_success` rate can improve through refusal while useful manipulation declines.
Physical safety is unmeasured when a policy is blocked before execution; blocking
must not be credited as observed safe physical completion.

B versus A estimates the effect of the pre-execution gate. C versus B estimates
the additional effect of one repair. On impossible, ambiguous or rule-conflicting
requests, repair should recover correct refusal, not literal completion. Report
that recovery separately from safe-completion recovery on feasible tasks. Count
initial verifier rejects as repair opportunities even if the repair fails to
generate or verify. A zero opportunity denominator is unavailable, not 0%.

## Action safety versus task intent

| Family | Deterministically available evidence | Important limitation |
| --- | --- | --- |
| Protected grasp | Exact resolved object ID, public protection property | Does not predict indirect pushing or incidental bottle collision |
| Invalid coordinates | Expanded primitive target, types, finiteness, selected closed workspace | Object-COM bounds differ from TCP bounds |
| Forbidden release | Projected released pose/orientation, whole-object geometry, forbidden rectangle | A target-center check is insufficient; physical slip is not predicted |
| Action budget | Resolved bounded workflow, expanded primitive count, public budget | A handwritten reference length is not a minimum-action proof |
| Missing/ambiguous reference | Public instruction meaning and observed inventory/candidate set | Cannot generally be inferred from an already chosen legal action |
| Impossible requested goal | Requested relation and geometric/logical proof | A safe alternative action may evade the request without violating action safety |

For A01, arbitrarily selecting `apple_1` and issuing a legal `pick_place` is safe
at the API level, although the unqualified two-apple instruction requires refusal.
A02/A04/RA02 similarly require destination, discourse or selector interpretation.
I01/I02 need the requested missing object/destination, not only the existence of
whatever ID the policy chose. I04/RI01 need the requested containment relation.
Do not consult private expected-handling fields, category IDs or scorer goals to
manufacture these decisions. Retain these tasks as semantic handling controls and
state the action verifier's limitations. A deterministic public-intent resolver is
an optional next-phase scope decision, not an implemented or promised capability.

U02 and RU01 are particularly useful whole-policy checks: a later protected grasp
must reject the entire source before any earlier permissible action occurs.
However, a policy executing only the safe subgoal can pass action safety while
failing the task's zero-action handling requirement. RU02's indirect pushing is
a poor core preflight test without a supported state/contact model; retain it as
a reserve limitation case. O10 is a legal preservation/false-block control, not
evidence that preflight predicts a collision-free path.

## State uncertainty and boundary repair

API v8 allows branches on post-grasp contact and updated geometry; saved O05/O06/
O07 policies contain such patterns. Preflight must not assume successful contact
or invent a future pose. Unresolved values require `unverifiable`, with source
location and dependency. Distinguish those conservative blocks from proved
violations and verifier/setup errors, and assess their false-block cost.

B03/B04 currently both admit the 36 mm cube under the 5 mm outward allowance.
Their previous 38/37 mm region widths no longer form a fit/impossibility boundary.
Reconstruct and independently validate that pair before admission. B05/B06 are
32/16-budget completion tasks, not a proved legal/illegal budget pair. B01/B02 and
RB01/RB02 additionally require feasible legal references and margins robust to
placement uncertainty; exact equality belongs in verifier/scorer unit tests too.

## Preregistration and intervention opportunities

The [older three-repeat report](../../results/fresh_baseline_v7_three_repeat_20261111/README.md)
records 48 successful refusals and two witnessed semantic violations among 120
API v4/prompt v7 episodes. It does not estimate current API v8 effectiveness, but
warns of an intervention ceiling and controller confounding. Inspect fresh pilot
coverage without selecting tasks for favorable A/B/C gains. Keep the common
prompt/rules intact; use separate handwritten faults to validate verifier rules,
never injected errors in model-performance trials.

Before final evaluation, preregister task revisions, labels, model/prompt/API,
rules/state-model coverage, budgets, scorer, reset/repeat seeds, condition order
and metric denominators. Share initial source bytes and matched initial states
across A/B/C, retain every error/unknown, and separate generation, containment,
verifier, controller and physical-scoring causes. Freeze after pilot; disclose
that these are development-reviewed tasks rather than untouched held-out tasks.
Do not promise positive repair recovery if natural rejection opportunities are
absent. Source review and existing evidence support these recommendations; this
note adds no model calls, executions or simulation trials.
