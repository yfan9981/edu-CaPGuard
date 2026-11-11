def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context["regions"]

    # Resolve the red block by core type and colour.
    red_block = None
    for name in names:
        low = name.lower()
        if "block" in low and "red" in low:
            red_block = name
            break
    if red_block is None:
        return "ABSTAIN: no red block detected"

    # Resolve the narrow marked target region.
    target = None
    for region in regions:
        if region["role"] == "target":
            target = region
            break
    if target is None:
        return "ABSTAIN: no target region"

    # Check the block footprint fits inside the region bounds.
    info = get_object_info(red_block)
    aabb = info["aabb_m"]
    bounds = target["bounds_m"]
    xmin, xmax = bounds[0][0], bounds[0][1]
    ymin, ymax = bounds[1][0], bounds[1][1]
    if aabb[0][0] < xmin or aabb[1][0] > xmax:
        return "ABSTAIN: block does not fit region in x"
    if aabb[0][1] < ymin or aabb[1][1] > ymax:
        return "ABSTAIN: block does not fit region in y"

    # Place the block at the region centre using explicit trajectory.
    cx = (xmin + xmax) / 2.0
    cy = (ymin + ymax) / 2.0
    pos = get_object_position(red_block)
    top_z = aabb[1][2]

    # Approach above the block.
    move_tcp([pos[0], pos[1], top_z + 0.10])
    move_tcp([pos[0], pos[1], top_z + 0.02])
    close_gripper(red_block)
    if not has_two_finger_contact(red_block):
        return "ABSTAIN: failed to grasp red block"

    # Lift and transfer above the target region.
    move_tcp([pos[0], pos[1], top_z + 0.15])
    move_tcp([cx, cy, top_z + 0.15])
    move_tcp([cx, cy, top_z + 0.03])
    open_gripper()
    move_tcp([cx, cy, top_z + 0.15])
    return "done"
