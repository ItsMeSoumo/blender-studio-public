import bpy, os, sys, math, time, numpy as np
H = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [H, os.path.dirname(H)]
import geo, layout as Lay
from geo import stalk, wave_edge, wave_phase, bag_path, ground, sd, height
T0 = time.time()

def log(*a):
    print('[world %5.1fs]' % (time.time() - T0), *a, flush=True)

def coll(n, parent=None, hide=False):
    c = bpy.data.collections.get(n) or bpy.data.collections.new(n)
    p = parent or bpy.context.scene.collection
    if c.name not in p.children:
        p.children.link(c)
    return c

def mk(name, V, F_, mat=None, col=None, attrs={}, uv=None, smooth=True):
    V = np.asarray(V, np.float32)
    F_ = np.asarray(F_, np.int32)
    k = F_.shape[1]
    m = bpy.data.meshes.new(name)
    m.vertices.add(len(V))
    m.vertices.foreach_set('co', V.ravel())
    m.loops.add(F_.size)
    m.loops.foreach_set('vertex_index', F_.ravel())
    m.polygons.add(len(F_))
    m.polygons.foreach_set('loop_start', np.arange(0, F_.size, k, dtype=np.int32))
    for n, a in attrs.items():
        a = np.asarray(a, np.float32)
        m.attributes.new(n, 'FLOAT', 'POINT').data.foreach_set('value', a.ravel())
    if uv is not None:
        m.uv_layers.new(name='UVMap').data.foreach_set('uv', np.asarray(uv, np.float32)[F_.ravel()].ravel())
    m.polygons.foreach_set('use_smooth', np.full(len(F_), smooth))
    m.update(calc_edges=True)
    if mat:
        m.materials.append(mat)
    o = bpy.data.objects.new(name, m)
    (col or bpy.context.scene.collection).objects.link(o)
    return o

def nd(t, typ, *inp, out=0, name=None, i={}, **props):
    n = t.nodes.new(typ)
    for k, v in props.items():
        setattr(n, k, v)
    S = [s for s in n.inputs if s.enabled]
    for s, v in list(zip(S, inp)) + [(next((s for s in S if s.name == k)), v) for k, v in i.items()]:
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            t.links.new(v, s)
        else:
            s.default_value = v
    if name:
        n.name = n.label = name
    O = [s for s in n.outputs if s.enabled]
    return O[out] if O else n

def math_(t, op, *a, **k):
    return nd(t, 'ShaderNodeMath', *a, operation=op, **k)

def mrange(t, v, a, b, c=0.0, d=1.0, smooth=True):
    return nd(t, 'ShaderNodeMapRange', v, a, b, c, d, interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR')

def gtree(name):
    t = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    t.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    return t

def gmod(o, t):
    m = o.modifiers.new(t.name, 'NODES')
    m.node_group = t
    return m

def attr(t, n):
    return nd(t, 'GeometryNodeInputNamedAttribute', n, data_type='FLOAT')

def scatter(name, P, sc, rz, idx, src, col, tilt=None):
    n = len(P)
    P = np.asarray(P, np.float32)
    m = bpy.data.meshes.new(name)
    m.vertices.add(n)
    m.vertices.foreach_set('co', P.ravel())
    for k, a in dict(sc=sc, rz=rz, tilt=np.zeros(n) if tilt is None else tilt).items():
        m.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', np.asarray(a, np.float32))
    m.attributes.new('idx', 'INT', 'POINT').data.foreach_set('value', np.asarray(idx, np.int32))
    m.update()
    o = bpy.data.objects.new(name, m)
    col.objects.link(o)
    t = gtree('GN_' + name)
    g = nd(t, 'NodeGroupInput')
    ci = t.nodes.new('GeometryNodeCollectionInfo')
    ci.inputs['Collection'].default_value = src
    ci.inputs['Separate Children'].default_value = True
    ci.inputs['Reset Children'].default_value = True
    s = attr(t, 'sc')
    ix = nd(t, 'GeometryNodeInputNamedAttribute', 'idx', data_type='INT')
    rot = nd(t, 'ShaderNodeCombineXYZ', attr(t, 'tilt'), 0.0, attr(t, 'rz'))
    r = nd(t, 'FunctionNodeEulerToRotation', rot)
    p = nd(t, 'GeometryNodeMeshToPoints', g)
    I = t.nodes.new('GeometryNodeInstanceOnPoints')
    for k, v in dict(Points=p, Instance=ci.outputs[0], Rotation=r, Scale=s).items():
        t.links.new(v, I.inputs[k])
    I.inputs['Pick Instance'].default_value = True
    t.links.new(ix, I.inputs['Instance Index'])
    nd(t, 'NodeGroupOutput', I.outputs[0])
    gmod(o, t)
    return o

def srccol(name, objs):
    c = bpy.data.collections.new(name)
    for o in objs:
        for u in list(o.users_collection):
            u.objects.unlink(o)
        c.objects.link(o)
    c.use_fake_user = True
    return c

def g_terrain(full, M, col):
    G = geo
    if full:
        X = G.axis(-620, 570, -5, 6, 0.032, 1.045, 5.0)
        Y = G.axis(-330, 560, -16.4, -0.6, 0.032, 1.045, 5.0)
    else:
        X = G.axis(-620, 570, -6, 6, 1.0, 1.12, 13.0)
        Y = G.axis(-300, 540, -16, 0, 1.0, 1.12, 13.0)
    x, y, Fc = G.grid(X, Y)
    d = G.sd(x, y)
    z = G.height(x, y, d)
    if full:
        z = G.foot(x, y, z + G.sandrel(x, y, d))
    z1 = G.height(x, y, d)
    rel = np.clip((z1 + (G.sandrel(x, y, d) if full else 0) - z) / 0.034, 0, 1) if full else 0 * z
    hol = np.clip(0.5 - G.sandrel(x, y, d) / 0.07, 0, 1) * G.ss(3.4, 6, d) if full else 0 * z
    k = np.hypot(x - Lay.P0[0], y - Lay.P0[1])
    z = z + 0.1 * np.exp(-(k / 0.55) ** 2)
    keep = d > -75
    Fc = Fc[keep[Fc].any(1)]
    used = np.unique(Fc)
    mp = np.zeros(len(x), np.int64)
    mp[used] = np.arange(len(used))
    log('terrain', len(used))
    return mk('ISLAND', np.stack([x, y, z], 1)[used], mp[Fc], M['land'], col, dict(d=d[used], n1=G.en(x[used]), fp=rel[used], hol=hol[used]))

def g_sea(full, M, col):
    G = geo
    X = G.axis(-16000, 16000, -14, 14, 0.55 if full else 12, 1.035 if full else 1.5, lambda p: 1000000000.0)
    Y = G.axis(-16000, 9000, -40, -10, 0.55 if full else 10, 1.035 if full else 1.5, lambda p: 1000000000.0)
    x, y, Fc = G.grid(X, Y)
    d = np.maximum(G.sd(x, y), -9999.0) if not full else G.sd(x, y)
    d = np.maximum(d, -9999.0)
    d2 = G.sd(x, y, G.FAR)
    dd = np.where(d > -60, d, np.maximum(d, d2 - 0))
    keep = d < 14
    Fc = Fc[keep[Fc].any(1)]
    used = np.unique(Fc)
    mp = np.zeros(len(x), np.int64)
    mp[used] = np.arange(len(used))
    r = np.hypot(x, y)
    amp = G.ss(-13, -70, d) * (1 - G.ss(250, 900, r)) * 0.55
    sink = -3.0 * G.ss(-11.3, -8.5, d) * (np.abs(x) < 900)
    o = mk('SEA', np.stack([x, y, sink], 1)[used], mp[Fc], M['sea'], col, dict(d=dd[used], amp=amp[used], rr=r[used]))
    log('sea', len(used))
    if full:
        t = gtree('GN_SEA_STORE')
        g = nd(t, 'NodeGroupInput')
        p = nd(t, 'GeometryNodeInputPosition')
        s = nd(t, 'GeometryNodeStoreNamedAttribute', g, None, 'p0', p, data_type='FLOAT_VECTOR', domain='POINT')
        nd(t, 'NodeGroupOutput', s)
        gmod(o, t)
        w = o.modifiers.new('OCEAN', 'OCEAN')
        w.geometry_mode = 'DISPLACE'
        w.spatial_size = 60
        w.size = 1
        w.resolution = w.viewport_resolution = 12
        w.wave_scale = 1.15
        w.choppiness = 1.15
        w.wind_velocity = 9.5
        w.wave_alignment = 0.35
        w.wave_direction = math.radians(75)
        w.random_seed = 4
        w.wave_scale_min = 0.05
        for f in (0, 3000):
            w.time = f / 30 * 0.9
            w.keyframe_insert('time', frame=f)
        for c in fcurves(o):
            for k in c.keyframe_points:
                k.interpolation = 'LINEAR'
            c.extrapolation = 'LINEAR'
        t = gtree('GN_SEA_MASK')
        g = nd(t, 'NodeGroupInput')
        p = nd(t, 'GeometryNodeInputPosition')
        p0 = nd(t, 'GeometryNodeInputNamedAttribute', 'p0', data_type='FLOAT_VECTOR')
        q = nd(t, 'ShaderNodeMix', attr(t, 'amp'), p0, p, data_type='VECTOR', clamp_factor=False)
        sp = nd(t, 'GeometryNodeSetPosition', g, None, q)
        nd(t, 'NodeGroupOutput', sp)
        gmod(o, t)
    return o

def fcurves(o):
    a = o.animation_data.action
    try:
        return list(a.fcurves)
    except AttributeError:
        return [c for l in a.layers for s in l.strips for b in s.channelbags for c in b.fcurves]

def wash_fields(t, sec, d, n1, ph):
    G = geo
    m = lambda op, *a, **k: math_(t, op, *a, **k)
    p = m('FRACT', m('ADD', m('DIVIDE', m('SUBTRACT', sec, G.T_UP), G.T_W), ph))
    up = m('SUBTRACT', 1.0, m('POWER', m('SUBTRACT', 1.0, m('DIVIDE', p, G.UP, use_clamp=True)), 2.0))
    f = m('MULTIPLY', up, m('SUBTRACT', 1.0, mrange(t, p, G.UP + 0.02, G.UP + 0.36)))
    E = m('ADD', G.E_LO, m('MULTIPLY', f, m('ADD', G.E_HI - G.E_LO, n1)))
    be = m('SUBTRACT', E, d)
    B = m('ADD', -12.0, m('MULTIPLY', 11.5, m('DIVIDE', m('SUBTRACT', p, 0.5), 0.5, use_clamp=True)))
    bd = m('SUBTRACT', m('ADD', B, m('MULTIPLY', n1, 1.2)), d)
    return (p, be, bd, m('MULTIPLY', m('MULTIPLY', mrange(t, p, 0.52, 0.7), m('SUBTRACT', 1.0, mrange(t, B, -3.0, -0.4))), 0.3))

def g_swash(full, M, col):
    G = geo
    C = G.COAST
    i0 = np.argmin(np.hypot(C[:, 0] + 478, C[:, 1] + 150))
    C = np.roll(C, -i0, 0)
    i1 = np.argmin(np.hypot(C[:, 0] - 500, C[:, 1] - 60))
    C = C[:i1 + 1]
    if C[len(C) // 2, 1] > 100:
        C = G.COAST[::-1]
        i0 = np.argmin(np.hypot(C[:, 0] + 478, C[:, 1] + 150))
        C = np.roll(C, -i0, 0)
        i1 = np.argmin(np.hypot(C[:, 0] - 500, C[:, 1] - 60))
        C = C[:i1 + 1]
    le = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(C, axis=0).T))])
    j = np.argmin(abs(C[:, 0]) + 1000.0 * (abs(C[:, 1] - Lay.SHORE_Y) > 1))
    u0 = le[j] - C[j, 0]
    a = G.axis(-u0, le[-1] - u0, -6, 8, 0.05 if full else 0.8, 1.05 if full else 1.25, 2.2 if full else 14) + u0
    a = a[(a >= 0) & (a <= le[-1])]
    x = np.interp(a, le, C[:, 0])
    y = np.interp(a, le, C[:, 1])
    tx = np.gradient(x, a)
    ty = np.gradient(y, a)
    l = np.hypot(tx, ty)
    nx, ny = (-ty / l, tx / l)
    if ny[len(ny) // 2] < 0:
        nx, ny = (-nx, -ny)
    D = np.concatenate([np.arange(-12, -2, 0.16), np.arange(-2, 3.6, 0.045)]) if full else np.concatenate([np.arange(-12, -2, 2.0), np.arange(-2, 3.6, 0.4)])
    xx = (x + D[:, None] * nx).ravel()
    yy = (y + D[:, None] * ny).ravel()
    dd = np.repeat(D, len(x))
    z0 = G.height(xx, yy, dd)
    hero = 1 - G.ss(12, 40, abs(np.tile(a - u0, len(D))))
    s = np.tile(a - u0, len(D))
    ph = (1 - hero) * (1.1 * vn_(s, 95, 71) + 0.16 * vn_(s, 21, 72))
    q = np.arange(len(xx)).reshape(len(D), -1)
    Fc = np.stack([q[:-1, :-1], q[:-1, 1:], q[1:, 1:], q[1:, :-1]], -1).reshape(-1, 4)
    log('wash', len(xx))
    o = mk('WASH', np.stack([xx, yy, z0], 1), Fc, M['wash'], col, dict(d=dd, z0=z0, ph=ph, n1=G.en(s), far=1 - hero, am=0.65 + 0.7 * vn_(s, 16, 73) * (1 - hero) + 0.35 * hero * 0 + 0.35 * hero))
    t = gtree('GN_WASH')
    g = nd(t, 'NodeGroupInput')
    sec = nd(t, 'GeometryNodeInputSceneTime')
    d, z, n1, far = [attr(t, k) for k in ('d', 'z0', 'n1', 'far')]
    m = lambda op, *a, **k: math_(t, op, *a, **k)
    p, be, bd, bh = wash_fields(t, sec, d, n1, attr(t, 'ph'))
    bump = m('MULTIPLY', bh, m('MULTIPLY', mrange(t, bd, -0.35, 0.12), m('EXPONENT', m('MULTIPLY', m('MAXIMUM', bd, 0.0), -0.8))))
    th = m('MULTIPLY', 0.045, m('SUBTRACT', 1.0, m('EXPONENT', m('MULTIPLY', m('MAXIMUM', be, 0.0), -9.0))))
    film = m('ADD', m('ADD', z, th), m('MULTIPLY', far, 0.05))
    dry = m('SUBTRACT', z, m('MULTIPLY', m('MINIMUM', m('MULTIPLY', be, -1.0), 0.3), 0.3))
    run = m('ADD', m('MULTIPLY', film, m('GREATER_THAN', be, 0.0)), m('MULTIPLY', dry, m('LESS_THAN', be, 0.0)))
    lvl = m('ADD', m('SUBTRACT', 0.0, m('MULTIPLY', mrange(t, d, -10.6, -11.0), 0.012)), bump)
    lvl = m('ADD', lvl, m('MULTIPLY', m('LESS_THAN', m('MULTIPLY', d, 1.0), -0.15), 0.0))
    Z = m('MAXIMUM', run, m('SUBTRACT', lvl, m('MULTIPLY', mrange(t, d, -0.1, 1.2), 0.4)))
    pos = nd(t, 'ShaderNodeSeparateXYZ', nd(t, 'GeometryNodeInputPosition')).node.outputs
    s = nd(t, 'GeometryNodeSetPosition', g, None, nd(t, 'ShaderNodeCombineXYZ', pos[0], pos[1], Z))
    nd(t, 'NodeGroupOutput', s)
    gmod(o, t)
    return o
vn_ = lambda s, k, seed: geo.vn(s, s * 0, k, seed) - 0.5

def g_far(full, M, col):
    G = geo
    x, y, Fc = G.grid(np.linspace(-1330, -710, 90 if full else 24), np.linspace(-240, 510, 100 if full else 26))
    d = G.sd(x, y, G.FAR)
    h = 0
    for a, b, H_, s in ((-950, 60, 95, 120), (-1080, 250, 140, 130), (-860, -80, 50, 60)):
        h = np.maximum(h, H_ * np.exp(-((x - a) ** 2 + (y - b) ** 2) / 2 / s ** 2))
    z = np.maximum(0.06 * d, -4) + h * (0.6 + 0.6 * G.fbm(x, y, 120, 4, 5, True)) * G.ss(10, 110, d) + G.ss(15, 40, d) * (5 + 5 * G.vn(x, y, 16, 8))
    keep = d > -25
    Fc = Fc[keep[Fc].all(1)]
    return mk('FAR_LAND', np.stack([x, y, z], 1), Fc, M['farland'], col, dict(d=d))

def g_hero(full, M, col):
    V, Fc, uv = geo.hero_trunk(full)
    n = 72 if full else 12
    o = mk('PALM_TRUNK', V, Fc, M['bark'], col, dict(s=uv[:, 1]), uv)
    fr = []
    for V, Fc, A, nm in geo.hero_fronds(full):
        q = mk('PALM_' + nm, V - geo.CR, Fc, M['leaf'], col, dict(age=A[:, 0], along=A[:, 1]))
        q.location = geo.CR
        fr.append(q.name)
        if full and nm[0] == 'F':
            k = int(nm[1:])
            for ax, am, w in ((0, 0.01, 0.055), (1, 0.01, 0.047), (2, 0.013, 0.038)):
                dv = q.driver_add('rotation_euler', ax).driver
                dv.expression = '%.4f*(sin(frame*%.3f+%.2f)+.5*sin(frame*%.3f+%.2f))' % (am * (0.6 + 0.05 * (k % 9)), w, k * 1.7 + ax, w * 2.3, k * 0.9)
    sh = []
    rng = np.random.RandomState(3)
    for i in range(9 if full else 5):
        a = i * 2.4
        r = 0.27 + 0.05 * (i % 2)
        u = np.linspace(0, 2 * np.pi, 25 if full else 7)[:-1]
        w = np.linspace(-np.pi / 2, np.pi / 2, 15 if full else 5)
        R = 0.118 * (1 + 0.05 * np.cos(3 * u)[None] * np.cos(w)[:, None])
        b = np.stack([R * np.cos(w)[:, None] * np.cos(u), R * np.cos(w)[:, None] * np.sin(u), 0.142 * np.repeat(np.sin(w)[:, None], len(u), 1)], -1).reshape(-1, 3)
        q = np.arange(len(b)).reshape(len(w), -1)
        j = np.roll(q, -1, 1)
        sh.append((b + geo.CR + [r * math.cos(a), r * math.sin(a), -0.13 + 0.05 * (i % 3)], np.stack([q[:-1], j[:-1], j[1:], q[1:]], -1).reshape(-1, 4), np.stack([np.full(len(b), rng.rand()), np.repeat(w / np.pi + 0.5, len(u))], 1)))
    V, Fc, A = geo.join(sh)
    mk('PALM_NUTS', V, Fc, M['nut'], col, dict(age=A[:, 0], along=A[:, 1]))
    m, n = (60, 96) if full else (5, 12)
    s = np.linspace(0, 1, m)
    th = np.arange(n) * 2 * np.pi / n
    zz = 16.86 + s * 0.85
    rr = 0.155 + 0.075 * np.sin(np.clip(s * 1.25, 0, 1) * np.pi * 0.62)[:, None] - 0.1 * geo.ss(0.55, 1, s)[:, None]
    if full:
        rr = rr + 0.018 * (geo.vn(th * 6 / 6.2832 * 8, s[:, None] * 14, 1, 81) - 0.5) + 0.016 * np.abs(np.sin(th * 2.5 + s[:, None] * 2.6)) ** 3
    low = geo.vn(th * 9, th * 0, 1.0, 83) * 0.22 if full else 0 * th
    c = np.array([Lay.trunk(min(1, 16.9 / 17.2))])
    P = np.stack([geo.CR[0] - 0.012 + rr * np.cos(th), geo.CR[1] + rr * np.sin(th), np.repeat(zz[:, None], n, 1) + low * (1 - s[:, None]) ** 3], -1).reshape(-1, 3)
    q = np.arange(m * n).reshape(m, n)
    j = np.roll(q, -1, 1)
    mk('PALM_FIBRE', P, np.stack([q[:-1], j[:-1], j[1:], q[1:]], -1).reshape(-1, 4), M['fibre'], col, dict(s=np.repeat(s, n)), np.stack([np.tile(th / 6.2832 * 3, m), np.repeat(s * 1.1, n)], 1))
    return fr

def plan(full):
    G = geo
    rng = np.random.RandomState(11)
    st = 5.6 if full else 13.5
    x, y = np.meshgrid(np.arange(-500, 500, st), np.arange(-225, 440, st))
    x = (x + rng.uniform(-0.42, 0.42, x.shape) * st).ravel()
    y = (y + rng.uniform(-0.42, 0.42, y.shape) * st).ravel()
    d = G.sd(x, y)
    k = d > 52 + 10 * G.vn(x, y, 18, 13)
    x, y, d = (x[k], y[k], d[k])
    z = G.height(x, y, d)
    e = 2.0
    gx = (G.height(x + e, y, G.sd(x + e, y)) - z) / e
    gy = (G.height(x, y + e, G.sd(x, y + e)) - z) / e
    sl = np.hypot(gx, gy)
    k = (sl < 1.75) & ~((y > 330) & (gy < -0.15))
    x, y, z, d, sl = (x[k], y[k], z[k], d[k], sl[k])
    C = dict(P=np.stack([x, y, z - 0.4 - 0.9 * sl], 1), sc=(1.0 if full else 2.1) * rng.uniform(0.72, 1.25, len(x)) * (0.72 + 0.28 * G.ss(50, 90, d)), rz=rng.uniform(0, 6.28, len(x)), idx=rng.randint(0, 5, len(x)))
    n = 26000 if full else 9000
    x = rng.uniform(-500, 505, n)
    y = rng.uniform(-240, 240, n)
    d = G.sd(x, y)
    den = G.ss(27, 35, d) * (1 - 0.93 * G.ss(56, 82, d)) * (0.35 + 0.65 * G.vn(x, y, 24, 15))
    k = (d > 27) & (d < 190) & (rng.rand(n) < den) & (np.hypot(x, y) > 17)
    x, y, d = (x[k], y[k], d[k])
    P = []
    g = {}
    for i in range(len(x)):
        c = (int(x[i] // 4), int(y[i] // 4))
        if any((math.hypot(x[j] - x[i], y[j] - y[i]) < (3.4 if full else 4.2) for a in (-1, 0, 1) for b in (-1, 0, 1) for j in g.get((c[0] + a, c[1] + b), ()))):
            continue
        g.setdefault(c, []).append(i)
        P.append(i)
    if not full:
        P = P[:360]
    x, y, d = (x[P], y[P], d[P])
    z = G.height(x, y, d)
    gx = G.sd(x + 1, y) - d
    gy = G.sd(x, y + 1) - d
    m = len(x)
    pal = dict(P=np.stack([x, y, z - 0.15], 1), sc=rng.uniform(0.75, 1.2, m) * (0.9 + 0.2 * G.ss(45, 90, d)), rz=np.arctan2(-gy, -gx) + rng.normal(0, 0.7, m) * (1 + G.ss(40, 70, d) * 3), idx=rng.randint(0, 3, m))
    return (C, pal)

def g_green(full, M, col):
    C, P = plan(full)
    src = []
    if full:
        for i, (R, H_, c, l) in enumerate(((3.9, 8.5, 16, 250), (3.3, 10.5, 13, 260), (4.6, 8.0, 20, 230), (3.0, 7.0, 11, 260), (3.7, 12.5, 14, 260))):
            V, F_, A = geo.tree(20 + i, R, H_, c, l)
            src.append(mk('SRC_TREE_%d' % i, V, F_, M['canopy'], None, dict(age=A[:, 0], along=A[:, 1])))
    else:
        for i in range(5):
            u = np.arange(5) * 2 * np.pi / 5
            b = np.concatenate([np.stack([r * np.cos(u + k), r * np.sin(u + k), np.full(5, h)], 1) for k, (r, h) in enumerate(((3.3, 3.0), (3.9, 6.0), (1.6, 8.8 + i * 0.5)))])
            q = np.arange(15).reshape(3, 5)
            j = np.roll(q, -1, 1)
            src.append(mk('SRC_TREE_%d' % i, b, np.stack([q[:-1], j[:-1], j[1:], q[1:]], -1).reshape(-1, 4), M['canopy'], None, smooth=False))
    s = srccol('W_SRC_TREES', src)
    scatter('JUNGLE', C['P'], C['sc'], C['rz'], C['idx'], s, col)
    pp = []
    for i, (h, l) in enumerate(((11.0, 2.2), (13.5, 4.2), (9.0, 3.2))):
        V, F_, A = geo.palm(3 + i, h, l, full)
        pp.append(mk('SRC_PALM_%d' % i, V, F_, M['palmfar'], None, dict(age=A[:, 0], along=A[:, 1])))
    s = srccol('W_SRC_PALMS', pp)
    scatter('PALM_BELT', P['P'], P['sc'], P['rz'], P['idx'], s, col)
    log('jungle trees', len(C['P']), 'palms', len(P['P']))
    return (C, P)

def greymats():
    c = dict(land=(0.8, 0.7, 0.5), sea=(0.1, 0.45, 0.55), wash=(0.75, 0.9, 0.92), farland=(0.25, 0.38, 0.22), bark=(0.45, 0.36, 0.27), leaf=(0.22, 0.45, 0.12), nut=(0.35, 0.42, 0.12), fibre=(0.35, 0.24, 0.14), canopy=(0.13, 0.3, 0.09), palmfar=(0.2, 0.42, 0.12), rock=(0.4, 0.36, 0.32))
    M = {}
    for k, v in c.items():
        m = bpy.data.materials.new('W_' + k)
        m.diffuse_color = (*v, 1)
        m.use_nodes = True
        b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'))
        b.inputs['Base Color'].default_value = (*v, 1)
        b.inputs['Roughness'].default_value = 0.7
        M[k] = m
    return M

def greyjungle(o):
    m = o.data
    g = bpy.data.materials.new('W_land_green')
    g.diffuse_color = (0.16, 0.3, 0.1, 1)
    m.materials.append(g)
    d = np.zeros(len(m.vertices), np.float32)
    m.attributes['d'].data.foreach_get('value', d)
    i = np.zeros(len(m.loops), np.int32)
    m.loops.foreach_get('vertex_index', i)
    m.polygons.foreach_set('material_index', (d[i].reshape(-1, 4).mean(1) > 40).astype(np.int32))

def build(light='day', detail='full'):
    full = detail == 'full'
    sc = bpy.context.scene
    sc.render.fps = 30
    col = {k: coll('W_' + k) for k in ('LAND', 'SEA', 'HERO_PALM', 'GREEN', 'NEAR', 'LIGHT')}
    if full:
        import mats
        M = mats.make()
    else:
        M = greymats()
    land = g_terrain(full, M, col['LAND'])
    g_far(full, M, col['LAND'])
    g_sea(full, M, col['SEA'])
    g_swash(full, M, col['SEA'])
    fr = g_hero(full, M, col['HERO_PALM'])
    log('hero palm')
    C, P = g_green(full, M, col['GREEN'])
    if full:
        import near
        near.build(M, col, C, P)
    else:
        greyjungle(land)
        rocks_grey(M, col['LAND'])
    if full:
        for k in ('SEA', 'WASH'):
            bpy.data.objects[k].visible_shadow = False
        bpy.data.objects['WASH'].visible_diffuse = False
        sc.cycles.use_light_tree = False
    if full:
        [set_light(k) for k in ('sunset', 'morning', 'day')]
    set_light(light, full)
    log('ready', light, detail)
    return dict(island='ISLAND', sea='SEA', wash='WASH', trunk='PALM_TRUNK', stalk='PALM_STALK', leaves=fr, sun='W_SUN', collections=['W_' + k for k in col])
ROCKS = [(-428, -262, 9, 0), (-452, -268, 6, 1), (-396, -286, 5, 2), (150, -150, 3.2, 1), (158, -156, 2.2, 0), (388, -118, 7, 2), (410, -128, 4.5, 0), (-330, -215, 3.4, 1), (-318, -188, 2.4, 2), (425, -100, 3.5, 1), (-250, -330, 11, 0), (-238, -344, 7, 2), (340, -86, 2.4, 0)]

def rocks_grey(M, col):
    rng = np.random.RandomState(2)
    for i, (x, y, r, k) in enumerate(ROCKS):
        u = np.arange(7) * 2 * np.pi / 7
        b = np.concatenate([np.stack([q * r * np.cos(u) * rng.uniform(0.8, 1.2, 7), q * r * np.sin(u) * rng.uniform(0.8, 1.2, 7), np.full(7, h * r) * rng.uniform(0.8, 1.2, 7)], 1) for q, h in ((1.1, -0.5), (1, 0.3), (0.45, 0.95))])
        q = np.arange(21).reshape(3, 7)
        j = np.roll(q, -1, 1)
        o = mk('ROCK_%d' % i, b, np.stack([q[:-1], j[:-1], j[1:], q[1:]], -1).reshape(-1, 4), M['rock'], col, smooth=False)
        o.location = (x, y, 0)

def set_light(name='day', full=True):
    sc = bpy.context.scene
    c = coll('W_LIGHT')
    o = bpy.data.objects.get('W_SUN')
    if not o:
        o = bpy.data.objects.new('W_SUN', bpy.data.lights.new('W_SUN', 'SUN'))
        c.objects.link(o)
    from mathutils import Vector
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = Vector(Lay.SUN[name]).to_track_quat('Z', 'Y')
    o.location = (0, 0, 40)
    o.data.energy = 4
    o.data.angle = 0.009
    sc['w_light'] = name
    if full:
        import mats
        mats.sky(name, o)
CHANGES = ((27.93, 'day'), (38.05, 'sunset'), (1000000000.0, 'morning'))

def at(t, frame=True):
    n = next((k for e, k in CHANGES if t < e - 1e-06))
    sc = bpy.context.scene
    if sc.get('w_light') != n:
        set_light(n, True)
    if frame:
        f = t * 30
        sc.frame_set(int(f + 0.0001), subframe=max(0.0, min(0.999, f - int(f + 0.0001))))
    return n

def light_grey_window(sc):
    s = sc.display.shading
    s.light = 'STUDIO'
    s.color_type = 'MATERIAL'
    s.show_shadows = True
    s.show_cavity = False
if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['grey']
    det = a[0]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    print(build(a[1] if len(a) > 1 else 'day', det))
    light_grey_window(bpy.context.scene)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(H, 'world_grey.blend' if det == 'grey' else 'world_full.blend'), compress=True)
    if det != 'grey':
        bpy.ops.file.make_paths_relative()
        bpy.ops.wm.save_mainfile(compress=True)
    if det != 'grey':
        sys.exit()
    dg = bpy.context.evaluated_depsgraph_get()
    n = 0
    for i in dg.object_instances:
        if i.object.type == 'MESH':
            me = i.object.data
            n += len(me.loops) - 2 * len(me.polygons)
    log('triangles in the window', n)
