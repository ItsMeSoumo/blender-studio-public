import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

def fix(man, cloths, keep=0.03, reach=0.09, top=1.4, hem=0.27):
    me = man.data
    KB = me.shape_keys.key_blocks[0].data if me.shape_keys else me.vertices
    n = len(me.vertices)
    co = np.zeros(n * 3)
    KB.foreach_get('co', co)
    co = co.reshape(-1, 3)
    no = np.zeros(n * 3)
    me.vertices.foreach_get('normal', no)
    no = no.reshape(-1, 3)
    hid = np.zeros(n, bool)
    neck = [g.index for g in man.vertex_groups if g.name.startswith(('head', 'finger', 'wrist', 'foot', 'toe'))]
    for o in cloths:
        m = o.data
        V = [v.co.copy() for v in m.vertices]
        bv = BVHTree.FromPolygons(V, [tuple(p.vertices) for p in m.polygons])
        low = min((v[2] for v in V)) + hem
        cnt = {}
        kv = KDTree(len(V))
        [kv.insert(v, i) for i, v in enumerate(V)]
        kv.balance()
        rep = [min((j for _, j, _ in kv.find_range(v, 0.004))) for v in V]
        for p in m.polygons:
            for a, b in p.edge_keys:
                e = tuple(sorted((rep[a], rep[b])))
                if e[0] != e[1]:
                    cnt[e] = cnt.get(e, 0) + 1
        ed = {i for e, c in cnt.items() if c == 1 for i in e}
        kd = KDTree(max(1, len(ed)))
        [kd.insert(V[i], i) for i in ed]
        kd.balance()
        for i in range(n):
            if hid[i] or co[i][2] > top or co[i][2] < low:
                continue
            p, q = (Vector(co[i]), Vector(no[i]))
            h = bv.ray_cast(p - q * 0.012, q, reach)
            if h[0] is None:
                h = bv.find_nearest(p, 0.045)
                if h[0] is None or abs(h[1].dot(q)) < 0.5:
                    continue
            if ed and kd.find(p)[2] < keep:
                continue
            hid[i] = True
    g = man.vertex_groups.get('UNDER') or man.vertex_groups.new(name='UNDER')
    g.remove(range(n))
    g.add([int(i) for i in np.where(hid)[0]], 1, 'REPLACE')
    md = man.modifiers.get('Under') or man.modifiers.new('Under', 'MASK')
    md.vertex_group = 'UNDER'
    md.invert_vertex_group = True
    md.show_viewport = md.show_render = True
    t = [x.type for x in man.modifiers if x.name != 'Under']
    at = t.index('SUBSURF') if 'SUBSURF' in t else len(t)
    man.modifiers.move(man.modifiers.find('Under'), at)
    return (int(hid.sum()), n)
