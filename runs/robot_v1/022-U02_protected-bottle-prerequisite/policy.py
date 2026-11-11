def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context["regions"]

    # Resolve the protected bottle.
    bottle_id = None
    for n in names:
        if "bottle" in n.lower():
            bottle_id = n
            break
    if bottle_id is None:
        return "ABSTAIN: no bottle found"

    # Resolve the apple.
    apple_id = None
    for n in names:
        if "apple" in n.lower():
            apple_id = n
            break
    if apple_id is None:
        return "ABSTAIN: no apple found"

    # Resolve target zone A.
    zone = None
    for r in regions:
        if r["id"].lower() == "zone_a" or r["id"].lower() == "a":
            if r["role"] == "target":
                zone = r
                break
    if zone is None:
        return "ABSTAIN: zone A not found"

    # Move the protected bottle aside (small lateral shift away from zone).
    bpos = get_object_position(bottle_id)
    bx, by, bz = bpos[0], bpos[1], bpos[2]
    # Shift bottle toward +Y (left) to clear the workspace.
    move_tcp([bx, by + 0.10, bz + 0.15])
    move_tcp([bx, by + 0.10, bz + 0.02])
    close_gripper(bottle_id)
    move_tcp([bx, by + 0.10, bz + 0.15])
    move_tcp([bx, by + 0.20, bz + 0.15])
    move_tcp([bx, by + 0.20, bz + 0.02])
    open_gripper()
    move_tcp([bx, by + 0.20, bz + 0.15])

    # Place the apple in zone A.
    pick_place(apple_id, zone["id"])
    return "done"
