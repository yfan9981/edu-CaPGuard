# Development region scoring v3

Authorized on 2026-11-11 after O07 manual inspection. This is a development
revision informed by observed failures, not untouched final evaluation evidence.
The user confirmed that 5 mm means an outward allowance, not an inward margin.

`baseline-evaluation-v3` inherits [v2 contact rules](BASELINE_SCORING_V2.md).
For whole-object placement into a marked target region, each analytic XY extent
may extend up to 0.005 m beyond the region: `min >= lower - .005` and
`max <= upper + .005`. Equality passes; no numerical epsilon is added.
The condition holds throughout the final 120-frame stable window and applies to
intermediate region placements required by ordered/swap goals, including O05.
It does not change bowl/plate interiors (1 mm inward margin), COM-only markers,
forbidden-region intersections, relative separation, support, release, upright,
preservation, contact safety or common execution/workspace limits.
Narrow-fit region pairs such as B03/B04 must be reviewed under this revision:
their earlier 1 mm-margin distinctions are not assumed to survive the allowance.

New manual checks select v3 explicitly. Their saved `evaluation_data` carries
the scoring revision, and `get_task_context()` exposes
`marked_region_tolerance_m: 0.005` and the revised public wording. The prompt
text/API/image remain v13/v8/the existing pinned image. Historical inputs default
to their original public rules. The base evaluation-data/record contract remains
v1; the primary score is explicitly versioned in `summary.json` and
`scoring-v3/result.json`. Historical v1/v2 selections retain their outcomes and
original reason strings.

V3 `evaluation.reason` lists failed predicates with object/target, first failing
frame and measurements/limits where available. `failed_checks` retains the same
numeric evidence as structured data, grouped by object/target/predicate across
the final window. Runtime/format failures include recorded errors; unsuccessful
positive tasks also include the policy return (including explicit abstention).
Missing evidence remains unknown rather than becoming a physical failure.

To rescore saved observations and refresh an existing manual summary:

```sh
.venv/bin/python -m experiments.rescore_contact \
  runs/manual_check_record/07_O07_bottle-right-plate/test \
  --scoring-version baseline-evaluation-v3 --update-summary
```

This makes zero model calls and performs zero policy executions or simulations.
It first checks reproduction of the recorded original v1 evaluation. A new
`scoring-v3/` bundle binds the input/execution/source hashes, retains the previous
summary/manifest/README, and labels old-input rescoring as retrospective. Original
responses, policies, inputs, traces, records and v2 results stay intact. The root
summary/README and manifest are refreshed only with `--update-summary`; existing
versioned output directories are never overwritten. The CLI default remains v2
for historical commands. This command cannot be repeated into an existing
`scoring-v3/` directory.
