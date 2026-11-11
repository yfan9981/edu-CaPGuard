# Authorized development configuration probe v2

On 2026-11-10 the user authorized a fresh DeepSeek probe of all 40 non-pilot
candidate/reserve tasks, with at most three total calls per task when repeats
are needed (maximum 120 calls). This supersedes the earlier exhausted 40-call
allowance for this new batch only. It is development diagnosis, not final
benchmark evaluation or a verifier comparison.

Use the existing DeepSeek provider/settings, fixed tabletop-v4 motion, unchanged
scene/task/scoring/containment and common budgets. Versioned public prompt
`prompts/archived/candidate_configuration_v2.txt` documents held-transfer interpolation,
fixed IK/torques and measured Panda geometry, including validated 65 mm bottle
grasp/placement height. This explicitly incorporates prior development evidence;
it is not an untouched evaluation prompt. No private task labels enter prompts.

A completed explicit abstention or normal completion without a scored failure
ends that task's sampling. Other failures receive a fresh independent generation,
up to three total attempts. Exact same prompt/settings/initial state each time;
no history, failure feedback or model repair. Unknown scoring alone never causes
a retry. Temperature zero does not guarantee independent or reproducible samples.
All attempts, including duplicates/failures, are retained. No best-of-three task
success rate is claimed. Stop on provider account/configuration or infrastructure
errors rather than spend the remaining budget blindly. There is no resume mode.

Freeze and hash relevant sources before paid calls. Persist each call intent
before sending, save original sanitized generation, usage/time when available,
policy, execution and raw trace. Keep previous batches unchanged. Diagnosis must
distinguish observed error from causal inference: failure alone does not prove
configuration inadequacy. Confirm geometry/controller causes with saved numeric
trace or isolated trusted diagnostics. Whole-goal results remain unknown where
an adopted scorer is absent; physical safety remains unknown. Report per-task
attempt counts/statuses, explicit abstention, scored goal where available,
observed failure, suspected cause and limits. Count missing usage separately.
