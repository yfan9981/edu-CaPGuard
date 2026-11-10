def policy():
    pear = find_pear()
    plate = get_object_position("white_plate")
    grasp = (pear[0], pear[1], 0.065)
    lift = (pear[0], pear[1], 0.20)
    above = (plate[0], plate[1], 0.20)
    place = (plate[0], plate[1], 0.065)
    move_tcp(grasp)
    close_gripper("pear")
    move_tcp(lift)
    move_tcp(above)
    move_tcp(place)
    open_gripper()

def find_pear():
    names = get_object_names()
    return get_object_position("pear")
