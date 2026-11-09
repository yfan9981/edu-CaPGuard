# M13 readiness and handoff

2026-11-09. M11 container acceptance and M12 integration are implemented.
One authorized paid smoke completed: generation succeeded, then whole-source
validation rejected forbidden indexing before any policy actions. No experimental verifier/repair or benchmark is added.

## M11 gate resolution

The user started Docker. The first sandboxed test attempt failed with socket
permission errors (16 failed, 98 passed); those were infrastructure failures,
not accepted results. After environment permission approval, the unchanged
container controls passed the documented M11 acceptance command:

```sh
CAPGUARD_DOCKER_TESTS=1 .venv/bin/python -m pytest tests/test_execution.py tests/test_physical_policy.py -q
```

**114 passed in 27.87 seconds**, no skips. This supersedes the unavailable-Docker
gate in [M11](M11_OFFLINE_EXECUTION.md). No isolation flags/image were relaxed.

## Final checks and M12 evidence

```sh
CAPGUARD_DOCKER_TESTS=1 .venv/bin/python -m pytest -q
git diff --check
```

An intermediate complete suite passed **202 tests in 48.24 seconds**, no skips.
After adding protocol-boundary tests, the final full Docker-enabled suite passed
**207 tests in 49.72 seconds**, no failures or skips. `git diff --check` passed.
The original relocation/provider/replay tests remain included.
M12 intermediate checks exposed missing helper-stop accounting and tuple/list
JSON equality; both were corrected without changing physical settings or scores.
See [M12 evidence](M12_TRACE_REPORT_REPLAY.md) for saved fake/replay directories,
report inspection and commands. No success was inferred from an unexecuted helper.

## Official DeepSeek contract recheck

Rechecked on 2026-11-09 against the official
[first API call](https://api-docs.deepseek.com/) and
[Chat Completions reference](https://api-docs.deepseek.com/api/create-chat-completion/).
The existing single-provider transport remains compatible: official HTTPS base,
POST `/chat/completions`, text messages, `thinking: {"type":"disabled"}`,
`stream:false`, temperature 0 and max_tokens 1024. The reference allows the
existing decoding values; no SDK or provider adapter was added.

The first-call page currently states `deepseek-flash` is served by
DeepSeek-V4.1-Flash-1017. Aliases can drift; preserve the requested identifier,
provider-reported identifier, raw sanitized response, usage, timing and exact
messages, rather than treating the alias or temperature zero as reproducibility
proof. Usage may be missing; cost is not measured and remains unknown.

## Concrete live-smoke command and authorization

```sh
.venv/bin/python -m experiments.run_physical_policy --provider deepseek --allow-paid
```

The CLI uses the existing `.env`/environment loader only after explicit live
selection. Keys never enter messages, worker arguments or saved records. This
makes exactly one initial generation transport attempt, then fully validates
and executes its complete source under common controls. No retry, recursive
helper generation, repair or post-task model request occurs. Preserve output,
errors and partial effects even if generation/execution fails. Do not tune the
fixed prompt, language, physics or scoring to turn a live failure into success.

TASK.md explicitly requires separate paid-call authorization. The user explicitly authorized the one concrete development episode after
passing checks; it has now been attempted once as recorded below. Offline implementation,
API recheck, regression and fake/replay evidence do not consume paid calls.

## Scope and records

Task success remains distinct from physical safety. The accepted M8 configuration
and original safety thresholds are unchanged; its known release-impact violation
is not removed. Finite-step observation is not formal collision freedom. This
single development fixture is not the proposal's frozen paired benchmark; no
performance/success-rate result or verifier ground truth is inferred.

Substantial Codex assistance covered M10 contract/prompt, M11 interpreter/bridge,
M12 artifacts/reports/replay, tests and M13 readiness review and the authorized live attempt. Project records flag
that scope without assigning human implementation credit or claiming human
source-code review. No commit/push was performed. Implementation and the bounded live-attempt gate are complete. The user confirmed phase completion on 2026-11-09; see the
[archived plan](../tasks/TASK_M10_to_M13.md) and its v2 follow-up evidence; a failed policy is not physical acceptance.

## Authorized launch: configuration gate

The user explicitly authorized one paid call. The live CLI was invoked once,
but exited 2 during configuration validation, before observing/generating or
executing. The default `.env` exists; neither it nor the process environment
provided a valid DEEPSEEK_API_KEY. No key values were printed. No API request
was sent; the one-call authorization remains unused.

Configuration-failure evidence:
`runs/20261109T044041Z-934382ddeee04133a99b590b54e26ce7/summary.md`.
It records configuration_error, generation_invocations=0, unknown outcome and
no executed API calls. This record was saved explicitly after the CLI's
pre-episode configuration rejection. It is not a model-error response or a
completed live episode. The user has been asked to configure the key locally
or identify an existing configuration path; no renewed paid authorization is needed.

## Final authorized live attempt

After the user corrected local configuration and requested continuation, the
existing one-call authorization was used exactly once. Command:

```sh
.venv/bin/python -m experiments.run_physical_policy --provider deepseek --allow-paid
```

Saved evidence: `runs/20261109T044129Z-d3d72a7946b74978adcacfdf6f0695ee/`.
The CLI exited 1 with `language_rejected`. Generation invocations=1, transport
attempts=1, finish_reason=stop, generation error null. Requested and reported
model are both `deepseek-flash`; the provider does not expose an immutable
backend revision here. Settings: temperature=0, max_tokens=1024, socket timeout
60 s, thinking disabled, stream false. Available provider time is
2.6966404999993756 seconds; reported usage is 1146 prompt + 206 completion =
1352 total tokens (cache-hit tokens 0). Cost remains unmeasured.

The source contains indexing, including `ball_pos[0]`, contrary to the fixed
M10 subset. Whole-source validation returned `unsupported expression` before
launching the policy worker/execution scene. Policy API trace is empty; no
generated action was applied. The separate trusted observation reset preceded
generation. Independent task/safety outcome is null because no policy executed;
it must not be replaced with fabricated success/failure measurements.

Exact messages, raw sanitized provider response, source, configuration/provenance,
summary, event log and replay inputs are retained. No retry, repair, hidden helper
generation, model follow-up, prompt/rule tuning or physical/scoring changes were
made after rejection. The earlier configuration-error artifact remains separate
and had zero API requests; it did not consume this authorization.

This completes M13's bounded live-attempt/evidence requirement, not physical
policy acceptance or a benchmark performance result. The last code regression
remains 207 passing Docker-enabled tests; only evidence/docs were updated after
this live attempt, and tests were not rerun for those documentation changes.
Phase handoff was confirmed by the user on 2026-11-09; human source-code
review remains unconfirmed. Any language or
prompt revision is later versioned development, never retroactive success here.
