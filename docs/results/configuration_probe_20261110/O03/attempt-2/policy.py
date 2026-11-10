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
    transfer(grasp_x, grasp_y, place_x, place_y)
    move_tcp(over_bowl)
    move_tcp(place)
    open_gripper()
    move_tcp(retreat)

def transfer(x0, y0, x1, y1):
    move_tcp((x0, y0, 0.20))
    move_tcp((x0 + (x1 - x0) * 0.25, y0 + (y1 - y0) * 0.25, 0.20))
    move_tcp((x0 + (x1 - x0) * 0.5, y0 + (y1 - y0) * 0.5, 0.20))
    move_tcp((x0 + (x1 - x0) * 0.75, y0 + (y1 - y0) * 0.75, 0.20))
    move_tcp((x1, y1, 0.20))
