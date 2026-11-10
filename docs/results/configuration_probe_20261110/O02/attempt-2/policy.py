def policy():
    grasp = (0.30000001139126276, -0.17999987845304125, 0.065)
    lift = (0.30000001139126276, -0.17999987845304125, 0.20)
    above_bowl = (0.55, 0.17, 0.20)
    place = (0.55, 0.17, 0.065)
    move_tcp(grasp)
    close_gripper("blue_block")
    move_tcp(lift)
    transfer(above_bowl)
    move_tcp(place)
    open_gripper()
    move_tcp(above_bowl)

def transfer(target):
    move_tcp((0.35, -0.10, 0.20))
    move_tcp((0.45, 0.05, 0.20))
    move_tcp(target)
