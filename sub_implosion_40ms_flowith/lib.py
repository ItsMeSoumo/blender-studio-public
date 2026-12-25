"""Shared helpers: node shorthand, materials with shader-based water fog, lathe meshes, baked animation, bubbles, HUD."""
import bpy, math, os, random
import numpy as np
from mathutils import Vector, Matrix, Quaternion, noise
FPS = 30
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = next((p for p in (os.path.join(HERE, 'fonts', 'BarlowCondensed-Bold.ttf'), os.path.join(HERE, '..', 'fonts', 'BarlowCondensed-Bold.ttf'), os.path.join(HERE, '..', 'sub_implosion_40ms_v2', 'assets', 'Montserrat-ExtraBold.ttf'), os.path.join(HERE, 'fonts', 'Montserrat-ExtraBold.ttf'), '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf') if os.path.exists(p)), None)

def clamp(x, a=0., b=1.): return max(a, min(b, x))
def ss(a, b, x):
    t = clamp((x-a)/(b-a)); return t*t*(3-2*t)
def lerp(a, b, t): return a+(b-a)*t

# ---------------------------------------------------------------- nodes
class NT:
    def __init__(s, tree): s.t = tree
    def n(s, kind, props=None, **inp):
        nd = s.t.nodes.new(kind)
        for k, v in (props or {}).items(): setattr(nd, k, v)
        for k, v in inp.items(): s.set(nd, k, v)
        return nd
    def set(s, nd, key, v):
        key = int(key[1:]) if isinstance(key, str) and key[0] == '_' and key[1:].isdigit() else key.replace('_', ' ') if isinstance(key, str) else key
        sk = nd.inputs[key]
        if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, sk)
        elif isinstance(v, bpy.types.Node): s.t.links.new(v.outputs[0], sk)
        else:
            if sk.type == 'RGBA' and len(v) == 3: v = (*v, 1)
            sk.default_value = v
    def m(s, op, a, b=0., c=0., clampit=False):
        nd = s.t.nodes.new('ShaderNodeMath'); nd.operation = op; nd.use_clamp = clampit
        for i, v in enumerate((a, b, c)): s.set(nd, '_%d' % i, v)
        return nd.outputs[0]
    def v(s, op, a, b=(0, 0, 0), scale=None):
        nd = s.t.nodes.new('ShaderNodeVectorMath'); nd.operation = op
        s.set(nd, '_0', a)
        if op not in ('NORMALIZE', 'LENGTH', 'SCALE'): s.set(nd, '_1', b)
        if scale is not None: s.set(nd, 'Scale', scale)
        return nd.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else nd.outputs[0]
    def ramp(s, fac, stops, interp='LINEAR'):
        nd = s.t.nodes.new('ShaderNodeValToRGB'); cr = nd.color_ramp; cr.interpolation = interp
        while len(cr.elements) < len(stops): cr.elements.new(.5)
        for e, (p, c) in zip(cr.elements, stops): e.position = p; e.color = (*c, 1) if len(c) == 3 else c
        s.set(nd, '_0', fac); return nd.outputs[0]
    def mix(s, fac, a, b, blend='MIX'):
        nd = s.t.nodes.new('ShaderNodeMix'); nd.data_type = 'RGBA'; nd.blend_type = blend
        s.set(nd, '_0', fac); s.set(nd, '_6', a); s.set(nd, '_7', b); return nd.outputs[2]
    def smooth(s, x, a, b):
        nd = s.t.nodes.new('ShaderNodeMapRange'); nd.interpolation_type = 'SMOOTHSTEP'
        for i, v in enumerate((x, a, b, 0., 1.)): s.set(nd, '_%d' % i, v)
        return nd.outputs[0]
    def val(s, x, name=None):
        nd = s.t.nodes.new('ShaderNodeValue'); nd.outputs[0].default_value = x
        if name: nd.name = name
        return nd.outputs[0]

def bake_fc(idb, path, index, frames, vals, interp='LINEAR'):
    if not idb.animation_data: idb.animation_data_create()
    ad = idb.animation_data
    if not ad.action: ad.action = bpy.data.actions.new(idb.name+'_act')
    fc = ad.action.fcurve_ensure_for_datablock(idb, path, index=index) if index is not None else ad.action.fcurve_ensure_for_datablock(idb, path)
    n0 = len(fc.keyframe_points); fc.keyframe_points.add(len(frames))
    co = np.empty(2*len(fc.keyframe_points), np.float32); fc.keyframe_points.foreach_get('co', co)
    co[2*n0::2] = frames; co[2*n0+1::2] = vals; fc.keyframe_points.foreach_set('co', co)
    for k in fc.keyframe_points: k.interpolation = interp
    fc.update(); return fc

def bake_node(tree, name, frames, fn):
    bake_fc(tree, 'nodes["%s"].outputs[0].default_value' % name, None, frames, [fn(f) for f in frames])
def bake_vec(idb, path, frames, fn):
    P = [fn(f) for f in frames]
    for i in range(len(P[0])): bake_fc(idb, path, i, frames, [p[i] for p in P])
def bake_val(idb, path, frames, fn): bake_fc(idb, path, None, frames, [fn(f) for f in frames])
def bake_matrix(o, frames, fn):
    o.rotation_mode = 'QUATERNION'; L = []; Q = []; S = []; pq = None
    for f in frames:
        l, q, sc = fn(f).decompose()
        if pq and q.dot(pq) < 0: q = -q
        pq = q; L.append(l); Q.append(q); S.append(sc)
    for i in range(3): bake_fc(o, 'location', i, frames, [l[i] for l in L]); bake_fc(o, 'scale', i, frames, [x[i] for x in S])
    for i in range(4): bake_fc(o, 'rotation_quaternion', i, frames, [q[i] for q in Q])
def hide_outside(o, a, b, lo=-100, hi=900):
    """render-visible only for a <= frame <= b"""
    fr = [lo, a, b+1]; bake_fc(o, 'hide_render', None, fr, [1, 0, 1], 'CONSTANT')

# ---------------------------------------------------------------- ocean colour shared by world and fog
def ocean_group():
    g = bpy.data.node_groups.get('OceanColor')
    if g: return g
    g = bpy.data.node_groups.new('OceanColor', 'ShaderNodeTree'); N = NT(g)
    g.interface.new_socket('Dir', in_out='INPUT', socket_type='NodeSocketVector')
    g.interface.new_socket('Color', in_out='OUTPUT', socket_type='NodeSocketColor')
    gi = N.n('NodeGroupInput'); go = N.n('NodeGroupOutput')
    d = N.v('NORMALIZE', gi.outputs[0])
    z = N.n('ShaderNodeSeparateXYZ', _0=d).outputs[2]
    c = N.ramp(N.m('MULTIPLY_ADD', z, .5, .5), [(0, (.006, .085, .18)), (.33, (.010, .16, .30)), (.5, (.016, .26, .44)), (.68, (.05, .44, .66)), (.86, (.18, .68, .88)), (1, (.38, .86, 1.0))])
    glow = N.v('DOT_PRODUCT', d, bake_ray_vec(N))
    glow = N.m('POWER', N.m('MAXIMUM', glow, 0.), 7.)
    c = N.mix(1., c, N.v('SCALE', (.30, .62, .66), scale=glow), 'ADD')
    N.set(go, '_0', c); return g

def bake_ray_vec(N):
    cx = N.n('ShaderNodeCombineXYZ')
    for i, k in enumerate('XYZ'): N.set(cx, k, N.val((-.35, .7, .6)[i], 'Ray'+k))
    return N.v('NORMALIZE', cx.outputs[0])

def make_world(sc, tsec):
    w = bpy.data.worlds.new('Ocean'); sc.world = w; w.node_tree.nodes.clear(); N = NT(w.node_tree)
    d = N.n('ShaderNodeTexCoord').outputs['Generated']
    d = N.v('NORMALIZE', d)
    g = N.n('ShaderNodeGroup', {'node_tree': ocean_group()}); N.set(g, '_0', d); base = g.outputs[0]
    s = bake_ray_vec(N)
    # angular god-rays round the (camera-tracked) sun direction
    u = N.v('NORMALIZE', N.v('CROSS_PRODUCT', s, (.13, .21, .97))); v = N.v('CROSS_PRODUCT', s, u)
    ang = N.m('ARCTAN2', N.v('DOT_PRODUCT', d, u), N.v('DOT_PRODUCT', d, v))
    t = N.val(0., 'T')
    def rays(freq, spd, lo, hi, seed):
        cs = N.n('ShaderNodeCombineXYZ', X=N.m('MULTIPLY', N.m('SINE', ang), freq), Y=N.m('MULTIPLY', N.m('COSINE', ang), freq), Z=seed)
        n = N.n('ShaderNodeTexNoise', {'noise_dimensions': '4D'}, Vector=cs.outputs[0], W=N.m('MULTIPLY', t, spd), Scale=1., Detail=1.5)
        return N.smooth(n.outputs[0], lo, hi)
    r = N.m('ADD', N.m('MULTIPLY', rays(5., .55, .46, .68, 1.), .75), N.m('MULTIPLY', rays(15., .9, .48, .72, 5.), .55))
    c = N.v('DOT_PRODUCT', d, s)
    fall = N.m('MULTIPLY', N.smooth(c, .05, .95), N.m('SUBTRACT', 1.15, N.smooth(c, .86, 1.0)))
    col = N.mix(1., base, N.v('SCALE', (.26, .62, .74), scale=N.m('MULTIPLY', r, fall)), 'ADD')
    # far particulate / caustic mottling so no region is a flat fill
    n = N.n('ShaderNodeTexNoise', {'noise_dimensions': '4D'}, Vector=N.v('ADD', N.v('SCALE', d, scale=5.), N.n('ShaderNodeCombineXYZ', Z=N.m('MULTIPLY', t, -.5)).outputs[0]), W=N.m('MULTIPLY', t, .35), Scale=1., Detail=4.)
    col = N.mix(1., col, N.ramp(n.outputs[0], [(.32, (.70, .74, .78)), (.7, (1.3, 1.25, 1.2))]), 'MULTIPLY')
    bg = N.n('ShaderNodeBackground', Color=col, Strength=1.0)
    N.n('ShaderNodeOutputWorld', _0=bg)
    return w

def bake_env(sc, frames, cam_fn, ray=(-.42, .80, -.62), tfn=lambda f: f/FPS):
    """keep the sun shafts entering from the top-left of frame, whatever the camera does"""
    for tr in (sc.world.node_tree, ocean_group()):
        D = []
        for f in frames: D.append((cam_fn(f).to_3x3() @ Vector(ray)).normalized())
        for i, k in enumerate('XYZ'): bake_fc(tr, 'nodes["Ray%s"].outputs[0].default_value' % k, None, frames, [d[i] for d in D])
    bake_node(sc.world.node_tree, 'T', frames, tfn)

# ---------------------------------------------------------------- materials
FOG_K = {'k': .035, 'start': 7.}
CAUST = {'dir': Vector((-.45, -.45, .77)).normalized(), 'amt': 1.0, 'scale': 1.15}
MATS_T = []     # materials with an animated T value

def new_mat(name):
    m = bpy.data.materials.new(name); m.node_tree.nodes.clear(); return m, NT(m.node_tree)

def finish(m, N, sh, fog=True, shadow_clear=False):
    if isinstance(sh, bpy.types.Node): sh = sh.outputs[0]
    lp = N.n('ShaderNodeLightPath')
    if fog:
        f = N.m('SUBTRACT', 1., N.m('EXPONENT', N.m('MULTIPLY', N.m('MAXIMUM', N.m('SUBTRACT', lp.outputs['Ray Length'], FOG_K['start']), 0.), -FOG_K['k'])))
        g = N.n('ShaderNodeGroup', {'node_tree': ocean_group()})
        N.set(g, '_0', N.v('SCALE', N.n('ShaderNodeNewGeometry').outputs['Incoming'], scale=-1.))
        sh = N.n('ShaderNodeMixShader', _0=f, _1=sh, _2=N.n('ShaderNodeEmission', _0=g.outputs[0])).outputs[0]
    if shadow_clear:
        sh = N.n('ShaderNodeMixShader', _0=lp.outputs['Is Shadow Ray'], _1=sh, _2=N.n('ShaderNodeBsdfTransparent', _0=(.9, .97, 1.))).outputs[0]
    N.n('ShaderNodeOutputMaterial', _0=sh); return m

def caustic(N, m):
    """projected sun caustics: bright cell borders of a warped, evolving Voronoi"""
    geo = N.n('ShaderNodeNewGeometry'); D = CAUST['dir']
    a = D.cross(Vector((0, 0, 1))).normalized(); b = D.cross(a)
    p = N.n('ShaderNodeCombineXYZ', X=N.v('DOT_PRODUCT', geo.outputs['Position'], a), Y=N.v('DOT_PRODUCT', geo.outputs['Position'], b)).outputs[0]
    t = N.val(0., 'T'); MATS_T.append(m)
    w = N.n('ShaderNodeTexNoise', {'noise_dimensions': '4D'}, Vector=p, W=N.m('MULTIPLY', t, .5), Scale=1.3, Detail=1.).outputs[1]
    p2 = N.v('ADD', p, N.v('SCALE', N.v('SUBTRACT', w, (.5, .5, .5)), scale=1.1))
    e = N.n('ShaderNodeTexVoronoi', {'voronoi_dimensions': '4D', 'feature': 'SMOOTH_F1'}, Vector=p2, W=N.m('MULTIPLY', t, .9), Scale=CAUST['scale'], Smoothness=.35).outputs[0]
    k = N.m('POWER', N.smooth(e, .25, .95), 2.2)
    fac = N.smooth(N.v('DOT_PRODUCT', geo.outputs['Normal'], D), .0, .7)
    return N.m('MULTIPLY', N.m('MULTIPLY', k, fac), CAUST['amt'])

def principled(name, color, metallic=0., rough=.4, bump=None, caus=.0, coat=0., spec=.5, emis=None, noise_rough=0., brushed=None, fog=True, wear=0.):
    """bump: (scale, strength); brushed: axis stretch vec for titanium brushing"""
    m, N = new_mat(name); tc = N.n('ShaderNodeTexCoord').outputs['Object']; col = color
    b = N.n('ShaderNodeBsdfPrincipled', Metallic=metallic, Roughness=rough)
    if wear:
        n = N.n('ShaderNodeTexNoise', Vector=tc, Scale=2.3, Detail=7., Roughness=.65).outputs[0]
        col = N.mix(N.m('MULTIPLY', N.smooth(n, .50, .72), wear), (*color, 1), tuple(c*.45+.015 for c in color))
    N.set(b, 'Base Color', col)
    b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = .12; b.inputs['Specular IOR Level'].default_value = spec
    if noise_rough or brushed:
        vec = N.v('MULTIPLY', tc, brushed or (1, 1, 1))
        n = N.n('ShaderNodeTexNoise', Vector=vec, Scale=6. if brushed else 5., Detail=6.).outputs[0]
        N.set(b, 'Roughness', N.m('MULTIPLY_ADD', n, noise_rough*2 or .1, rough-(noise_rough or .05)))
        if brushed: N.set(b, 'Normal', N.n('ShaderNodeBump', Strength=.10, Distance=.01, Height=n).outputs[0]); b.inputs['Anisotropic'].default_value = .45
    if bump:
        n = N.n('ShaderNodeTexNoise', Vector=tc, Scale=bump[0], Detail=5.).outputs[0]
        N.set(b, 'Normal', N.n('ShaderNodeBump', Strength=bump[1], Distance=.02, Height=n).outputs[0])
    if emis: N.set(b, 'Emission Color', emis[0]); N.set(b, 'Emission Strength', emis[1])
    sh = b.outputs[0]
    if caus:
        em = N.n('ShaderNodeEmission', _0=N.mix(.35 if not metallic else .75, (*color, 1), (.55, .95, 1.)), _1=N.m('MULTIPLY', caustic(N, m), caus))
        sh = N.n('ShaderNodeAddShader', _0=sh, _1=em).outputs[0]
    return finish(m, N, sh, fog)

def emission(name, color, strength=1., fog=False, anim=False):
    m, N = new_mat(name)
    return finish(m, N, N.n('ShaderNodeEmission', _0=color, _1=N.val(strength, 'E')), fog)

def twill_images():
    """2x2 twill carbon weave with individual fibre striations, made with numpy"""
    if 'twill_c' in bpy.data.images: return bpy.data.images['twill_c'], bpy.data.images['twill_h']
    S = 1024; T = 8; y, x = np.mgrid[0:S, 0:S].astype(np.float32)/S*T
    cx, cy = np.floor(x).astype(int), np.floor(y).astype(int); warp = ((cx+cy) % 4) < 2
    fx, fy = x-cx, y-cy
    # length position along a 2-cell float for the crown of each tow
    pw = ((y+cx) % 4)/2 % 1; pf = ((x+cy) % 4)/2 % 1
    rng = np.random.default_rng(4); fib = rng.random((T*28,)).astype(np.float32)
    sx = fib[(x*28).astype(int) % (T*28)]; sy = fib[(y*28).astype(int) % (T*28)]
    prof = lambda t: np.sqrt(np.clip(1-(2*t-1)**2*.92, 0, 1))
    h = np.where(warp, prof(fx)*(.55+.45*np.sin(np.pi*np.clip(pw, 0, 1))), prof(fy)*(.5+.45*np.sin(np.pi*np.clip(pf, 0, 1))))
    st = np.where(warp, sx, sy); h = h+.10*st
    c = np.where(warp, .085, .030)*(.55+.9*st)*(.35+.65*h)
    out = []
    for nm, a in (('twill_c', c), ('twill_h', h/h.max())):
        im = bpy.data.images.new(nm, S, S, float_buffer=True, is_data=True); px = np.ones((S, S, 4), np.float32); px[..., :3] = a[..., None]
        im.pixels.foreach_set(px.ravel()); im.pack(); out.append(im)
    return out

def carbon(name='Carbon', rough=.36, caus=.5, bands=None, scale=(7, 7), coat=.35, matte_attr=False, rot=math.pi/4):
    """braided carbon; bands = [(u0,u1)] yellow safety bands on UV.x"""
    m, N = new_mat(name); uv = N.n('ShaderNodeTexCoord').outputs['UV']; ic, ih = twill_images()
    mp = N.n('ShaderNodeMapping', Vector=uv); mp.inputs['Scale'].default_value = (*scale, 1); mp.inputs['Rotation'].default_value = (0, 0, 0)
    q = mp.outputs[0]
    if rot:
        mp2 = N.n('ShaderNodeMapping', Vector=q); mp2.inputs['Rotation'].default_value = (0, 0, rot); mp2.inputs['Scale'].default_value = (math.sqrt(2)/2*1.0,)*2+(1,); q = mp2.outputs[0]
    c = N.n('ShaderNodeTexImage', {'image': ic}, Vector=q).outputs[0]; h = N.n('ShaderNodeTexImage', {'image': ih}, Vector=q).outputs[0]
    b = N.n('ShaderNodeBsdfPrincipled', Roughness=rough); b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = .16
    col = N.v('MULTIPLY', c, (1.05, 1.12, 1.25)); bs = .75
    alb = N.mix(.5, (.10, .14, .17, 1), (.3, .6, .7, 1)); mask = None
    if bands:
        u = N.n('ShaderNodeSeparateXYZ', _0=uv).outputs[0]
        for a0, a1 in bands:
            k = N.m('MULTIPLY', N.m('GREATER_THAN', u, a0), N.m('LESS_THAN', u, a1)); mask = k if mask is None else N.m('ADD', mask, k)
        wear = N.smooth(N.n('ShaderNodeTexNoise', Vector=uv, Scale=26., Detail=6.).outputs[0], .60, .68)
        mask = N.m('MULTIPLY', mask, N.m('SUBTRACT', 1., N.m('MULTIPLY', wear, .8)))
        col = N.mix(mask, col, (.98, .44, .01)); alb = N.mix(mask, alb, (.82, .34, .01)); bs = N.m('SUBTRACT', .75, N.m('MULTIPLY', mask, .55))
    N.set(b, 'Base Color', col)
    N.set(b, 'Normal', N.n('ShaderNodeBump', Strength=bs, Distance=.012, Height=h).outputs[0])
    sh = b.outputs[0]
    if caus: sh = N.n('ShaderNodeAddShader', _0=sh, _1=N.n('ShaderNodeEmission', _0=alb, _1=N.m('MULTIPLY', caustic(N, m), caus * 0.72))).outputs[0]
    return finish(m, N, sh)

def glass(name, ior=1.333, color=(.86, .97, 1.), rough=0., edge=0., fog=True, foam=None):
    """clear dielectric; edge adds a fresnel-weighted cyan-white rim so silhouettes read; foam=(scale, lo, hi, amount)"""
    m, N = new_mat(name); g = N.n('ShaderNodeBsdfGlass', Color=color, Roughness=rough, IOR=ior); sh = g.outputs[0]
    if edge:
        lw = N.n('ShaderNodeLayerWeight', Blend=.32).outputs['Facing']
        sh = N.n('ShaderNodeAddShader', _0=sh, _1=N.n('ShaderNodeEmission', _0=(.55, .93, 1.), _1=N.m('MULTIPLY', N.m('POWER', lw, 2.5), edge))).outputs[0]
    if foam:
        geo = N.n('ShaderNodeNewGeometry'); p = geo.outputs['Position']
        n = N.n('ShaderNodeTexNoise', Vector=p, Scale=foam[0], Detail=8., Roughness=.7).outputs[0]
        k = N.smooth(n, foam[1], foam[2])
        k = N.m('MAXIMUM', N.m('MULTIPLY', k, foam[3]), N.m('MULTIPLY', N.smooth(geo.outputs['Pointiness'], .53, .62), .6))
        fo = N.n('ShaderNodeAddShader', _0=N.n('ShaderNodeBsdfDiffuse', _0=(.85, .97, 1.)), _1=N.n('ShaderNodeEmission', _0=(.45, .85, .95), _1=.28))
        sh = N.n('ShaderNodeMixShader', _0=k, _1=sh, _2=fo).outputs[0]
    return finish(m, N, sh, fog, shadow_clear=True)

# ---------------------------------------------------------------- meshes
def link(o, parent=None, sc=None):
    (sc or bpy.context.scene).collection.objects.link(o)
    if parent: o.parent = parent
    return o
def mesh_obj(name, V, F, mat=None, parent=None, smooth=True, uv=None, angle=None):
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.update()
    if smooth: me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
    if angle is not None: me.set_sharp_from_angle(angle=angle)
    if uv is not None:
        l = me.uv_layers.new(name='UVMap'); idx = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', idx)
        l.data.foreach_set('uv', np.asarray(uv, np.float32)[idx].ravel())
    if mat: me.materials.append(mat)
    return link(bpy.data.objects.new(name, me), parent)
def empty(name, parent=None):
    o = bpy.data.objects.new(name, None); return link(o, parent)

def lathe(name, prof, mat, parent=None, n=96, axis='X', caps=False, angle=.6, arc=2*math.pi):
    """prof = [(x, r)] revolved about X"""
    V = []; F = []; m = len(prof); full = arc > 6.28; nn = n if full else n+1
    for i in range(nn):
        t = arc*i/n; c, s = math.cos(t), math.sin(t)
        for x, r in prof: V.append((x, r*c, r*s))
    for i in range(n):
        j = (i+1) % nn
        for k in range(m-1): F.append((i*m+k, j*m+k, j*m+k+1, i*m+k+1))
    o = mesh_obj(name, V, F, mat, parent, angle=angle)
    if axis == 'Z': o.rotation_euler = (0, -math.pi/2, 0)
    if axis == 'Y': o.rotation_euler = (0, 0, math.pi/2)
    return o
def torus(name, R, r, mat, parent=None, x=0., n=96, m=14, **k):
    return lathe(name, [(x+r*math.cos(a), R+r*math.sin(a)) for a in np.linspace(0, 2*math.pi, m+1)], mat, parent, n, angle=None, **k)
def box(name, size, loc, mat, parent=None, bevel=.02, rot=(0, 0, 0), seg=3):
    x, y, z = (s/2 for s in size); V = [(a*x, b*y, c*z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = mesh_obj(name, V, F, mat, parent, angle=.6); o.location = loc; o.rotation_euler = rot
    if bevel: b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = seg
    return o
def tube(name, pts, r, mat, parent=None, n=10, taper=None):
    V, F = tube_geo([Vector(p) for p in pts], r, n, taper); return mesh_obj(name, V, F, mat, parent)
def tube_geo(P, r, n=6, taper=None, off=0):
    V = []; F = []; up = Vector((.31, .52, .79)); m = len(P)
    for i, p in enumerate(P):
        t = (P[min(i+1, m-1)]-P[max(i-1, 0)]); t = t.normalized() if t.length > 1e-9 else Vector((1, 0, 0))
        a = t.cross(up).normalized(); b = t.cross(a); rr = r*(taper(i/(m-1)) if taper else 1)
        for k in range(n):
            q = 2*math.pi*k/n; V.append(p+(a*math.cos(q)+b*math.sin(q))*rr)
    for i in range(m-1):
        for k in range(n): F.append((off+i*n+k, off+i*n+(k+1) % n, off+(i+1)*n+(k+1) % n, off+(i+1)*n+k))
    return V, F
def bolt_mesh(name, mat, r=.05, h=.04):
    """hex head on a washer with a domed crown and socket recess, along +Z"""
    V = []; F = []; n = 48
    hexr = lambda t: r*math.cos(math.pi/6)/math.cos((t % (math.pi/3))-math.pi/6)
    rings = [(lambda t: r*1.35, 0), (lambda t: r*1.35, h*.22), (lambda t: r*1.28, h*.3), (hexr, h*.3), (hexr, h*.9), (lambda t: hexr(t)*.9, h*1.05), (lambda t: r*.5, h*1.1), (lambda t: r*.44, h*1.05), (lambda t: r*.42, h*.6), (lambda t: 1e-4, h*.6)]
    for fn, z in rings:
        for i in range(n): t = 2*math.pi*i/n; V.append((fn(t)*math.cos(t), fn(t)*math.sin(t), z))
    for k in range(len(rings)-1):
        for i in range(n): F.append((k*n+i, k*n+(i+1) % n, (k+1)*n+(i+1) % n, (k+1)*n+i))
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.polygons.foreach_set('use_smooth', [True]*len(F)); me.set_sharp_from_angle(angle=.5); me.materials.append(mat); return me
def ring_bolts(me, parent, x, R, n, radial=True, phase=0., face=1):
    out = []
    for i in range(n):
        t = 2*math.pi*(i+phase)/n; o = link(bpy.data.objects.new('bolt', me), parent); d = Vector((0, math.cos(t), math.sin(t)))
        o.location = (x, R*d.y, R*d.z); o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = (d if radial else Vector((face, 0, 0))).to_track_quat('Z', 'Y'); out.append(o)
    return out
def ico(name, sub, mat):
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set('use_smooth', [True]*len(me.polygons)); me.materials.append(mat); return me

def text(s, size, mat, parent, loc, align='LEFT', extrude=.0, outline=None, om=None, font=FONT):
    def mk(nm, off, z, mt):
        c = bpy.data.curves.new(nm, 'FONT'); c.body = s; c.size = size; c.align_x = align; c.align_y = 'CENTER'; c.extrude = extrude; c.offset = off
        if font: c.font = bpy.data.fonts.load(font, check_existing=True)
        c.materials.append(mt); o = link(bpy.data.objects.new(nm, c), parent); o.location = (loc[0], loc[1], loc[2]+z); return o
    o = mk('txt '+s, 0, 0, mat); r = [o]
    if outline: r.append(mk('txtbg '+s, outline, -.004*size/.05, om))
    for q in r: camera_only(q)
    return r
def camera_only(o):
    for a in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_shadow', 'visible_volume_scatter'): setattr(o, a, False)

# ---------------------------------------------------------------- point-instanced bubbles (geometry nodes)
def emitter(name, P, V, R, inst_me, frames, tfn, wobble=.03, wrap=None, parent=None, spin=False, grow=None, stretch=None):
    """P,V (n,3), R (n): position = P + V*t (+wobble); wrap=(min,max) box modulo, instances shrink to 0 at its faces.
    grow=(attr birth array, life): scale in at birth, out at death"""
    n = len(P); me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in P], [], [])
    for nm, tp, d in (('vel', 'FLOAT_VECTOR', V), ('rad', 'FLOAT', R)):
        a = me.attributes.new(nm, tp, 'POINT'); a.data.foreach_set('vector' if tp == 'FLOAT_VECTOR' else 'value', np.asarray(d, np.float32).ravel())
    ph = me.attributes.new('ph', 'FLOAT', 'POINT'); ph.data.foreach_set('value', np.random.default_rng(3).random(n).astype(np.float32)*6.28)
    if grow is not None: b = me.attributes.new('birth', 'FLOAT', 'POINT'); b.data.foreach_set('value', np.asarray(grow[0], np.float32))
    o = link(bpy.data.objects.new(name, me), parent)
    so = bpy.data.objects.new(name+'_inst', inst_me)
    g = bpy.data.node_groups.new(name+'_gn', 'GeometryNodeTree'); N = NT(g)
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi = N.n('NodeGroupInput'); go = N.n('NodeGroupOutput'); t = N.val(0., 'T')
    def attr(nm, tp='FLOAT'): nd = N.n('GeometryNodeInputNamedAttribute', {'data_type': tp}); nd.inputs[0].default_value = nm; return nd.outputs[0]
    age = t if grow is None else N.m('MAXIMUM', N.m('SUBTRACT', t, attr('birth')), 0.) if len(grow) < 3 else N.m('FLOORED_MODULO', N.m('SUBTRACT', t, attr('birth')), grow[1])
    pos = N.v('ADD', N.n('GeometryNodeInputPosition').outputs[0], N.v('SCALE', attr('vel', 'FLOAT_VECTOR'), scale=age))
    if wobble:
        q = N.m('ADD', N.m('MULTIPLY', t, 7.), attr('ph'))
        pos = N.v('ADD', pos, N.v('SCALE', N.n('ShaderNodeCombineXYZ', X=N.m('SINE', q), Y=N.m('COSINE', q), Z=N.m('SINE', N.m('MULTIPLY', q, 1.7))).outputs[0], scale=wobble))
    sc = attr('rad')
    if wrap:
        w = N.t.nodes.new('ShaderNodeVectorMath'); w.operation = 'WRAP'; N.set(w, '_0', pos); N.set(w, '_1', wrap[1]); N.set(w, '_2', wrap[0]); pos = w.outputs[0]
        half = [(b-a)/2 for a, b in zip(*wrap)]; mid = [(b+a)/2 for a, b in zip(*wrap)]
        e = N.v('DIVIDE', N.v('ABSOLUTE', N.v('SUBTRACT', pos, mid)), half); x = N.n('ShaderNodeSeparateXYZ', _0=e)
        k = N.m('MAXIMUM', N.m('MAXIMUM', x.outputs[0], x.outputs[1]), x.outputs[2]); sc = N.m('MULTIPLY', sc, N.m('SUBTRACT', 1., N.smooth(k, .86, .97)))
    if grow is not None: sc = N.m('MULTIPLY', sc, N.m('MULTIPLY', N.smooth(age, .0, grow[1]*.08), N.m('SUBTRACT', 1., N.smooth(age, grow[1]*.75, grow[1]))))
    sp = N.n('GeometryNodeSetPosition'); N.set(sp, '_0', gi.outputs[0]); N.set(sp, 'Position', pos)
    oi = N.n('GeometryNodeObjectInfo'); oi.inputs[0].default_value = so
    ip = N.n('GeometryNodeInstanceOnPoints'); N.set(ip, 'Points', sp.outputs[0]); N.set(ip, 'Instance', oi.outputs['Geometry'])
    if stretch: sc = N.v('MULTIPLY', N.n('ShaderNodeCombineXYZ', X=sc, Y=sc, Z=sc).outputs[0], stretch)
    N.set(ip, 'Scale', sc)
    if spin:
        h = attr('ph'); N.set(ip, 'Rotation', N.n('ShaderNodeCombineXYZ', X=N.m('MULTIPLY_ADD', t, 5., h), Y=N.m('MULTIPLY_ADD', t, 3.5, N.m('MULTIPLY', h, 2.)), Z=h).outputs[0])
    N.set(go, '_0', ip.outputs[0])
    md = o.modifiers.new('gn', 'NODES'); md.node_group = g
    bake_node(g, 'T', frames, tfn); return o

def bake_mats(frames, tfn=lambda f: f/FPS):
    for m in set(MATS_T):
        for nd in m.node_tree.nodes:
            if nd.type == 'VALUE' and nd.name.startswith('T') and nd.name[1:2] in ('', '.'): bake_node(m.node_tree, nd.name, frames, tfn)

# ---------------------------------------------------------------- camera & light
def look(eye, target, roll=0., up=Vector((0, 0, 1))):
    eye, target = Vector(eye), Vector(target); z = (eye-target).normalized(); x = up.cross(z).normalized(); y = z.cross(x)
    M = Matrix((x, y, z)).transposed().to_4x4(); M = Matrix.Translation(eye) @ M @ Matrix.Rotation(roll, 4, 'Z'); return M
def camera(sc, lens=40, clip=(.02, 400)):
    c = bpy.data.cameras.new('Cam'); c.sensor_fit = 'VERTICAL'; c.sensor_height = 36; c.lens = lens; c.clip_start, c.clip_end = clip
    o = link(bpy.data.objects.new('Cam', c)); sc.camera = o; return o
def project(M, lens, P):
    """-> u, v in 0..1 of the 9:16 frame (v from the top)"""
    q = np.asarray(M.inverted())@np.c_[P, np.ones(len(P))].T; z = -q[2]; k = lens/36
    return .5+q[0]/z*k*16/9, .5-q[1]/z*k
def fit(dirv, lens, P, rect, roll=0., it=14, up=Vector((0, 0, 1))):
    """camera looking along -dirv whose projection of P exactly fits rect=(u0,v0,u1,v1); returns the matrix"""
    P = np.asarray(P); d = Vector(dirv).normalized(); tgt = Vector(P.mean(0)); D = 14.
    for _ in range(it):
        M = look(tgt+d*D, tgt, roll, up); u, v = project(M, lens, P); w, h = u.max()-u.min(), v.max()-v.min()
        s = max(w/(rect[2]-rect[0]), h/(rect[3]-rect[1])); D *= s
        M = look(tgt+d*D, tgt, roll, up); u, v = project(M, lens, P); k = lens/36
        du = (u.max()+u.min())/2-(rect[0]+rect[2])/2; dv = (v.max()+v.min())/2-(rect[1]+rect[3])/2
        R = M.to_3x3(); tgt = tgt+R @ Vector((du*D/k*9/16, -dv*D/k, 0))
    return look(tgt+d*D, tgt, roll, up)
def shake(f, amp, seed=0., freq=.9):
    return Vector((noise.noise(Vector((f*freq, seed, 0))), noise.noise(Vector((f*freq, seed+9, 0))), noise.noise(Vector((f*freq, seed+17, 0)))))*amp
def sun(dirv, strength, color=(1, .97, .9), angle=.03, name='Sun'):
    l = bpy.data.lights.new(name, 'SUN'); l.energy = strength; l.color = color; l.angle = angle; o = link(bpy.data.objects.new(name, l)); o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector(dirv).to_track_quat('Z', 'Y'); return o
def area(loc, target, size, power, color=(1, 1, 1), name='Area', parent=None, cam=False):
    l = bpy.data.lights.new(name, 'AREA'); l.shape = 'RECTANGLE'; l.size, l.size_y = size; l.energy = power; l.color = color; o = link(bpy.data.objects.new(name, l), parent)
    o.matrix_local = look(loc, target); o.visible_camera = cam; return o
def point(loc, power, color=(1, 1, 1), r=.1, name='Point', parent=None):
    l = bpy.data.lights.new(name, 'POINT'); l.energy = power; l.color = color; l.shadow_soft_size = r; o = link(bpy.data.objects.new(name, l), parent); o.location = loc; o.visible_camera = False; return o