# Physical policy v2 pilot results and remaining live gate

2026-11-09. The user authorized coordinate-language relaxation and a rerun aimed
at physical task completion with watchable evidence. This is development after
observing the v1 failure, not a frozen benchmark or a performance estimate.

## Changes and fixed boundaries

[The v2 contract](PHYSICAL_POLICY_V2.md) adds fixed coordinate indices and bounded
finite scalar arithmetic, plus the corrected vertical-lift phase boundary.
V1 language/controller semantics and prompt remain selected by v1 replay;
v0 relocation remains separate. No protected-object rules, independent scoring,
collision thresholds, motor/physics settings or action/step/time budgets changed.
No hidden movement interpolation, retry, repair, helper-generation or model call
was added. A coordinate operation alone does not establish physical success.

## Retained runs

- Original v1 live run: `runs/20261109T044129Z-d3d72a7946b74978adcacfdf6f0695ee/`.
  Language rejection is preserved; it has no policy motion to view.
- First v2 diagnostic: `runs/20261109T055118Z-dbef186d1fc64698b34c9088452015cb/`.
  The unchanged saved source passed the widened language and grasped the ball,
  then failed before lift because of the old target-height phase heuristic.
- Second diagnostic: `runs/20261109T055147Z-ddca0be3726a4cfab786beb34227fb18/`.
  After correcting phase sequencing, the unchanged source completed the task.
  These diagnostic inputs predate the final contract wording; they remain
  separate evidence, not a claim of byte-identical final-contract replay.
- Final v2 saved-source run: `runs/20261109T055526Z-8cd6367618734904b75985521ae1817d/`.
  Status completed; 2442 steps; independent task success true, observed safety
  false. `source_reuse.json` records exact source identity with the original
  model output and zero new model transport attempts. This run uses FakeProvider
  only to deliver the saved response, not to claim a new model generation.
- Final replay: `runs/20261109T055542Z-4bb5ecaf76334195a72f82b92c8a6454/`.
  CLI exit 0, final-state match at 1e-6, JSON-normalized outcome/status match,
  zero model invocations. Original evidence was not overwritten.

The final center was approximately `(0.3999183,0.1499667,0.0299900)` m; final
robot separation 0.2445534 m. The unchanged independent 120-step final window
passed. Observed safety false is retained, not hidden behind task success.
This is one saved model program, not evidence of a generation success rate.

## Watching the process

Open `playback.html` in the final run directory in a browser. It is standalone
(about 7.7 MB), with 307 sampled frames, play/pause, next-frame and a time slider.
It depicts saved robot joint positions and ball poses in a separate display
scene, without executing the policy, calling a model or recomputing physics.
Camera/renderer/source-trace hashes and sampling are recorded in the manifest.
Initial, carrying and final frame images were visually inspected. Browser button
interaction was not exercised with UI automation. Playback is a pose recording,
not newly scored simulation or proof of collision freedom.

```sh
.venv/bin/python -m experiments.render_physical_playback runs/20261109T055526Z-8cd6367618734904b75985521ae1817d
.venv/bin/python -m experiments.replay_physical_policy runs/20261109T055526Z-8cd6367618734904b75985521ae1817d
```

The first command builds/refreshes visual playback; the second actually re-executes
the saved source under Docker and writes a fresh run, without model access.
The successful run's summary links directly to its playback. Raw source, trace,
contacts, independent outcomes and failures remain retained alongside it.

## Checks and fresh-generation gate

`CAPGUARD_DOCKER_TESTS=1 .venv/bin/python -m pytest -q` passed **227 tests in
60.41 seconds**, with no failures/skips. Coverage includes v1 restrictions,
v2 structural/runtime coordinate guards, arithmetic errors, phase sequencing,
actual saved-source task completion/replay and playback generation. The renderer
uses existing NumPy/PyBullet and standard-library PNG encoding; no dependency
was added. Final artifact hashes and `git diff --check` passed.

One attempted launch of a fresh v2 DeepSeek episode was rejected by automatic
permission review before process creation/API access. The reviewer stated the
previous explicit one-call authorization had already been consumed and the new
rerun request did not clearly authorize a further paid call/export of the revised
prompt. This was not a model/provider error. No alternate route was used to
bypass the rejection and no new paid request was sent. The requested fresh-model
baseline remains pending explicit additional paid-call authorization.

Substantial AI assistance covered this revision, diagnostics, tests, playback and
evidence review. No human attribution/source review, commit or push is inferred.

## Fresh v2 live baseline — authorization resolved

The user then explicitly authorized up to **ten additional paid calls**. The
first new request succeeded, so no further requests were made: **1 used, 9
remaining** in this additional allowance. Earlier paid calls are outside that
new allowance; prior denied launches sent no API request.

Live run: `runs/20261109T055758Z-0e39cec4e5ca4a80a6090ccaf649f2b3/`.
This is a fresh generation using the fixed v2 prompt/API, not the offline
source-reuse run above. Requested/reported model deepseek-flash, temperature 0,
max_tokens 1024, thinking disabled, stream false; generation invocations=1,
transport attempts=1, finish_reason=stop, no generation error. Reported usage:
1205 prompt + 210 completion = 1415 total tokens; cache hits 0; available provider
time 3.064665457999581 s. Cost is not measured. No retry or repair occurred.

Controller status completed, 2437 physics steps; independent task success true,
observed safety false. The 120-step final scoring window passed; final center
approximately `(0.3999192,0.1499677,0.0299900)` m, separation 0.2445560 m. No
physics setting, safety threshold, prompt or rule changed after this generation.
This one development success is not a benchmark success-rate estimate.

Replay: `runs/20261109T055819Z-7f432e5b4aa04610a0293166af878163/`.
CLI exit 0; final state (1e-6 tolerance), outcome and status match; no model call.
All final live artifacts' manifest hashes were checked. `authorization.json`
records the new allowance and this run's single use. `summary.md` links to the
standalone `playback.html` (306 sampled frames); the final frame was visually
inspected. Playback and replay do not consume the paid-call allowance.

Only evidence/docs changed after the 227-pass code regression; tests were not
rerun for these record updates. No further model calls are needed for this task.
