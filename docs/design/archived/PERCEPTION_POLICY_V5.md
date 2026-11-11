# Query-grounded development policy: API v5 / prompt v8

User-authorized revision, 2026-11-11. This changes generation inputs and public
perception, not the task definitions, scoring, controller or containment.

The user message is the public natural-language instruction only. Prompt v8
uses a code-completion input/output example and short subgoal comments to guide
observation, reference resolution and action sequencing. The existing chat
transport still returns a complete fenced policy; this is CaP-style prompting,
not a reproduction of the original completion endpoint or recursive generation.
No prose chain-of-thought transcript is requested or required.

`detect_objects()` returns exact scene IDs (no table). `get_object_info(name)`
returns current public geometry/state for one object, including world COM,
asset-origin pose, local components/interior and world AABB. Existing position
and contact queries remain available. These are simulator oracle observations,
not visual detection. No fuzzy language resolver or new model call is involved.

`get_task_context()` returns public task rules and marked regions, including
existing preservation/budget requirements that are absent from some task sentences.
This avoids silently weakening benchmark semantics. Private goals, expected
handling and category labels are excluded. Queries copy values without stepping
physics; all count toward the shared 64 API calls. Detection is instructed before
selection/actions, not enforced by a new experimental verifier.

The allowed workflow language and container image are unchanged. The worker
selects the API allowlist using the recorded language version; v4 cannot call the
new queries. All generated code remains inside Docker. No preflight verifier,
repair, retry or paid trial was added. Future paired conditions must all select
v5/v8 together. Historical v4/v7 inputs and results retain their original meaning.

The single-task `experiments.run_manual_check` entry point defaults to v5/v8;
`--api-version 4` retains v4/v7. Other historical runners retain their selections.
Manual artifacts bind the selected API, exact messages, source and query responses.
