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
        Z = np.load(DIR + '/crew.npz'); g = lambda k: Z['%d_%s' % (w, k)]; s.mo = mo; s.V, s.o, s.w, s.J = g('V').astype('f'), g('o').astype(int), g('w').astype('f'), g('J').astype('f'); s.way = way; s.order = [k for k in mo.K if k == 'hips'] ; done = set(s.order)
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
    mo = Mocap(); D = (-4.4, .0); out = lambda x, y: (D[0] - 1.35, D[1] + (D[1] - y) * .10); L = []
    # they run: every man is through the door before it slams at 5.33
    runs = [(0, 'm_run_fast_01', 3.36, -1.3, -3.7, 3), (3, 'f_run_fast_01', 3.50, -.45, -3.2, 9), (2, 'm_run_fast_02', 3.90, -1.9, -4.2, 5), (1, 'm_run_funny_02', 4.18, -2.05, -1.95, 2)]
    way = {}
    for w, c, t0, x, y, fr in runs: a = leg(t0, x, y, D[0] + .05, D[1], c, mo, fr); b = leg(a[1], D[0] + .05, D[1], *out(x, y), c, mo, fr + (a[1] - t0) * 30); way[w] = [a, b]
    # they come back: one to the boxes behind him, three down the aisle
    a = leg(23.9, -5.4, .0, -3.9, -.05, 'm_walk_fast_01', mo); b = leg(a[1], -3.9, -.05, -1.98, .02, 'm_walk_fast_01', mo, (a[1] - 23.9) * 30); way[0] += [a, b, (b[1], 99, -1.98, .02, head(-1.98, .02, -2.62, .42), 'm_work_mid', 40)]
    way[2] += [leg(24.15, .55, -11.4, .50, -3.4, 'm_walk_neutral_01', mo, 4)]
    a = leg(23.55, -1.75, -1.75, 1.35, -2.75, 'f_walk_neutral_01', mo, 11); way[3] += [a, leg(a[1], 1.35, -2.75, 1.75, -9.0, 'f_walk_neutral_01', mo, 11 + (a[1] - 23.55) * 30)]
    a = leg(23.45, 2.75, -1.55, -.74, -4.70, 'm_walk_cool_01', mo, 20); way[1] += [a, (a[1], 99, -.74, -4.70, -math.pi / 2, 'm_work_mid', 120)]
    WORLD[:] = [Man(w, mo, way[w]) for w in range(4)]; print('crew', [[(round(q[0], 2), round(q[1], 2)) for q in m.way] for m in WORLD]); return WORLD
def go(t):
    for m in WORLD: m.go(t)
