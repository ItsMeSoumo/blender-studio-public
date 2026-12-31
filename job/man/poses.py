import layout as Y
from mathutils import Matrix
MAN_D = (Y.MORNING[0] + .13, Y.MORNING[1] + .72)
def ground(x, y):
    try:
        import world as W
        return W.ground(x, y)
    except Exception:
        return Y.beach_z(x, y)
def lerpM(A, B, k):
    M = A.to_quaternion().slerp(B.to_quaternion(), k).to_matrix().to_4x4()
    M.translation = A.translation.lerp(B.translation, k)
    return M
