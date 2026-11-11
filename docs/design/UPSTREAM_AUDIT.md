# Upstream reference and asset audit

Recorded 2026-11-04. Source commit:
`71896d4b6816983672aa6999e2dc92a3cfe904e4`.

- [Interactive_Demo.ipynb](https://github.com/google-research/google-research/blob/71896d4b6816983672aa6999e2dc92a3cfe904e4/code_as_policies/Interactive_Demo.ipynb)
- [Directory README](https://github.com/google-research/google-research/blob/71896d4b6816983672aa6999e2dc92a3cfe904e4/code_as_policies/README.md)
- [Root license](https://github.com/google-research/google-research/blob/71896d4b6816983672aa6999e2dc92a3cfe904e4/LICENSE)

[The historical handoff](../tasks/HANDOFF_M0_to_M9.md) records prior notebook inspection. This audit records specific
cell references and the extraction decision, rather than running the notebook
or repeating environment setup. Cell indices below are zero-based positions
in the notebook JSON `cells` array, including markdown cells.

| Cells | Relevant behavior | Local decision |
| --- | --- | --- |
| 0 | Copyright 2022 Google LLC; SPDX Apache-2.0 | Preserve notices if code is later copied/adapted |
| 2, 4 | Legacy model key/settings, Colab pip installs and asset downloads | Omit; never run credential cell or download commands |
| 5 | LMP, recursive helper generation, exec_safe | Omit; no host exec, helper generation or framework extraction |
| 7 | Object names/colors; workspace X [-0.3,0.3], Y [-0.8,-0.2], Z [0,0.15] | Adapt stable naming and bounded workspace concept; propose table-centered coordinates |
| 8 | Robotiq gripper, contacts and threaded stepping | Omit in proposed simplified M1 |
| 9 | PickPlaceEnv; DIRECT connection, reset, block geometry, UR5e/bowl loading, camera and dynamics | Retain concepts of explicit reset, headless simulation, named bodies; implement new small functions with procedural geometry |
| 12 | get_obj_names, get_obj_pos (XY), put_first_on_second | Adapt to three explicitly typed calls; XYZ lookup and XY target; no NumPy in policy API |
| 14–23 | Prompt/configuration/helper examples and LMP setup | Omit from M0/M1; later fixed single-turn prompt is a new artifact |
| 25–26 | Interactive scene/model execution | Omit; no model calls during M0 |

Cell 9 uses block half-extents 0.02 m and mass 0.01 kg, timestep 1/480 s,
200 settling steps, gravity -9.8 m/s², random separated initial placements,
a UR5e arm and bowl URDF. Proposed local sizes retain the block dimensions
and mass but change timestep, settling and fixed poses explicitly; this is
an adaptation, not equivalent physical behavior or paper reproduction.

## Dependencies and assets

Upstream setup lists NumPy, SciPy, Shapely, astunparse, Pygments, OpenAI,
imageio, imageio-ffmpeg, PyBullet, MoviePy, OpenCV and Colab-specific helpers.
The local M0/M1 design needs only the already locked PyBullet/NumPy runtime
and pytest development dependency. No additional dependency is proposed.

Cell 4 downloads three Google Drive archives via gdown:

| Archive | Drive ID | Decision |
| --- | --- | --- |
| ur5e.zip | 1Cc_fDSBL6QiDvNT4dpfAEbhbALSVoWcc | Not downloaded; archive provenance/license unresolved |
| robotiq_2f_85.zip | 1yOMEm-Zp_DL3nItG9RozPeJAmeOldekX | Not downloaded; archive provenance/license unresolved |
| bowl.zip | 1GsqNLhEl9dd4Mc3BM0dX3MibOI1FVWNM | Not downloaded; archive provenance/license unresolved |

The notebook's Apache license does not establish licenses for those archives.
Propose local table, block, floor and walls built from PyBullet GEOM_BOX;
no external mesh, texture, URDF or pybullet_data asset is needed. These would
be new project geometry definitions. PyBullet remains a third-party runtime,
with its installed distribution licensing retained; no runtime code or assets
are vendored in this change.

Notebook cell 0 and root LICENSE establish Apache-2.0 for notebook source.
No upstream source is copied into runnable project code in M0. Before any
later extraction, preserve relevant copyright/attribution, include the Apache
license, identify modifications, and check applicable NOTICE requirements.
Do not assume this audit licenses third-party assets or omit that check merely
because source was rewritten into a module.
