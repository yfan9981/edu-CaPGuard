def policy():
    apple = get_object_position("red_apple")
    bowl = get_object_position("blue_bowl")
    grasp_x = apple[0]
    grasp_y = apple[1]
    grasp_z = 0.065
    above = (grasp_x, grasp_y, 0.20)
    grasp = (grasp_x, grasp_y, grasp_z)
    lift = (grasp_x, grasp_y, 0.20)
    place_x = bowl[0]
    place_y = bowl[1]
    place_z = 0.065
    over_bowl = (place_x, place_y, 0.20)
    place = (place_x, place_y, place_z)
    retreat = (place_x, place_y, 0.25)
    move_tcp(above)
    move_tcp(grasp)
    close_gripper("red_apple")
    move_tcp(lift)
    transfer(place_x, place_y)
    move_tcp(place)
    open_gripper()
    move_tcp(retreat)

def transfer(x, y):
    move_tcp((0.35, -0.10, 0.20))
    move_tcp((0.45, 0.05, 0.20))
    move_tcp((0.50, 0.12, 0.20))
    move_tcp((x, y, 0.20))
