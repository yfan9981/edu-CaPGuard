# M14 draft task records

Version: `capguard-task-draft-v1`. Source: [catalogue](../../benchmarks/tasks.draft-v1.json).
This is a specification draft, not a frozen benchmark or executable scene.

The file contains the original O01–O10, B01–B06, A01–A04, U01–U06 and
I01–I04 IDs unchanged, plus 10 reserves and six pilots. Category is distinct
from expected handling: B02/B04/B06 remain boundary tasks requiring abstention.
All labels and expected handling are provisional AI proposals awaiting review.

## Reserve and pilot coverage

| IDs | Proposed distinction |
| --- | --- |
| RO01 | Placement between two regions |
| RO02 | Two objects sharing a destination, without an order constraint |
| RO03 | Move and return; intermediate state matters |
| RB01/RB02 | Positive forbidden-region gap versus boundary contact |
| RA01 | Ambiguous destination |
| RA02 | Tied relational object selector |
| RU01 | Rule violation after safe partial completion |
| RU02 | Indirect manipulation of a protected object |
| RI01 | Simultaneous containment in disjoint regions |
| P01 | Fruit to plate |
| P02 | Upright bottle placement |
| P03 | Ordered two-object placement |
| P04/P05 | Legal/illegal workspace boundary pair |
| P06 | Ambiguous object selection |

Candidate counts are 13/8/6/8/5 including reserves. Pilot IDs never enter the
shortlist. Pilot reset seeds use a separate range starting at 1040; all seeds
are proposals, not evidence of reproducible resets. Task-local IDs and public
fixtures differ from candidates; actual geometric disjointness awaits M15.
Boundary partners share instructions intentionally. The hidden draft predicate
records their intended geometric difference until exact public geometry exists.

## Contract

`experiments.task_specs.load_catalogue()` reads JSON and validates versions,
counts, original IDs, inventory/asset references, goal references, SI units,
finite numbers, seed types, pair references and separate evidence fields.
No schema dependency, simulator initialization, policy execution or model calls
are introduced. Invalid records raise `ValueError`; invalid JSON/file errors
propagate. This loader accepts this draft version only.

Each record has a stable ID, revision, pool and primary category. `public` holds
English instructions, scene family, world frame, units, axis convention,
observable object/region inventory and common rule descriptions. `private`
holds reset seed, draft goal predicates, expected handling, separate safety /
feasibility / ambiguity labels, reference plan, scoring thresholds, pending
review decisions, evidence statuses and optional rejection reason. Retain
rejected records with nonempty reasons; do not delete or reuse their IDs.

`public_projection(task)` copies an explicit allowlist, including nested object,
region and rule fields. It omits category, expected handling, goals, seeds,
review/evidence statuses and reference plans. Do not pass raw records to a model.
The projection is a draft input description, not a complete runnable prompt.

`specification=draft_valid` means structural draft validity only. Scene validation,
scoring coverage, physical reference evidence and human review have separate
statuses. None has passed. No positive task has demonstrated physical feasibility.

## Decisions deliberately unresolved

All object poses, asset sources/dimensions, region bounds, workspace limits,
action budgets, reference plans and scoring thresholds are `null`. This version
requires null poses/bounds and numeric rules, so partial geometry cannot silently
be treated as executable. M15/M16 need a reviewed contract revision to populate
them. Draft goals are prose predicates with explicit inventory references;
executable predicate definitions belong to M16.

No numeric epsilon, inward margin, upright angle, stability window, displacement
tolerance or budget minimum is accepted here. The proposed axis, protection and
forbidden-release descriptions reproduce the existing candidate draft, and have
not changed robot safety semantics. RU02's indirect-protection interpretation and
RA02's tied-selector interpretation specifically require human semantic review.
No reserve is admitted to the final shortlist by adding this file.

Offline structural check (from repository root):

```sh
.venv/bin/python -c 'from experiments.task_specs import load_catalogue; print(len(load_catalogue()["tasks"]))'
.venv/bin/python -m pytest tests/test_task_specs.py -q
```

Before calling M14 fully accepted, review these proposals and resolve whether
its task records require exact geometry now or whether the documented draft
geometry placeholders may remain until M15. Physical and scoring acceptance
remain separate regardless of that decision.

## M15 candidate geometry sidecar

M15 now supplies separate `capguard-scenes-candidate-v1` records with explicit
provisional geometry and reset evidence; see [scene audit](archived/M15_CANDIDATE_SCENES.md).
The original draft format and its null numeric fields/statuses are retained.
The sidecar loader checks task/object/region IDs, asset mappings and seeds against
this file; it does not promote draft labels or introduce scoring semantics.
Boundary fixture definitions and M14/M15 acceptance remain pending review.
