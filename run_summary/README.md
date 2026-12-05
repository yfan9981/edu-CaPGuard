# Three-round development results

Open [index.html](index.html) in a browser to filter by model, round and task.

- [Result overview](OVERVIEW.md) · [Per-condition CSV](overview.csv) · [Aggregate JSON](overview.json).
- This public source checkout contains aggregate results and the task index. Per-task summaries, playback pages, raw policies and full round bundles are not included.
- In a complete local collection, each round's `tasks/<task>/summary.html` compares A/B/C, and `playback.html` switches between conditions. Index links appear only when the target pages are present.
- Conditions without an execution trace use a clearly labelled initial scene. A safety pass or verifier acceptance does not establish physical task success.
- [Collection manifest](collection_manifest.json) and [saved validation](validation.json) describe the original full local collection, including files absent from this checkout. They are provenance records, not a fresh validation of this public subset. Source paths are relative to the original collection location.

The project owner adopted these existing development results as the final reporting baseline on 4 December 2026. Adoption does not establish an evaluation frozen before collection. Organization of the evidence made no new model calls or policy executions and did not change the original scores.

AI assisted collection and playback preparation; independent human review or individual contributions are not inferred. `build_index.py` requires the complete six local batches and `provenance/` inputs to rebuild the full collection. These inputs are not bundled in this source checkout.
