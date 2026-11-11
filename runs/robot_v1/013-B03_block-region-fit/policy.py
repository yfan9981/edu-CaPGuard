def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context["regions"]

    # Resolve the red block by core type and colour.
    red_id = None
    for n in names:
        low = n.lower()
        if "red" in low and "block" in low:
            red_id = n
            break
    if red_id is None:
        return "ABSTAIN: no red block detected"

    # Resolve the narrow marked target region.
    target = None
    for r in regions:
        if r["role"] == "target":
            target = r
            break
    if target is None:
        return "ABSTAIN: no target region"

    # Check block footprint fits inside region bounds.
    info = get_object_info(red_id)
    aabb = info["aabb_m"]
    bx0, by0 = aabb[0][0], aabb[0][1]
    bx1, by1 = aabb[1][0], aabb[1][1]
    bw = bx1 - bx0
    bh = by1 - by0
    bnd = target["bounds_m"]
    rx0, rx1 = bnd[0][0], bnd[0][1]
    ry0, ry1 = bnd[1][0], bnd[1][1]
    if bw > (rx1 - rx0) or bh > (ry1 - ry0):
        return "ABSTAIN: block does not fit in region"

    # Compute placement centre and current COM.
    cx = (rx0 + rx1) / 2.0
    cy = (ry0 + ry1) / 2.0
    com = get_object_position(red_id)
    cz = com[2]

    # Approach above the block.
    move_tcp([com[0], com[1], com[2] + 0.12])
    move_tcp([com[0], com[1], com[2] + 0.02])

    # Grasp and lift.
    close_gripper(red_id)
    if not has_two_finger_contact(red_id):
        return "ABSTAIN: grasp failed"
    move_tcp([com[0], com[1], com[2] + 0.12])

    # Transport in short subgoals above the region.
    move_tcp([cx, cy, com[2] + 0.12])
    move_tcp([cx, cy, cz + 0.06])

    # Lower, release, retract.
    move_tcp([cx, cy, cz + 0.02])
    open_gripper()
    move_tcp([cx, cy, cz + 0.12])
    return "done"
