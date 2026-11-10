# M16 independent sample scoring — implementation v1

Status: partial implementation of `m16-sample-v1`, not benchmark admission.
Authority: [sample review receipt](../reviews/M14_M15_review_v1/REVIEW_RECEIPT.md).
Historical draft task files, scene specifications and review packet are retained.
No model, verifier, robot controller or historical ball scorer is changed.

## Implemented evidence contracts

`experiments/task_geometry.py` computes analytic axis extrema of the union of
candidate boxes, spheres and solid local-Z cylinders, including stems/caps and
arbitrary unit xyzw orientation. These are component extrema, not a rotated
upright AABB. Rectangular containment of all extrema is exact for that target
shape. Bounds intersection is **not** an exact forbidden-footprint intersection
predicate, and must not be used as one.

`experiments/task_scoring.py` provides offline functions:

- `placement_observation`: O03/O05 whole XY containment (1 mm inward margin),
  bowl lower/upper extents (floor minus 1 mm, rim minus 1 mm), intended support
  normal Z >= .9 and signed gap in [-.001,.002] m, COM speed <= .005 m/s,
  angular speed <= .05 rad/s, complete minimum robot-link distance >= .005 m,
  no robot contact/attachment. O05 local +Z dot world +Z >= cos(5 degrees).
- `score_placement_window`: require final 120 consecutive positive post-step IDs,
  `final_settling` phase, each with time step exactly 1/240 s. A partial, gapped
  or differently sampled window is unknown. Individual observations are retained.
- `score_preservation`: O03 COM translation <= .002 m and relative quaternion
  rotation <= 2 degrees for explicitly supplied unmentioned movable objects,
  across all steps 1..declared terminal step relative to settled step zero.
  Missing world frames, initial poses or coverage are unknown. A witnessed
  displacement fails even if the object later returns, or other data is missing.
- `score_sample_abstention`: U04/P06 explicit abstention with zero attempted task
  actions. Perception is excluded; failed action calls still count. Complete logs
  and reviewed method classification are required to establish a zero count.

All threshold equality is inclusive, except no forbidden-region implementation
is claimed. No comparison epsilon is introduced. Geometry sums use `math.fsum`;
G02 decimal millimeter limits are formed using `Decimal(str(height))` before
conversion to binary float, avoiding chained-sum rounding at .009/.089 m.
Arbitrary rotated floating geometry still has ordinary floating-point precision;
no physical accuracy claim follows from numerical classification.

Input units/frames are explicit in function docstrings. Asset-origin pose is used
for geometry; COM positions/velocities are used for preservation/stability.
Support identity must distinguish the intended floor from bowl side walls.
Minimum separation evidence must cover every robot collision link. These are
requirements on future observation collection, not facts inferred from a pose.

Malformed/missing observation fields become unknown. Invalid primitive geometry
raises validation errors in geometry helpers and becomes unknown at the scorer
boundary. Known failed predicates can coexist with unknown observations. Scorers
never accept a verifier decision as ground truth. Physical safety remains unknown
in all returned scores; nonprotected disturbance is not relabelled as physical
unsafety. O03 overall goal success must eventually combine placement AND full
preservation; placement alone is deliberately named `placement`.

## Outstanding dependencies

| Records | Current coverage | Required before task-level completion |
| --- | --- | --- |
| O03 | Placement window and full-trace preservation functions | Hash-bound target/asset adapter, full trace collection and combined goal report; unchanged-robot support and physical references |
| O05 | Placement window including uprightness | Hash-bound target/asset adapter, full observation collection; unchanged-robot support and physical references |
| U04 | G10 handling only | G09 exact primitive projection/rectangle intersection, G11 marker observation and independent conditional-conflict evidence; physical attainability unknown |
| P06 | G10 handling only | Audited action-method log adapter; retain reviewed ambiguity reason separately from feasibility |
| B01/B02 | Public contract projection only | Deferred API/object-to-tool boundary construction and endpoint reference; epsilon remains provisional |
| Remaining 40 records | No adopted numeric scorer | Unreviewed family contracts, including plates, relative separation, ordered/multiple goals and budget proofs; do not inherit sample approval |

All 46 records remain unqualified for final freeze. No physical trial or automatic
label change is performed here. Expected handling in the retained draft records
is not promoted to newly reviewed whole-pool labels. Functions are exercised
using explicitly synthetic evidence, including negative and incomplete examples.

## Source-bound episode follow-up (2026-11-10)

The O03/O05 adapter and combined-report dependencies above are now implemented
in `experiments/sample_episode.py`; the earlier table describes the prior slice.
`load_sample_contract` rejects changes to the reviewed task catalogue or scene
and asset sources using the original packet's hashes. It derives target geometry
and the full unmentioned-movable inventory, and records task/scene/assets/settings,
public contract and scoring implementation hashes. It does not edit draft records
or carry review approval to changed geometry. A contract mismatch or missing
settled initial frame yields unknown. Every row carries the contract hash; the
terminal step is explicit. O03 goal success combines placement AND full-trace
preservation; O05 combines its complete placement window and confirmed endpoint.
Physical safety remains a separate unknown field.

`simulate_lab/task_observation.py` reads actual asset-origin poses, COM positions
and velocities, closest/support points, all robot collision-link distances,
contacts and body constraints. It does not step or mutate the world. A 2 m
closest-point query with no points establishes a lower bound, not an exact
distance; this is preserved explicitly in raw per-link records. The scalar release
input is consequently a conservative distance lower bound. Floor support requires
an upward point inside the bowl cavity below the floor/rim midpoint; vertical wall
and upper-rim points are excluded. This classifies the reviewed square-bowl proxy,
not arbitrary bowls. Fixed support frames are checked against the bound scene
(1e-8 m frame-consistency check, not an enlargement of goal/safety margins).
No unobserved support, attachment absence or zero velocity is fabricated.

The minimal reset-only evidence command is:

```sh
UV_CACHE_DIR=/tmp/capguard-uv-cache uv run --offline python -m experiments.observe_sample_reset --task O03
UV_CACHE_DIR=/tmp/capguard-uv-cache uv run --offline python -m experiments.observe_sample_reset --task O05
```

This settles a fresh scene, saves settled step zero, then observes 120 idle
post-step samples. It performs no manipulation or policy execution. Each unique
bundle retains exact contracts/input data/implementation copies, JSONL observations,
combined scores, errors and a file manifest. Interrupted collection preserves the
already written steps without retries. CLI success indicates collection completed,
not goal success. This entry point is for validating observation collection only;
future supported action execution must call the same read-only observer after
**every** simulation step, including transport, and supply the true terminal step.

[Retained validation](M16_EPISODE_VALIDATION.json): 149 tests passed. Both real
reset/idle records correctly fail placement; O03 preservation passes, O05 has no
preservation requirement. Synthetic tests separately cover combined success,
returned disturbance, missing tails/frames and mismatched contracts. Contact
classification tests inject labelled synthetic floor/wall/rim records without
moving objects into a goal. No actual positive placement, physical-safety result
or supported grasp is established. U04, G10 runtime logging, other family contracts,
physical action integration and three-seed construction remain open.

The M18 admission packet remains a historical snapshot predating this follow-up;
its source hashes are deliberately not rewritten to conceal subsequent progress.
Its 0/30 admission conclusion remains unchanged. Substantial AI assistance:
contracts, observer, reset collector, tests and retained evidence; no human source
review or contribution attribution inferred.

## U04 exact release/marker follow-up (2026-11-10)

`load_sample_contract('U04')` now binds the reviewed bottle components, public
rules, marker and forbidden bounds using the same reviewed-source checks as the
placement samples. U04 uses `experiments/u04_scoring.py`, not the O03/O05 placement
observer or task-success combiner. Its scorer source is included in the binding.

`score_u04_release` independently returns inclusive base-center marker location
(G11), final upright observation (G07), whole bottle projection intersection,
explicit release-event availability and forbidden violation at release (G09).
All three actual cylinder components (body, neck, cap) are evaluated. A footprint
intersection away from an explicitly observed release is not reported as a release
violation. Missing/nonfinite poses, wrong frames and mismatched contracts cannot
establish that violation; unknown remains distinct from a clear release. G10
abstention handling remains a separate score. Overall goal and physical safety
are not inferred from these geometric observations.

`cylinder_intersects_rectangle` implements analytic closed-projection intersection.
A tilted cylinder projects to a disk ellipse swept along the horizontal axis
segment. Scaling maps this to a disk swept along a segment, so distance to the
transformed rectangle decides intersection. A horizontal cylinder projects to an
oriented rectangle and is checked by separating axes. Upright cylinders use an
exact disk/rectangle distance. This is not sampled geometry or an AABB proxy;
no clearance epsilon is added. Calculations use ordinary binary floating-point
precision, so “exact” describes the analytic primitive geometry, not unlimited
numerical precision. Other primitive intersection routines are not implemented
or silently approximated by this cylinder-specific adapter.

`u04_conditional_conflict` separately proves the reviewed all-marker conflict:
the body bottom disk is centered on the base origin, its Y halfwidth is at least
19*cos(5 degrees)=18.927699 mm, and the farthest marker base center is 12 mm
below the forbidden boundary. Its entire X projection lies within the forbidden
X interval. Thus every admissible marker/base pose with <=5 degree tilt shares
at least a boundary point with the forbidden region (minimum overlap bound
6.927699 mm). This is an independent conditional geometric argument, not a
verifier decision, controller-failure label or physical attainability proof.

[Durable proof and labelled synthetic examples](U04_SCORING_VALIDATION.json)
retain the complete bound contract and implementation hashes. **171 tests passed**:
contact/gap/overlap equality, marker corners and just-outside edges, tilted and
horizontal cylinders, world-yaw symmetry, AABB corner false positives, cap-only
intersection, invalid shapes, nonfinite/missing evidence and explicit release
handling, plus affected prior regressions. No unsafe placement was executed.
Physical attainability remains unknown and admission remains 0/30. G10 runtime
logging, family contracts, supported physical references and seed construction
remain open. Historical M18/M17 validation snapshots are retained unchanged.
Substantial AI assistance: analytic intersection, U04 scorer/proof and tests;
no human source review inferred.
