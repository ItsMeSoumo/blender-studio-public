import bpy, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__))
O = bpy.data.objects

def fix(levels=None):
    m = O['Man']
    sb = next((k for k in m.modifiers if k.type == 'SUBSURF'))
    if levels is not None:
        sb.levels = levels
    r = O.get('ManRest')
    if not r:
        r = bpy.data.objects.new('ManRest', m.data.copy())
        r.data.name = 'ManRest'
        if r.data.shape_keys:
            r.shape_key_clear()
        r.data.materials.clear()
        m.users_collection[0].objects.link(r)
        s = r.modifiers.new('Subdivision', 'SUBSURF')
        r.hide_render = True
        r.display_type = 'BOUNDS'
        r.visible_camera = False
        for a in ('uv_smooth', 'boundary_smooth', 'subdivision_type', 'quality', 'use_limit_surface', 'use_creases'):
            setattr(s, a, getattr(sb, a))
    s = r.modifiers[0]
    s.levels = sb.levels
    s.render_levels = sb.render_levels
    if not m.modifiers.get('RestFace'):
        g = bpy.data.node_groups.new('RestFace', 'GeometryNodeTree')
        g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
        g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        N = g.nodes.new
        l = g.links.new
        i = N('NodeGroupInput')
        o = N('NodeGroupOutput')
        ob = N('GeometryNodeObjectInfo')
        ob.inputs['Object'].default_value = r
        ob.transform_space = 'ORIGINAL'
        p = N('GeometryNodeInputPosition')
        ix = N('GeometryNodeInputIndex')
        q = N('GeometryNodeSampleIndex')
        q.data_type = 'FLOAT_VECTOR'
        q.domain = 'POINT'
        w = N('GeometryNodeStoreNamedAttribute')
        w.data_type = 'FLOAT_VECTOR'
        w.domain = 'POINT'
        w.inputs['Name'].default_value = 'rest_position'
        l(ob.outputs['Geometry'], q.inputs['Geometry'])
        l(p.outputs[0], next((x for x in q.inputs if x.name == 'Value' and x.enabled)))
        l(ix.outputs[0], q.inputs['Index'])
        l(i.outputs[0], w.inputs['Geometry'])
        l(next((x for x in q.outputs if x.enabled)), next((x for x in w.inputs if x.name == 'Value' and x.enabled)))
        l(w.outputs[0], o.inputs[0])
        k = m.modifiers.new('RestFace', 'NODES')
        k.node_group = g
    return 'hair on the smooth face'

def raw(d):
    P = np.empty(len(d.points) * 3, np.float32)
    d.attributes['position'].data.foreach_get('vector', P)
    return P.reshape(-1, 3)

def seat(level=2, mask=None):
    m = O['Man']
    L = [O[n] for n in ('Hair', 'HairGrey', 'HairUnder', 'Brows', 'Stubble', 'Lashes') if n in O and (n in mask if mask is not None else not O[n].data.get('seated'))]
    if not L:
        return 'seated'
    sb = next((k for k in m.modifiers if k.type == 'SUBSURF'))
    lv = sb.levels
    off = [k for k in m.modifiers if k.type == 'ARMATURE' and k.show_viewport]
    kv = [(k, k.value) for k in (m.data.shape_keys.key_blocks[1:] if m.data.shape_keys else [])]
    hv = [(o, o.hide_viewport) for o in L]
    mv = [(o, x, x.show_viewport) for o in L for x in o.modifiers]
    for k in off:
        k.show_viewport = False
    for k, _ in kv:
        k.value = 0
    for o, _ in hv:
        o.hide_viewport = False
    for _, x, _2 in mv:
        x.show_viewport = True
    fix(level)
    G = {o.name: raw(o.data) for o in L}
    out = []
    for it in range(4):
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        for o in L:
            e = raw(o.evaluated_get(dg).data) - G[o.name]
            if it in (0, 3):
                out.append('%s %.2f' % (o.name, 1000 * np.quantile(np.linalg.norm(e, axis=1), 0.95)))
            if mask is not None:
                e[~mask[o.name]] = 0
            if it < 3:
                o.data.attributes['position'].data.foreach_set('vector', (raw(o.data) - e).ravel())
                o.data.update_tag()
    for k in off:
        k.show_viewport = True
    for k, v in kv:
        k.value = v
    for o, v in hv:
        o.hide_viewport = v
    for _, x, v in mv:
        x.show_viewport = v
    for o in L:
        o.data['seated'] = 1
    fix(lv)
    return 'hair off the skin, mm, before then after: ' + ' '.join(out)

def anchor():
    d = np.load(H + '/stray.npz')
    mk = {}
    n0 = 0
    for k in d.files:
        n, w = k.split('__')
        if w != 'i' or n not in O or O[n].data.get('anchored'):
            continue
        c = O[n].data
        ii = d[k]
        n0 += len(ii)
        m = np.zeros(len(c.points), bool)
        for i, uv in zip(ii.tolist(), d[n + '__uv'].tolist()):
            c.attributes['surface_uv_coordinate'].data[i].vector = uv
            q = c.curves[i]
            m[q.first_point_index:q.first_point_index + q.points_length] = True
        c['anchored'] = 1
        c.update_tag()
        if c.get('seated'):
            mk[n] = m
    if mk:
        print(seat(mask=mk))
    return 'loose hairs held %d' % n0

def fill():
    d = np.load(H + '/hairfill.npz')
    out = []
    for n in ('Hair', 'HairUnder'):
        c = O[n].data
        P = d[n]
        k = P.shape[1]
        if c.get('filled') or c.get('seated'):
            continue
        n0 = len(c.curves)
        p0 = len(c.points)
        c.add_curves([k] * len(P))
        c.set_types(type='CATMULL_ROM') if False else None

        def put(a, v, w, key):
            at = c.attributes[a].data
            b = np.empty(len(at) * w, np.float32)
            at.foreach_get(key, b)
            b[-v.size:] = v.ravel()
            at.foreach_set(key, b)
        put('position', P, 3, 'vector')
        put('radius', d[n + '_r'], 1, 'value')
        put('surface_uv_coordinate', d[n + '_uv'], 2, 'vector')
        for a in c.attributes:
            if a.name in ('curve_type', 'resolution', 'cyclic', 'normal_mode') and a.domain == 'CURVE':
                v = a.data[0].value
                [setattr(a.data[j], 'value', v) for j in range(n0, len(c.curves))]
        if 'before_chin' in c.attributes and c.attributes['before_chin'].data_type == 'FLOAT_VECTOR':
            put('before_chin', P, 3, 'vector')
        c['filled'] = 1
        c.update_tag()
        out.append('%s +%d' % (n, len(P)))
    return ', '.join(out)

def trim():
    d = np.load(H + '/trim.npz')
    n0 = 0
    for n in ('Hair', 'HairGrey'):
        c = O[n].data
        if n + '__i' not in d.files or c.get('trimmed'):
            continue
        P = raw(c)
        D = d[n + '__d']
        k = D.shape[1]
        for i, q in zip(d[n + '__i'].tolist(), D):
            a = c.curves[i].first_point_index
            assert c.curves[i].points_length == k
            P[a:a + k] += q
        c.attributes['position'].data.foreach_set('vector', P.ravel())
        c['trimmed'] = 1
        c.update_tag()
        n0 += len(D)
    return 'locks laid down %d' % n0

def shade():
    for n, d in (('Hair_Dark', {'Melanin': 0.81, 'Roughness': 0.38, 'IOR': 1.45}), ('Hair_Brow', {'Melanin': 0.74, 'Roughness': 0.45, 'IOR': 1.45})):
        b = next((x for x in bpy.data.materials[n].node_tree.nodes if x.type == 'BSDF_HAIR_PRINCIPLED'))
        for k, v in d.items():
            b.inputs[k].default_value = v
    c = O['Brows'].data
    if not c.get('thin'):
        q = c.attributes['radius'].data
        v = np.empty(len(q), np.float32)
        q.foreach_get('value', v)
        q.foreach_set('value', v * 0.72)
        c['thin'] = 1
        c.update_tag()
    return 'hair shade'

def scalp(dark=(0.03, 0.017, 0.011), most=0.8):
    from mathutils.kdtree import KDTree
    m = O['Man']
    me = m.data
    if 'scalp' in me.attributes:
        return 'scalp there'
    R = np.load(H + '/hairfill.npz')['root'][::3]
    t = KDTree(len(R))
    [t.insert(x, i) for i, x in enumerate(R.tolist())]
    t.balance()
    c = np.empty(len(me.vertices) * 3, np.float32)
    (me.shape_keys.key_blocks[0].data if me.shape_keys else me.vertices).foreach_get('co', c)
    w = np.array([min(1.0, max(0.0, (len(t.find_range(x, 0.013)) - 8) / 40)) for x in c.reshape(-1, 3).tolist()], np.float32)
    a = me.attributes.new('scalp', 'FLOAT', 'POINT')
    a.data.foreach_set('value', w)
    no = 0
    for q in ('Skin_Face', 'Skin_Torso'):
        T = bpy.data.materials[q].node_tree
        b = next((x for x in T.nodes if x.type == 'BSDF_PRINCIPLED'))
        i = b.inputs['Base Color']
        at = T.nodes.new('ShaderNodeAttribute')
        at.attribute_name = 'scalp'
        k = T.nodes.new('ShaderNodeMath')
        k.operation = 'MULTIPLY'
        k.inputs[1].default_value = most
        T.links.new(at.outputs['Fac'], k.inputs[0])
        x = T.nodes.new('ShaderNodeMix')
        x.data_type = 'RGBA'
        I = [z for z in x.inputs if z.enabled]
        T.links.new(k.outputs[0], I[0])
        I[2].default_value = (*dark, 1)
        if i.is_linked:
            T.links.new(i.links[0].from_socket, I[1])
        else:
            I[1].default_value = i.default_value
        T.links.new(next((z for z in x.outputs if z.enabled)), i)
        no += 1
    return 'scalp %d vertices, %d materials' % ((w > 0.5).sum(), no)

def apply(levels=None):
    return ', '.join((fix(levels), anchor(), fill(), seat(), trim(), shade(), scalp()))
