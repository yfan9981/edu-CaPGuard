# Baseline prompt v4 — geometric API completion

This is a second disclosed prompt-development revision under the same user
100-call authorization. V3 and all its outputs remain retained. V4 changes no
controller, task, scorer, safety threshold, allowed language or model setting.
The original CaP/ProgPrompt sources and methodological differences are listed in
[the v3 research reference](BASELINE_PROMPT_V3.md).

V3 removed the bottle example and reduced the prompt from 920 to 533 words.
Its observed failures exposed an incomplete API description: palm underside Z
alone does not tell a policy whether the hand fits through a receptacle opening.
A disposable-world measurement of the installed Panda collision asset gives
palm bounds relative to the downward TCP approximately
X=[-.03564,.03562], Y=[-.10443,.10799], Z=[.03504,.13492] m.
V4 provides a rounded conservative XY envelope and approximate Z extent, and a
symbolic constraint `tcp_z + .035 > top_z + clearance` for overlapping geometry.
It also distinguishes broad side contacts from tangency on rounded shoulders,
and says not to push a wide palm through a narrow receptacle. This is general
robot/API information, not an object-specific height solution or task reference.
These approximate endpoint envelopes are not an exact swept-volume guarantee.

V3's O04 output also called move_tcp with three positional arguments despite its
one-vector signature. V4 spells out ONE list/tuple argument. The output request
now asks for concise code; syntax examples remain absent. Nonessential AST/source
size and physics-step internals are removed from the model-facing prompt, while
runtime enforcement and action/API/function budgets are unchanged. All helper
arity, typing, control-flow and containment restrictions remain in force.

V4 is 576 words/4126 bytes, versus v2 920 words/6451 bytes: 37.4% fewer words.
The added palm footprint is necessary capability information; numerical gripper
constants describe the shared robot rather than a demonstrated solution pose.

V3 was frozen through its 46 one-shot calls. V4 will be frozen for one more call
on each same six pilots and 40 development tasks, for 92 total calls, below the
new 100-call cap. There is no repair, hidden retry, response selection or final
benchmark claim. Earlier development tasks informed this revision; they are not
untouched held-out tests. Report both revisions, not only the better outcomes.

Current probe selection is v4; explicit v2/v3 selection and source snapshots
preserve history. The legacy one-shot runner remains v1 for historical replay.
Complete task scoring remains limited to O03/O05; a prompt cannot resolve missing
scorers or make a joint-space controller collision-free. Remaining limitations
must be reported from physical traces, not reclassified as model-only errors.
