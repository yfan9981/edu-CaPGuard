# O05 bottle grasp geometry reference — 2026-11-10

**Resolved in a separate trusted reference:** use world TCP Z=65 mm for both
bottle grasp and supported placement. With the fixed tabletop-v4 controller,
the reference completes grasp, lift, transport, release and retreat. The existing
source-bound O05 scorer reports **pass**, including its complete 120-step final
window: containment, uprightness, stability, table support and release.

This is a handwritten development reference, not a model repair or a rerun of the
original generated policy. No model calls, controller tuning, scene changes,
scoring changes or added dependencies. The original policy and failed results
remain unchanged. This does not establish a benchmark success rate or resolve
physical-safety admission; the scorer still reports physical safety as unknown.

## Geometry and correction

For downward Panda TCP link 11, the palm collision AABB starts approximately
35 mm above the TCP; the open fingers extend approximately 11 mm below it.
The bottle is 98 mm tall, with a 70 mm body, neck and cap. A conservative nominal
height is .098 - .035 + .002 = **.065 m**. Raising only the grasp would leave the
old 55 mm placement pose colliding too, so both low waypoints are corrected.

Actual disposable shadow measurements using the installed collision assets:

| TCP Z | Palm AABB clearance above bottle | Palm/bottle closest distance | Interpretation |
| --- | --- | --- | --- |
| 45 mm | -17.866 mm | -14.848 mm | Original grasp intersects bottle |
| 55 mm | -7.865 mm | -4.848 mm | Original placement also intersects bottle |
| 65 mm | +2.133 mm | +5.151 mm | Palm clears cap; fingers overlap body by ~16.15 mm |

Shadow joint resets occur only in disposable analysis worlds. Live reference
motion uses motor commands and actual two-pad contact, with no object attachment,
body reset, automatic staging or retry. Measurements above are static commanded
poses, distinct from the historical moving collision depth of about -3.608 mm.

## Physical validation

[Report with geometry, eight API actions, original/final states and source hashes](report.json).
The complete run uses 2,999 physics steps including reset and 960 final settling
steps. All common guards and the shared 960-step limit per move remain active.

- Actual two-pad contact is established; existing hold/rise checks pass through lift
  and transfer. Final bottle origin is approximately (.517846, -.179926, -.000010) m.
- No palm/bottle pair occurs within the bridge's 2 mm reporting radius anywhere
  in the trajectory. No legacy contact flag is recorded. These observations are
  not a replacement for an adopted independent physical-safety protocol.
- Raw trace and source snapshots:
  `runs/bottle-grasp-20261110T135724Z-b775a287e958/`.
- Reproduce with
  `UV_CACHE_DIR=/tmp/capguard-uv-cache uv run --offline python -m experiments.check_bottle_grasp`.
  It executes only fixed trusted calls; Docker and credentials are not needed.
- Focused geometry/controller/scorer tests: **65 passed** with
  `UV_CACHE_DIR=/tmp/capguard-uv-cache uv run --offline python -m pytest -q tests/test_bottle_grasp.py tests/test_tabletop_motion.py tests/test_sample_episode.py tests/test_task_scoring_geometry.py`.

Full offline suite: **385 passed, 30 skipped** with
`UV_CACHE_DIR=/tmp/capguard-uv-cache uv run --offline python -m pytest -q`.
Skipped tests were not validated; Docker opt-in was unset. Whitespace check passed.
An initial invocation through the standalone `pytest` entry point failed import
collection; the repository uses `python -m pytest`, which passed as recorded above.

Substantial AI assistance: geometric diagnosis, handwritten reference, physical
validation, regression tests and reporting. No human source review is inferred.
Future model-facing use still needs an explicit versioned prompt/API contract;
the historical baseline is not silently corrected. Admission remains 0/30.
