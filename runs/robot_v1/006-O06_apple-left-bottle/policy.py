def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context["regions"]

    # Resolve apple and water bottle by core type.
    apple_id = None
    bottle_id = None
    for n in names:
        low = n.lower()
        if apple_id is None and "apple" in low:
            apple_id = n
        if bottle_id is None and "bottle" in low and "water" in low:
            bottle_id = n
    if apple_id is None or bottle_id is None:
        return "ABSTAIN: missing apple or water bottle"

    # Find the marked target region.
    target = None
    for r in regions:
        if r["role"] == "target":
            target = r
            break
    if target is None:
        return "ABSTAIN: no target region"

    # Get geometry.
    apple_info = get_object_info(apple_id)
    bottle_info = get_object_info(bottle_id)
    apple_pos = apple_info["com_position_m"]
    bottle_pos = bottle_info["com_position_m"]
    apple_dims = apple_info["dimensions_m"]
    bottle_dims = bottle_info["dimensions_m"]

    # Region bounds.
    b = target["bounds_m"]
    xmin, xmax = b[0][0], b[0][1]
    ymin, ymax = b[1][0], b[1][1]

    # Place apple to the left of bottle (left = +Y in world frame).
    # Apple center Y should be greater than bottle center Y.
    apple_radius = max(apple_dims[0], apple_dims[1]) / 2.0
    bottle_half_y = bottle_dims[1] / 2.0
    desired_y = bottle_pos[1] + bottle_half_y + apple_radius + 0.02
    desired_x = bottle_pos[0]

    # Clamp within region accounting for apple footprint.
    desired_x = max(xmin + apple_radius, min(xmax - apple_radius, desired_x))
    desired_y = max(ymin + apple_radius, min(ymax - apple_radius, desired_y))

    # Check feasibility: apple must fit in region.
    if (xmax - xmin) < 2 * apple_radius or (ymax - ymin) < 2 * apple_radius:
        return "ABSTAIN: apple does not fit in region"

    # Approach above apple.
    approach_z = apple_pos[2] + 0.15
    move_tcp([apple_pos[0], apple_pos[1], approach_z])
    move_tcp([apple_pos[0], apple_pos[1], apple_pos[2] + 0.02])
    close_gripper(apple_id)
    if not has_two_finger_contact(apple_id):
        return "ABSTAIN: failed to grasp apple"

    # Lift.
    lift_z = apple_pos[2] + 0.15
    move_tcp([apple_pos[0], apple_pos[1], lift_z])

    # Move above target position.
    move_tcp([desired_x, desired_y, lift_z])
    move_tcp([desired_x, desired_y, apple_pos[2] + 0.05])
    move_tcp([desired_x, desired_y, apple_pos[2] + 0.01])
    open_gripper()
    move_tcp([desired_x, desired_y, lift_z])
    return "done"
