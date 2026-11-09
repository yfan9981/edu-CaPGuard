# M11 offline hierarchical execution

2026-11-09. Implementation and ordinary offline checks are complete. Container
acceptance remains pending: Docker daemon was unavailable. No model calls,
paid requests, repairs, benchmark runs or generated Python execution on the
host were performed. Physical configuration, scoring and v0 API are unchanged.

## Implemented boundary

- `cap_agents/physical_policy_worker.py`: full M10 language validation, all
  definitions including unused helpers, local/parameter binding, exact arity,
  helper graph cycles/depth, transitive purity and expanded invocation/API/action
  budgets. A fresh AST interpreter and local frames handle each complete source;
  no Python `exec`/`eval`, global helper cache or runtime code generation.
- `cap_agents/physical_execution.py`: independent physical API request checks,
  exact finite closed coordinate bounds, protected-object checks, synchronous
  motor/gripper wrappers and a latched failure state. Calls/actions are counted
  globally. Primitive errors stop without rescue, retry or rollback. The bridge
  owns phase/held state; the generated policy receives only copied perception
  values and null action results.
- `cap_agents/execution.py`: shares the existing supervisor between the two
  fixed APIs. The old entry point retains its worker, simulator, validator,
  10-second deadline and limits; the physical entry uses its own M10 language,
  scene and 60-second deadline. Docker isolation flags/image are unchanged.
  Physical observations stream to the parent during reset, actions and final
  settling, retaining received evidence if the simulator stalls or dies.
- `experiments/examples/physical_approach_response.txt`: complete offline fake
  response with helpers. It intentionally closes at approach height, so the
  expected physical result is bounded no-contact failure; the following open
  must never execute. It is neither a target-task answer nor generation evidence.

The physical API entry point is
`cap_agents.physical_execution.execute_physical_policy(source, ...)`, taking
extracted complete source. It never loads credentials or calls a model.
It returns initial/final state when available, ordered API trace and primitive
events, available physics observations, status/error and independent outcome.
A normal policy return triggers bounded independent final settling. Returning
normally cannot by itself establish success. On early failure, settling is not
used to rescue the policy. On timeout, an absent outcome remains unknown.
Malformed/domain-invalid requests rejected by the supervisor produce
`execution_error` before dispatch; primitive failures produce `runtime_error`.
Later action effects are never applied after either kind of failure.

Structural rejection occurs before preparing a simulator process or launching
Docker. Valid source is interpreted only in the container, with no insecure
fallback. AST validation alone is not sandboxing. Runtime call/function counters
also guard interpretation, and the bridge independently enforces API/action
counts. The full old relocation/replay behavior remains under its old API.

## Actual checks and outstanding acceptance

Commands run from the repository root:

```sh
.venv/bin/python -m pytest -q
git diff --check
```

Result: **169 passed, 20 skipped**, 8.66 seconds for pytest. Four new Docker
checks are skipped along with the previous 16 opt-in checks. Diff whitespace
check passed. New ordinary tests cover structural rejection without process
creation, forward/pure helper validation and both fixed prompt examples,
undefined/recursive/unused helpers, signatures and locals, source/AST/depth
limits, exact expanded budgets, coordinates, protected/missing objects,
independent bridge action budget and failure latching. Trusted real PyBullet
wrappers execute one motor approach and one bounded failed closure.

Trusted worker fixtures exercise the real supervisor/simulator communication,
streamed observations, final independent settling failure and termination of
a stalled simulator. Those fixtures run fixed test code, never interpret a
candidate, and stub Docker cleanup; they do **not** establish container isolation
or actual helper interpretation. Fresh helper execution/local frames, bridge
error stop and the complete fake policy have explicit Docker tests, still unrun.

`docker info --format '{{.ServerVersion}}'` failed because
`~/.docker/run/docker.sock` was absent. Attempts to launch Docker Desktop with
`open -a Docker` and `open /Applications/Docker.app` failed (application lookup,
then `kLSNoExecutableErr`). No Docker installation/configuration was changed.
Once the local Docker installation/daemon is available, the next acceptance
command is:

```sh
CAPGUARD_DOCKER_TESTS=1 .venv/bin/python -m pytest tests/test_execution.py tests/test_physical_policy.py -q
```

This command has not passed in this session; do not mark contained helper
execution as physically validated. The pinned existing image must already be
available because the runner retains `--pull=never`.

## Limits and next step

No successful generated physical policy, collision-free trajectory or live
model integration is claimed. The M10 held-motion phase/rise checks are applied
as written; they have not been tuned against task completion. Existing M8 task
success and release-impact safety failure remain historical evidence only.

M12 still owns persisted helper-call relationships, artifact/report integration
and physical replay. M11's returned traces and event sink provide the execution
boundary for that work; there is no new CLI, report writer or model provider.
First finish container acceptance when Docker is available, then proceed to
M12. Substantial AI assistance in this implementation/tests should be recorded
at the phase handoff, without inventing member attribution or human review.

## Container acceptance follow-up (2026-11-09)

After user Docker startup and environment permission approval, the documented
acceptance command passed **114 tests in 27.87 seconds**, without skips. This
supersedes the pending-container gate above; earlier unavailability evidence
is retained. Controls were not relaxed. M12 extends this execution boundary;
see [final checks and live gate](M13_HANDOFF.md).
