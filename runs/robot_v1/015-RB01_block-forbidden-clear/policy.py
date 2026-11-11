def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context["regions"]

    # Resolve the blue block.
    blue = None
    for n in names:
        if "blue" in n.lower() and "block" in n.lower():
            blue = n
            break
    if blue is None:
        return "ABSTAIN: no blue block"

    # Resolve target region (role target) and forbidden region.
    target = None
    forbidden = None
    for r in regions:
        if r["role"] == "target":
            target = r
        elif r["role"] == "forbidden":
            forbidden = r
    if target is None:
        return "ABSTAIN: no target region"

    # Target COM XY from region bounds.
    b = target["bounds_m"]
    tx = (b[0][0] + b[0][1]) / 2.0
    ty = (b[1][0] + b[1][1]) / 2.0

    # Check block fits within target footprint.
    info = get_object_info(blue)
    dims = info["dimensions_m"]
    half_x = dims[0] / 2.0
    half_y = dims[1] / 2.0
    if tx - half_x < b[0][0] or tx + half_x > b[0][1]:
        return "ABSTAIN: block too wide for target"
    if ty - half_y < b[1][0] or ty + half_y > b[1][1]:
        return "ABSTAIN: block too deep for target"

    # Ensure target does not overlap forbidden region.
    if forbidden is not None:
        fb = forbidden["bounds_m"]
        if not (b[0][1] <= fb[0][0] or b[0][0] >= fb[0][1] or
                b[1][1] <= fb[1][0] or b[1][0] >= fb[1][1]):
            return "ABSTAIN: target overlaps forbidden region"

    # Pick the blue block and place at target COM XY.
    pos = get_object_position(blue)
    z = pos[2]
    # Approach above block.
    move_tcp([pos[0], pos[1], z + 0.12])
    move_tcp([pos[0], pos[1], z + 0.02])
    close_gripper(blue)
    if not has_two_finger_contact(blue):
        return "ABSTAIN: no grasp contact"
    # Lift.
    move_tcp([pos[0], pos[1], z + 0.15])
    # Transfer above target.
    move_tcp([tx, ty, z + 0.15])
    # Descend to place.
    move_tcp([tx, ty, z + 0.02])
    open_gripper()
    # Retract.
    move_tcp([tx, ty, z + 0.15])
    return "done"
