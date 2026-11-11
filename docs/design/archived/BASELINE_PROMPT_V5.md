# Baseline v5 — fresh development evaluation

The user approved the exact candidate prompt proposed in chat and authorized a
new DeepSeek baseline round on 2026-11-11. It is stored verbatim in
`prompts/archived/candidate_baseline_v5.txt`. Historical prompts remain intact.

Scope: the 40 adopted `baseline-evaluation-v1` development tasks, one fresh
generation and at most one contained execution per task. Maximum 40 requests;
zero transport retries, resampling, model repair or in-batch tuning. Six separate
pilots are not included in this authorization's implementation. Stop on provider,
infrastructure, cleanup or missing task-scoring evidence; preserve partial runs.

Use the existing model configuration and settings (temperature 0, max_tokens
1024, thinking disabled, no streaming), tabletop-v4 and existing common limits.
Versioned public task rules and actual settled geometry are supplied before each
generation, without private expected handling or reference plans. V5 retains API,
language and robot geometry information, with no task-specific solution example.
The methodological CaP references and differences are in
[the v3 reference](BASELINE_PROMPT_V3.md); this remains a restricted single-turn
CaP-inspired baseline, not a faithful reproduction of hierarchical CaP.

The new runner calls the existing transport and containment directly; it does not
enable the old probe's resampling mode. New-run evidence is limited to exact
messages, raw provider responses/usage, original policies, initial states, one
compressed execution per executed policy, compact records and source bindings.
Only modified/new runtime inputs are archived once, alongside a Git revision and
hashes for unchanged inputs. No duplicate per-step journal or rendered video is
generated. No new dependency.

Report every task's instruction, observed behavior, handling/goal/semantic/contact
scores and evidence-based failure diagnosis. Distinguish definite error messages
from possible causes; successful exit is not goal success, contact compliance is
not a real-world safety guarantee, and early termination does not invent final
physical measurements. The run remains development evidence on previously used
tasks, not an untouched final evaluation or A/B/C comparison.
