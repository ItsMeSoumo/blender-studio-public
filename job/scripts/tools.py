"""Modelling helpers, copied from robot_short/robot/scripts/robot.py (first robot helper)."""
import random
from rb import *
import mats as M
from mathutils.bvhtree import BVHTree
rad = math.radians


def dense(prof, step=.006):
    out = [prof[0]]
    for a, b in zip(prof, prof[1:]):
        a, b = Vector(a), Vector(b)
        n = max(1, int(math.ceil((b - a).length / step)))
        out += [tuple(a.lerp(b, k / n)) for k in range(1, n + 1)]
    return out


def turn(name, prof, mat, r=.002, seg=64, axis='Z', step=.006, n=4, **kw):
    return lathe(name, dense(fillet(prof, r, n) if r else prof, step), mat, seg=seg, axis=axis, **kw)


def grid_box(name, size, mat, r=.003, step=.009, seg=3, **kw):
    bm = box_bm(size, r, seg)
    for ax in range(3):
        h = size[ax] / 2 - r
        cuts = [-h + .0025, h - .0025]
        n = int((2 * h) / step)
        cuts += [-h + 2 * h * k / n for k in range(1, n)] if n > 1 else []
        for c in cuts:
            if abs(c) >= h:
                continue
            no = [0, 0, 0]; no[ax] = 1
            co = [0, 0, 0]; co[ax] = c
            bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=co, plane_no=no, dist=1e-6)
    return obj(name, bm, mat, **kw)


def screw(name, mat, loc, normal, r=.0042):
    """cross-head screw with a small washer"""
    o = turn(name, [(0, -.001), (r * 1.25, -.001), (r * 1.25, .0006), (r, .0008), (r * .95, .0018), (r * .5, .0025), (0, .0026)], mat, r=.0004, seg=20, step=.01, n=2)
    c = box('c', (r * 1.3, r * .26, .0024), None, r=0, loc=(0, 0, .0027)); d = box('d', (r * .26, r * 1.3, .0024), None, r=0, loc=(0, 0, .0027))
    c = join('c', [c, d])
    cut(o, c)
    o.data.materials.clear(); o.data.materials.append(mat)
    q = Vector(normal).to_track_quat('Z', 'Y') @ Matrix.Rotation(hash(tuple(round(v, 3) for v in loc)) % 7, 3, 'Z').to_quaternion()
    o.matrix_world = Matrix.Translation(loc) @ q.to_matrix().to_4x4()
    return o


def sweep(name, path, w, t, mat, closed=False, **kw):
    """flat strap along points in the XZ plane, width w along Y, thickness t"""
    prof = fillet([(-w / 2, 0), (-w / 2, t / 2), (w / 2, t / 2), (w / 2, -t / 2), (-w / 2, -t / 2), (-w / 2, 0)], t * .3, 2)[:-1]
    rings = []
    for i, p in enumerate(path):
        a, b = Vector(path[max(0, i - 1)]), Vector(path[min(len(path) - 1, i + 1)])
        tan = (b - a).normalized()
        nor = Vector((0, 1, 0)).cross(tan)
        rings.append([Vector(p) + Vector((0, 1, 0)) * u + nor * v for u, v in prof])
    return obj(name, loft_bm(rings), mat, **kw)


def attributes(objs, rays=20, reach=.05):
    """writes rest, up, edge, ao into the joined meshes (world = rest pose)"""
    V, F, off = [], [], 0
    for o in objs:
        if o.get('nocast'):
            continue
        n = len(o.data.vertices); a = np.empty(n * 3, 'f'); o.data.vertices.foreach_get('co', a)
        V += [tuple(q) for q in a.reshape(-1, 3)]; F += [tuple(i + off for i in p.vertices) for p in o.data.polygons]; off += n
    bvh = BVHTree.FromPolygons(V, F); rng = np.random.default_rng(3)
    u1, u2 = rng.random((97, rays)), rng.random((97, rays)); rr = np.sqrt(u1); L = np.stack([rr * np.cos(2 * pi * u2), rr * np.sin(2 * pi * u2), np.sqrt(1 - u1)], -1)
    tot = 0
    for o in objs:
        me = o.data; n = len(me.vertices); co = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3).astype('d')
        no = np.empty(n * 3, 'f'); me.vertices.foreach_get('normal', no); no = no.reshape(-1, 3).astype('d')
        ed = np.empty(len(me.edges) * 2, 'i'); me.edges.foreach_get('vertices', ed); ed = ed.reshape(-1, 2); a, b = ed[:, 0], ed[:, 1]
        d = co[a] - co[b]; l2 = np.maximum((d * d).sum(1), 1e-10); k = np.zeros(n); cnt = np.zeros(n) + 1e-9
        np.add.at(k, a, (no[a] * d).sum(1) / l2); np.add.at(k, b, -(no[b] * d).sum(1) / l2); np.add.at(cnt, a, 1); np.add.at(cnt, b, 1); k /= cnt
        e = np.clip((k - 25) / 110, 0, 1); fall = np.exp(-np.sqrt(l2) / .0032)
        for _ in range(3):
            e2 = e.copy(); np.maximum.at(e2, a, e[b] * fall); np.maximum.at(e2, b, e[a] * fall); e = e2
        ao = np.ones(n)
        if not o.get('nocast'):
            t = np.where(np.abs(no[:, 2:3]) < .9, np.array([[0, 0, 1.]]), np.array([[1., 0, 0]])); t = np.cross(t, no); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9); bt = np.cross(no, t)
            S = L[np.arange(n) % 97]; D = S[..., 0:1] * t[:, None] + S[..., 1:2] * bt[:, None] + S[..., 2:3] * no[:, None]; O = co + no * .0006
            for i in range(n):
                q = 0.; p0 = O[i].tolist()
                for dv in D[i].tolist():
                    h = bvh.ray_cast(p0, dv, reach)[3]
                    if h is not None:
                        q += 1 - .5 * h / reach
                ao[i] = 1 - q / rays
            for _ in range(2):
                s = ao.copy(); c = np.ones(n); np.add.at(s, a, ao[b]); np.add.at(s, b, ao[a]); np.add.at(c, a, 1); np.add.at(c, b, 1); ao = s / c
        for nme, val in (('up', no[:, 2]), ('edge', e), ('ao', ao)):
            me.attributes.new(nme, 'FLOAT', 'POINT').data.foreach_set('value', val.astype('f'))
        me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', co.astype('f').ravel()); tot += n
    print('vertices', tot, 'faces', len(F), flush=True)


