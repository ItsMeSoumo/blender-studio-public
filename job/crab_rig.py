"""crab_rig.py : crab from the CC0 scan parts (src/crab_parts.blend) and its motion. Use it through props.py.
Every stiff part is one object under CRAB_ROOT. pose(mode, t) gives a dictionary of numbers, apply(p) puts the parts in place (inverse kinematics for the 8 legs), keys are written when a frame number is given.
Crab looks to -Y, up +Z, origin on the ground under the shell. Lengths below are millimetres of the scan, K makes metres."""
import bpy, bmesh, math, os, random
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler, noise
D = os.path.dirname(os.path.abspath(__file__)); V = Vector; pi = math.pi; K = .00125; STAND = 27.0; YC = -2.0      # STAND = height of the scan's zero over the ground
MIR = Matrix.Diagonal((-1, 1, 1, 1)); CLAW = 1.14; THICK = 1.28
#            name  foot angle  reach  size   (angle: 0 = straight out to the side, minus = forward)
LEGS = [('A', -44, 50, 1.02), ('B', -13, 57, 1.12), ('C', 17, 55, 1.08), ('D', 50, 45, .90)]
# ---------- build
def _np(me): a = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', a); return a.reshape(-1, 3)
def _curv(me):
    """ridges > 0, grooves < 0"""
    P = _np(me); n = np.empty(len(P) * 3); me.vertices.foreach_get('normal', n); n = n.reshape(-1, 3); e = np.empty(len(me.edges) * 2, int); me.edges.foreach_get('vertices', e); e = e.reshape(-1, 2); a, b = np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]]; c = np.bincount(a, minlength=len(P)).clip(1)
    d = P[b] - P[a]; L = np.linalg.norm(d, axis=1).clip(1e-6); k = -np.bincount(a, (d * n[a]).sum(1) / L, len(P)) / c
    for _ in range(5): k = .5 * k + .5 * np.bincount(a, k[b], len(P)) / c
    return k * 3, n
def _joint_points(M):
    """joint centres of the scan leg and of the claw, from the cut faces"""
    def near(m, p, n, w=.6): P = _np(m); d = (P - np.array(p)) @ (np.array(n) / np.linalg.norm(n)); q = P[abs(d) < w]; return V((q.min(0) + q.max(0)) / 2)
    J = [near(M['leg0'], (39.8, 20, 0), (1, 0, 0)), near(M['leg1'], (72.6, 16.5, 0), (.98, -.17, 0)), near(M['leg2'], (87.4, 13.4, 0), (.98, -.2, 0)), near(M['leg3'], (103.6, 13.5, -7.5), (-2.5, 12.5, -17))]
    P = _np(M['leg3']); J.append(V(P[np.argmax(np.linalg.norm(P - np.array(J[3]), axis=1))])); C = [near(M['arm'], (37.6, -21, -8), (.986, .164, 0)), near(M['wrist'], (75.2, -37.2, -4), (.72, -.69, 0)), near(M['wrist'], (71.3, -51, -5), (-.96, -.27, 0)), V((44, -69.5, -2.5))]; return J, C
def _frame(a, b): x = (b - a).normalized(); z = (V((0, 0, 1)) - x * x.z).normalized(); y = z.cross(x); M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = a; return M
def shell_mat(N):
    n = N('CRAB_SHELL', (.80, .14, .04), .25); P = n.obj(); tip, und, cur, h = n.attr('tip'), n.attr('under'), n.attr('curv'), n.attr('hue')
    a = n.noise(38, 6, .62, P); b = n.noise(150, 5, .6, P); g = n('TexVoronoi', {'Vector': P, 'Scale': 620.}).outputs[0]; gr = n.ramp(g, [(0, 1.), (.55, 0.)]); sp = n('TexVoronoi', {'Vector': P, 'Scale': 210., 'Randomness': 1.}); spot = n.math('MULTIPLY', n.ramp(sp.outputs[0], [(.14, 1.), (.34, 0.)]), n.ramp(n.noise(75, 2, .5, P), [(.42, 0.), (.54, 1.)]))
    base = n.ramp(n.math('ADD', n.math('MULTIPLY', a, .72), n.math('MULTIPLY', b, .28)), [(.30, (.085, .005, .002)), (.44, (.23, .012, .002)), (.55, (.40, .036, .003)), (.70, (.55, .105, .006))])
    c = n.mix(n.math('MULTIPLY', spot, .75), base, (.72, .33, .085)); c = n.mix(n.math('MULTIPLY', gr, .24), c, (.66, .20, .030)); rid = n.ramp(cur, [(.10, 0.), (.55, 1.)]); gro = n.ramp(n.math('MULTIPLY', cur, -1.), [(.04, 0.), (.45, 1.)])
    c = n.mix(n.math('MULTIPLY', rid, .62), c, (.64, .19, .030)); c = n.mix(n.math('MULTIPLY', gro, .75), c, (.10, .010, .006)); u = n.ramp(n.math('ADD', und, n.math('MULTIPLY', n.math('SUBTRACT', a, .5), .7)), [(.35, 0.), (.75, 1.)]); c = n.mix(n.math('MULTIPLY', u, .82), c, n.mix(b, (.52, .17, .05), (.78, .52, .28)))
    c = n.mix(n.math('MULTIPLY', h, n.math('ADD', .45, n.math('MULTIPLY', b, .8)), clamp=True), c, (.72, .36, .13))
    t = n.ramp(n.math('ADD', tip, n.math('MULTIPLY', n.math('SUBTRACT', b, .5), .25)), [(.62, 0.), (.80, 1.)]); c = n.mix(n.math('MULTIPLY', t, .93), c, (.035, .010, .008))
    r = n.math('ADD', .30, n.math('MULTIPLY', b, .25)); nor = n.bump(gr, .00030, .75); nor = n.bump(b, .0006, .45, nor); nor = n.bump(n.noise(2600, 3, .6, P), .00004, .5, nor); wet = n.ramp(n.noise(55, 3, .5, P), [(.35, .25), (.60, 1.)])
    return n.end(n.bsdf(Base_Color=c, Roughness=r, Subsurface_Weight=.06, Subsurface_Scale=.004, Subsurface_Radius=(1., .25, .08), Coat_Weight=n.math('MULTIPLY', wet, .7), Coat_Roughness=n.math('ADD', .06, n.math('MULTIPLY', b, .12)), Coat_Normal=n.bump(b, .0005, .25, n.bump(gr, .00025, .5)), Normal=nor))
def _hair(P, Nn, ok, n, rnd, L=(2.2, 5.0), w=.10, lean=(1, 0, 0)):
    """tapered bent hairs on the vertices where ok is true"""
    I = np.flatnonzero(ok); Vv, F = [], []
    for _ in range(n if len(I) else 0):
        i = int(rnd.choice(I)); p, nn = V(P[i]), V(Nn[i]); d = (nn + V(lean) * rnd.uniform(.4, 1.1) + V((rnd.gauss(0, .25), rnd.gauss(0, .25), rnd.gauss(0, .25)))).normalized(); l = rnd.uniform(*L); s = d.orthogonal().normalized(); q = d.cross(s); k = len(Vv); bend = V((rnd.gauss(0, .2), rnd.gauss(0, .2), -.25)) * l
        for j, r in enumerate((1, .75, .4)):
            c = p + d * l * j / 3 + bend * (j / 3) ** 2; Vv += [c + (s * math.cos(a) + q * math.sin(a)) * w * r for a in (0, 2.1, 4.2)]
        Vv.append(p + d * l + bend); F += [(k + 3 * j + a, k + 3 * j + (a + 1) % 3, k + 3 * j + 3 + (a + 1) % 3, k + 3 * j + 3 + a) for j in range(2) for a in range(3)] + [(k + 6 + a, k + 6 + (a + 1) % 3, k + 9) for a in range(3)]
    return Vv, F
def build(props):
    c, R = props.coll('CRAB'); N = props.N; rnd = random.Random(11)
    with bpy.data.libraries.load(D + '/src/crab_parts.blend') as (a, b): b.meshes = [m for m in a.meshes if m.startswith('CP_')]
    M = {m.name[3:].split('.')[0]: m for m in b.meshes}; J, C = _joint_points(M); shell = shell_mat(N)
    n = N('CRAB_SKIN', (.45, .12, .06), .4); skin = n.end(n.bsdf(Base_Color=n.ramp(n.noise(300, 3, .5, n.obj()), [(.3, (.20, .03, .015)), (.7, (.52, .16, .07))]), Roughness=.35, Coat_Weight=.6, Coat_Roughness=.1, Subsurface_Weight=.2, Subsurface_Scale=.003))
    n = N('CRAB_HAIR', (.5, .3, .12), .5); hair = n.end(n.bsdf(Base_Color=(.34, .17, .06), Roughness=.45))
    n = N('CRAB_EYE', (.01, .01, .012), .05); P = n.obj(); eye = n.end(n.bsdf(Base_Color=n.ramp(n.noise(420, 3, .5, P), [(.35, (.004, .003, .003)), (.75, (.020, .009, .005))]), Roughness=.16, Coat_Weight=1., Coat_Roughness=.015, Coat_IOR=1.6))
    def fin(name, P, F, mats, idx, at, mirror, smooth=True):
        """P in the local frame, mm; makes the metre mesh (and the mirrored one)"""
        m = bpy.data.meshes.new(name); Q = [(-p[0], p[1], p[2]) for p in P] if mirror else P; m.from_pydata([(q[0] * K, q[1] * K, q[2] * K) for q in Q], [], [f[::-1] for f in F] if mirror else F); m.update()
        for x in mats: m.materials.append(x)
        m.polygons.foreach_set('material_index', idx); m.shade_smooth()
        for k, v in at.items(): m.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', v)
        return m
    def part(key, frame, tip=None, under=0., hairs=0, hair_ok=None, balls=(), sy=1., pre=None, pale=None):
        """scan part -> local frame + joint skin balls + hairs; returns right and left mesh"""
        me = M[key]; cu, nn = _curv(me); P = _np(me)
        if pre: P = pre(P)
        I = np.array(frame.inverted()); p = P @ I[:3, :3].T + I[:3, 3]; nl = nn @ I[:3, :3].T; p[:, 1] *= sy; p[:, 2] *= sy; F = [tuple(q.vertices) for q in me.polygons]; k0 = len(p); idx = [0] * len(F); A = dict(tip=list(tip(P, p)) if tip else [0.] * k0, under=list(under(P, nn) if callable(under) else np.clip(-nl[:, 2], 0, 1) * under), curv=list(cu), hue=list(pale(P, p)) if pale else [0.] * k0); L = [tuple(x) for x in p]
        def more(vv, ff, mat): 
            k = len(L); L.extend(tuple(v) for v in vv); F.extend(tuple(i + k for i in f) for f in ff); idx.extend([mat] * len(ff)); [A[q].extend([0.] * len(vv)) for q in A]
        for (cc, r) in balls:
            b = bmesh.new(); bmesh.ops.create_uvsphere(b, u_segments=20, v_segments=12, radius=1); b.verts.ensure_lookup_table(); more([(cc[0] + v.co.x * r[0], cc[1] + v.co.y * r[1], cc[2] + v.co.z * r[2]) for v in b.verts], [[v.index for v in f.verts] for f in b.faces], 1); b.free()
        if hairs: vv, ff = _hair(p, nl, hair_ok(p, nl), hairs, rnd); more(vv, ff, 2)
        return [fin('CR_%s_%s' % (key, s), L, F, [shell, skin, hair], idx, A, s == 'L') for s in 'RL']
    def ob(name, me): o = bpy.data.objects.new(name, me); c.objects.link(o); o.parent = R; o.rotation_mode = 'QUATERNION'; return o
    # legs: four stiff pieces, shared by all eight legs; joint 0 at x=0, piece along +X
    FR = [_frame(J[i], J[i + 1]) for i in range(4)]; LEN = [(J[i + 1] - J[i]).length for i in range(4)]; R['leg_len'] = LEN
    def width(key, fr, x0, w=1.2): I = np.array(fr.inverted()); p = _np(M[key]) @ I[:3, :3].T + I[:3, 3]; q = p[abs(p[:, 0] - x0) < w]; return float(np.ptp(q[:, 1])) / 2 * THICK, float(np.ptp(q[:, 2])) / 2 * THICK
    PC = {}
    for i in range(4):
        k = 'leg%d' % i; w = width(k, FR[i], 1.0 if i else 3.); wv = [(V((0, 0, 0)), (max(w) * .86, w[0] * .9, w[1] * .9))]; tf = (lambda P, p: np.clip(p[:, 0] / LEN[3], 0, 1) ** 2 * .9) if i == 3 else None
        PC[k] = part(k, FR[i], tip=tf, under=.75, balls=wv, sy=THICK, pale=[None, lambda P, p: .25 * np.clip(p[:, 0] / LEN[1], 0, 1), lambda P, p: .25 + .35 * np.clip(p[:, 0] / LEN[2], 0, 1), lambda P, p: .6 + .35 * np.clip(p[:, 0] / LEN[3], 0, 1)][i], hairs=(60, 70, 110, 90)[i], hair_ok=(lambda p, n: (n[:, 2] < -.35) & (p[:, 0] > 4)) if i != 3 else (lambda p, n: (p[:, 0] < LEN[3] * .75) & (abs(n[:, 1]) > .3)))
    for s in 'RL':
        for q, *_ in LEGS:
            for i in range(4): o = ob('CRAB_%s%s%d' % (s, q, i), PC['leg%d' % i]['RL'.index(s)])
    # claw: pieces stay in the place of the scan (body space), the motion turns them about the joints
    I4 = Matrix(); fgr = lambda P, p: np.clip((40 - P[:, 0]) / 36, 0, 1) * .98
    arms = dict(arm=part('arm', I4, under=.5, balls=[(C[0], (4.6, 6.4, 6.0))], hairs=60, hair_ok=lambda p, n: (n[:, 1] < -.5) & (p[:, 0] > 42)), wrist=part('wrist', I4, under=.4, balls=[(C[1], (6.5, 6.5, 6.8))]), palm=part('palm', I4, tip=fgr, under=.55, balls=[(C[2], (6.0, 6.0, 7.2))]), finger=part('finger', I4, tip=fgr, balls=[(C[3] + V((0, 0, 0)), (3.4, 4.2, 4.2))]))
    for k, ms in arms.items():
        for s, m in zip('RL', ms): ob('CRAB_%s_%s' % (s, k), m)
    # shell: cut-off side ends are drawn to a short blunt point, higher vault
    def pre(P):
        P = P.copy(); x = abs(P[:, 0]); u = np.clip((x - 46) / 18, 0, 1); k = np.sqrt(np.clip(1 - u ** 2.6 * .93, 0, 1)); out = x > 40; yc, zc = 1.5, 7.2; P[:, 1] = np.where(out, yc + (P[:, 1] - yc) * k, P[:, 1]); P[:, 2] = np.where(out, zc + (P[:, 2] - zc) * (.25 + .75 * k), P[:, 2]); P[:, 0] += np.sign(P[:, 0]) * u ** 2 * 3.0
        P[:, 2] = np.where(P[:, 2] > 4, 4 + (P[:, 2] - 4) * 1.28, P[:, 2]); return P
    bs = [(V(p), r) for p, r in [((39, -3, -10), (4, 5, 5)), ((39, 9, -9), (4, 4.5, 5)), ((39, 19.5, -4), (4, 4.5, 5)), ((35, 27, 1), (5, 4.5, 5))]]; bs += [(V((-p.x, p.y, p.z)), r) for p, r in bs]
    ub = lambda P, nn: np.clip(-nn[:, 2] * 1.1 + .1, 0, 1) * np.clip((7 - P[:, 2]) / 8, 0, 1); ob('CRAB_shell', part('body', I4, under=ub, balls=bs, pre=pre, hairs=240, hair_ok=lambda p, n: (p[:, 1] < -30) & (p[:, 2] < 3) & (n[:, 1] < -.4))[0])
    # eyes: stalk, ball and lid; local origin at the foot of the stalk, up +Z
    def ring(prof, n=28, bend=0): return props.lathe(prof, n, cap0=True, cap1=True)
    H = 17.0; vs, fs = ring([(4.6, -6), (5.5, -2.5), (5.0, .5), (3.6, 3.6), (2.9, 7.5), (3.1, 11), (4.2, 14), (4.9, 16)]); k = len(vs); b = bmesh.new(); bmesh.ops.create_uvsphere(b, u_segments=40, v_segments=24, radius=1); b.verts.ensure_lookup_table(); vs += [(v.co.x * 6.1, v.co.y * 6.1, H + 3.6 + v.co.z * 7.3) for v in b.verts]; f2 = [[v.index + k for v in f.verts] for f in b.faces]; b.free()
    at = dict(tip=[0.] * len(vs), under=[.15] * len(vs), curv=[0.] * len(vs), hue=[0.] * len(vs))
    for s in 'RL': ob('CRAB_%s_eye' % s, fin('CR_eye_' + s, vs, fs + f2, [shell, eye], [0] * len(fs) + [1] * len(f2), at, s == 'L'))
    b = bmesh.new(); bmesh.ops.create_uvsphere(b, u_segments=40, v_segments=28, radius=1); bmesh.ops.delete(b, geom=[v for v in b.verts if v.co.y < -.02], context='VERTS')      # half shell at the back (+Y), turns about X over the eye
    b.verts.ensure_lookup_table(); b.verts.index_update(); g = bmesh.ops.solidify(b, geom=b.faces[:], thickness=.07); b.verts.index_update(); vs = [(v.co.x * 6.55, v.co.y * 6.55, v.co.z * 7.75) for v in b.verts]; fs = [[v.index for v in f.verts] for f in b.faces]; b.free(); at = dict(tip=[0.] * len(vs), under=[0.] * len(vs), curv=[0.] * len(vs), hue=[0.] * len(vs))
    for s in 'RL': ob('CRAB_%s_lid' % s, fin('CR_lid_' + s, vs, fs, [shell], [0] * len(fs), at, s == 'L'))
    # data for the motion (custom properties survive the append)
    R['claw_j'] = [x for p in C for x in p]
    # drops and sand, children of the shell object
    sh = bpy.data.objects['CRAB_shell']; me = sh.data; pts = []; dr = []
    for _ in range(9000):
        f = me.polygons[rnd.randrange(len(me.polygons))]
        if f.material_index: continue
        p, nn = f.center, f.normal
        if nn.z > .35 and len(dr) < 85 and p.z > 8 * K and rnd.random() < .06: dr.append((p.copy(), nn.copy(), (rnd.random() ** 2.4 * 1.5 + .35) * K))
        if (nn.z < .2 or p.y > 26 * K or (nn.z > .5 and rnd.random() < .05)) and len(pts) < 420 and rnd.random() < .12: pts.append((p.copy(), nn.copy(), (rnd.random() ** 2 * .30 + .13) * K))
    props.grains(c, sh, 'CRAB_sand', pts, rnd); props.drops(c, sh, 'CRAB_drops', dr)
    apply(pose('idle', 0)); return R
# ---------- motion
def _ss(x): x = max(0., min(1., x)); return x * x * (3 - 2 * x)
def _bump(x, w): return max(0., math.cos(max(-1., min(1., x / w)) * pi / 2)) ** 2
def base():
    """rest pose. claw numbers in degrees: lift arm, swing arm out, wrist up, twist, palm up, open fingers"""
    return dict(x=0., y=0., z=0., rx=0., ry=0., rz=0., feet=[0.] * 32, cR=[2., -1., 4., 0., 2., 5.], cL=[1., -3., 2., 0., 1., 4.], eR=[8., 5., 0., 22.], eL=[8., 5., 0., 22.])      # eyes: forward tilt, outward tilt, pulled in (mm), lid angle
UP = [30., 44., 50., 0., 92., 30.]; MIDC = [12., 8., 16., 0., 22., 12.]
_beat = [112., 27.55]
try:
    import layout as _L; _beat = [_L.BPM, _L.MUSIC0]
except Exception: pass
def _track(b):
    """dance path of the body at beat b: side (mm), turn (degrees)"""
    q = math.floor(b); f = b - q; e = q + _ss(min(1, f / .72)); return 34 * math.sin(pi * e / 4), 24 * (_bump((b - 3.25) % 8 if (b - 3.25) % 8 < 4 else (b - 3.25) % 8 - 8, 1.0) - _bump((b - 7.25) % 8 if (b - 7.25) % 8 < 4 else (b - 7.25) % 8 - 8, 1.0))
def _mixl(a, b, w): return [p + (q - p) * w for p, q in zip(a, b)]
def mix(a, b, w):
    """pose between two poses, w 0..1"""
    return {k: _mixl(a[k], b[k], w) if isinstance(a[k], list) else a[k] + (b[k] - a[k]) * w for k in a}
def pose(mode, t, beat0=None, bpm=None, start=None):
    p = base(); br = math.sin(t * 2 * pi / 2.6); rn = lambda s, f: noise.noise(V((t * f, s * 7.3, 2.1)))
    if mode == 'idle':
        p['z'] = .9 * br; p['rx'] = .8 * br
        for s, e in (('eR', 1), ('eL', 2)): p[s] = [10 + 16 * rn(e, .55) + 10 * rn(9, .8), 5 + 12 * rn(e + 4, .5), 0, 22]
        for s, e in (('cR', 3), ('cL', 5)): p[s] = _mixl(p[s], MIDC, .25 + .35 * rn(e, .4) + .1 * br); p[s][5] = 6 + 10 * max(0, rn(e + 1, .9))
    elif mode == 'look_up':
        w = _ss(t / .55); o = 1 + .10 * math.sin(max(0, t - .4) * 9) * math.exp(-max(0, t - .4) * 5); p['rx'] = -19 * w * o; p['z'] = 5 * w + .7 * br; p['y'] = 5 * w
        for s in ('eR', 'eL'): p[s] = [10 - 44 * w * o, 5 + 3 * w, -2.5 * w, 22 - 12 * w]
        for s in ('cR', 'cL'): p[s] = _mixl(p[s], [6, 10, 6, 0, 4, 12], w)
    elif mode == 'dance':
        b = (t - (_beat[1] if beat0 is None else beat0)) * (bpm or _beat[0]) / 60; X, rz = _track(b); p['x'] = X; p['rz'] = rz; hop = abs(math.sin(pi * b)); p['z'] = 9.5 * hop - 3.5; p['ry'] = 9.5 * math.sin(pi * (b + .5)); p['rx'] = -6 + 4 * math.cos(2 * pi * b)
        r = .5 + .5 * math.tanh(2.4 * math.sin(pi * (b + .5))) / math.tanh(2.4); both = max(_bump(((b + .6) % 4) - 3.85, .75), 0); uR, uL = max(r, both), max(1 - r, both); sn = 20 * max(0, math.sin(4 * pi * b)) 
        for s, u in (('cR', uR), ('cL', uL)): p[s] = _mixl([7, 14, 0, 0, -4, 5], UP, u); p[s][5] = 8 + sn * (.4 + .6 * u)
        lag = math.sin(pi * (b + .5) - .7); p['eR'] = [2 + 9 * math.cos(2 * pi * b - .8), 6 - 13 * lag, 0, 25]; p['eL'] = [2 + 9 * math.cos(2 * pi * b - .8), 6 + 13 * lag, 0, 25]
        # feet: two groups step in turns, a foot on the ground does not move
        F = []
        for i in range(8):
            g = 0 if (i % 4 + i // 4) % 2 == 0 else 1; o = .5 * g; q = math.floor(b - o); f = b - o - q; T0, T1 = _track(q + o + .5 - .28), _track(q + o + 1.5 - .28); w = _ss(f / .42); F += [T0[0] + (T1[0] - T0[0]) * w, T0[1] + (T1[1] - T0[1]) * w, 10 * math.sin(pi * min(1, f / .42)) if f < .42 else 0., 0.]
        p['feet'] = F
    elif mode == 'offended':
        # starts in the dance pose of film time `start` (default: both claws up), freezes, then the claws sink
        a = pose('dance', start, beat0, bpm) if start is not None else pose('dance', 3.25 * 60 / _beat[0], 0., _beat[0]); a = dict(a); f = a['feet']; f = a['feet'] = [0. if i % 4 == 2 else v for i, v in enumerate(f)]
        e = base(); mx = sum(f[0::4]) / 8; e.update(x=mx, feet=f, rz=sum(f[1::4]) / 8, z=-3., rx=-7., ry=4., cR=[-3, -4, -4, 0, -6, 0], cL=[-1, -2, 0, 0, -4, 0], eR=[-4, 0, 0, 112], eL=[-4, 9, 0, 106]); jolt = 1 - .12 * math.exp(-t * 14) * math.cos(t * 40)
        p = mix(a, e, 0.); p['z'] = a['z'] * jolt; wb = _ss((t - .30) / .8); wR, wL = _ss((t - .55) / 1.15), _ss((t - .80) / 1.25); we = _ss((t - .22) / .28)
        for k in ('x', 'z', 'rx', 'ry', 'rz'): p[k] = a[k] + (e[k] - a[k]) * wb
        p['cR'] = _mixl(a['cR'], e['cR'], wR); p['cL'] = _mixl(a['cL'], e['cL'], wL); p['eR'] = _mixl(a['eR'], e['eR'], we); p['eL'] = _mixl(a['eL'], e['eL'], we)
    elif mode == 'stare':
        bl = _bump(t - 1.45, .32) + 0; ti = _ss((t - 2.1) / .5); p.update(z=.6 * br, rx=-8., ry=7. * ti, y=0.); lid = 103 + 72 * bl
        p['eR'] = [0 + 1.5 * br, 3, 4 * bl, lid]; p['eL'] = [0 + 1.5 * br, 3, 4 * bl, lid - 3]; p['cR'] = [2, -2, 2, 0, 2, 3]; p['cL'] = [1, -3, 0, 0, 0, 2]
    else: raise ValueError(mode)
    return p
def _rot(deg, ax): return Matrix.Rotation(math.radians(deg), 4, ax)
def _about(c, R): return Matrix.Translation(c) @ R @ Matrix.Translation(-c)
def _leg(L, r, h, w=(1., .75, .55)):
    """angles of the four pieces so that the tip is r out and h up from the hip (h < 0)"""
    a, b = .75, .55
    def tip(a, b): s = [a, a - b * w[0], a - b * (w[0] + w[1]), a - b * sum(w)]; return sum(l * math.cos(q) for l, q in zip(L, s)), sum(l * math.sin(q) for l, q in zip(L, s)), s
    for _ in range(14):
        x, y, s = tip(a, b); ex, ey = r - x, h - y
        if abs(ex) + abs(ey) < 1e-4: break
        d = 1e-4; xa, ya, _s = tip(a + d, b); xb, yb, _s = tip(a, b + d); A, B, C, E = (xa - x) / d, (xb - x) / d, (ya - y) / d, (yb - y) / d; det = A * E - B * C
        if abs(det) < 1e-3: break
        a += max(-.3, min(.3, (E * ex - B * ey) / det)); b += max(-.3, min(.3, (A * ey - C * ex) / det)); b = max(.05, min(1.6, b))
    return tip(a, b)[2]
HIP = [V((39.0, -3, -10)), V((39.0, 9, -9)), V((39.0, 19.5, -4)), V((35.5, 27, 1))]
def apply(p, frame=None, ground=None, spread=1.0):
    """parts to their places. ground(x, y) -> z in metres (space of CRAB_ROOT), for feet on something that is not flat"""
    G = lambda x, y: ground(x * K, y * K) / K if ground else 0.
    R = bpy.data.objects['CRAB_ROOT']; L0 = list(R['leg_len']); C = [V(R['claw_j'][3 * i:3 * i + 3]) for i in range(4)]; Bm = Matrix.Translation((p['x'], p['y'], STAND + p['z'])) @ _rot(p['rz'], 'Z') @ _rot(p['ry'], 'Y') @ _rot(p['rx'], 'X') @ Matrix.Translation((0, -YC, 0)); out = {'CRAB_shell': Bm}
    for s, sg in (('R', 1), ('L', -1)):
        f = lambda M: M if sg > 0 else MIR @ M @ MIR
        a, y, w, tw, pu, op = p['c' + s]; A = _about(C[0], _rot(-a, 'Y') @ _rot(y, 'Z') @ Matrix.Scale(CLAW, 4)); W = A @ _about(C[1], _rot(w * .5, 'Y') @ _rot(-w * .5, 'Z')); Pm = W @ _about(C[2], _rot(pu, 'Y') @ _rot(tw, 'X')); Fm = Pm @ _about(C[3], _rot(op, 'Y') @ _rot(-op * .25, 'Z'))
        for k, M in (('arm', A), ('wrist', W), ('palm', Pm), ('finger', Fm)): out['CRAB_%s_%s' % (s, k)] = Bm @ f(M)
        fw, sd, dn, lid = p['e' + s]; E = Matrix.Translation((22.8, -37.8, 8.5 - dn)) @ _rot(sd, 'Y') @ _rot(fw, 'X'); out['CRAB_%s_eye' % s] = Bm @ f(E); out['CRAB_%s_lid' % s] = Bm @ f(E @ Matrix.Translation((0, 0, 20.6)) @ _rot(lid, 'X'))
        for i, (q, ang, rc, sz) in enumerate(LEGS):
            j = i + (0 if sg > 0 else 4); fx, fr, fz, _ = p['feet'][4 * j:4 * j + 4]; hp = HIP[i]; an = math.radians(ang); foot = V((sg * (hp.x + rc * spread * math.cos(an)), hp.y - YC + rc * spread * math.sin(an), 0)); foot = Matrix.Rotation(math.radians(fr), 3, 'Z') @ foot + V((fx, 0, 0)); foot.z = G(foot.x, foot.y) + fz + .3
            h = Bm @ V((sg * hp.x, hp.y, hp.z)); d = foot - h; r = math.hypot(d.x, d.y); az = math.atan2(d.y, d.x); L = [l * sz for l in L0]; S = _leg(L, r, d.z); at = h.copy()
            for k in range(4):
                M = Matrix.Translation(at) @ _rot(math.degrees(az), 'Z') @ _rot(-math.degrees(S[k]), 'Y') @ Matrix.Scale(sz, 4)
                if sg < 0: M = M @ _rot(180, 'Z')             # the mirrored piece runs along -X
                out['CRAB_%s%s%d' % (s, q, k)] = M; at += V((math.cos(az) * math.cos(S[k]), math.sin(az) * math.cos(S[k]), math.sin(S[k]))) * L[k]
    for n, M in out.items():
        o = bpy.data.objects[n]; o.location = M.translation * K; q = M.to_quaternion(); s = M.to_scale(); q = -q if o.rotation_quaternion.dot(q) < 0 else q; o.rotation_quaternion = q; o.scale = s
        if frame is not None: o.keyframe_insert('location', frame=frame); o.keyframe_insert('rotation_quaternion', frame=frame); o.keyframe_insert('scale', frame=frame) if n not in _scaled or frame is None else None; _scaled.add(n)
    return out
_scaled = set()
