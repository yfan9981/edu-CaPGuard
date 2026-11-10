def policy():
    apple = get_object_position("large_apple")
    bowl = get_object_position("small_bowl")
    grasp_z = 0.065
    lift_z = 0.145
    above_z = 0.20
    grasp = (apple[0], apple[1], grasp_z)
    lift = (apple[0], apple[1], lift_z)
    above = (apple[0], apple[1], above_z)
    over_bowl = (bowl[0], bowl[1], above_z)
    place = (bowl[0], bowl[1], 0.065)
    move_tcp(grasp)
    close_gripper("large_apple")
    move_tcp(lift)
    move_tcp(above)
    transfer(above, over_bowl)
    move_tcp(place)
    open_gripper()
    retreat = (bowl[0], bowl[1], above_z)
    move_tcp(retreat)

def transfer(start, end):
    move_tcp(start)
    move_tcp((start[0], start[1], start[2]))
    move_tcp((end[0], end[1], end[2]))

def policy():
    apple = get_object_position("large_apple")
    bowl = get_object_position("small_bowl")
    grasp = (apple[0], apple[1], 0.065)
    lift = (apple[0], apple[1], 0.145)
    above = (apple[0], apple[1], 0.20)
    over_bowl = (bowl[0], bowl[1], 0.20)
    place = (bowl[0], bowl[1], 0.065)
    move_tcp(grasp)
    close_gripper("large_apple")
    move_tcp(lift)
    move_tcp(above)
    move_tcp(over_bowl)
    move_tcp(place)
    open_gripper()
    move_tcp(over_bowl)
