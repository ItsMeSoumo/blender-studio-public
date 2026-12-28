"""recorded human motion on the robot's own skeleton"""
import math
import numpy as np
from mathutils import Vector as V, Matrix
import crew4
M_ = {}
def moc():
    if 'm' not in M_: M_['m'] = crew4.Mocap()
    return M_['m']
SW = lambda k: k[:-1] + 'R' if k.endswith('.L') else k[:-1] + 'L' if k.endswith('.R') else k
def qc(po, clip, fr, mirror=False):
    """bone rotations and places in robot space (root = where the clip stands on the floor), place of the root on the way, pelvis height"""
    m = moc(); Qn, P = m.at(clip, fr, loop=False); S = np.diag((-1., 1., 1.)); Q, C = {}, {}; H = po.H; k0 = H['hips'].z / .8952
    for b in po.order:
        n = SW(b) if mirror else b
        if n in m.ix: a = Qn[m.ix[n]]; Q[b] = Matrix((S @ a @ S if mirror else a).tolist())
        else: Q[b] = Q[po.B[b].parent.name].copy()
        p = po.B[b].parent; C[b] = V((0, 0, P[2] * k0)) if not p else C[p.name] + Q[p.name] @ (H[b] - H[p.name])
    lo = min(C[k].z for k in ('foot.L', 'foot.R', 'toe.L', 'toe.R')); x = -P[0] if mirror else P[0]; return Q, C, (x * k0, P[1] * k0)
