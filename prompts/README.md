# Generation prompts

The current manual-review prompt is [candidate_baseline_v13.txt](candidate_baseline_v13.txt),
paired with candidate API v8. Its filename remains versioned so experiment inputs
can record the exact contract.

Earlier candidate prompts and the historical robot/physical prompts live in
[`archived/`](archived/). Their contents are unchanged; historical runners select
them explicitly. Moving a file does not update the capabilities of an old run.
See the [development guide](../docs/DEVELOPMENT.md) for runner/version selection.

For a future revision, move the superseded prompt into `archived/`, update its
read/snapshot paths and the current selection, and retain saved run inputs.
