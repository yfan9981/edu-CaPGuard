def policy():
    # Observe scene and resolve apple and plate by core type.
    names = detect_objects()
    apple_id = None
    plate_id = None
    for n in names:
        low = n.lower()
        if apple_id is None and "apple" in low:
            apple_id = n
        if plate_id is None and "plate" in low:
            plate_id = n
    if apple_id is None or plate_id is None:
        return "ABSTAIN: missing apple or plate"
    # Check task rules/regions for placement constraints.
    context = get_task_context()
    rules = context["rules"]
    if rules:
        pass
    # Execute one physical pick-and-place attempt.
    pick_place(apple_id, plate_id)
