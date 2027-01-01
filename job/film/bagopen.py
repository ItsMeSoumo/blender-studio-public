import bpy, math, numpy as np
from mathutils import Matrix, Vector as V
OPEN = (40.74, 40.9)
PULL = (41.02, 41.27)
IN = V((0.004, -0.018, 0.0095))
OUT_ = 0.22
UP = 0.021
YM = 0.1
LEN = 0.07

def ss(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)

def opened(t):
    return ss((t - OPEN[0]) / (OPEN[1] - OPEN[0]))

def slid(t):
    x = min(1, max(0, (t - PULL[0]) / (PULL[1] - PULL[0])))
    return OUT_ * x ** 1.7 * (1 + 0.7 * (1 - x))
TILT = 26

def tilt(t):
    return 0.0

def bank_local(t):
    k = tilt(t)
    return Matrix.Translation(IN + V((0, slid(t), 0.034 * k))) @ Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Rotation(math.radians(-TILT * k), 4, 'X')
_o = {}

def orig(n):
    if n not in _o:
        me = bpy.data.objects[n].data
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', v)
        k = me.attributes.get('co0')
        if k:
            k.data.foreach_get('vector', v)
        else:
            k = me.attributes.new('co0', 'FLOAT_VECTOR', 'POINT')
            k.data.foreach_set('vector', v)
        _o[n] = v.reshape(-1, 3).copy()
    return _o[n]

def put(n, v):
    me = bpy.data.objects[n].data
    me.vertices.foreach_set('co', v.astype(np.float32).ravel())
    me.update()

def S(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)

def topz(y, s, k):
    return 0.01 + 0.0255 + 0.034 * k + (y - IN.y - s) * math.tan(math.radians(TILT)) * k
_g = None
GX = np.arange(-0.092, 0.0921, 0.004)
GY = np.arange(-0.132, 0.1121, 0.004)

def grid():
    global _g
    if _g is None:
        q = orig('BAG_sheet').copy()
        q[:, 2] += 0.021
        nx, ny = (len(GX), len(GY))
        H = np.full((nx, ny), -1.0)
        L = np.full((nx, ny), 9.0)
        a = np.clip(np.rint((q[:, 0] - GX[0]) / 0.004).astype(int), 0, nx - 1)
        b = np.clip(np.rint((q[:, 1] - GY[0]) / 0.004).astype(int), 0, ny - 1)
        np.maximum.at(H, (a, b), q[:, 2])
        np.minimum.at(L, (a, b), q[:, 2])
        for _ in range(3):
            P = np.pad(H, 1, constant_values=-1.0)
            H1 = np.max([P[1 + i:nx + 1 + i, 1 + j:ny + 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)
            H = H1 if _ < 1 else np.where(H < 0, H1, H)
            P = np.pad(L, 1, constant_values=9.0)
            L1 = np.min([P[1 + i:nx + 1 + i, 1 + j:ny + 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)
            L = np.where(L > 8, L1, L)
        H = np.where(H < 0, 0.006, H)
        L = np.where(L > 8, 0.002, L)
        _g = (H, L)
    return _g

def samp(A, x, y):
    u = np.clip((x - GX[0]) / 0.004, 0, len(GX) - 1.001)
    v = np.clip((y - GY[0]) / 0.004, 0, len(GY) - 1.001)
    i = u.astype(int)
    j = v.astype(int)
    u -= i
    v -= j
    return A[i, j] * (1 - u) * (1 - v) + A[i + 1, j] * u * (1 - v) + A[i, j + 1] * (1 - u) * v + A[i + 1, j + 1] * u * v

def film(p, s, dz, k):
    q = p.copy()
    x, y, z = (p[:, 0], p[:, 1], p[:, 2] + dz)
    H, L = grid()
    h = samp(H, x, y)
    l = samp(L, x, y)
    cx, cy = (IN.x, IN.y + s)
    e = S((s - (y + 0.095)) / 0.05) * S(s / 0.03)
    low = l + np.minimum(h - l, 0.009 + 0.0022 * np.sin(x * 95 + y * 40) * np.sin(y * 70))
    T = h * (1 - e) + low * e
    f = S((0.054 - np.abs(x - cx)) / 0.013) * S((0.09 - np.abs(y - cy)) / 0.013) * S(s / 0.01)
    T = np.maximum(T, 0.01 + (topz(y, s, k) - 0.01) * f * (f > 0.001))
    r = np.clip((z - l - 0.001) / np.maximum(h - l - 0.002, 0.003), 0, 1.15)
    z1 = z + r * (T - h)
    up = z - l > 0.22 * (h - l) + 0.001
    f2 = S((0.048 - np.abs(x - cx)) / 0.009) * S((0.098 - np.abs(y - cy + 0.012)) / 0.011)
    z1 = np.where(up, np.maximum(z1, l + (topz(y, s, k) + 0.0004 - l) * f2), z1)
    q[:, 2] = z1 - dz
    return q

def mouth():
    o = bpy.data.objects.get('BAG_mouth')
    if o:
        return o
    n, m = (48, 14)
    me = bpy.data.meshes.new('BAG_mouth')
    F = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(m - 1) for i in range(n)]
    me.from_pydata([(0, 0, 0)] * (n * m), [], F)
    me.materials.append(bpy.data.materials['BAG_FILM_THICK'])
    me.shade_smooth()
    o = bpy.data.objects.new('BAG_mouth', me)
    bpy.data.collections['BAG'].objects.link(o)
    o.parent = bpy.data.objects['BAG_ROOT']
    return o

def mouth_shape(u, s, k_, d=(0, 0, 0)):
    n, m = (48, 14)
    a = np.arange(n) * 2 * np.pi / n
    V_ = []
    for j in range(m):
        k = j / (m - 1)
        y = YM - 0.012 + (LEN * u + 0.012) * k
        g = S(np.array(k * 1.15)) * u
        w = 0.0815 - 0.01 * g
        h = 0.0015 + 0.0225 * g
        c = 0.0195 - 0.002 * g
        r = np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.75
        q = np.sign(np.sin(a)) * np.abs(np.sin(a)) ** 0.9
        V_.append(np.stack([w * r + 0.0015 * np.sin(a * 3 + k * 5) * g, y + 0.006 * g * np.sin(a * 2 + 1) + 0.004 * g * np.sin(a * 5), c + h * q * (1 + 0.16 * g * np.sin(a * 3 + 0.6))], 1))
    v = np.concatenate(V_)
    v[:, 0] += d[0] * np.clip((v[:, 1] - YM) / LEN, 0, 1)
    cy = IN.y + s + d[1]
    f = S((0.054 - np.abs(v[:, 0] - IN.x - d[0])) / 0.013) * S(((0.094 if not any(d) else 0.135) - np.abs(v[:, 1] - cy)) / 0.016)
    up = v[:, 2] > 0.0195
    v[:, 2] = np.where(up, np.maximum(v[:, 2], (topz(v[:, 1], s, k_) + 0.002 + max(0, d[2]) * 1.35) * f), np.minimum(np.maximum(v[:, 2], 0.004), 0.0195 - 0.0125 * f))
    return v
last = None

def at(t, d=(0, 0, 0)):
    global last
    u, s, kt = (opened(t), slid(t), tilt(t))
    O = bpy.data.objects
    if last == (round(u, 4), round(s, 5), round(kt, 4), *[round(x, 4) for x in d]):
        return
    last = (round(u, 4), round(s, 5), round(kt, 4), *[round(x, 4) for x in d])
    for n in ('BAG_sheet', 'BAG_drops', 'BAG_sand'):
        put(n, film(orig(n), s, O[n].location.z, kt))
    o = mouth()
    put('BAG_mouth', mouth_shape(u, s, kt, d))
    o.hide_render = u < 0.02
    p = orig('BAG_roll').copy()
    yc = 0.103
    k = 1 - 0.86 * u
    p[:, 1] = yc + (p[:, 1] - yc) * k + LEN * u
    p[:, 2] *= k
    p[:, 2] += 0.0 * u
    put('BAG_roll', p)
    O['BAG_roll'].hide_render = u > 0.98
    pop = ss((u - 0.05) / 0.6)
    for n, sx in (('BAG_strap_L', -1), ('BAG_buckle_a', -1), ('BAG_buckle_mark', -1), ('BAG_strap_R', 1), ('BAG_buckle_b', 1), ('BAG_buckle_prongs', 1)):
        o = O[n]
        h = V((sx * 0.08, 0.103, 0))
        o.matrix_basis = Matrix.Translation(h + V((0, LEN * 0.55 * u, UP - 0.009 * pop))) @ Matrix.Rotation(-sx * math.radians(78 * pop + (172 * ss((u - 0.2) / 0.75) if sx > 0 else 0)), 4, 'Z') @ Matrix.Translation(-h)
