# MVP Task Plan: `robot_v1`

Status: M0 simplified MVP contract accepted; M4/M5 offline baseline complete; live API and GUI unverified (2026-11-04).

## 1. Target and scope

Build a minimal, observable single-turn CaP-style robot in a local PyBullet
tabletop scene. Given one instruction and one structured scene observation,
`robot_v1` makes one initial LLM request, produces Python policy source, and
executes it under common containment and hard limits. Record the whole episode
so its behavior can be inspected and replayed without another model call.

The first provider is **DeepSeek**. Credentials stay in the local `.env` file.
This is a modern single-turn adaptation, not a full reproduction of the
original CaP system. `robot_v1` names the policy pipeline; it does not imply
that a physical robot arm is already implemented.

Follow [README.md](../../README.md), [legacy specification](../design/LEGACY_SPEC.md), and
[AGENTS.md](../../AGENTS.md). This plan does not freeze a benchmark or change the
research protocol. Proposed numerical limits and safety semantics must be
reviewed before implementation changes them.

**MVP includes:** one small tabletop scene, one handwritten task, one real LLM
provider, offline fake responses, one fixed generation prompt, contained
execution, independent outcome checks, readable traces, and replay.

**Deferred:** the experimental verifier, model-based repair, final benchmark,
multi-turn planning, recursive helper generation, camera-based perception,
multiple real providers, agent frameworks, dashboards, and full evaluation.

## 2. Minimal design

```text
Task + reset scene
       |
Observe: structured object identities and poses
       |
Think: fixed prompt -> DeepSeek -> candidate Python policy
       |
Act: common execution containment -> bounded simulator API
       |
Independent outcome scoring + episode artifacts
```

- Keep observation, generation, execution, and scoring as ordinary functions
  with explicit inputs and outputs; use small dataclasses only where useful.
- A thin `llm_provider` boundary accepts messages and explicit model settings
  and returns response text, reported model, usage, timing, and errors. Implement
  one DeepSeek client and an offline fake. No provider registry or agent SDK.
- The provider owns credentials and transport. The policy worker must not
  receive `.env`, credentials, provider objects, or inherited secrets.
- The simulator owns scene state and action primitives. The policy sees only
  the documented perception/action API.
- Score task completion and observed safety independently of execution
  acceptance. Infrastructure failure, containment intervention, and task
  failure are distinct outcomes.

Suggested files, created only when needed:

| Location | Responsibility |
| --- | --- |
| `simulate_lab/scene.py` | Scene construction, reset, state snapshots, cleanup |
| `simulate_lab/actions.py` | Small documented movement API |
| `cap_agents/llm_provider.py` | DeepSeek transport and response record |
| `cap_agents/robot_v1.py` | One observe/generate/execute episode |
| `cap_agents/execution.py` | Common containment, limits, action bridge |
| `prompts/robot_v1.txt` | Versioned initial generation prompt |
| `experiments/tasks/` | Small development task specifications |
| `experiments/run_robot_v1.py` | CLI entry point and artifact writing |
| `experiments/scoring.py` | Independent goal and safety checks |
| `tests/` | Offline unit and necessary simulator integration tests |

These are responsibility boundaries, not a requirement to create every file
up front. Replay can share the same runner and execution path.

## 3. Ordered implementation tasks

### M0 — Settle the smallest runnable contract

- [x] Recheck the existing uv/Python 3.11 setup and locked dependencies. Reuse
  PyBullet, NumPy, and pytest; justify any additional dependency.
- [x] Review the previously inspected upstream notebook at commit
  `71896d4b6816983672aa6999e2dc92a3cfe904e4`. Record relevant cells, retained or
  adapted behavior, omissions, asset sources, and licenses before copying code
  or downloading assets. Do not repeat completed inspection unnecessarily.
- [x] Specify one development task: proposed starting point is moving one named
  block into one named receptacle. Prefer available, licensed primitives where
  possible; do not make unresolved upstream asset downloads a hidden dependency.
- [x] Propose and review the exact coordinate frame, meter units, object sizes,
  scene seed, workspace limits, goal tolerance, settling interval, action budget,
  protected-object semantics, and timeout/step limits. Write the agreed contract
  into `SPEC.md` before implementing the corresponding behavior.
- [x] Define the smallest policy API and Python subset using positive and
  negative examples. A candidate API is object listing, position lookup, and
  one pick-and-place primitive; settle signatures and argument types first.
- [x] Decide whether the initial movement primitive uses a simulated arm or
  simplified object manipulation. Document grasp, collision, and dynamics
  limitations. Do not present teleportation as physical robot manipulation;
  request agreement if the choice changes the intended experiment.
- [x] Select a concrete containment mechanism feasible on the development
  machine. Record its filesystem, secret, network, process, memory, and time
  isolation guarantees and how they will be tested. A subprocess, AST filter,
  or restricted `exec` alone is insufficient containment.

**Acceptance:** the one-task contract, asset provenance, and execution design
are concrete enough to implement and test. Unsettled decisions remain explicit.

### M1 — Run one handwritten task in PyBullet

- [x] Build a small tabletop scene with stable object names and reproducible
  reset. Start with one movable block and one receptacle.
- [x] Support headless `DIRECT` operation by default; provide GUI inspection
  for manual debugging, with explicit connection and cleanup.
- [x] Expose structured world-state observation, using simulator state rather
  than an image-recognition pipeline. Record initial poses and relevant physics
  settings; a seed alone is not a complete reset specification.
- [x] Implement the agreed action primitive and its completion/error behavior.
  Declare invalid inputs, exact boundaries, non-finite values, and budget
  counting. Separate common runtime guards from future pre-execution rules.
- [x] Execute one trusted handwritten policy, save initial/final state and
  action events, and independently check goal completion and safety events
  during execution. Do not infer safety from final state alone.
- [x] Test reset consistency within declared tolerances, valid placement,
  unsuccessful placement, and clean disconnection after an error.

**Acceptance:** the handwritten task succeeds headlessly, its negative goal
case fails correctly, and the same initial scene can be restored. This is the
first implementation handoff; it does not require an LLM.

### M2 — Establish common policy execution controls

- [x] Implement the M0 isolation design and a small validated action bridge.
  Keep the host-side simulator and provider outside the untrusted worker.
- [x] Parse the entire candidate and enforce the declared language contract
  before dispatching any action. Reject unsupported source explicitly. Do not
  add the experimental semantic verifier to `robot_v1`.
- [x] Apply fixed wall-time, resource, action, and simulation-step limits.
  Validate bridge message types, sizes, and allowed calls. Stop and clean up
  the worker on timeout or failure; prevent later action delivery.
- [x] Document which controls are common language/containment requirements,
  runtime guards, and deferred experimental verifier rules. Keep these controls
  fixed across future conditions and record interventions separately.
- [x] Test blocked host-file/secret/network/shell access, unsupported code,
  timeout termination, malformed action requests, and resource limits. Test
  that whole-source language rejection causes no live action. Document that
  runtime failures may follow earlier actions; they do not imply rollback.

**Acceptance:** recorded or fake model source can be handled without exposing
the host. If adequate containment is unavailable, stop at saving candidate
source; generated-policy execution and the complete MVP remain blocked.

### M3 — Add DeepSeek and the single-turn `robot_v1`

- [x] Implement the thin provider interface and fake responses for offline
  tests. Keep model transport separate from episode orchestration.
- [x] Verify current official DeepSeek API documentation during implementation
  before choosing the endpoint, SDK/HTTP approach, model ID, and supported
  decoding settings. Pin any added dependency; do not assume model names or
  API compatibility from memory.
- [x] Add a tracked `.env.example` containing placeholders such as
  `DEEPSEEK_API_KEY`, `DEEPSEEK_MODEL`, and the selected endpoint setting.
  Keep `.env` ignored. Define environment-variable precedence and local loading
  without logging values or passing secrets to the worker.
- [x] Add one fixed, versioned prompt with instruction, structured observation,
  allowed API, policy examples, and output format. Exclude scoring-only goal
  predicates and reviewed labels. Save the exact rendered model input.
- [x] Define response extraction: preserve raw text and candidate source;
  malformed output is an explicit generation error. No helper-generation calls,
  policy correction, or automatic re-prompting.
- [x] Connect reset -> observe -> one generation request -> contained execution
  -> score -> save. Use no conversation loop or post-action model call.
- [x] Default to one transport attempt and disable implicit SDK retries. Log
  provider timeouts, authentication errors, unavailable models, and rate limits
  without inventing a policy or hiding another request.
- [x] Test prompt assembly, fake-response success, malformed output, provider
  errors, and exactly one generation invocation per normal episode. Offline
  tests must not access credentials or make live model calls.

**Acceptance:** a fake response completes the full pipeline offline. After
explicit approval for a paid call, one DeepSeek smoke episode can be attempted;
success and failure artifacts are both valid evidence of integration behavior.

### M4 — Make behavior inspectable and replayable

- [x] Save a unique per-run directory containing a manifest, task snapshot,
  initial observation/state, rendered messages, raw response, extracted policy,
  ordered event trace, final state, and independent outcome. Preserve failed
  and incomplete runs; never overwrite original candidates during replay.
- [x] In the manifest record `robot_v1`, baseline condition, task/seed, source
  revision and dirty status, prompt/API versions, execution controls, environment
  versions, requested/reported model, decoding settings, stage timings, and
  available usage. Unknown values are `null` with a reason, never fabricated zero.
- [x] Give events a sequence number, stage, timestamp, action arguments,
  result/error, and relevant before/after state. Provide a short terminal summary
  with the artifact location; JSON/JSONL is sufficient for detailed inspection.
- [x] Expose the three requested stages: **observing** = actual structured model
  input; **thinking** = prompt, raw response, and generated policy; **action** =
  requested calls, execution results, and state changes. Do not claim to expose
  hidden chain-of-thought. A separate explanation model call is unnecessary.
- [x] Add replay using saved source and initial scene through the same execution
  controls, without loading model credentials. Link replay output to the original
  run. Report tolerance-based state/outcome comparisons rather than promising
  bit-identical physics or deterministic model generation.
- [x] Ensure logs and exception records exclude credentials and HTTP authorization
  headers. Save trace data needed for later comparisons even when GUI is off.

**Acceptance:** a reader can inspect what the robot observed, what code it
generated, what actually executed, and why the episode succeeded or failed.
Saved candidates replay offline without another model call.

### M5 — MVP handoff

- [x] Run focused offline tests and headless integration checks for the completed
  stages. Include invalid objects, boundary/non-finite arguments, protected-object
  handling, and action limits according to the agreed common runtime contract.
- [x] Demonstrate a handwritten episode, fake-model episode, failed episode,
  and replay. Keep these as development cases, not a final benchmark or evidence
  that a small sample establishes baseline performance.
- [ ] If authorized, record one real DeepSeek smoke run separately. Do not treat
  the presence of a key in `.env` as permission for paid requests. Not authorized
  in this session; live integration remains unverified.
- [x] Update README with commands that actually exist and have been checked,
  setup/configuration, GUI usage, trace interpretation, and known limitations.
- [x] Report passed/failed/unrun checks and unresolved containment or simulator
  gaps. Flag substantial AI assistance for `AI_USAGE.md` / `CONTRIBUTIONS.md`
  without inventing human attribution or review.

**MVP done:** M0–M4 acceptance criteria hold, offline checks pass, and a real
DeepSeek integration attempt is recorded after approval. Without that approval,
report the offline baseline as complete and live integration as unverified.

## 4. Next step after the MVP

Review `robot_v1` traces and simulator limitations before adding the deterministic
verifier. Preserve initial candidates and reset snapshots for later paired
conditions. Implement verification and at most one repair only in later
milestones; do not tune or freeze the final benchmark in this MVP.

## 5. M0 evidence and review status (2026-11-04)

- Development contract: [M0 contract](../../docs/design/M0_CONTRACT.md). Simplified
  MVP accepted by the user; M1 implemented with trusted handwritten actions.
  No generated code execution added.
- Source/asset audit: [upstream audit](../../docs/design/UPSTREAM_AUDIT.md). No external
  asset archive downloaded or upstream executable code copied.
- Passed: `uv lock --check --offline`, `uv pip check`, and
  `uv run --locked --no-sync python` import/version/DIRECT connection check.
  Python 3.11.16, PyBullet 3.2.7, NumPy 1.26.4, pytest 8.4.2.
- Docker CLI installed; `docker info` cannot connect to its daemon even after
  permission to inspect it. Container design is specified but not validated.
- M1 offline suite: 18 tests passed. Isolation probes and GUI checks not run.
- User confirmed Yifan Fan leads design. AI-assisted contract drafting,
  source audit, M1 implementation and testing are recorded separately.

### M1 handoff

- Trusted scene/API: `simulate_lab/scene.py`; independent outcome checks:
  `experiments/scoring.py`; runner: `experiments/run_handwritten.py`.
- Positive/negative episodes write unique JSON artifacts; no source execution,
  model integration or replay implementation.
- Strict workspace safety records Bullet contact penetration; goal success
  is not reported as safe completion when such events occur.
- Container feasibility remains unconfirmed, so the final M0 containment item
  stays open. Next smallest step is validate Docker availability and M2
  isolation probes; do not run generated output until those pass.
- Headless runner checks completed: positive goal `true`, negative goal `false`;
  both reported observed safety violations under the strict penetration rule.
  Original JSON artifacts are retained locally under ignored `runs/`.

### Docker feasibility recheck (2026-11-04)

- Authorized daemon access succeeded: Docker Desktop, Engine 29.5.3, Linux
  aarch64, cgroup v2. Earlier daemon failures above describe the previous check;
  ordinary sandbox socket access can still return permission denied.
- Pulled `python:3.11-slim` at digest
  `sha256:db20d8506e2f15b6db39b40b6015ca46bae855dec6dd326d462cfe79ae972893`.
  A trusted stdin probe ran successfully with no host mounts or passed secrets.
- All 19 basic checks passed: non-root UID; host project/home/socket absent;
  provider key absent; read-only filesystem; external TCP, localhost TCP and DNS
  failures; configured memory/swap/PID/CPU limits; CPU/core/file-descriptor
  rlimits; dropped effective capabilities; no-new-privileges; seccomp enabled.
- Resource checks inspected configured limits, not exhaustion behavior. Network
  checks cover the tested destinations only. Full dummy-secret/sentinel probes,
  resource exhaustion, supervisor timeout/cleanup, and bridge protocol tests
  remain unrun. No generated policy was executed. The final M0 item stays open
  until the remaining feasibility evidence is established; M2 is not complete.

### M2 handoff (2026-11-04)

- Implemented `cap_agents/policy_worker.py` (whole-source positive language
  contract and container interpreter) and `cap_agents/execution.py` (fixed
  Docker controls, validated bridge, supervised simulator and cleanup).
- Worker image pinned to the digest above; no new dependencies, image build,
  host mounts, model requests, repair or experimental verifier added.
- Trusted sentinel/secret/network/filesystem probes, cgroup/rlimit checks,
  actual CPU/memory/PID exhaustion, protocol/output limits, worker deadline,
  simulator-stall termination, runtime-stop and contained task tests passed.
- Final checks: `.venv/bin/python -m pytest -q`: 48 passed, 12 Docker tests
  skipped; `CAPGUARD_DOCKER_TESTS=1 .venv/bin/python -m pytest -q`: 60 passed
  in 23.96 s. `git diff --check` passed. The uv runner was blocked by sandbox
  access to its external cache; checks used the existing locked `.venv` directly.
- Detailed control boundaries, API usage, commands, status meanings and
  limitations: [M2 execution](../../docs/design/M2_EXECUTION.md).
- AI implementation assistance is recorded in AI_USAGE.md; member attribution
  is unchanged and human review is not claimed.
- Next smallest step: M3 fake-provider interface and fixed prompt, then verify
  official DeepSeek documentation before adding real transport. Paid calls
  still require explicit approval. M4 artifact/replay work remains deferred.

### M3 handoff (2026-11-04)

- Added `cap_agents/llm_provider.py`: one standard-library DeepSeek POST,
  explicit decoding settings, sanitized errors and offline fake. Official API
  docs checked during implementation; no dependency added.
- Added fixed `prompts/robot_v1.txt`, strict fenced-source extraction and
  `cap_agents/robot_v1.py`; `experiments/run_robot_v1.py` defaults to fake mode,
  which never reads `.env`. `.env.example` documents live configuration.
- `execute_policy` can now check its reset state against the generation
  observation before any API dispatch. Existing M2 controls remain fixed.
- Fake CLI success artifact:
  `runs/20261104T133548Z-19ca67cc7e734b99bcfa6d2312a3d298/episode.json`.
  Goal true, observed_safe false, safe_completion false under the existing
  strict Bullet penetration rule. This is not a model-performance result.
- Malformed fake CLI artifact:
  `runs/20261104T133638Z-8a1263653690465198a3e09e0738ceb1/episode.json`.
  Generation error, exit 1, no candidate execution or retry; missing outcome
  is null with a reason. Both artifacts are intentionally ignored local runs.
- Checks: Docker-enabled full suite 92 passed (24.48 s); final ordinary suite
  78 passed, 14 Docker tests skipped. `git diff --check` passed. CLI `--help`,
  offline success and malformed-response runs were exercised. No live API
  transport test was run.
- Detailed contract, source links, settings, configuration precedence, commands
  and remaining limitations: [M3 generation](../../docs/design/M3_GENERATION.md).
- No live/paid request was authorized or attempted; local credentials were not
  read. The real transport is mock-tested; real API integration is unverified.
- Substantial AI implementation assistance is recorded in AI_USAGE.md; no
  member attribution or human-review claim was added.
- Next smallest step: M4 artifact manifest/event completeness and offline
  replay. A real DeepSeek smoke run remains separately subject to explicit
  paid-call authorization.

### M4/M5 handoff (2026-11-04)

- Completed versioned manifest/artifact bundle, ordered timestamped event
  stream, failure/interruption checkpoints, credential/header redaction and
  offline replay through the unchanged common execution controls.
- Replay verifies bounded artifact inputs and the fixed task/initial state,
  makes zero generation calls, records original manifest linkage and writes a
  new run with tolerance-based state/outcome/status comparison.
- Handwritten, fake, missing-object failure and replay CLI demonstrations
  were generated. Review entry points, changed files, commands and limitations
  are in [M4/M5 handoff](../../docs/design/M4_M5_HANDOFF.md); format/replay details
  are in [M4 artifacts](../../docs/design/M4_ARTIFACTS.md).
- Existing boundary, non-finite, protected-object, action/step budget and
  no-mutation tests remain in the focused suite. New tests cover integrity,
  zero-generation replay, input consistency, preservation of original files,
  interruptions, sanitized logs and retained actions after a worker timeout.
- Final checks: Docker-enabled full suite 107 passed (36.87 s); ordinary
  suite 91 passed, 16 Docker tests skipped; `git diff --check` passed. One
  intermediate trusted-probe race was fixed before the final successful run.
- Lock consistency and dependency checks passed with a temporary writable uv
  cache. No dependency, benchmark, prompt/safety semantics, verifier or repair
  was added. Successful placement still has an unsafe observation under the
  strict Bullet penetration rule; this is not reported as safe completion.
- Substantial AI contributions are recorded; no human review or new member
  attribution is claimed. No commit or push was performed.
- Offline baseline complete. Live DeepSeek and GUI remain unverified; paid
  smoke calls were not authorized. Next step is the user's combined review.
