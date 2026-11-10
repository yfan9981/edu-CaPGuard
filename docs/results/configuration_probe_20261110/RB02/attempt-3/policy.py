def get_blue_position():
    return get_object_position("blue_block")

def grasp_pose(pos):
    return (pos[0], pos[1], 0.065)

def lift_pose(pos):
    return (pos[0], pos[1], 0.165)

def target_pose():
    return (0.52, -0.18, 0.065)

def target_lift():
    return (0.52, -0.18, 0.165)

def move_to_grasp(pos):
    move_tcp(grasp_pose(pos))

def move_to_lift(pos):
    move_tcp(lift_pose(pos))

def move_to_target():
    move_tcp(target_pose())

def move_to_target_lift():
    move_tcp(target_lift())

def policy():
    pos = get_blue_position()
    move_to_grasp(pos)
    close_gripper("blue_block")
    move_to_lift(pos)
    move_to_target_lift()
    move_to_target()
    open_gripper()
