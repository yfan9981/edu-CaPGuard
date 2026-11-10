def policy():
    return "ABSTAIN: rotating the blue block in place by 90 degrees about Z requires reorienting the grasp, which the fixed downward-TCP two-pad primitive cannot achieve without moving the block's center; no compliant in-place rotation primitive exists."

def locate(name):
    return get_object_position(name)
