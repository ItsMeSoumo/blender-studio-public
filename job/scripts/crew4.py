"""The other workers: real models and real recorded motion (Rocketbox, MIT). Feet stay where they land, because the way a body travels is the way of the recording."""
import os, math
import numpy as np
import bpy
H = os.path.dirname(os.path.abspath(__file__)); DIR = next((p for p in (H + '/../src/rbx', H + '/../assets/rbx') if os.path.isdir(p)), ''); rad = math.radians
FEM = 3; WORLD = []
class Mocap:
    def __init__(s): s.Z = np.load(DIR + '/mocap.npz'); s.K = [str(k) for k in s.Z['names']]; s.C = {}; s.ix = {k: i for i, k in enumerate(s.K)}
    def clip(s, n):
        if n not in s.C: s.C[n] = (s.Z['R_' + n], s.Z['P_' + n])
        return s.C[n]
    def at(s, n, x, loop=True):
        """rotations and pelvis place at recording frame x (float)"""
        R, P = s.clip(n); N = len(R) - 1; k = math.floor(x / N) if loop else 0; y = x - k * N if loop else min(max(x, 0), N); i = min(int(y), N - 1); u = y - i; Q = R[i] * (1 - u) + R[i + 1] * u; a = Q[:, :, 0]; a = a / np.linalg.norm(a, axis=1, keepdims=True); b = Q[:, :, 1] - a * (Q[:, :, 1] * a).sum(1, keepdims=True); b /= np.linalg.norm(b, axis=1, keepdims=True); return np.stack((a, b, np.cross(a, b)), 2), P[i] * (1 - u) + P[i + 1] * u + (P[-1] - P[0]) * np.array((1, 1, 0)) * k
PAR = {'spine1': 'hips', 'spine2': 'spine1', 'chest': 'spine2', 'neck': 'chest', 'head': 'neck'}
for q in ('.L', '.R'):
    PAR.update({'clav' + q: 'chest', 'upperarm' + q: 'clav' + q, 'forearm' + q: 'upperarm' + q, 'hand' + q: 'forearm' + q, 'thigh' + q: 'hips', 'shin' + q: 'thigh' + q, 'foot' + q: 'shin' + q, 'toe' + q: 'foot' + q})
    for f in ('thumb', 'index', 'middle', 'ring', 'little'): PAR.update({f + '1' + q: 'hand' + q, f + '2' + q: f + '1' + q, f + '3' + q: f + '2' + q})
class Man:
    def __init__(s, w, mo, way):
        """way = [(second, x, y)] places on the way; clip and speed come with it"""
        Z = np.load(DIR + '/crew.npz'); g = lambda k: Z['%d_%s' % (w, k)]; s.mo = mo; s.w_ = w; s.V, s.o, s.w, s.J = g('V').astype('f'), g('o').astype(int), g('w').astype('f'), g('J').astype('f'); s.way = way; s.order = [k for k in mo.K if k == 'hips'] ; done = set(s.order)
        while len(done) < len(mo.K):
            for k in mo.K:
                if k not in done and PAR.get(k) in done: s.order.append(k); done.add(k)
        me = bpy.data.meshes.new('man%d' % w); li, ps, pt = g('li'), g('ps'), g('pt'); me.vertices.add(len(s.V)); me.vertices.foreach_set('co', s.V.ravel()); me.loops.add(len(li)); me.loops.foreach_set('vertex_index', li); me.polygons.add(len(ps)); me.polygons.foreach_set('loop_start', ps); me.polygons.foreach_set('loop_total', pt); uv = me.uv_layers.new(name='uv'); uv.data.foreach_set('uv', g('uv')); names = [str(x).split('.')[0] for x in g('m')]
        for n in names: me.materials.append(s.mat(n))
        me.polygons.foreach_set('material_index', g('mi')); me.update(calc_edges=True); me.shade_smooth(); s.me = me; s.ob = bpy.data.objects.new('man%d' % w, me); bpy.context.scene.collection.objects.link(s.ob); s.h0 = float(s.J[mo.ix['hips'], 2])
    @staticmethod
    def mat(n):
        m = bpy.data.materials.get('crew_' + n)
        if m: return m
        m = bpy.data.materials.new('crew_' + n); m.use_nodes = True; nt = m.node_tree; b = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED'); t = nt.nodes.new('ShaderNodeTexImage'); f = DIR + '/tex/' + n + '_color.jpg'
        if 'opacity' in n: b.inputs['Alpha'].default_value = 0.; m.diffuse_color = (0, 0, 0, 0); return m
        t.image = bpy.data.images.load(f, check_existing=True); nt.links.new(t.outputs[0], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .38 if 'helmet' in n else .72; m.diffuse_color = (.6, .5, .3, 1); return m
    def state(s, t):
        """place, heading, clip, frame, visible"""
        for i, (t0, t1, x, y, a, clip, x0) in enumerate(s.way):
            if t0 <= t < t1: return i, t - t0, s.way[i]
        return None
    def place(s, t):
        st = s.state(t)
        if not st: return None
        i, dt, (t0, t1, x, y, a, clip, x0) = st; Q, P = s.mo.at(clip, x0 + dt * 30); _, P0 = s.mo.at(clip, x0); d = P - P0; k = s.h0 / .8952; c, n = math.cos(a), math.sin(a); return Q, P, (x + k * (d[0] * c - d[1] * n), y + k * (d[0] * n + d[1] * c)), a
    def joint(s, t, n):
        Q, P, p, a = s.place(t); k = s.h0 / .8952; C = {'hips': np.array((0, 0, P[2] * k))}; i = s.mo.ix
        for m in s.order[1:]: C[m] = C[PAR[m]] + Q[i[PAR[m]]] @ (s.J[i[m]] - s.J[i[PAR[m]]])
        x, y, z = C[n]; c, q = math.cos(a), math.sin(a); return np.array((p[0] + x * c - y * q, p[1] + x * q + y * c, z))
    def go(s, t):
        r = s.place(t); on = r is not None
        if s.ob.hide_render == on: s.ob.hide_render = s.ob.hide_viewport = not on
        if not on: return
        Q, P, p, a = r; C = np.zeros((len(s.mo.K), 3)); k = s.h0 / .8952; C[s.mo.ix['hips']] = (0, 0, P[2] * k)
        for n in s.order[1:]: i, j = s.mo.ix[n], s.mo.ix[PAR[n]]; C[i] = C[j] + Q[j] @ (s.J[i] - s.J[j])
        X = np.zeros_like(s.V)
        for b in range(4): o = s.o[:, b]; X += s.w[:, b:b + 1] * (np.einsum('nij,nj->ni', Q[o], s.V - s.J[o]) + C[o])
        lo = float(X[:, 2].min()); X[:, 2] -= min(lo, 0); s.me.vertices.foreach_set('co', X.astype('f').ravel()); s.me.update(); s.ob.location = (*p, 0); s.ob.rotation_euler[2] = a
def head(x0, y0, x1, y1): return math.atan2(x1 - x0, -(y1 - y0))              # the models look to -y
def leg(t0, x0, y0, x1, y1, clip, mo, fr=0., more=0.):
    """straight way at the speed of the recording -> (from, to, x, y, heading, clip, first frame)"""
    R, P = mo.clip(clip); v = float(np.linalg.norm((P[-1] - P[0])[:2])) / (len(R) - 1) * 30; return (t0, t0 + math.hypot(x1 - x0, y1 - y0) / v + more, x0, y0, head(x0, y0, x1, y1), clip, fr)
def build():
    mo = Mocap(); D = (-4.4, .0); OUT_ = {0: (-13, -2.6), 3: (-13, -.7), 2: (-13, 1.0), 1: (-9.5, -.5)}; L = []
    # they run: every man is through the door before it slams at 5.33
    runs = [(0, 'm_run_fast_01', 3.36, -1.3, -3.7, 3), (3, 'f_run_fast_01', 3.50, -.45, -3.2, 9), (2, 'm_run_fast_02', 3.90, -1.9, -4.2, 5), (1, 'm_run_funny_02', 4.18, -2.05, -1.95, 2)]
    way = {}
    for w, c, t0, x, y, fr in runs: a = leg(t0, x, y, D[0] + .05, D[1] + .10 * (w == 2), c, mo, fr); b = leg(a[1], D[0] + .05, D[1] + .10 * (w == 2), *OUT_[w], c, mo, fr + (a[1] - t0) * 30); way[w] = [a, b]
    # they come back: one to the boxes behind him, three down the aisle
    t0 = 23.94 - (leg(0, -9.0, -.9, -4.35, -.05, 'm_walk_fast_01', mo)[1]); a = leg(t0, -9.0, -.9, -4.35, -.05, 'm_walk_fast_01', mo); b = leg(a[1], -4.35, -.05, -1.93, -.08, 'm_walk_fast_01', mo, (a[1] - t0) * 30); way[0] += [a, b, (b[1], 99, -1.93, -.08, head(-1.93, -.08, -2.57, .32), 'm_work_mid', 40)]
    way[2] += [leg(24.15, -.30, -11.4, -.42, -5.6, 'm_walk_neutral_01', mo, 4)]
    t0 = 25.05 - leg(0, -9.0, .5, -4.35, .05, 'f_walk_neutral_01', mo)[1]; a = leg(t0, -9.0, .5, -4.35, .05, 'f_walk_neutral_01', mo, 11); b = leg(a[1], -4.35, .05, -2.15, -2.75, 'f_walk_neutral_01', mo, 11 + (a[1] - t0) * 30); way[3] += [a, b, leg(b[1], -2.15, -2.75, -.62, -9.0, 'f_walk_neutral_01', mo, 11 + (b[1] - t0) * 30)]
    a = leg(20.60, 3.55, -.75, -.74, -4.40, 'm_walk_cool_01', mo, 20); way[1] += [a, (a[1], 99, -.74, -4.40, -math.pi / 2, 'm_work_mid', 120)]
    WORLD[:] = [Man(w, mo, way[w]) for w in range(4)]; print('crew', [[(round(q[0], 2), round(q[1], 2)) for q in m.way] for m in WORLD]); return WORLD
def go(t):
    for m in WORLD: m.go(t)
def papers(n, seed=5):
    """the woman in the yellow vest runs with a pile of papers and loses them: every sheet leaves her hands, flutters down and stays on the floor"""
    w = next(m for m in WORLD if m.w_ == FEM); rng = np.random.default_rng(seed); T = []; H_ = lambda t: (w.joint(t, 'hand.L') + w.joint(t, 'hand.R')) / 2
    POS = {}
    def aside(p, t):
        """a sheet goes round a body, never through it"""
        k = round(t * 60)
        if k not in POS: POS[k] = [r[2][:2] for r in (m.place(t) for m in WORLD) if r]
        q = np.array(p, float); h = min(max((q[2] - .04) / .30, 0), 1) * (1 if q[2] < 1.9 else 0)
        for x, y in POS[k]:
            d = q[:2] - (x, y); l = float(np.hypot(*d)) + 1e-6; q[:2] += d / l * ((l ** 3 + .50 ** 3) ** (1 / 3) - l) * h
        return q
    for i in range(n):
        t1 = 3.98 + .028 * i; tr = []; p = v = None; ph = rng.random(3) * 6.28; sp = 7 + rng.random(3) * 5; a0 = rng.random() * 6.28; dn = False
        for k in range(int(36.0 * 60)):
            t = 3.0 + k / 60
            if t < t1:
                c = H_(max(t, w.way[0][0] + .001)) if t >= w.way[0][0] else np.array((0, 0, -5.)); tr.append((*aside(c + np.array((0, 0, .05 + .004 * i)), max(t, w.way[0][0] + .001)), .1, .1, w.way[0][4])); continue
            if p is None: p = np.array(tr[-1][:3]); u = (H_(t1) - H_(t1 - .05)) / .05; v = u * (.35 + .3 * rng.random()) + np.array((rng.normal(0, 1.0), rng.normal(0, 1.0), 2.3 + rng.random() * 1.5)); age = 0.
            if not dn:
                age += 1 / 60; lift = np.array((.9 * math.sin(age * 4.2 + ph[0]), .9 * math.cos(age * 3.7 + ph[1]), -.95 - .35 * math.sin(age * 8 + ph[2]))); v += (lift - v) * min(1, 2.6 / 60 * (1 + np.linalg.norm(v) * .35)); p = p + v / 60; f = min(1, age * 3); r = (f * (.75 * math.sin(age * sp[0] + ph[0])), f * (.7 * math.sin(age * sp[1] + ph[1])), a0 + age * 1.6)
                if p[0] < -4.2 and abs(p[1]) > .5: p[0] = -4.2; v[0] = abs(v[0]) * .2
                if p[2] < .014: p[2] = .012 + .0012 * i; dn = True; r = (0, 0, r[2])
            tr.append((*(aside(p, t) if 3.9 < t < 6.2 else p), *r))
        T.append(tr[:int(14 * 60)] + [tr[-1]])
    return T
