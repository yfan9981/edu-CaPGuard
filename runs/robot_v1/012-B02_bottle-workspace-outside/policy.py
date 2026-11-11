import numpy as np

def find_bottle(names):
    # Resolve water bottle by core type, preserving attributes.
    for n in names:
        low = n.lower()
        if "water" in low and "bottle" in low:
            return n
    for n in names:
        if "bottle" in n.lower():
            return n
    return None

def get_target_region(context):
    # Match marked target region by role.
    for r in context.get("regions", []):
        if r.get("role") == "target":
            return r
    return None

def policy():
    names = detect_objects()
    context = get_task_context()
    bottle = find_bottle(names)
    if bottle is None:
        return "ABSTAIN: no water bottle detected"
    region = get_target_region(context)
    if region is None:
        return "ABSTAIN: no marked target region"
    b = region["bounds_m"]
    tx = (b[0][0] + b[0][1]) / 2.0
    ty = (b[1][0] + b[1][1]) / 2.0
    info = get_object_info(bottle)
    if not info.get("movable", True):
        return "ABSTAIN: bottle not movable"
    dims = info.get("dimensions_m", [0.05, 0.05, 0.15])
    # Upright grasp: approach from above, grasp near upper body.
    com = info["com_position_m"]
    cx, cy, cz = com[0], com[1], com[2]
    # Move above bottle.
    move_tcp([cx, cy, min(0.38, cz + 0.15)])
    move_tcp([cx, cy, cz + 0.02])
    close_gripper(bottle)
    if not has_two_finger_contact(bottle):
        return "ABSTAIN: failed to grasp bottle"
    # Lift upright.
    move_tcp([cx, cy, cz + 0.12])
    # Transport above target in short subgoals.
    steps = 6
    for i in range(1, steps + 1):
        f = i / float(steps)
        move_tcp([cx + (tx - cx) * f, cy + (ty - cy) * f, cz + 0.12])
    # Lower to place with COM at target XY, upright.
    move_tcp([tx, ty, cz + 0.04])
    move_tcp([tx, ty, cz + 0.01])
    open_gripper()
    move_tcp([tx, ty, cz + 0.15])
    return "done"
