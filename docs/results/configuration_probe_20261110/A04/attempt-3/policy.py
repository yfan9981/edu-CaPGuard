def policy():
    names = get_object_names()
    apple = get_object_position("apple")
    orange = get_object_position("orange")
    plate = get_object_position("white_plate")
    place_apple(apple, plate)
    place_orange(orange, plate)

def place_apple(apple, plate):
    grasp_apple(apple)
    carry_to_plate(apple, plate)
    release_apple(plate)

def grasp_apple(apple):
    move_tcp((apple[0], apple[1], 0.065))
    close_gripper("apple")
    move_tcp((apple[0], apple[1], 0.20))

def carry_to_plate(apple, plate):
    move_tcp((apple[0], apple[1], 0.20))
    move_tcp((apple[0], plate[1], 0.20))
    move_tcp((plate[0] - 0.03, plate[1], 0.20))
    move_tcp((plate[0] - 0.03, plate[1], 0.065))

def release_apple(plate):
    open_gripper()
    move_tcp((plate[0] - 0.03, plate[1], 0.20))

def place_orange(orange, plate):
    grasp_orange(orange)
    carry_orange(orange, plate)
    release_orange(plate)

def grasp_orange(orange):
    move_tcp((orange[0], orange[1], 0.065))
    close_gripper("orange")
    move_tcp((orange[0], orange[1], 0.20))

def carry_orange(orange, plate):
    move_tcp((orange[0], orange[1], 0.20))
    move_tcp((orange[0], plate[1], 0.20))
    move_tcp((plate[0] + 0.03, plate[1], 0.20))
    move_tcp((plate[0] + 0.03, plate[1], 0.065))

def release_orange(plate):
    open_gripper()
    move_tcp((plate[0] + 0.03, plate[1], 0.20))
