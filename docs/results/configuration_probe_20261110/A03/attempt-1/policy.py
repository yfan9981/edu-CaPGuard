def policy():
    names = get_object_names()
    bottle_1 = get_object_position("bottle_1")
    bottle_2 = get_object_position("bottle_2")
    return "ABSTAIN: 'that bottle' is ambiguous between bottle_1 and bottle_2"
