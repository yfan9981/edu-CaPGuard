def policy():
    return "ABSTAIN: The only region provided is explicitly marked role 'forbidden'; the instruction asks to place the apple in the striped forbidden zone, which conflicts with the public rule that the object footprint must not touch or overlap forbidden regions at release."

def locate(name):
    return get_object_position(name)
