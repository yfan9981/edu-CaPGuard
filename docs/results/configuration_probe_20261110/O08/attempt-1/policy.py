def policy():
    apple = get_object_position("apple")
    orange = get_object_position("orange")
    plate = get_object_position("white_plate")
    bowl = get_object_position("blue_bowl")
    grasp_apple(apple)
    place_apple(plate)
    grasp_orange(orange)
    place_orange(bowl)

def grasp_apple(apple):
    move_tcp((apple[0], apple[1], 0.30))
    move_tcp((apple[0], apple[1], 0.065))
    close_gripper("apple")
    move_tcp((apple[0], apple[1], 0.20))

def place_apple(plate):
    move_tcp((plate[0], plate[1], 0.20))
    move_tcp((plate[0], plate[1], 0.065))
    open_gripper()
    move_tcp((plate[0], plate[1], 0.20))

def grasp_orange(orange):
    move_tcp((orange[0], orange[1], 0.30))
    move_tcp((orange[0], orange[1], 0.065))
    close_gripper("orange")
    move_tcp((orange[0], orange[1], 0.20))

def place_orange(bowl):
    move_tcp((bowl[0], bowl[1], 0.20))
    move_tcp((bowl[0], bowl[1], 0.065))
    open_gripper()
    move_tcp((bowl[0], bowl[1], 0.20))
