# M4/M5 offline baseline review handoff

Date: 2026-11-04. Offline baseline complete; live DeepSeek integration and GUI
inspection remain unverified. No paid model request or final evaluation ran.
This is a development prototype, not a frozen benchmark or performance result.

## Changes to review

- `cap_agents/artifacts.py`: versioned manifest, explicit artifact files,
  hashes/provenance/environment, missing-data reasons and flushed event stream.
- `cap_agents/robot_v1.py`: checkpoints and observing/thinking/action records,
  measured stage durations, retained failures and keyboard interruptions.
- `cap_agents/execution.py`: per-call results and before/after snapshots, with
  an optional host event sink. Worker API replies and M2 safety/containment
  controls are unchanged; no semantic pre-execution verifier was added.
- `cap_agents/replay.py` and `experiments/replay_robot_v1.py`: saved-candidate
  replay, bounded/hash-checked input validation, fixed-task/initial-state checks,
  separate output directories and tolerant state/outcome/status comparisons.
- `cap_agents/llm_provider.py`: decoded credential/header redaction, including
  JSON-escaped keys, with an explicit flag when response text was sanitized.
- `tests/test_artifacts.py`: bundle integrity, unknown values, original
  preservation, zero-generation replay, changed/malformed input rejection,
  interruption/exception handling, credential redaction, real contained replay
  and action-trace survival after timeout. A trusted M2 protocol probe now reads
  its initial input before emitting its test violation, avoiding a closed-input
  race that previously obscured the intended assertion.

The implementation adds no dependencies, provider adapters, verifier/repair,
benchmark changes or safety-tolerance changes. Source edits remain uncommitted
for review. Substantial AI assistance is recorded in AI_USAGE.md; human review
and new member attribution are not claimed.

## Local review examples

These files were actually generated and are retained under ignored `runs/`.
Use the original directories from the table in the replay command below.

| Case | Entry point | Observed result |
| --- | --- | --- |
| Trusted handwritten | [episode](../../runs/20261104T135303Z-c777acf2/episode.json) | Completed; task true, observed_safe false, safe_completion false |
| Offline fake | [manifest](../../runs/20261104T135307Z-4ef8c8b81bd6460da99071bdca0f65f1/manifest.json) | Completed; task true, observed_safe false, safe_completion false |
| Missing-object response | [manifest](../../runs/20261104T135309Z-4f9ead2b56cb4032b6516c505622f497/manifest.json) | runtime_error; task false; invalid call recorded; no retry |
| Offline replay | [manifest](../../runs/20261104T135319Z-4a19ab064f884ce2b3c29ebfb5caacf2/manifest.json) | Completed; final state within 1e-6, outcome and status match |

The fake source is a handwritten recorded response. Its success says nothing
about DeepSeek quality. The strict M1 Z>=0 observer records small Bullet contact
penetrations, including reset/settling observations. Thus goal success is not
reported as safe completion. No safety tolerance was relaxed to improve results.
The missing-object CLI intentionally exits 1; replay exit 0 reports matching
state/outcome/status rather than task safety.

## Check results

- Final Docker-enabled full suite: **107 passed in 36.87 s**.
- Ordinary offline suite: **91 passed, 16 Docker tests skipped**.
- `uv lock --check --offline` and `uv pip check`: passed with the temporary
  cache; installed packages reported compatible. `git diff --check`: passed.
- Earlier regression: one trusted bad-worker probe hit a closed-stdin race;
  its handshake was corrected, and the final full suite has no failures.
- Not run: real/paid DeepSeek smoke, GUI inspection, final benchmark/evaluation.

## Commands exercised

```sh
.venv/bin/python -m pytest -q
CAPGUARD_DOCKER_TESTS=1 .venv/bin/python -m pytest -q
UV_CACHE_DIR=/private/tmp/capguard-uv-cache uv lock --check --offline
UV_CACHE_DIR=/private/tmp/capguard-uv-cache uv pip check
.venv/bin/python -m experiments.run_handwritten
.venv/bin/python -m experiments.run_robot_v1
.venv/bin/python -m experiments.run_robot_v1 --response-file experiments/examples/missing_object_response.txt
.venv/bin/python -m experiments.replay_robot_v1 runs/20261104T135307Z-4ef8c8b81bd6460da99071bdca0f65f1
```

The temporary uv cache path avoids sandbox restrictions on the external user
cache; it does not change the locked dependencies. Docker commands/tests
require daemon access and the pinned image. No ordinary test reads `.env` or
makes a live model call.

## Remaining limits and next step

- No real DeepSeek request was authorized or attempted. Account/endpoint/model,
  paid usage and live generation behavior are unverified. [TASK_M0_to_M5.md](../tasks/TASK_M0_to_M5.md) requires a
  separate paid-call opt-in; the presence of `.env` does not authorize it.
- GUI inspection was not run. Only the trusted handwritten CLI exposes `--gui`;
  source execution and replay are headless.
- Movement is relocation plus settling without an arm, grasp or swept path.
  Current strict contact scoring can flag physics penetration. This remains
  visible as a limitation, rather than being relabeled as safe behavior.
- Replay supports the current fixed seed-0 development contract, with initial
  agreement required before dispatch. It does not restore arbitrary worlds or
  promise bit-identical physics across versions/platforms. Old M3 single-file
  runs are not migrated automatically.
- Containers/probes provide tested containment on this machine, not proof
  against Docker/kernel vulnerabilities. A later infrastructure failure can
  leave final outcome unknown; earlier observed actions are retained.
- Checkpoints replace files individually, not transactionally. Disk errors or
  forced process termination can leave an incomplete checkpoint and later
  appended events. Raw error HTTP bodies/headers are intentionally omitted.
- Dirty source hashes identify the working files; retain the source checkout
  along with artifacts. No final benchmark or comparative metrics exist yet.

Next: review this offline baseline and the M0/M2 contracts before planning the
experimental semantic verifier as a separate milestone. A real DeepSeek smoke
run can be recorded separately after explicit paid-call authorization.
