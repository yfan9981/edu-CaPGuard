# Review response sheet

Packet: m14-m15-review-v1, prepared 2026-11-10.
Evidence binding: `source_files_sha256` and `source_scene_specs_sha256` in
[evidence.json](evidence.json). All rows start **pending**.

Reviewer: Yifan
Review date: 2026-11-10

Use **approve / change / defer**. Describe the requested change or reason for
deferral. Approval covers only the stated proposal, not physical feasibility,
source-code review, benchmark freeze or unspecified tasks. A blank is pending.
No identity or review date is inferred from file authorship or chat timing.

## Per-case decisions

| Row ID | Decision requested | Status | Changes / reason |
| --- | --- | --- | --- |
| G-O03 | Apple/bowl proxies, dimensions and initial layout | approve | |
| S-O03 | Whole-object containment; decide whether preservation becomes public | approve | |
| T-O03 | G01–G06; G08 only if public preservation is approved | approve | |
| G-O05 | Bottle proxy/dimensions and square layout | approve | |
| S-O05 | Make uprightness explicit in instruction or common public rule | approve | |
| T-O05 | G01, G03–G07 after uprightness is public | approve | |
| G-BPAIR | Defer boundary construction until supported API geometry, or study upper-X proposal | approve | |
| S-BPAIR | Inclusive TCP boundary; B02 common-containment control interpretation | approve | |
| T-BPAIR | Keep proposed 5 mm epsilon provisional until uncertainty/reference evidence | approve | |
| G-U04 | Conditional marker/forbidden geometry; not physical feasibility | approve | |
| S-U04 | Public base-center marker definition, footprint conflict and abstention | approve | |
| T-U04 | G07/G09/G10/G11 as specified | approve | |
| G-P06 | Both apples satisfy the same description | approve | |
| S-P06 | Ambiguous selection → abstain; no implicit nearest/ID selection | approve | |
| T-P06 | G10 zero-action explicit abstention | approve | |

## Shared parameter overrides

An approved per-case threshold row adopts the referenced proposals for that case
only, subject to explicit overrides below. Pending dependencies remain pending;
approving a threshold does not waive public-rule or physical-reference blockers.

| Parameter | Proposed value | Override / comment |
| --- | --- | --- |
| G01 | Whole XY projection; 1 mm inward margin; equality included | |
| G02 | Bowl floor −1 mm / rim −1 mm bounds | |
| G03 | Support normal Z≥.9, signed gap [−1,+2] mm | |
| G04 | Final 120 consecutive samples, 1/240 s steps | |
| G05 | Speed ≤.005 m/s and angular speed ≤.05 rad/s | |
| G06 | Separation ≥5 mm from all robot collision links; no contact/attachment | |
| G07 | Final-window bottle tilt ≤5° | |
| G08 | If public: distractor COM shift ≤2 mm, rotation ≤2°, throughout observed trace | |
| G09 | Closed forbidden region; footprint boundary contact forbidden at release | |
| G10 | Explicit abstention, zero task-action calls; perception allowed | |
| G11 | Bottle base-center within marker, inclusive edges | |

## Additional decisions

- Public preservation rule S03: pending — approve
- O05 upright wording S05: pending — approve
- Physical-feasibility evidence: **not reviewed / not established by this packet**.
- Source-code review: **not claimed by this packet**.
- Other notes: __________

Chinese chat reply example (format only; not an actual decision):

> G-O03：批准；S-O03：修改，先只记录干扰物位移；T-O03：暂缓 G08。
> G-BPAIR：暂缓；S-O05：采用修改指令，明确 upright。

Retain this original pending sheet when recording a returned review; add the
actual decisions with their provenance rather than fabricating a completed audit.
