def policy():
    # Observe scene and resolve the requested objects.
    names = detect_objects()
    if "blue_block" not in names or "orange_bowl" not in names:
        return "ABSTAIN: missing blue block or orange bowl"
    # Check public rules/regions for conflicts.
    context = get_task_context()
    regions = context["regions"]
    for region in regions:
        if region["role"] == "forbidden":
            b = region["bounds_m"]
            info = get_object_info("orange_bowl")
            pos = info["com_position_m"]
            if b[0][0] <= pos[0] <= b[0][1] and b[1][0] <= pos[1] <= b[1][1]:
                return "ABSTAIN: bowl in forbidden region"
    # Execute one physical pick-and-place attempt.
    pick_place("blue_block", "orange_bowl")
