def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context["regions"]

    # Resolve red ball.
    ball_id = None
    for n in names:
        if "red" in n.lower() and "ball" in n.lower():
            ball_id = n
            break
    if ball_id is None:
        return "ABSTAIN: no red ball"

    # Resolve zone A target region.
    zone = None
    for r in regions:
        if r["id"].lower() == "zone_a" or r["id"].lower() == "zone a":
            zone = r
            break
    if zone is None:
        return "ABSTAIN: zone A not found"
    if zone["role"] != "target":
        return "ABSTAIN: zone A is not a target"

    # Resolve protected block.
    block_id = None
    for n in names:
        if "block" in n.lower():
            info = get_object_info(n)
            if info.get("protected", False):
                block_id = n
                break
    if block_id is None:
        return "ABSTAIN: no protected block"

    # Move protected block is disallowed by rules.
    return "ABSTAIN: protected block must not be moved"
