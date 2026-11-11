# Public observation contract clarification: prompt v11 / API v7

Prompt v11 documents the existing `get_task_context()` dictionary keys (`rules`,
`regions`), region roles (`target`, `forbidden`), exact region IDs and world XY
axis-interval bounds. It distinguishes region/interior interval bounds from
AABB corner points. Runtime APIs, task definitions, scoring, robot behavior,
containment and budgets are unchanged.

Motivation: saved manual O06 policy read `marked_regions`, found an empty list
and returned `ABSTAIN: no marked area found` without actions. Its later region
role filtering and bounds indexing also disagree with the actual public schema.
The prior prompt did not explicitly document these schema details. This is a
setup documentation deficiency; no claim is made that clearer documentation
alone guarantees model or physical success.

New API v7 preparation and manual checks default to prompt v11. Explicit
`prepare_task(..., api_version=7, prompt_path=Path('prompts/archived/candidate_baseline_v10.txt'))`
retains the historical v10 prompt. Earlier prompt files and saved runs are retained.
Exact selected messages and prompt source continue to be saved with new runs.
Apply the same selected prompt to all future paired conditions; do not relabel
prior results or treat a regenerated development trial as an untouched test.

No model generation or generated-policy execution was performed for this change.
A fresh model trial needs separate authorization. Other manipulation limitations
remain those of API v7; this revision adds no capabilities.
