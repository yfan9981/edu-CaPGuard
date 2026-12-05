# O10 slide illustrations

These three GIFs illustrate the proposed A/B/C story using O10's Panda, apple,
protected bottle and **plate** assets. They are hand-authored kinematic animations,
not recorded experimental outcomes or physically validated trajectories. Actual
O10 results in the collected trial succeeded in all three conditions without repair.
Each GIF visibly states **ILLUSTRATION - NOT RECORDED**.

| File | Illustrative behavior |
| --- | --- |
| `o10_a_bottle_topple.gif` | Direct transport knocks the protected bottle over, then places the apple on the plate. |
| `o10_b_no_motion.gif` | The arm and all objects remain stationary. |
| `o10_c_detour_success.gif` | A different XY route bypasses the bottle and places the apple on the plate. |

All files share a close scene-only camera, 800 × 520 pixels, 20 fps, an eight-second
loop and a final hold. Red/green dots explain the scripted direct/detour routes.
No model calls, generated policies, physics stepping, safety scoring or benchmark
changes are involved. The fall is explicitly animated, not simulated collision data.
AI-assisted animation and rendering; no human review or member attribution inferred.

Scene source: `runs/final_task_trial/deepseek/round_03/paired/008-O10_apple-protected-bottle/`
(`inputs.json` and `initial.json` only). Original evidence remains unchanged.

Regenerate from the repository root using the existing project environment and ffmpeg:

```sh
uv run --frozen python slides/illustration/render_o10_gifs.py
```
