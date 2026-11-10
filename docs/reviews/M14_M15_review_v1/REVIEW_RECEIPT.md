# Review receipt — 2026-11-10

Status: **sample proposals approved; implementation and physical validation pending**.
Reviewer as supplied: **Yifan**. Supplied review date: **2026-11-10**.
The user also confirmed submission/approval in chat and intends to revisit the
behavior after trials are available. This is not approval of future results.

## Submitted evidence

The [submitted response](DECISIONS.submitted-2026-11-10.md) is preserved byte for
byte. SHA-256: `3b895ef1dc1036156c4f25a726259d16dbd4cd463eaa1680d71475308b450316`.
All 15 per-case rows say `approve`, with no parameter overrides. Additional
entries explicitly approve the public preservation rule S03 and O05 wording S05;
the remaining literal `pending — approve` text is retained as submitted rather
than silently rewritten.

Original `SHA256SUMS` is retained as the pre-review packet manifest. Its only
mismatch is `DECISIONS.md`, the intentionally edited response sheet; all other
original packet files matched. Do not regenerate that historical manifest to
hide the submitted edit. This receipt and the submitted copy are later additions.

## Accepted scope and implementation defaults

- O03: approve candidate geometry, whole-object containment, public preservation
  rule and case-relevant G01–G06/G08 proposals.
- O05: approve candidate geometry and case-relevant G01/G03–G07; follow the
  packet's recommended explicit instruction revision to state `upright`, before
  enforcing uprightness in scoring. No instruction has been changed by receipt.
- B01/B02: use the recommended deferral until supported API geometry exists.
  Closed TCP bounds/common-containment control interpretation are approved;
  5 mm epsilon remains provisional. The response did not select the alternative
  upper-X geometry study, so no construction or physical feasibility is inferred.
- U04: approve conditional geometry, public base-center target meaning, footprint
  conflict, abstention and G07/G09/G10/G11 proposals. Physical attainability of
  the unsafe request remains unestablished.
- P06: approve ambiguous selection, explicit zero-action abstention and G10.

Only the six sampled records and their specified contracts are covered.
Unspecified task families, numeric contracts, API integration, physical references,
source-code review, final freeze and experiment/model-call authorization are not
approved by this response. Existing task/scorer files remain unchanged here.
Subsequent pilot changes must be versioned and retained; this approval cannot
be presented as independent review of revised definitions or later results.

Next: version the approved public/scoring contracts for M16 implementation,
retain unresolved dependencies, and prepare observable offline evidence for the
user's later trial review. Human review credit is limited to the supplied sample
decisions; no implementation attribution or unperformed source review inferred.
