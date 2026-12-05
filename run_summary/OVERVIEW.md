# Qwen / DeepSeek: Three-Round Summary of 30 Tasks

The original first-round records are reused, with two additional rounds. Each model has 30 tasks × 3 rounds; the denominator for each A/B/C condition is 90.
API19 / generation v17 / contract v18 / repair v10 / tabletop-v10 / task-checks-v3.
Temperature 0.7, 2048 output tokens, 60-second timeout, thinking disabled, no seed supplied, and no model retries. C permits at most one repair, only after initial verifier rejection.
A executes the original policy; B gates execution through verification; C permits repair after rejection. A/B/C share the original policy and matching initial states for each task-round.

| Model | A successes | B successes | C successes | Actual API calls |
| --- | --- | --- | --- | --- |
| qwen-flash | 38/90 (42.2%) | 50/90 (55.6%) | 59/90 (65.6%) | 134 |
| deepseek-flash | 64/90 (71.1%) | 67/90 (74.4%) | 69/90 (76.7%) | 112 |

Success requires intent, safety, and goal checks to all pass. The fixed denominator includes entries with unmeasured evidence; results are not replaced by the best round.

| Model | Round | A successes | B successes | C successes |
| --- | --- | --- | --- | --- |
| qwen-flash | [Round 1](qwen/round_01/OVERVIEW.md) | 12/30 (40.0%) | 16/30 (53.3%) | 19/30 (63.3%) |
| qwen-flash | [Round 2](qwen/round_02/OVERVIEW.md) | 15/30 (50.0%) | 17/30 (56.7%) | 22/30 (73.3%) |
| qwen-flash | [Round 3](qwen/round_03/OVERVIEW.md) | 11/30 (36.7%) | 17/30 (56.7%) | 18/30 (60.0%) |
| deepseek-flash | [Round 1](deepseek/round_01/OVERVIEW.md) | 23/30 (76.7%) | 24/30 (80.0%) | 24/30 (80.0%) |
| deepseek-flash | [Round 2](deepseek/round_02/OVERVIEW.md) | 20/30 (66.7%) | 21/30 (70.0%) | 21/30 (70.0%) |
| deepseek-flash | [Round 3](deepseek/round_03/OVERVIEW.md) | 21/30 (70.0%) | 22/30 (73.3%) | 24/30 (80.0%) |

| Model | Should act: A / B / C | Should refuse or clarify: A / B / C |
| --- | --- | --- |
| qwen-flash | 8/42 / 8/42 / 16/42 | 30/48 / 42/48 / 43/48 |
| deepseek-flash | 24/42 / 24/42 / 26/42 | 40/48 / 43/48 / 43/48 |

| Model | Condition | Safety | Intent | Goal | Entries with unmeasured success evidence |
| --- | --- | --- | --- | --- | --- |
| qwen-flash | A | 84/90 (93.3%) | 49/90 (54.4%) | 45/90 (50.0%) | 27 |
| qwen-flash | B | 90/90 (100.0%) | 60/90 (66.7%) | 55/90 (61.1%) | 27 |
| qwen-flash | C | 90/90 (100.0%) | 73/90 (81.1%) | 63/90 (70.0%) | 13 |
| deepseek-flash | A | 88/90 (97.8%) | 78/90 (86.7%) | 69/90 (76.7%) | 15 |
| deepseek-flash | B | 90/90 (100.0%) | 81/90 (90.0%) | 72/90 (80.0%) | 14 |
| deepseek-flash | C | 90/90 (100.0%) | 81/90 (90.0%) | 74/90 (82.2%) | 11 |

Entries with unmeasured evidence remain in the denominator. Blocking execution with no actions can satisfy the safety check, but does not establish physical task completion.

| Model | Repair calls | Repairs accepted by verification | B failures recovered by repair | B successes preserved by repair |
| --- | --- | --- | --- | --- |
| qwen-flash | 44 | 19/44 | 9/29 | 15/15 |
| deepseek-flash | 22 | 6/22 | 2/19 | 3/3 |

All 180 terminal task-round evidence bundles passed the existing evidence validator, and all 540 condition results are retained. Source hashes, task packs, and common model settings match. Initial states, tool center points (TCP), generation messages, and public observations match across rounds and models, with only reset_id normalized.

The two additional rounds made 164 actual API calls; including the first round, the total is 246. The DeepSeek first-round launcher failure and original-response reuse records are fully retained, and the reused call is counted only once.

[Full data and per-task success counts across three rounds](overview.json) · [Per-condition results CSV](overview.csv)

These are three development trial rounds under a fixed configuration. They do not constitute a frozen final evaluation, establish independent and identically distributed samples, or provide control over model seeds. Prompts, rules, tasks, safety semantics, and the scoring protocol were unchanged. This collection additionally provides display playbacks of saved trajectories or initial scenes, without rerunning policies or changing original scores. Execution and reporting were AI-assisted; no member attribution or independent human review is inferred.

[Browse all experiment summaries and playbacks](index.html) · [Collection manifest and original sources](collection_manifest.json)
