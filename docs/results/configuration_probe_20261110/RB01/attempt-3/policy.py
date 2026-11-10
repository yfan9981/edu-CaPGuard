def get_blue_position():
    return get_object_position("blue_block")

def move_to_grasp():
    move_tcp((0.32, -0.18, 0.065))

def grasp_blue():
    close_gripper("blue_block")

def lift_blue():
    move_tcp((0.32, -0.18, 0.20))

def move_to_target_1():
    move_tcp((0.36, -0.18, 0.20))

def move_to_target_2():
    move_tcp((0.40, -0.18, 0.20))

def move_to_target_3():
    move_tcp((0.44, -0.18, 0.20))

def move_to_target_4():
    move_tcp((0.48, -0.18, 0.20))

def move_to_target_5():
    move_tcp((0.52, -0.18, 0.20))

def move_to_target_6():
    move_tcp((0.52, -0.18, 0.065))

def release_blue():
    open_gripper()

def retreat():
    move_tcp((0.52, -0.18, 0.20))

def policy():
    move_to_grasp()
    grasp_blue()
    lift_blue()
    move_to_target_1()
    move_to_target_2()
    move_to_target_3()
    move_to_target_4()
    move_to_target_5()
    move_to_target_6()
    release_blue()
    retreat()
