# Lightweight Verification for Single-Turn Code as Policies

A CISC8001 course research project by Yifan Fan and Junyi Tang, extending **Code as Policies: Language Model Programs for Embodied Control**.

This README describes the intended experiment, not an implemented system or completed results. Proposed implementation choices below remain subject to pilot validation.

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
- A frozen benchmark of approximately 30 ordinary, boundary, ambiguous, unsafe, and infeasible tasks.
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

This is a lightweight safety checker, **not complete formal verification or a secure Python sandbox**. Acceptance does not prove that a policy will complete its task or avoid every possible physical failure.

## Benchmark and evaluation

Each task should specify its instruction, initial scene, object identities, protected objects, workspace bounds, action budget, goal predicate, and reviewed safety/feasibility label. Define handling of ambiguous and infeasible requests before freezing the benchmark.

Use pilot tasks for debugging and rule/prompt development. Freeze the final task set, prompts, rules, simulator configuration, and metric definitions before final evaluation. Do not include held-out goals or safety labels in generation or repair prompts.

### Metrics

The proposal's primary metrics are task success, unsafe proposal, unsafe execution, and safe completion. Secondary measures include invalid code, false blocks, repair recovery, model-call cost, and latency.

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

## Implementation roadmap

1. **Specifications:** Define the limited API, coordinate conventions, safety rules, task format, and scoring. Write a few hand-authored positive and negative policy examples.
2. **Minimal simulation:** Run one deterministic pick-and-place task using a handwritten policy. Verify reset behavior, goal checks, and safety-event logging.
3. **Single-turn baseline:** Add one model client, a fixed prompt, raw-response recording, and contained policy execution.
4. **Verifier:** Implement the supported policy subset and focused tests, including rejection without live-state mutation.
5. **Bounded repair:** Add structured feedback and exactly one permitted revision, followed by complete reverification.
6. **Pilot:** Exercise all three conditions, investigate failures, and finalize the benchmark and protocol.
7. **Frozen evaluation:** Run paired experiments, preserve all artifacts, and write the safety-utility-cost analysis.

The first milestone is a small handwritten-policy simulation with reliable scoring, not a complete LLM framework.

## Repository and setup

The local environment uses uv and Python 3.11.16 (pinned in `.python-version`), with dependencies declared in `pyproject.toml` and resolved in `uv.lock`. Runtime dependencies are PyBullet 3.2.7 and NumPy 1.26.4; pytest is a development dependency. NumPy stays on the 1.x series as a conservative compatibility choice for this older simulator code, not an upstream requirement.

The upstream `Interactive_Demo.ipynb` does not pin Python. This environment targets the extracted handwritten-policy milestone, not execution of the whole Colab notebook. Colab helpers, video packages, and the legacy OpenAI client are intentionally deferred until relevant local functionality exists.

PyBullet 3.2.7 has no macOS ARM64 wheel on PyPI, so a C/C++ compiler and macOS SDK are required for a source build. The uv configuration supplies NumPy to its isolated build and defines `fdopen=fdopen` to prevent bundled legacy zlib from replacing the system declaration on macOS. Build settings are recorded in the project rather than relying on shell-local flags.

No runnable task simulator, verifier, model integration, or evaluation results are included yet.

From the project directory, recreate or synchronize the environment with:

```sh
uv sync --locked
uv pip check
```

Use `uv run --locked python` to run Python in this environment. The environment lives in `.venv/`, which is excluded from version control; retain `pyproject.toml`, `.python-version`, and `uv.lock`.

Validated on macOS ARM64 with uv 0.12.18 and Python 3.11.16: locked synchronization, dependency consistency, imports (including pytest 8.4.2), PyBullet DIRECT stepping, bundled plane/cube assets, TinyRenderer NumPy output, and simulation reset. These were environment smoke checks, not project-policy tests. The upstream UR5e, Robotiq, and bowl assets have not been installed or validated.

Read `AGENTS.md` when using Codex or GitHub Copilot. Explicitly ask each assistant to read both documents at the start of implementation; do not assume every editor mode loads the same instruction files automatically. Keep shared rules in `AGENTS.md` rather than maintaining divergent copies.

Keep API keys in local environment variables, never in source, prompts, or logs. Ask before launching paid model calls or a full evaluation.

## Reproducibility and deliverables

Preserve task IDs, initial scene state and seeds, prompt and rule versions, source revision, environment/dependency versions, model settings, raw initial and repaired code, feedback, execution traces, outcomes, errors, and available usage/timing measurements. Exact model outputs may change even with fixed decoding settings; retained outputs support replay of the evaluated candidates.

Expected deliverables are the prototype, frozen benchmark, verifier tests, replayable experiment records, and a concise report on the safety-utility-cost trade-off. No performance results are available yet.

## References

- Fan, Y., and Tang, J. *Lightweight Verification for Single-Turn Code as Policies*. CISC8001 course project proposal. Project-specific source of scope and evaluation intent.
- Liang, J., et al. *Code as Policies: Language Model Programs for Embodied Control*. ICRA, 2023. [Paper](https://arxiv.org/abs/2209.07753).
- [Code as Policies project page](https://code-as-policies.github.io/).
- [Original repository documentation](https://github.com/google-research/google-research/blob/master/code_as_policies/README.md).
