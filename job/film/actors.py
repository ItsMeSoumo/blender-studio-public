import bpy, math, sys, os
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [p for p in (P, P + '/props', P + '/world') if p not in sys.path]
from mathutils import Vector as V, Matrix, Quaternion
import layout as Y, props
O = bpy.data.objects
PICK = 33.36

def placed(loc, face, up=(0, 0, 1)):
    u = V(up).normalized()
    f = V(face)
    f = (f - u * f.dot(u)).normalized()
    y = -f
    x = y.cross(u)
    m = Matrix((x, y, u)).transposed().to_4x4()
    m.translation = V(loc)
    return m

def thigh():
    a = O['Rig']
    b = a.pose.bones
    h = a.matrix_world @ b['upperleg01.L'].head
    k = a.matrix_world @ b['lowerleg01.L'].head
    d = (k - h).normalized()
    return (h.lerp(k, 0.56), d)

def crab(t):
    r = O.get('CRAB_ROOT')
    if not r:
        return
    x, y = Y.CRAB
    g = lambda u, v: Y.beach_z(u, v)
    if t < 27.6:
        r.matrix_world = placed((x, y, g(x, y) + 0.002), (-0.5, -0.86, 0))
        if 13.75 < t < 15.4:
            props.crab(t, 'dance', beat0=13.75, bpm=112)
        elif 9.0 < t <= 13.75:
            props.crab(t - 9.0, 'look_up')
        else:
            props.crab(t, 'idle')
    elif t < Y.CUT - 1e-06:
        r.matrix_world = placed((x, y, g(x, y) + 0.002), (-0.18, -0.98, 0))
        if t < PICK:
            props.crab(t, 'dance')
        else:
            props.crab(t, 'offended', start=PICK)
    else:
        c, d = thigh()
        s = d.cross(V((0, 0, 1))).normalized()
        up = s.cross(d).normalized()
        up = up if up.z > 0 else -up
        R = 0.088
        r.matrix_world = placed(c + up * (R - 0.012), (-0.02, -1, -0.02), up * 0.55 + V((0, 0, 0.45)))
        inv = r.matrix_world.inverted()

        def gr(u, v):
            q = r.matrix_world @ V((u, v, 0))
            w = q - c
            o = w.dot(s)
            return max(-0.05, (math.sqrt(max(R * R - o * o, 0)) - R) * 1.0 - 0.004)
        props.crab(max(0, t - 44.3), 'stare', ground=gr, spread=0.62)

def bagpos(t):
    import geo
    v = geo.bag_path(t)
    return v

def bag(t):
    r = O.get('BAG_ROOT')
    if not r or t < Y.CUT - 1e-06:
        return
    r.matrix_world = bagm(t)
    import bagopen
    k = O.get('POWERBANK_ROOT')
    d = (0, 0, 0)
    if k and AWAY[0] < t < AWAY[0] + 0.05:
        d = tuple((r.matrix_world.inverted() @ k.matrix_world).translation - bagopen.bank_local(t).translation)
    bagopen.at(t, d)

def bagrest(t):
    v = bagpos(t)
    ang = v[3] if len(v) > 3 else 0
    return Matrix.Translation(V(v[:3]) + V((0, 0, 0.058 + 0.015 * (1 - min(1, max(0, (t - 39.9) / 0.7))) + 0.012 * math.sin(t * 5) * (1 - min(1, max(0, (t - 39.6) / 0.6)))))) @ Matrix.Rotation(math.radians(98) + ang, 4, 'Z') @ Matrix.Rotation(0.1 * math.sin(t * 2.1) * max(0, 1 - (t - Y.CUT) / 2.4), 4, 'X')
LIFT = (40.46, 40.78)
TIP = (40.88, 41.03)
AWAY = (41.3, 41.64)

def frame3(o, y, z):
    y = y.normalized()
    z = (z - y * z.dot(y)).normalized()
    M = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    M.translation = o
    return M

def bagheld(k):
    import poses as PO
    x, y = PO.MAN_D
    F = V((-0.148, -0.989, 0))
    Rt = V((-0.989, 0.148, 0))
    U = V((0, 0, 1))
    g = PO.ground(x, y)
    w = math.radians(6 + 20 * k)
    Y_ = (Rt * 0.97 + F * 0.22).normalized() * math.cos(w) - U * math.sin(w)
    m = V((x, y, g)) + F * 0.47 + Rt * 0.055 + U * (0.425 - 0.02 * k)
    return frame3(m - Y_ * 0.165, Y_, U * 0.72 + F * 0.7)

def bagm(t):
    s = lambda a: (lambda q: q * q * (3 - 2 * q))(min(1, max(0, (t - a[0]) / (a[1] - a[0]))))
    from poses import lerpM
    M = bagrest(t)
    k = s(LIFT)
    if k <= 0:
        return M
    M = lerpM(M, bagheld(s(TIP)), k)
    q = s(AWAY)
    if q > 0:
        import poses as PO
        x, y = PO.MAN_D
        p = V((x + 0.46, y - 0.46, 0))
        p.z = PO.ground(p.x, p.y) + 0.012
        M = lerpM(M, Matrix.Translation(p) @ Matrix.Rotation(math.radians(128), 4, 'Z'), q)
        M.translation.z += 0.05 * math.sin(math.pi * q)
    return M

def phone_sleep(a):
    b = a.pose.bones
    h = a.matrix_world @ b['upperleg01.R'].head
    k = a.matrix_world @ b['lowerleg01.R'].head
    d = (k - h).normalized()
    c = h.lerp(k, 0.6)
    u = (V((0, 0, 1)) - d * d.z).normalized()
    f = d - u * d.dot(u)
    r = f.cross(u)
    y = (f * 0.8 + r * 0.6).normalized()
    z = (u * 0.93 - r * 0.1 - f * 0.32).normalized()
    y = (y - z * y.dot(z)).normalized()
    x = y.cross(z)
    M = Matrix((x, y, z)).transposed().to_4x4()
    M.translation = c + u * (0.082 + 0.04)
    return M
DROP0 = 40.2

def phone(t):
    a = O['Rig']
    M = phone_sleep(a)
    x = (t - DROP0) / 0.34
    if x <= 0:
        return M
    x = min(1, x)
    import world as W
    r = -(a.matrix_world.to_3x3() @ V((1, 0, 0))).normalized()
    p = M.translation + r * 0.17 + V((0, -0.1, 0))
    p.z = W.ground(p.x, p.y) + 0.012
    q = Matrix.Rotation(math.radians(-38), 4, 'Z') @ Matrix.Rotation(math.radians(9), 4, 'X')
    e = x * x * (3 - 2 * x)
    m = M.to_quaternion().slerp(q.to_quaternion(), e).to_matrix().to_4x4()
    c = M.translation.lerp(p, e)
    c.z = M.translation.z + (p.z - M.translation.z) * x * x + 0.03 * math.sin(math.pi * min(1, x * 1.4)) * (x < 0.71)
    m.translation = c
    return m

def crab_key(t, f):
    if t < PICK:
        props.crab(t, 'dance', frame=f)
    else:
        props.crab(t, 'offended', start=PICK, frame=f)

def at(t):
    crab(t)
    bag(t)
