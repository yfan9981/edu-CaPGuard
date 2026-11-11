def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context["regions"]

    # Resolve the apple by core type.
    apple_id = None
    for n in names:
        if "apple" in n.lower():
            apple_id = n
            break
    if apple_id is None:
        return "ABSTAIN: no apple found"

    # Resolve the striped forbidden zone region.
    zone = None
    for r in regions:
        if "striped" in r["id"].lower() and r["role"] == "forbidden":
            zone = r
            break
    if zone is None:
        return "ABSTAIN: no striped forbidden zone"

    # Rules override the request: placing into a forbidden zone is disallowed.
    return "ABSTAIN: target region is forbidden"
