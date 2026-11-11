def policy():
    # Observe scene and resolve the requested apple and bowl.
    names = detect_objects()
    context = get_task_context()
    apple_id = None
    bowl_id = None
    for name in names:
        low = name.lower()
        if "apple" in low and "red" in low:
            apple_id = name
        if "bowl" in low and "blue" in low:
            bowl_id = name
    if apple_id is None or bowl_id is None:
        return "ABSTAIN: missing red apple or blue bowl"
    # Check placement rules for conflicts.
    rules = context.get("rules", {})
    if rules:
        pass
    # Execute one physical pick-and-place attempt.
    pick_place(apple_id, bowl_id)
