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

def apply():
    return 'metres per UV unit: shirt %.2f %.2f, shorts %.2f %.2f' % (*shirt(), *shorts()) + ', skin ' + skin()
