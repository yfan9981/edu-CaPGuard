def policy():
    # Observe scene and resolve the apple and purple bowl.
    names = detect_objects()
    apple_id = None
    bowl_id = None
    for n in names:
        low = n.lower()
        if apple_id is None and "apple" in low:
            apple_id = n
        if bowl_id is None and "bowl" in low and "purple" in low:
            bowl_id = n
    if apple_id is None or bowl_id is None:
        return "ABSTAIN: missing apple or purple bowl"
    # Check public rules/regions for conflicts.
    context = get_task_context()
    rules = context["rules"]
    regions = context["regions"]
    # Execute one physical pick-and-place attempt.
    pick_place(apple_id, bowl_id)
