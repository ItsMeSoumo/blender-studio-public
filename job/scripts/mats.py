"""Materials. All of them work in Cycles and in EEVEE. Meshes carry the vertex attributes
rest (position in the rest pose, metres), up (rest normal z), edge (0..1 on convex edges), ao (1 open .. 0 corner)."""
import bpy


class NT:
    def __init__(s, idb):
        idb.use_nodes = True
        s.t = idb.node_tree
        s.t.nodes.clear()

    def n(s, kind, ins=None, **props):
        o = s.t.nodes.new(('ShaderNode' + kind) if not kind.startswith('Node') else kind)
        for k, v in props.items():
            setattr(o, k, v)
        for k, v in (ins or {}).items():
            s.put(o.inputs[k], v)
        return o

    def put(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            s.t.links.new(v, sock)
        elif isinstance(v, bpy.types.Node):
            s.t.links.new(v.outputs[0], sock)
        elif isinstance(v, (tuple, list)) and sock.type == 'RGBA' and len(v) == 3:
            sock.default_value = (*v, 1)
        else:
            sock.default_value = v

    def m(s, op, a, b=0., c=None, clamp=False):
        o = s.n('Math', {0: a, 1: b}, operation=op, use_clamp=clamp)
        if c is not None:
            s.put(o.inputs[2], c)
        return o.outputs[0]

    def add(s, *a):
        r = a[0]
        for q in a[1:]:
            r = s.m('ADD', r, q)
        return r

    def mul(s, *a):
        r = a[0]
        for q in a[1:]:
            r = s.m('MULTIPLY', r, q)
        return r

    def inv(s, a):
        return s.m('SUBTRACT', 1., a, clamp=True)

    def step(s, x, a, b, lo=0., hi=1.):
        o = s.n('MapRange', {0: x, 1: a, 2: b, 3: lo, 4: hi}, interpolation_type='SMOOTHSTEP')
        return o.outputs[0]

    def lin(s, x, a, b, lo=0., hi=1.):
        return s.n('MapRange', {0: x, 1: a, 2: b, 3: lo, 4: hi}).outputs[0]

    def mix(s, f, a, b, mode='MIX'):
        o = s.n('Mix', data_type='RGBA', blend_type=mode)
        s.put(o.inputs[0], f)
        s.put(o.inputs[6], a)
        s.put(o.inputs[7], b)
        return o.outputs[2]

    def fmix(s, f, a, b):
        o = s.n('Mix', data_type='FLOAT')
        s.put(o.inputs[0], f)
        s.put(o.inputs[2], a)
        s.put(o.inputs[3], b)
        return o.outputs[0]

    def attr(s, name, kind='GEOMETRY', out='Fac'):
        o = s.n('Attribute', attribute_name=name, attribute_type=kind)
        return o.outputs[out]

    def noise(s, p, scale, detail=4., rough=.55, dist=0., out=0):
        o = s.n('TexNoise', {'Vector': p, 'Scale': scale, 'Detail': detail, 'Roughness': rough, 'Distortion': dist})
        return o.outputs[out]

    def map(s, p, scale=(1, 1, 1), rot=(0, 0, 0), loc=(0, 0, 0)):
        return s.n('Mapping', {'Vector': p, 'Scale': scale, 'Rotation': rot, 'Location': loc}).outputs[0]

    def bump(s, h, dist=.001, strength=1., normal=None):
        o = s.n('Bump', {'Height': h, 'Distance': dist, 'Strength': strength})
        if normal is not None:
            s.put(o.inputs['Normal'], normal)
        return o.outputs[0]

    def pbr(s, **kw):
        names = dict(col='Base Color', metal='Metallic', rough='Roughness', normal='Normal', coat='Coat Weight', coat_rough='Coat Roughness', emit='Emission Color',
                     power='Emission Strength', ior='IOR', trans='Transmission Weight', alpha='Alpha', spec='Specular IOR Level', sss='Subsurface Weight', sss_scale='Subsurface Scale', aniso='Anisotropic')
        return s.n('BsdfPrincipled', {names[k]: v for k, v in kw.items() if v is not None}).outputs[0]

    def out(s, sh):
        s.n('OutputMaterial', {0: sh})


DUST = (.30, .235, .165)


def new(name, col):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*col, 1)
    return m, NT(m)


def surf(N, seed=0.):
    """the shared fields: rest position, edge, open, dust"""
    p0 = N.attr('rest', out='Vector')
    p = N.map(p0, loc=(seed, seed * .7, seed * .3)) if seed else p0
    edge, ao, up = N.attr('edge'), N.attr('ao'), N.attr('up')
    big = N.noise(p, 9., 3.)
    fine = N.noise(p, 95., 7., .66)
    return p, edge, ao, up, big, fine


def dust_mask(N, p, ao, up, big, fine, amount=1.):
    corner = N.step(ao, .75, .18)
    top = N.mul(N.step(up, .25, 1.), N.step(N.noise(p, 26., 5., .7), .36, .72), .62)
    streak = N.noise(N.map(p, (70, 70, 5)), 1., 4., .6)       # dirt that ran down
    run = N.mul(N.step(streak, .56, .74), .30, N.step(up, .5, -.1))
    d = N.add(N.mul(corner, N.lin(fine, .3, .7, .55, 1.)), top, run)
    return N.m('MULTIPLY', d, amount, clamp=True)


def paint(name, col, wear=1., seed=0., dust=1., gloss=.34, stripe=None, metal=(.42, .40, .38), rust=.5, primer=(.55, .52, .47)):
    """enamel paint on steel: chips with a primer edge, fine scratches, faded areas, dust. stripe=(colour, z0, z1, scale): worn diagonal warning stripe between two rest heights"""
    m, N = new(name, col)
    p, edge, ao, up, big, fine = surf(N, seed)
    p0 = N.attr('rest', out='Vector')
    sep = N.n('SeparateXYZ', {0: p0})
    # colour of the paint itself
    dark = tuple(c * .72 for c in col)
    pale = tuple(min(1., c * .72 + .24) for c in col)
    c = N.mix(N.step(big, .35, .7), col, dark)
    c = N.mix(N.mul(N.step(N.noise(p, 22., 5., .65), .5, .8), .40), c, pale)
    if stripe:
        sc, z0, z1, k, sc2 = stripe
        ang = N.m('ARCTAN2', sep.outputs[0], N.m('MULTIPLY', sep.outputs[1], -1.))
        q = N.m('FRACT', N.add(N.mul(ang, k), N.mul(sep.outputs[2], 14.)))
        dia = N.step(N.m('ABSOLUTE', N.m('SUBTRACT', q, .5)), .245, .255)
        band = N.mul(N.step(sep.outputs[2], z0 - .0004, z0 + .0004), N.step(sep.outputs[2], z1 + .0004, z1 - .0004))
        gone = N.step(N.add(N.mul(N.noise(p, 34., 7., .7), 1.), N.mul(big, .75), N.mul(edge, .3)), .92, 1.00)
        keep = N.mul(band, N.inv(gone))
        c = N.mix(keep, c, N.mix(dia, sc, sc2))
    # chips
    f = N.add(N.mul(edge, .46 * wear), N.mul(N.m('SUBTRACT', fine, .5), 1.05), N.mul(N.m('SUBTRACT', big, .5), .55), N.mul(N.m('SUBTRACT', N.noise(p, 330., 3., .6), .5), .22))
    chip = N.step(f, .335, .35)
    prim = N.step(f, .285, .30)
    # scratches: thin lines from stretched noise
    scr = None
    for r, s in (((.5, .3, .9), (9, 230, 230)), ((-.7, .9, .2), (210, 210, 7))):
        q = N.noise(N.map(p, s, r), 1., 1., .5)
        line = N.step(N.m('ABSOLUTE', N.m('SUBTRACT', q, .5)), .010, .003)
        line = N.mul(line, N.step(N.noise(p, 17., 2.), .56, .66))
        scr = line if scr is None else N.m('MAXIMUM', scr, line)
    scr = N.mul(scr, N.inv(prim))
    d = dust_mask(N, p, ao, up, big, fine, dust)
    rusty = N.mul(N.step(N.noise(p, 60., 5., .7), .47, .62), rust)
    met = N.mix(rusty, metal, (.16, .055, .022))
    c = N.mix(N.mul(scr, .55), c, pale)
    c = N.mix(prim, c, primer)
    c = N.mix(chip, c, met)
    c = N.mix(N.mul(d, .78), c, DUST)
    c = N.mix(N.mul(N.step(ao, .55, .05), .7), c, (.02, .016, .012))
    ro = N.fmix(N.step(fine, .3, .7), gloss - .07, gloss + .12)
    ro = N.fmix(prim, ro, .7)
    ro = N.fmix(chip, ro, N.fmix(rusty, .36, .8))
    ro = N.fmix(d, ro, .92)
    h = N.add(N.mul(prim, -.35), N.mul(chip, -.65), N.mul(scr, -.3), N.mul(N.noise(p, 420., 2.), .10), N.mul(N.noise(p, 30., 2.), .5))
    solid = N.mul(N.inv(prim), N.inv(d))
    N.out(N.pbr(col=c, metal=N.mul(chip, N.inv(rusty), N.inv(N.mul(d, .8))), rough=ro, normal=N.bump(h, .00045, .8), coat=N.mul(solid, .5), coat_rough=.12))
    return m


def metal(name, col=(.62, .60, .57), rough=.32, seed=0., dust=.8, brush=(1, 1, 1), dark=.5):
    """worn aluminium or steel; brush = stretch of the brushing"""
    m, N = new(name, col)
    p, edge, ao, up, big, fine = surf(N, seed)
    br = N.noise(N.map(p, tuple(b * 260 for b in brush)), 1., 3., .7)
    d = dust_mask(N, p, ao, up, big, fine, dust)
    c = N.mix(N.mul(N.step(N.noise(p, 40., 6., .7), .42, .7), dark), col, tuple(x * .42 for x in col))
    c = N.mix(N.mul(edge, .6), c, tuple(min(1, x * 1.35) for x in col))
    c = N.mix(N.mul(d, .7), c, tuple(x * .55 for x in DUST))
    c = N.mix(N.mul(N.step(ao, .6, .08), .85), c, (.012, .010, .008))
    ro = N.add(rough, N.mul(N.m('SUBTRACT', br, .5), .30), N.mul(N.step(fine, .4, .7), .13), N.mul(d, .4))
    N.out(N.pbr(col=c, metal=N.lin(d, 0, 1, 1., .35), rough=ro, normal=N.bump(N.add(N.mul(br, .5), N.mul(fine, .5)), .00018, .6)))
    return m


def rubber(name, col=(.022, .022, .024), seed=0., dust=1., rough=.62):
    m, N = new(name, col)
    p, edge, ao, up, big, fine = surf(N, seed)
    d = dust_mask(N, p, N.lin(ao, 0, 1, .35, 1.), up, big, fine, dust)
    c = N.mix(N.mul(edge, N.step(fine, .35, .65), .8), col, tuple(min(1, x * 2.4 + .035) for x in col))
    c = N.mix(N.mul(N.step(N.noise(p, 30., 6., .7), .48, .75), .5), c, tuple(x + .04 for x in col))
    c = N.mix(N.mul(d, .5), c, tuple(x * .75 for x in DUST))
    N.out(N.pbr(col=c, rough=N.fmix(d, N.fmix(fine, rough - .15, rough + .15), .95), normal=N.bump(fine, .0003, .5)))
    return m


def eyeball(name='eyeball'):
    """old opal glass: warm white, dirt towards the rim, very fine crackle"""
    m, N = new(name, (.86, .83, .76))
    p = N.attr('rest', out='Vector')
    rim = N.attr('rim')         # 0 at the iris, 1 at the equator
    big, fine = N.noise(p, 30., 5., .65), N.noise(p, 240., 4., .6)
    c = N.mix(N.mul(N.step(rim, .35, 1.), .55), (.88, .86, .80), (.52, .40, .26))
    c = N.mix(N.mul(N.step(big, .5, .78), .22), c, (.60, .50, .38))
    c = N.mix(N.mul(N.step(fine, .60, .72), .16), c, (.35, .27, .2))
    c = N.mix(N.step(rim, .10, .0), c, (.12, .10, .085))
    N.out(N.pbr(col=c, rough=N.lin(big, .3, .7, .10, .24), coat=1., coat_rough=.03, sss=.0, normal=N.bump(big, .0004, .35)))
    return m


def iris(name='iris', col=(1., .50, .06), deep=(.42, .09, .008)):
    """metal shutter blades with a warm lamp behind them. attributes: blade (0..1 over a blade), rad (0 pupil .. 1 outside)"""
    m, N = new(name, col)
    b, r = N.attr('blade'), N.attr('rad')
    p = N.attr('rest', out='Vector')
    ob = N.attr('glow', 'OBJECT')
    c = N.mix(N.m('POWER', r, .8, clamp=True), col, deep)
    c = N.mix(N.mul(N.step(b, .62, 1.), .75), c, tuple(x * .25 for x in deep))
    c = N.mix(N.mul(N.step(b, .0, .10, 1., 0.), .75), c, (1., .80, .38))
    fine = N.noise(p, 500., 4., .7)
    c = N.mix(N.mul(N.step(fine, .5, .7), .25), c, (.25, .08, .01))
    glow = N.mul(ob, N.add(N.mul(N.step(r, .9, .0), 1.3), .25), N.lin(b, 0, 1, 1.2, .35))
    N.out(N.pbr(col=c, metal=.55, rough=.30, emit=c, power=glow))
    return m


def pupil(name='pupil'):
    m, N = new(name, (0, 0, 0))
    N.out(N.pbr(col=(.0015, .0015, .002), rough=.12, spec=.35))
    return m


def cornea(name='cornea', tint=(1, 1, 1), power=1.):
    """clear dome: only the reflection, no refraction, no shadow"""
    m, N = new(name, (1, 1, 1))
    fr = N.n('Fresnel', {'IOR': 1.5}).outputs[0]
    lp = N.n('LightPath')
    f = N.mul(N.m('MULTIPLY', N.add(N.mul(fr, 1.15), .012), power, clamp=True), N.inv(lp.outputs['Is Shadow Ray']))
    p = N.attr('rest', out='Vector')
    ro = N.lin(N.noise(p, 60., 5., .7), .4, .75, .02, .10)
    g = N.n('BsdfGlossy', {'Color': (1, 1, 1), 'Roughness': ro})
    t = N.n('BsdfTransparent', {0: tint})
    N.out(N.n('MixShader', {0: f, 1: t, 2: g}))
    m.surface_render_method = 'BLENDED'
    m.use_transparent_shadow = True
    return m


def lamp(name, on, off, prop='on', power=8.):
    """a lamp whose power follows a custom property of its object"""
    m, N = new(name, on)
    v = N.attr(prop, 'OBJECT')
    N.out(N.pbr(col=N.mix(v, off, on), rough=.25, emit=on, power=N.mul(v, power)))
    return m


def simple(name, col, rough=.5, metal_=0., emit=0., coat=0.):
    m, N = new(name, col)
    N.out(N.pbr(col=col, rough=rough, metal=metal_, emit=col, power=emit, coat=coat))
    return m


def battery(name):
    """five cells: red at 1 %, amber, green at 100 %. Object properties battery (0..1) and lamp (0..1, for blinking)"""
    m, N = new(name, (1, .1, .02))
    b, l, c = N.attr('battery', 'OBJECT'), N.attr('lamp', 'OBJECT'), N.attr('cell')
    lit = N.mul(N.step(N.m('SUBTRACT', b, c), -.02, .03), l)
    col = N.mix(N.step(b, .15, .5), (1., .015, .006), (1., .42, .01)); col = N.mix(N.step(b, .5, .9), col, (.03, 1., .10))
    N.out(N.pbr(col=N.mix(lit, (.05, .055, .055), col), rough=.35, emit=col, power=N.mul(lit, 7.)))
    return m
