# M4 inspectable artifacts and offline replay

Schema: `robot_v1-artifacts-v0`. The baseline still uses the M0 fixed task,
M3 prompt/API and M2 common controls. No experimental verifier, repair,
benchmark or safety semantics changed. No dependency was added.

## Reading a run

`experiments.run_robot_v1` writes a unique run directory. Start with
`manifest.json`; the retained `episode.json` is the complete combined record.
Files are UTF-8 JSON/text with UTC timestamps. Missing JSON results are `null`,
with availability/reasons in the manifest; unavailable text files are absent.

| File | Contents |
| --- | --- |
| `manifest.json` | Schema, run ID, condition/mode/status, task/seed, source and environment versions, model/settings, controls, stage timings, usage, artifact hashes and missing-value reasons |
| `task.json` | Accepted development contract snapshot, ID/version/seed and scoring-source hash; never sent to the model |
| `initial_state.json` | Actual settled world poses, orientations, velocities, bounds and flags |
| `observation.json` | Actual structured user model input, including the instruction |
| `messages.json` | Exact rendered system/user messages |
| `response.txt` | Assistant response text, when available |
| `provider_response.txt` | HTTP response body, when available; fake mode has no HTTP body |
| `policy.py` | Extracted candidate, always treated as untrusted data |
| `events.jsonl` | Ordered observing/thinking/action events, UTC timestamps, arguments, results/errors and relevant before/after states |
| `final_state.json` | Final measured world state, or null when unavailable |
| `outcome.json` | Independent task/safety scoring, or null with a reason |
| `comparison.json` | Replay state/outcome/status comparison, otherwise null |

The three stages mean:

- **observing**: the actual structured model input and initial state.
- **thinking**: the prompt, returned response and extracted policy. This label
  does not claim access to hidden chain-of-thought. No explanation call is made.
- **action**: validated API requests, returned values/errors and measured state
  changes, followed by execution status and independent scoring.

API request events are flushed before dispatch, and return events after the
simulator response. The host retains per-call snapshots; those snapshots are
not passed to the worker as extra API results. Simulation safety observations
remain in `episode.json` under `execution.safety_events`, indexed by physics
step, preserving M1's exact safety semantics. A request event alone is not
proof of completion. A final state/outcome can be unknown even if an earlier
return event contains a last known state (for example, a later worker timeout).

The manifest records Python/platform/architecture and installed package
versions, Git revision/dirty status, and SHA256 hashes of relevant source and
prompt files. The pinned worker image digest records its runtime input; the
manifest does not infer extra worker or Docker version measurements. Dirty
source hashes identify local files but do not archive the entire source tree.
Retain the source checkout along with runs for reproducibility.

Stage durations use a monotonic clock. `observing` covers scene creation,
snapshot and prompt rendering; `thinking` covers provider invocation and
extraction on successful generation; `action` includes common execution and
cleanup. On failed generation, thinking records the completed provider-call
interval. `total` covers the run after directory/provenance initialization,
including intermediate artifact writes but excluding the final serialization/write. Provider transport elapsed time
is separate. Fake/replay transport usage/time are null with reasons, not
invented zero measurements; known invocation/attempt counts can be zero.

Checkpoints atomically replace individual files and write the manifest last.
Events are also appended/flushed as they occur. This is not a multi-file
transaction or an fsync durability guarantee: forced termination can leave
new events after the last manifest checkpoint. Completed runs have checked
hashes; failed/interrupted runs retain their available inputs and trace.
`incomplete` is a checkpoint status; a caught keyboard interruption records
`interrupted` and is re-raised. Disk-write errors can prevent finalization.

## Replay

```sh
.venv/bin/python -m experiments.replay_robot_v1 runs/<original-run-directory>
```

The CLI accepts a run directory, not arbitrary Python files. It reads bounded,
fixed-named artifacts, verifies hashes of the files needed for replay, rejects
symlinks and malformed state, and requires the same task/API/prompt/control
contract. It creates a new directory and records the original path and manifest
hash. It never modifies the original run or invokes a provider/config loader.
All candidate source still passes the same M2 language and container controls;
artifact hashes are corruption checks, not authenticity or safety proofs.

Replay supports only this fixed, seed-0 development scene: it rebuilds the
versioned scene from the saved task specification, then checks the saved initial
state before the first API dispatch using M3's tolerance rules. It does not
silently replace an incompatible scene or restore arbitrary saved physics
worlds. Task/contract/scoring-spec differences cause `replay_error`; an initial
state mismatch is an execution infrastructure error. Older M3 single-file
runs are retained as historical evidence and are not this replay format.

Comparison reports maximum position/AABB distances in meters, orientation
angle in radians (quaternion sign equivalent), linear speed delta in m/s and
angular speed delta in rad/s, each against 1e-6. Outcome booleans and execution
status are compared separately. Missing final state/outcome yields unknown
comparison, never a match. Exact equality on one build is not a cross-build
physics or model determinism guarantee.

Replay exit 0 means all state/outcome/status comparisons are known and match;
this can include a faithfully reproduced runtime failure. Exit 1 includes
mismatch, unavailable comparison or replay error. Generation CLI exit 0 means
execution completed, independently of task/safety scores.

## Secret handling and limitations

Fake mode and replay do not read `.env` or create network transport. Live
provider configuration stays outside the worker and artifacts. HTTP error
bodies/headers and transport exception text are excluded. Successful response
bodies and decoded text are scrubbed for the configured key (including JSON
escaped key text) and authorization header text. `redactions_applied` in the
generation record identifies sanitized responses; sanitized JSON may be
re-serialized, so it is not presented as an untouched byte-for-byte body.
Other normal response text/source is preserved. Arbitrary application exception
details are logged by type rather than echoing possibly sensitive data.

The runtime remains a simplified object relocation simulation. Strict Bullet
contact penetration observations can make task success coexist with an unsafe
score. GUI inspection and real DeepSeek integration are unverified. These
artifacts support inspection and offline replay; they are not final evaluation
results or a formal/physical safety guarantee.
