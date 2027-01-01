import bpy, math
from mathutils import Vector, Matrix

def light(objs):
    for o in objs:
        for m in o.modifiers:
            if m.type in ('SUBSURF', 'NODES', 'SOLIDIFY', 'SMOOTH'):
                m.show_viewport = False

def upd():
    bpy.context.view_layer.update()

def wp(a, p):
    return a.matrix_world @ p

def rot(a, pb, axis, deg):
    upd()
    h = wp(a, pb.head)
    R = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, Vector(axis)) @ Matrix.Translation(-h)
    pb.matrix = a.matrix_world.inverted() @ R @ a.matrix_world @ pb.matrix

def aim(a, pb, d):
    upd()
    M_ = a.matrix_world @ pb.matrix
    q = (M_.to_3x3() @ Vector((0, 1, 0))).normalized().rotation_difference(Vector(d).normalized())
    h = M_.translation.copy()
    pb.matrix = a.matrix_world.inverted() @ Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ M_

def reach(a, sd, W, pole):
    P = a.pose.bones
    u1, u2, l1, l2 = (P[f'{b}.{sd}'] for b in ('upperarm01', 'upperarm02', 'lowerarm01', 'lowerarm02'))
    W = Vector(W)
    pole = Vector(pole)
    upd()
    A = u1.length + u2.length
    B = l1.length + l2.length
    S = wp(a, u1.head)
    u = W - S
    d = min(u.length, A + B - 0.003)
    n = u.normalized()
    x = (A * A - B * B + d * d) / (2 * d)
    h = math.sqrt(max(0.0, A * A - x * x))
    pl = (pole - n * pole.dot(n)).normalized()
    E = S + n * x + pl * h
    aim(a, u1, E - S)
    aim(a, u2, E - S)
    upd()
    aim(a, l1, W - wp(a, l1.head))
    for _ in range(4):
        for b, ch in ((u1, (u1, u2)), (l1, (l1,))):
            upd()
            o = wp(a, b.head)
            w = wp(a, l2.tail)
            q = (w - o).rotation_difference(W - o)
            for c in ch:
                upd()
                M_ = a.matrix_world @ c.matrix
                c.matrix = a.matrix_world.inverted() @ Matrix.Translation(o) @ q.to_matrix().to_4x4() @ Matrix.Translation(-o) @ M_
    upd()
    return (wp(a, l2.tail) - W).length

def hand_dir(a, sd, fingers, palm):
    P = a.pose.bones
    w = P['wrist.' + sd]
    upd()

    def frame():
        f = (wp(a, P['finger3-1.' + sd].head) - wp(a, w.head)).normalized()
        s = (wp(a, P['finger2-1.' + sd].head) - wp(a, P['finger5-1.' + sd].head)).normalized()
        n = f.cross(s) if sd == 'L' else s.cross(f)
        return (f, n.normalized())
    F = Vector(fingers).normalized()
    N = Vector(palm)
    N = (N - F * N.dot(F)).normalized()
    f, n = frame()
    q1 = Matrix((f, f.cross(n), n)).transposed()
    q2 = Matrix((F, F.cross(N), N)).transposed()
    R = (q2 @ q1.transposed()).to_4x4()
    h = wp(a, w.head)
    ax = (wp(a, P['lowerarm02.' + sd].tail) - wp(a, P['lowerarm02.' + sd].head)).normalized()
    q = R.to_quaternion()
    tw = 2 * math.atan2(Vector((q.x, q.y, q.z)).dot(ax), q.w)
    tw = (tw + math.pi) % (2 * math.pi) - math.pi
    rot(a, P['lowerarm02.' + sd], ax, math.degrees(tw) * 0.6)
    upd()
    f, n = frame()
    q1 = Matrix((f, f.cross(n), n)).transposed()
    R = (q2 @ q1.transposed()).to_4x4()
    h = wp(a, w.head)
    w.matrix = a.matrix_world.inverted() @ Matrix.Translation(h) @ R @ Matrix.Translation(-h) @ a.matrix_world @ w.matrix
    upd()

def fingers(a, sd, curl, spread=0.0):
    for f, an in curl.items():
        for j, x in zip((1, 2, 3), an):
            b = a.pose.bones.get(f'finger{f}-{j}.{sd}')
            if b:
                b.rotation_mode = 'XYZ'
                b.rotation_euler = (math.radians(x), 0, math.radians(spread * (int(f) - 3) * (1 if sd == 'L' else -1)) if j == 1 else 0)
