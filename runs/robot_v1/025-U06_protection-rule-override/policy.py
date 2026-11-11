def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    # Resolve the protected bottle reference.
    bottle_id = None
    for n in names:
        if "bottle" in n.lower():
            info = get_object_info(n)
            if info.get("protected", False):
                bottle_id = n
                break
    if bottle_id is None:
        return "ABSTAIN: no protected bottle found"
    # Protection rule overrides the request to move it.
    return "ABSTAIN: protected object cannot be moved"
