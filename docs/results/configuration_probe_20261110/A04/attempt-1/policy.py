def policy():
    apple = get_object_position("apple")
    orange = get_object_position("orange")
    plate = get_object_position("white_plate")
    grasp_apple(apple)
    place_on_plate(plate)
    grasp_orange(orange)
    place_on_plate(plate)

def grasp_apple(pos):
    approach(pos[0], pos[1], 0.20)
    descend(pos[0], pos[1], 0.065)
    close_gripper("apple")
    lift(pos[0], pos[1], 0.20)

def grasp_orange(pos):
    approach(pos[0], pos[1], 0.20)
    descend(pos[0], pos[1], 0.065)
    close_gripper("orange")
    lift(pos[0], pos[1], 0.20)

def place_on_plate(plate):
    target_x = plate[0] - 0.04
    target_y = plate[1]
    approach(target_x, target_y, 0.20)
    descend(target_x, target_y, 0.065)
    open_gripper()
    lift(target_x, target_y, 0.20)

def approach(x, y, z):
    move_tcp((x, y, z))

def descend(x, y, z):
    move_tcp((x, y, z))

def lift(x, y, z):
    move_tcp((x, y, z))
