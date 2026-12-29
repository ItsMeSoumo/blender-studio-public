"""Pose solver in plain numbers. World = rig space: x = his left, -y = his front, z = up, metres, degrees.
A pose is a flat dict (see STAND); solve() turns it into bone matrices, put() writes them on the rig (optional keyframes)."""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler
V = Vector
FN = ['thumb', 'index', 'middle', 'ring', 'little']
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def rot(ax, d):
    return Matrix.Rotation(math.radians(d), 3, ax)


def eul(e):
    """(lean forward, lean to his left, turn to his left)"""
    return rot(Z, e[2]) @ rot(Y, e[1]) @ rot(X, e[0])


def frame(d, n):
    d = d.normalized(); n = (n - d * n.dot(d)).normalized(); return Matrix((d, n, d.cross(n))).transposed()


def slerp(A, B, t):
    return A.to_quaternion().slerp(B.to_quaternion(), min(max(t, 0.), 1.)).to_matrix()


HAND = dict(relaxed=((18, 22, 14), (24, 30, 18), (30, 34, 20), (36, 38, 22), (4, 14, 12)), flat=((4, 6, 4), (4, 6, 4), (5, 7, 5), (7, 8, 6), (2, 6, 6)), fist=((70, 88, 50), (74, 92, 54), (78, 94, 54), (82, 92, 52), (22, 38, 40)),
            chin=((30, 50, 24), (58, 78, 40), (66, 84, 44), (70, 84, 44), (6, 16, 10)), pinch=((42, 40, 22), (50, 48, 26), (58, 56, 30), (64, 60, 34), (22, 22, 20)), open=((6, 10, 6), (3, 8, 6), (6, 12, 8), (12, 16, 10), (-8, 4, 2)), hold=((46, 52, 26), (50, 56, 30), (54, 58, 32), (58, 60, 34), (14, 24, 22)))

# standing, relaxed. hand targets h_L/h_R: wrist; e_L/e_R: elbow direction; w_*: (finger direction), p_*: (palm normal) in the named space
STAND = dict(hips=(0, 0, .895), hips_r=(0, 0, 0), spine=(0, 0, 0), chest=(0, 0, 0), head=(0, 0, 0), shrug_L=(0, 0), shrug_R=(0, 0),
             h_L=(.30, -.05, .83), h_R=(-.30, -.05, .83), hs_L='w', hs_R='w', e_L=(.45, 1., 0), e_R=(-.45, 1., 0), f_L=(.02, -.16, -1), f_R=(-.02, -.16, -1), p_L=(-1, .1, 0), p_R=(1, .1, 0),
             c_L=HAND['relaxed'], c_R=HAND['relaxed'], sp_L=3., sp_R=3., o_L=0., o_R=0., a_L=(.115, .015, .102), a_R=(-.115, .015, .102), k_L=(.12, -1, 0), k_R=(-.12, -1, 0), ft_L=(0, 0, 10), ft_R=(0, 0, -10), toe_L=0., toe_R=0.)


class Poser:
    def __init__(s, rig):
        s.last = {}; s.rig = rig; s.B = {b.name: b for b in rig.data.bones}; s.R = {k: b.matrix_local.copy() for k, b in s.B.items()}; s.H = {k: b.head_local.copy() for k, b in s.B.items()}; s.order = []
        def walk(b):
            s.order.append(b.name)
            for c in b.children:
                walk(c)
        for b in rig.data.bones:
            if not b.parent:
                walk(b)
        for pb in rig.pose.bones:
            pb.rotation_mode = 'QUATERNION'
        H = s.H; s.f0, s.p0, s.hinge = {}, {}, {}
        for q in ('L', 'R'):
            k = '.' + q; f = (H['middle1' + k] - H['hand' + k]).normalized(); side = (H['index1' + k] - H['little1' + k]).normalized(); p = side.cross(f) if q == 'R' else f.cross(side)
            p = (p - f * p.dot(f)).normalized(); s.f0[q], s.p0[q] = f, p           # p points out of the palm
            for n in FN[1:]:
                d = (H[n + '2' + k] - H[n + '1' + k]).normalized(); s.hinge[n + k] = d.cross(p).normalized()
            td = (H['thumb3' + k] - H['thumb2' + k]).normalized(); to = (H['ring1' + k] + p * .03 - H['thumb2' + k]).normalized(); s.hinge['thumb' + k] = td.cross(to).normalized()

    def limb(s, a, b, c, A, W, pole, Q=None):
        """two-bone IK. rest joints a, b, c; start A, target W; returns rotations of both bones, joint, end"""
        H = s.H; r0, r1, r2 = H[a], H[b], H[c]; l1, l2 = (r1 - r0).length, (r2 - r1).length; d = W - A; L = min(d.length, (l1 + l2) * .9985); u = d.normalized(); W = A + u * L
        x = (l1 * l1 - l2 * l2 + L * L) / (2 * L); h = math.sqrt(max(l1 * l1 - x * x, 0)); p = pole - u * pole.dot(u); p.normalize(); E = A + u * x + p * h
        n0 = (r1 - r0).cross(r2 - r1).normalized(); n1 = (E - A).cross(W - E).normalized()
        return frame(E - A, n1) @ frame(r1 - r0, n0).transposed(), frame(W - E, n1) @ frame(r2 - r1, n0).transposed(), E, W

    def solve(s, P):
        H = s.H; Q, C = {}, {}
        def child(k, par, q):
            Q[k] = q; C[k] = C[par] + Q[par] @ (H[k] - H[par])
        Q['hips'] = eul(P['hips_r']); C['hips'] = V(P['hips']); a, c = V(P['spine']), V(P['chest'])
        child('spine1', 'hips', Q['hips'] @ eul(a * .45)); child('spine2', 'spine1', Q['spine1'] @ eul(a * .55)); child('chest', 'spine2', Q['spine2'] @ eul(c))
        hd = Matrix.Rotation(0, 3, 'X') @ eul(P['head']); child('neck', 'chest', slerp(Q['chest'], hd, .50)); child('head', 'neck', hd)
        s.hc = C['head'] + hd @ (V((0, -.030, 1.692)) - H['head'])
        for q, sg in (('L', 1), ('R', -1)):
            k = '.' + q; up, fw = P['shrug_' + q]; child('clav' + k, 'chest', Q['chest'] @ rot(Z, -sg * fw) @ rot(Y, -sg * up)); C['upperarm' + k] = C['clav' + k] + Q['clav' + k] @ (H['upperarm' + k] - H['clav' + k])
            sp = P['hs_' + q]; F = {'w': Matrix.Identity(3), 'h': hd, 'c': Q['chest'], 'p': Q['hips']}[sp]; O = {'w': V((0, 0, 0)), 'h': s.hc, 'c': C['chest'], 'p': C['hips']}[sp]
            tgt, fd, pd, ed = O + F @ V(P['h_' + q]), (F @ V(P['f_' + q])).normalized(), (F @ V(P['p_' + q])).normalized(), V(P['e_' + q]).normalized(); tt = P.get('t_' + q, 0.)
            if tt:            # on the way to a second target, given in another space (t 0..1), over an arc
                sp2 = P['hs2_' + q]; F2 = {'w': Matrix.Identity(3), 'h': hd, 'c': Q['chest'], 'p': Q['hips']}[sp2]; O2 = {'w': V((0, 0, 0)), 'h': s.hc, 'c': C['chest'], 'p': C['hips']}[sp2]
                tgt = tgt.lerp(O2 + F2 @ V(P['h2_' + q]), tt) + V(P.get('arc_' + q, (0, 0, 0))) * (4 * tt * (1 - tt)); a0, a1 = frame(fd, pd), frame(F2 @ V(P['f2_' + q]), F2 @ V(P['p2_' + q])); mm = slerp(a0, a1, tt); fd, pd = mm.col[0].copy(), mm.col[1].copy(); ed = ed.lerp(V(P['e2_' + q]).normalized(), tt)
            Q['upperarm' + k], qf, C['forearm' + k], C['hand' + k] = s.limb('upperarm' + k, 'forearm' + k, 'hand' + k, C['upperarm' + k], tgt, ed)
            qh = frame(fd, pd) @ frame(s.f0[q], s.p0[q]).transposed()
            ax = (H['hand' + k] - H['forearm' + k]).normalized(); rel = (qf.transposed() @ qh).to_quaternion(); tw = 2 * math.atan2(V((rel.x, rel.y, rel.z)).dot(ax), rel.w); tw = (tw + math.pi) % (2 * math.pi) - math.pi
            s.twist = getattr(s, 'twist', {}); s.twist[q] = math.degrees(tw); s.wrist = getattr(s, 'wrist', {}); s.wrist[q] = math.degrees((qf @ ax).angle(qh @ s.f0[q]))
            Q['forearm' + k] = qf @ Matrix.Rotation(tw * .55, 3, ax); Q['hand' + k] = qh
            ff, sd = Q['hand' + k] @ s.f0[q], -sg                # o_ = how far the thumb is brought under the fingers
            for n, cu in zip(FN[1:] + ['thumb'], P['c_' + q]):
                h = s.hinge[n + k]; sprd = {'index': 1, 'middle': .2, 'ring': -.5, 'little': -1.4, 'thumb': 0}[n] * P['sp_' + q] * (-sg); par = 'hand' + k; qq = Q[par] @ rot(s.p0[q], sprd)
                if n == 'thumb' and P.get('o_' + q): qq = Matrix.Rotation(math.radians(P['o_' + q]) * sd, 3, ff) @ qq
                for i in (1, 2, 3):
                    qq = qq @ rot(h, cu[i - 1]); child(n + str(i) + k, par, qq); par = n + str(i) + k
            C['thigh' + k] = C['hips'] + Q['hips'] @ (H['thigh' + k] - H['hips'])
            Q['thigh' + k], Q['shin' + k], C['shin' + k], C['foot' + k] = s.limb('thigh' + k, 'shin' + k, 'foot' + k, C['thigh' + k], V(P['a_' + q]), V(P['k_' + q]))
            Q['foot' + k] = eul(P['ft_' + q]); child('toe' + k, 'foot' + k, Q['foot' + k] @ rot(X, -P['toe_' + q]))
        return Q, C

    def blend(s, P, t):
        """t = 0 rest pose ... 1 pose P, joint by joint (used to start the cloth)"""
        Q1, C1 = s.solve(P); I = Matrix.Identity(3); Q = {k: slerp(I, Q1[k], t) for k in s.order}; C = {}
        for k in s.order:
            b = s.B[k].parent; C[k] = s.H[k].lerp(C1[k], t) if not b else C[b.name] + Q[b.name] @ (s.H[k] - s.H[b.name])
        return Q, C

    def put(s, P, frame_=None, QC=None):
        Q, C = QC or s.solve(P); G = {}
        for k in s.order:
            m = (Q[k] @ s.R[k].to_3x3()).to_4x4(); m.translation = C[k]; G[k] = m; b = s.B[k]; pb = s.rig.pose.bones[k]
            if b.parent:
                pk = b.parent.name; loc = (s.R[pk].inverted() @ s.R[k]).inverted() @ G[pk].inverted() @ m
            else:
                loc = s.R[k].inverted() @ m
            l, r, _ = loc.decompose(); r = -r if r.dot(s.last.setdefault(k, r)) < 0 else r; s.last[k] = r; pb.rotation_quaternion = r; pb.location = l
            if frame_ is not None:
                pb.keyframe_insert('rotation_quaternion', frame=frame_)
                if k == 'hips':
                    pb.keyframe_insert('location', frame=frame_)
        s.C, s.Q = C, Q; bpy.context.view_layer.update(); return C


def mk(base, **kw):
    d = dict(base); d.update(kw); return d


TIRED = mk(STAND, hips=(.018, .015, .884), hips_r=(-4, -3, 3), spine=(11, 3, -2), chest=(14, 3, -2), head=(25, -14, -5), shrug_L=(-9, 11), shrug_R=(-10, 11), h_L=(.285, -.105, .800), h_R=(-.270, -.125, .795), f_L=(-.05, -.12, -1), f_R=(.05, -.12, -1), p_L=(-.85, .5, 0), p_R=(.85, .5, 0),
           a_L=(.135, .0, .102), a_R=(-.105, .035, .102), k_L=(.2, -1, 0), k_R=(-.1, -1, 0), ft_L=(0, 0, 14), ft_R=(0, 0, -8))

# kneeling on the left knee (rear boot on its toes, a little to his right so that the camera sees shin and boot), right foot in front, chin really lying in the right hand; left hand holds his own plug
KNEEL = mk(STAND, hips=(.0, .100, .450), hips_r=(12, 0, 0), spine=(14, -2, 4), chest=(12, -3, 5), head=(26, 15, 2), shrug_L=(-4, 6), shrug_R=(5, 12),
           a_L=(-.02, .50, .150), ft_L=(66, 0, -10), toe_L=58., k_L=(.05, -1, -.8), a_R=(-.13, -.475, .102), ft_R=(0, 0, -6), k_R=(-.12, -.7, 1),
           hs_R='h', h_R=(-.098, -.104, -.169), e_R=(-.35, -.55, -1), f_R=(.84, -.25, .50), p_R=(.25, 1, .62), c_R=((13.2, 23, 14), (54, 66, 36), (66, 76, 42), (72, 80, 44), (3.2, 11.2, 7.6)), sp_R=4.,
           hs_L='w', h_L=(.105, -.335, .600), e_L=(1., .4, -.15), f_L=(-.76, -.60, -.06), p_L=(-.58, .76, .15), c_L=HAND['hold'], sp_L=2.)

# standing, weight on his right leg, looks at the plug in his left hand
STAND2 = mk(STAND, hips=(-.045, .02, .888), hips_r=(-3, 5, 7), spine=(9, -6, -4), chest=(14, -6, -3), head=(33, 13, 15), shrug_L=(-3, 10), shrug_R=(-10, 8),
            a_R=(-.095, .035, .102), k_R=(-.12, -1, 0), ft_R=(0, 0, -12), a_L=(.165, -.115, .102), k_L=(.32, -1, 0), ft_L=(0, 0, 24),
            h_L=(.150, -.330, 1.030), e_L=(1., .55, -.5), f_L=(-.75, -.62, .22), p_L=(-.35, .25, 1.), c_L=HAND['hold'], h_R=(-.315, -.045, .800), e_R=(-.5, 1, 0), f_R=(.10, -.10, -1), p_R=(.9, .45, 0), c_R=HAND['relaxed'])
