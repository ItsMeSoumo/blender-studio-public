"""Builds the five sets of "Why a Deep-Sea Sub Implodes in 40 Milliseconds" from nothing but code.
   blender -b --python build_scene.py -- <set A..E> <out.blend>
   A plunge + pressure orbit (000-141, and 641-719 behind the bubble curtain)   B gauge slam (142-202)
   C macro crack + bolt shear (203-291)   D cabin + blink shutter (292-413)   E collapse + water slam + flash (414-640)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
import lib
RANGES = {'A': [(0, 141), (641, 719)], 'B': [(142, 202)], 'C': [(203, 291)], 'D': [(292, 413)], 'E': [(414, 640)]}
SWAP = 640
YEL = (0.98, .44, .01)
rng = np.random.default_rng(11); random.seed(5)

def reset(k, clamp_ind=6.):
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.name = 'Set_'+k
    s.render.engine = 'CYCLES'; s.render.fps = FPS; s.frame_start, s.frame_end = RANGES[k][0]
    r = s.render; r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
    r.use_motion_blur = True; r.motion_blur_shutter = .5; r.image_settings.file_format = 'PNG'; r.use_persistent_data = False
    s.view_settings.view_transform = 'AgX'; s.view_settings.look = 'AgX - Medium High Contrast'; s.view_settings.exposure = -.45
    c = s.cycles; c.samples = 48; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.use_adaptive_sampling = True; c.adaptive_threshold = .02
    c.max_bounces = 12; c.transmission_bounces = 10; c.transparent_max_bounces = 16; c.glossy_bounces = 4; c.diffuse_bounces = 3
    c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = clamp_ind; c.sample_clamp_direct = 0; c.blur_glossy = .5
    lib.MATS_T.clear(); return s

def compositor(s, streak_frames=None, streak_fn=None, fog=.12, thr=1.6):
    t = bpy.data.node_groups.new('Comp', 'CompositorNodeTree'); s.compositing_node_group = t; N = NT(t)
    t.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = N.n('CompositorNodeRLayers'); rl.scene = s
    g = N.n('CompositorNodeGlare', Image=rl.outputs[0], Type='Fog Glow', Threshold=thr, Strength=fog, Size=.5); out = g.outputs[0]
    if streak_fn:
        k = N.val(0., 'Streak')
        g2 = N.n('CompositorNodeGlare', Image=out, Type='Streaks', Threshold=9., Strength=k, Streaks=7, Iterations=4, Fade=.93, Streaks_Angle=.2, Tint=(1., .72, .30)); out = g2.outputs[0]
        g3 = N.n('CompositorNodeGlare', Image=out, Type='Fog Glow', Threshold=7., Strength=k, Size=.75, Tint=(1., .78, .42)); out = g3.outputs[0]
        bake_node(t, 'Streak', streak_frames, streak_fn)
    N.n('NodeGroupOutput', _0=out)

def cap_ellipse(x0, x1, r0, r1, n=24):
    return [(x0+(x1-x0)*math.sin(a), r1+(r0-r1)*math.cos(a)) for a in np.linspace(0, math.pi/2, n)]

# =============================================================== the submarine (axis +X = nose, +Z = up)
TX0, TX1, RAD = -1.75, 1.55, 1.0
def materials():
    M = {}
    M['yel'] = principled('SafetyYellow', YEL, rough=.30, coat=.5, caus=.28, wear=.24, noise_rough=.05)
    M['ti'] = principled('BrushedTitanium', (.66, .70, .73), 1., .24, caus=.45, brushed=(1.2, 9, 9), noise_rough=.05)
    M['steel'] = principled('Steel', (.50, .54, .57), 1., .30, caus=.3, noise_rough=.07)
    M['dark'] = principled('DarkRubber', (.035, .05, .06), 0., .5, caus=.3, bump=(30, .2))
    M['white'] = principled('WhitePaint', (.78, .82, .82), 0., .35, coat=.3, caus=.7, wear=.3)
    M['acryl'] = glass('Acrylic', 1.49, (.88, .98, 1.), edge=.35)
    M['lamp'] = emission('Lamp', (.85, .97, 1.), 14.)
    M['carbon'] = carbon('CarbonHull', bands=[(.06, .15), (.85, .94)], scale=(5, 9), caus=.40)
    M['in'] = principled('CabinGlow', (.9, .75, .5), 0., .6, emis=((1., .62, .25), 1.6))
    return M

def build_sub(M, intact=True, split=False):
    root = empty('SubRoot'); F = empty('Front', root); B = empty('Back', root); mid = empty('Mid', root)
    bt = bolt_mesh('HexBolt', M['ti'], .052, .05); bs = bolt_mesh('HexBoltS', M['steel'], .034, .03)
    if intact:
        n = 144; xs = np.linspace(TX0, TX1, 40); V = []; UV = []; Fc = []
        for i, x in enumerate(xs):
            for j in range(n+1):
                t = 2*math.pi*j/n; V.append((x, math.cos(t), math.sin(t))); UV.append((i/39, j/n))
        for i in range(39):
            for j in range(n): Fc.append((i*(n+1)+j, i*(n+1)+j+1, (i+1)*(n+1)+j+1, (i+1)*(n+1)+j))
        mesh_obj('CarbonTube', V, Fc, M['carbon'], mid, uv=UV)
    # titanium collars with stepped flanges, seal groove and bolt circles; yellow outer bands
    for P, x, s in ((F, TX1, 1), (B, TX0, -1)):
        pr = [(-.10, 1.0), (-.10, 1.045), (0, 1.055), (.02, 1.10), (.16, 1.10), (.18, 1.07), (.20, 1.07), (.22, 1.13), (.36, 1.13), (.385, 1.10), (.40, 1.03)]
        lathe('Collar', [(x+s*a, r) for a, r in pr], M['ti'], P, 128); ring_bolts(bt, P, x+s*.09, 1.10, 24); ring_bolts(bs, P, x+s*.29, 1.13, 36, phase=.5)
        lathe('YellowCollar', [(x+s*a, r) for a, r in ((.40, 1.02), (.40, 1.085), (.42, 1.10), (.78, 1.10), (.80, 1.085), (.80, 1.0))], M['yel'], P, 128)
        lathe('SealRing', [(x+s*.80, .9), (x+s*.80, 1.05), (x+s*.84, 1.05), (x+s*.84, .9)], M['dark'], P, 96)
        lathe('EndPlate', [(x+s*.02, .99), (x+s*.03, .02)], M['steel'], P, 64)
    # front titanium hemisphere + acrylic viewport
    x = TX1+.84; pr = [(x+.95*math.sin(a), 1.04*math.cos(a)) for a in np.linspace(0, 1.03, 30)]
    lathe('FrontDome', pr, M['ti'], F, 128); xe, re = pr[-1]
    lathe('PortRing', [(xe-.06, re+.09), (xe+.05, re+.10), (xe+.10, re+.06), (xe+.11, re-.03), (xe+.04, re-.06)], M['steel'], F, 96); ring_bolts(bs, F, xe+.085, re+.03, 18, radial=False)
    lathe('PortAcrylic', cap_ellipse(xe+.06, xe+.40, re-.03, .001, 20), M['acryl'], F, 72)
    lathe('PortInner', [(xe-.05, re-.04), (xe-.25, .30), (xe-.28, .001)], M['in'], F, 48)
    # rear fairing: yellow boat-tail + white stripe + tail thruster
    x = TX0-.84; prof = [(0, 1.03), (-.35, 1.0), (-.85, .86), (-1.35, .62), (-1.75, .40), (-1.95, .30)]
    from numpy import interp
    xx = np.linspace(0, -1.95, 40); rr = np.interp(-xx, [-p[0] for p in prof], [p[1] for p in prof]); rr = np.convolve(np.pad(rr, 3, 'edge'), np.ones(7)/7, 'valid')
    lathe('TailFairing', [(x+a, b) for a, b in zip(xx, rr)], M['yel'], B, 112)
    lathe('TailStripe', [(x+a, np.interp(-a, -xx, rr)+.006) for a in (-.40, -.46, -.52, -.58)], M['white'], B, 112)
    for a in (-.2, -.95): torus('PanelSeam', np.interp(-a, -xx, rr)+.0, .010, M['dark'], B, x+a)
    xt = x-2.0; lathe('Hub', [(xt+.1, .30), (xt-.05, .27), (xt-.30, .16), (xt-.42, .001)], M['steel'], B, 48)
    lathe('Duct', [(xt-.42, .56), (xt-.40, .53), (xt-.1, .50), (xt+.12, .55), (xt+.13, .59), (xt+.05, .64), (xt-.2, .62), (xt-.42, .57)], M['ti'], B, 96)
    prop = empty('Prop', B); prop.location = (xt-.16, 0, 0)
    for i in range(5):
        V = []; Fb = []
        for k, r in enumerate(np.linspace(.12, .48, 8)):
            tw = 1.0-.9*r; w = .10+.10*math.sin(r*5)
            for sg in (-1, 1): V.append((sg*w*math.sin(tw)*.8, sg*w*math.cos(tw), r))
            if k: Fb.append((2*k-2, 2*k-1, 2*k+1, 2*k))
        b = mesh_obj('Blade', V, Fb, M['steel'], prop); b.rotation_euler = (2*math.pi*i/5, 0, 0); q = b.modifiers.new('s', 'SOLIDIFY'); q.thickness = .02
    for i in range(4):   # cruciform tail fins, swept and tapered
        t = math.pi/4+i*math.pi/2; g = empty('FinA', B); g.rotation_euler = (t, 0, 0)
        V = []
        for yy in (-.035, .035): V += [(x-.75, yy, .82), (x-1.85, yy, .32), (x-2.35, yy*.5, 1.12), (x-1.75, yy*.5, 1.28)]
        f = mesh_obj('Fin', V, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], M['yel'], g, angle=.5); bv = f.modifiers.new('b', 'BEVEL'); bv.width = .025; bv.segments = 3
        box('FinCap', (.55, .05, .10), (x-2.04, 0, 1.22), M['dark'], g, .02, (0, math.radians(15), 0))
    # dorsal sail on the rear half, side pods, feet, lights, handles
    V = []; Fs = []; N1 = 28; H = [(0, 1.0), (.18, 1.0), (.36, .96), (.45, .84), (.48, .60), (.485, .02)]
    for h, sc in H:
        for j in range(N1): t = 2*math.pi*j/N1; V.append((x+.18+(.62*sc)*math.copysign(abs(math.cos(t))**.8, math.cos(t))-.12*h, .27*sc*math.copysign(abs(math.sin(t))**.8, math.sin(t)), .98+h))
    for k in range(len(H)-1):
        for j in range(N1): Fs.append((k*N1+j, k*N1+(j+1) % N1, (k+1)*N1+(j+1) % N1, (k+1)*N1+j))
    mesh_obj('Sail', V, Fs, M['yel'], B); tube('Mast', [(x+.1, 0, 1.4), (x+.05, 0, 1.92)], .022, M['steel'], B); lathe('MastTop', [(0, .001), (0, .05), (.10, .05), (.12, .001)], M['white'], B, 24, axis='Z').location = (x+.05, 0, 1.9)
    for P, xp in ((B, x+.40), (F, TX1+.62)):
        for sy in (-1, 1):
            g = empty('Pod', P); g.location = (xp, sy*1.30, .12); lathe('PodDuct', [(-.24, .22), (-.22, .20), (.2, .19), (.26, .22), (.24, .255), (-.1, .26), (-.24, .23)], M['yel'], g, 48); lathe('PodHub', [(-.2, .001), (-.16, .07), (.1, .08), (.2, .001)], M['steel'], g, 24)
            for q in range(3): box('Vane', (.10, .02, .36), (0, 0, 0), M['steel'], g, .004, (q*math.pi/3, 0, 0))
            box('PodArm', (.12, .25, .06), (xp, sy*1.12, .12), M['ti'], P, .015)
            box('Foot', (.62, .13, .09), (xp, sy*.62, -1.30), M['dark'], P, .03); tube('Leg', [(xp-.16, sy*.55, -.90), (xp-.2, sy*.62, -1.28)], .035, M['steel'], P); tube('Leg', [(xp+.16, sy*.55, -.90), (xp+.2, sy*.62, -1.28)], .035, M['steel'], P)
    for sy in (-.42, 0, .42):
        g = empty('LampG', F); g.location = (TX1+.98, sy, 1.10-.22*abs(sy)); g.rotation_euler = (0, .12, 0); lathe('LampCan', [(-.16, .001), (-.15, .07), (.05, .095), (.10, .10), (.10, .085)], M['dark'], g, 32); lathe('LampFace', [(.085, .086), (.09, .001)], M['lamp'], g, 32)
    tube('LampBar', [(TX1+.94, -.6, .93), (TX1+.94, -.42, 1.0), (TX1+.94, 0, 1.08), (TX1+.94, .42, 1.0), (TX1+.94, .6, .93)], .025, M['steel'], F)
    return dict(root=root, F=F, B=B, mid=mid, prop=prop)

def sub_points(root):
    bpy.context.view_layer.update(); P = []; inv = root.matrix_world.inverted()
    for o in bpy.data.objects:
        if o.type == 'MESH' and any(p == root for p in chain(o)):
            for c in o.bound_box if len(o.data.vertices) < 60 else [v.co for v in list(o.data.vertices)[::23]]: P.append(tuple(inv @ o.matrix_world @ Vector(c)))
    return np.array(P)
def chain(o):
    while o.parent: o = o.parent; yield o
def orient(nose, up=(0, 0, 1)):
    x = Vector(nose).normalized(); y = Vector(up).cross(x).normalized(); z = x.cross(y); return Matrix((x, y, z)).transposed().to_4x4()

# =============================================================== shared: bubble curtain + shards, in camera space
def shard_mesh(mat, seed=1):
    r = random.Random(seed); n = 11; top = []; pts = []
    for i in range(n):
        t = 2*math.pi*i/n; q = (.55+.6*r.random()); pts.append((q*1.5*math.cos(t), q*.62*math.sin(t)))
    V = []; F = []; th = .05
    for z in (th, -th):
        for x, y in pts: V.append((x, y, z+.35*y*y-.12*x*x))
        for x, y in pts: V.append((x*.5, y*.5, z+.35*y*y*.25-.03*x*x))
        V.append((0, 0, z))
    m = 2*n+1
    for s, o in ((0, 0), (1, m)):
        for i in range(n):
            j = (i+1) % n; q = [(o+i, o+j, o+n+j, o+n+i), (o+n+i, o+n+j, o+2*n)]
            F += q if not s else [a[::-1] for a in q]
    for i in range(n): j = (i+1) % n; F.append((i, m+i, m+j, j))
    me = bpy.data.meshes.new('Shard%d' % seed); me.from_pydata(V, [], F); me.update(); uv = me.uv_layers.new()
    for l in me.loops: v = V[l.vertex_index]; uv.data[l.index].uv = (v[0]*.16, v[1]*.16)
    me.materials.append(mat); return me

def curtain(cam, lens, frames, mats):
    """120-frame bubble wall: starts empty at 599, fully covers around 636-646 (the hidden set change), empty again by 716"""
    r = np.random.default_rng(77); bub, foam, carb = mats; k = 18/lens; fr = [f for f in frames if 597 <= f <= 720] or [599]
    T = lambda f: (f-640)/FPS
    def layer(name, n, z0, z1, size, spd, lo, hi, me, spin=False, pk=.33, xs=1.15, conc=2.6):
        z = z0+(z1-z0)*r.random(n)**.8; h = z*k; rad = size[0]*z**.6*(size[1]/size[0])**(r.random(n)**2.2)
        v = spd*(1+.5*r.random(n))*h*2; half = (h*1.12+rad)/v*FPS; a, b = lo+half, hi-half
        c = np.clip(r.beta(1+conc*pk*2, 1+conc*(1-pk)*2, n), 0, 1); tc = a+(b-a)*c
        x = (2*r.random(n)-1)*h*9/16*xs; V = np.c_[(r.random(n)-.5)*.5*h, v, 0*v]; P = np.c_[x, 0*x, -z]-V*((tc-640)/FPS)[:, None]
        o = emitter(name, P, V, rad, me, fr, T, wobble=.004, parent=cam, spin=spin); hide_outside(o, 599, 717); return o
    layer('CurtFar', 5200, 2.4, 6.0, (.012, .085), .95, 599, 716, bub, conc=2.2)
    layer('CurtMid', 1500, 1.0, 2.4, (.012, .10), 1.25, 600, 716, bub, conc=2.6)
    layer('CurtNear', 170, .45, 1.0, (.016, .085), 1.7, 603, 712, bub, conc=2.4)
    layer('CurtFoam', 7000, 1.2, 5.0, (.004, .016), 1.05, 599, 717, foam, conc=3.)
    for i in (1, 2, 3): layer('CurtShard%d' % i, 9, .8, 2.2, (.045, .12), 1.35, 606, 708, shard_mesh(carb, i), spin=True, conc=1.4, xs=.95)
    # milky micro-bubble haze that is opaque for a few frames while the set changes behind it
    m, N = new_mat('CurtainHaze'); a = N.val(0., 'A'); tc = N.n('ShaderNodeTexCoord').outputs['Object']; t = N.val(0., 'Th')
    p = N.v('SUBTRACT', tc, N.n('ShaderNodeCombineXYZ', Y=N.m('MULTIPLY', t, 9.)).outputs[0])
    n1 = N.n('ShaderNodeTexNoise', Vector=N.v('MULTIPLY', p, (1., .55, 1.)), Scale=.9, Detail=6., Roughness=.62).outputs[0]
    col = N.ramp(n1, [(.30, (.03, .30, .48)), (.5, (.12, .58, .76)), (.66, (.50, .98, 1.08))])
    al = N.m('ADD', N.m('MULTIPLY', a, 2.), N.m('SUBTRACT', N.m('MULTIPLY', n1, 1.6), 1.45), clampit=True)
    al = N.m('MULTIPLY', al, N.smooth(a, 0., .06))
    finish(m, N, N.n('ShaderNodeMixShader', _0=al, _1=N.n('ShaderNodeBsdfTransparent'), _2=N.n('ShaderNodeEmission', _0=col)), fog=False)
    z = 6.6; h = z*k*1.1; pl = mesh_obj('Haze', [(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)], [(0, 1, 2, 3)], m, cam); pl.location = (0, 0, -z); hide_outside(pl, 606, 708); pl.visible_shadow = pl.visible_diffuse = False
    bake_node(m.node_tree, 'A', fr, lambda f: ss(604, 632, f)*(1-ss(650, 700, f))); bake_node(m.node_tree, 'Th', fr, lambda f: (f-640)/FPS)

# =============================================================== SET A : plunge, pressure orbit, loop
def set_A():
    s = reset('A'); M = materials(); lens = 40; cam = camera(s, lens); sub = build_sub(M)
    fr = list(range(-2, 144))+list(range(639, 722))
    S = lambda f: f if f < 400 else min(f-719, 0) if f <= 719 else f-720   # 719 == 000 exactly
    P = sub_points(sub['root'])
    def nose(q):
        k = ss(76, 122, q); a = math.radians(lerp(71, 34, k)); az = lerp(.30, .42, k)
        return Vector((-math.cos(a), -az, -math.sin(a)))
    def pose(q): return orient(nose(q)) @ Matrix.Rotation(math.radians(-34+5*math.sin(q*.05)+10*ss(76, 130, q)), 4, 'X')
    cache = {}
    def cammat(q):
        if q in cache: return cache[q]
        k = ss(74, 128, q); az = lerp(0, math.radians(58), k)+.05*ss(120, 141, q); el = lerp(.03, .30, k)
        d = Vector((math.sin(az)*math.cos(el), -math.cos(az)*math.cos(el), math.sin(el)))
        w = np.array(pose(q)); Q = (w @ np.c_[P, np.ones(len(P))].T).T[:, :3]
        push = .012*math.sin(q*.045); r0 = (.045, .085+push, .775, .905-push); r1 = (.07, .215, .93, .84)
        kk = ss(72, 100, q); rect = [lerp(a, b, kk) for a, b in zip(r0, r1)]
        M4 = fit(d, lens, Q, rect, roll=.02*math.sin(q*.06))
        j = shake(q, .018, 3.) if q != 0 else shake(0, .018, 3.)
        M4 = Matrix.Translation(M4.to_3x3() @ j) @ M4
        w = clamp((q-134)/7.5)**2.2           # whip-pan out
        cache[q] = M4 @ Matrix.Rotation(-w*1.15, 4, 'Y'); return cache[q]
    bake_matrix(cam, fr, lambda f: cammat(S(f))); bake_matrix(sub['root'], fr, lambda f: pose(S(f)))
    bake_val(sub['prop'], 'rotation_euler', fr, lambda f: 0) if False else bake_fc(sub['prop'], 'rotation_euler', 0, fr, [S(f)*.62 for f in fr])
    tf = lambda f: S(f)/FPS
    make_world(s, 0); bake_env(s, fr, lambda f: cammat(S(f)), tfn=lambda f: tf(f)*1.6); bake_mats(fr, lambda f: tf(f)*1.3)
    sun(CAUST['dir'], 4.6); sun((.8, -.35, .15), 1.3, (.45, .85, 1.), .4, 'Rim'); sun((-.1, -1, -.3), 1.0, (.55, .9, 1.), .8, 'Fill')
    bub = glass('Bubble', .75, (1, 1, 1), edge=.55); foamm = principled('MicroFoam', (.8, .97, 1.), 0., .3, emis=((.5, .92, 1.), .55)); ib, ib2, iff = ico('Ico4', 4, bub), ico('Ico3', 3, bub), ico('Foam2', 2, foamm)
    r = rng; tn = pose(0).to_3x3() @ Vector((-1, 0, 0))
    # ambient field streaming up the axis of the dive (relative motion), three parallax layers
    ctr = Vector((0, 0, 0)); box_ = lambda a: ((-a[0], -a[1], -a[2]), a)
    def field(nm, n, bx, rad, sp, me, st=None):
        Pn = (2*r.random((n, 3))-1)*np.array(bx); v = np.array(tn)*sp*(.8+.4*r.random(n))[:, None]; emitter(nm, Pn, v, rad[0]*(rad[1]/rad[0])**(r.random(n)**2.5), me, fr, tf, .03, box_(bx), stretch=st)
    field('FieldFar', 1500, (11, 11, 12), (.02, .075), 6.5, ib2); field('FieldFoam', 5000, (8, 9, 10), (.006, .02), 8.5, iff); field('FieldNear', 420, (5, 8, 6.5), (.018, .07), 9.5, ib)
    # upward streaks: slender soft capsules aligned with the flow
    stm = emission('Streak', (.62, .95, 1.), .9); q = Vector(tn).to_track_quat('Z', 'Y'); me = ico('StreakI', 2, stm); me.transform(Matrix.Rotation(0, 4, 'X') @ q.to_matrix().to_4x4() @ Matrix.Diagonal((1, 1, 60, 1)))
    field('Streaks', 260, (7, 9, 11), (.0045, .012), 17., me)
    # wake plume from tail duct, pods and collars (sub space)
    def wake(nm, n, src, spread, sp, rad, life, me, bx=0.):
        o = np.array(src)+r.normal(0, 1, (n, 3))*np.array(spread); v = np.c_[-sp*(.6+.8*r.random(n)), r.normal(0, .42, n), r.normal(0, .42, n)]
        emitter(nm, o, v, rad[0]*(rad[1]/rad[0])**(r.random(n)**2.), me, fr, tf, .05, parent=sub['root'], grow=(r.random(n)*life, life, True))
    wake('WakeTail', 900, (-4.6, 0, 0), (.1, .30, .30), 3.6, (.018, .10), 1.4, ib2); wake('WakeTailF', 3500, (-4.5, 0, 0), (.15, .32, .32), 3.4, (.006, .018), 1.5, iff)
    for sy in (-1, 1): wake('WakePod%d' % sy, 260, (-2.5, sy*1.3, .12), (.1, .13, .13), 3., (.012, .05), 1.1, ib2)
    for i, x in enumerate((2.5, 1.6)):
        t = r.random(700)*6.28; o = np.c_[x+0*t, 1.14*np.cos(t), 1.14*np.sin(t)]; v = np.c_[-3.4*(.7+.6*r.random(700)), .30*np.cos(t), .30*np.sin(t)]
        emitter('Skin%d' % i, o, v, .007*(4.5)**(r.random(700)**2), ib2, fr, tf, .02, parent=sub['root'], grow=(r.random(700)*1.5, 1.5, True))
    # HUD rail (camera space, depth 1) : frames 0-74 and the loop return
    wh = emission('HudWhite', (.93, 1., 1.), 3.2); cy = emission('HudCyan', (.10, .85, 1.), 2.2); nv = emission('HudNavy', (.004, .045, .10), 1.)
    hh = 36/lens; hp = lambda u, v, z=0.: ((u-.5)*hh*9/16, (.5-v)*hh, -1+z)
    rail = empty('Rail', cam); bake_fc(rail, 'location', 0, fr, [.28*ss(66, 75, f) if f < 400 else 0 for f in fr]); a = hp(.935, .49); b = hp(.935, .79)
    bar = box('RailBar', (.0042, a[1]-b[1], .002), ((a[0]), (a[1]+b[1])/2, -1), wh, rail, 0); camera_only(bar)
    for i in range(19):
        o = box('Tick', (.030 if i % 5 == 0 else .017, .0032, .002), (0, 0, 0), wh, rail, 0); camera_only(o); L = a[1]-b[1]; w = .030 if i % 5 == 0 else .017
        yy = [(i/20+S(f)*.020) % 1 for f in fr]; bake_vec(o, 'location', list(range(len(fr))), lambda j: (a[0]-w/2-.002, b[1]+L*yy[j], -1)) if False else None
        for c, vals in ((0, [a[0]-w/2-.002]*len(fr)), (1, [b[1]+L*y for y in yy]), (2, [-1.]*len(fr))): bake_fc(o, 'location', c, fr, vals)
        bake_fc(o, 'scale', 0, fr, [ss(0, .1, y)*(1-ss(.9, 1, y))+.001 for y in yy])
    pt = mesh_obj('Pointer', [(0, .011, 0), (0, -.011, 0), (-.017, 0, 0)], [(0, 1, 2)], emission('Amber', (1., .34, .02), 2.6), rail); pt.scale = (-1, 1, 1); pt.location = (a[0]-.056, hp(0, .655)[1], -1); camera_only(pt)
    text('3,800 m', .055, wh, rail, (a[0]-.052, hp(0, .655)[1], -1), 'RIGHT', outline=.0022, om=nv); text('DIVE DEPTH', .022, wh, rail, (a[0]-.053, hp(0, .688)[1], -1), 'RIGHT', outline=.0016, om=nv)
    for o in [rail]+[c for c in bpy.data.objects if rail in list(chain(c))]:
        if o.type != 'EMPTY': bake_fc(o, 'hide_render', None, [-5, 76, 600], [0, 1, 0], 'CONSTANT')
    # pressure read-out + inward chevrons : 80-138
    pr = empty('PSI', cam); bake_fc(pr, 'location', 1, fr, [.10*(1-ss(80, 89, f))+.25*ss(133, 139, f) if f < 400 else 1 for f in fr])
    sz = [ss(80, 88, f)*(1+.05*math.sin((f-80)*.5)*(1-ss(88, 100, f)))+.0001 if f < 400 else .0001 for f in fr]
    y0 = hp(0, .125)[1]; g = text('380 ATM · 5,500 PSI', .070, wh, pr, (0, y0, -1), 'CENTER', outline=.0026, om=nv)
    ln = box('PLine', (.36, .0045, .002), (0, hp(0, .165)[1], -1), emission('Amber2', (1., .34, .02), 2.6), pr, 0); camera_only(ln); bake_fc(ln, 'scale', 0, fr, [ss(86, 98, f)+.001 for f in fr]); g.append(ln)
    for o in g: hide_outside(o, 80, 141)
    cm = emission('ChevronCyan', (.05, .82, 1.), 2.4); V = [(-.20, .0, .17), (0, 0, 0), (.20, 0, .17), (.20, 0, .27), (0, 0, .10), (-.20, 0, .27)]; V = V+[(x, .06, z) for x, _, z in V]
    F = [(0, 1, 4, 5), (1, 2, 3, 4), (11, 10, 7, 6), (10, 9, 8, 7), (0, 6, 7, 1), (1, 7, 8, 2), (2, 8, 9, 3), (3, 9, 10, 4), (4, 10, 11, 5), (5, 11, 6, 0)]
    for ix, x in enumerate((-1.25, -.1, 1.05)):
        for j in range(8):
            for tier in (0, 1):
                g = empty('ChevA', sub['root']); g.rotation_euler = (2*math.pi*(j+.5*ix)/8, 0, 0); o = mesh_obj('Chev', V, F, cm, g, smooth=False); o.visible_shadow = False
                ph = lambda f: ((f-78)*.038+ix*.13+tier*.5) % 1
                bake_fc(o, 'location', 0, fr, [x]*len(fr)); bake_fc(o, 'location', 2, fr, [1.72-.62*ph(f)**1.6 for f in fr])
                for c in range(3): bake_fc(o, 'scale', c, fr, [ss(78+2*ix, 86+2*ix, f)*(1-ss(132, 138, f))*ss(0, .2, ph(f))*(1-ss(.85, 1, ph(f)))*(1. if f < 400 else 0)*.95+.0001 for f in fr])
                hide_outside(o, 78, 141)
    curtain(cam, lens, [f for f in fr if f > 600], (ib2, iff, carbon('ShardCarbon', .5, .5, scale=(8, 8), coat=.1)))
    compositor(s); return s

# =============================================================== SET B : gauge slam
def set_B():
    s = reset('B'); lens = 50; cam = camera(s, lens); fr = list(range(140, 205)); M = materials(); FOG_K['k'] = .0
    wall = principled('Bulkhead', (.56, .63, .66), 1., .34, brushed=(14, 14, .8), noise_rough=.08); brass = principled('Brass', (.86, .50, .14), 1., .20, noise_rough=.06, brushed=(3, 3, 3)); steel = M['ti']
    PZ, PR = 1.62, 1.42; GZ, GR = -1.30, 1.06
    # bulkhead plate with a true circular port opening
    V = []; F = []; n = 128
    for i in range(n):
        t = 2*math.pi*i/n; c, z = math.cos(t), math.sin(t); k = 7/max(abs(c), abs(z)); V += [(PR*c, 0, PZ+PR*z), (k*c, 0, PZ+k*z), (PR*c, .7, PZ+PR*z)]
    for i in range(n): j = (i+1) % n; F += [(3*i, 3*j, 3*j+1, 3*i+1), (3*i, 3*i+2, 3*j+2, 3*j)]
    mesh_obj('BulkheadPlate', V, F, wall, angle=.5)
    ring = empty('PortG'); ring.location = (0, 0, PZ); ring.rotation_euler = (0, 0, -math.pi/2)   # lathe +X -> towards camera (-Y)
    lathe('PortFlange', [(0, PR+.34), (.10, PR+.34), (.13, PR+.31), (.13, PR+.14), (.17, PR+.12), (.22, PR+.10), (.22, PR+.02), (.16, PR-.03), (-.4, PR-.03)], steel, ring, 160)
    lathe('PortYellow', [(.0, PR+.36), (.05, PR+.36), (.05, PR+.43), (0, PR+.43)], M['yel'], ring, 128)
    big = bolt_mesh('BigBolt', M['steel'], .072, .075); ring_bolts(big, ring, .13, PR+.225, 20, radial=False)
    # thick acrylic dome: two concentric shells joined at the rim, bulging out to sea, flexed in by a shape key
    def dome(dep, thick, rp=0.):
        out = []
        for sgn, off in ((0, 0.), (1, thick)):
            for a in np.linspace(0, 1, 26):
                r = (PR-.02)*a; b = dep*(1-a**2)**.5 if dep > 0 else dep*(1-a**2)**1.0
                out.append((-(b+off)+rp*math.cos(a*14)*(1-a), max(r, .001)))
        return out[:26][::-1]+out[26:] if False else out[:26]+out[26:][::-1]
    ac = glass('ThickAcrylic', 1.49, (.86, .985, 1.), edge=.5, fog=False); do = lathe('AcrylicDome', dome(.62, .20), ac, ring, 128, angle=None)
    do.shape_key_add(name='Basis'); kb = do.shape_key_add(name='In'); pr = dome(-.30, .17, .012); m = len(pr)
    for i in range(128):
        t = 2*math.pi*i/128
        for q, (x, r) in enumerate(pr): kb.data[i*m+q].co = (x*(1+.10*math.cos(3*t+.6)), r*math.cos(t), r*math.sin(t))
    slam = lambda f: ss(156, 169, f)+ (0 if f < 160 else .045*math.sin((f-160)*1.35)*math.exp(-(f-160)/9.))
    flex = lambda f: clamp(.10*ss(146, 156, f)+.80*ss(157, 174, f)+.10*ss(180, 201, f)+(.02*math.sin(f*2.1) if f > 160 else 0), 0, 1.05)
    bake_fc(do.data.shape_keys, 'key_blocks["In"].value', None, fr, [flex(f) for f in fr])
    # stress crazing: fine bright radial hairlines in the acrylic near the rim
    cz = emission('Craze', (.8, 1., 1.), 1.6)
    for i in range(34):
        t = rng.random()*6.28; a = rng.random()*.35+.15; p = []; tt = t
        for k in range(9): rr = PR*(.97-a*k/8); tt += rng.normal(0, .035); p.append((-.02-.62*max(0, 1-(rr/PR)**2)**.5*0-.10-.0*k, rr*math.cos(tt), rr*math.sin(tt)))
        o = tube('CrazeL', p, .0042, cz, ring, 5, taper=lambda x: 1-x*.8); t0 = 166+rng.random()*22
        bake_fc(o, 'hide_render', None, [100, t0], [1, 0], 'CONSTANT')
    # ---- gauge
    G = empty('Gauge'); G.location = (0, -.08, GZ); G.rotation_euler = (0, 0, -math.pi/2)
    lathe('GaugeBody', [(0, GR+.16), (.10, GR+.16), (.12, GR+.13), (.12, GR+.02), (.30, GR+.0)], steel, G, 144)
    lathe('Bezel', [(.12, GR+.05), (.30, GR+.05), (.36, GR+.02), (.40, GR-.03), (.40, GR-.07), (.36, GR-.10), (.30, GR-.115), (.22, GR-.115)], brass, G, 160)
    lathe('BezelStep', [(.2, GR+.09), (.24, GR+.09), (.26, GR+.05)], brass, G, 144)
    gb = bolt_mesh('GBolt', brass, .058, .055); ring_bolts(gb, G, .12, GR+.10, 12, radial=False, phase=.5)
    face = principled('DialFace', (.90, .87, .76), 0., .5, bump=(60, .03), wear=.10); lathe('Dial', [(.20, GR-.10), (.20, .001)], face, G, 128, angle=None)
    D = empty('DialG', G); D.location = (.205, 0, 0); D.rotation_euler = (math.pi/2, 0, math.pi/2)     # local XY = dial plane, +Z to camera
    ink = principled('Ink', (.02, .025, .03), 0., .5); red = principled('RedPaint', (.75, .012, .008), 0., .35, coat=.4, emis=((1., .02, .01), .35)); R0 = GR-.13
    ang = lambda p: math.radians(225-270*p/6000)
    def arc(p0, p1, r0, r1, mat, z=.002):
        V = []; F = []; q = max(2, int(abs(p1-p0)/60))
        for i in range(q+1): a = ang(lerp(p0, p1, i/q)); V += [(r0*math.cos(a), r0*math.sin(a), z), (r1*math.cos(a), r1*math.sin(a), z)]
        for i in range(q): F.append((2*i, 2*i+2, 2*i+3, 2*i+1))
        mesh_obj('Arc', V, F, mat, D, smooth=False)
    arc(5000, 6000, R0-.15, R0-.02, red); arc(4000, 5000, R0-.055, R0-.02, principled('AmberP', YEL, 0., .4)); arc(0, 6000, R0-.02, R0-.012, ink, .003)
    for p in range(0, 6001, 100):
        a = ang(p); mj = p % 1000 == 0; L = .13 if mj else .085 if p % 500 == 0 else .05; w = .020 if mj else .008; box('T', (L, w, .004), ((R0-.02-L/2)*math.cos(a), (R0-.02-L/2)*math.sin(a), .004), ink, D, 0, (0, 0, a))
        if mj:
            t = text(str(p), .135, ink, D, ((R0-.27)*math.cos(a), (R0-.27)*math.sin(a), .004), 'CENTER')[0]
    text('PSI', .17, ink, D, (0, .27, .004), 'CENTER'); text('HULL PRESSURE', .066, ink, D, (0, -.40, .004), 'CENTER'); text('×1  ABS', .05, ink, D, (0, -.49, .004), 'CENTER')
    nd = empty('Needle', D); nd.location = (0, 0, .05)
    mesh_obj('NeedleM', [(-.26, .035, 0), (-.26, -.035, 0), (-.05, -.030, .012), (.74, -.006, .004), (.80, 0, 0), (.74, .006, .004), (-.05, .030, .012)], [(0, 1, 2, 6), (2, 3, 5, 6), (3, 4, 5)], red, nd, smooth=False).modifiers.new('s', 'SOLIDIFY').thickness = .014
    lathe('NeedleHub', [(0, .085), (.05, .08), (.065, .05), (.07, .001)], brass, nd, 48, axis='Z')
    bake_fc(nd, 'rotation_euler', 2, fr, [ang(5500*slam(f)+(rng.random()-.5)*(60 if f > 168 else 8)) for f in fr])
    gm, N = new_mat('CoverGlass'); lw = N.n('ShaderNodeLayerWeight', Blend=.18).outputs['Fresnel']; finish(gm, N, N.n('ShaderNodeMixShader', _0=N.m('MULTIPLY', lw, .55), _1=N.n('ShaderNodeBsdfTransparent'), _2=N.n('ShaderNodeBsdfGlossy', Roughness=.02)), fog=False)
    lathe('Cover', [(.345, GR-.11), (.385, GR*.5), (.40, .001)], gm, G, 96, angle=None).visible_shadow = False
    # plumbing and small hardware so the wall is not bare
    cop = principled('Copper', (.80, .36, .20), 1., .24, noise_rough=.08)
    for sx in (-1, 1):
        tube('Pipe', [(sx*1.62, -.13, -6), (sx*1.62, -.13, -.6), (sx*1.64, -.13, -.2), (sx*1.98, -.13, .1), (sx*2.0, -.13, 6)], .075, cop if sx > 0 else M['steel'], n=20)
        for z in (-2.7, -1.6, -.75): box('Clamp', (.24, .10, .10), (sx*1.62, -.10, z), steel, None, .02)
    tube('Feed', [(0, -.12, GZ-GR-.1), (0, -.14, GZ-1.75), (.1, -.14, GZ-2.0), (1.55, -.13, GZ-2.1)], .06, brass, n=20); lathe('Union', [(-.12, .1), (-.12, .13), (.12, .13), (.12, .1)], brass, None, 6, 'Z', angle=.3).location = (0, -.13, GZ-1.38)
    bb = bolt_mesh('WBolt', M['steel'], .05, .05)
    for x, z in [(a, b) for a in (-1.25, 1.25) for b in (-2.55, -.14)]: o = link(bpy.data.objects.new('wb', bb)); o.location = (x, 0, z); o.rotation_euler = (math.pi/2, 0, 0)
    dr = ico('Ico3', 3, glass('Drop', 1.333, edge=.2, fog=False))
    n = 420; P = np.c_[(rng.random(n)-.5)*3.9, 0*rng.random(n)-.004, (rng.random(n)-.5)*6.6]; keep = np.hypot(P[:, 0], P[:, 2]-PZ) > PR+.45; keep &= np.hypot(P[:, 0], P[:, 2]-GZ) > GR+.2; P = P[keep]
    emitter('WallDrops', P, 0*P, .008*(4.)**(rng.random(len(P))**2), dr, fr, lambda f: 0, 0, stretch=(1, .5, 1.25))
    bub = glass('Bubble', .75, (1, 1, 1), edge=.6, fog=False); n = 900; bx = (4.5, 4, 5); P = (2*rng.random((n, 3))-1)*np.array(bx); g = empty('Sea'); g.location = (0, 5.6, 1.5)
    emitter('SeaBub', P, np.c_[0*P[:, 0], 0*P[:, 0], 2.8*(.7+.6*rng.random(n))], .02*5**(rng.random(n)**2), ico('B3', 3, bub), fr, lambda f: f/FPS, .03, (tuple(-b for b in bx), bx), parent=g)
    def cm(f):
        w = clamp((150-f)/9.)**2.4; k = ss(150, 200, f); hit = math.exp(-max(f-166, 0)/7.)*(f >= 164)
        eye = Vector((lerp(.75, .30, k), lerp(-10.0, -8.7, k), lerp(-.35, .05, k)))+shake(f, .13*hit+.018, 5., 1.3); tg = Vector((0, 0, lerp(.02, .08, k)))+shake(f, .10*hit, 8., 1.3)
        return look(eye, tg, roll=lerp(-.05, .015, k)) @ Matrix.Rotation(w*1.25, 4, 'Y')
    bake_matrix(cam, fr, cm); make_world(s, 0); bake_env(s, fr, cm, tfn=lambda f: f/FPS*1.6); bake_mats(fr)
    area((-4.5, -6, 5), (0, 0, 0), (3, 5), 620, (1, .97, .92)); area((4.5, -5, -1), (0, 0, -1), (1.2, 6), 260, (.45, .88, 1.)); area((0, -7, -5), (0, 0, -1), (5, 1.5), 150, (.7, .95, 1.))
    pl = point((1.9, -2.0, -.2), 0, (1., .05, .02), .3, 'RedAlarm'); bake_fc(pl.data, 'energy', None, fr, [ss(166, 172, f)*(90+80*math.sin((f-166)*.42)) for f in fr])
    compositor(s); return s

# =============================================================== SET C : macro crack, fibre snap, bolt shear, needles
def set_C():
    s = reset('C'); lens = 85; cam = camera(s, lens); fr = list(range(201, 294)); FOG_K.update(k=.02, start=9.); CAUST.update(dir=Vector((-.62, -.70, .35)).normalized(), scale=1.5); M = materials(); R = 3.0
    ti = principled('FlangeTi', (.70, .74, .77), 1., .23, brushed=(1.2, 1.2, 26), noise_rough=.05, caus=.35)
    def cylz(name, prof, mat, uvs=None): o = lathe(name, prof, mat, None, 256, 'Z', angle=.4); return o
    flr = lambda z: 3.03 if z > -.98 else 3.16
    cylz('Flange', [(-.004, 2.8), (-.006, 3.022), (-.018, 3.03), (-.34, 3.03), (-.352, 3.018), (-.372, 3.018), (-.384, 3.03), (-.97, 3.03), (-.985, 3.045), (-1.0, 3.15), (-1.02, 3.165), (-3.2, 3.165)], ti)
    n = 300; zs = np.linspace(.004, 4.2, 60); V = []; UV = []; F = []
    for i, z in enumerate(zs):
        for j in range(n+1): t = 2*math.pi*j/n; V.append((R*math.cos(t), R*math.sin(t), z)); UV.append((z/4.2, j/n))
    for i in range(59):
        for j in range(n): F.append((i*(n+1)+j, i*(n+1)+j+1, (i+1)*(n+1)+j+1, (i+1)*(n+1)+j))
    mesh_obj('CarbonMacro', V, F, carbon('CarbonM', .32, .30, bands=[(.90/4.2, 1.42/4.2)], scale=(4.2/2.0*1.0, 2*math.pi*3/2.0), coat=.55), uv=UV)
    surf = lambda a, z, off=0.: Vector(((flr(z) if z < 0 else R)+off, 0, 0)) and Vector((((flr(z) if z < 0 else R)+off)*math.sin(a/R), -((flr(z) if z < 0 else R)+off)*math.cos(a/R), z))
    big = bolt_mesh('FBolt', ti, .125, .13); riv = bpy.data.meshes.new('riv'); step = .46; HERO = 0; bolts = []
    for i in range(-14, 15):
        a = i*step+.13; o = link(bpy.data.objects.new('FlangeBolt', big)); o.rotation_mode = 'QUATERNION'; p = surf(a, -.67); o.location = p; o.rotation_quaternion = Vector((p.x, p.y, 0)).normalized().to_track_quat('Z', 'Y') @ Quaternion((0, 0, 1), rng.random()*1.); bolts.append((i, o))
    rm = lathe('Rivet', [(0, .036), (.012, .034), (.024, .022), (.029, .001)], M['steel'], None, 32, 'Z'); rme = rm.data; bpy.data.objects.remove(rm)
    for i in range(-40, 41):
        a = i*.155; p = surf(a, -.18, -.001); o = link(bpy.data.objects.new('Riv', rme)); o.location = p; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((p.x, p.y, 0)).normalized().to_track_quat('X', 'Z')
    # -------- spider-web crack ribbons in (arc, z) space
    r = random.Random(12); segs = []           # (points, start distance, width)
    O = np.array((.02, .015))
    def branch(p, ang, L, d0, w, depth):
        pts = [p.copy()]; ds = [d0]; a = ang; n = max(4, int(L/.045))
        for i in range(n):
            a += r.gauss(0, .30); a += (ang-a)*.25; st = L/n*r.uniform(.7, 1.3); p = p+st*np.array((math.cos(a), math.sin(a))); pts.append(p.copy()); ds.append(ds[-1]+st)
            if depth < 3 and r.random() < (.17 if depth else .15): branch(p.copy(), a+r.choice((-1, 1))*r.uniform(.45, 1.0), L*(1-i/n)*r.uniform(.4, .7), ds[-1], w*.6, depth+1)
        segs.append((pts, ds, w)); return pts, ds
    mains = []
    for i in range(11): A = 2*math.pi*(i+r.uniform(-.25, .25))/11; mains.append(branch(O.copy(), A, r.uniform(.8, 1.75)*(1.25 if abs(math.cos(A)) > .75 else .85), 0, .0085, 0))
    for q in (.16, .33, .55, .80):         # web arcs between neighbouring spokes
        for i in range(11):
            if r.random() < .82:
                (p0, d0), (p1, d1) = mains[i], mains[(i+1) % 11]; k0 = min(range(len(d0)), key=lambda k: abs(d0[k]-q*r.uniform(.85, 1.15))); k1 = min(range(len(d1)), key=lambda k: abs(d1[k]-q)); A, B = p0[k0], p1[k1]; pts = []; m = 8
                for j in range(m+1): t = j/m; p = A*(1-t)+B*t; p = p+(O-p)*.13*math.sin(math.pi*t)+np.array((r.gauss(0, .008), r.gauss(0, .008)))*(0 < j < m); pts.append(p)
                segs.append((pts, [q+.05+j/m*.18 for j in range(m+1)], .0045))
    def ribbon(name, wmul, off, mat):
        V = []; F = []; D = []
        for pts, ds, w in segs:
            b = len(V); L = len(pts)
            for i, p in enumerate(pts):
                t = pts[min(i+1, L-1)]-pts[max(i-1, 0)]; t = t/(np.linalg.norm(t)+1e-9); nn = np.array((-t[1], t[0])); ww = w*wmul*(1-.8*i/(L-1))*(.75+.5*r.random())
                for sg in (-1, 0, 1): q = p+nn*ww*sg; V.append(surf(q[0], q[1], off+(.002 if sg == 0 else 0))); D.append(ds[i])
            for i in range(L-1):
                for k in (0, 1): F.append((b+3*i+k, b+3*i+k+1, b+3*i+4+k, b+3*i+3+k))
        o = mesh_obj(name, V, F, mat); at = o.data.attributes.new('dist', 'FLOAT', 'POINT'); at.data.foreach_set('value', np.array(D, np.float32)); o.visible_shadow = False; return o
    grow = lambda f: 1.05*ss(206, 224, f)+.55*ss(224, 236, f)+.6*ss(246, 262, f)
    def crackmat(name, build):
        m, N = new_mat(name); g = N.val(0., 'G'); at = N.n('ShaderNodeAttribute', {'attribute_name': 'dist'}).outputs['Fac']; sh = build(N, N.m('SUBTRACT', g, at)); finish(m, N, N.n('ShaderNodeMixShader', _0=N.m('GREATER_THAN', g, at), _1=N.n('ShaderNodeBsdfTransparent'), _2=sh)); bake_node(m.node_tree, 'G', fr, grow); return m
    ribbon('CrackGroove', 1.9, .0025, crackmat('Groove', lambda N, d: N.n('ShaderNodeBsdfPrincipled', Base_Color=(.012, .008, .01), Roughness=.6)))
    ribbon('CrackGlow', .80, .004, crackmat('CrackRed', lambda N, d: N.n('ShaderNodeEmission', _0=(1., .012, .003), _1=N.m('MULTIPLY_ADD', N.m('SUBTRACT', 1., N.smooth(d, 0., .26)), 9.5, 3.0))))
    # -------- taut fibre tows bridging the seam that snap one after another
    fm = principled('FibreTow', (.045, .055, .065), 0., .34, coat=.4, caus=.4, spec=.8); n = 18
    for i in range(n):
        a = -1.05+2.1*i/(n-1)+rng.normal(0, .015); ts = 230+abs(a)*13+rng.random()*7; w = .013+.006*rng.random(); lean = rng.normal(0, .05)
        for sg in (-1, 1):
            z0, L = (.0, .34*sg) if sg < 0 else (.0, .52); P0 = [surf(a+lean*t*sg, L*t, .012+.030*(1-t)) for t in np.linspace(0, 1, 15)]; cu = rng.normal(0, .25); cz = rng.uniform(.5, 1.1)
            P1 = []
            for t in np.linspace(0, 1, 15): q = (1-t); P1.append(surf(a+lean*t*sg+cu*q*q, L*t+sg*.16*q*q*cz, .012+.55*q**1.7*cz))
            V, F = tube_geo(P0, w, 7, lambda t: .35+.65*min(1, t*4)); V1, _ = tube_geo(P1, w, 7, lambda t: .35+.65*min(1, t*4)); o = mesh_obj('Tow', V, F, fm); o.shape_key_add(name='Basis'); k = o.shape_key_add(name='Snap')
            k.data.foreach_set('co', np.array([tuple(v) for v in V1], np.float32).ravel()); k.slider_max = 1.6; k.slider_min = -.5
            tw = rng.uniform(.8, 1.15); bake_fc(o.data.shape_keys, 'key_blocks["Snap"].value', None, fr, [(-.012*(1+math.sin(f*2.3+i))*ss(222, ts, f) if f < ts else tw*(1-math.exp(-(f-ts)/1.6)*math.cos((f-ts)*1.1))) for f in fr])
    # -------- hero bolt shears straight at the lens
    eyef = {}
    def cm(f):
        k = ss(203, 291, f); hit = math.exp(-max(f-252, 0)/8.)*(f >= 252); tr = .012+.02*ss(222, 250, f)
        az = lerp(-.50, -.16, k); D = lerp(8.4, 6.9, ss(203, 250, f))-1.0*ss(262, 291, f); el = lerp(.05, .20, k)
        tg = Vector((lerp(.25, .10, k), -3.0, lerp(.22, .10, k)-.10*ss(255, 291, f)))+shake(f, .09*hit+tr, 4., 1.4)
        return look(tg+Vector((math.sin(az)*math.cos(el), -math.cos(az)*math.cos(el), math.sin(el)))*D, tg, roll=lerp(.50, .34, k))
    hero = min(bolts, key=lambda b: abs(b[0]))[1]; p0 = hero.location.copy(); q0 = hero.rotation_quaternion.copy(); FB = 252; lens_at = cm(272); target = lens_at @ Vector((.16, -.22, .4)); axis = Vector((.7, .45, .55)).normalized()
    nrm = Vector((p0.x, p0.y, 0)).normalized()
    def hb(f):
        if f < FB: j = ss(236, FB, f); return Matrix.Translation(p0+nrm*.05*j+shake(f, .012*j, 2., 1.7)) @ (q0 @ Quaternion((0, 0, 1), .5*j)).to_matrix().to_4x4()
        t = (f-FB)/20.; e = .35*t+.65*t*t; return Matrix.Translation((p0+nrm*.05).lerp(target, e)) @ (Quaternion(axis, (f-FB)*.36) @ q0).to_matrix().to_4x4()
    bake_matrix(hero, fr, hb)
    shank = lathe('Shank', [(-.46, .001), (-.46, .05), (-.44, .062)]+[(-.43+i*.02, .062+(.010 if i % 2 else 0)) for i in range(20)]+[(0, .062)], M['steel'], hero, 48, 'Z'); hide_outside(hero, 0, 273); hide_outside(shank, 0, 273)
    lathe('Hole', [(.004, .001), (.004, .085), (.002, .10)], principled('HoleDark', (.01, .012, .014), 0., .7), None, 40).matrix_local = Matrix.Translation(p0) @ nrm.to_track_quat('X', 'Z').to_matrix().to_4x4()
    # -------- water needles: white-hot core + ribbed translucent sheath + torn mist
    core = emission('NeedleCore', (.80, .97, 1.), 5.0); sheath, N = new_mat('NeedleSheath'); tc = N.n('ShaderNodeTexCoord').outputs['Object']; t = N.val(0., 'T'); MATS_T.append(sheath)
    nn = N.n('ShaderNodeTexNoise', Vector=N.v('ADD', N.v('MULTIPLY', tc, (1.6, 34, 34)), N.n('ShaderNodeCombineXYZ', X=N.m('MULTIPLY', t, -40.)).outputs[0]), Scale=1., Detail=4.).outputs[0]
    lw = N.n('ShaderNodeLayerWeight', Blend=.5).outputs['Facing']; al = N.m('MULTIPLY', N.smooth(nn, .38, .66), N.m('SUBTRACT', 1., N.m('POWER', lw, 1.6))); finish(sheath, N, N.n('ShaderNodeMixShader', _0=N.m('MULTIPLY', al, .85), _1=N.n('ShaderNodeBsdfTransparent'), _2=N.n('ShaderNodeEmission', _0=(.42, .88, 1.), _1=1.7)), fog=False)
    dm = ico('NDrop', 3, glass('NeedleDrop', 1.333, edge=.9)); fom = ico('NFoam', 2, principled('NFoamM', (.85, .98, 1.), 0., .3, emis=((.6, .95, 1.), .8)))
    jets = [((.02, .015), (.58, -.78, .52), 254, 1.0), ((-.42, .01), (.10, -.80, .72), 258, .7), ((.55, -.02), (.95, -.62, .05), 262, .75), ((-.12, .28), (-.55, -.80, .55), 266, .55), ((.24, -.30), (.62, -.80, -.55), 270, .6)]
    for i, (o0, d, t0, w) in enumerate(jets):
        p = surf(*o0); d = Vector(d).normalized(); g = empty('Jet', None); L = 5.5
        def jm(f, p=p, d=d, i=i): return Matrix.Translation(p) @ (d+shake(f, .022, i*3., 2.)).to_track_quat('X', 'Z').to_matrix().to_4x4()
        bake_matrix(g, fr, jm); xs = np.linspace(0, L, 60)
        c = lathe('Core', [(x, .011*w*(1+.25*math.sin(x*23+i))*(1+.12*x)) for x in xs], core, g, 14, angle=None); h = lathe('Sheath', [(x, w*(.022+.030*x)) for x in xs], sheath, g, 40, angle=None)
        for q in (c, h): bake_fc(q, 'scale', 0, fr, [clamp((f-t0)/3.)+.001 for f in fr]); hide_outside(q, t0, 400); q.visible_shadow = False
        for me, nn_, rr, sp, spr in ((dm, 260, (.006, .035), 13, .055), (fom, 900, (.003, .010), 16, .045)):
            v = np.c_[sp*(.7+.6*rng.random(nn_)), rng.normal(0, spr*sp, nn_), rng.normal(0, spr*sp, nn_)]; e = emitter('JetD', 0*v, v, rr[0]*w**.5*(rr[1]/rr[0])**(rng.random(nn_)**2), me, fr, lambda f, t0=t0: (f-t0)/FPS, 0, parent=g, grow=(rng.random(nn_)*.5, .5, True)); hide_outside(e, t0+3, 400)
    # chips + burst droplets at the shear, standing droplets on the wet surface
    n = 70; v = np.array(nrm)*3.4*(.4+rng.random(n))[:, None]+rng.normal(0, 1.1, (n, 3)); e = emitter('Chips', np.tile(np.array(p0+nrm*.05), (n, 1)), v, .010*4**(rng.random(n)**2), shard_mesh(M['ti'], 6), fr, lambda f: (f-FB)/FPS, 0, spin=True, grow=(0*rng.random(n), 1.6)); hide_outside(e, FB, 400)
    n = 1500; aa, zz = (rng.random(n)-.5)*5.5, rng.random(n)*4.2-2.1; P = np.array([tuple(surf(a, z, .001+(.13 if False else 0))) for a, z in zip(aa, zz)]); P = np.array([p for p in P if min((Vector(p)-b.location).length for _, b in bolts) > .18]); wd = ico('WetDrop', 3, glass('WetDropM', 1.333, edge=.25)); emitter('Wet', P, 0*P, .005*6.5**(rng.random(len(P))**2.6), wd, fr, lambda f: 0, 0, stretch=(1, 1, 1.2))
    bub = ico('BackB', 3, glass('Bubble', .75, (1, 1, 1), edge=.6)); n = 500; bx = (6, 4, 6); P = (2*rng.random((n, 3))-1)*np.array(bx); g = empty('BB'); g.location = (3., 5, 0); emitter('BackBub', P, np.c_[0*P[:, 0], 0*P[:, 0], 3*(.7+.6*rng.random(n))], .03*5**(rng.random(n)**2), bub, fr, lambda f: f/FPS, .03, (tuple(-b for b in bx), bx), parent=g)
    bake_matrix(cam, fr, cm); cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = .85; ft = empty('Focus'); ft.location = (.05, -3.03, 0); cam.data.dof.focus_object = ft
    make_world(s, 0); bake_env(s, fr, cm, tfn=lambda f: f/FPS*1.5); bake_mats(fr)
    sun(CAUST['dir'], 3.2); area((-5, -8, 5), (0, -3, 0), (2.5, 6), 900, (1, .97, .92)); area((6, -7, -1.5), (0, -3, 0), (1.2, 6), 620, (.35, .85, 1.)); area((0, -9, -6), (0, -3, 0), (6, 1.2), 260, (.7, .95, 1.))
    pl = point((.3, -4.1, .1), 0, (1., .02, .008), .25, 'CrackLight'); bake_fc(pl.data, 'energy', None, fr, [13*ss(208, 226, f)*(1+.35*math.sin(f*.9)) for f in fr])
    compositor(s, thr=2.); return s

# =============================================================== folded-hull geometry (used by D's icon and by E)
def star(th, n, ph, tip, val):
    """angular n-lobe section: straight walls between sharp tips and sharp valleys; returns y,z"""
    a = ((th-ph)*n/(2*math.pi)) % 1.; k = np.floor((th-ph)*n/(2*math.pi)); left = a < .5; f = np.where(left, a*2, 2-a*2)      # f 0 at tip, 1 at valley
    at = ph+(k+np.where(left, 0, 1))*2*math.pi/n; av = ph+(k+.5)*2*math.pi/n
    return tip*np.cos(at)*(1-f)+val*np.cos(av)*f, tip*np.sin(at)*(1-f)+val*np.sin(av)*f
def crumple(x, th, amt, x0=TX0, x1=TX1, tear=0., side=None, twist=1., short=.55, val=.16, seed=0.):
    """cylinder point(s) -> collapsed position. amt 0..1. sharp axial folds, 3 lobes forward / 4 lobes aft, twisted"""
    s = (x-x0)/(x1-x0); jit = .035*np.sin(3*th+1+seed)+.03*np.sin(7*th+2.); w = np.clip(np.minimum((s-.03)/(.27+jit), (.97-s)/(.25-jit)), 0, 1)
    tri = np.abs(((s*3.2+.1) % 1)*2-1); ph = twist*(.55*tri+.35*s)+.4
    out = []
    ya, za = star(th, 4, ph+.5, 1.03, val+.12*np.sin(2*th+seed)); yb, zb = star(th, 3, ph, 1.12, val); side = (s > .5) if side is None else side
    ys, zs = np.where(side, yb, ya), np.where(side, zb, za)
    dent = 1-.20*np.abs(((s*6.3+th*.8) % 1)*2-1)*w*(1-.4*w)   # secondary crimps
    y = np.cos(th)*(1-w*amt)+ys*w*amt*dent; z = np.sin(th)*(1-w*amt)+zs*w*amt*dent
    y = y+w*amt*(.10*np.sin(s*9)); z = z+w*amt*(-.12*np.sin(s*7+1))
    xx = x+short*amt*(.5-s)*1.0
    return xx, y, z, w

# =============================================================== SET D : cabin + blink shutter
def set_D():
    s = reset('D', 4.); lens = 26; cam = camera(s, lens); fr = list(range(290, 416)); FOG_K.update(k=.012, start=3.); M = materials(); R = 1.55; L = 7.4
    pan = principled('CabinPanel', (.62, .74, .78), 0., .42, coat=.25, bump=(3, .15), wear=.18); rib = principled('RibSteel', (.60, .66, .70), 1., .27, noise_rough=.08, brushed=(4, 4, 4)); dark = principled('Console', (.05, .085, .11), 0., .38, coat=.3); pad = principled('Seat', (.05, .22, .32), 0., .6, bump=(25, .3))
    g = empty('Cabin'); g.rotation_euler = (0, 0, math.pi/2)         # lathe +X -> world +Y
    bow = lambda f: .16*ss(318, 350, f)+.22*ss(350, 366, f)+.62*ss(368, 392, f)
    def bowed(o, amt=1., n=None):
        """inward 3-lobe buckle shape key; mesh is in cabin space (axis X)"""
        me = o.data; co = np.empty(len(me.vertices)*3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); th = np.arctan2(co[:, 2], co[:, 1]); r = np.hypot(co[:, 1], co[:, 2]); ax = np.clip(np.sin(np.clip((co[:, 0]+.5)/(L+.5), 0, 1)*math.pi), 0, 1)
        k = np.abs(((3*(th-.35)/(2*math.pi)+.12*np.sin(co[:, 0]*1.7)) % 1)*2-1); d = (.62*(1-k)**1.5-.06*k)*ax*amt; f = (r-d*r/R)/np.maximum(r, 1e-6); c2 = co.copy(); c2[:, 1] *= f; c2[:, 2] *= f
        o.shape_key_add(name='Basis'); kb = o.shape_key_add(name='Bow'); kb.data.foreach_set('co', c2.ravel()); kb.slider_max = 1.5; bake_fc(me.shape_keys, 'key_blocks["Bow"].value', None, fr, [bow(f)+(.006*math.sin(f*2.2) if f > 318 else 0) for f in fr])
    xs = np.linspace(-1.2, L, 90); bowed(lathe('Wall', [(x, R) for x in xs], pan, g, 160, angle=None))
    for i in range(10):
        x = -.6+i*.82; pr = [(x-.075, R+.01), (x-.075, R-.05), (x-.025, R-.06), (x-.022, R-.17), (x-.07, R-.18), (x-.07, R-.21), (x+.07, R-.21), (x+.07, R-.18), (x+.022, R-.17), (x+.025, R-.06), (x+.075, R-.05), (x+.075, R+.01)]; bowed(lathe('Rib', pr, rib, g, 160))
    for i in range(12):                      # stringers + cable runs
        t = i*math.pi/6+.26; bowed(lathe('Str', [(x, 0) for x in xs[::3]], dark, g, 3)) if False else None
        o = tube('Stringer', [(x, (R-.035)*math.cos(t), (R-.035)*math.sin(t)) for x in xs[::2]], .022, rib if i % 3 else M['yel'], g, 8); bowed(o)
    # forward viewport
    e = empty('Vp', g); e.location = (L, 0, 0); PR = .98
    lathe('EndRing', [(0, R+.05), (-.05, R-.02), (-.05, PR+.16), (-.12, PR+.14), (-.12, PR+.02), (-.05, PR-.01), (.3, PR-.01)], M['ti'], e, 128); ring_bolts(bolt_mesh('VB', M['steel'], .05, .05), e, -.05, PR+.32, 22, radial=False, face=-1); lathe('VpY', [(-.05, PR+.20), (-.075, PR+.20), (-.075, PR+.25), (-.05, PR+.25)], M['yel'], e, 128)
    lathe('VpGlass', cap_ellipse(.1, .7, PR-.01, .001, 24), glass('VpAcr', 1.02, (.93, 1., 1.), edge=.25, fog=False), e, 96, angle=None)
    # deck, consoles, seats
    box('Deck', (1.5, L+1.4, .06), (0, L/2-.4, -1.12), dark, None, .01)
    for i in range(16): box('Grate', (1.3, .05, .03), (0, i*.46, -1.075), M['steel'], None, .008)
    red = principled('RedNeedle', (.9, .02, .01), 0., .4, emis=((1., .03, .015), 3.)); face = principled('DialF', (.88, .93, .90), 0., .5, emis=((.75, .95, 1.), .55)); ink = principled('Ink', (.02, .025, .03), 0., .5); brass = principled('Brass', (.86, .50, .14), 1., .22, noise_rough=.06)
    rz = mesh_obj  # alias
    def dial(par, loc, r, rot, t0):
        G = empty('Dial', par); G.location = loc; G.rotation_euler = rot; lathe('DBez', [(0, r*1.18), (.05, r*1.18), (.07, r*1.10), (.07, r*1.0), (.03, r*.98)], brass, G, 48, 'Z'); lathe('DFace', [(.028, r), (.028, .001)], face, G, 48, 'Z')
        V = []; F = []
        for i in range(9): a = math.radians(20-65*i/8); V += [(r*.70*math.cos(a), r*.70*math.sin(a), .031), (r*.95*math.cos(a), r*.95*math.sin(a), .031)]
        for i in range(8): F.append((2*i+2, 2*i, 2*i+1, 2*i+3))
        mesh_obj('RedZ', V, F, red, G, smooth=False)
        for i in range(13): a = math.radians(225-270*i/12); box('t', (r*.18, r*.035, .002), (r*.84*math.cos(a), r*.84*math.sin(a), .033), ink, G, 0, (0, 0, a))
        n = mesh_obj('DN', [(-.2*r, .05*r, .045), (-.2*r, -.05*r, .045), (.86*r, 0, .045)], [(0, 1, 2)], red, G, smooth=False); se = rng.random()*9
        bake_fc(n, 'rotation_euler', 2, fr, [math.radians(200-230*(ss(t0, t0+9, f)+.03*math.sin(f*1.9+se)*(f > t0))) for f in fr])
    for sx in (-1, 1):
        C = empty('ConsoleG'); C.location = (sx*1.02, 0, -.42); C.rotation_euler = (0, sx*-.62, 0)
        box('Cons', (.62, 5.2, .10), (0, 3.6, 0), dark, C, .03); box('ConsTrim', (.03, 5.2, .13), (-sx*.31, 3.6, 0), M['yel'], C, .01)
        for i in range(8):
            dial(C, (0, 1.45+i*.60, .05), .21, (0, 0, -sx*math.pi/2*.0), 306+i*4+rng.random()*4)
            for k in range(4): b = box('Btn', (.045, .045, .03), (sx*.24-.0, 1.33+i*.60+k*.08, .06), [M['lamp'], red, M['yel'], M['white']][(i+k) % 4] if (i*3+k) % 5 else dark, C, .008)
        box('ConsFoot', (.10, 5.0, .8), (sx*1.16, 3.6, -.85), dark, None, .02)
        for sy in (3.0,): box('SeatB', (.42, .46, .14), (sx*.40, 5.2, -.78), pad, None, .05); box('SeatBack', (.42, .13, .62), (sx*.40, 4.92, -.40), pad, None, .05, (-.12, 0, 0)); box('Head', (.26, .10, .18), (sx*.40, 4.86, .02), pad, None, .04)
    # beacon
    B = empty('Beacon'); B.location = (.0, 2.95, 1.20); lathe('BBase', [(.17, .15), (.05, .15), (.03, .13), (.03, .001)], M['steel'], B, 48, 'Z'); bm, N = new_mat('BeaconLens'); st = N.val(1., 'E'); lw = N.n('ShaderNodeLayerWeight', Blend=.35).outputs['Facing']
    finish(bm, N, N.n('ShaderNodeMixShader', _0=.35, _1=N.n('ShaderNodeEmission', _0=N.mix(lw, (1., .16, .07, 1), (.9, .006, .004, 1)), _1=st), _2=N.n('ShaderNodeBsdfGlossy', _0=(1, .5, .5), Roughness=.08)), fog=False)
    lathe('BLens', [(.04, .115), (-.10, .112), (-.16, .09), (-.19, .05), (-.20, .001)], bm, B, 48, 'Z'); fl = lambda f: max(0., math.sin((f-292)*2*math.pi/15))**1.5
    bake_node(bm.node_tree, 'E', fr, lambda f: 1.6+13*fl(f)); pl = point((0, 2.95, .92), 0, (1., .035, .02), .10, 'BeaconL', None); bake_fc(pl.data, 'energy', None, fr, [10+150*fl(f) for f in fr])
    for k, y in enumerate((-.1, 1.85, 4.3, 5.9)): area((-.55, y, 1.24), (0, y, 0), (.10, 1.3), 18, (.78, .96, 1.), 'Strip'); area((.55, y, 1.24), (0, y, 0), (.10, 1.3), 18, (.78, .96, 1.), 'Strip')
    lm = emission('StripGlow', (.72, .96, 1.), 5.)
    for sx in (-1, 1):
        for y in (.9, 2.5, 4.15, 5.8): box('StripM', (.09, .62, .03), (sx*.62, y, 1.21), lm, None, .012, (0, sx*.45, 0))
    area((0, L+.6, .3), (0, 2, -.2), (1.9, 1.9), 260, (.42, .88, 1.), 'Day'); area((0, -1.0, .6), (0, 4, -.2), (2, 1.6), 45, (.75, .95, 1.), 'Back')
    # water needle the camera rides, plus secondary leaks that open as the ribs bow
    core = emission('NeedleCore', (.78, .97, 1.), 4.5); sheath, N = new_mat('NeedleSheath'); tc = N.n('ShaderNodeTexCoord').outputs['Object']; t = N.val(0., 'T'); MATS_T.append(sheath)
    nn = N.n('ShaderNodeTexNoise', Vector=N.v('ADD', N.v('MULTIPLY', tc, (1.6, 30, 30)), N.n('ShaderNodeCombineXYZ', X=N.m('MULTIPLY', t, -40.)).outputs[0]), Scale=1., Detail=4.).outputs[0]
    lw = N.n('ShaderNodeLayerWeight', Blend=.5).outputs['Facing']; al = N.m('MULTIPLY', N.smooth(nn, .38, .66), N.m('SUBTRACT', 1., N.m('POWER', lw, 1.6))); finish(sheath, N, N.n('ShaderNodeMixShader', _0=N.m('MULTIPLY', al, .8), _1=N.n('ShaderNodeBsdfTransparent'), _2=N.n('ShaderNodeEmission', _0=(.40, .88, 1.), _1=1.5)), fog=False)
    dm = ico('NDrop', 3, glass('NeedleDrop', 1.333, edge=.9)); fom = ico('NFoam', 2, principled('NFoamM', (.85, .98, 1.), 0., .3, emis=((.6, .95, 1.), .8)))
    tip = lambda f: lerp(1.2, 8.6, ss(290, 316, f))
    jets = [((-.95, -.6, .95), (.22, 6.4, -.62), 285, 1.0), ((1.42, 2.2, .45), (-1.2, 4.2, -.7), 326, .7), ((-1.38, 3.4, .55), (1.1, 4.6, -.75), 338, .7), ((.5, 4.6, 1.40), (-.2, 5.2, -1.1), 350, .8), ((-1.4, 1.5, -.1), (1.2, 2.6, -.9), 372, .6), ((1.3, .9, .85), (-.8, 2.4, -1.), 376, .7)]
    for i, (a, b, t0, w) in enumerate(jets):
        a, b = Vector(a), Vector(b); d = b-a; Ln = d.length; J = empty('Jet'); bake_matrix(J, fr, lambda f: Matrix.Translation(a) @ (d.normalized()+shake(f, .010, i*3., 2.)).to_track_quat('X', 'Z').to_matrix().to_4x4()); xs2 = np.linspace(0, Ln, 60)
        c = lathe('Core', [(x, .008*w*(1+.25*math.sin(x*23+i))*(1+.10*x)) for x in xs2], core, J, 14, angle=None); h = lathe('Sheath', [(x, w*(.014+.018*x)) for x in xs2], sheath, J, 40, angle=None)
        gr = (lambda f: clamp(tip(f)/Ln)) if i == 0 else (lambda f: clamp((f-t0)/3.))
        for q in (c, h): bake_fc(q, 'scale', 0, fr, [gr(f)+.001 for f in fr]); hide_outside(q, t0, 500); q.visible_shadow = False
        for me, k, rr, sp, spr in ((dm, 260, (.004, .020), 9, .035), (fom, 900, (.002, .007), 11, .03)):
            v = np.c_[sp*(.8+.4*rng.random(k)), rng.normal(0, spr*sp, k), rng.normal(0, spr*sp, k)]; life = Ln/sp*1.0; em = emitter('JetD', 0*v, v, rr[0]*(rr[1]/rr[0])**(rng.random(k)**2), me, fr, lambda f, t0=t0: (f-t0)/FPS, 0, parent=J, grow=(rng.random(k)*life, life, True)); hide_outside(em, max(t0+4, 306 if i == 0 else 0), 500)
        for me, k, rr in ((dm, 260, (.006, .03)), (fom, 900, (.003, .011))):   # splash where it lands
            v = rng.normal(0, 1.3, (k, 3))-np.array(d.normalized())*2.2*rng.random((k, 1)); em = emitter('Spl', np.tile(np.array(b), (k, 1)), v, rr[0]*(rr[1]/rr[0])**(rng.random(k)**2), me, fr, lambda f, t0=t0: (f-t0)/FPS, 0, grow=(rng.random(k)*.55, .55, True)); hide_outside(em, 312 if i == 0 else t0+3, 500)
    def cm(f):
        k = ss(290, 345, f); q = ss(345, 366, f); sh = .012+.02*ss(320, 366, f)+.05*math.exp(-abs(f-374)/7.)
        eye = Vector((lerp(-.55, .10, k), lerp(-1.0, .95, k)+.35*ss(345, 413, f), lerp(.62, .10, k)))+shake(f, sh, 6., 1.2); tg = Vector((lerp(.10, .0, k), lerp(5.4, 6.2, k), lerp(-.25, .06, k)))+shake(f, sh*2, 9., 1.2)
        return look(eye, tg, roll=lerp(-.22, .02, k)+.02*math.sin(f*.11))
    bake_matrix(cam, fr, cm)
    # ---------------- blink shutter card, camera space
    hh = 36/lens; Z = 1.; hp = lambda u, v, z=0.: Vector(((u-.5)*hh*9/16, (.5-v)*hh, -Z+z)); U = hh*9/16
    wh = emission('HudWhite', (.93, 1., 1.), 3.2); am = emission('HudAmber', (1., .34, .02), 2.8); cy = emission('HudCyan', (.08, .82, 1.), 2.4); tk = emission('HudTrack', (.02, .13, .20), 1.)
    H = empty('Shutter', cam); pop = lambda f, t0: ss(t0, t0+6, f)*(1+.07*math.sin(clamp((f-t0-2)/8)*math.pi))+.0001
    c0 = hp(.5, .40); bake_vec(H, 'location', fr, lambda f: tuple(c0*(1-0)+Vector((0, .0, 0)))); [bake_fc(H, 'scale', i, fr, [pop(f, 356) for f in fr]) for i in range(3)]
    rel = lambda u, v, z=0.: hp(u, v, z)-c0; items = []
    gm, N = new_mat('CardGlass'); finish(gm, N, N.n('ShaderNodeMixShader', _0=.42, _1=N.n('ShaderNodeBsdfTransparent'), _2=N.n('ShaderNodeEmission', _0=(.004, .06, .12), _1=1.)), fog=False)
    def card(v0, v1, mat, col):
        w = U*.86; h = (v1-v0)*hh; r = .035; P = []
        for cx, cyy, a0 in ((w/2-r, h/2-r, 0), (-w/2+r, h/2-r, 90), (-w/2+r, -h/2+r, 180), (w/2-r, -h/2+r, 270)):
            for a in np.linspace(a0, a0+90, 10): P.append((cx+r*math.cos(math.radians(a)), cyy+r*math.sin(math.radians(a))))
        o = mesh_obj('Card', [(x, y, 0) for x, y in P], [tuple(range(len(P)))], mat, H, smooth=False); o.location = rel(.5, (v0+v1)/2, -.10); o.scale = (1.1,)*3; items.append(o)
        P2 = P+[P[0]]; b = tube('CardEdge', [(x, y, 0) for x, y in P2], .0026, col, H, 6); b.location = o.location; b.scale = o.scale; items.append(b)
    card(.13, .385, gm, am); card(.415, .67, gm, cy)
    # mini hull (3D, lit) that crumples in the first 40 ms
    hullL = area((-.5, .6, -.2), (0, 0, -1), (.4, .4), 5., name='CardKey', parent=cam); kf = lambda f: ss(362, 369, f)
    I = empty('MiniHull', H); I.location = rel(.5, .225); sc = U*.098; I.scale = (sc,)*3; I.rotation_euler = (.5, .0, .12)
    ey = principled('IconYellow', YEL, 0., .35, coat=.4, emis=(YEL, .28), fog=False); ec = principled('IconCarbon', (.13, .19, .23), .3, .35, emis=((.10, .22, .30), .35), fog=False); ew = principled('IconWhite', (.9, .95, .96), 0., .35, coat=.4, emis=((.8, .95, 1.), .35), fog=False)
    nx, nt = 90, 120; X, TH = np.meshgrid(np.linspace(TX0, TX1, nx), np.linspace(0, 2*math.pi, nt, endpoint=False), indexing='ij'); X, TH = X.ravel(), TH.ravel(); a = np.c_[X, np.cos(TH), np.sin(TH)]; q = np.c_[crumple(X, TH, 1.)[:3]] if False else np.stack(crumple(X, TH, 1., short=1.1)[:3], 1)
    F = [(i*nt+j, i*nt+(j+1) % nt, (i+1)*nt+(j+1) % nt, (i+1)*nt+j) for i in range(nx-1) for j in range(nt)]; mo = mesh_obj('MiniTube', a.tolist(), F, ec, I); mo.shape_key_add(name='Basis'); kb = mo.shape_key_add(name='C'); kb.data.foreach_set('co', q.astype(np.float32).ravel()); bake_fc(mo.data.shape_keys, 'key_blocks["C"].value', None, fr, [kf(f) for f in fr]); items.append(mo)
    for sg, x in ((1, TX1), (-1, TX0)):
        o = lathe('MiniEnd', [(x+sg*(-.05), 1.0), (x-sg*.05, 1.08), (x+sg*.45, 1.08)]+[(x+sg*(.45+1.0*math.sin(t)), 1.06*math.cos(t)) for t in np.linspace(0, math.pi/2-.01, 16)], ey, I, 64); bake_fc(o, 'location', 0, fr, [-sg*.55*kf(f) for f in fr]); items.append(o)
    # eye: ball, iris, pupil and two rigid lids closing exactly 25 % while 40 ms pass
    E = empty('Eye', H); E.location = rel(.5, .512); es = U*.150; E.scale = (es,)*3
    items.append(lathe('Ball', [(math.cos(t), math.sin(t)) for t in np.linspace(math.pi, 0.001, 40)], ew, E, 64, 'Z')); 
    for nm, r0, r1, mt, z in (('Iris', .52, .0, cy, .012), ('Pupil', .25, .0, emission('Pup', (.002, .012, .02), 1.), .024), ('IrisRim', .56, .50, emission('IR', (.01, .16, .26), 1.), .018)):
        ts = np.linspace(math.asin(r0), math.asin(r1) if r1 else .001, 10); items.append(lathe(nm, [(math.cos(t)*(1+z), math.sin(t)*(1+z)) for t in ts], mt, E, 64, 'Z'))
    gl = lathe('Glint', [(1.03, .09), (1.032, .001)], wh, E, 24, 'Z'); gl.rotation_euler = (-.33, -math.pi/2+.30, 0); items.append(gl)
    close = lambda f: .25*ss(362, 372, f)
    for sg in (1, -1):         # lids: quarter-sphere shells hinged on the horizontal axis
        lid = empty('LidH', E); V = []; F = []; nu, nv = 40, 26
        for i in range(nu+1):
            for j in range(nv+1): u = math.pi*i/nu; v = math.pi*.62*j/nv; V.append((1.085*math.cos(u), 1.085*math.sin(u)*math.sin(v)*1.0, 1.085*math.sin(u)*math.cos(v)))
        for i in range(nu):
            for j in range(nv): F.append((i*(nv+1)+j, i*(nv+1)+j+1, (i+1)*(nv+1)+j+1, (i+1)*(nv+1)+j))
        o = mesh_obj('Lid', V, F, ey, lid); so = o.modifiers.new('s', 'SOLIDIFY'); so.thickness = .07; so.offset = 1; op = math.radians(52)
        if sg < 0: lid.scale = (1, -1, 1)
        bake_fc(o, 'rotation_euler', 0, fr, [-op*(1-close(f)) for f in fr]); items.append(o)
    for (v, tx, sub_, mt, ms, frac) in ((.318, '40 ms', 'IMPLOSION', am, 40, 1), (.604, '150 ms', 'BLINK', cy, 150, 1)):
        sz = .052*hh/.9; a = text(tx, sz, wh, H, rel(.475, v), 'RIGHT'); b = text(sub_, sz, mt, H, rel(.505, v), 'LEFT'); items += a+b
        W_ = U*.66; full = W_*ms/150; y = v+.040; x0 = .5-.33
        t1 = box('Track', (W_, .010, .001), rel(.5, y), tk, H, 0); bb = box('Fill', (1, .010, .001), (0, 0, 0), mt, H, 0); items += [t1, bb]; mk = box('Mark', (.004, .022, .001), rel(x0+.66*ms/150, y, .001), wh, H, 0); items.append(mk)
        el = lambda f: 40*clamp((f-362)/6.)              # elapsed ms, shared by both clocks: stops at 40 ms
        wv = [max(W_*el(f)/150, .0005) for f in fr]; bake_fc(bb, 'scale', 0, fr, wv); p = rel(x0, y, .0015); bake_fc(bb, 'location', 0, fr, [p.x+w/2 for w in wv]); bake_fc(bb, 'location', 1, fr, [p.y]*len(fr)); bake_fc(bb, 'location', 2, fr, [p.z]*len(fr))
    for o in items: hide_outside(o, 356, 500); o.visible_shadow = False; o.visible_diffuse = False; o.visible_glossy = False
    make_world(s, 0); bake_env(s, fr, cm, tfn=lambda f: f/FPS*1.5); bake_mats(fr)
    compositor(s, thr=2.); return s

# =============================================================== SET E : collapse, water slam, flash, curtain in
AX_E = Vector((-.42, -.25, -.87)).normalized()
def set_E():
    s = reset('E'); lens = 45; cam = camera(s, lens); fr = list(range(412, 644)); FOG_K.update(k=.030, start=9.); CAUST.update(scale=1.1); M = materials(); sub = build_sub(M, intact=False)
    rx = AX_E.to_track_quat('X', 'Z').to_matrix().to_4x4()
    buck = lambda f: .05*ss(415, 424, f)+.95*(ss(425, 436, f)**1.4)             # main collapse
    late = lambda f: ss(432, 446, f)+.10*math.sin((f-446)*.8)*math.exp(-(f-446)/6.)*(f > 446)
    def rootm(f):
        j = .02*ss(414, 424, f)*(f < 425)+.16*math.exp(-max(f-430, 0)/7.)*(f >= 427); return Matrix.Translation(shake(f, j, 1., 1.7)) @ rx @ Matrix.Rotation(math.radians(-34)+.10*ss(425, 470, f)+.05*math.sin(f*.03), 4, 'X')
    bake_matrix(sub['root'], fr, rootm)
    SH = .30
    bake_matrix(sub['F'], fr, lambda f: Matrix.Translation((-SH*buck(f), 0, 0)) @ Matrix.Rotation(.10*late(f), 4, 'Y') @ Matrix.Rotation(.22*buck(f), 4, 'X')); bake_matrix(sub['B'], fr, lambda f: Matrix.Translation((SH*buck(f), 0, 0)) @ Matrix.Rotation(-.07*late(f), 4, 'Y'))
    # ---- braided tube: dense grid split along a jagged tear near the waist
    cm_ = carbon('CarbonTorn', .62, .40, bands=[(.06, .15), (.85, .94)], scale=(5, 9), coat=.0); inner = principled('CarbonInner', (.05, .06, .07), 0., .7, bump=(40, .6))
    nt = 420; r = np.random.default_rng(8); th = np.linspace(0, 2*math.pi, nt+1); jag = r.normal(0, 1, nt); k_ = np.ones(3)/3; jag = np.convolve(np.r_[jag, jag[:3]], k_, 'same')[:nt]; jag = np.r_[jag, jag[0]]
    big = .13*np.sin(3*th+.7)+.08*np.sin(5*th+2)+.05*np.sin(11*th); edge = .02+big+.055*jag; edge[-1] = edge[0]
    halves = []
    for side in (0, 1):
        nx = 110; u = np.linspace(0, 1, nx)
        X = np.array([(TX0+(e-TX0)*u**.85) if side == 0 else (TX1+(e-TX1)*u**.85) for e in edge]).T; T = np.tile(th, (nx, 1)); X, T = X.ravel(), T.ravel(); d = np.tile((np.abs(X-np.tile(edge, nx)))[None], 1)[0]
        lip = np.clip(1-d/.34, 0, 1)**1.6; flap = np.repeat(np.array([1.])[None], 1)[0]; fr_ = (.5+.5*np.sin(6*T+side*2)+.6*np.sin(13*T+side))
        def key(amt, opn):
            x, y, z, w = crumple(X, T, amt, side=np.full(len(X), bool(side)), short=2*SH*0+2*SH); sg = 1 if side else -1
            x = x+sg*opn*(.10+.22*lip*(.5+.5*np.sin(3*T+.5)))      # gap
            rr = np.hypot(y, z)+1e-6; o = lip**2*np.clip(fr_, 0, 2)*.26*opn; y = y+y/rr*o+.05*opn*lip*np.sin(17*T); z = z+z/rr*o+.05*opn*lip*np.cos(23*T); return np.stack((x, y, z), 1)
        base = np.stack((X, np.cos(T), np.sin(T)), 1); m = nt+1; F = [(i*m+j, i*m+j+1, (i+1)*m+j+1, (i+1)*m+j) for i in range(nx-1) for j in range(nt)]
        if side: F = [f[::-1] for f in F]
        uv = np.stack(((X-TX0)/(TX1-TX0), T/(2*math.pi)), 1); o = mesh_obj('TornTube%d' % side, base.tolist(), F, cm_, sub['mid'], uv=uv); o.data.materials.append(inner); so = o.modifiers.new('ply', 'SOLIDIFY'); so.thickness = .035; so.offset = -1 if not side else 1; so.offset = -1; so.material_offset = 1; so.use_rim = True
        o.shape_key_add(name='Basis')
        for nm, a, op in (('Half', .5, .15), ('Full', 1., 1.)): kb = o.shape_key_add(name=nm); kb.data.foreach_set('co', key(a, op).astype(np.float32).ravel()); kb.slider_min = -1; kb.slider_max = 2
        def kv(f): b = buck(f)+.02*(late(f)-1)*(f > 440); return (b*2 if b < .5 else 2-2*b), (0 if b < .5 else 2*b-1)
        bake_fc(o.data.shape_keys, 'key_blocks["Half"].value', None, fr, [kv(f)[0] for f in fr]); bake_fc(o.data.shape_keys, 'key_blocks["Full"].value', None, fr, [kv(f)[1] for f in fr])
        # frayed fibre bundles rooted on the tear lip
        Kf = key(1., 1.); rng2 = np.random.default_rng(20+side); V0 = []; V1 = []; FF = []; li = (nx-1)*m
        for q in range(520):
            j = rng2.integers(0, nt); p = Vector(Kf[li+j]); bk = Vector(Kf[li+j-6*m]); d0 = (p-bk).normalized(); L = .10+.42*rng2.random()**2; cu = Vector(rng2.normal(0, 1, 3))*.55; pts = []; pb = Vector(base[li+j])*.985
            for t in np.linspace(0, 1, 7): pts.append(p+d0*L*t+cu*L*t*t)
            a, f_ = tube_geo(pts, .0055+.006*rng2.random(), 4, lambda t: 1-.75*t, off=len(V1)); V1 += a; FF += f_; V0 += [pb]*len(a)
        o2 = mesh_obj('Fray%d' % side, [tuple(v) for v in V0], FF, principled('Fibre%d' % side, (.05, .06, .07), 0., .6, caus=.7), sub['mid']); o2.shape_key_add(name='Basis'); kb = o2.shape_key_add(name='Out'); kb.data.foreach_set('co', np.array([tuple(v) for v in V1], np.float32).ravel()); bake_fc(o2.data.shape_keys, 'key_blocks["Out"].value', None, fr, [kv(f)[1] for f in fr]); hide_outside(o2, 426, 700)
    # ---- internal ribs: two crushed with the wall, three snapped, opened and twisted out through the tear
    for i, (x, amt, gap, tilt, sh, sc) in enumerate(((-1.15, 1, 0, 0, 0, .90), (1.0, 1, 0, 0, 0, .90), (-.42, 0, .9, (.5, .75, .2), (-.02, .12, .22), .74), (.10, 0, 1.4, (-.35, -.5, 1.1), (.06, -.10, -.16), .70), (.50, 0, .6, (.2, .95, -.7), (.10, .18, -.10), .66))):
        n = 150; prof = [(-.05, .97), (-.05, .93), (-.012, .925), (-.012, .85), (-.045, .845), (-.045, .81), (.045, .81), (.045, .845), (.012, .85), (.012, .925), (.05, .93), (.05, .97)]; m = len(prof); V = []; V1 = []; F = []
        for a in range(n+1):
            t = 2*math.pi*a/n
            for px, pr in prof:
                pr -= .03; V.append((x+px, pr*math.cos(t), pr*math.sin(t)))
                if amt: q = crumple(np.array([x]), np.array([t]), 1., side=np.array([x > 0]), short=2*SH); k = pr/.97*.93; V1.append((float(q[0][0])+px, float(q[1][0])*k, float(q[2][0])*k))
                else:
                    t2 = gap/2+(2*math.pi-gap)*a/n; e = abs(a/n-.5)*2; k = pr*sc*(1+.28*e**3+.10*math.sin(3*t2+i)); v = Vector((px+.38*e**3*(1 if a > n/2 else -1), k*math.cos(t2+i*2.1), k*.82*math.sin(t2+i*2.1))); v = Matrix.Rotation(tilt[2]*.4, 3, 'X') @ Matrix.Rotation(tilt[1], 3, 'Y') @ Matrix.Rotation(tilt[0], 3, 'Z') @ v; V1.append(v+Vector((x*.55+sh[0], sh[1], sh[2])))
        for a in range(n):
            for q in range(m): F.append((a*m+q, (a+1)*m+q, (a+1)*m+(q+1) % m, a*m+(q+1) % m))
        o = mesh_obj('InnerRib%d' % i, V, F, M['ti'] if i > 1 else M['steel'], sub['mid'], angle=.6); o.shape_key_add(name='Basis'); kb = o.shape_key_add(name='Bent'); kb.slider_max = 1.5; kb.data.foreach_set('co', np.array([tuple(v) for v in V1], np.float32).ravel()); bake_fc(o.data.shape_keys, 'key_blocks["Bent"].value', None, fr, [ss(424+i*.8, 437+i, f)+.05*math.sin((f-437)*.9)*math.exp(-abs(f-437)/6.)*(f > 437) for f in fr])
    # ---- debris, air burst
    bub = glass('Bubble', .75, (1, 1, 1), edge=.55); fo = principled('MicroFoam', (.8, .97, 1.), 0., .3, emis=((.5, .92, 1.), .55)); ib, ib2, iff = ico('Ico4', 4, bub), ico('Ico3', 3, bub), ico('Foam2', 2, fo); shc = carbon('ShardCarbon', .6, .5, scale=(8, 8), coat=.05)
    T0 = 428; tb = lambda f: (lambda t: 1.9*(1-math.exp(-t/1.1)))(max(f-T0, 0)/FPS)
    for nm, n, me, rad, sp, life in (('BurstB', 700, ib2, (.012, .078), 2.6, 1.9), ('BurstF', 2100, iff, (.005, .015), 3.0, 1.9)):
        t = r.random(n)*6.28; x = (r.random(n)-.45)*2.2; o = np.c_[x, .8*np.cos(t), .8*np.sin(t)]; v = np.c_[r.normal(0, .6, n), np.cos(t)*sp*(.25+r.random(n)), np.sin(t)*sp*(.25+r.random(n))]; w = np.array(rx.to_3x3()); q = r.random(n)*.25
        e = emitter(nm, o @ w.T, v @ w.T+np.array((0, 0, .5)), rad[0]*(rad[1]/rad[0])**(r.random(n)**2), me, fr, tb, .02, grow=(q, life)); hide_outside(e, T0, 620)
    for i in (1, 2, 3):
        n = 16; t = r.random(n)*6.28; v = np.c_[r.normal(0, .5, n), np.cos(t)*(1+r.random(n)*2), np.sin(t)*(1+r.random(n)*2)]; w = np.array(rx.to_3x3()); e = emitter('DebS%d' % i, np.c_[(r.random(n)-.5)*.8, .8*np.cos(t), .8*np.sin(t)] @ w.T, v @ w.T, .03*4**(r.random(n)**1.5), shard_mesh(shc, i), fr, tb, .0, spin=True, grow=(0*t, 5.)); hide_outside(e, T0, 640)
    tf = lambda f: f/FPS
    def field(nm, n, bx, rad, sp, me, ctr=(0, 0, 0)):
        P = (2*r.random((n, 3))-1)*np.array(bx); g = empty(nm+'G'); g.location = ctr; emitter(nm, P, np.c_[0*P[:, 0]+.2, 0*P[:, 0], sp*(.7+.6*r.random(n))], rad[0]*(rad[1]/rad[0])**(r.random(n)**2.5), me, fr, tf, .03, (tuple(-b for b in bx), bx), parent=g)
    field('FieldFar', 1300, (9, 6, 9), (.02, .08), 2.6, ib2, (0, 5, 0)); field('FieldFoam', 4500, (6, 7, 8), (.006, .018), 3.2, iff); field('FieldNear', 200, (3.5, 2, 5.5), (.014, .05), 3.8, ib, (0, -3.2, 0))
    # ---- FLIP water walls: per-frame meshes are swapped in by render_pipeline.py (see WATER in the scene props)
    wat = glass('WaterWall', 1.333, (.80, .965, 1.), edge=.42, foam=(2.6, .56, .74, .85)); wm = bpy.data.meshes.new('WaterMesh'); wm.materials.append(wat); wo = link(bpy.data.objects.new('WATER', wm)); hide_outside(wo, 475, 660)
    # spray hugging the crown lips: born where the walls meet the waist, riding the sheets
    for nm, n, me, rad in (('CrownD', 1200, ico('Drop3', 3, glass('Drop', 1.333, edge=.7)), (.010, .058)), ('CrownB', 1100, ib2, (.010, .048)), ('CrownF', 5000, iff, (.004, .014))):
        a = r.random(n)*6.28; sx = np.where(r.random(n) < .5, -1, 1); R0 = .75+.7*r.random(n); o = np.c_[sx*(.25+1.2*r.random(n)**1.5), .15+.75*np.cos(a)*R0-.15, 1.25*np.sin(a)*R0+(r.random(n)-.5)*1.6]; d = np.c_[sx*.25+r.normal(0, .3, n), np.cos(a)*.8+r.normal(0, .25, n), np.sin(a)*.9+r.normal(0, .3, n)]; v = d*(.5+1.3*r.random((n, 1)))
        tw = lambda f: .0 if f < 498 else ((f-498)/FPS if f < 512 else 14/FPS+(f-512)/FPS*.42); e = emitter(nm, o, v, rad[0]*(rad[1]/rad[0])**(r.random(n)**2.2), me, fr, tw, .012, grow=(r.random(n)*1.3, 1.5)); hide_outside(e, 499, 640)
    # ---- adiabatic flash: jagged noise-eaten plasma core, never a clean ball
    fl = lambda f: (ss(564, 568.5, f) if f <= 569 else math.exp(-(f-569)/5.5)) if f > 560 else 0.
    pm, N = new_mat('Plasma'); tc = N.n('ShaderNodeTexCoord').outputs['Object']; lw = N.n('ShaderNodeLayerWeight', Blend=.5).outputs['Facing']; e = N.val(0., 'E'); nn = N.n('ShaderNodeTexNoise', Vector=tc, Scale=3.2, Detail=6., Distortion=1.2).outputs[0]; core = N.m('POWER', N.m('SUBTRACT', 1., lw), 1.8)
    al = N.m('MULTIPLY', N.m('MULTIPLY', core, N.smooth(nn, .25, .62)), 1.6, clampit=True); finish(pm, N, N.n('ShaderNodeMixShader', _0=al, _1=N.n('ShaderNodeBsdfTransparent'), _2=N.n('ShaderNodeEmission', _0=N.mix(core, (1., .42, .07, 1), (1., .90, .66, 1)), _1=e)), fog=False); bake_node(pm.node_tree, 'E', fr, lambda f: 60*fl(f)+.01)
    G = empty('Core', None); G.location = (0, -.12, .0); g = ico('PlasmaI', 5, pm)
    for v in g.vertices: d = v.co.normalized(); v.co = d*(.55+.75*max(0, noise.noise(d*2.6+Vector((3, 1, 2))))+.35*abs(noise.noise(d*6.))+.6*max(0, noise.noise(d*1.4+Vector((9, 2, 0)))))
    p = link(bpy.data.objects.new('Plasma', g), G); [bake_fc(p, 'scale', i, fr, [(.05+(.26, .22, .34)[i]*fl(f))*(1+.06*math.sin(f*2.+i)) for f in fr]) for i in range(3)]; bake_fc(p, 'rotation_euler', 2, fr, [f*.21 for f in fr]); hide_outside(p, 562, 590); p.visible_shadow = False
    sp = emission('Spark', (1., .62, .18), 26.); V = []; F = []
    for i in range(46): d = Vector(r.normal(0, 1, 3)).normalized(); a = d*(.18+.25*r.random()); b = d*(.45+.75*r.random()**1.5); q, f_ = tube_geo([a, a.lerp(b, .5)+Vector(r.normal(0, .02, 3)), b], .006, 5, lambda t: 1-.9*t, off=len(V)); V += q; F += f_
    q = mesh_obj('Sparks', V, F, sp, G); q.visible_shadow = False; [bake_fc(q, 'scale', i, fr, [.2+1.2*(1-math.exp(-max(f-565, 0)/5.)) for f in fr]) for i in range(3)]; hide_outside(q, 565, 580)
    for loc, pw, rr in (((0, -.12, 0), 2600, .10), ((.1, -.95, .15), 700, .15), ((-.1, .9, -.1), 900, .15)): l = point(loc, 0, (1., .56, .18), rr, 'FlashL'); bake_fc(l.data, 'energy', None, fr, [pw*fl(f) for f in fr])
    def cm(f):
        a = ss(414, 470, f); b = ss(478, 566, f); c = ss(570, 600, f); D = lerp(11.6, 9.6, a)-2.0*b+.9*c; az = lerp(-.34, .06, a)+.20*b; el = lerp(.16, .05, a)
        hit = .10*math.exp(-max(f-429, 0)/7.)*(f >= 428)+.09*math.exp(-max(f-502, 0)/8.)*(f >= 499)+.10*math.exp(-max(f-568, 0)/6.)*(f >= 566); tg = Vector((0, 0, lerp(.25, 0, a)))+shake(f, hit+.015, 7., 1.3)
        return look(tg+Vector((math.sin(az)*math.cos(el), -math.cos(az)*math.cos(el), math.sin(el)))*D, tg, roll=lerp(.06, -.03, a)+.05*b)
    bake_matrix(cam, fr, cm); make_world(s, 0); bake_env(s, fr, cm, tfn=lambda f: f/FPS*1.5); bake_mats(fr, lambda f: f/FPS*1.2)
    dim = lambda f: 1-.35*fl(f)
    for l, e in ((sun(CAUST['dir'], 4.4), 4.4), (sun((.8, -.35, .15), 1.4, (.45, .85, 1.), .4, 'Rim'), 1.4), (sun((-.1, -1, -.3), 1.0, (.55, .9, 1.), .8, 'Fill'), 1.0)): bake_fc(l.data, 'energy', None, fr, [e*dim(f) for f in fr])
    curtain(cam, lens, [f for f in fr if f > 590], (ib2, iff, shc)); compositor(s, fr, lambda f: .35*fl(f)); return s

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; which, out = a[0], os.path.abspath(a[1])
    s = globals()['set_'+which](); bpy.ops.wm.save_as_mainfile(filepath=out, compress=True); print('BUILT', which, len(bpy.data.objects), 'objects ->', os.path.basename(out))