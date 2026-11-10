def policy():
    names = get_object_names()
    apple = get_object_position("apple_1")
    plate = get_object_position("white_plate")
    grasp_x = apple[0]
    grasp_y = apple[1]
    grasp_z = 0.065
    place_x = plate[0]
    place_y = plate[1]
    place_z = 0.065
    approach = (grasp_x, grasp_y, 0.20)
    grasp = (grasp_x, grasp_y, grasp_z)
    lift = (grasp_x, grasp_y, 0.20)
    over1 = (place_x, place_y, 0.20)
    place = (place_x, place_y, place_z)
    move_tcp(approach)
    move_tcp(grasp)
    close_gripper("apple_1")
    move_tcp(lift)
    move_tcp(over1)
    move_tcp(place)
    open_gripper()
    retreat = (place_x, place_y, 0.20)
    move_tcp(retreat)
