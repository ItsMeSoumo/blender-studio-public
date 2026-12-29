"""props.py : phone, crab, dry bag, power bank (metres). Every part is built by a script, no download is needed.
In a scene script:   import props; props.load()            appends the collections PHONE, CRAB, BAG, POWERBANK from props.blend (root empties of the same name + _ROOT: move those)
   props.screen(state, t)   picture on the phone, t = seconds since the state began (call it for every frame)
   props.crab(t, mode, frame)   keys for the crab rig   |  props.bank(state)  'off' or 'on'
Build again:   bash ../../_shared/bl.sh props.py build"""
import bpy, bmesh, os, sys, json, math, random
from mathutils import Vector, Matrix, Euler, noise
D = os.path.dirname(os.path.abspath(__file__)); MM = .001; pi = math.pi
if D not in sys.path: sys.path.insert(0, D)
NAMES = ['PHONE', 'CRAB', 'BAG', 'POWERBANK']
def load(names=NAMES, scene=None):
    """append from props.blend and link to the scene; returns {name: root empty}"""
    have = [n for n in names if n not in bpy.data.collections]
    if have:
        with bpy.data.libraries.load(D + '/props.blend') as (a, b): b.collections = [n for n in have if n in a.collections]
    S = scene or bpy.context.scene
    for n in names:
        c = bpy.data.collections.get(n)
        if c and c.name not in S.collection.children: S.collection.children.link(c)
    return {n: bpy.data.objects.get(n + '_ROOT') for n in names}
# ---------- tools
def coll(name):
    c = bpy.data.collections.get(name)
    if c:
        for o in list(c.all_objects): bpy.data.objects.remove(o, do_unlink=True)
    else: c = bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(c)
    r = bpy.data.objects.new(name + '_ROOT', None); r.empty_display_size = .03; c.objects.link(r); return c, r
def add(c, root, name, verts, faces, mat=None, smooth=True, uv=None, attr=None, sharp=None):
    m = bpy.data.meshes.new(name); m.from_pydata([tuple(v) for v in verts], [], faces); m.validate(); m.update()
    if smooth: m.shade_smooth()
    if uv:
        l = m.uv_layers.new(name='UV'); [setattr(l.data[i], 'uv', uv(m.vertices[lp.vertex_index].co)) for i, lp in enumerate(m.loops)]
    for k, v in (attr or {}).items(): a = m.attributes.new(k, 'FLOAT', 'POINT'); a.data.foreach_set('value', v)
    if sharp: m.set_sharp_from_angle(angle=math.radians(sharp))
    o = bpy.data.objects.new(name, m); c.objects.link(o); o.parent = root
    if mat: m.materials.append(mat)
    return o
def rr(w, h, r, n=8, cx=0, cy=0):
    """rounded rectangle, counter clockwise"""
    r = max(1e-6, min(r, w / 2, h / 2)); return [(cx + sx * (w / 2 - r) + r * math.cos(a0 + pi / 2 * i / n), cy + sy * (h / 2 - r) + r * math.sin(a0 + pi / 2 * i / n)) for sx, sy, a0 in ((1, -1, -pi / 2), (1, 1, 0), (-1, 1, pi / 2), (-1, -1, pi)) for i in range(n + 1)]
def loft(w, h, r, prof, n=8, cx=0, cy=0, cap0=False, cap1=False, wear=None):
    """prof = [(inset, z, wear)], outside bottom -> top"""
    V, Fc, A = [], [], []
    for p in prof: q = rr(w - 2 * p[0], h - 2 * p[0], max(r - p[0], .02 * MM), n, cx, cy); V += [(x, y, p[1]) for x, y in q]; A += [p[2] if len(p) > 2 else 0] * len(q)
    k = 4 * (n + 1)
    for j in range(len(prof) - 1): Fc += [(j * k + i, j * k + (i + 1) % k, (j + 1) * k + (i + 1) % k, (j + 1) * k + i) for i in range(k)]
    if cap0: Fc.append(tuple(range(k))[::-1])
    if cap1: Fc.append(tuple((len(prof) - 1) * k + i for i in range(k)))
    return V, Fc, A
def lathe(prof, n=32, c=(0, 0, 0), cap0=False, cap1=False):
    V = [(c[0] + r * math.cos(2 * pi * i / n), c[1] + r * math.sin(2 * pi * i / n), c[2] + z) for r, z in prof for i in range(n)]; Fc = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(prof) - 1) for i in range(n)]
    if cap0: Fc.append(tuple(range(n))[::-1])
    if cap1: Fc.append(tuple((len(prof) - 1) * n + i for i in range(n)))
    return V, Fc
def join(parts):
    V, Fc = [], []
    for v, f in parts: k = len(V); V += list(v); Fc += [tuple(i + k for i in q) for q in f]
    return V, Fc
class N:                                                       # short node building
    def __init__(s, name, view=(.5, .5, .5), rough=.5, metal=0):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True; s.m, s.t = m, m.node_tree; s.t.nodes.clear(); s.out = s('OutputMaterial'); m.diffuse_color = (*view, 1); m.roughness = rough; m.metallic = metal
    def __call__(s, k, inp=None, **kw):
        n = s.t.nodes.new('ShaderNode' + k); [setattr(n, a, b) for a, b in kw.items()]
        for a, b in (inp or {}).items():
            q = n.inputs[a]
            if isinstance(b, bpy.types.NodeSocket): s.t.links.new(b, q)
            else: q.default_value = ((*b, 1) if isinstance(b, tuple) and len(b) == 3 else (b, b, b, 1) if isinstance(b, (int, float)) else b) if q.type == 'RGBA' else b
        return n
    def mix(s, f, a, b): n = s('MixRGB', {0: f, 1: a, 2: b}); return n.outputs[0]
    def math(s, op, a, b=0.0, c=0.0, clamp=False): return s('Math', {0: a, 1: b, 2: c}, operation=op, use_clamp=clamp).outputs[0]
    def ramp(s, f, stops):
        n = s('ValToRGB', {0: f}); e = n.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for q, (p, c) in zip(e, stops): q.position = p; q.color = (c, c, c, 1) if not isinstance(c, tuple) else (*c, 1)
        return n.outputs[0]
    def noise(s, scale, detail=4, rough=.55, vec=None, col=False): n = s('TexNoise', {'Scale': scale, 'Detail': detail, 'Roughness': rough, **({'Vector': vec} if vec else {})}); return n.outputs[1 if col else 0]
    def img(s, f, data=False, vec=None, label=None):
        i = bpy.data.images.load(D + '/' + f, check_existing=True); i.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; n = s('TexImage', {'Vector': vec} if vec else {}, image=i, extension='EXTEND')
        if label: n.name = n.label = label
        return n.outputs[0]
    def bump(s, h, dist, k=1.0, nor=None): return s('Bump', {'Height': h, 'Distance': dist, 'Strength': k, **({'Normal': nor} if nor else {})}).outputs[0]
    def bsdf(s, **kw): return s('BsdfPrincipled', {k.replace('_', ' '): v for k, v in kw.items()}).outputs[0]
    def end(s, shader, disp=None): s.t.links.new(shader, s.out.inputs[0]); return s.m
    def attr(s, name): return s('Attribute', attribute_name=name).outputs[2]
    def obj(s): return s('TexCoord').outputs[3]
def worn_metal(name, base, bare, r0=.34, scale=1.0):
    n = N(name, base, .4, .8); P = n.obj(); a = n.noise(420 * scale, 6, .6, P); b = n.noise(90 * scale, 4, .6, P); w = n.math('MULTIPLY_ADD', n.attr('wear'), .62, n.math('ADD', n.math('MULTIPLY', a, .34), n.math('MULTIPLY', b, .42))); k = n.ramp(w, [(.62, 0.), (.70, 1.)])
    mp = n('Mapping', {'Vector': P, 'Scale': (1, .06, 1.6)}).outputs[0]; s = n.noise(3200 * scale, 2, .5, mp); r = n.math('ADD', r0, n.math('MULTIPLY', n.math('SUBTRACT', b, .5), .35)); r = n.math('ADD', r, n.math('MULTIPLY', s, .10))
    return n.end(n.bsdf(Base_Color=n.mix(k, base, bare), Metallic=n.mix(k, .75, 1.), Roughness=n.mix(k, r, .27), Normal=n.bump(k, .00005, .5, n.bump(a, .00006, .35))))
def sand_mat():
    n = N('SAND_GRAINS', (.78, .62, .42)); c = n.ramp(n.attr('rnd'), [(0, (.30, .17, .08)), (.25, (.62, .42, .22)), (.6, (.80, .62, .40)), (.9, (.90, .82, .68)), (1, (.95, .93, .88))]); return n.end(n.bsdf(Base_Color=c, Roughness=.42, Subsurface_Weight=.15, Subsurface_Scale=.0003, Subsurface_Radius=(1., .7, .4)))
def grains(c, root, name, pts, rnd=None):
    """pts = [(xyz, normal, size)] small broken stones, one mesh"""
    rnd = rnd or random.Random(3); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1); B = [v.co.copy() for v in bm.verts]; Q = [tuple(v.index for v in f.verts) for f in bm.faces]; bm.free(); V, Fc, A = [], [], []
    for p, nn, s in pts:
        R = Euler([rnd.uniform(0, 6.3) for _ in range(3)]).to_matrix(); k = len(V); sc = Vector([rnd.uniform(.65, 1.1) for _ in range(3)]); h = rnd.random()
        for b in B: q = R @ Vector((b.x * sc.x, b.y * sc.y, b.z * sc.z)); V.append(Vector(p) + (q * rnd.uniform(.86, 1.1) + Vector(nn) * .55) * s); A.append(h)
        Fc += [tuple(i + k for i in f) for f in Q]
    return add(c, root, name, V, Fc, sand_mat(), smooth=False, attr={'rnd': A})
# ---------- PHONE
SCR_W, SCR_H, SCR_Y, SCR_Z = 64.1 * MM, 113.96 * MM, 2 * MM, 8.12 * MM
SCREEN_GAIN = .92                                              # emission strength of the picture; set for the exposure of the scene (props.gain)
BUTTONS = dict(call=(360, 1112), red_left=(185, 1010), green_right=(535, 1010), red=(360, 1064), red_hold=(360, 1170), battery=(620, 56), battery_tile=(528, 830), signal_tile=(192, 830))   # pixels in the 720 x 1280 picture
def spot(name):
    """place of a button in the metres of PHONE_ROOT (on top of the glass): for the thumb"""
    x, y = BUTTONS[name] if isinstance(name, str) else name; return Vector(((x / 720 - .5) * SCR_W, SCR_Y + (.5 - y / 1280) * SCR_H, 9 * MM))
def glass_mat():
    n = N('PHONE_GLASS', (.75, .85, .95), .08); n.m.diffuse_color = (.8, .9, 1, .12); uv = n('TexCoord').outputs[2]; m = n.img('tex/crack_m.png', True, uv); s = n.img('tex/smear.jpg', True, uv); nor = n('NormalMap', {'Color': n.img('tex/crack_n.png', True, uv), 'Strength': 1.0}, uv_map='UV').outputs[0]
    fr = n('Math', {0: n('Fresnel', {'IOR': 1.5, 'Normal': nor}).outputs[0], 1: 1.0}, operation='MULTIPLY', use_clamp=True); fr.name = fr.label = 'MIRROR'; fr = fr.outputs[0]; sm = n.math('MULTIPLY', s, .33)
    clear = n('BsdfTransparent', {0: (.97, .98, .98)}).outputs[0]; glo = n('BsdfAnisotropic', {'Color': (1, 1, 1), 'Roughness': n.math('ADD', .022, sm), 'Normal': nor}).outputs[0]
    g = n('MixShader', {0: fr, 1: clear, 2: glo}).outputs[0]
    veil = n('BsdfDiffuse', {'Color': (.8, .78, .74)}).outputs[0]; g = n('MixShader', {0: n.math('MULTIPLY', s, .045), 1: g, 2: veil}).outputs[0]
    line = n.bsdf(Base_Color=(.86, .93, .95), Roughness=.22, Specular_IOR_Level=.9, Normal=nor); return n.end(n('MixShader', {0: n.math('MULTIPLY', m, .62, clamp=True), 1: g, 2: line}).outputs[0])
def phone():
    c, R = coll('PHONE'); rnd = random.Random(5); W, H, r = 74 * MM, 152 * MM, 10.5 * MM; z = lambda *p: [(a * MM, b * MM, *q) for a, b, *q in p]
    metal = worn_metal('PHONE_METAL', (.075, .08, .09), (.62, .60, .57))
    V, Fc, A = loft(W, H, r, z((1.75, .30, .1), (1.45, .22, .6), (1.1, .28, 1), (.45, .75, .8), (.1, 1.55, .25), (0, 2.6, 0), (0, 6.7, 0), (.1, 7.5, .25), (.38, 8.2, .8), (.75, 8.62, 1), (1.0, 8.66, .8), (1.08, 8.4, .1), (1.08, 7.9, 0)), 10)
    rn = random.Random(2); V = [Vector(v) + Vector(v).normalized() * (-.00009 * max(0, noise.noise(Vector(v) * 160) - .25) * a * 6) for v, a in zip(V, A)]; frame = add(c, R, 'PHONE_frame', V, Fc, metal, attr={'wear': A})
    # back shell: matte plastic, a little domed, worn
    n = N('PHONE_BACK', (.10, .16, .20), .5); P = n.obj(); a = n.noise(300, 5, .6, P); w = n.math('MULTIPLY_ADD', n.attr('wear'), .5, n.math('MULTIPLY', a, .62)); k = n.ramp(w, [(.60, 0.), (.72, 1.)]); scr = lambda r, k, a, b: n.ramp(n('TexNoise', {'Vector': n('Mapping', {'Vector': n('Mapping', {'Vector': P, 'Rotation': (0, 0, r)}).outputs[0], 'Scale': (1, .03, 1)}).outputs[0], 'Scale': k, 'Detail': 2}).outputs[0], [(a, 0.), (b, 1.)]); pat = n.ramp(n.noise(45, 3, .6, P), [(.46, 0.), (.60, 1.)]); sc = n.math('MULTIPLY', pat, n.math('MAXIMUM', scr(.5, 1500., .66, .72), n.math('MAXIMUM', scr(-.9, 1900., .67, .73), scr(1.9, 1200., .67, .74))))
    back = n.end(n.bsdf(Base_Color=n.mix(n.math('MULTIPLY', sc, .35), n.mix(k, (.022, .058, .078), (.16, .18, .18)), (.35, .38, .38)), Roughness=n.math('ADD', .36, n.math('MULTIPLY', a, .22)), Coat_Weight=.15, Normal=n.bump(n.noise(5200, 2, .5, P), .00002, .5)))
    V, Fc, A = loft(W, H, r, z((1.85, .42, .9), (2.0, .25, 1), (2.8, .12, .5), (6, .03, .1), (14, 0, 0)), 10); k0 = 4 * 11; Fc = [f[::-1] for f in Fc] + [tuple(range(4 * k0, 5 * k0))[::-1]]; add(c, R, 'PHONE_back', V, Fc, back, attr={'wear': A})
    black = N('PHONE_BLACK', (.012, .012, .014), .3); black = black.end(black.bsdf(Base_Color=(.006, .006, .007), Roughness=.32)); dark = N('PHONE_HOLE', (.004, .004, .004)); dark = dark.end(dark.bsdf(Base_Color=(.002, .002, .002), Roughness=.6))
    V, Fc, _ = loft(W - 2.1 * MM, H - 2.1 * MM, r - 1 * MM, z((0, 8.02), (.5, 8.05)), 10, cap1=True); add(c, R, 'PHONE_bezel', V, Fc, black, smooth=False)
    # picture
    n = N('PHONE_SCREEN', (.1, .1, .1)); n.img('tex/screen/home_nosignal_000.jpg', label='SCREEN_IMG'); im = n.t.nodes['SCREEN_IMG']; n.t.nodes.active = im; e = n('Emission', {'Color': im.outputs[0], 'Strength': SCREEN_GAIN}); e.name = e.label = 'SCREEN_EMIT'; lit = n.end(e.outputs[0])
    x, y = SCR_W / 2, SCR_H / 2; add(c, R, 'PHONE_screen', [(-x, SCR_Y - y, SCR_Z), (x, SCR_Y - y, SCR_Z), (x, SCR_Y + y, SCR_Z), (-x, SCR_Y + y, SCR_Z)], [(0, 1, 2, 3)], lit, uv=lambda v: ((v.x + x) / SCR_W, (v.y - SCR_Y + y) / SCR_H), smooth=False)
    # glass with a rounded edge
    V, Fc, _ = loft(W - 2.24 * MM, H - 2.24 * MM, r - 1.12 * MM, z((0, 8.1), (0, 8.55), (.12, 8.8), (.38, 8.94), (.8, 9.0), (1.6, 9.0)), 12, cap1=True); g = add(c, R, 'PHONE_glass', V, Fc, glass_mat(), uv=lambda v: (v.x / W + .5, v.y / H + .5)); g.visible_shadow = False
    # home button, ear slot, camera
    V, Fc = lathe([(6.1 * MM, 8.95 * MM), (6.05 * MM, 9.10 * MM), (5.8 * MM, 9.15 * MM), (5.5 * MM, 9.08 * MM), (5.45 * MM, 8.95 * MM)], 64, (0, -65.6 * MM, 0)); add(c, R, 'PHONE_home_ring', V, Fc, metal, attr={'wear': [.75] * len(V)})
    n = N('PHONE_BUTTON', (.02, .02, .024), .2); btn = n.end(n.bsdf(Base_Color=(.012, .012, .014), Roughness=n.math('ADD', .14, n.math('MULTIPLY', n.noise(500, 4, .6, n.obj()), .22)), Coat_Weight=.4)); V, Fc = lathe([(5.42 * MM, 8.95 * MM), (5.35 * MM, 9.04 * MM), (4.6 * MM, 9.03 * MM), (3 * MM, 8.98 * MM), (.8 * MM, 8.95 * MM)], 64, (0, -65.6 * MM, 0), cap1=True); add(c, R, 'PHONE_home', V, Fc, btn)
    V, Fc, A = loft(13 * MM, 2.3 * MM, 1.15 * MM, z((0, 8.98), (0, 9.05), (.18, 9.08), (.34, 9.04), (.36, 9.006)), 8, 0, 68 * MM); add(c, R, 'PHONE_ear_rim', V, Fc, metal, attr={'wear': [.4] * len(V)}); V, Fc, _ = loft(12.4 * MM, 1.7 * MM, .85 * MM, z((0, 9.006), (0, 9.008)), 8, 0, 68 * MM, cap1=True); add(c, R, 'PHONE_ear', V, Fc, dark)
    V, Fc = join([lathe([(.20 * MM, 9.008 * MM), (.17 * MM, 9.02 * MM)], 8, ((-5.5 + .55 * i + (.27 if j % 2 else 0)) * MM, (67.55 + .45 * j) * MM, 0), cap1=True) for i in range(21) for j in range(3)]); add(c, R, 'PHONE_ear_mesh', V, Fc, metal, attr={'wear': [.3] * len(V)})
    lens = N('PHONE_LENS', (.02, .03, .08), .05); lens = lens.end(lens.bsdf(Base_Color=(.004, .007, .03), Roughness=.04, Coat_Weight=1., Coat_Roughness=.02)); V, Fc = lathe([(1.5 * MM, 8.15 * MM), (1.2 * MM, 8.2 * MM), (.6 * MM, 8.4 * MM), (.2 * MM, 8.45 * MM)], 32, (12.5 * MM, 68 * MM, 0), cap1=True); add(c, R, 'PHONE_front_cam', V, Fc, lens)
    # back camera and lamp
    V, Fc = lathe([(5.6 * MM, .1 * MM), (5.5 * MM, -.55 * MM), (5.1 * MM, -.75 * MM), (4.3 * MM, -.75 * MM), (4.1 * MM, -.5 * MM)], 48, (-23 * MM, 62 * MM, 0)); add(c, R, 'PHONE_cam_ring', V, [f[::-1] for f in Fc], metal, attr={'wear': [.8] * len(V)}); V, Fc = lathe([(4.15 * MM, -.5 * MM), (2.6 * MM, -.52 * MM), (2.4 * MM, -.3 * MM), (1.2 * MM, -.42 * MM), (.3 * MM, -.45 * MM)], 48, (-23 * MM, 62 * MM, 0), cap1=True); add(c, R, 'PHONE_cam_lens', V, [f[::-1] for f in Fc], lens)
    n = N('PHONE_LAMP', (.9, .85, .6), .2); lamp = n.end(n.bsdf(Base_Color=(.85, .78, .5), Roughness=.2)); V, Fc = lathe([(2 * MM, .1 * MM), (1.9 * MM, -.1 * MM), (1 * MM, -.16 * MM)], 24, (-12.5 * MM, 62 * MM, 0), cap1=True); add(c, R, 'PHONE_lamp', V, [f[::-1] for f in Fc], lamp)
    # side buttons (rounded bars through the frame), port, holes, antenna lines
    def bar(name, side, y, L):
        V, Fc, A = loft(2.6 * MM, L * MM, 1.25 * MM, z((0, 0, .1), (0, .55, .5), (.22, .8, 1), (.7, .85, .4)), 6, cap1=True); M = Matrix.Translation((side * 36.95 * MM, y * MM, 4.5 * MM)) @ Matrix.Rotation(side * pi / 2, 4, 'Y'); add(c, R, name, [M @ Vector(v) for v in V], Fc, metal, attr={'wear': A})
    bar('PHONE_volume', -1, 34, 27); bar('PHONE_power', 1, 44, 12)
    def hole(name, x, side, w, h, mat=dark):
        V, Fc, _ = loft(w * MM, h * MM, h / 2 * MM, z((0, 0), (0, .03)), 6, cap1=True); M = Matrix.Translation((x * MM, side * 76.0 * MM, 4.5 * MM)) @ Matrix.Rotation(-side * pi / 2, 4, 'X'); return [M @ Vector(v) for v in V], Fc
    V, Fc = join([hole('', 0, -1, 9, 3), hole('', 20, 1, 3.6, 3.6)] + [hole('', s * (10 + 2.6 * i), -1, 1.5, 1.5) for s in (-1, 1) for i in range(5)]); add(c, R, 'PHONE_holes', V, Fc, dark)
    # sand: on the glass edge, round the button, in the corners, a few in the middle; none on the battery sign
    pts = []; top = Vector((0, 0, 1))
    for i in range(230):
        u = rnd.random(); s = (rnd.random() ** 2.2 * .24 + .07) * MM
        if u < .55: e = rnd.random(); x, y = (rnd.choice([-1, 1]) * (35.2 - abs(rnd.gauss(0, 1.6))), rnd.uniform(-70, 60)) if e < .6 else (rnd.uniform(-32, 32), -72.5 + abs(rnd.gauss(0, 3)))
        elif u < .75: a, q = rnd.uniform(0, 6.3), 6.3 + abs(rnd.gauss(0, .5)); x, y = q * math.cos(a), -65.6 + q * math.sin(a)
        elif u < .9: x, y = rnd.gauss(22, 7), rnd.gauss(-58, 8)
        else: x, y = rnd.uniform(-30, 30), rnd.uniform(-50, 40)
        x = max(-35.3, min(35.3, x)); y = max(-73.5, min(73, y)); pts.append(((x * MM, y * MM, 9 * MM), top, s))
    for i in range(70): x, y = rnd.uniform(-33, 33), rnd.choice([-1, 1]) * 73.9; pts.append(((x * MM, y * MM, 8.75 * MM), top, (rnd.random() ** 2 * .16 + .07) * MM))
    grains(c, R, 'PHONE_sand', pts, rnd); return R
_idx = None
def screen(state, t=0.0):
    """shows the picture of `state` at t seconds after the state began. incoming repeats every second. Returns the file name."""
    global _idx; _idx = _idx or json.load(open(D + '/tex/screen/index.json')); L = _idx[state]; t = max(0, t) % 1.0 if state == 'incoming' else max(0, t)
    f = [n for s, n in L if s <= t + 1e-4][-1]; im = bpy.data.images.load(D + '/tex/screen/' + f, check_existing=True); m = bpy.data.materials['PHONE_SCREEN']; m.node_tree.nodes['SCREEN_IMG'].image = im
    for i in list(bpy.data.images):                            # keep the memory small
        if i.name.endswith('.jpg') and i is not im and i.filepath.replace('\\', '/').rsplit('/', 2)[-2:-1] == ['screen'] and i.users == 0: bpy.data.images.remove(i)
    return f
def mirror(k=1.0):
    """strength of the reflection in the phone glass: 1 = real glass (about 4 % straight on), 4 to 6 = film cheat for the face in the dead screen"""
    bpy.data.materials['PHONE_GLASS'].node_tree.nodes['MIRROR'].inputs[1].default_value = k
def gain(k): bpy.data.materials['PHONE_SCREEN'].node_tree.nodes['SCREEN_EMIT'].inputs[1].default_value = k
# ---------- CRAB (crab_rig.py)
def crab(t, mode='idle', frame=None, blend=None, ground=None, spread=1.0, **kw):
    """pose of the crab at t seconds. modes idle, look_up, dance, offended, stare. frame = number: writes keys there.
    dance: t = film time (first beat layout.MUSIC0, or beat0=, bpm=). offended: start = film time where the dance stopped. blend = (mode2, t2, w): mixes in w (0..1) of a second pose.
    ground(x, y) -> z (metres, space of CRAB_ROOT) for feet on a round thing, spread < 1 pulls the feet in."""
    import crab_rig as C; p = C.pose(mode, t, **kw)
    if blend: p = C.mix(p, C.pose(blend[0], blend[1], **(blend[3] if len(blend) > 3 else {})), blend[2])
    C.apply(p, frame, ground, spread); return p
def crab_build():
    import crab_rig as C; return C.build(sys.modules[__name__])
# ---------- POWERBANK  (held like the phone: origin in the middle of the back, face +Z, top +Y)
BANK = dict(button=(0, -40 * MM, 22.6 * MM), display=(0, 26 * MM, 22 * MM), led=.78)
def rubber_mat():
    n = N('BANK_RUBBER', (.95, .50, .03), .6); P = n.obj(); a = n.noise(220, 5, .6, P); w = n.math('MULTIPLY_ADD', n.attr('wear'), .35, n.math('MULTIPLY', a, .7)); dirt = n.ramp(w, [(.52, 0.), (.68, 1.)])
    return n.end(n.bsdf(Base_Color=n.mix(n.math('MULTIPLY', dirt, .6), (.92, .33, .010), (.42, .20, .05)), Roughness=n.math('ADD', .42, n.math('MULTIPLY', a, .25)), Coat_Weight=.35, Coat_Roughness=.18, Normal=n.bump(n.noise(3500, 2, .5, P), .00005, .6)))
def tube(pts, r, n=12, cap=True):
    """round tube through points"""
    P = [Vector(p) for p in pts]; V, Fc = [], []; T = [(P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized() for i in range(len(P))]; u = T[0].orthogonal().normalized()
    for p, t in zip(P, T): u = (u - t * u.dot(t)).normalized(); w = t.cross(u); V += [p + (u * math.cos(2 * pi * i / n) + w * math.sin(2 * pi * i / n)) * r for i in range(n)]
    Fc = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(P) - 1) for i in range(n)]
    if cap: Fc += [tuple(range(n))[::-1], tuple((len(P) - 1) * n + i for i in range(n))]
    return V, Fc
def smooth_line(pts, k=12):
    """Catmull-Rom through points"""
    P = [Vector(p) for p in pts]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; o = []
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]): o += [.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for t in (i / k for i in range(k))]
    return o + [P[-2]]
def bank_build():
    c, R = coll('POWERBANK'); z = lambda *p: [(a * MM, b * MM, *q) for a, b, *q in p]; W, H = 72 * MM, 145 * MM; rub = rubber_mat(); rnd = random.Random(8)
    n = N('BANK_BODY', (.06, .07, .08), .5); P = n.obj(); a = n.noise(260, 5, .6, P); k = n.ramp(n.math('MULTIPLY_ADD', n.attr('wear'), .5, n.math('MULTIPLY', a, .62)), [(.60, 0.), (.74, 1.)]); scr = lambda r, k, a, b: n.ramp(n('TexNoise', {'Vector': n('Mapping', {'Vector': n('Mapping', {'Vector': P, 'Rotation': (0, 0, r)}).outputs[0], 'Scale': (1, .03, 1)}).outputs[0], 'Scale': k, 'Detail': 2}).outputs[0], [(a, 0.), (b, 1.)]); sc = n.math('MULTIPLY', n.ramp(n.noise(50, 3, .6, P), [(.44, 0.), (.60, 1.)]), n.math('MAXIMUM', scr(.8, 1500., .66, .72), scr(-.5, 1900., .66, .72))); dust = n.ramp(n.noise(260, 6, .75, P), [(.40, 0.), (.80, 1.)])
    body = n.end(n.bsdf(Base_Color=n.mix(n.math('MULTIPLY', dust, .10), n.mix(n.math('MULTIPLY', sc, .4), n.mix(k, (.020, .026, .034), (.16, .16, .16)), (.30, .31, .32)), (.30, .24, .16)), Roughness=n.math('ADD', .30, n.math('MULTIPLY', dust, .35)), Coat_Weight=.2, Coat_Roughness=.2, Normal=n.bump(n('TexVoronoi', {'Vector': P, 'Scale': 1500.}).outputs[0], .00010, .55)))
    V, Fc, A = loft(W - 4 * MM, H - 4 * MM, 8 * MM, z((3, 1.2), (1.2, .5), (0, 2.5), (0, 19.5), (.8, 21.2, .7), (1.8, 21.9, .9), (3.0, 22.0, .3), (6, 22.0)), 10, cap0=True, cap1=True); add(c, R, 'BANK_body', V, Fc, body, attr={'wear': A}, sharp=35)
    # rubber frame: thick band round the sides, higher at the four corners, grooves along the long sides
    N1 = 14; base_pts = rr(W, H, 12 * MM, N1); per = len(base_pts)
    def cornerness(x, y): return max(0, min(1, (abs(x) / (W / 2) + abs(y) / (H / 2) - 1.30) / .32))
    pts = []                                                    # finer outline, so that the grooves are real
    for i, (x, y) in enumerate(base_pts):
        x2, y2 = base_pts[(i + 1) % per]; m = max(1, int(math.hypot(x2 - x, y2 - y) / (.8 * MM))); pts += [(x + (x2 - x) * j / m, y + (y2 - y) * j / m) for j in range(m)]
    V, Fc, A = [], [], []; prof = [(3.2, .6, 0), (1.4, -.2, .8), (.4, .5, 1), (0, 2.2, .5), (0, 11, .2), (0, 19.8, .5), (.4, 21.9, 1), (1.4, 22.7, .9), (3.4, 22.6, .5), (4.4, 21.9, 0)]; k = len(pts)
    for ins, zz, w in prof:
        for x, y in pts:
            q = cornerness(x, y); q = q * q * (3 - 2 * q); nx, ny = Vector((x / (W / 2) ** 1, y / (H / 2) ** 1)).normalized() if 0 else ((math.copysign(1, x), 0) if abs(x) > W / 2 - .3 * MM else (0, math.copysign(1, y)) if abs(y) > H / 2 - .3 * MM else ((x - math.copysign(W / 2 - 12 * MM, x)) / (12 * MM), (y - math.copysign(H / 2 - 12 * MM, y)) / (12 * MM)))
            g = .7 * (1 if 1.5 < zz < 20.5 else 0) * max(0, math.sin(y * 2 * pi / (5.2 * MM))) ** 3 * (1 if abs(x) > W / 2 - .3 * MM and abs(y) < 34 * MM else 0); o = (q * .8 - ins - g) * MM; hi = (q * (.7 if zz > 20 else -.4 if zz < 2 else 0)) * MM; wi = 0 * MM; V.append((x + nx * (o - wi), y + ny * (o - wi), zz * MM + hi)); A.append(w)
    Fc = [(j * k + i, j * k + (i + 1) % k, (j + 1) * k + (i + 1) % k, (j + 1) * k + i) for j in range(len(prof) - 1) for i in range(k)]; add(c, R, 'BANK_rubber', V, Fc, rub, attr={'wear': A})
    # display: raised frame, black glass, digits
    dx, dy = 0, 26 * MM; V, Fc, A = loft(56 * MM, 42 * MM, 4 * MM, z((0, 21.9, .2), (0, 22.4, .6), (.5, 22.7, 1), (1.5, 22.7, .9), (2.0, 22.35, .2), (2.2, 22.1)), 8, dx, dy); add(c, R, 'BANK_window_frame', V, Fc, body, attr={'wear': A})
    n = N('BANK_WINDOW', (.01, .01, .012), .08); win = n.end(n.bsdf(Base_Color=(.004, .004, .005), Roughness=n.math('ADD', .05, n.math('MULTIPLY', n.noise(160, 4, .6, n.obj()), .10)), Specular_IOR_Level=.5)); V, Fc, _ = loft(52 * MM, 38 * MM, 2.4 * MM, z((0, 22.08), (.3, 22.12)), 8, dx, dy, cap1=True); add(c, R, 'BANK_window', V, Fc, win, smooth=False)
    def bar(p, q, w):                                           # LED bar with pointed ends
        p, q = Vector(p), Vector(q); d = (q - p).normalized(); s = Vector((-d.y, d.x)); h = w / 2; return [p, p + (d + s) * h, q + (s - d) * h, q, q - (d + s) * h, p + (d - s) * h]
    def flat(polys, zz):
        V, Fc = [], []
        for q in polys: k = len(V); V += [((v[0] + .10 * v[1]) * MM + dx, v[1] * MM + dy, zz) for v in q]; Fc.append(tuple(range(k, k + len(q)))[::-1])
        return V, Fc
    w, g = 5.4, .25; X0, X1, Y = -20.5, -5.0, 14.6; on = [bar((X1, g), (X1, Y), w), bar((X1, -Y), (X1, -g), w)]; off = [bar((X0, g), (X0, Y), w), bar((X0, -Y), (X0, -g), w), bar((X0 + g, Y), (X1 - g, Y), w), bar((X0 + g, 0), (X1 - g, 0), w), bar((X0 + g, -Y), (X1 - g, -Y), w)]
    circ = lambda x, y, r, k=28: [(x + r * math.cos(-2 * pi * i / k), y + r * math.sin(-2 * pi * i / k)) for i in range(k)]
    def ringf(x, y, r, r2, zz, k=28):
        V = [(((x + q * math.cos(2 * pi * i / k)) + .10 * (y + q * math.sin(2 * pi * i / k))) * MM + dx, (y + q * math.sin(2 * pi * i / k)) * MM + dy, zz) for q in (r, r2) for i in range(k)]; return V, [(k + i, i, (i + 1) % k, k + (i + 1) % k)[::1] for i in range(k)]
    led = lambda nm, st: (lambda n: n.end(n('AddShader', {0: n.bsdf(Base_Color=(.0062, .0042, .0044), Roughness=.09), 1: (lambda e: (setattr(e, 'name', 'LED'), e)[1])(n('Emission', {'Color': (1., .018, .006), 'Strength': st})).outputs[0]}).outputs[0]))(N(nm, (.9, .05, .03)))
    ghost = N('BANK_LED_GHOST', (.012, .008, .008), .4); ghost = ghost.end(ghost.bsdf(Base_Color=(.0065, .0042, .0044), Roughness=.09)); L1 = led('BANK_LED', 0.0); zz = 22.18 * MM; parts = [flat(on, zz), flat([bar((3.2, -14.6), (18.8, 14.6), 4.4)], zz), ringf(5.2, 9.6, 5.3, 2.1, zz), ringf(17.2, -9.6, 5.3, 2.1, zz)]; add(c, R, 'BANK_digits', *join(parts), L1, smooth=False); add(c, R, 'BANK_digits_off', *flat(off, zz - .02 * MM), ghost, smooth=False)
    # button: ring and dish with a power mark (own simple drawing)
    bx, by = 0, -40 * MM; ringm = worn_metal('BANK_RING', (.55, .56, .57), (.80, .79, .77), .22); V, Fc = lathe([(8.6 * MM, 21.9 * MM), (8.5 * MM, 22.7 * MM), (8.0 * MM, 23.0 * MM), (7.2 * MM, 22.9 * MM), (6.8 * MM, 22.3 * MM)], 64, (bx, by, 0)); add(c, R, 'BANK_button_ring', V, Fc, ringm, attr={'wear': [.5] * len(V)})
    V, Fc = lathe([(6.7 * MM, 22.0 * MM), (6.65 * MM, 23.1 * MM), (6.2 * MM, 23.5 * MM), (4.5 * MM, 23.35 * MM), (2 * MM, 23.2 * MM), (.4 * MM, 23.18 * MM)], 64, (0, 0, 0), cap1=True); o = add(c, R, 'BANK_button', V, Fc, rub, attr={'wear': [.3] * len(V)}); o.location = (bx, by, 0)
    white = N('BANK_MARK', (.9, .9, .9)); white = white.end(white.bsdf(Base_Color=(.75, .74, .70), Roughness=.5)); V, Fc = [], []; q = 26
    for i in range(q + 1): a = math.radians(125 + 290 * i / q); V += [(r * MM * math.cos(a), r * MM * math.sin(a), 23.33 * MM + (r - 2.2) * .07 * MM) for r in (2.5, 3.3)]
    Fc = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(q)]; k = len(V); V += [(x * MM, y * MM, 23.36 * MM) for x, y in ((-.42, .6), (.42, .6), (.42, 3.9), (-.42, 3.9))]; Fc.append((k, k + 1, k + 2, k + 3)); m = add(c, o, 'BANK_mark', V, Fc, white, smooth=False)
    f = bpy.data.fonts.load(D + '/src/Montserrat-ExtraBold.ttf', check_existing=True); t = bpy.data.curves.new('BANK_text', 'FONT'); t.font = f; t.body = '20000 mAh'; t.size = 5.2 * MM; t.align_x = 'CENTER'; t.resolution_u = 3; to = bpy.data.objects.new('t', t); c.objects.link(to); me = bpy.data.meshes.new_from_object(to); bpy.data.objects.remove(to); bpy.data.curves.remove(t); me.name = 'BANK_text'; grey = N('BANK_PRINT', (.5, .5, .5)); grey = grey.end(grey.bsdf(Base_Color=(.34, .34, .33), Roughness=.6)); me.materials.clear(); me.materials.append(grey); to = bpy.data.objects.new('BANK_text', me); c.objects.link(to); to.parent = R; to.location = (0, -12 * MM, 22.04 * MM)
    # screws in the corners of the rubber, ports and short cable on top
    dark = N('BANK_DARK', (.01, .01, .01)); dark = dark.end(dark.bsdf(Base_Color=(.004, .004, .004), Roughness=.6)); scr = []; hol = []
    for sx in (-1, 1):
        for sy in (-1, 1): p = (sx * 29.6 * MM, sy * 66.0 * MM, 0); scr.append(lathe([(2.0 * MM, 22.6 * MM), (1.9 * MM, 23.75 * MM), (1.5 * MM, 23.95 * MM)], 20, p, cap1=True)); hol.append(lathe([(.95 * MM, 23.955 * MM), (.9 * MM, 23.96 * MM)], 6, p, cap1=True))
    V, Fc = join(scr); add(c, R, 'BANK_screws', V, Fc, ringm, attr={'wear': [.5] * len(V)}, sharp=40); V, Fc, _ = loft(13 * MM, 6 * MM, .8 * MM, z((0, 0), (0, .1)), 4, cap1=True); T = Matrix.Translation((8 * MM, 72.6 * MM, 11 * MM)) @ Matrix.Rotation(-pi / 2, 4, 'X'); hol.append(([T @ Vector(v) for v in V], Fc)); V, Fc = join(hol); add(c, R, 'BANK_holes', V, Fc, dark, smooth=False)
    line = smooth_line([(-24 * MM, 70 * MM, 11 * MM), (-24 * MM, 78 * MM, 11 * MM), (-21 * MM, 88 * MM, 11.5 * MM), (-10 * MM, 94 * MM, 12 * MM), (1 * MM, 89 * MM, 12 * MM), (4 * MM, 82 * MM, 11.5 * MM)], 10); V, Fc = tube(line, 1.9 * MM, 14); cab = N('BANK_CABLE', (.05, .05, .05), .5); cab = cab.end(cab.bsdf(Base_Color=(.015, .016, .018), Roughness=.45, Coat_Weight=.3)); add(c, R, 'BANK_cable', V, Fc, cab)
    def boot(p, L, w, h, m, nm): V, Fc, A = loft(w * MM, h * MM, 1.6 * MM, z((0, 0, .5), (0, L * .8, .2), (.5, L, .9)), 6, cap0=True, cap1=True); T = Matrix.Translation(p) @ Matrix.Rotation(-pi / 2, 4, 'X'); add(c, R, nm, [T @ Vector(v) for v in V], Fc, m, attr={'wear': A})
    boot((-24 * MM, 72 * MM, 11 * MM), 6, 6, 6, rub, 'BANK_boot'); boot((5 * MM, 72.5 * MM, 11 * MM), 11, 10.5, 6.5, rub, 'BANK_plug')
    ps = []
    for i in range(260): e = rnd.random(); x, y = (rnd.choice([-1, 1]) * rnd.uniform(26, 34), rnd.uniform(-60, 68)) if e < .7 else (rnd.uniform(-27, 27), rnd.choice([rnd.uniform(-66, -62), rnd.uniform(3, 5), rnd.uniform(48, 60)])); ps.append(((x * MM, y * MM, (22.65 if abs(x) > 32 or abs(y) > 68 else 22.05) * MM), Vector((0, 0, 1)), (rnd.random() ** 2 * .22 + .08) * MM))
    grains(c, R, 'BANK_sand', [p for p in ps if not (p[0][0] > 16 * MM and p[0][1] < -26 * MM)], rnd); return R
def bank(state):
    """'on' = 1% lit, 'off' = dark. A number sets the strength of the light (for a flicker)."""
    k = {'on': BANK['led'], 'off': 0.0}.get(state, state); m = bpy.data.materials['BANK_LED']; m.node_tree.nodes['LED'].inputs[1].default_value = float(k); m.diffuse_color = (.95, .05, .03, 1) if k else (.012, .01, .012, 1)
def press(u): bpy.data.objects['BANK_button'].location.z = -.9 * MM * u      # button pushed in, u 0..1
# ---------- BAG  (lies on its back: origin on the ground under the middle, face +Z, rolled top +Y)
def bag_build():
    if 'POWERBANK' not in bpy.data.collections: bank_build()
    c, R = coll('BAG'); rnd = random.Random(4); W, H, y0 = .182, .225, -.128; nx, ny = 64, 80; S = bpy.context.scene
    # cloth: two sheets, welded at the sides and the foot, a little air inside, the bank as obstacle
    V, Fc, idx = [], [], {}
    for s in (1, -1):
        for j in range(ny + 1):
            for i in range(nx + 1):
                edge = i in (0, nx) or j in (0, ny); key = (i, j, 0 if edge else s)
                if key in idx: continue
                u, v = i / nx * 2 - 1, j / ny; h = (1 - u ** 4) * (1 - (2 * v - 1) ** 6 if v < .5 else 1 - (2 * v - 1) ** 3); idx[key] = len(V); q = 1 - .10 * v ** 3; V.append((u * W / 2 * q, y0 + v * H, s * .024 * max(0, h) + (0 if edge else s * .0012)))
    G = lambda i, j, s: idx[(i, j, 0 if (i in (0, nx) or j in (0, ny)) else s)]
    for s in (1, -1):
        for j in range(ny):
            for i in range(nx): f = (G(i, j, s), G(i + 1, j, s), G(i + 1, j + 1, s), G(i, j + 1, s)); Fc.append(f if s > 0 else f[::-1])
    film = bag_mat(); o = add(c, R, 'BAG_sheet', V, Fc, film); top = o.vertex_groups.new(name='pin'); top.add([G(i, ny, 1) for i in range(nx + 1)], 1., 'REPLACE'); top.add([G(i, ny - 1, s) for i in range(nx + 1) for s in (1, -1)], .6, 'REPLACE')
    bv, bf, _ = loft(74 * MM, 147 * MM, 12 * MM, [(3 * MM, -12 * MM), (0, -9 * MM), (0, 9 * MM), (3 * MM, 12 * MM)], 5, 4 * MM, -30 * MM, cap0=True, cap1=True); ob = add(c, R, '_bank', bv, bf); gr = add(c, R, '_ground', [(-1, -1, -.021), (1, -1, -.021), (1, 1, -.021), (-1, 1, -.021)], [(0, 1, 2, 3)])
    for q in (ob, gr): m = q.modifiers.new('C', 'COLLISION'); q.collision.thickness_outer = .0015; q.collision.damping = .6; q.collision.cloth_friction = 12
    m = o.modifiers.new('Cl', 'CLOTH'); s = m.settings; s.quality = 7; s.mass = .12; s.tension_stiffness = s.compression_stiffness = 22; s.shear_stiffness = 12; s.bending_stiffness = .06; s.tension_damping = s.compression_damping = 8; s.air_damping = 3; s.vertex_group_mass = 'pin'; s.pin_stiffness = 2.; s.use_pressure = True; s.uniform_pressure_force = .55; s.shrink_min = s.shrink_max = -.045; m.collision_settings.distance_min = .001; m.collision_settings.collision_quality = 3; m.point_cache.frame_end = 70
    for f in range(1, 71): S.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); old = o.data; o.data = me; bpy.data.meshes.remove(old); me.name = 'BAG_sheet'; sb = o.modifiers.new('S', 'SUBSURF'); sb.levels = sb.render_levels = 1; dg = bpy.context.evaluated_depsgraph_get(); me2 = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me2; me2.shade_smooth(); S.frame_set(1); [bpy.data.objects.remove(q) for q in (ob, gr)]
    P = [v.co for v in me2.vertices]; print('bag', len(P), 'verts, height', round(min(p.z for p in P), 4), round(max(p.z for p in P), 4), 'width', round(max(p.x for p in P) - min(p.x for p in P), 4)); up = .021
    # welded seams: narrow flat border on the sides and the foot
    rim = lambda i, j: o.data.vertices  # (kept simple: the seam is a thin tube on the weld line)
    # rolled top: spiral, clear but thicker, ends open
    yt, w2 = y0 + H, W * .90 / 2; sp = []; turns = 3.2; M = 70
    for i in range(M + 1): a = -pi / 2 + 2 * pi * turns * i / M; r = (11.5 - 7.2 * i / M) * MM; sp.append((yt + 6 * MM + r * math.cos(a) * 1.05, r * math.sin(a) * .85))
    sp = [(yt - 6 * MM, -1.0 * MM)] + sp; cols = 26; V = []
    for i in range(cols + 1):
        x = (i / cols * 2 - 1) * w2; wob = 1 + .05 * math.sin(i * 1.9) + .04 * math.sin(i * .77 + 1); sag = 2.5 * MM * math.sin(i / cols * pi) - 1 * MM
        V += [(x + .6 * MM * math.sin(j * 1.3 + i), y + sag * .4 + (y - yt - 6 * MM) * (wob - 1), zz * wob) for j, (y, zz) in enumerate(sp)]
    q = len(sp); add(c, R, 'BAG_roll', V, [(i * q + j, (i + 1) * q + j, (i + 1) * q + j + 1, i * q + j + 1) for i in range(cols) for j in range(q - 1)], bag_mat('BAG_FILM_THICK', .16, (.96, .97, .98)))
    # orange stiffener strip inside the roll, webbing and buckle
    web = N('BAG_WEB', (.9, .35, .02), .7); Po = web.obj(); wv = web('TexWave', {'Vector': Po, 'Scale': 420., 'Distortion': .4}).outputs[1]; web = web.end(web.bsdf(Base_Color=web.mix(wv, (.80, .22, .008), (.98, .36, .02)), Roughness=.6, Normal=web.bump(wv, .0002, .6))); yr = yt + 6 * MM
    n = N('BAG_PLASTIC', (.03, .03, .035), .35); pl = n.end(n.bsdf(Base_Color=(.014, .015, .018), Roughness=n.math('ADD', .22, n.math('MULTIPLY', n.noise(300, 4, .6, n.obj()), .25)), Coat_Weight=.3))
    def strip(line, w, th, name, mat):                          # flat band along a line, width along X or along the side
        P = [Vector(p) for p, _ in line]; U = [Vector(u).normalized() for _, u in line]; V, Fc = [], []
        for i, (p, u) in enumerate(zip(P, U)): t = (P[min(i + 1, len(P) - 1)] - P[max(0, i - 1)]).normalized(); n0 = t.cross(u).normalized(); V += [p + u * a * w / 2 + n0 * b * th / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(len(P) - 1): Fc += [(4 * i + a, 4 * i + (a + 1) % 4, 4 * i + 4 + (a + 1) % 4, 4 * i + 4 + a) for a in range(4)]
        Fc += [(3, 2, 1, 0), tuple(4 * (len(P) - 1) + a for a in range(4))]; return add(c, R, name, V, Fc, mat, sharp=30)
    # the two strap ends come out of the roll at the sides and meet over it in the buckle: a handle
    for sx in (-1, 1):
        ln = smooth_line([(sx * w2 * .86, yr, 0), (sx * (w2 + 6 * MM), yr + 1 * MM, 2 * MM), (sx * (w2 + 10 * MM), yr + 12 * MM, 5 * MM), (sx * (w2 - 6 * MM), yr + 30 * MM, 7 * MM), (sx * 44 * MM, yr + 38 * MM, 7 * MM), (sx * 23 * MM, yr + 40 * MM, 7 * MM)], 10); nn = len(ln) - 1; L = []
        for i, p in enumerate(ln): t = (ln[min(i + 1, nn)] - ln[max(0, i - 1)]).normalized(); side = Vector((0, 0, 1)).cross(t); a = _s(i / nn / .5); L.append((p, side * (.25 + .75 * a) + Vector((0, 0, 1)) * (1 - a) * .9))
        strip(L, 19 * MM, 1.5 * MM, 'BAG_strap_%s' % ('R' if sx > 0 else 'L'), web)
    yb = yr + 40 * MM; zb = 7 * MM
    def block(cx, w, h, t, r, name, mat, edge=1.2): V, Fc, A = loft(w * MM, h * MM, r * MM, [(edge * MM, -t / 2 * MM), (0, (-t / 2 + edge) * MM), (0, (t / 2 - edge) * MM), (edge * MM, t / 2 * MM)], 6, cap0=True, cap1=True); return add(c, R, name, [(x + cx * MM, y + yb, zz + zb) for x, y, zz in V], Fc, mat, sharp=40)
    block(-13, 24, 27, 8, 4, 'BAG_buckle_a', pl); block(10, 21, 25, 7, 3, 'BAG_buckle_b', pl); block(-3, 8, 34, 5.5, 2.4, 'BAG_buckle_prongs', pl); block(-14, 9, 11, 9.4, 2, 'BAG_buckle_mark', web, .8)
    # the bank inside: same meshes, own dark display
    off = bpy.data.materials['BANK_LED'].copy(); off.name = 'BANK_LED_BAG'; off.node_tree.nodes['LED'].inputs[1].default_value = 0; off.diffuse_color = (.012, .01, .012, 1); E = bpy.data.objects.new('BAG_bank', None); c.objects.link(E); E.parent = R; E.location = (4 * MM, -30 * MM, -11.3 * MM); E.rotation_euler = (0, 0, .0)
    for q in bpy.data.collections['POWERBANK'].objects:
        if q.type == 'MESH' and q.name != 'BANK_sand':
            k = bpy.data.objects.new('BAG_' + q.name, q.data); c.objects.link(k); k.parent = E; k.matrix_local = q.matrix_local if q.parent and q.parent.type == 'EMPTY' else q.parent.matrix_local @ q.matrix_local
            if q.name == 'BANK_digits': k.material_slots[0].link = 'OBJECT'; k.material_slots[0].material = off
    # drops and sand on the outside
    me = o.data; dr, ps = [], []
    for _ in range(60000):
        f = me.polygons[rnd.randrange(len(me.polygons))]; p, nn = f.center, f.normal
        if nn.z > .15 and len(dr) < 420 and rnd.random() < .05: dr.append((p.copy(), nn.copy(), (rnd.random() ** 3 * 3.2 + .5) * MM))
        if nn.z > -.6 and len(ps) < 1700 and rnd.random() < .30 * (1. if noise.noise(p * 38) > .12 else .10) * (1. if p.z < .008 else .25): ps.append((p.copy(), nn.copy(), (rnd.random() ** 2 * .55 + .16) * MM))
    drops(c, R, 'BAG_drops', dr); grains(c, R, 'BAG_sand', ps, rnd)
    for q in list(c.objects):
        if q.parent is R: q.location.z += up
    return R
def _s(x): x = max(0., min(1., x)); return x * x * (3 - 2 * x)
def bag_mat(name='BAG_FILM', haze=.028, tint=(.985, .99, .99)):
    """thin clear sheet: straight-through light, mirror by angle, a little milky; no refraction, so it stays cheap"""
    n = N(name, (.8, .9, .95), .1); n.m.diffuse_color = (.8, .9, .95, .3); P = n.obj(); a = n.noise(70, 4, .6, P); nor = n.bump(a, .0010, .30, n.bump(n.noise(420, 3, .6, P), .00016, .30))
    clear = n('BsdfTransparent', {0: tint}).outputs[0]; glo = n('BsdfAnisotropic', {'Color': (1, 1, 1), 'Roughness': n.math('ADD', .035, n.math('MULTIPLY', a, .09)), 'Normal': nor}).outputs[0]; f = n('Fresnel', {'IOR': 1.5, 'Normal': nor}).outputs[0]; g = n('MixShader', {0: n.math('MULTIPLY', f, 1.35, clamp=True), 1: clear, 2: glo}).outputs[0]
    milk = n('MixShader', {0: .5, 1: n('BsdfDiffuse', {'Color': (.90, .93, .95)}).outputs[0], 2: n('BsdfTranslucent', {'Color': (.90, .93, .95)}).outputs[0]}).outputs[0]; lw = n('LayerWeight', {'Blend': .25}).outputs[1]
    return n.end(n('MixShader', {0: n.math('ADD', haze, n.math('MULTIPLY', lw, .15)), 1: g, 2: milk}).outputs[0])
def drop_mat():
    n = N('WATER_DROP', (.8, .85, .9), .02); return n.end(n('BsdfGlass', {'Color': (.97, .98, .98), 'Roughness': 0., 'IOR': 1.33}).outputs[0])
def drops(c, R, name, L):
    V, Fc = [], []
    for p, nn, r in L:
        q = Vector(nn).to_track_quat('Z', 'Y'); v, f = lathe([(r * math.cos(a), r * .55 * math.sin(a)) for a in (0, .25, .55, .9, 1.25, 1.5)], 14, cap1=True); k = len(V); V += [Vector(p) + q @ Vector(x) for x in v]; Fc += [tuple(i + k for i in y) for y in f]
    o = add(c, R, name, V, Fc, drop_mat()); o.visible_shadow = False; return o
BUILD = dict(PHONE=phone, CRAB=crab_build, POWERBANK=bank_build, BAG=bag_build)
def build(names=None):
    for o in list(bpy.data.objects):
        if o.name in ('Cube', 'Light', 'Camera'): bpy.data.objects.remove(o)
    for n in names or BUILD: BUILD[n](); o = [x for x in bpy.data.collections[n].all_objects if x.type == 'MESH']; print(n, len(o), 'meshes', sum(len(x.data.polygons) for x in o), 'faces')
if __name__ == '__main__' and 'build' in sys.argv:
    build([a for a in sys.argv[sys.argv.index('build') + 1:]] or None); bpy.ops.outliner.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=D + '/props.blend', relative_remap=True, compress=True); print('saved', os.path.getsize(D + '/props.blend') / 1e6, 'MB')
