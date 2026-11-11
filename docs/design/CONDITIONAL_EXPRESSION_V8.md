# Conditional expressions: API v8 / prompt v12

This revision introduced API v8 with [prompt v12](../../prompts/archived/candidate_baseline_v12.txt).
Current manual checks use [prompt v13](../../prompts/candidate_baseline_v13.txt),
which adds object-name matching guidance without changing API v8. API v8
inherits [workflow, packages and containment v4](archived/WORKFLOW_POLICY_V4.md),
[perception v5](archived/PERCEPTION_POLICY_V5.md),
[physical pick-and-place v6](archived/MANIPULATION_API_V6.md),
[string operations v7](archived/STRING_POLICY_V7.md) and the
[public context schema clarification](archived/CONTEXT_PROMPT_V11.md).
These archived notes retain the underlying definitions; their original default
selection statements are historical. See the [development guide](../DEVELOPMENT.md)
for current and historical runner selections.

User authorized adding Python conditional expressions (`a if condition else b`).
API v8 extends API v7 only by allowing `ast.IfExp`. The complete AST is still
validated, including the condition and both branches. Existing instrumentation
visits branch children, so helper/API calls retain their common budgets and
terminal error behavior. Python compilation in the isolated worker preserves
normal lazy branch evaluation. No generated code runs in the development process.

API v4–v7 retain rejection of this syntax. At introduction, manual checks defaulted
to API v8 and prompt v12; v12 remains selectable explicitly through `prepare_task`.
Prompt v12 includes the v11 public schema clarification. Physical APIs, controller,
task definitions, scoring, containment/image and execution limits are unchanged.
All future paired conditions must use the same API/prompt selection. Historical
runs remain bound to their saved inputs; this change does not rerun or relabel them.

Tests cover old-version rejection, forbidden constructs in either branch,
API/prompt pairing, and lazy evaluation in the pinned Docker worker using trusted
fixed test policies. No model calls or historical policy executions are needed.

## Prompt v13: object-name matching (2026-11-11)

User requested guidance after O07 incorrectly treated the observed `white_plate`
as a missing plate. Prompt v13 asks policies to match the core object type
("white plate" / `white_plate` is a plate), resolve references using detected IDs
and object info, and pass the exact detected ID to APIs. Explicit requested
attributes and ambiguity handling still apply. Only this guidance is added;
the v12 prompt bytes and saved experiments are retained. This is a development
prompt revision, not evidence that future generated policies will comply.
