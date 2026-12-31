import bpy, os, math, numpy as np
from mathutils import Matrix
import geo, layout as Lay
from world import mk, scatter, srccol, log, ROCKS
H = os.path.dirname(os.path.abspath(__file__))

def load(n):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(H, 'tex', 'm', n, n + '.gltf'))
    new = [o for o in bpy.data.objects if o not in old]
    out = []
    for o in new:
        if o.type != 'MESH' or 'pot_0' in o.name or o.name.endswith(('_pot', '_dirt')):
            continue
        m = o.data
        m.transform(o.matrix_world)
        v = np.empty(len(m.vertices) * 3, np.float32)
        m.vertices.foreach_get('co', v)
        v = v.reshape(-1, 3)
        lo, hi = (v.min(0), v.max(0))
        s = 1 / (hi - lo).max()
        v = (v - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]) * s
        m.vertices.foreach_set('co', v.astype(np.float32).ravel())
        m.update()
        o.parent = None
        o.matrix_world = Matrix()
        o['size'] = float(1 / s)
        out.append(o)
    for o in new:
        if o not in out:
            bpy.data.objects.remove(o)
    print(n, [(o.name, round(o['size'], 2), len(o.data.polygons)) for o in out], flush=True)
    return out

def shell(seed):
    rng = np.random.RandomState(seed)
    m, n = (14, 40)
    a = np.linspace(-1.15, 1.15, n)
    r = np.linspace(0, 1, m)[:, None]
    w = 0.5 * r * (1 + 0.1 * np.cos(a * 1.3)) * (1 + 0.012 * np.cos(a * 26))
    x = w * np.sin(a) * 1.0
    y = w * np.cos(a)
    z = 0.34 * np.sin(np.clip(r, 0, 1) * np.pi * 0.62) * np.cos(a * 0.95) * 0.55 + 0.012 * np.cos(a * 26) * r - 0.1 * r ** 3
    V = np.stack([x, y * np.ones_like(x), z], -1).reshape(-1, 3)
    i = np.arange(m * n).reshape(m, n)
    F = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    return (V, F, np.stack([np.full(m * n, rng.rand()), np.repeat(r[:, 0], n)], 1))

def small_mats():
    import mats as A
    m, t = A.new('shell', (0.9, 0.8, 0.7))
    P = t.nodes.new('ShaderNodeTexCoord').outputs['Object']
    al = A.at(t, 'along')
    r = t.nodes.new('ShaderNodeObjectInfo').outputs['Random']
    c = A.ramp(t, A.math_(t, 'FRACT', A.math_(t, 'ADD', A.math_(t, 'MULTIPLY', al, 2.4), r)), (0.0, (0.86, 0.78, 0.66)), (0.45, (0.8, 0.55, 0.38)), (0.7, (0.92, 0.86, 0.78)), (1.0, (0.86, 0.78, 0.66)))
    A.done(t, A.bsdf(t, c, 0.35, 0.5), False)
    q, t = A.new('pebble', (0.5, 0.45, 0.4))
    r = t.nodes.new('ShaderNodeObjectInfo').outputs['Random']
    c = A.ramp(t, r, (0, (0.09, 0.08, 0.07)), (0.3, (0.36, 0.29, 0.22)), (0.6, (0.62, 0.56, 0.47)), (1.0, (0.8, 0.76, 0.7)))
    c = A.mix(t, 0.4, c, A.ramp(t, A.noise(t, t.nodes.new('ShaderNodeTexCoord').outputs['Object'], 4.0, 5.0), (0.3, (0.3, 0.27, 0.24)), (0.7, (1.0, 1.0, 0.98))), 'MULTIPLY')
    A.done(t, A.bsdf(t, c, 0.6, 0.4), False)
    b, t = A.new('dryleaf', (0.4, 0.25, 0.1))
    al = A.at(t, 'along')
    r = t.nodes.new('ShaderNodeObjectInfo').outputs['Random']
    c = A.mix(t, r, (0.24, 0.11, 0.035), (0.5, 0.33, 0.13))
    A.done(t, A.mixs(t, 0.2, A.bsdf(t, c, 0.6, 0.35), A.sh(t, 'ShaderNodeBsdfTranslucent', Color=c)), False)
    return (m, q, b)

def build(M, col, C, PL):
    G = geo
    rng = np.random.RandomState(21)
    N = col['NEAR']
    L = col['LAND']
    Gc = col['GREEN']
    R = load('namaqualand_boulder_02') + load('namaqualand_boulder_05') + load('namaqualand_cliff_02')
    s = srccol('W_SRC_ROCKS', R)
    P = []
    sc = []
    ix = []
    for x, y, r, k in ROCKS:
        P.append((x, y, -0.22 * r * 1.7))
        sc.append(r * 2.6)
        ix.append(k)
        for q in range(5 if r > 3 else 2):
            a = rng.uniform(0, 6.28)
            e = r * rng.uniform(0.9, 2.1)
            f = r * rng.uniform(0.25, 0.75)
            P.append((x + e * math.cos(a), y + e * math.sin(a), -0.35 * f))
            sc.append(f * 2)
            ix.append(rng.randint(0, 2))
    for i in range(150):
        a = G.COAST[rng.randint(len(G.COAST))]
        if not (a[0] < -335 or a[0] > 330) or a[1] > 60:
            continue
        x, y = a + rng.uniform(-9, 9, 2)
        f = rng.uniform(0.8, 3.8)
        P.append((x, y, float(G.height(np.array([x]), np.array([y]), G.sd([x], [y]))[0]) - 0.3 * f))
        sc.append(f * 2)
        ix.append(rng.randint(0, 3))
    o = scatter('ROCKS', P, sc, rng.uniform(0, 6.28, len(P)), ix, s, L, rng.uniform(-0.25, 0.25, len(P)))
    B = []
    for i, (r, h, c, l, z) in enumerate(((1.5, 1.0, 7, 170, 0.26), (1.1, 0.8, 5, 170, 0.22), (2.1, 1.5, 9, 170, 0.3))):
        V, F, A = G.tree(60 + i, r, h, c, l, z, 0.8, False)
        B.append(mk('SRC_BUSH_%d' % i, V, F, M['bush'], None, dict(age=A[:, 0], along=A[:, 1])))
    s = srccol('W_SRC_BUSH', B)
    n = 30000
    x = rng.uniform(-480, 480, n)
    y = rng.uniform(-225, 150, n)
    d = G.sd(x, y)
    k = (d > 31 + 3 * G.vn(x, y, 9, 17)) & (d < 64) & (rng.rand(n) < 0.62 * (1 - G.ss(40, 64, d)) + 0.12)
    x, y, d = (x[k], y[k], d[k])
    z = G.height(x, y, d)
    scatter('BUSHES', np.stack([x, y, z - 0.15], 1), rng.uniform(0.55, 1.25, len(x)) * (0.55 + 0.45 * G.ss(31, 42, d)), rng.uniform(0, 6.28, len(x)), rng.randint(0, 3, len(x)), s, Gc)
    W = load('fern_02') + load('weed_plant_02') + load('shrub_04') + load('potted_plant_02')
    W = sorted(W, key=lambda o: o.name)
    sz = [1.3 if 'fern' in o.name else 0.8 if 'weed' in o.name else 2.4 if 'potted' in o.name else 3.0 for o in W]
    s = srccol('W_SRC_PLANTS', W)
    n = 9000
    x = rng.uniform(-95, 95, n)
    y = rng.uniform(10, 46, n)
    d = G.sd(x, y)
    k = (d > 30.5 + 2.5 * G.vn(x, y, 7, 18)) & (d < 58) & (rng.rand(n) < 0.42 * (1 - 0.6 * G.ss(40, 58, d)))
    x, y, d = (x[k], y[k], d[k])
    i = rng.randint(0, len(W), len(x))
    scatter('PLANTS', np.stack([x, y, G.height(x, y, d) - 0.04], 1), np.array(sz)[i] * rng.uniform(0.7, 1.3, len(x)), rng.uniform(0, 6.28, len(x)), i, s, Gc)
    log('bushes, plants', len(x))
    ms, mp, ml = small_mats()
    S = []
    for i in range(3):
        V, F, A = shell(i)
        S.append(mk('SRC_SMALL_a%d' % i, V, F, ms, None, dict(age=A[:, 0], along=A[:, 1])))
    for i in range(5):
        u = np.arange(14) * 2 * np.pi / 14
        w = np.linspace(-1.5, 1.5, 9)
        b = np.stack([np.cos(w)[:, None] * np.cos(u), np.cos(w)[:, None] * np.sin(u), np.repeat(np.sin(w)[:, None], 14, 1)], -1).reshape(-1, 3)
        b = b * (1 + 0.35 * (G.vn(b[:, 0] * 2 + i * 9, b[:, 1] * 2 + b[:, 2], 0.8, 90) - 0.5))[:, None] * [0.5, 0.5 * rng.uniform(0.6, 0.95), 0.5 * rng.uniform(0.4, 0.7)]
        q = np.arange(126).reshape(9, 14)
        j = np.roll(q, -1, 1)
        S.append(mk('SRC_SMALL_b%d' % i, b, np.stack([q[:-1], j[:-1], j[1:], q[1:]], -1).reshape(-1, 4), mp, None))
    for i in range(3):
        a = np.linspace(0, 1, 12)
        b = np.linspace(-1, 1, 7)
        w = 0.24 * np.sin(np.pi * a ** 0.8)[:, None] * b
        V = np.stack([w, np.repeat(a[:, None] - 0.5, 7, 1), 0.1 + 0.3 * (w / 0.24) ** 2 * 0.5 + 0.12 * np.sin(a * 5 + i)[:, None] + 0.03 * np.sin(w * 30)], -1).reshape(-1, 3)
        q = np.arange(84).reshape(12, 7)
        S.append(mk('SRC_SMALL_c%d' % i, V, np.stack([q[:-1, :-1], q[:-1, 1:], q[1:, 1:], q[1:, :-1]], -1).reshape(-1, 4), ml, None, dict(along=np.repeat(a, 7))))
    s = srccol('W_SRC_SMALL', S)

    def put(name, n, dens, kinds, size, area=(-22, 22, -15.5, 15), sink=0.12):
        x = rng.uniform(area[0], area[1], n)
        y = rng.uniform(area[2], area[3], n)
        d = G.sd(x, y)
        k = rng.rand(n) < dens(x, y, d)
        x, y, d = (x[k], y[k], d[k])
        f = rng.uniform(0.5, 1.4, len(x)) * size * rng.lognormal(0, 0.25, len(x))
        scatter(name, np.stack([x, y, G.ground(x, y) - sink * f], 1), f, rng.uniform(0, 6.28, len(x)), rng.choice(kinds, len(x)), s, N, rng.normal(0, 0.35, len(x)))
        return len(x)
    line = lambda x, y, d: np.exp(-((d - 3.6 + G.vn(x, y, 3, 19) - 0.5) / 0.55) ** 2)
    a = put('SHELLS', 5000, lambda x, y, d: 0.05 + 0.42 * line(x, y, d) + 0.1 * np.exp(-np.hypot(x - 3, y + 13) / 2.5), (0, 1, 2), 0.03)
    b = put('PEBBLES', 16000, lambda x, y, d: (0.06 + 0.5 * line(x, y, d)) * (d > 0.4), (3, 4, 5, 6, 7), 0.014, sink=0.2)
    c = put('LEAVES', 2600, lambda x, y, d: 0.03 + 0.1 * line(x, y, d) + 0.35 * G.ss(22, 31, d) + 0.35 * np.exp(-np.hypot(x, y) / 2.2), (8, 9, 10), 0.1, sink=0)
    put('SHELLS_M', 900, lambda x, y, d: 0.1 * (d > 0.6), (0, 1, 2), 0.022, (0.5, 6, -14.6, -10.5))
    put('PEBBLES_M', 2600, lambda x, y, d: 0.22 * (d > 0.5), (3, 4, 5, 6, 7), 0.009, (0.5, 6, -14.6, -10.5), 0.2)
    log('shells', a, 'pebbles', b, 'leaves', c)

    def one(o, x, y, size, rz=0, rx=0, ry=0, dz=0, link=N, name=None):
        for u in list(o.users_collection):
            u.objects.unlink(o)
        link.objects.link(o)
        o.rotation_mode = 'XYZ'
        o.rotation_euler = (rx, ry, rz)
        o.scale = (size,) * 3
        o.location = (x, y, float(G.ground(x, y)[0]) + dz)
        if name:
            o.name = name
        return o
    sh = load('lambis_shell')[0]
    one(sh, 4.15, -12.35, 0.15, 0.7, name='SHELL_BIG')
    q = sh.copy()
    N.objects.link(q)
    q.name = 'SHELL_BIG2'
    q.location = (-3.1, -6.0, float(G.ground(-3.1, -6.0)[0]) - 0.01)
    q.rotation_euler = (0.3, 0, 2.2)
    q.scale = (0.13,) * 3
    br = load('dry_branches_medium_01')
    for o, (x, y, k, r) in zip(br, ((6.2, -10.9, 1.5, 0.5), (-5.4, -10.6, 1.1, 2.0), (3.4, -1.2, 0.9, 1.2))):
        one(o, x, y, k, r, dz=-0.03)
    one(load('dead_quiver_trunk')[0], -9.5, -9.7, 4.2, 0.35, math.pi / 2, 0, 0.1, name='DRIFTWOOD')
    nm = bpy.data.objects['PALM_NUTS'].data
    m = nm.copy()
    nv = len(nm.vertices) // 9
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(m)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=bm.verts[nv:], context='VERTS')
    bm.to_mesh(m)
    bm.free()
    v = np.empty(nv * 3, np.float32)
    m.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3)
    v -= v.mean(0)
    m.vertices.foreach_set('co', v.ravel())
    m.attributes['age'].data.foreach_set('value', np.full(nv, 0.9, np.float32))
    m.update()
    for i, (x, y, rx, ry) in enumerate(((1.05, -0.55, 1.4, 0.3), (-1.5, 0.6, 1.2, 1.9), (2.6, 0.9, 1.7, 0.8), (5.2, -11.8, 1.5, 0.2))):
        o = bpy.data.objects.new('COCONUT_%d' % i, m)
        N.objects.link(o)
        o.rotation_euler = (rx, ry, i)
        o.location = (x, y, float(G.ground(x, y)[0]) + 0.075)
    for i, (x, y, az, L_) in enumerate(((3.6, 2.6, 2.7, 3.4), (-4.6, 1.8, 0.4, 3.0), (-7.5, -6.2, -0.5, 2.2))):
        V, F, A, _ = G.frond(np.random.RandomState(200 + i), L_, 6, 14, az, 70, 3, lf=0.6, old=0.95, hang=0.12, bare=0.25)
        g = G.ground(x + V[:, 0], y + V[:, 1])
        V[:, 2] = np.maximum(V[:, 2] * 0.35, 0) + 0.0
        V = V + [x, y, 0]
        V[:, 2] += g + 0.01
        mk('DRY_LEAF_%d' % i, V, F, M['leaf'], N, dict(age=A[:, 0], along=A[:, 1]))
