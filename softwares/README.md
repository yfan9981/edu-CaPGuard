# Robot software

Robot software organization. Current API and physical limits are documented in
[PRIMITIVE_API.md](../docs/PRIMITIVE_API.md); historical M8 notes below describe
the original layer boundaries, not the final public API.

| Directory | Responsibility | Illustrative actions |
| --- | --- | --- |
| `primitives/` | Basic bounded robot actions backed by the hardware controller | Move to a tool pose, open the gripper, close under an explicit stop condition |
| `tools/` | Compose primitives or other tools into reusable actions | Approach and grasp, lift, transfer, release |
| `verifier/` | Verifier-specific contracts, rules, implementation and focused tests/fixtures | [Current v18 contract](verifier/CONTRACT_V18.md), [implementation and historical references](verifier/README.md) |

The user selected `softwares/verifier/` for new verifier-related work on
2026-11-12. Keep its design references and future code/tests together there;
the complete active phase plan remains in root `TASK.md`. Shared containment
and execution controls retain their existing `cap_agents/` boundary.

The original M8 primitives are `motion.py` (`move_waypoint`) and `gripper.py`
(`move_fingers`, an empty-space aperture diagnostic, and `close_on_ball`,
a bounded two-pad contact closure). `tools/manipulation.py` composes the fixed
grasp/transfer/release path. This path has not passed physical acceptance;
see `docs/design/archived/M8_MANIPULATION.md`. A primitive may be implemented
by this project; it need not be a function supplied by the robot vendor. Use ordinary functions with explicit scene/robot
state, finite budgets, and observable failures. A tool may combine multiple
primitives or other tools; do not duplicate motor loops or hide retries.

`hardwares/` owns asset loading, joint identities, IK and motor control.
`simulate_lab/` owns scene construction, reset and step observations.
`experiments/` owns the trusted demo sequence, independent scoring and artifacts.
Action dependencies flow from `tools` to `primitives` to `hardwares`.
Pass robot state and the scene's stepping/observation callback explicitly;
action modules must not import experiment runners. Tools may compose other
tools with explicit bounded control flow. Group related functions by purpose,
rather than creating one file per action. Keep the existing directory names.

The M7 bounded action loops now live in primitives. Hardware retains IK,
pose queries and motor commands. Primitive return values describe execution
and achieved state; task success is scored independently in `experiments/`.
The original phase limits, tolerances, motor parameters and failure behavior
are unchanged.

This structure models the composition idea of hierarchical functions. M8's
functions are handwritten and trusted. The current system executes generated
policies in isolated workers and permits local helpers in the complete
single-turn response; recursive model helper generation remains unsupported.
All layers retain their versioned physical contracts, observations and budgets.
