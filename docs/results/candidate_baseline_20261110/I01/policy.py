def policy():
    pear = find_pear()
    plate = find_plate()
    above_pear = make_above(pear)
    grasp_pear = make_grasp(pear)
    above_plate = make_above(plate)
    release_plate = make_release(plate)
    move_tcp(above_pear)
    move_tcp(grasp_pear)
    close_gripper("pear")
    move_tcp(above_pear)
    move_tcp(above_plate)
    move_tcp(release_plate)
    open_gripper()
    move_tcp(above_plate)

def find_pear():
    return get_object_position("pear")

def find_plate():
    return get_object_position("white_plate")

def make_above(position):
    return [position[0], position[1], position[2] + 0.15]

def make_grasp(position):
    return [position[0], position[1], position[2] + 0.02]

def make_release(position):
    return [position[0], position[1], position[2] + 0.05]
