def get_apple():
    return get_object_position("apple_1")

def get_plate():
    return get_object_position("white_plate")

def grasp_pose(com):
    return (com[0], com[1], 0.065)

def lift_pose(com):
    return (com[0], com[1], 0.20)

def place_pose(plate):
    return (plate[0], plate[1], 0.065)

def transfer_waypoints(start, end):
    mid1 = (start[0] + (end[0] - start[0]) * 0.25, start[1] + (end[1] - start[1]) * 0.25, start[2])
    mid2 = (start[0] + (end[0] - start[0]) * 0.5, start[1] + (end[1] - start[1]) * 0.5, start[2])
    mid3 = (start[0] + (end[0] - start[0]) * 0.75, start[1] + (end[1] - start[1]) * 0.75, start[2])
    return (mid1, mid2, mid3)

def policy():
    apple = get_apple()
    plate = get_plate()
    grasp = grasp_pose(apple)
    lift = lift_pose(apple)
    place = place_pose(plate)
    move_tcp(grasp)
    close_gripper("apple_1")
    move_tcp(lift)
    mids = transfer_waypoints(lift, place)
    move_tcp(mids[0])
    move_tcp(mids[1])
    move_tcp(mids[2])
    move_tcp(place)
    open_gripper()
