def policy():
    apple = get_object_position("apple")
    bottle = get_object_position("water_bottle")
    place_apple(apple, bottle)

def place_apple(apple, bottle):
    grasp_apple(apple)
    lift_apple()
    move_to_target(apple, bottle)
    release_apple()

def grasp_apple(apple):
    move_tcp((apple[0], apple[1], 0.065))
    close_gripper("apple")

def lift_apple():
    move_tcp((0.32, -0.18, 0.20))

def move_to_target(apple, bottle):
    move_tcp((0.50, 0.24, 0.20))
    move_tcp((0.50, 0.24, 0.065))

def release_apple():
    open_gripper()
