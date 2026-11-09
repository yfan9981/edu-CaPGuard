# Baseline Robot (v1): scope and upstream review

Date: 2026-11-09. User-approved direction; implementation pending.
This is a development phase, not a frozen benchmark or a performance result.

## Proposal check

Read the repository's [original proposal](../references/CISC8001_Course_Project_Proposal.pdf),
page 1, Research Objective, Proposed Method, Evaluation Plan, and Scope and
Expected Contribution. Its SHA-256 is
`edb6e275e8804bddd0044522884f4adf71f55fbf52d2cf15368c82716c64e7ff`.

The proposal specifies a fixed prompt and limited API generating one Python
policy per task, three paired conditions, deterministic pre-execution checks,
and one bounded repair. It explicitly excludes recursive generation.
Therefore one response containing helper definitions and an entry point fits
the generation scope; additional model calls to fill undefined helpers do not.
Function composition is not itself recursive generation. Disallow recursive
function execution in this first implementation as a separate simplification.

The current physical ball-in-bowl scene is a development fixture. The proposal
describes blocks, bowls, protected objects and approximately 30 frozen tasks;
this one-ball example does not replace that benchmark or its safety labels.
Keep the accepted M6–M9 physical settings and scoring, including the known
release-impact safety failure. Do not tune those away during model integration.

## Upstream code inspection

Inspected the public [Interactive_Demo.ipynb](https://github.com/google-research/google-research/blob/71896d4b6816983672aa6999e2dc92a3cfe904e4/code_as_policies/Interactive_Demo.ipynb)
at commit `71896d4b6816983672aa6999e2dc92a3cfe904e4`, matching the earlier
[upstream audit](UPSTREAM_AUDIT.md). Downloaded notebook SHA-256:
`2306281e405b0642400c039dde01684fd200188821eb8cbf243d00b140d2eb72`.
Cells below use zero-based JSON indices. Inspected source only; did not run
the notebook, its installation cells, generated code or model calls.

- **Cell 5, `LMP.__call__`:** generates top-level code, calls
  `create_new_fs_from_code`, unconditionally updates `_variable_vars` with
  generated functions, then executes with the combined scope.
- **Cell 5, `FunctionParser` / `LMPFGen`:** parses calls and assignments,
  checks names against the available scope, calls `create_f_from_sig` for
  missing functions, recursively scans generated function bodies, and
  reconstructs parent functions with child functions available. This entails
  additional completion requests, rather than one complete response.
- **Cell 5, `LMP.build_prompt`:** substitutes the keys of `_variable_vars`
  into `{variable_vars_imports}`. This advertises available names, not all
  prior function source. With `maintain_session`, it also appends `exec_hist`.
- **Cell 21:** the tabletop UI sets `maintain_session=True`; the helper LMPs
  and function generator set it false. **False does not clear the function
  namespace.** New functions are retained by the unconditional update above.
  `clear_exec_hist()` only empties the text history.
- **Cell 23, `setup_LMP`:** creates a fresh `variable_vars` dictionary and
  shares it with the function generator and other LMPs. Calling this setup
  constructs new state; repeated calls on the same returned UI retain state.
- **Cell 5:** request loops retry rate-limit/connection errors; `exec_safe`
  uses string checks and Python `exec`. Neither behavior is adopted here:
  keep explicit call limits and the existing isolated-worker boundary.

These findings establish the interactive demo's behavior, not a claim that
every paper evaluation retained history. We do not infer benchmark reset
practices from this demo. No upstream executable code is copied in this phase.

## Selected generation and isolation contract

One initial DeepSeek request returns all helpers and the policy entry point
in one complete source artifact. Helpers may compose primitives and other
episode-local helpers. No undefined-function completion, recursive generation,
execution-time model tools, automatic correction or post-task model request.
This baseline phase has no repair; a later experimental condition may make
at most one repair request after initial verifier rejection and must reverify.

Every independent episode starts with the same versioned system prompt and
API, its own task instruction/initial observation, an empty helper namespace
and no conversation history. Expose only the fixed perception API and action
primitives, never historical generated tools or the handwritten M8 solution.
Archive generated helpers with the episode; never import, retrieve or execute
them in another episode. Reset both prompt state and worker namespace.
Later paired conditions reuse the exact initial source, including all helpers,
and identical initial simulator inputs; they do not regenerate per condition.

The system prompt must specify frames/units, API arguments and results,
failure semantics, permitted language, entry point, budgets and output format,
with small fixed syntax/composition examples rather than the complete target
task solution. Version the physical API and prompt separately from old v0.
The current relocation prompt and interpreter reject `def` and cannot be
relabelled as physical hierarchical execution without implementation changes.

Expose narrow serializable wrappers around trusted primitives. Keep robot
handles, callbacks, PyBullet, credentials and host resources out of generated
code. Freeze the exact signatures, language subset and numeric budgets in M10
before implementing them; this document does not invent unvalidated values.
Validate the whole source and helper call graph before dispatch, reject missing
helpers/cycles/unsupported constructs, and enforce global call/action limits
across helper boundaries. These common language/containment controls apply to
all later conditions; the experimental semantic verifier remains separate.
Do not promise collision freedom or rejection of every unsafe baseline action.

## Trace and human-readable report

Preserve exact messages, raw response, source/helper definitions, model and
decoding settings, prompt/API/task versions and hashes, source revision,
actual initial state, errors, available timing/usage, ordered execution events,
final state and independent outcome. Retain failed and interrupted episodes.
Missing measurements stay null with a reason. Never log API keys.

Record helper entry/exit and primitive call/result/error, parent call IDs,
arguments, timestamps, physics-step ranges and relevant state references.
Retain physical trajectory/contact observations and containment interventions.
Replay uses saved source and initial inputs with no generation request.

Generate a short `summary.md` deterministically from saved artifacts after
each task, including failures. This adds no model call and can be regenerated
offline. Include:

1. Task, run ID, generation/execution status and actual model identifier.
2. Helpers created and a compact ordered account of actions actually attempted,
   their arguments/results and links to matching event IDs.
3. Independent task success and safety observations as separate fields.
4. Failure/stop reason, incomplete or unknown evidence, available cost/latency,
   and links to source, full trace and replay inputs.

A report must distinguish source-level intended behavior from observed actions;
never claim an unexecuted function ran. For generation failure, report that no
policy executed. An interrupted trace yields a partial report, not success.
Use a short action account with references to the full trace instead of dumping
every physics step into the report.

The report is an execution account, not hidden chain-of-thought. Existing raw
responses remain available. Any provider-exposed reasoning retained in future
must be labelled model self-report, not execution evidence or a complete
internal reasoning record. No extra narrative response schema is required for
this phase; keep extraction simple.
