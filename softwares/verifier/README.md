# Lightweight verifier

Current contract: [v18](CONTRACT_V18.md). Current system prompt:
[v17 / API19](../../prompts/candidate_lightweight_v17.txt). Current repair instruction:
[v10](repair_prompt.v10.txt), with focused feedback v7, minimal edits and
explicit geometry/API shapes. No contact does not automatically imply lowering;
unknown hardware offsets must not be guessed. Generation exposes `grasp(id)` for one geometry-aware approach/close/lift and
primitive-owned libraries; public
safety rules, scoring and repair eligibility are unchanged. The shared controller is
tabletop-v10 with 10 mm path samples, smooth bottle transport, full-link/load
forbidden-column checks and the existing 960-step move budget;
historical tabletop-v7 retains 3 mm spacing.

## Workflow

Validate the entire policy before action, then check resolved API arguments and
bounded public constraints. Action policies may rehearse once in a separate reset
simulation. Reject must leave the live episode unchanged; incomplete physical
coverage stays review/unknown, not a safety certificate.

A receives common containment and a shadow verdict. B enforces deterministic
checking. C can repair once only after initial reject, using B's public diagnostics
and labelled isolated rehearsal evidence; full reverification is required.
Accept permits B/C execution; review stays blocked. Score actual safety and goals
independently, and retain unknown evidence and every registered denominator.

## Code map

| Files | Responsibility |
| --- | --- |
| `policy_v2.py`, `request_v2.py`, `snapshot.py` | Public rules, references and detached observations |
| `code_checks_v2.py`, `geometry_v2.py`, `preflight.py` | Deterministic source/argument/planning checks |
| `rehearsal.py` | Separate contained physical evidence |
| `runner_v2.py`, `repair_evidence.py` | Paired routing and bounded repair feedback |
| `scoring_v3.py`, `execution_checks.py` | Independent system handling, safety and goals |
| `replay_v2.py` | Version-aware source/input/feedback/outcome validation |

See the [development guide](../../docs/DEVELOPMENT.md) for current bindings and
focused checks. Historical v1 tests/documents are under `archived/` and excluded
from default collection. The previous implementation guide is
[README_PRE_V9.md](archived/README_PRE_V9.md). Reading historical resources needs
explicit authorization; their saved experiment bindings remain intact.
