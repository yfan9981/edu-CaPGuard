# Candidate workflow policy v4

The user authorized contact sensing, basic Python workflow (`if`, `while`, etc.)
and numerical/table/geometry packages on 2026-11-11. “sharply” is interpreted as
Shapely. This separate development configuration retains single-turn generation;
no agent framework, additional model calls or retroactive v5 result changes.

## Contact API

`has_two_finger_contact(name) -> bool` reuses actual PyBullet contact points.
True means both finger links contact the named scene body at signed distance
<=0; false means one or neither. Existing protected/fixed objects and `table`
can be observed; contact does not make a fixed object graspable. Wrong name,
type or arity is terminal like other invalid calls. Each read consumes one of
64 API calls, zero actions and zero physics steps. It does not move, wait, close,
lift or retry. Instant contact does not certify stable grasp or future retention.

Closure still returns on initial two-pad contact. Immediate rereads see the same
simulation state; they do not measure persistence. `check_hold` still ends a
held move on contact loss. Workflow selects between normal actions/observations;
it cannot catch primitive errors or bypass the failure latch.

## Workflow and packages

`cap_agents/workflow_policy_worker.py` validates all source, including dead
branches and unused functions, before any action. It compiles/runs candidate
Python **inside the isolated worker only**. AST validation and restricted built-ins
are language controls, not a secure sandbox; Docker containment remains mandatory.

Supported: local assignments/updates, booleans/None, arithmetic/comparisons,
lists/tuples/dicts/sets, indexing/slices, `if/elif/else`, `for`, `while`, `break`,
`continue`, `pass`, functions and returns inside branches/loops. Helpers take
0–4 positional arguments. Recursion, nested functions, classes, decorators,
annotations/defaults, exceptions, global/nonlocal state and comprehensions are
rejected. Top-level imports are limited to NumPy, numpy.linalg, pandas, Shapely
and shapely.geometry. Exact exports/attributes are listed in the worker and
summarized in prompt v7. Use return values for logs, not print (bridge protocol).

Packages provide in-memory array, DataFrame/Series and geometry operations.
File readers/writers, serialization, network/process functions, private or
reflective access, arbitrary imports and pandas eval/query/apply are unavailable.
These boundaries follow the packages' actual APIs:
[NumPy security](https://numpy.org/doc/1.25/reference/security.html),
[pandas security](https://github.com/pandas-dev/pandas/security),
[Shapely predicates](https://shapely.readthedocs.io/en/stable/predicates.html).
NumPy scalar/array coordinates are converted to JSON values; the existing
finite/type/workspace checks still validate every robot API request.

## Isolation and bounds

Common limits remain: 32 actions (or lower public task budget), 64 API calls,
128 user-function invocations, eight active frames, 16 functions, 16 KiB source,
1024 AST nodes, 128 MiB memory, two CPU seconds, 60 s episode wall time and
12000 total physics steps. V4 adds one shared 128-iteration loop budget across
all loops/helpers. All branches validate; only executed calls count at runtime.
No motor/physics, task goal or safety-threshold changes. No experimental verifier.

The separate image contains NumPy 1.26.4 (reusing the project version), pandas
2.2.3, Shapely 2.0.7 and their explicitly pinned required dependencies. These
worker capabilities were requested by the user; pandas/Shapely are not added to
host dependencies. Build inputs are `containers/workflow/Dockerfile` and
`requirements.txt`; package installation occurs at image build, never policy runtime.
The historical pinned Python base/image remains intact.

The built Linux ARM64 image is pinned by immutable image ID in the worker:
`sha256:41320fdf3bbb26756f53ce1244b73d41023ef4730f9b3e951bec56ddea4ba907`.
BLAS/OpenMP thread counts are fixed at one. Runtime retains no network or host
mounts, read-only root, unprivileged user, dropped capabilities and bounded
processes/bridge. Do not silently substitute a mutable tag or install packages
at runtime. Other architectures need a separately pinned and verified build.
Rebuilds can also produce a different image ID on the same architecture; verify
and record a new pin explicitly. The recipe specifies dependencies, not byte-for-byte
image reproducibility. The tested local build command was
`docker build -t capguard-workflow:dev containers/workflow`.

## Selection and interpretation

`prepare_task(..., api_version=4)` selects prompt v7 and publishes the workflow
rules. `execute_candidate(..., api_version=4)` selects the workflow worker,
package image and physical-policy-controls-v4. `run_trial(..., api_version=4)`
threads the version through generation and execution. For adopted scoring, pass
`evaluation_version=VERSION` with `evaluation_inputs()` as before. The fresh-run
CLI accepts `--api-version 4`; its `--allow-paid` command still requires new user
authorization. No paid batch is included in this software change.

Old API v2/default v5 runner behavior remains selectable. Intermediate API v3 /
prompt v6 exposes contact reads with the old straight-line language; API v4 /
prompt v7 adds workflow and packages. Old runs retain original source/image
bindings and do not become evidence for the new configuration.

Future A/B/C must share the same API, prompt, package image and common limits,
reusing each initial generated policy. A verifier for this expanded language
needs its own contract/validation; a planned straight-line verifier is not assumed
to support it. New feedback access does not establish the cause of old grasp
failures or guarantee better outcomes. Validate input adequacy and task/controller
references before attributing failures to LLM/CaP ability, as recorded in AGENTS.md.

## Validation

Full Docker-enabled regression: **500 passed**, zero skips/failures, 79.48 s.
Focused workflow/contact Docker checks: **37 passed**; separate legacy/contact
checks: **43 passed**. Tests cover actual False/True/False contact values around
closure/opening, read-only state, old-version rejection, actual branch selection,
loop/API/action/function caps, forbidden imports/I/O/private access in dead code,
all three packages under the unchanged 128 MiB/two-CPU-second limits, NumPy
coordinates through the real bridge and containment cleanup. Fake-provider tests
check prompt/API/image consistency and no automatic model-call retry.

The initial focused run failed because a build-config digest was mistaken for
the runnable Docker image ID. Docker inspection identified the immutable manifest
above; correcting that setup binding resolved the failures. No model calls were
made during this change. Documentation links and diff whitespace also passed.
