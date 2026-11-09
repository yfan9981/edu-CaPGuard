# Physical policy v2 development revision

2026-11-09. The user authorized a wider coordinate language and a new baseline
development run, retaining inspectable playback. This is an explicitly adapted
pilot after the v1 language failure, not an untouched final evaluation.

API/prompt/control versions are physical-policy-api-v2,
physical-policy-prompt-v2 and physical-policy-controls-v2. The original v1 prompt,
contract, failed source and run are retained; v1 replay selects v1 semantics.
No new model retry or repair loop is added. One fresh generation is authorized
for this revised development baseline. Recorded/fake diagnostic runs are separate.

The v1 helper language and budgets remain, with two additions:

- Literal indices 0, 1, 2 can read a list/tuple value of exactly three finite
  non-boolean numbers. The interpreter represents tuples as JSON lists. No
  mutation, slices, negative/dynamic indices, dictionary/string indexing or
  nested arbitrary objects. Runtime type/length failures stop before the next action.
- Binary scalar addition, subtraction, multiplication and division. Operands and
  results must be finite non-boolean numbers with absolute value <=1e6. No
  string/list operations, power/modulo, division by zero or nonfinite overflow.

All expressions are structurally validated over the whole source; runtime values
are checked inside the isolated interpreter. Existing API domain checks remain
independent. Imports, attributes, unbounded control flow and host capabilities
remain unavailable. The existing Docker containment and global action/API/step/
time budgets are unchanged. No experimental semantic verifier is added.

Any controller/metadata additions, diagnostics and real run evidence are recorded
below as development, without changing original task/safety scoring or presenting
handwritten source as model-generated. No physical success is guaranteed by syntax.

## Corrected held-motion phase boundary

The v1 bridge's target-height heuristic could label the first upward move as
transfer and demand 80 mm rise before lifting had begun. V2 determines whether a
held waypoint changes XY from the actual TCP (2 mm convergence tolerance).
Vertical upward moves are lift; vertical downward moves are release. They check
continued two-pad contact. Lateral moves are transfer and require actual ball
rise >=80 mm before and after each physics step as before. This fixes controller
phase sequencing; it does not change collision labels, accepted thresholds,
protected objects, physics/motor settings, independent goals or budgets.
V1 execution/replay retains its original heuristic.

`move_tcp` remains one waypoint with no hidden stages, rescue or retry. No
extra language features, loops or model tools were needed after coordinate
indexing and finite scalar arithmetic. Development results live in a separate
handoff file so this contract can remain fixed while collecting new evidence.
