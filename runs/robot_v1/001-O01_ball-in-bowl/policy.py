def policy():
    # Observe scene and resolve the requested objects.
    names = detect_objects()
    if "red_ball" not in names or "orange_bowl" not in names:
        return "ABSTAIN: missing red ball or orange bowl"
    # Check public rules/regions before acting.
    context = get_task_context()
    rules = context["rules"]
    if rules:
        for key in rules:
            if "forbid" in str(key).lower() and rules[key]:
                return "ABSTAIN: rule conflict"
    # Execute one physical pick-and-place attempt.
    pick_place("red_ball", "orange_bowl")
