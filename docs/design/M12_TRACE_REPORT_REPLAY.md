# M12 physical trace, report and replay

2026-11-09. No model request was made for M12. This extends physical development
artifacts without changing M10 language, accepted physics or independent scoring.

## Human inspection and commands

Open `summary.md` first. It now separates a static source-intent/call outline
from observed helper/API execution and the independent result. It explains a
pre-action rejection and whether there is any policy motion to replay. The
outline is inferred only from source syntax, not private model reasoning; it
never runs source or requests a second model explanation. Calls inside unsupported
control flow are not expanded into an invented execution path.

The short report omits raw result arrays, usage dumps and artifact-link lists.
Exact source/messages, provider response, events, physics, usage and provenance
remain in the same run directory for research/replay; nothing is deleted.
`events.jsonl` retains request IDs, parent helper IDs and full event sequences.
No second model call generates the report.

```sh
# Offline fake response; Docker is required. This fixture intentionally fails.
.venv/bin/python -m experiments.run_physical_policy
# Replay a saved physical run; no credentials or model access.
.venv/bin/python -m experiments.replay_physical_policy runs/<saved-run-directory>
```

The fake run exits 1 for its expected no-contact closure failure; replay exits 0
when final state, independent outcome and status agree, including failed runs.
These commands have been exercised; `<saved-run-directory>` must be replaced by
an actual saved directory. The v0 relocation commands remain unchanged.

To rebuild a summary from the checkpoint and flushed events, including a killed
writer's incomplete final line:

```python
from pathlib import Path
from cap_agents.physical_artifacts import regenerate_summary
regenerate_summary(Path("runs/<saved-run-directory>"))
```

This does not execute source or access models. A malformed/truncated event log
marks evidence partial; a missing API response is unknown, never completion.
Summary regeneration updates its manifest hash. It does not invent a final
state/outcome absent from the checkpoint.

## Recorded boundary

- `physical_policy_worker.py` emits bounded helper entry/exit events with
  invocation IDs, parent IDs, names, argument values and return/error values.
  The supervisor validates event schema/order, adds UTC timestamps and current
  physics step, and relates each API call to its active helper. Events from the
  worker describe interpreter execution; they are not independent safety proof.
- On guard failure or timeout, the supervisor stops dispatch and records any
  active frame as `helper_aborted` with supervisor origin. It does not fabricate
  a normal return or wait for a stopped worker to run further calls.
- Trusted simulator observations stream during reset/actions/final settling.
  API events contain state before/after, request/result/error, parent ID and
  step range. Primitive details remain in execution events. Physics observations
  contain joints, contacts, closest distances, poses and velocities.
- `physical_artifacts.py` checkpoints exact messages/source/provider response,
  task contract/hashes, provenance, settings, effective engine/dynamics and asset
  URDF digest, outcomes and comparison. `events.jsonl` is flushed on every event;
  `physics.jsonl` extracts execution-phase observations. The model's observation
  contains only fixed perception data, not hidden scoring predicates.
- `physical_episode.py` supervises an initial trusted reset, generates once,
  then starts fresh contained execution. Initial state and effective physical
  metadata must match before dispatch. No helper/history survives an episode.
  No retries or repair are added. Replay has zero generation invocations and
  does not call the credential loader or construct a model provider.

Replay accepts only the fixed physical artifact/API/prompt/control contract.
It bounds reads, rejects direct symlink files, checks manifest hashes, validates
saved source/initial state/task/messages, and compares actual reset metadata.
Original files are read-only; a new directory holds every replay result.
Integrity hashes detect changes, not hostile manifest rewriting. Saved source
remains untrusted and is revalidated/reinterpreted under Docker isolation.
Final physical poses/velocities/joint positions are compared at 1e-6 SI-unit
tolerance; JSON-normalized independent outcome and status are compared separately.
Absent measurements yield null comparisons, not agreement. Raw measurements
remain available, even if outcome decisions agree.

## Observed development evidence

Saved final fake run:
`runs/20261109T043241Z-44c83ec974b7418b982dbb691121377b/`.
Helpers inspect the ball and approach `(0.4,-0.15,0.2)`; closure then fails
without two-pad contact after its 480-step bound. The following open does not
execute. The run records 1060 total physics steps, task success false and
observed safety false. This tests failure propagation, not task completion.
An earlier intermediate failure bundle is also retained.

Saved replay:
`runs/20261109T043337Z-98b3172f633245229b2d7141258220e1/`.
CLI exit 0; final state matches at 1e-6, independent outcome matches, status
matches; generation invocations zero. Original failed-run evidence is retained.
Local `runs/` remains ignored, not committed. Paths identify local evidence,
not portable benchmark artifacts.

The integration test also executes and replays a complete fake response in
fresh contained workers. Ordinary tests cover report/trace agreement, successful
fixture outcomes versus safety, generation errors, interruptions, unknown
measurements, corrupt/rehashed input rejection, no credentials/model calls on
replay, identical initial inputs and absence of helper/history leakage. Successful
report tests use explicitly mocked outcomes; they are not physical successes.

See [M13 handoff](M13_HANDOFF.md) for final commands/counts and the separately
authorized live-smoke gate. No GUI inspection, human source review, formal
collision guarantee or frozen benchmark result is claimed.

## Readability follow-up

The live language-rejected run's `summary.md` was regenerated with this layout;
only the summary and its manifest hash changed, leaving source/observations and
the original outcome unchanged. The source outlines the proposed reads, approach,
grasp, lift, transfer, release and retreat calls, while the execution account
explicitly states zero helper entries and zero policy API calls. Indexing is
identified with a source line as unsupported syntax, without changing validation.

The existing replay CLI is headless re-execution, not video/GUI playback.
For this rejected run there is no executed policy movement to watch, even via
replay. Other runs' physics logs remain available, but a visual trajectory
viewer/video exporter is not implemented. Focused report tests: 13 passed,
1 Docker integration test skipped; no model call or new physical run was made.
