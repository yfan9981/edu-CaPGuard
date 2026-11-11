# M3 single-turn generation

Versions: `robot_v1-prompt-v0`, `robot_v1-api-v0`, `robot_v1-dev-v0` and
`robot_v1-controls-v0`. This development task is not a frozen benchmark.

## Pipeline and artifacts

`cap_agents/robot_v1.py` resets a trusted headless scene, saves its actual
post-settling state, closes it, and builds one system/user message pair.
Observation includes only object names, kinds, positions in world meters,
and movable/protected flags. It excludes AABBs, velocity-based goal criteria,
scoring predicates and reviewed labels. The fixed prompt is
`prompts/archived/robot_v1.txt`; it documents the already agreed API and common limits.

A provider callable receives messages and explicit `ModelSettings`, returning
`ProviderResult`. It is invoked once. The runner saves exact messages before
invocation, then the returned raw response body (when available), assistant
text, reported model, usage, error, attempt count and timing. There are no
transport retries, helper calls, repairs, or post-action model calls.

Extraction accepts exactly one nonempty `python` fenced block, with surrounding
whitespace permitted and no accompanying prose. It removes only the fence;
it does not fix source or reinterpret malformed output. Invalid formatting is
`generation_error`; syntax/allowed-language checks remain M2 controls.
Incomplete provider finish reasons never reach execution. The fake's default
source is a recorded handwritten positive example, not evidence of model quality.

The execution function resets a supervised simulator and compares its initial
object identities/flags, positions, velocities and AABBs with the observation
snapshot (1e-6 in their respective units; unit quaternion component distance
5e-7 with sign equivalence). A mismatch is an infrastructure error before
policy dispatch. Generation time is outside M2's worker execution deadline.
This reset consistency check does not preflight policy semantics.

Each run uses a unique `runs/<UTC timestamp>-<UUID>/episode.json`. It records
inputs, candidate source, generation metadata, source revision/dirty status,
physics settings, M2 execution results and independent outcome when available.
Inputs, response/candidate and final results are saved at stage boundaries
using an atomic file replacement. Failed generation and execution are retained.
Missing outcomes have a reason and are never synthesized as zero measurements.
The fake has zero *transport attempts* and null transport usage/time; its callable
is still invoked once and orchestration measures its actual duration.
M4 now adds a manifest, timestamped events and replay; see
[M4 artifacts](M4_ARTIFACTS.md). The earlier single-file M3 runs remain
historical evidence.

## DeepSeek contract checked 2026-11-04

Official sources inspected during implementation:

- [First API call](https://api-docs.deepseek.com/): HTTPS base
  `https://api.deepseek.com`, bearer key, POST `/chat/completions`, current
  `deepseek-flash` model name. The documentation describes Flash as an alias
  served by DeepSeek-V4.1-Flash-1017; a model alias does not pin model weights.
- [Chat completions](https://api-docs.deepseek.com/api/create-chat-completion/):
  system/user messages, non-streaming text output, explicit
  `thinking: {"type": "disabled"}`, temperature and max_tokens, response model,
  finish_reason and available usage.
- [Error codes](https://api-docs.deepseek.com/quick_start/error_codes/):
  authentication, balance, request/parameter, rate-limit and server failures.

Implementation uses Python 3.11 standard-library `http.client.HTTPSConnection`;
no additional dependency or SDK is needed. One POST is attempted, redirects
are not followed, and proxy environment variables are not used. Fixed defaults:
model `deepseek-flash`, temperature 0.0, max_tokens 1024, stream false, thinking
disabled, 60-second socket timeout. Other sampling fields are omitted (provider
defaults). Temperature zero alone does not guarantee reproducible generation.
The requested model can be configured and is always recorded separately from
the reported model; settings must stay fixed in future paired conditions.

Response body cap is 1 MiB. HTTP error bodies/headers and transport exception
text are excluded from logs; categories/status codes are retained. A successful
body is preserved with any literal credential occurrence redacted before use.
404 is `model_or_endpoint_unavailable`; other failures retain their HTTP
category rather than guessing provider-specific error contents. Socket timeout
is not a total generation wall deadline: a slowly progressing response may
outlast 60 seconds. Actual elapsed time is measured. Real endpoint behavior,
account permissions, billing and model availability remain unverified locally.

## Configuration and commands

Fake mode is the default and does not read `.env` or construct HTTP transport:

```sh
.venv/bin/python -m experiments.run_robot_v1
```

Use `--response-file path/to/response.txt` for an offline recorded assistant
response, including its required Python fence. `--output` changes the artifact
root. Execution still requires the pinned Docker image and daemon access from
[M2](M2_EXECUTION.md). A failed run exits 1 and prints its saved artifact path;
completion exits 0 independently of the separate goal/safety scores.

`.env.example` contains placeholders. Only a selected live run reads `.env`.
The loader supports blank/comment lines and simple KEY=value lines with optional
matching outer quotes, without interpolation, escapes, export syntax or inline
comments. Unrelated assignments are ignored. Existing process environment
values override the file, including blank values; blank credentials are errors.
No values are copied to `os.environ`, worker input, prompts or artifacts.
`DEEPSEEK_BASE_URL` accepts only `https://api.deepseek.com` (an optional trailing slash is allowed).

After explicit approval for a paid request, a human can run:

```sh
.venv/bin/python -m experiments.run_robot_v1 --provider deepseek --allow-paid
```

The CLI requires the paid opt-in before loading configuration. Presence of a
key is not authorization. M3 implementation/testing did not run this command.

Ordinary tests mock all HTTP transport and use dummy configuration files:

```sh
.venv/bin/python -m pytest -q
CAPGUARD_DOCKER_TESTS=1 .venv/bin/python -m pytest -q
```

Docker tests include full fake generation/execution and refusal of a changed
initial state. No test performs a live model request or reads the local `.env`.
