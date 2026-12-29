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
SCREEN_GAIN = 1.0                                              # emission strength of the picture; set for the exposure of the scene (props.gain)
BUTTONS = dict(call=(360, 1112), red_left=(185, 1010), green_right=(535, 1010), red=(360, 1064), red_hold=(360, 1170), battery=(620, 56), battery_tile=(528, 830), signal_tile=(192, 830))   # pixels in the 720 x 1280 picture
def spot(name):
    """place of a button in the metres of PHONE_ROOT (on top of the glass): for the thumb"""
    x, y = BUTTONS[name] if isinstance(name, str) else name; return Vector(((x / 720 - .5) * SCR_W, SCR_Y + (.5 - y / 1280) * SCR_H, 9 * MM))
def glass_mat():
    n = N('PHONE_GLASS', (.75, .85, .95), .08); n.m.diffuse_color = (.8, .9, 1, .12); uv = n('TexCoord').outputs[2]; m = n.img('tex/crack_m.png', True, uv); s = n.img('tex/smear.jpg', True, uv); nor = n('NormalMap', {'Color': n.img('tex/crack_n.png', True, uv), 'Strength': 1.0}, uv_map='UV').outputs[0]
    fr = n('Fresnel', {'IOR': 1.5, 'Normal': nor}).outputs[0]; sm = n.math('MULTIPLY', s, .35)
    clear = n('BsdfTransparent', {0: (.97, .98, .98)}).outputs[0]; glo = n('BsdfAnisotropic', {'Color': (1, 1, 1), 'Roughness': n.math('ADD', .045, sm), 'Normal': nor}).outputs[0]
    g = n('MixShader', {0: fr, 1: clear, 2: glo}).outputs[0]
    veil = n('BsdfDiffuse', {'Color': (.8, .78, .74)}).outputs[0]; g = n('MixShader', {0: n.math('MULTIPLY', s, .045), 1: g, 2: veil}).outputs[0]
    line = n.bsdf(Base_Color=(.86, .93, .95), Roughness=.22, Specular_IOR_Level=.9, Normal=nor); return n.end(n('MixShader', {0: n.math('MULTIPLY', m, .85, clamp=True), 1: g, 2: line}).outputs[0])
def phone():
    c, R = coll('PHONE'); rnd = random.Random(5); W, H, r = 74 * MM, 152 * MM, 10.5 * MM; z = lambda *p: [(a * MM, b * MM, *q) for a, b, *q in p]
    metal = worn_metal('PHONE_METAL', (.075, .08, .09), (.62, .60, .57))
    V, Fc, A = loft(W, H, r, z((1.75, .30, .1), (1.45, .22, .6), (1.1, .28, 1), (.45, .75, .8), (.1, 1.55, .25), (0, 2.6, 0), (0, 6.7, 0), (.1, 7.5, .25), (.38, 8.2, .8), (.75, 8.62, 1), (1.0, 8.66, .8), (1.08, 8.4, .1), (1.08, 7.9, 0)), 10)
    rn = random.Random(2); V = [Vector(v) + Vector(v).normalized() * (-.00009 * max(0, noise.noise(Vector(v) * 160) - .25) * a * 6) for v, a in zip(V, A)]; frame = add(c, R, 'PHONE_frame', V, Fc, metal, attr={'wear': A})
    # back shell: matte plastic, a little domed, worn
    n = N('PHONE_BACK', (.10, .16, .20), .5); P = n.obj(); a = n.noise(300, 5, .6, P); w = n.math('MULTIPLY_ADD', n.attr('wear'), .5, n.math('MULTIPLY', a, .62)); k = n.ramp(w, [(.60, 0.), (.72, 1.)]); sc = n.ramp(n('TexNoise', {'Vector': n('Mapping', {'Vector': P, 'Rotation': (0, 0, .7), 'Scale': (1, .025, 1)}).outputs[0], 'Scale': 1700, 'Detail': 3}).outputs[0], [(.63, 0.), (.70, 1.)])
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
def gain(k): bpy.data.materials['PHONE_SCREEN'].node_tree.nodes['SCREEN_EMIT'].inputs[1].default_value = k
BUILD = dict(PHONE=phone)
def build(names=None):
    for o in list(bpy.data.objects):
        if o.name in ('Cube', 'Light', 'Camera'): bpy.data.objects.remove(o)
    for n in names or BUILD: BUILD[n](); o = [x for x in bpy.data.collections[n].all_objects if x.type == 'MESH']; print(n, len(o), 'meshes', sum(len(x.data.polygons) for x in o), 'faces')
if __name__ == '__main__' and 'build' in sys.argv:
    build([a for a in sys.argv[sys.argv.index('build') + 1:]] or None); bpy.ops.outliner.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=D + '/props.blend', relative_remap=True, compress=True); print('saved', os.path.getsize(D + '/props.blend') / 1e6, 'MB')
