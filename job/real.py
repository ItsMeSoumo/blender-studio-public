import bpy, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__))

def img(n, data=True):
    i = bpy.data.images.get(n) or bpy.data.images.load(H + '/world/tex/' + n)
    if data:
        i.colorspace_settings.name = 'Non-Color'
    return i

def per_unit(o):
    m = o.data
    n = len(m.loops)
    uv = np.empty(n * 2, np.float32)
    m.uv_layers[0].data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    c = np.empty(len(m.vertices) * 3, np.float32)
    m.vertices.foreach_get('co', c)
    c = c.reshape(-1, 3)
    vi = np.empty(n, np.int32)
    m.loops.foreach_get('vertex_index', vi)
    d = np.linalg.norm(c[vi[:-1]] - c[vi[1:]], axis=1)
    q = uv[1:] - uv[:-1]
    r = np.abs(q)
    L = np.hypot(*r.T)
    ok = (L > 1e-06) & (L < 0.05) & (d > 0.0001)
    a = d / np.maximum(L, 1e-09)
    hu = ok & (r[:, 0] > 4 * r[:, 1])
    hv = ok & (r[:, 1] > 4 * r[:, 0])
    f = lambda k: float(np.median(a[k])) if k.sum() > 50 else float(np.median(a[ok]))
    return (f(hu), f(hv))

def cloth(o, name, tile, nrm, grey, height=None, st=1.0, g0=0.8):
    m = bpy.data.materials[name]
    t = m.node_tree
    N = t.nodes
    l = t.links.new
    b = next((n for n in N if n.type == 'BSDF_PRINCIPLED'))
    mu, mv = per_unit(o)
    uv = N.new('ShaderNodeUVMap')
    uv.uv_map = o.data.uv_layers[0].name
    mp = N.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (mu / tile, mv / tile, 1)
    l(uv.outputs[0], mp.inputs[0])

    def T(n):
        k = N.new('ShaderNodeTexImage')
        k.image = img(n)
        l(mp.outputs[0], k.inputs[0])
        return k.outputs[0]
    s = b.inputs['Base Color'].links[0].from_socket
    k = N.new('ShaderNodeMath')
    k.operation = 'MULTIPLY_ADD'
    l(T(grey), k.inputs[0])
    k.inputs[1].default_value = 2 * g0
    k.inputs[2].default_value = 1 - g0
    c = N.new('ShaderNodeCombineColor')
    [l(k.outputs[0], x) for x in c.inputs]
    x = N.new('ShaderNodeMix')
    x.data_type = 'RGBA'
    x.blend_type = 'MULTIPLY'
    I = [q for q in x.inputs if q.enabled]
    I[0].default_value = 1
    l(s, I[1])
    l(c.outputs[0], I[2])
    l(next((q for q in x.outputs if q.enabled)), b.inputs['Base Color'])
    nm = N.new('ShaderNodeNormalMap')
    nm.uv_map = o.data.uv_layers[0].name
    nm.inputs['Strength'].default_value = st
    l(T(nrm), nm.inputs['Color'])
    return (t, nm.outputs[0], T(height) if height else None, (mu, mv))

def shirt():
    t, n, h, q = cloth(bpy.data.objects['Shirt'], 'Polo_Pique', 0.126, 'pique_n.jpg', 'pique_g.jpg', 'pique_h.jpg', 1.25, 1.6)
    v = next((x for x in t.nodes if x.type == 'TEX_VORONOI'))
    for k in list(v.outputs['Distance'].links):
        s = k.to_socket
        t.links.remove(k)
        if s.node.type == 'VALTORGB':
            t.links.new(h, s)
        else:
            s.default_value = 0
    for x in t.nodes:
        if x.type == 'BUMP' and (not x.inputs['Normal'].is_linked):
            t.links.new(n, x.inputs['Normal'])
            break
    return q

def shorts():
    t, n, h, q = cloth(bpy.data.objects['Shorts'], 'Shorts_Khaki', 0.3, 'twill_n.jpg', 'twill_g.jpg', None, 2.2, 2.0)
    b = [x for x in t.nodes if x.type == 'BUMP']
    nm = next((x for x in t.nodes if x.type == 'NORMAL_MAP' and x.outputs[0] != n))
    a = t.nodes.new('ShaderNodeVectorMath')
    a.operation = 'ADD'
    z = t.nodes.new('ShaderNodeVectorMath')
    z.operation = 'NORMALIZE'
    t.links.new(nm.outputs[0], a.inputs[0])
    t.links.new(n, a.inputs[1])
    t.links.new(a.outputs[0], z.inputs[0])
    f = next((x for x in b if x.inputs['Normal'].is_linked and x.inputs['Normal'].links[0].from_node == nm))
    t.links.new(z.outputs[0], f.inputs['Normal'])
    f.inputs['Strength'].default_value = 0.15
    return q

def skin():
    t = bpy.data.materials['Skin_Limb'].node_tree
    l = t.links.new
    v = next((x for x in t.nodes if x.type == 'TEX_VORONOI'))
    p = v.inputs['Vector'].links[0].from_socket
    n = t.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = 170
    n.inputs['Detail'].default_value = 3
    l(p, n.inputs['Vector'])
    a = t.nodes.new('ShaderNodeVectorMath')
    a.operation = 'MULTIPLY_ADD'
    l(n.outputs['Color'], a.inputs[0])
    a.inputs[1].default_value = (0.0042,) * 3
    l(p, a.inputs[2])
    l(a.outputs[0], v.inputs['Vector'])
    v.inputs['Scale'].default_value = 820
    b = next((x for x in t.nodes if x.type == 'BUMP'))
    b.inputs['Distance'].default_value = 0.0006
    at = bpy.data.objects['Man'].data.color_attributes.get('zone')
    if not at:
        return 'no zone'
    c = np.empty(len(at.data) * 4, np.float32)
    at.data.foreach_get('color', c)
    c = c.reshape(-1, 4)
    r = c[:, 0].copy()
    u = np.clip((r - 0.35) / 0.5, 0, 1)
    c[:, 0] = r * (1 - 0.55 * u * u * (3 - 2 * u))
    at.data.foreach_set('color', c.ravel())
    return 'red %.2f -> %.2f' % (r.max(), c[:, 0].max())

def beard():
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree
    from mathutils import Vector
    R = np.random.RandomState(3)
    o = bpy.data.objects['Man']
    me = o.data
    h = bpy.data.objects['Stubble'].data
    no = len(h.curves)
    m = len(h.points) // no
    q = np.empty(no * m * 3, np.float32)
    h.attributes['position'].data.foreach_get('vector', q)
    q = q.reshape(no, m, 3)
    root = q[:, 0].astype(float)
    c = np.empty(len(me.vertices) * 3, np.float32)
    (me.shape_keys.key_blocks[0].data if me.shape_keys else me.vertices).foreach_get('co', c)
    c = c.reshape(-1, 3).astype(float)
    me.calc_loop_triangles()
    k = len(me.loop_triangles)
    T = np.empty(k * 3, np.int32)
    me.loop_triangles.foreach_get('vertices', T)
    T = T.reshape(-1, 3)
    L = np.empty(k * 3, np.int32)
    me.loop_triangles.foreach_get('loops', L)
    L = L.reshape(-1, 3)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[h.surface_uv_map or 'HairUV'].data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    N = np.cross(c[T[:, 1]] - c[T[:, 0]], c[T[:, 2]] - c[T[:, 0]])
    ar = np.linalg.norm(N, axis=1)
    N /= np.maximum(ar, 1e-12)[:, None]
    bv = BVHTree.FromPolygons(c.tolist(), T.tolist())
    tri = np.array([bv.find_nearest(Vector(x))[2] for x in root.tolist()])
    nr = N[tri]

    def tree(P):
        t = KDTree(len(P))
        [t.insert(x, j) for j, x in enumerate(P.tolist())]
        t.balance()
        return t
    rad = 0.003
    t = tree(root)
    cnt = np.array([len(t.find_range(x, rad)) for x in root.tolist()])
    med = float(np.median(cnt))
    low = root[:, 2] < np.percentile(root[:, 2], 50)
    keep = np.minimum(1.0, 0.85 * med / cnt) * np.where(nr[:, 2] < -0.45, 0.45, 1.0)
    out = low & (R.rand(no) > keep)
    free = list(np.where(out)[0])
    R.shuffle(free)
    f = (np.abs(root[:, 0]) < 0.013) & (nr[:, 1] < -0.25) & (nr[:, 2] > -0.6)
    z = root[f, 2]
    H, E = np.histogram(z, bins=np.arange(z.min(), z.max() + 0.002, 0.002))
    g = 0.35 * H.max()
    lo = E[0]
    s = int(np.argmax(H > 0))
    a = next((j for j in range(s + 1, len(H) - 1) if H[j] < g and H[j + 1] <= H[j] * 1.3 + 2), s)
    b = next((j for j in range(a + 1, len(H)) if H[j] > g), a)
    hi = E[min(b + 1, len(E) - 1)]
    ce = c[T].mean(1)
    w = np.where((np.abs(ce[:, 0]) < 0.036) & (ce[:, 2] > lo - 0.002) & (ce[:, 2] < hi + 0.001) & (N[:, 1] < -0.15) & (N[:, 2] > -0.75) & (ce[:, 1] < np.percentile(root[:, 1], 35)), ar, 0.0)
    mv = 0
    if w.sum() > 0 and hi - lo < 0.045:
        t = tree(root[~out])
        goal = 0.72 * med
        put = []
        ct = {}
        for j in R.choice(k, min(9000, 30 * max(1, len(free))), p=w / w.sum()):
            if not free:
                break
            u = R.rand(2)
            u = 1 - u if u.sum() > 1 else u
            B = np.array([1 - u.sum(), u[0], u[1]])
            x = B @ c[T[j]]
            near = len(t.find_range(x, rad)) + sum((1 for y in put if (y - x) @ (y - x) < rad * rad))
            if near > goal * (1 - 0.25 * R.rand()):
                continue
            i = free.pop()
            n = N[j]
            d = n * 0.55 + np.array([0, -0.12, -0.85]) + R.normal(0, 0.22, 3)
            d /= np.linalg.norm(d)
            le = R.uniform(0.0012, 0.004)
            q[i] = x + d * (le * np.linspace(0, 1, m))[:, None] - n * 0.0002
            ct[i] = B @ uv[L[j]]
            put.append(x)
            mv += 1
        S = h.attributes['surface_uv_coordinate'].data
        [setattr(S[int(i)], 'vector', v.tolist()) for i, v in ct.items()]
        h.attributes['position'].data.foreach_set('vector', q.ravel())
    ra = np.empty(no * m, np.float32)
    h.attributes['radius'].data.foreach_get('value', ra)
    ra = ra.reshape(no, m)
    ra[free] = 0
    h.attributes['radius'].data.foreach_set('value', ra.ravel())
    h.update_tag()
    return 'beard %d hairs, median %d most %d in 3 mm, %d too many, %d moved to the chin (z %.3f to %.3f), rows %s' % (no, med, cnt.max(), out.sum(), mv, lo, hi, H.tolist())

def apply():
    return 'metres per UV unit: shirt %.2f %.2f, shorts %.2f %.2f' % (*shirt(), *shorts()) + ', skin ' + skin() + ', ' + beard()
