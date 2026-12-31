import bpy, os, math
from world import nd, math_, mrange, wash_fields
import layout as Lay, geo
H = os.path.dirname(os.path.abspath(__file__))

def img(n, data=False):
    im = bpy.data.images.get(n) or bpy.data.images.load(os.path.join(H, 'tex', n))
    if data:
        im.colorspace_settings.name = 'Non-Color'
    return im

def T(t, n, vec, data=False, box=False):
    k = t.nodes.new('ShaderNodeTexImage')
    k.image = img(n, data)
    k.projection = 'BOX' if box else 'FLAT'
    k.projection_blend = 0.35
    t.links.new(vec, k.inputs[0])
    return k.outputs[0]

def noise(t, vec_, sc, det=3.0, rough=0.55, w=None, fine=False):
    k = (sc / 32.0, sc / 32.0, sc / 32.0)
    q = vec(t, 'MULTIPLY', vec_, k)
    X = t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(q, X.inputs[0])
    m = lambda o, *a: math_(t, o, *a)
    u = m('ADD', X.outputs[0], m('MULTIPLY', X.outputs[2], 0.71))
    v = m('SUBTRACT', X.outputs[1], m('MULTIPLY', X.outputs[2], 0.63))
    if w is not None:
        u = m('ADD', u, m('MULTIPLY', w, 0.01))
        v = m('ADD', v, m('MULTIPLY', w, 0.0062))
    e = t.nodes.new('ShaderNodeTexImage')
    e.image = img('noise.png', True)
    e.interpolation = 'Cubic' if fine else 'Linear'
    t.links.new(nd(t, 'ShaderNodeCombineXYZ', u, v, 0.0), e.inputs[0])
    s = t.nodes.new('ShaderNodeSeparateColor')
    t.links.new(e.outputs[0], s.inputs[0])
    return s.outputs[0 if det <= 2.5 else 1 if det <= 4.5 else 2]

def mix(t, f, a, b, mode='MIX'):
    k = t.nodes.new('ShaderNodeMix')
    k.data_type = 'RGBA'
    k.blend_type = mode
    S = [s for s in k.inputs if s.enabled]
    for s, v in zip(S, (f, a, b)):
        if isinstance(v, bpy.types.NodeSocket):
            t.links.new(v, s)
        else:
            s.default_value = (*v, 1) if isinstance(v, tuple) and len(v) == 3 else v
    return next((s for s in k.outputs if s.enabled))

def ramp(t, f, *st):
    k = t.nodes.new('ShaderNodeValToRGB')
    e = k.color_ramp.elements
    while len(e) < len(st):
        e.new(1.0)
    for q, (p, c) in zip(e, st):
        q.position = p
        q.color = (*c, 1) if len(c) == 3 else c
    t.links.new(f, k.inputs[0])
    return k.outputs[0]

def at(t, n):
    k = t.nodes.new('ShaderNodeAttribute')
    k.attribute_name = n
    return k.outputs['Fac']

def pos(t):
    return t.nodes.new('ShaderNodeNewGeometry').outputs['Position']

def vec(t, op, a, b):
    k = t.nodes.new('ShaderNodeVectorMath')
    k.operation = op
    for s, v in zip([s for s in k.inputs if s.enabled], (a, b)):
        if isinstance(v, bpy.types.NodeSocket):
            t.links.new(v, s)
        else:
            s.default_value = v
    return next((s for s in k.outputs if s.enabled))

def val(t, expr):
    k = t.nodes.new('ShaderNodeValue')
    k.outputs[0].driver_add('default_value').driver.expression = expr
    return k.outputs[0]

def nmap(t, c, st):
    k = t.nodes.new('ShaderNodeNormalMap')
    k.space = 'OBJECT' if False else 'TANGENT'
    t.links.new(c, k.inputs['Color'])
    if isinstance(st, bpy.types.NodeSocket):
        t.links.new(st, k.inputs[0])
    else:
        k.inputs[0].default_value = st
    return k.outputs[0]

def nflat(t, c, st):
    s = t.nodes.new('ShaderNodeSeparateColor')
    t.links.new(c, s.inputs[0])
    m = lambda o, *a: math_(t, o, *a)
    x = m('MULTIPLY', m('SUBTRACT', s.outputs[0], 0.5), st)
    y = m('MULTIPLY', m('SUBTRACT', s.outputs[1], 0.5), st)
    return nd(t, 'ShaderNodeCombineXYZ', x, y, 0.0)

def addn(t, *v):
    n = t.nodes.new('ShaderNodeNewGeometry').outputs['Normal']
    for q in v:
        n = vec(t, 'ADD', n, q)
    return nd(t, 'ShaderNodeVectorMath', n, operation='NORMALIZE')

def bump(t, h, dist, st=1.0, n=None):
    k = t.nodes.new('ShaderNodeBump')
    k.inputs['Distance'].default_value = dist
    for nme, v in (('Height', h), ('Strength', st), ('Normal', n)):
        if isinstance(v, bpy.types.NodeSocket):
            t.links.new(v, k.inputs[nme])
        elif v is not None:
            k.inputs[nme].default_value = v
    return k.outputs[0]

def bsdf(t, col, rough=0.6, spec=0.5, n=None, **k):
    b = t.nodes.new('ShaderNodeBsdfPrincipled')
    for nme, v in [('Base Color', col), ('Roughness', rough), ('Specular IOR Level', spec), ('Normal', n)] + [(a.replace('_', ' '), v) for a, v in k.items()]:
        if v is None:
            continue
        s = b.inputs[nme]
        if isinstance(v, bpy.types.NodeSocket):
            t.links.new(v, s)
        else:
            s.default_value = (*v, 1) if isinstance(v, tuple) and len(v) == 3 else v
    return b.outputs[0]

def sh(t, typ, **k):
    b = t.nodes.new(typ)
    for nme, v in k.items():
        if isinstance(v, bpy.types.NodeSocket):
            t.links.new(v, b.inputs[nme])
        else:
            b.inputs[nme].default_value = (*v, 1) if isinstance(v, tuple) and len(v) == 3 else v
    return b.outputs[0]

def mixs(t, f, a, b):
    return nd(t, 'ShaderNodeMixShader', f, a, b)

def hazegroup():
    g = bpy.data.node_groups.get('W_HAZE')
    if g:
        return g
    g = bpy.data.node_groups.new('W_HAZE', 'ShaderNodeTree')
    g.interface.new_socket('Shader', in_out='INPUT', socket_type='NodeSocketShader')
    g.interface.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader')
    i = g.nodes.new('NodeGroupInput')
    o = g.nodes.new('NodeGroupOutput')
    lp = g.nodes.new('ShaderNodeLightPath')
    e = g.nodes.new('ShaderNodeEmission')
    e.name = 'HAZE'
    k = g.nodes.new('ShaderNodeValue')
    k.name = 'DENS'
    k.outputs[0].default_value = 0.0004
    f = math_(g, 'SUBTRACT', 1.0, math_(g, 'EXPONENT', math_(g, 'MULTIPLY', math_(g, 'MULTIPLY', lp.outputs['Ray Length'], k.outputs[0]), -1.0)))
    f = math_(g, 'MULTIPLY', f, lp.outputs['Is Camera Ray'])
    g.links.new(mixs(g, f, i.outputs[0], e.outputs[0]), o.inputs[0])
    return g

def mood():
    g = bpy.data.node_groups.get('W_MOOD')
    if not g:
        g = bpy.data.node_groups.new('W_MOOD', 'ShaderNodeTree')
        g.interface.new_socket('Water', in_out='OUTPUT', socket_type='NodeSocketColor')
        r = g.nodes.new('ShaderNodeRGB')
        r.name = 'WATER'
        g.interface.new_socket('Gloss', in_out='OUTPUT', socket_type='NodeSocketColor')
        r2 = g.nodes.new('ShaderNodeRGB')
        r2.name = 'GLOSS'
        o = g.nodes.new('NodeGroupOutput')
        g.links.new(r.outputs[0], o.inputs[0])
        g.links.new(r2.outputs[0], o.inputs[1])
    return g

def new(n, view=(0.5, 0.5, 0.5)):
    m = bpy.data.materials.new('W_' + n)
    m.use_nodes = True
    m.diffuse_color = (*view, 1)
    m.node_tree.nodes.clear()
    return (m, m.node_tree)

def done(t, s, haze=True, disp=None):
    if haze:
        g = t.nodes.new('ShaderNodeGroup')
        g.node_tree = hazegroup()
        t.links.new(s, g.inputs[0])
        s = g.outputs[0]
    o = t.nodes.new('ShaderNodeOutputMaterial')
    t.links.new(s, o.inputs[0])

def land(far=False):
    m, t = new('farland' if far else 'land', (0.8, 0.7, 0.5))
    P = pos(t)
    M = lambda o, *a, **k: math_(t, o, *a, **k)
    d = at(t, 'd')
    d = M('ADD', d, M('MULTIPLY', M('SUBTRACT', noise(t, P, 0.09, 4.0), 0.5), M('MULTIPLY', mrange(t, d, 14.0, 30.0), 14.0)))
    S = lambda k: vec(t, 'SCALE', P, None) if False else vec(t, 'MULTIPLY', P, (k, k, k))
    a = nd(t, 'ShaderNodeRGBToBW', T(t, 'sandb_c.jpg', S(0.42)))
    b = nd(t, 'ShaderNodeRGBToBW', T(t, 'sand_c.jpg', S(0.9)))
    f = M('ADD', M('MULTIPLY', a, 1.3), M('MULTIPLY', b, 1.1))
    big = noise(t, P, 0.35, 5.0)
    f = M('ADD', f, M('MULTIPLY', M('SUBTRACT', big, 0.5), 0.45))
    sand = ramp(t, f, (0.25, (0.4, 0.285, 0.175)), (0.52, (0.64, 0.5, 0.335)), (0.8, (0.77, 0.65, 0.475)), (1.0, (0.86, 0.76, 0.6)))
    sand = mix(t, 1.0, sand, mix(t, at(t, 'fp'), mix(t, at(t, 'hol'), (1.04, 1.07, 1.13), (0.8, 0.79, 0.79)), (0.56, 0.52, 0.48)), 'MULTIPLY')
    gr = noise(t, P, 420.0, 1.0)
    sand = mix(t, 1.0, sand, ramp(t, gr, (0.3, (0.55, 0.5, 0.45)), (0.45, (0.94, 0.94, 0.94)), (0.62, (1.0, 1.0, 1.0)), (0.72, (1.25, 1.22, 1.18))), 'MULTIPLY')
    gs = M('ADD', 0.62, M('MULTIPLY', nd(t, 'ShaderNodeSeparateColor', T(t, 'grain_g.jpg', S(0.47), True)), 0.76))
    sand = mix(t, 1.0, sand, nd(t, 'ShaderNodeCombineColor', gs, gs, gs), 'MULTIPLY')
    dw = M('ADD', d, M('MULTIPLY', at(t, 'n1'), 1.0))
    wet = M('SUBTRACT', 1.0, mrange(t, dw, 2.35, 3.5))
    wcol = mix(t, 1.0, sand, (0.56, 0.51, 0.47), 'MULTIPLY')
    base = mix(t, wet, sand, wcol)
    band = M('MULTIPLY', mrange(t, dw, 2.7, 3.2), M('SUBTRACT', 1.0, mrange(t, dw, 3.5, 4.5)))
    sp = M('GREATER_THAN', noise(t, P, 24.0, 4.0, 0.7), 0.625)
    base = mix(t, M('MULTIPLY', M('MULTIPLY', band, sp), 0.85), base, (0.05, 0.032, 0.018))
    lit = T(t, 'litter_c.jpg', S(0.5))
    lit = mix(t, 1.0, mix(t, 0.45, lit, (0.16, 0.15, 0.08)), (0.62, 0.72, 0.48), 'MULTIPLY')
    v = mrange(t, d, 28.0, 37.0)
    base = mix(t, v, base, lit)
    gr2 = mix(t, noise(t, P, 0.05, 5.0), (0.024, 0.062, 0.01), (0.075, 0.14, 0.026))
    base = mix(t, mrange(t, d, 40.0, 62.0), base, gr2)
    nz = nd(t, 'ShaderNodeSeparateXYZ', t.nodes.new('ShaderNodeNewGeometry').outputs['Normal'], out=2)
    r1 = T(t, 'rock_c.jpg', S(0.045), box=True)
    r2 = T(t, 'rock_c.jpg', S(0.017), box=True)
    rk = mix(t, 0.5, r1, r2)
    bw = nd(t, 'ShaderNodeRGBToBW', rk)
    rk = mix(t, 0.6, rk, nd(t, 'ShaderNodeCombineColor', bw, bw, bw))
    rk = mix(t, 1.0, rk, (1.15, 1.17, 1.2), 'MULTIPLY')
    rf = M('MULTIPLY', M('SUBTRACT', 1.0, mrange(t, M('ADD', nz, M('MULTIPLY', M('SUBTRACT', noise(t, P, 0.06, 5.0), 0.5), 0.25)), 0.47, 0.58)), mrange(t, d, 45.0, 70.0))
    base = mix(t, rf, base, rk)
    dry = M('MULTIPLY', M('SUBTRACT', 1.0, wet), M('SUBTRACT', 1.0, v))
    n = addn(t, nflat(t, T(t, 'sandb_n.jpg', S(0.42), True), M('MULTIPLY', dry, 0.65)), nflat(t, T(t, 'sand_n.jpg', S(1.1), True), M('MULTIPLY', dry, 0.9)), nflat(t, T(t, 'rip_n.jpg', S(0.28), True), M('MULTIPLY', dry, 0.55)), nflat(t, T(t, 'clump_n.jpg', S(0.53), True), M('MULTIPLY', dry, 1.15)))
    n = bump(t, gr, 0.0012, M('SUBTRACT', 1.0, M('MULTIPLY', wet, 0.7)), n)
    n = bump(t, noise(t, P, 0.35, 6.0, 0.65), 2.2, M('MULTIPLY', mrange(t, d, 40.0, 60.0), 0.8), n)
    p = val(t, '((frame/30-%.3f)/5)%%1' % geo.T_UP)
    film = M('MULTIPLY', M('SUBTRACT', 1.0, mrange(t, M('ADD', d, M('MULTIPLY', at(t, 'n1'), -1.0)), 1.9, 2.4)), M('SUBTRACT', 1.0, mrange(t, p, 0.55, 1.25, smooth=False)))
    rough = M('SUBTRACT', M('SUBTRACT', 0.92, M('MULTIPLY', wet, 0.6)), M('MULTIPLY', film, 0.27))
    rs = noise(t, vec(t, 'MULTIPLY', P, (4.5, 1.6, 1.0)), 1.0, 6.0, 0.7)
    res = M('MULTIPLY', M('MULTIPLY', mrange(t, rs, 0.55, 0.66), mrange(t, noise(t, P, 48.0, 3.0, 0.7), 0.44, 0.6)), film)
    base = mix(t, M('MULTIPLY', res, 0.75), base, (0.85, 0.86, 0.84))
    rough = M('MAXIMUM', rough, M('MULTIPLY', res, 0.7))
    v2 = t.nodes.new('ShaderNodeTexVoronoi')
    v2.voronoi_dimensions = '2D'
    v2.inputs['Scale'].default_value = 130.0
    t.links.new(P, v2.inputs['Vector'])
    gl = M('MULTIPLY', M('MULTIPLY', M('LESS_THAN', v2.outputs['Distance'], M('MULTIPLY', 0.26, nd(t, 'ShaderNodeSeparateColor', v2.outputs['Color'], out=1))), M('GREATER_THAN', nd(t, 'ShaderNodeSeparateColor', v2.outputs['Color']), 0.975)), M('MULTIPLY', wet, 0.9))
    base = mix(t, M('MULTIPLY', gl, 0.7), base, (0.74, 0.67, 0.56))
    s = bsdf(t, base, rough, M('ADD', 0.25, M('MULTIPLY', wet, 0.6)), n)
    done(t, s)
    return m

def water(t, d, alpha, foam, ripple=1.0):
    P = pos(t)
    M = lambda o, *a, **k: math_(t, o, *a, **k)
    tm = val(t, 'frame/30')
    lp = t.nodes.new('ShaderNodeLightPath')
    dist = lp.outputs['Ray Length']
    dn = M('ADD', d, M('MULTIPLY', M('SUBTRACT', noise(t, P, 0.022, 5.0), 0.5), M('MULTIPLY', mrange(t, d, -12.0, -50.0), 46.0)))
    col = ramp(t, mrange(t, dn, 0.0, -260.0, smooth=False), (0.0, (0.36, 0.58, 0.52)), (0.05, (0.125, 0.44, 0.45)), (0.16, (0.022, 0.33, 0.42)), (0.36, (0.006, 0.21, 0.37)), (0.62, (0.004, 0.085, 0.25)), (1.0, (0.003, 0.045, 0.17)))
    reef = M('MULTIPLY', mrange(t, noise(t, P, 0.035, 5.0, 0.6), 0.53, 0.62), M('MULTIPLY', mrange(t, dn, -16.0, -40.0), M('SUBTRACT', 1.0, mrange(t, dn, -150.0, -240.0))))
    col = mix(t, M('MULTIPLY', reef, 0.62), col, (0.012, 0.12, 0.15))
    mv = lambda x, y: vec(t, 'ADD', P, nd(t, 'ShaderNodeCombineXYZ', M('MULTIPLY', tm, x), M('MULTIPLY', tm, y), M('MULTIPLY', tm, 0.25)))
    up = t.nodes.new('ShaderNodeMix')
    up.data_type = 'VECTOR'
    S = [q for q in up.inputs if q.enabled]
    t.links.new(M('MULTIPLY', mrange(t, d, -17.0, -13.0), mrange(t, d, -7.0, -9.0)), S[0])
    t.links.new(t.nodes.new('ShaderNodeNewGeometry').outputs['Normal'], S[1])
    S[2].default_value = (0, 0, 1)
    up = next((q for q in up.outputs if q.enabled))
    fade = M('DIVIDE', 1.0, M('ADD', 1.0, M('DIVIDE', dist, 45.0)))
    h = M('ADD', M('MULTIPLY', noise(t, mv(0.12, 0.35), 0.9, 3.0, fine=True), 1.0), M('MULTIPLY', noise(t, mv(-0.2, 0.25), 4.2, 3.0, fine=True), 0.22))
    nn = bump(t, h, 0.28, M('MULTIPLY', ripple, M('ADD', M('MULTIPLY', fade, 0.75), 0.1)), up)

    def slope(sc, w):
        k = t.nodes.new('ShaderNodeTexImage')
        k.image = img('noise.png', True)
        t.links.new(vec(t, 'MULTIPLY', mv(0.25, 0.6), (0.42 * sc / 32, sc / 32, 0.0)), k.inputs[0])
        q = vec(t, 'SUBTRACT', k.outputs['Color'], (0.5, 0.5, 0.5))
        return vec(t, 'MULTIPLY', q, nd(t, 'ShaderNodeCombineXYZ', w, w, 0.0))
    wa = mrange(t, dist, 55.0, 20.0)
    wc = mrange(t, dist, 130.0, 380.0)
    wb = M('MAXIMUM', M('SUBTRACT', M('SUBTRACT', 1.0, wa), wc), 0.0)
    wn = mrange(t, dist, 6.0, 22.0)
    nn = vec(t, 'ADD', vec(t, 'ADD', nn, slope(3.2, M('MULTIPLY', M('MULTIPLY', wa, wn), 1.6 * ripple if not isinstance(ripple, bpy.types.NodeSocket) else M('MULTIPLY', ripple, 1.6)))), vec(t, 'ADD', slope(1.05, M('MULTIPLY', wb, 2.0)), slope(0.33, M('MULTIPLY', wc, 1.5))))
    nn = nd(t, 'ShaderNodeVectorMath', nn, operation='NORMALIZE')
    ro = M('ADD', 0.045, M('MULTIPLY', mrange(t, dist, 20.0, 500.0), 0.035))
    g = t.nodes.new('ShaderNodeGroup')
    g.node_tree = mood()
    dif = sh(t, 'ShaderNodeBsdfDiffuse', Color=mix(t, 1.0, col, g.outputs[0], 'MULTIPLY'), Normal=up)
    body = dif if alpha is None else mixs(t, alpha, sh(t, 'ShaderNodeBsdfTransparent', Color=(0.86, 0.97, 0.95)), dif)
    ga = noise(t, vec(t, 'MULTIPLY', mv(0.3, 0.8), (0.3, 1.0, 1.0)), 1.7, 5.0)
    gb = noise(t, vec(t, 'MULTIPLY', mv(0.3, 0.8), (0.28, 1.0, 1.0)), 0.42, 5.0)
    gm = M('ADD', M('MULTIPLY', ga, wb), M('ADD', M('MULTIPLY', gb, wc), M('MULTIPLY', wa, 0.5)))
    gm = mrange(t, gm, 0.52, 0.66)
    fr = t.nodes.new('ShaderNodeFresnel')
    fr.inputs[0].default_value = 1.33
    t.links.new(nn, fr.inputs[1])
    s = mixs(t, M('MINIMUM', fr.outputs[0], 0.55), body, sh(t, 'ShaderNodeBsdfGlossy', Color=mix(t, M('MULTIPLY', M('ADD', wb, wc), 0.92), g.outputs[1], mix(t, 1.0, g.outputs[1], nd(t, 'ShaderNodeCombineColor', gm, gm, gm), 'MULTIPLY')), Roughness=ro, Normal=nn))
    f2 = bump(t, foam, 0.02 if alpha is None else 0.0035, 0.6 if alpha is None else 0.45)
    return mixs(t, foam, s, bsdf(t, (0.9, 0.93, 0.94), 0.75 if alpha is None else 0.42, 0.3, f2, Subsurface_Weight=0.0))

def sea():
    m, t = new('sea', (0.1, 0.45, 0.55))
    P = pos(t)
    M = lambda o, *a, **k: math_(t, o, *a, **k)
    d = at(t, 'd')
    tm = val(t, 'frame/30')
    rd0 = M('ADD', M('ADD', d, 112.0), M('MULTIPLY', M('SUBTRACT', noise(t, P, 0.012, 2.0), 0.5), 46.0))
    rd0 = M('ADD', rd0, M('MULTIPLY', M('SUBTRACT', noise(t, P, 0.09, 3.0), 0.5), 7.0))
    w = M('MULTIPLY', tm, 0.22)

    def line(o, a, b):
        rd = M('SUBTRACT', rd0, M('ADD', o, M('MULTIPLY', M('SINE', M('ADD', M('MULTIPLY', tm, 0.9), o)), 2.0)))
        return (M('ADD', M('MULTIPLY', mrange(t, rd, -0.9, 0.3), M('SUBTRACT', 1.0, mrange(t, rd, 1.2, 3.6))), M('MULTIPLY', M('MULTIPLY', mrange(t, rd, 0.3, 1.5), M('SUBTRACT', 1.0, mrange(t, rd, 2.0, 13.0))), M('MULTIPLY', mrange(t, lace0, 0.46, 0.66), 0.75))),)
    lace0 = noise(t, P, 0.45, 4.0, 0.62, w=M('MULTIPLY', tm, 0.3))
    g1 = mrange(t, noise(t, P, 0.03, 2.0, w=w), 0.4, 0.52)
    g2 = mrange(t, noise(t, vec(t, 'ADD', P, (300.0, 0.0, 0.0)), 0.034, 2.0, w=w), 0.5, 0.6)
    foam = M('ADD', M('MULTIPLY', line(0.0, 0, 0)[0], g1), M('MULTIPLY', line(-17.0, 0, 0)[0], g2), use_clamp=True)
    foam = M('MULTIPLY', foam, mrange(t, lace0, 0.22, 0.42))
    cap = M('MULTIPLY', mrange(t, noise(t, P, 0.16, 5.0, 0.62, w=w), 0.68, 0.73), mrange(t, d, -150.0, -260.0))
    foam = M('MAXIMUM', foam, M('MULTIPLY', cap, 0.7))
    done(t, water(t, d, None, foam))
    return m

def wash():
    m, t = new('wash', (0.75, 0.9, 0.92))
    M = lambda o, *a, **k: math_(t, o, *a, **k)
    P = pos(t)
    d, z0 = (at(t, 'd'), at(t, 'z0'))
    p, be, bd, bh = wash_fields(t, val(t, 'frame/30'), d, at(t, 'n1'), at(t, 'ph'))
    X = t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(P, X.inputs[0])
    x, y, z = X.outputs
    dep = M('MAXIMUM', M('SUBTRACT', z, z0), 0.0)
    al = M('SUBTRACT', 1.0, M('EXPONENT', M('MULTIPLY', dep, -1.7)))
    al = M('MAXIMUM', al, mrange(t, d, -5.0, -10.8))

    def field(v, ph):
        Q = nd(t, 'ShaderNodeCombineXYZ', x, v, M('MULTIPLY', p, ph))
        w1 = noise(t, Q, 2.6, 3.0)
        w2 = noise(t, vec(t, 'ADD', Q, (7.3, 2.1, 0.0)), 2.9, 3.0)
        w3 = noise(t, Q, 17.0, 2.0)
        return (vec(t, 'ADD', Q, nd(t, 'ShaderNodeCombineXYZ', M('ADD', M('MULTIPLY', w1, 0.42), M('MULTIPLY', w3, 0.05)), M('ADD', M('MULTIPLY', w2, 0.6), M('MULTIPLY', w3, 0.09)), 0.0)), w1)

    def torn(v, age, ph):
        q, w1 = field(v, ph)
        st = noise(t, vec(t, 'MULTIPLY', q, (5.5, 1.5, 1.0)), 1.0, 6.0, 0.68)
        fi = noise(t, vec(t, 'MULTIPLY', q, (26.0, 8.0, 1.0)), 1.0, 4.0, 0.65)
        th = M('ADD', 0.43, M('MULTIPLY', age, 0.21))
        body = M('ADD', st, M('MULTIPLY', M('SUBTRACT', fi, 0.5), 0.42))
        streak = M('MULTIPLY', mrange(t, M('SUBTRACT', body, th), 0.0, 0.13), mrange(t, fi, 0.3, 0.5))

        def cell(s, w):
            k = t.nodes.new('ShaderNodeTexVoronoi')
            k.voronoi_dimensions = '2D'
            k.feature = 'DISTANCE_TO_EDGE'
            t.links.new(vec(t, 'MULTIPLY', q, (1.0, 0.55, 1.0)), k.inputs['Vector'])
            k.inputs['Scale'].default_value = s
            return M('SUBTRACT', 1.0, mrange(t, k.outputs[0], w * 0.2, w))
        mk_ = mrange(t, w1, 0.42, 0.58)
        ce = M('ADD', M('MULTIPLY', cell(26.0, 0.18), mk_), M('MULTIPLY', cell(55.0, 0.22), M('SUBTRACT', 1.0, mk_)))
        near = mrange(t, M('SUBTRACT', body, th), -0.16, -0.01)
        return (M('MAXIMUM', M('MULTIPLY', streak, 0.74), M('MULTIPLY', M('MULTIPLY', ce, near), 0.24)), w1)
    tf, wob = torn(be, M('DIVIDE', M('MAXIMUM', be, 0.0), 2.6, use_clamp=True), 0.12)
    bv = t.nodes.new('ShaderNodeTexVoronoi')
    bv.voronoi_dimensions = '2D'
    t.links.new(P, bv.inputs['Vector'])
    bv.inputs['Scale'].default_value = 130.0
    fine = noise(t, P, 38.0, 4.0, 0.7)

    def ring(s, a, b, o=0.0):
        k = t.nodes.new('ShaderNodeTexVoronoi')
        k.voronoi_dimensions = '2D'
        k.feature = 'DISTANCE_TO_EDGE'
        t.links.new(vec(t, 'ADD', P, nd(t, 'ShaderNodeCombineXYZ', M('MULTIPLY', M('SUBTRACT', fine, 0.5), 0.02), M('ADD', o, M('MULTIPLY', M('SUBTRACT', noise(t, P, 21.0, 2.0), 0.5), 0.03)), 0.0)), k.inputs['Vector'])
        k.inputs['Scale'].default_value = s
        return M('SUBTRACT', 1.0, mrange(t, k.outputs[0], a, b))
    hole = noise(t, P, 7.0, 5.0, 0.68)
    thick = mrange(t, hole, 0.4, 0.62)
    bub = M('MAXIMUM', M('MULTIPLY', ring(85.0, 0.03, 0.24), 0.78), M('MULTIPLY', ring(210.0, 0.04, 0.4, 3.1), 0.62))
    bub = M('MAXIMUM', M('ADD', 0.3, M('MULTIPLY', thick, 0.52)), bub)
    bub = M('MULTIPLY', bub, M('ADD', 0.42, M('MULTIPLY', mrange(t, hole, 0.3, 0.5), 0.58)))
    fr = M('MULTIPLY', mrange(t, be, -0.05, 0.01), M('SUBTRACT', 1.0, mrange(t, M('ADD', be, M('ADD', M('MULTIPLY', M('SUBTRACT', wob, 0.5), 0.9), M('MULTIPLY', M('SUBTRACT', fine, 0.5), 0.3))), 0.1, 0.52)))
    far1 = M('SUBTRACT', 1.0, mrange(t, be, 2.2, 4.2))
    f = M('MAXIMUM', M('MULTIPLY', fr, 0.97), M('MULTIPLY', M('MULTIPLY', tf, far1), mrange(t, be, -0.05, 0.02)))
    f = M('MULTIPLY', M('MULTIPLY', f, bub), M('SUBTRACT', 1.0, mrange(t, p, 0.5, 0.97)))
    f = M('MULTIPLY', f, mrange(t, p, 0.0, 0.07))
    B = nd(t, 'ShaderNodeCombineXYZ', x, M('MULTIPLY', bd, 1.6), M('MULTIPLY', p, 1.2))
    bn = noise(t, B, 2.6, 5.0, 0.65)
    bf = M('MULTIPLY', M('MULTIPLY', mrange(t, bd, -0.28, 0.0), M('SUBTRACT', 1.0, mrange(t, M('ADD', bd, M('MULTIPLY', bn, 2.6)), 1.1, 2.9))), mrange(t, bh, 0.03, 0.18))
    bf = M('MULTIPLY', bf, M('MULTIPLY', bub, M('ADD', 0.25, M('MULTIPLY', mrange(t, hole, 0.44, 0.58), 0.75))))
    tt, _ = torn(bd, M('DIVIDE', M('MAXIMUM', bd, 0.0), 7.0, use_clamp=True), 0.3)
    trail = M('MULTIPLY', M('MULTIPLY', mrange(t, bd, 0.0, 0.6), M('SUBTRACT', 1.0, mrange(t, bd, 2.0, 7.0))), M('MULTIPLY', tt, M('MULTIPLY', mrange(t, p, 0.52, 0.7), M('SUBTRACT', 1.0, mrange(t, p, 0.86, 0.99)))))
    foam = M('MAXIMUM', f, M('MAXIMUM', bf, M('MULTIPLY', trail, 0.8)), use_clamp=True)
    s = water(t, d, al, foam, M('ADD', 0.35, M('MULTIPLY', mrange(t, d, -3.0, -10.8), 0.65)))
    s = mixs(t, M('LESS_THAN', M('SUBTRACT', z, z0), 0.0005), s, sh(t, 'ShaderNodeBsdfTransparent', Color=(1.0, 1.0, 1.0)))
    done(t, s)
    return m

def leafy(name, cols, dead, rough=0.36, trans=0.34, haze=False, twocol=None):
    m, t = new(name, cols[1])
    M = lambda o, *a, **k: math_(t, o, *a, **k)
    age, al = (at(t, 'age'), at(t, 'along'))
    oi = t.nodes.new('ShaderNodeObjectInfo')
    rnd = oi.outputs['Random']
    P = pos(t)
    f = M('ADD', M('MULTIPLY', noise(t, P, 0.9 if not haze else 0.05, 3.0), 0.7), M('MULTIPLY', rnd, 0.45 if haze else 0.2))
    g = ramp(t, f, (0.22, cols[0]), (0.55, cols[1]), (0.88, cols[2]))
    if twocol:
        g = mix(t, mrange(t, age, 0.0, 0.9, smooth=False), mix(t, 1.0, g, (0.7, 0.72, 0.65), 'MULTIPLY'), mix(t, 1.0, g, (1.35, 1.28, 1.1), 'MULTIPLY'))
        g = mix(t, M('MULTIPLY', mrange(t, al, 0.0, 1.0), 0.35), g, cols[2])
        c = g
        tr = trans
    else:
        g = mix(t, M('MULTIPLY', mrange(t, al, 0.55, 1.0), 0.35), g, (0.36, 0.3, 0.06))
        br = mix(t, noise(t, P, 3.0, 4.0), dead[0], dead[1])
        c = mix(t, mrange(t, age, 0.1, 0.55), g, br)
        tr = M('MULTIPLY', trans, M('SUBTRACT', 1.0, M('MULTIPLY', mrange(t, age, 0.2, 0.6), 0.7)))
    st = M('LESS_THAN', al, -0.5)
    stc = mix(t, mrange(t, age, 0.1, 0.5), (0.2, 0.26, 0.055), (0.2, 0.12, 0.055))
    if twocol:
        stc = mix(t, M('LESS_THAN', al, -1.5), (0.14, 0.11, 0.075), (0.014, 0.032, 0.006))
    else:
        stc = mix(t, M('LESS_THAN', al, -2.5), stc, mix(t, noise(t, P, 6.0, 3.0), (0.16, 0.13, 0.1), (0.34, 0.29, 0.23)))
    X = t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(P, X.inputs[0])
    q0 = M('SUBTRACT', M('MULTIPLY', X.outputs[0], 0.977), M('MULTIPLY', X.outputs[1], 0.215))
    q1 = M('ADD', M('MULTIPLY', X.outputs[0], 0.215), M('MULTIPLY', X.outputs[1], 0.977))
    lin = noise(t, nd(t, 'ShaderNodeCombineXYZ', M('MULTIPLY', q0, 2.2), M('MULTIPLY', q1, 60.0), M('MULTIPLY', X.outputs[2], 60.0)), 1.6, 6.0, 0.7)
    sp = noise(t, P, 30.0, 5.0, 0.7)
    sb = noise(t, P, 5.0, 5.0, 0.65)
    if not haze and (not twocol):
        stc = mix(t, mrange(t, lin, 0.35, 0.68), mix(t, 1.0, stc, (0.62, 0.66, 0.6), 'MULTIPLY'), mix(t, 1.0, stc, (1.3, 1.22, 1.15), 'MULTIPLY'))
        stc = mix(t, M('MULTIPLY', mrange(t, sb, 0.5, 0.66), 0.45), stc, (0.27, 0.2, 0.07))
        stc = mix(t, M('MULTIPLY', mrange(t, sp, 0.62, 0.7), 0.75), stc, (0.085, 0.055, 0.025))
    c = mix(t, st, c, stc)
    a = bsdf(t, c, M('ADD', rough, M('MULTIPLY', st, 0.15)), 0.5, bump(t, lin, 0.0035, M('MULTIPLY', st, 0.7)) if not haze and (not twocol) else None)
    b = sh(t, 'ShaderNodeBsdfTranslucent', Color=mix(t, 1.0, c, (1.5, 1.55, 0.6), 'MULTIPLY'))
    done(t, mixs(t, M('MULTIPLY', tr, M('SUBTRACT', 1.0, st)), a, b), haze)
    return m

def bark():
    m, t = new('bark', (0.45, 0.36, 0.27))
    M = lambda o, *a, **k: math_(t, o, *a, **k)
    P = pos(t)
    u = t.nodes.new('ShaderNodeUVMap').outputs[0]
    q = vec(t, 'MULTIPLY', u, (2.0, 1.18, 1.0))
    c = T(t, 'bark_c.jpg', q)
    s = at(t, 's')
    g = mix(t, mrange(t, noise(t, P, 1.3, 5.0), 0.38, 0.68), (0.6, 0.52, 0.43), (1.12, 1.04, 0.92))
    c = mix(t, 1.0, c, g, 'MULTIPLY')
    c = mix(t, M('MULTIPLY', mrange(t, noise(t, P, 5.0, 5.0, 0.65), 0.6, 0.7), 0.55), c, (0.42, 0.42, 0.33))
    c = mix(t, M('MULTIPLY', mrange(t, noise(t, P, 2.1, 5.0, 0.65), 0.6, 0.75), 0.45), c, (0.1, 0.1, 0.035))
    c = mix(t, M('MULTIPLY', M('SUBTRACT', 1.0, mrange(t, s, 0.0, 1.1)), 0.5), c, (0.3, 0.2, 0.11))
    n = bump(t, noise(t, vec(t, 'MULTIPLY', P, (60.0, 60.0, 14.0)), 1.0, 4.0, 0.6), 0.004, 0.6, nmap(t, T(t, 'bark_n.jpg', q, True), 1.1))
    done(t, bsdf(t, c, 0.82, 0.3, n), False)
    return m

def fibre():
    m, t = new('fibre', (0.35, 0.24, 0.14))
    u = t.nodes.new('ShaderNodeUVMap').outputs[0]
    q = vec(t, 'MULTIPLY', u, (5.0, 3.0, 1.0))
    P = pos(t)
    w = t.nodes.new('ShaderNodeTexWave')
    w.inputs['Scale'].default_value = 26.0
    w.inputs['Distortion'].default_value = 3.0
    t.links.new(u, w.inputs[0])
    w2 = t.nodes.new('ShaderNodeTexWave')
    w2.bands_direction = 'DIAGONAL'
    w2.inputs['Scale'].default_value = 22.0
    w2.inputs['Distortion'].default_value = 4.0
    t.links.new(u, w2.inputs[0])
    h = math_(t, 'MAXIMUM', w.outputs[1], w2.outputs[1])
    c = mix(t, h, (0.045, 0.026, 0.012), (0.36, 0.235, 0.12))
    c = mix(t, 0.35, c, T(t, 'fibre_c.jpg', q), 'MULTIPLY')
    c = mix(t, math_(t, 'MULTIPLY', mrange(t, at(t, 's'), 0.45, 0.9), 0.8), c, (0.17, 0.19, 0.05))
    done(t, bsdf(t, c, 0.85, 0.25, bump(t, h, 0.008, 1.0)), False)
    return m

def nut():
    m, t = new('nut', (0.35, 0.42, 0.12))
    P = pos(t)
    c = mix(t, mrange(t, at(t, 'age'), 0.2, 0.8), (0.17, 0.26, 0.035), (0.42, 0.3, 0.07))
    c = mix(t, math_(t, 'MULTIPLY', mrange(t, noise(t, P, 14.0, 5.0, 0.65), 0.52, 0.68), 0.6), c, (0.13, 0.08, 0.035))
    done(t, bsdf(t, c, 0.38, 0.5, bump(t, noise(t, P, 30.0, 4.0), 0.004, 0.4)), False)
    return m

def make():
    G = ((0.03, 0.088, 0.012), (0.075, 0.175, 0.02), (0.21, 0.32, 0.04))
    J = ((0.024, 0.075, 0.012), (0.062, 0.15, 0.022), (0.18, 0.29, 0.045))
    D = ((0.23, 0.125, 0.05), (0.45, 0.3, 0.14))
    leaf = leafy('leaf', G, D)
    return dict(land=land(), farland=land(True), sea=sea(), wash=wash(), leaf=leaf, palmfar=leafy('palmfar', G, D, 0.36, 0.3, True), canopy=leafy('canopy', J, D, 0.42, 0.28, True, True), bush=leafy('bush', ((0.025, 0.075, 0.012), (0.06, 0.15, 0.02), (0.18, 0.28, 0.05)), D, 0.33, 0.3, True, True), bark=bark(), fibre=fibre(), nut=nut())
SKY = dict(day=dict(sun_u=0.5947, off=-33, gam=0.72, cam=1.4, tint=(0.8, 1.04, 1.02), sat=1.06, hdr=1.05, lamp=6.6, col=(1.0, 0.94, 0.84), ang=0.012, haze=(0.46, 0.68, 0.95), dens=0.0002, exp=0.12), sunset=dict(sun_u=0.6045, off=0, gam=0.85, cam=1.0, tint=(1.0, 0.98, 0.98), sat=1.1, duo=((0.0, (0.13, 0.085, 0.12)), (0.18, (0.34, 0.19, 0.17)), (0.42, (0.82, 0.42, 0.15)), (0.8, (1.02, 0.62, 0.2)), (1.0, (1.15, 0.85, 0.42))), duo2=((0.0, (0.055, 0.07, 0.16)), (0.2, (0.14, 0.17, 0.34)), (0.45, (0.4, 0.36, 0.5)), (0.75, (0.92, 0.66, 0.52)), (1.0, (1.1, 0.86, 0.66))), mixduo=0.92, glow=(0.9, 0.46, 0.09), disc=(9.0, 6.0, 2.4), hdr=1.0, htint=(1.02, 0.93, 0.92), lamp=11.0, col=(1.0, 0.655, 0.33), ang=0.03, haze=(0.95, 0.6, 0.3), dens=0.00035, exp=0.25, water=(0.36, 0.4, 0.5), gloss=(1.0, 0.84, 0.62)), morning=dict(sun_u=0.6377, off=0, gam=0.85, cam=1.45, tint=(1.08, 1.0, 0.9), sat=1.2, glow=(0.8, 0.55, 0.22), disc=(9.0, 7.5, 4.5), hdr=2.1, htint=(1.08, 1.0, 0.92), lamp=6.0, col=(1.0, 0.72, 0.42), ang=0.015, haze=(0.95, 0.84, 0.66), dens=0.00045, exp=0.12, water=(0.95, 0.95, 0.92)))

def sky(name, lamp):
    k = SKY[name]
    sc = bpy.context.scene
    w = bpy.data.worlds.get('W_' + name)
    if not w:
        w = bpy.data.worlds.new('W_' + name)
        w.use_nodes = True
        w.use_fake_user = True
        t = w.node_tree
        t.nodes.clear()
        M = lambda o, *a, **q: math_(t, o, *a, **q)
        tc = t.nodes.new('ShaderNodeTexCoord').outputs['Generated']
        s = Lay.SUN[name]

        def env(f, off=0):
            mp = t.nodes.new('ShaderNodeMapping')
            t.links.new(tc, mp.inputs[0])
            mp.inputs['Rotation'].default_value = (0, 0, math.radians(off) - (math.atan2(s[1], s[0]) - (0.5 - k['sun_u']) * 2 * math.pi))
            e = t.nodes.new('ShaderNodeTexEnvironment')
            e.image = img(f)
            t.links.new(mp.outputs[0], e.inputs[0])
            return e.outputs[0]
        g = t.nodes.new('ShaderNodeGamma')
        g.inputs[1].default_value = k['gam']
        t.links.new(env('sky_%s.jpg' % name, k['off']), g.inputs[0])
        hs = t.nodes.new('ShaderNodeHueSaturation')
        hs.inputs['Saturation'].default_value = k['sat']
        t.links.new(g.outputs[0], hs.inputs['Color'])
        c = mix(t, 1.0, hs.outputs[0], k['tint'], 'MULTIPLY')
        if 'duo' in k:
            bw = nd(t, 'ShaderNodeRGBToBW', g.outputs[0])
        l = math.sqrt(sum((a * a for a in s)))
        dt = nd(t, 'ShaderNodeVectorMath', tc, tuple((a / l for a in s)), operation='DOT_PRODUCT')
        if 'duo' in k:
            ez = nd(t, 'ShaderNodeSeparateXYZ', tc, out=2)
            f = M('MAXIMUM', mrange(t, dt, 0.45, 0.97), M('MULTIPLY', M('SUBTRACT', 1.0, mrange(t, ez, 0.02, 0.3)), 0.55))
            c = mix(t, k['mixduo'], c, mix(t, f, ramp(t, bw, *k['duo2']), ramp(t, bw, *k['duo'])))

        def addc(a, col, f):
            q = mix(t, 1.0, a, mix(t, f, (0.0, 0.0, 0.0), col), 'ADD')
            return q
        if 'glow' in k:
            c = addc(c, k['glow'], M('MULTIPLY', M('POWER', M('MAXIMUM', dt, 0.0), 14.0), 0.55))
            c = addc(c, k['glow'], M('MULTIPLY', M('POWER', M('MAXIMUM', dt, 0.0), 180.0), 1.0))
            c = addc(c, k['disc'], mrange(t, dt, math.cos(0.03), math.cos(0.017)))
        h = env('sky_%s.hdr' % name)
        cl = t.nodes.new('ShaderNodeMix')
        cl.data_type = 'RGBA'
        cl.blend_type = 'DARKEN'
        S = [q for q in cl.inputs if q.enabled]
        S[0].default_value = 1.0
        t.links.new(h, S[1])
        S[2].default_value = (6, 6, 6, 1)
        h = mix(t, 1.0, next((q for q in cl.outputs if q.enabled)), k.get('htint', k['tint']), 'MULTIPLY')
        b1 = t.nodes.new('ShaderNodeBackground')
        t.links.new(c, b1.inputs[0])
        b1.inputs[1].default_value = k['cam']
        b2 = t.nodes.new('ShaderNodeBackground')
        t.links.new(h, b2.inputs[0])
        b2.inputs[1].default_value = k['hdr']
        lp = t.nodes.new('ShaderNodeLightPath')
        o = t.nodes.new('ShaderNodeOutputWorld')
        t.links.new(mixs(t, M('MAXIMUM', lp.outputs['Is Camera Ray'], lp.outputs['Is Glossy Ray']), b2.outputs[0], b1.outputs[0]), o.inputs[0])
        w.cycles.sampling_method = 'MANUAL'
        w.cycles.sample_map_resolution = 512
    sc.world = w
    lamp.data.energy = k['lamp']
    lamp.data.color = k['col']
    lamp.data.angle = k['ang']
    g = hazegroup()
    g.nodes['HAZE'].inputs[0].default_value = (*k['haze'], 1)
    g.nodes['HAZE'].inputs[1].default_value = 0.85
    g.nodes['DENS'].outputs[0].default_value = k['dens']
    mood().nodes['WATER'].outputs[0].default_value = (*k.get('water', (1, 1, 1)), 1)
    mood().nodes['GLOSS'].outputs[0].default_value = (*k.get('gloss', (1, 1, 1)), 1)
    v = sc.view_settings
    v.view_transform = 'Khronos PBR Neutral'
    v.look = 'None'
    v.exposure = k['exp']
