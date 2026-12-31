import bpy, math, sys, os, numpy as np
D = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [p for p in (D, os.path.dirname(D)) if p not in sys.path]
from mathutils import Vector, Matrix, Quaternion
import pose_lib as PL, expr as X
O = bpy.data.objects

def upd():
    bpy.context.view_layer.update()

def setup():
    a = O['Rig']
    for n in ('Man', 'Hair', 'HairGrey', 'HairUnder', 'Stubble', 'Brows', 'Lashes', 'Shirt', 'Shorts', 'Skin', 'Body'):
        o = O.get(n)
        if o and o.parent != a:
            o.parent = a
            o.matrix_parent_inverse = Matrix()
        if o:
            o.matrix_basis = Matrix()
    for b in a.pose.bones:
        b.rotation_mode = 'QUATERNION'
    return a

def rest(a):
    for b in a.pose.bones:
        b.matrix_basis = Matrix()

def place(a, feet, face, up=(0, 0, 1)):
    u = Vector(up).normalized()
    f = Vector(face)
    f = (f - u * f.dot(u)).normalized()
    x = (-f).cross(u) * -1
    y = -f
    x = y.cross(u)
    m = Matrix((x, y, u)).transposed().to_4x4()
    m.translation = Vector(feet)
    a.matrix_world = m
    upd()

def L(a, v):
    return a.matrix_world @ Vector(v)

def Ld(a, v):
    return (a.matrix_world.to_3x3() @ Vector(v)).normalized()

def limb(a, B, T, pole):
    P = a.pose.bones
    u1, u2, l1, l2 = (P[b] for b in B)
    T = Vector(T)
    upd()
    wp = PL.wp
    A = (wp(a, l1.head) - wp(a, u1.head)).length
    Bq = (wp(a, l2.tail) - wp(a, l1.head)).length
    S = wp(a, u1.head)
    u = T - S
    d = min(u.length, A + Bq - 0.004)
    d = max(d, abs(A - Bq) + 0.01)
    n = u.normalized()
    x = (A * A - Bq * Bq + d * d) / (2 * d)
    h = math.sqrt(max(0.0, A * A - x * x))
    pole = Vector(pole)
    pl = (pole - n * pole.dot(n)).normalized()
    E = S + n * x + pl * h
    for chain, b0, tip, goal in (((u1, u2), u1, lambda: wp(a, l1.head), E), ((l1, l2), l1, lambda: wp(a, l2.tail), T)):
        for _ in range(3):
            upd()
            o = wp(a, b0.head)
            q = (tip() - o).rotation_difference(goal - o)
            m = a.matrix_world.inverted() @ Matrix.Translation(o) @ q.to_matrix().to_4x4() @ Matrix.Translation(-o) @ a.matrix_world @ b0.matrix
            b0.matrix = m
    upd()
    return (wp(a, l2.tail) - T).length
ARM = lambda sd: tuple((f'{b}.{sd}' for b in ('upperarm01', 'upperarm02', 'lowerarm01', 'lowerarm02')))
LEG = lambda sd: tuple((f'{b}.{sd}' for b in ('upperleg01', 'upperleg02', 'lowerleg01', 'lowerleg02')))

def rot(a, b, ax, deg):
    PL.rot(a, a.pose.bones[b], ax, deg)

def rl(a, b, ax, deg):
    PL.rot(a, a.pose.bones[b], Ld(a, ax), deg)

def turn_to(a, bones, frm_dir, to_dir, limit=60):
    q = Vector(frm_dir).normalized().rotation_difference(Vector(to_dir).normalized())
    ax, an = q.to_axis_angle()
    an = min(an, math.radians(limit))
    for b in bones:
        PL.rot(a, a.pose.bones[b], ax, math.degrees(an) / len(bones))

def face_dir(a):
    upd()
    h = a.pose.bones['head']
    r = a.matrix_world @ h.matrix @ a.data.bones['head'].matrix_local.inverted()
    return (r.to_3x3() @ Vector((0, -1, 0))).normalized()

def head_up(a):
    h = a.pose.bones['head']
    r = a.matrix_world @ h.matrix @ a.data.bones['head'].matrix_local.inverted()
    return (r.to_3x3() @ Vector((0, 0, 1))).normalized()

def eyes_mid(a):
    upd()
    P = a.pose.bones
    return a.matrix_world @ ((P['eye.L'].head + P['eye.R'].head) / 2)

def head_at(a, target, amount=1.0, roll=0.0, limit=75, parts=('neck01', 'neck02', 'neck03', 'head')):
    f = face_dir(a)
    t = (Vector(target) - eyes_mid(a)).normalized()
    q = f.rotation_difference(t)
    ax, an = q.to_axis_angle()
    an = min(an * amount, math.radians(limit))
    for b in parts:
        PL.rot(a, a.pose.bones[b], ax, math.degrees(an) / len(parts))
    if roll:
        PL.rot(a, a.pose.bones['head'], face_dir(a), roll)

def gaze(a, target, man=None):
    f = face_dir(a)
    u = head_up(a)
    r = f.cross(u)
    yaw = pit = 0
    for sd in 'LR':
        b = a.pose.bones['eye.' + sd]
        b.matrix_basis = Matrix()
        upd()
        o = PL.wp(a, b.head)
        t = (Vector(target) - o).normalized()
        y = math.degrees(math.atan2(-t.dot(r), t.dot(f)))
        p = math.degrees(math.asin(max(-1, min(1, t.dot(u)))))
        y = max(-32, min(32, y))
        p = max(-26, min(24, p))
        yaw += y / 2
        pit += p / 2
        d = (f * math.cos(math.radians(p)) * math.cos(math.radians(y)) - r * math.sin(math.radians(y)) * math.cos(math.radians(p)) + u * math.sin(math.radians(p))).normalized()
        q = f.rotation_difference(d)
        b.matrix = a.matrix_world.inverted() @ Matrix.Translation(o) @ q.to_matrix().to_4x4() @ Matrix.Translation(-o) @ a.matrix_world @ b.matrix
    if man:
        X.setk(man, X.look_shapes(yaw, pit))
    return (yaw, pit)

def frame_of(a, sd):
    P = a.pose.bones
    upd()
    w = PL.wp(a, P['wrist.' + sd].head)
    f = (PL.wp(a, P['finger3-1.' + sd].head) - w).normalized()
    s = (PL.wp(a, P['finger2-1.' + sd].head) - PL.wp(a, P['finger5-1.' + sd].head)).normalized()
    n = (f.cross(s) if sd == 'L' else s.cross(f)).normalized()
    return (w, f, n)
_h = []

def quiet(on=True):
    global _h
    if on:
        _h = [(o, o.hide_viewport) for o in O if o.type in ('MESH', 'CURVES') and (not o.hide_viewport)]
        for o, _ in _h:
            o.hide_viewport = True
    else:
        for o, v in _h:
            o.hide_viewport = v
        _h = []
    upd()
