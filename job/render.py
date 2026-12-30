"""night1: one still, a ball and a pin in a wooden hall at night. Unit = radius of the ball.
farm: FRAMES="0,1" OUT=dir blender -b -P render.py -- [mode]   mode test: each number is one variant of VAR; mode final: each number is a new seed of variant V0
LIVE=1 (inside an open Blender): builds the scene only, in a scene of its own"""
import bpy, sys, os, math, json, numpy as np
from mathutils import Vector, Matrix
LIVE = bool(globals().get('LIVE_DIR')); HERE = globals().get('LIVE_DIR') or os.path.dirname(os.path.abspath(__file__)); a = [] if LIVE else sys.argv[sys.argv.index('--') + 1:]; kv = dict(x.split('=') for x in a if '=' in x)
rng = np.random.default_rng(7); LOOK = 'C'
if LIVE:
    old = bpy.data.scenes.get('night1'); S = bpy.data.scenes.new('night1_new')
    if old:
        for o in list(old.collection.all_objects): bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.scenes.remove(old)
    S.name = 'night1'
else: bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene
COL = S.collection
sm = lambda e0, e1, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1))
# ---------------------------------------------------------------- helpers
def mesh(name, v, f, mat=None, smooth=True):
    m = bpy.data.meshes.new(name); m.from_pydata([tuple(map(float, p)) for p in v], [], [tuple(map(int, q)) for q in f]); m.update()
    if smooth: m.shade_smooth()
    o = bpy.data.objects.new(name, m); COL.objects.link(o)
    if mat: m.materials.append(mat)
    return o
def attr(o, name, val): o.data.attributes.new(name, 'FLOAT', 'POINT').data.foreach_set('value', np.asarray(val, 'f'))
def vattr(o, name, val): o.data.attributes.new(name, 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.asarray(val, 'f').ravel())
def grid(nu, nv, wrap=True):
    f = []
    for i in range(nv - 1):
        for j in range(nu if wrap else nu - 1): k = (j + 1) % nu; f.append((i * nu + j, i * nu + k, (i + 1) * nu + k, (i + 1) * nu + j))
    return f
def tube(name, pts, r, mat, closed=False, n=10):
    P = np.asarray(pts, float); N = len(P); r = np.broadcast_to(np.asarray(r, float), N); V = []; prev = None
    for i in range(N):
        t = P[(i + 1) % N] - P[i - 1] if closed else P[min(i + 1, N - 1)] - P[max(i - 1, 0)]; t = t / (np.linalg.norm(t) + 1e-9)
        if prev is None: prev = np.cross(t, (0, 0, 1) if abs(t[2]) < .9 else (1, 0, 0))
        u = prev - t * prev.dot(t); u /= np.linalg.norm(u) + 1e-9; prev = u; w = np.cross(t, u)
        for j in range(n): q = 2 * math.pi * j / n; V.append(P[i] + r[i] * (math.cos(q) * u + math.sin(q) * w))
    f = grid(n, N) + ([((N - 1) * n + j, (N - 1) * n + (j + 1) % n, (j + 1) % n, j) for j in range(n)] if closed else [tuple(range(n))[::-1], tuple((N - 1) * n + j for j in range(n))])
    return mesh(name, V, f, mat)
def box(name, c, s, mat, rot=None):
    x, y, z = [q / 2 for q in s]; V = np.array([(i, j, k) for i in (-x, x) for j in (-y, y) for k in (-z, z)]); V = V @ np.array((rot or Matrix.Identity(3))).T + np.array(c)
    o = mesh(name, V, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], mat, False); b = o.modifiers.new('b', 'BEVEL'); b.width = min(s) * .08; b.segments = 2; return o
def ring_pts(c, r, n=96, axis='Y'):
    q = np.linspace(0, 2 * math.pi, n, endpoint=False); o = np.zeros(n)
    return np.array(c) + (np.c_[r * np.cos(q), o, r * np.sin(q)] if axis == 'Y' else np.c_[r * np.cos(q), r * np.sin(q), o])
class M:
    """tiny node helper"""
    def __init__(s, name): s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.t.nodes.clear(); s.out = s.n('ShaderNodeOutputMaterial')
    def n(s, k, **p):
        x = s.t.nodes.new(k)
        for a_, b in p.items(): setattr(x, a_, b)
        return x
    def k(s, x, y): s.t.links.new(x, y)
    def pr(s, **p):
        b = s.n('ShaderNodeBsdfPrincipled'); s.k(b.outputs[0], s.out.inputs[0]); s.b = b
        for a_, v in p.items(): b.inputs[a_.replace('_', ' ')].default_value = v
        return b
    def math(s, op, x, y=0., z=0., clamp=False):
        q = s.n('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((x, y, z)):
            if isinstance(v, (int, float)): q.inputs[i].default_value = v
            else: s.k(v, q.inputs[i])
        return q.outputs[0]
    def mix(s, f, x, y, mode='MIX'):
        q = s.n('ShaderNodeMix', data_type='RGBA', blend_type=mode); I = [i for i in q.inputs if i.type == 'RGBA']; F = q.inputs[0]
        for i, v in ((F, f), (I[0], x), (I[1], y)):
            if isinstance(v, (int, float, tuple)): i.default_value = v if not isinstance(v, tuple) or len(v) == 4 else (*v, 1)
            else: s.k(v, i)
        return next(o for o in q.outputs if o.type == 'RGBA')
    def ramp(s, x, stops, mode='LINEAR'):
        r = s.n('ShaderNodeValToRGB'); s.k(x, r.inputs[0]); e = r.color_ramp; e.interpolation = mode
        while len(e.elements) < len(stops): e.elements.new(1)
        for q, (p, c) in zip(e.elements, stops): q.position = p; q.color = (*c, 1) if isinstance(c, tuple) else (c, c, c, 1)
        return r.outputs[0]
    def at(s, name): return s.n('ShaderNodeAttribute', attribute_name=name)
    def noise(s, scale, detail=4, rough=.55, vec=None, dist=0.):
        q = s.n('ShaderNodeTexNoise'); q.inputs['Scale'].default_value = scale; q.inputs['Detail'].default_value = detail; q.inputs['Roughness'].default_value = rough; q.inputs['Distortion'].default_value = dist
        if vec: s.k(vec, q.inputs['Vector'])
        return q
    def bump(s, h, strength, dist, normal=None):
        q = s.n('ShaderNodeBump'); q.inputs['Strength'].default_value = strength; q.inputs['Distance'].default_value = dist; s.k(h, q.inputs['Height'])
        if normal: s.k(normal, q.inputs['Normal'])
        return q.outputs[0]
def emis(name, col, st):
    m = M(name); e = m.n('ShaderNodeEmission'); e.inputs[0].default_value = (*col, 1); e.inputs[1].default_value = st; m.k(e.outputs[0], m.out.inputs[0]); return m.m
def flat(name, col, rough=.6, metal=0.): m = M(name); m.pr(Base_Color=(*col, 1), Roughness=rough, Metallic=metal); return m.m
IMG = {}
def tex(m, name, kind, vec):
    p = os.path.join(HERE, 'tex', f'{name}_{kind}.jpg'); im = IMG.get(p) or IMG.setdefault(p, bpy.data.images.load(p))
    if kind != 'diff': im.colorspace_settings.name = 'Non-Color'
    q = m.n('ShaderNodeTexImage', image=im); m.k(vec, q.inputs[0]); return q.outputs[0]
def wood(name, tx, tile, tint, bright, rough, nor=.5, coat=0., axis='XY', gloss=None):
    """scanned boards; axis = which two world axes carry the picture (first one along the boards)"""
    m = M(name); g = m.n('ShaderNodeNewGeometry'); s = m.n('ShaderNodeSeparateXYZ'); m.k(g.outputs['Position'], s.inputs[0]); c = m.n('ShaderNodeCombineXYZ')
    for i, ax in enumerate(axis): m.k(m.math('DIVIDE', s.outputs[ax], tile), c.inputs[i])
    v = c.outputs[0]; b = m.pr(Specular_IOR_Level=.5); col = m.mix(1., tex(m, tx, 'diff', v), tuple(q * bright for q in tint), 'MULTIPLY')
    spots = m.noise(.35, 5, .6, g.outputs['Position']).outputs[0]; col = m.mix(m.ramp(spots, [(.35, 0.), (.7, .55)]), col, (.012, .007, .004)); m.k(col, b.inputs['Base Color'])
    r = tex(m, tx, 'rough', v); smear = m.noise(1.6, 5, .65, g.outputs['Position']).outputs[0]
    m.k(m.math('ADD', m.math('MULTIPLY', r, rough), m.math('MULTIPLY', smear, .10 if coat else .2)), b.inputs['Roughness'])
    nm = m.n('ShaderNodeNormalMap'); nm.inputs[0].default_value = nor; m.k(tex(m, tx, 'nor_gl', v), nm.inputs[1]); m.k(nm.outputs[0], b.inputs['Normal'])
    if coat:
        b.inputs['Coat Weight'].default_value = coat; m.k(m.ramp(smear, [(.38, .035), (.72, gloss or .16)]), b.inputs['Coat Roughness']); nc = m.n('ShaderNodeNormalMap'); nc.inputs[0].default_value = nor * .22; m.k(nm.inputs[1].links[0].from_socket, nc.inputs[1]); m.k(nc.outputs[0], b.inputs['Coat Normal'])
    return m.m

# ---------------------------------------------------------------- Bo
BO = np.array((-.80, 0., 1.)); YAW, PITCH, ROLL = math.radians(27), math.radians(12), math.radians(8)      # his face: 0 = straight at the camera, + = towards Pip, up
Rface = Matrix.Rotation(YAW, 3, 'Z') @ Matrix.Rotation(-PITCH, 3, 'X') @ Matrix.Rotation(ROLL, 3, 'Y')              # local: -Y forward, X to the right of the picture, Z up
def marble():
    m = M('bo'); p = m.at('loc').outputs['Vector']; w = m.noise(1.15, 3, .5, p); add = m.n('ShaderNodeVectorMath', operation='MULTIPLY_ADD'); m.k(w.outputs['Color'], add.inputs[0]); add.inputs[1].default_value = (2.3,) * 3; m.k(p, add.inputs[2])
    sw = m.noise(1.05, 6, .5, add.outputs[0], .5).outputs[0]; fine = m.noise(1.7, 4, .5, add.outputs[0], .8).outputs[0]
    col = m.ramp(sw, [(.30, (.002, .006, .045)), (.44, (.004, .022, .20)), (.52, (.008, .085, .50)), (.565, (.05, .30, .80)), (.60, (.008, .07, .42)), (.75, (.004, .012, .11))]); vein = m.math('MULTIPLY', m.ramp(fine, [(.49, 0.), (.503, .55), (.516, 0.)]), m.ramp(sw, [(.50, 0.), (.60, 1.)])); col = m.mix(vein, col, (.32, .55, .90))
    fl = m.n('ShaderNodeTexVoronoi'); fl.inputs['Scale'].default_value = 34; m.k(p, fl.inputs['Vector']); spark = m.math('LESS_THAN', fl.outputs['Distance'], .085); col = m.mix(spark, col, (.95, .88, .70))
    dust = m.math('MULTIPLY', m.ramp(m.math('ADD', m.at('up').outputs['Fac'], m.math('MULTIPLY', m.noise(14, 6, .7, p).outputs[0], .5)), [(.80, 0.), (1.6, .20)]), 1.); col = m.mix(dust, col, (.45, .38, .30))
    b = m.pr(Specular_IOR_Level=.5, Subsurface_Weight=.12, Subsurface_Scale=.12); b.inputs['Subsurface Radius'].default_value = (.2, .5, 1.); m.k(col, b.inputs['Base Color']); m.k(m.math('MULTIPLY', spark, .8), b.inputs['Metallic']); b.inputs['Roughness'].default_value = .28
    b.inputs['Coat Weight'].default_value = 1.; sc = m.noise(5, 8, .75, p).outputs[0]; m.k(m.math('ADD', m.ramp(sc, [(.42, .025), (.75, .16)]), m.math('MULTIPLY', dust, .8)), b.inputs['Coat Roughness'])
    st = m.n('ShaderNodeVectorMath', operation='MULTIPLY'); m.k(p, st.inputs[0]); st.inputs[1].default_value = (1.5, 60, 14); m.k(m.bump(m.noise(6, 3, .6, st.outputs[0]).outputs[0], .035, .01), b.inputs['Coat Normal']); return m.m
MBO = marble()
def on_bo(v): return (np.asarray(v) @ np.array(Rface).T) + BO
def ell(nu, nv, r): t = np.linspace(0, math.pi, nv); p = np.linspace(0, 2 * math.pi, nu, endpoint=False); return np.array([(r * math.cos(i), r * math.sin(i) * math.cos(j), r * math.sin(i) * math.sin(j)) for i in t for j in p])
ES, EA, EE = np.array((.240, .175, .235)), math.radians(24.5), math.radians(12)
def eyebase(sg): d = np.array((sg * math.sin(EA) * math.cos(EE), -math.cos(EA) * math.cos(EE), math.sin(EE))); u = np.array((0, 0, 1.)) - d * d[2]; u /= np.linalg.norm(u); r = np.cross(d, u) * -1; r = np.cross(u, -d) * -1; return d, u, r
def ball():
    n, k = 200, 120; v = ell(n, k, 1.)[:, [1, 2, 0]]                                # soft eye sockets are pressed into the ball so that the lids sit in it like clay, not on it
    for sg in (-1, 1):
        d, u, r = eyebase(sg); q = np.arccos(np.clip(v @ d, -1, 1)); v = v * (1 - .030 * np.exp(-(q / .40) ** 4))[:, None]
    d = np.array((0, -math.cos(math.radians(-19)), math.sin(math.radians(-19)))); x = v[:, 0]; el = np.degrees(np.arcsin(np.clip(v[:, 2], -1, 1))); fr = v[:, 1] < 0; lane = -21.5 + 5.2 * (np.abs(x) / .19) ** 2     # the smile is a groove in the ball
    return v
bv = ball(); o = mesh('bo', on_bo(bv), grid(200, 120), MBO); vattr(o, 'loc', bv); attr(o, 'up', on_bo(bv)[:, 2] - 1)
dark = flat('line', (.004, .003, .006), .35)
def lidshell(k, q0, q1, nu=40, nv=56):                                                     # part of the eye shell between two angles; the lid edge hangs down in the middle
    V = [(math.cos(t), -math.sin(t) * math.cos(q0 + (q1 - q0) * f), math.sin(t) * math.sin(q0 + (q1 - q0) * f)) for t in np.linspace(.02, math.pi - .02, nv) for f in np.linspace(0, 1, nu)]; return np.array(V) * k, grid(nu, nv, False)
SHUT = math.radians(-46)
for sg in (-1, 1):                                                                         # shut eyes: upper lid over the lower one, a dark crease between them
    d, u, r = eyebase(sg); B = np.c_[r, -d, u]; c = d * .845
    if np.linalg.det(B) < 0: B[:, 0] *= -1
    for nm, (V, F), th in (('lidU', lidshell(1.10, SHUT, math.radians(150)), .030), ('lidL', lidshell(1.045, math.radians(-120), SHUT + .10), .02)):
        P = (V * ES) @ B.T + c; o = mesh(nm, on_bo(P), F, MBO); vattr(o, 'loc', P); attr(o, 'up', P[:, 2] * 0 - 1); m_ = o.modifiers.new('s', 'SOLIDIFY'); m_.thickness = th; m_.offset = 0; b_ = o.modifiers.new('b', 'BEVEL'); b_.width = .012; b_.segments = 3; b_.limit_method = 'ANGLE'
    t = np.linspace(.16, math.pi - .16, 40); q = SHUT - .05; P = (np.c_[np.cos(t), -np.sin(t) * math.cos(q), np.sin(t) * math.sin(q)] * 1.105 * ES) @ B.T + c; tube('crease', on_bo(P), .0150 * np.sqrt(np.clip(1.05 - np.linspace(-1, 1, 40) ** 6, .04, 1)), dark)
q = np.linspace(-1, 1, 41); xx = .165 * q; el = np.radians(-18.5 - 6.0 * (1 - q ** 2)); az = np.arcsin(xx / np.cos(el)); tube('smile', on_bo(np.c_[np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)] * .998), .0150 * np.sqrt(np.clip(1.03 - q ** 8, .03, 1)), dark)
q = np.linspace(-1, 1, 41); xx = .13 * q; el = np.radians(-23.8 - 4.6 * (1 - q ** 2)); az = np.arcsin(xx / np.cos(el)); L = np.c_[np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)]; o = tube('lip', on_bo(L * .982), .028 * np.sqrt(np.clip(1.04 - q ** 2, .02, 1)), MBO); co = np.array([v.co for v in o.data.vertices]); vattr(o, 'loc', (co - BO) @ np.array(Rface)); attr(o, 'up', co[:, 2] * 0 - 1)

# ---------------------------------------------------------------- pins
PZ = np.array((0, .02, .10, .3, .6, .9, 1.2, 1.45, 1.66, 1.82, 1.96, 2.1, 2.22)); PR = np.array((.262, .285, .315, .39, .49, .53, .48, .375, .288, .272, .305, .362, .41))
def spline(x, y, q):                                                                       # monotone cubic
    h = np.diff(x); dl = np.diff(y) / h; mm = np.r_[dl[0], [0 if dl[i] * dl[i + 1] <= 0 else 3 * (h[i] + h[i + 1]) / ((2 * h[i + 1] + h[i]) / dl[i] + (h[i + 1] + 2 * h[i]) / dl[i + 1]) for i in range(len(dl) - 1)], dl[-1]]
    i = np.clip(np.searchsorted(x, q) - 1, 0, len(h) - 1); t = (q - x[i]) / h[i]; return (2 * t ** 3 - 3 * t ** 2 + 1) * y[i] + (t ** 3 - 2 * t ** 2 + t) * h[i] * mm[i] + (-2 * t ** 3 + 3 * t ** 2) * y[i + 1] + (t ** 3 - t ** 2) * h[i] * mm[i + 1]
def prof(z): head = np.sqrt(np.clip(.43 ** 2 - (z - 2.35) ** 2, 0, None)); w = sm(2.08, 2.22, z); return np.where(z < 2.22, spline(PZ, PR, np.minimum(z, 2.22)) * (1 - w) + head * w, head)
def pinmat(name, stripe, chip):
    m = M(name); p = m.at('loc').outputs['Vector']; s = m.n('ShaderNodeSeparateXYZ'); m.k(p, s.inputs[0]); z = s.outputs[2]; grime = m.noise(2.2, 7, .65, p).outputs[0]
    st = m.n('ShaderNodeVectorMath', operation='MULTIPLY'); m.k(p, st.inputs[0]); st.inputs[1].default_value = (9, 9, .7); grain = m.noise(3.2, 6, .6, st.outputs[0], .6).outputs[0]
    base = m.mix(grime, (.80, .74, .64), (.90, .86, .78)); wob = m.math('MULTIPLY_ADD', m.noise(3, 3, .5, p).outputs[0], .012, -.006); zz = m.math('ADD', z, wob)
    band = lambda c, h: m.math('LESS_THAN', m.math('ABSOLUTE', m.math('SUBTRACT', zz, c)), h)
    red = m.math('MAXIMUM', band(1.915, .062), band(1.735, .062)); worn = m.ramp(m.noise(7, 8, .72, p).outputs[0], [(.60, 0.), (.68, .85)]); col = m.mix(m.math('MULTIPLY', red, m.math('SUBTRACT', 1., worn)), base, stripe)
    ln = m.n('ShaderNodeVectorMath', operation='MULTIPLY'); m.k(p, ln.inputs[0]); ln.inputs[1].default_value = (3.5, 3.5, 13); scuff = m.ramp(m.noise(1.6, 9, .74, ln.outputs[0], .8).outputs[0], [(.56, 0.), (.68, .55)]); belly = m.math('MULTIPLY', scuff, m.ramp(m.math('ABSOLUTE', m.math('SUBTRACT', z, .9)), [(.1, 1.), (.75, .12)])); col = m.mix(belly, col, (.19, .15, .13))
    col = m.mix(m.ramp(z, [(0., .55), (.12, 0.)]), col, (.16, .10, .06)); wd = m.mix(grain, (.17, .065, .02), (.50, .25, .085)); b = m.pr(Roughness=.42, Subsurface_Weight=.10, Subsurface_Scale=.08, Coat_Weight=1.)
    b.inputs['Subsurface Radius'].default_value = (1., .55, .3); ht = m.math('MULTIPLY', grain, .15)
    if chip:
        v = m.n('ShaderNodeVectorMath', operation='DISTANCE'); m.k(p, v.inputs[0]); v.inputs[1].default_value = chip; j = m.math('ADD', v.outputs['Value'], m.math('MULTIPLY_ADD', m.noise(6.5, 5, .6, p).outputs[0], .20, -.10)); c = m.math('LESS_THAN', j, .175); edge = m.ramp(j, [(.165, 0.), (.178, 1.), (.20, 0.)]); col = m.mix(c, col, wd); col = m.mix(m.math('MULTIPLY', edge, .6), col, (.10, .05, .02)); ht = m.math('ADD', m.math('MULTIPLY', m.math('SUBTRACT', 1., c), .8), ht); m.k(m.math('SUBTRACT', 1., c), b.inputs['Coat Weight'])
    m.k(col, b.inputs['Base Color']); m.k(m.ramp(grime, [(.35, .07), (.75, .26)]), b.inputs['Coat Roughness']); m.k(m.bump(ht, .25, .02), b.inputs['Normal']); return m.m
class Pin:
    """standing pin that bends in the neck; surf() gives points on its skin for the face"""
    def __init__(s, xy, lean, to, mat, base=0., rot=0.):
        s.h = np.r_[np.linspace(0, .12, 8), np.linspace(.14, 2.2, 90), 2.35 + .43 * np.sin(np.linspace(math.asin(-.14 / .43), math.pi / 2, 42))]; f = np.linspace(0, 2.78, 600); ph = math.radians(base) + math.radians(lean) * sm(.35, 2.15, f); dz = np.gradient(f); s.f = f; s.X = np.cumsum(np.sin(ph) * dz); s.Z = np.cumsum(np.cos(ph) * dz); s.X -= s.X[0]; s.Z -= s.Z[0]; s.ph = ph; s.t = np.array((math.cos(to), math.sin(to), 0)); s.b = np.array((-math.sin(to), math.cos(to), 0)); s.xy = np.array((*xy, 0.)); s.to = to
        n = 96; V, L = [], []
        for h in s.h:
            r = float(prof(np.array([h]))[0])
            for q in np.linspace(0, 2 * math.pi, n, endpoint=False): V.append(s.pt(h, r, q)); L.append((r * math.cos(q + rot), r * math.sin(q + rot), h))
        s.o = mesh('pin', V, grid(n, len(s.h)) + [tuple(range(n))[::-1]], mat); vattr(s.o, 'loc', L)
    def fr(s, h): i = np.interp(h, s.f, np.arange(600)); g = lambda A: float(np.interp(h, s.f, A)); p = g(s.ph); c = s.xy + s.t * g(s.X) + np.array((0, 0, g(s.Z))); return c, s.t * math.cos(p) - np.array((0, 0, math.sin(p))), np.array((0, 0, math.cos(p))) + s.t * math.sin(p)
    def pt(s, h, r, q): c, n, u = s.fr(h); return c + r * (math.cos(q) * n + math.sin(q) * s.b)
    def head(s, az, el, r=.43): c, n, u = s.fr(2.35); return c + r * (math.cos(el) * (math.cos(az) * n + math.sin(az) * s.b) + math.sin(el) * u)
RED = (.52, .012, .010); FAD = (.30, .055, .040); LEAN = 47
def solve(lean):                                                                          # how far from Bo must she stand so that the heads just touch
    lo, hi = 0., 4.
    for _ in range(40):
        x = (lo + hi) / 2; p = Pin.__new__(Pin); f = np.linspace(0, 2.78, 600); ph = math.radians(lean) * sm(.35, 2.15, f); dz = np.gradient(f); X = np.cumsum(np.sin(ph) * dz); Z = np.cumsum(np.cos(ph) * dz); g = np.array((BO[0] + x - X, 0 * X, Z)) - BO[:, None]; r = prof(f); d = np.linalg.norm(g, axis=0); gap = (d - 1 - r * np.where(f > 2.2, 1, .97))[f > .3].min(); hd = np.hypot(BO[0] + x - np.interp(2.35, f, X) - BO[0], np.interp(2.35, f, Z) - 1) - 1.43
        if min(gap, hd) < 0: lo = x
        else: hi = x
    return hi, gap, hd
DX, gap, hd = solve(LEAN); print('pin stands', round(DX, 3), 'gap', round(gap, 3), 'head', round(hd, 3), flush=True)
MP = pinmat('pip', RED, (.10, .22, 2.71)); PIP = Pin((BO[0] + DX, 0.), LEAN, math.pi, MP); MF = pinmat('other', FAD, None)
PY = math.radians(72)                                                                     # her face: 0 = at Bo, 90 = at the camera
line = flat('lash', (.012, .006, .004), .3)
for sg in (-1, 1):                                                                         # shut eyes: a soft lid that swells out of the paint, a dark curved edge below
    c, n_, u_ = PIP.fr(2.35); A, E = PY + sg * .47, .03; D = math.cos(E) * (math.cos(A) * n_ + math.sin(A) * PIP.b) + math.sin(E) * u_; T_ = -math.sin(A) * n_ + math.cos(A) * PIP.b; U_ = np.cross(D, T_); U_ = U_ if U_ @ u_ > 0 else -U_; SZ_ = (.150, .058, .140)
    to = lambda e: c + D * .384 + e[:, :1] * T_ * SZ_[0] + e[:, 1:2] * D * SZ_[1] + e[:, 2:] * U_ * SZ_[2]; e = ell(48, 32, 1.); o = mesh('piplid', to(e), grid(48, 32), MP); vattr(o, 'loc', np.c_[.25 * e[:, 0] - .2, e[:, 1] * .1 - .3, 2.33 + .15 * e[:, 2]])
    t = np.linspace(.10, math.pi - .10, 41); q = math.radians(-26); P = np.c_[np.cos(t), np.sin(t) * math.cos(q), np.sin(t) * math.sin(q)] * 1.03; tube('shut', to(P), .0185 * np.sqrt(np.clip(1.06 - np.linspace(-1, 1, 41) ** 4, .06, 1)), line)
# grey fluff that stuck to her chip on the way
cu = bpy.data.curves.new('fluff', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = .0017; cu.bevel_resolution = 0; FC = PIP.head(1.75, 1.02, .455)
for i in range(620):
    p0 = rng.normal(0, 1, 3); p0 = p0 / np.linalg.norm(p0) * rng.uniform(.0, .085) * np.array((1.25, 1.1, .72)); dr = rng.normal(0, 1, 3); dr /= np.linalg.norm(dr); cv = rng.normal(0, 1, 3) * .5; sp = cu.splines.new('POLY'); sp.points.add(7); ln_ = rng.uniform(.05, .13)
    for j, t in enumerate(np.linspace(-.5, .5, 8)): sp.points[j].co = (*(FC + p0 + dr * ln_ * t + cv * ln_ * (t * t - .08) * 1.6), 1); sp.points[j].radius = rng.uniform(.6, 1.2)
fm = M('fluff'); fm.pr(Base_Color=(.42, .40, .38, 1), Roughness=.9, Subsurface_Weight=.0, Sheen_Weight=.4); cu.materials.append(fm.m); COL.objects.link(bpy.data.objects.new('fluff', cu))

# ---------------------------------------------------------------- the hall
WY, WZ, WR, HW, TOP = 34., 8.2, 6.6, 9.6, 21.                                               # window wall, window centre and radius, half width of the hall, height
night, neon = True, False
floor = wood('floor', 'wood_floor_worn', 7.8, (1., .86, .70) if not neon else (.35, .30, .55), (1.15 if not night else .95) if not neon else .5, .30, .7, 1., 'YX', .15 if not neon else .09)
wall = wood('wall', 'dark_wooden_planks', 9., (1., .80, .62) if not neon else (.35, .30, .60), .9 if not neon else .35, .75, 1., 0., 'YZ'); wend = wood('wend', 'dark_wooden_planks', 9., (1., .80, .62) if not neon else (.35, .30, .60), .9 if not neon else .35, .75, 1., 0., 'XZ'); beam = wood('beam', 'dark_wooden_planks', 5., (.75, .55, .40) if not neon else (.2, .2, .35), .7 if not neon else .3, .8, 1., 0., 'YZ')
mesh('lane', [(-5, -14, 0), (5, -14, 0), (5, WY, 0), (-5, WY, 0)], [(0, 1, 2, 3)], floor, False)
for sx in (-1, 1):
    q = np.linspace(0, math.pi, 17); V = [(sx * (5.75 + .75 * math.cos(t)), y, -.02 - .75 * math.sin(t)) for y in (-14, WY) for t in q]; mesh('gutter', V, grid(17, 2, False), flat('gut', (.05, .045, .04), .35))
    box('side', (sx * 8.2, 10, -.02), (3.4, 48, .5), wall); box('wall', (sx * (HW + .2), 10, TOP / 2), (.4, 48, TOP), wall)
    for y in range(-4, int(WY), 7): box('post', (sx * (HW - .35), y, TOP / 2 - 2), (.7, .9, TOP), beam)
n = 96; q = np.linspace(0, 2 * math.pi, n, endpoint=False); inn = np.c_[WR * np.cos(q), np.full(n, WY), WZ + WR * np.sin(q)]; k = np.maximum(np.abs(np.cos(q)) / HW, np.where(np.sin(q) > 0, np.sin(q) / (TOP + 6 - WZ), -np.sin(q) / WZ)); outr = np.c_[np.cos(q) / k, np.full(n, WY), WZ + np.sin(q) / k]; back = inn + (0, .8, 0)
mesh('endwall', np.r_[inn, outr], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], wend, False); mesh('reveal', np.r_[inn, back], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], beam)
for y in range(-4, int(WY) + 1, 7):                                                         # roof frames
    box('tie', (0, y, TOP - 5.6), (2 * HW, .7, .8), beam)
    for sx in (-1, 1): L = math.hypot(HW, 6.); box('raft', (sx * HW / 2, y, TOP - 2.4), (L + .6, .7, .8), beam, Matrix.Rotation(sx * math.atan2(6., HW), 3, 'Y'))
for sx in (-1, 1): mesh('roof', [(sx * (HW + .4), -14, TOP - 5.2), (0, -14, TOP + 1.), (0, WY, TOP + 1.), (sx * (HW + .4), WY, TOP - 5.2)], [(0, 1, 2, 3)], wall, False)
if not neon:
    tube('frame', ring_pts((0, WY - .1, WZ), WR), .42, beam, True, 12)
    for r in (WR * .40,): tube('inner', ring_pts((0, WY, WZ), r), .13, beam, True)
    for t in range(8):
        c = math.cos(t * math.pi / 4 + math.pi / 8); s_ = math.sin(t * math.pi / 4 + math.pi / 8); tube('bar', [(c * r, WY, WZ + s_ * r) for r in (WR * .40, WR)], .13, beam)
inlay = flat('inlay', (.02, .008, .004), .25)
for i in range(-3, 4): x = i * 1.25; y = 11 - abs(i) * 1.1; mesh('arrow', [(x - .17, y, .004), (x + .17, y, .004), (x, y + 1.15, .004)], [(0, 1, 2)], inlay, False)
# ball rack with old balls on the left, a bench on the right: only soft shapes far behind
if not neon:
    box('rack', (-7.9, 22, 1.3), (1.6, 9, .3), beam); box('rack2', (-7.9, 22, 3.6), (1.6, 9, .3), beam)
    for i, c in enumerate(((.25, .02, .02), (.02, .10, .06), (.30, .13, .02), (.03, .03, .05), (.10, .02, .10), (.02, .08, .20), (.28, .20, .10), (.04, .04, .04))):
        e = ell(32, 20, .85) + np.array((-7.7, 18.9 + (i % 4) * 2.05, 2.3 if i < 4 else 4.6)); mm = M('oldball'); mm.pr(Base_Color=(*c, 1), Roughness=.3, Coat_Weight=.6, Coat_Roughness=.12); mesh('oldball', e, grid(32, 20), mm.m)
# ---------------------------------------------------------------- light
def lamp(kind, name, loc, aim, col, en, **p):
    l = bpy.data.lights.new(name, kind); l.color = col; l.energy = en
    for x, y in p.items(): setattr(l, x, y)
    o = bpy.data.objects.new(name, l); o.location = loc; o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); COL.objects.link(o); o.visible_glossy = name not in ('fill', 'cool'); o.visible_camera = False; return o
def sky(stops, st, disc=None, size=60):
    m = M('sky'); g = m.n('ShaderNodeNewGeometry'); s = m.n('ShaderNodeSeparateXYZ'); m.k(g.outputs['Position'], s.inputs[0]); h = m.math('MULTIPLY_ADD', s.outputs[2], 1 / 26., .06, True); col = m.ramp(h, stops)
    if disc:
        c, r, dc, ds, halo = disc; v = m.n('ShaderNodeVectorMath', operation='DISTANCE'); m.k(g.outputs['Position'], v.inputs[0]); v.inputs[1].default_value = c; d = v.outputs['Value']; col = m.mix(m.ramp(m.math('DIVIDE', d, r * 6), [(.166, halo), (.45, halo * .35), (1., 0.)]), col, dc, 'ADD')
        inside = m.ramp(m.math('DIVIDE', d, r), [(.97, 1.), (1., 0.)]); tone = m.ramp(m.noise(.55, 5, .6, g.outputs['Position']).outputs[0], [(.4, .55), (.6, 1.)]) if LOOK == 'C' else None; dcol = m.mix(1., dc, tone, 'MULTIPLY') if tone else dc; col = m.mix(inside, col, dcol if not isinstance(dcol, tuple) else dcol)
        st = m.math('ADD', st, m.math('MULTIPLY', inside, ds))
    st_ = m.n('ShaderNodeVectorMath', operation='MULTIPLY'); m.k(g.outputs['Position'], st_.inputs[0]); st_.inputs[1].default_value = (.35, 1, 1.5); col = m.mix(m.ramp(m.noise(.30, 6, .6, st_.outputs[0], .4).outputs[0], [(.46, 0.), (.64, .75)]), col, m.mix(1., col, (.62, .34, .40), 'MULTIPLY'))
    e = m.n('ShaderNodeEmission'); m.k(col, e.inputs[0]); (setattr(e.inputs[1], 'default_value', st) if isinstance(st, (int, float)) else m.k(st, e.inputs[1])); m.k(e.outputs[0], m.out.inputs[0]); y = WY + 14; return mesh('sky', [(-size, y, -8), (size, y, -8), (size, y, 50), (-size, y, 50)], [(0, 1, 2, 3)], m.m, False)
def haze(dens, g, col=(1, 1, 1)):
    m = M('haze'); v = m.n('ShaderNodeVolumeScatter'); v.inputs['Color'].default_value = (*col, 1); v.inputs['Density'].default_value = dens; v.inputs['Anisotropy'].default_value = g; m.k(v.outputs[0], m.out.inputs[1]); o = box('haze', (0, 10, TOP / 2 - 1), (2 * HW + 1, 50, TOP + 4), m.m); o.modifiers.clear()
def specks(name, P, r, mat):
    t = (1 + 5 ** .5) / 2; I = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]) / 1.9; F = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])
    P = np.asarray(P); V = (P[:, None] + I[None] * np.broadcast_to(r, len(P))[:, None, None]).reshape(-1, 3); return mesh(name, V, (F[None] + 12 * np.arange(len(P))[:, None, None]).reshape(-1, 3), mat)
def motes(n, mat, r=(.004, .013)): P = np.c_[rng.uniform(-3.4, 3.4, n), rng.uniform(-5.5, 9, n), rng.uniform(.1, 6.5, n)]; keep = (np.linalg.norm(P - BO, axis=1) > 1.1); return specks('motes', P[keep], rng.uniform(*r, keep.sum()), mat)
MID = np.array((BO[0] + .95, 0, 0.))
def dustring(n, mat, R=2.15): q = rng.uniform(0, 2 * math.pi, n); r = R + rng.normal(0, .07, n) + rng.exponential(.10, n) * rng.choice((-1, 1), n); z = rng.exponential(.075, n) * (1 + .8 * np.sin(q * 5 + 1) ** 2) + .006; return specks('dustring', np.c_[MID[0] + r * np.cos(q), MID[1] + r * np.sin(q), z], rng.uniform(.0025, .007, n), mat)
W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True; BG = next(x for x in W.node_tree.nodes if x.type == 'BACKGROUND')
def catch(r, col, st, loc=(-3.3, -2.4, 8.2)):                                               # window of the other wall, seen only as the light in the eyes and on the polish
    m = emis('catch', col, st); f = Vector(BO) - Vector(loc); f.normalize(); X = np.array(Vector((0, 0, 1)).cross(f).normalized()); Y = np.cross(np.array(f), X)
    for i in range(4):
        t0 = i * math.pi / 2 + .06; q = np.linspace(t0, t0 + math.pi / 2 - .12, 14); cx, cy = (.08 * r * (1 if i in (0, 3) else -1), .08 * r * (1 if i < 2 else -1)); u = np.r_[cx, r * np.cos(q)]; w = np.r_[cy, r * np.sin(q)]
        o = mesh('catch', np.array(loc) + u[:, None] * X + w[:, None] * Y, [tuple(range(15))], m, False); o.visible_camera = o.visible_volume_scatter = o.visible_diffuse = False
# ---------------------------------------------------------------- night light: the moon behind them, soft cool light from the front, one small warm light far right
def moon(c, r, st):
    e = ell(160, 120, 1.); m = M('moon'); im = bpy.data.images.load(os.path.join(HERE, 'tex', MOONMAP)); t = m.n('ShaderNodeTexImage', image=im); m.k(m.at('uvm').outputs['Vector'], t.inputs[0]); g = m.n('ShaderNodeGamma'); m.k(t.outputs[0], g.inputs[0]); g.inputs[1].default_value = 1.25; col = m.mix(1., g.outputs[0], (.93, .97, 1.), 'MULTIPLY'); em = m.n('ShaderNodeEmission'); m.k(col, em.inputs[0]); em.inputs[1].default_value = st; m.k(em.outputs[0], m.out.inputs[0])
    e = e[:, [1, 2, 0]]; lon = np.arctan2(e[:, 0], -e[:, 1]); lat = np.arcsin(np.clip(e[:, 2], -1, 1)); o = mesh('moon', e * r + np.array(c), grid(160, 120), m.m); vattr(o, 'uvm', np.c_[.5 + lon / 2 / math.pi, .5 + lat / math.pi, 0 * lon]); return o
MOONMAP = 'moon_2k.jpg' if os.path.exists(os.path.join(HERE, 'tex', 'moon_2k.jpg')) else 'moon_1k.jpg'
MC, MR = (-1.5, WY + 12., 11.0), 6.0
sky([(0., (.030, .085, .20)), (.25, (.016, .055, .17)), (.6, (.006, .022, .095)), (1., (.002, .008, .045))], 1.0, ((MC[0], WY + 14., MC[2]), 6.2, (.30, .50, .85), 0., .55)); MOON = moon(MC, MR, 5.)
STARS = rng.uniform((-16, 0, -2), (16, 0, 26), (260, 3)); STARS[:, 1] = WY + 13.6; specks('stars', STARS, rng.uniform(.012, .045, 260), emis('star', (.75, .87, 1.), 14.))
BG.inputs[0].default_value = (.06, .16, .42, 1); BG.inputs[1].default_value = .045
SUN = lamp('SUN', 'moonl', (-.5, WY + 14, 11.5), (-.1, 0, .9), (.55, .76, 1.), 4.2, angle=math.radians(1.4)); KEY = lamp('AREA', 'fill', (-4.2, -6.2, 5.2), (-.3, 0, 1.1), (.50, .72, 1.), 230., shape='DISK', size=5.5); SIDE = lamp('AREA', 'cool', (5.2, -2.2, 3.6), (.5, 0, 1.4), (.22, .62, 1.), 90., shape='DISK', size=3.)
catch(1.9, (.62, .82, 1.), 7.); haze(.0042, .55, (.80, .90, 1.)); lamp('AREA', 'roof', (0, WY - 6, 5), (0, 8, TOP), (.16, .42, 1.), 700., size=6.); lamp('AREA', 'hallL', (3, 14, 9), (-HW, 22, 4), (.16, .42, 1.), 380., size=5.); lamp('AREA', 'hallR', (-3, 14, 9), (HW, 22, 5), (.16, .42, 1.), 260., size=5.)
# ball return: a low wooden hood with a warm opening
RX, RY = 4.15, 9.5; hood = box('hood', (RX, RY + 1.6, .95), (2.7, 3.2, 1.9), beam); hood.modifiers[0].width = .35; hood.modifiers[0].segments = 6
q = np.linspace(0, math.pi, 25); A_ = np.r_[[(RX - .82, RY - .02, .02)], np.c_[RX - .82 * np.cos(q), np.full(25, RY - .02), .55 + .82 * np.sin(q)], [(RX + .82, RY - .02, .02)]]; WARMM = emis('warm', (1., .36, .07), 5.); mesh('mouth', A_, [tuple(range(27))], WARMM, False); tube('mouthrim', A_, .07, flat('brass', (.55, .34, .10), .28, 1.)); WARM = lamp('AREA', 'warm', (RX, RY - .3, .7), (RX - 1.6, RY - 5, .1), (1., .40, .10), 150., shape='DISK', size=1.3)
def cloud(n, box_, r, mat, nm): P = rng.uniform(*np.array(box_).T, (n, 3)); keep = np.linalg.norm(P - BO, axis=1) > 1.15; return specks(nm, P[keep], rng.uniform(*r, keep.sum()), mat)
cloud(520, ((-3.6, 3.6), (-3.5, 10), (.1, 6.8)), (.003, .011), emis('mote', (.62, .84, 1.), 3.2), 'motes'); cloud(26, ((-1.0, 1.0), (-5.6, -3.6), (.3, 2.6)), (.003, .006), emis('near', (.62, .84, 1.), 2.6), 'near')

# ---------------------------------------------------------------- camera, render
CP, CT = Vector((-.06, -7.0, .82)), Vector((-.06, 0, 1.84)); cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); COL.objects.link(cam); S.camera = cam; cam.location = CP; cam.rotation_euler = (CT - CP).to_track_quat('-Z', 'Y').to_euler()
C = cam.data; C.sensor_fit = 'VERTICAL'; C.sensor_height = 36; C.lens = 36.; C.clip_end = 300; C.dof.use_dof = True; C.dof.focus_distance = 7.0 - .85; C.dof.aperture_fstop = .30; C.dof.aperture_blades = 0
R = S.render; R.resolution_x, R.resolution_y, R.resolution_percentage = 1080, 1920, 100
if LIVE: bpy.context.window.scene = S
else:
    MODE = next((x for x in a if '=' not in x), 'test'); H = int(kv.get('height', 960 if MODE == 'test' else 1920)); R.engine = 'CYCLES'; R.resolution_x, R.resolution_y = round(H * 9 / 16 / 2) * 2, H; c = S.cycles; c.device = 'CPU'; c.samples = int(kv.get('spp', 96)); c.use_adaptive_sampling = True; c.adaptive_threshold = .012; c.use_denoising = True; c.max_bounces = 8; c.diffuse_bounces = 3; c.glossy_bounces = 5; c.transmission_bounces = 4; c.volume_bounces = 0; c.sample_clamp_indirect = 6.; c.caustics_reflective = c.caustics_refractive = False; c.blur_glossy = .4
    V_ = S.view_settings; V_.view_transform = 'AgX'; V_.look = next((i.identifier for i in V_.bl_rna.properties['look'].enum_items if i.identifier.endswith('Medium High Contrast')), 'None'); R.image_settings.file_format = 'PNG'; R.image_settings.color_depth = '8' if MODE == 'test' else '16'
    T = bpy.data.node_groups.new('post', 'CompositorNodeTree'); T.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor'); S.compositing_node_group = T; R.use_compositing = True; rl = T.nodes.new('CompositorNodeRLayers'); go = T.nodes.new('NodeGroupOutput'); gl = T.nodes.new('CompositorNodeGlare'); I = {i.name: i for i in gl.inputs}
    for x, y in (('Type', 'Bloom'), ('Quality', 'High'), ('Threshold', 1.0), ('Smoothness', .5), ('Strength', .35), ('Size', .6), ('Saturation', 1.), ('Maximum', 12.)): I[x].default_value = y
    T.links.new(rl.outputs['Image'], I['Image']); T.links.new(gl.outputs['Image'], go.inputs[0])
    VAR = json.load(open(os.path.join(HERE, 'var.json'))); BASE = dict(expo=.3, sun=4.2, key=230., side=90., warm=150., moon=5., look='')
    import time
    for f in [int(x) for x in os.environ['FRAMES'].split(',')]:
        v = {**BASE, **VAR[f if MODE == 'test' else 0]}; V_.exposure = v['expo']; SUN.data.energy = v['sun']; KEY.data.energy = v['key']; SIDE.data.energy = v['side']; WARM.data.energy = v['warm']; next(n for n in MOON.data.materials[0].node_tree.nodes if n.type == 'EMISSION').inputs[1].default_value = v['moon']
        c.seed = f; R.filepath = os.path.join(os.environ['OUT'], '%04d.png' % f); t = time.time(); bpy.ops.render.render(write_still=True); print('frame', f, '%.0f s' % (time.time() - t), flush=True)
