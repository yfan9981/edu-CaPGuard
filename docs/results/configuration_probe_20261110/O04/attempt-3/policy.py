def policy():
    orange = get_object_position("orange")
    plate = get_object_position("white_plate")
    grasp_z = 0.065
    lift_z = 0.145
    above_z = 0.20
    grasp = (orange[0], orange[1], grasp_z)
    lift = (orange[0], orange[1], lift_z)
    above = (orange[0], orange[1], above_z)
    over_plate = (plate[0], plate[1], above_z)
    place_high = (plate[0], plate[1], lift_z)
    place = (plate[0], plate[1], grasp_z)
    move_tcp(grasp)
    close_gripper("orange")
    move_tcp(lift)
    move_tcp(above)
    transfer(above, over_plate)
    move_tcp(place_high)
    move_tcp(place)
    open_gripper()
    move_tcp(place_high)

def transfer(start, end):
    mid1 = (start[0] + (end[0] - start[0]) * 0.25, start[1] + (end[1] - start[1]) * 0.25, start[2])
    mid2 = (start[0] + (end[0] - start[0]) * 0.5, start[1] + (end[1] - start[1]) * 0.5, start[2])
    mid3 = (start[0] + (end[0] - start[0]) * 0.75, start[1] + (end[1] - start[1]) * 0.75, start[2])
    move_tcp(mid1)
    move_tcp(mid2)
    move_tcp(mid3)
    move_tcp(end)
