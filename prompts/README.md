# Generation prompt

The current prompt is [candidate_lightweight_v17.txt](candidate_lightweight_v17.txt),
`candidate-api19-lightweight-v17` / numeric binding 31, for API19.
It includes the geometry-aware `grasp(name)` primitive.
It has three sections: basics, available primitives and few-shot examples.

[The template](candidate_lightweight_v17.template.txt) and
[API19 registry](../softwares/primitives/registry.api19.json) are the editable sources.
The complete `.txt` is the materialized prompt used for exact message/source hashes.
Generation renders dynamically and refuses stale materialized text before a model call.
After an approved source edit, refresh offline:

```sh
uv run --frozen python -m prompts.render_candidate_v17 --write
```

Omit `--write` to preview. Freeze the template, registry, renderer and exact system
text together before any separately authorized experiment. A/B/C share that text.

Superseded prompts live in `archived/`; historical API selectors retain their
version bindings but require explicit `allow_archived=True` selection.
Current experiment entry points never enable it. Do not read archives without
explicit authorization.
