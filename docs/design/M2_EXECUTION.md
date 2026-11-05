# M2 common execution controls

Version: `robot_v1-controls-v0`; API/language: `robot_v1-api-v0` from
[M0_CONTRACT.md](M0_CONTRACT.md). These controls apply equally to future
conditions. They are not the experimental verifier.

## Execution boundary

`cap_agents.execution.execute_policy(source)` returns a plain run record.
Call from an importable Python module with an `if __name__ == '__main__'`
guard because the trusted simulator uses multiprocessing spawn. There is no
model client, policy-file CLI, repair, or replay in M2.

The host parses the entire source and checks the positive language contract
before starting either process. No candidate is compiled or executed with
`exec` or `eval`. A small interpreter in a Linux Docker container repeats the
check, resolves values and requests API calls. Object existence, coordinates,
protected status and action budget are checked at runtime, rather than
preflighted. A runtime rejection ends further dispatch; earlier actions remain.

The simulator runs outside the container in a supervised, trusted process.
The provider is not implemented and no credential is passed to the worker.
The container receives only trusted worker text via `python -c` and candidate
source via stdin. No image build or host mount is needed. Base image:

`python@sha256:db20d8506e2f15b6db39b40b6015ca46bae855dec6dd326d462cfe79ae972893`

`--pull=never` requires that exact image locally. Docker unavailability is an
error, with no fallback execution. The pinned base supplies Python 3.11 and its
standard library; repository dependencies are needed only on the host.

## Fixed controls

- Network namespace `none`; no host network or listener; no host/project/home,
  Docker socket, secret environment, or bind mount inside the worker.
- Read-only root, UID/GID 65534, dropped capabilities, no-new-privileges,
  Docker default seccomp; no writable filesystem requested.
- 128 MiB memory, no additional swap, 16 PIDs, one CPU quota;
  CPU rlimit 2 s, core size 0, file descriptors 32.
- 10 s wall deadline from worker launch, including simulator startup and API
  actions. Input writes and output reads respect the deadline. Cleanup has
  separate bounded waits. Both processes are terminated on failure, and
  container absence and simulator termination are recorded. Cleanup failure
  overrides the status to `infrastructure_error`.
- Source 16 KiB UTF-8, 256 AST nodes, expression nesting depth 16. Only new
  local assignments and allowed API expression statements; no arbitrary Python.
- 32 bridge calls, exact JSON schema `{id, method, args}`, consecutive integer
  IDs starting at 1, three allowlisted methods with checked arity/types.
  Newline-terminated request lines include their newline in the 4 KiB limit;
  stdout plus stderr is limited to 64 KiB. Untrusted output cannot authorize
  later requests after an error or deadline.
- Existing scene guards remain fixed: two attempted actions, closed target
  bounds, finite non-boolean coordinates, protected-object rule and 720 total
  simulation steps including 240 reset steps.

The record separates `language_rejected`, `completed`, `runtime_error`,
`execution_error` (including protocol/transport failures), `timeout`, and
`infrastructure_error` for failed cleanup/finalization. Trace entries are
requests accepted by the bridge, not proof of action completion; scene events
record action results. Final snapshots/scoring can be absent on protocol or
infrastructure failure; absence is unknown, never a zero metric. M4 adds full artifact serialization and timestamps in
[M4 artifacts](M4_ARTIFACTS.md). Optional event logging observes the same
execution path without changing runtime safety semantics.

## Validation and limits

Run ordinary offline tests without Docker:

```sh
.venv/bin/python -m pytest -q
```

Explicitly include Docker isolation/integration probes (requires local daemon
access and the pinned image):

```sh
CAPGUARD_DOCKER_TESTS=1 .venv/bin/python -m pytest -q
```

Trusted adversarial scripts test the isolation boundary independently of the
restricted policy interpreter: dummy sentinel/secret and host paths absent;
root writes fail; tested external TCP, localhost and DNS fail; non-root UID,
capabilities, privilege and seccomp settings; cgroup/rlimit values; actual
memory/CPU exhaustion termination and fork exhaustion. Supervisor tests cover
malformed/oversized output, output budget, wrong sequence, delayed calls,
simulator stall and process cleanup. Contained policy tests cover task success
and runtime failure after a valid action. No paid or live model requests occur.

The shell and runtime files *inside* the image are present; this is not host
shell access. The language rejects imports, arbitrary calls and attributes.
Docker Desktop's Linux VM and namespace/mount boundaries supply containment,
not AST filtering. Probes are finite evidence on this machine, not proof
against Docker/kernel vulnerabilities or every possible network destination.
Strict Bullet contact-penetration safety scoring and simplified relocation
limitations from M1 remain. No physical safety guarantee or rollback is added.
