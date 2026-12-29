"""real folds: the suit starts in the rest pose, moves into the pose and hangs like cloth, held at belt, collar, cuffs and boots.
prep(X): fine mesh + pins. run(X, setter, n): plays n frames, setter(frame) poses the rig, keep(frame) -> store. Result: arrays of points (object space)."""
import bpy, math, time
import numpy as np
from mathutils import Vector
import body as BD


def ramp(d, a, b):
    """1 at d <= a, 0 at d >= b"""
    return np.clip((b - d) / (b - a), 0, 1)


def fine(o, level=2):
    """subdivision applied in the rest pose; keeps weights, uv, rest"""
    for m in o.modifiers:
        m.show_viewport = m.type == 'SUBSURF'
        if m.type == 'SUBSURF':
            m.levels = level
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); o.modifiers.remove(next(m for m in o.modifiers if m.type == 'SUBSURF')); o.data = me
    for m in o.modifiers:
        m.show_viewport = True
    return o


def prep(X, goal=.32, bend=3.5, tens=35., mass=.25, quality=7):
    o = fine(X['cloth']); me = o.data; n = len(me.vertices); co = np.zeros(n * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); x, y, z = co.T; J = X['J']; w = np.full(n, goal)
    for s in ('.L', '.R'):
        h, e, u = (np.array(J[k + s]) for k in ('hand', 'forearm', 'upperarm')); ax = (h - e) / np.linalg.norm(h - e); t = (co - e) @ ax; L = np.linalg.norm(h - e); near = np.linalg.norm(co - (e + np.outer(t, ax)), axis=1) < .12
        w = np.maximum(w, np.where(near & (t > .05), ramp(L - t, .055, .095), 0)); w = np.maximum(w, .75 * ramp(np.linalg.norm(co - (u + np.array((0, 0, .05))), axis=1), .05, .13))
        k = np.array(J['shin' + s]); w = np.maximum(w, .60 * ramp(np.linalg.norm(co - e, axis=1), .04, .11)); w = np.maximum(w, .50 * ramp(np.linalg.norm(co - k, axis=1), .05, .13)); w = np.maximum(w, .66 * ramp(np.linalg.norm(co - u, axis=1), .08, .15))
    w = np.maximum(w, ramp(np.abs(z - 1.005), .060, .095) * (np.abs(x) < .28)); w = np.maximum(w, ramp(1.50 - z, .0, .05) * (np.abs(x) < .16)); w = np.maximum(w, ramp(z, .105, .150))
    fr = (np.abs(x) < .10) & (z > 1.30) & (y < 0); w = np.where(fr, np.maximum(w, ramp(1.47 - z, .0, .12)), w)        # collar and shirt in front
    g = o.vertex_groups.new(name='pin')
    q = np.round(np.minimum(w, 1.), 2)
    for v in np.unique(q):
        g.add(np.nonzero(q == v)[0].tolist(), float(v), 'REPLACE')
    c = o.modifiers.new('cloth', 'CLOTH'); s = c.settings; s.quality = quality; s.mass = mass; s.air_damping = 1.2; s.tension_stiffness = s.compression_stiffness = tens; s.shear_stiffness = tens * .5; s.bending_stiffness = bend; s.tension_damping = s.compression_damping = 6.; s.shear_damping = 5.; s.bending_damping = .6
    s.vertex_group_mass = 'pin'; s.pin_stiffness = 1.; c.collision_settings.use_collision = False; c.collision_settings.use_self_collision = False
    print('cloth points', n, 'fixed', int((q > .99).sum()), flush=True); return o


def points(o):
    dg = bpy.context.evaluated_depsgraph_get(); ev = o.evaluated_get(dg); me = ev.data; a = np.zeros(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', a); return a.reshape(-1, 3)


def soften(o, R, base, it=3, keep=.55):
    """takes the small spikes out of the difference cloth - skin; big folds stay"""
    me = o.data; n = len(me.vertices); e = np.zeros(len(me.edges) * 2, 'i'); me.edges.foreach_get('vertices', e); a, b = e.reshape(-1, 2).T; cnt = np.bincount(a, minlength=n) + np.bincount(b, minlength=n); D = (R - base).astype('d')
    for _ in range(it):
        S_ = np.stack([np.bincount(a, D[b, i], n) + np.bincount(b, D[a, i], n) for i in range(3)], 1) / np.maximum(cnt, 1)[:, None]; far = np.linalg.norm(S_ - D, axis=1); k = np.clip(far / .0025, 0, 1)[:, None]; D = D + (S_ - D) * (.25 + (1 - keep + .25) * k) 
    return (base + D).astype('f')


def skin(o):
    m = o.modifiers['cloth']; m.show_viewport = False; bpy.context.view_layer.update(); R = points(o); m.show_viewport = True; return R


def run(X, setter, n, keep=None):
    S = bpy.context.scene; o = X['cloth']; S.frame_start, S.frame_end = 1, n; o.modifiers['cloth'].point_cache.frame_start = 1; o.modifiers['cloth'].point_cache.frame_end = n
    for f in range(1, n + 1):
        setter(f)
    out = {}; t0 = time.time()
    for f in range(1, n + 1):
        S.frame_set(f)
        if keep is None and f == n or keep is not None and keep(f):
            out[f] = points(o)
        if f % 15 == 0:
            print('cloth frame', f, round(time.time() - t0), 's', flush=True)
    return out


def freeze(X, P):
    """puts the simulated points into the suit, no modifiers left"""
    o = X['cloth']; o.modifiers.clear(); o.data.vertices.foreach_set('co', np.asarray(P, 'f').ravel()); o.data.update()


def slim(o, R, po, k=.80, bones=('shin.L',)):
    """less swollen trouser leg: pulls the cloth towards the bone; weight = skin weight of the bone, soft at both ends"""
    n = len(o.data.vertices); R = np.array(R, 'd')
    for b in bones:
        gi = o.vertex_groups[b].index; w = np.zeros(n)
        for v in o.data.vertices:
            for g in v.groups:
                if g.group == gi: w[v.index] = g.weight
        a = np.array(po.C[b]); e = np.array(po.C[b.replace('shin', 'foot')]); u = (e - a) / np.linalg.norm(e - a); t = (R - a) @ u; ax = a + np.outer(np.clip(t, 0, None), u)
        f = 1 - (1 - k) * w * ramp(-t, -.05, .02); R = ax + (R - ax) * f[:, None]
    return R.astype('f')


def export_mesh(o, f):
    """exact mesh of the fine suit: other machines join the triangles in another order"""
    me = o.data; g = lambda c, k, n, t: (lambda a: (c.foreach_get(k, a), a)[1])(np.zeros(n, t)); L, Pn = len(me.loops), len(me.polygons)
    np.savez_compressed(f, li=g(me.loops, 'vertex_index', L, 'i'), ps=g(me.polygons, 'loop_start', Pn, 'i'), pt=g(me.polygons, 'loop_total', Pn, 'i'), uv=g(me.uv_layers[0].data, 'uv', L * 2, 'f'), rest=g(me.attributes['rest'].data, 'vector', len(me.vertices) * 3, 'f'))


def exact(o, f):
    """puts the exported mesh into the suit object (same points as the simulation files)"""
    d = np.load(f); r = d['rest']; n = len(r) // 3; me = bpy.data.meshes.new('suit_exact'); me.vertices.add(n); me.vertices.foreach_set('co', r); me.loops.add(len(d['li'])); me.loops.foreach_set('vertex_index', d['li']); me.polygons.add(len(d['ps'])); me.polygons.foreach_set('loop_start', d['ps']); me.polygons.foreach_set('loop_total', d['pt'])
    uv = me.uv_layers.new(name='uv'); uv.data.foreach_set('uv', d['uv']); me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', r); me.update(calc_edges=True); me.shade_smooth(); me.materials.append(o.data.materials[0]); o.modifiers.clear(); o.vertex_groups.clear(); o.data = me; print('exact mesh', n, 'valid', not me.validate())
