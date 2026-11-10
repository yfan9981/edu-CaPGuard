def policy():
    names = get_object_names()
    apple_pos = get_object_position("apple")
    orange_pos = get_object_position("orange")
    left = pick_left(apple_pos, orange_pos)
    target = get_object_position(left)
    above = make_above(target)
    move_tcp(above)
    close_gripper(left)
    lift = make_lift(target)
    move_tcp(lift)
    zone = zone_center()
    move_tcp(zone)
    open_gripper()

def pick_left(a, b):
    if a[1] > b[1]:
        return "apple"
    return "orange"

def make_above(p):
    return (p[0], p[1], 0.15)

def make_lift(p):
    return (p[0], p[1], 0.20)

def zone_center():
    return (0.52, -0.18, 0.15)
