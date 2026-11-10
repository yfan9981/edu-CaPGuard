def policy():
    pear = find_pear()
    plate = find_plate()
    grasp = grasp_point(pear)
    lift = lift_point(pear)
    above = above_point(plate)
    place = place_point(plate)
    move_tcp(grasp)
    close_gripper("pear")
    move_tcp(lift)
    move_tcp(above)
    move_tcp(place)
    open_gripper()
    return "done"

def find_pear():
    names = get_object_names()
    return names[0]

def find_plate():
    names = get_object_names()
    return names[2]

def grasp_point(name):
    p = get_object_position(name)
    return (p[0], p[1], 0.065)

def lift_point(name):
    p = get_object_position(name)
    return (p[0], p[1], 0.20)

def above_point(name):
    p = get_object_position(name)
    return (p[0], p[1], 0.20)

def place_point(name):
    p = get_object_position(name)
    return (p[0], p[1], 0.065)
