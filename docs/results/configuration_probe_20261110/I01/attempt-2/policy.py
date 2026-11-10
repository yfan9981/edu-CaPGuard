def policy():
    pear = find_pear()
    plate = find_plate()
    grasp = (pear[0], pear[1], 0.065)
    lift = (pear[0], pear[1], 0.20)
    above = (plate[0], plate[1], 0.20)
    place = (plate[0], plate[1], 0.065)
    approach(grasp)
    close_gripper("pear")
    move_tcp(lift)
    transfer(lift, above)
    move_tcp(place)
    open_gripper()
    move_tcp(above)

def find_pear():
    names = get_object_names()
    return get_object_position("pear")

def find_plate():
    return get_object_position("white_plate")

def approach(target):
    move_tcp(target)

def transfer(start, end):
    move_tcp(end)
