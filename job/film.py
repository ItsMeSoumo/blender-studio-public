"""Whole film in grey. build() once, then go(t) sets everything for second t. Live and on the farm (headless, solid view)."""
import bpy, math, sys, os, random
from mathutils import Vector as V, Matrix, Quaternion
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pose as PO
FPS, DUR = 30, 35.4; NF = int(DUR * FPS)
rad = math.radians
def lin(t, a, b): return min(max((t - a) / (b - a), 0), 1)
def ss(t, a, b): u = lin(t, a, b); return u * u * u * (u * (u * 6 - 15) + 10)
def snap(t, a, b): return 1 - (1 - lin(t, a, b)) ** 3
def pchip(K, t):
    """smooth curve through the keys, never past them. K = [(t, v0, v1, ...)]"""
    n = len(K); t = min(max(t, K[0][0]), K[-1][0]); i = max(j for j in range(n - 1) if K[j][0] <= t); h = K[i + 1][0] - K[i][0]; u = (t - K[i][0]) / h; out = []
    for c in range(1, len(K[0])):
        d = lambda j: (K[j + 1][c] - K[j][c]) / (K[j + 1][0] - K[j][0])
        def m(j):
            if j == 0: return d(0)
            if j == n - 1: return d(n - 2) * .4
            a, b = d(j - 1), d(j)
            if a * b <= 0: return 0.
            w1, w2 = 2 * (K[j + 1][0] - K[j][0]) + K[j][0] - K[j - 1][0], K[j + 1][0] - K[j][0] + 2 * (K[j][0] - K[j - 1][0]); return (w1 + w2) / (w1 / a + w2 / b)
        a, b, ma, mb = K[i][c], K[i + 1][c], m(i) * h, m(i + 1) * h
        out.append((2*u**3 - 3*u*u + 1) * a + (u**3 - 2*u*u + u) * ma + (3*u*u - 2*u**3) * b + (u**3 - u*u) * mb)
    return out
# ------------------------------------------------------------------ places
BOMB = V((.62, -.30, .42)); BYAW = 30; SOCK = V((1.70, 1.02, .46)); RADIO = V((.66, .96, 1.42)); DOOR = V((-4.55, .35, 0))
R0, RS, RP = (0, 0, 50), (1.36, .42, 150), (.92, -1.78, 32)          # by the bomb, by the socket, proud in front
def w2r(root, p):
    a = rad(root[2]); d = V(p) - V((root[0], root[1], 0)); return (d.x * math.cos(a) + d.y * math.sin(a), -d.x * math.sin(a) + d.y * math.cos(a), d.z)
#         t      x     y    yaw
ROOT = [(0, *R0), (16.45, *R0), (17.0, *RS), (18.55, *RS), (19.35, 1.36, .44, 66), (21.2, 1.36, .44, 36), (23.4, 1.36, .40, 36), (24.6, 1.45, -.60, 10), (25.9, RP[0], RP[1], 28), (26.4, *RP), (29.0, *RP), (29.35, .72, -1.62, -70), (30.1, -.02, -.70, -150), (30.5, 0, 0, -310), (30.6, 0, 0, -310), (31.5, 0, 0, -310), (32.0, .60, .42, -250), (32.3, 1.36, .42, -210), (32.68, 1.36, .42, -210), (33.08, 1.36, .42, -300), (36, 1.36, .42, -304)]
def root(t): return pchip(ROOT, t)
# ------------------------------------------------------------------ poses
mk, H, KN, ST = PO.mk, PO.HAND, PO.KNEEL, PO.STAND
KNEE = mk(KN, spine=(17, 0, 2), chest=(18, 2, 3), head=(44, 8, 12), shrug_L=(0, 6), shrug_R=(0, 6), h_L=(.16, -.50, .86), f_L=(-.80, -.55, .22), hs_R='w', h_R=(-.140, -.270, .592), f_R=(.12, -1, -.42), p_R=(0, .40, -1), e_R=(-1, .5, .2), c_R=((14, 16, 8), (16, 18, 8), (18, 20, 10), (20, 22, 10), (2, 8, 6)))
LUNGE = mk(KNEE, hips=(0, .06, .66), hips_r=(20, 0, 0), spine=(22, 0, 4), chest=(16, 0, 6), head=(40, 10, 16), h_L=(.26, -.42, 1.02), h_R=(-.30, -.36, .78))
BACK = mk(KNEE, spine=(6, 0, -8), chest=(4, 0, -14), head=(6, 0, -62), h_L=(.16, -.42, .90), shrug_L=(10, 6), shrug_R=(10, 6))
SEEK = mk(KNEE, spine=(8, 0, 10), chest=(6, 2, 18), head=(18, 6, 58), h_L=(.42, -.36, .98), f_L=(.1, -.8, .5), e_L=(1, .3, -.5))
ASK = mk(KNEE, hips_r=(18, 0, 6), spine=(24, 4, 8), chest=(20, 6, 8), head=(34, 20, 16), shrug_L=(6, 14), shrug_R=(6, 14), h_L=(.12, -.44, .60), hs_R='c', h_R=(.03, -.235, .10), f_R=(1, -.12, .22), p_R=(-.1, 1, .1), e_R=(-1, -.2, -.6), c_R=H['flat'])
THINK = KN
TH2 = mk(KN, head=(17, 7, -16), chest=(8, -6, 1)); TH3 = mk(KN, head=(-8, -10, 14), chest=(2, 2, 4)); TH4 = mk(KN, head=(20, 24, 6))
GR = lambda root_, p, **k: w2r(root_, p)
AT = mk(KNEE, hips=(0, .02, .56), hips_r=(18, 0, 0), spine=(16, 0, 0), chest=(8, 0, 0), head=(22, 0, 0), h_L=(.20, -.34, .74), f_L=(-.2, -1, 0), p_L=(-1, 0, 0), h_R=w2r(RS, SOCK + V((.03, -.165, -.01))), f_R=(-.05, -1, .05), p_R=(.9, 0, -.3), e_R=(-1, .3, -.3), c_R=H['hold'])
PULL = mk(AT, spine=(4, 0, -14), chest=(0, 0, -16), hips_r=(8, 0, -8), h_R=(-.34, -.22, .82), head=(16, 0, 8))
PUTIN = mk(AT, spine=(18, 0, -8), chest=(12, 0, -8), h_L=w2r(RS, SOCK + V((-.03, -.165, -.01))), f_L=(0, -1, .03), p_L=(-.9, 0, -.3), e_L=(1, .3, -.3), h_R=(-.36, .02, .60), c_R=H['open'], head=(24, 0, 10))
CHARGE = mk(ST, spine=(-4, 0, 0), chest=(-8, 0, 0), head=(-14, 6, 0), shrug_L=(14, -4), shrug_R=(14, -4), h_L=(.30, -.10, .86), h_R=(-.30, -.10, .86))
LISTEN = mk(ST, hips=(-.02, 0, .89), spine=(2, -4, -4), chest=(2, -6, -8), head=(-2, -18, -34), h_R=(-.24, -.16, .90))
SHRUG = mk(ST, hips=(.02, 0, .888), spine=(3, 3, 0), chest=(4, 4, 0), head=(12, 20, 10), shrug_L=(24, 8), shrug_R=(24, 8), h_L=(.40, -.26, 1.13), f_L=(.65, -.75, .15), p_L=(-.1, .1, 1), e_L=(.5, .5, -1), h_R=(-.40, -.26, 1.13), f_R=(-.65, -.75, .15), p_R=(.1, .1, 1), e_R=(-.5, .5, -1), c_L=H['open'], c_R=H['open'])
AWAY = mk(SHRUG, head=(-6, -10, -38), shrug_L=(4, 4), shrug_R=(4, 4), h_L=(.30, -.08, .84), f_L=ST['f_L'], p_L=ST['p_L'], e_L=ST['e_L'], h_R=(-.30, -.08, .84), f_R=ST['f_R'], p_R=ST['p_R'], e_R=ST['e_R'])
WALK = mk(ST, spine=(3, 0, 0), chest=(-4, 0, 0), head=(-4, 4, 0))
PROUD = mk(ST, hips=(0, -.02, .892), hips_r=(-6, 0, 0), spine=(-7, 0, 0), chest=(-12, 0, 0), head=(-12, -4, -8), shrug_L=(3, -12), shrug_R=(3, -12), a_L=(.20, .0, .102), a_R=(-.20, .0, .102), ft_L=(0, 0, 22), ft_R=(0, 0, -22), h_L=(.205, -.075, 1.045), f_L=(-.55, -.45, -.65), p_L=(-.75, .45, .35), e_L=(1, .45, 0), h_R=(-.205, -.075, 1.045), f_R=(.55, -.45, -.65), p_R=(.75, .45, .35), e_R=(-1, .45, 0), c_L=H['fist'], c_R=H['fist'])
FREEZE = mk(PROUD, head=(2, 0, -10), chest=(-4, 0, 0), shrug_L=(16, 0), shrug_R=(16, 0)); LOOKB = mk(FREEZE, head=(4, 0, -64), chest=(-2, 0, -26), spine=(0, 0, -14))
RUN = mk(ST, spine=(10, 0, 0), chest=(8, 0, 0), head=(14, 0, 0), h_L=(.30, -.22, .98), h_R=(-.30, -.22, .98))
FEEL = mk(KNEE, hips_r=(16, 0, 4), spine=(18, 0, 6), chest=(14, 4, 6), head=(30, 18, 14), h_L=(.40, -.40, .66), f_L=(.5, -.8, -.2), p_L=(.2, 0, -1), c_L=H['flat'], hs_R='c', h_R=(.03, -.235, .10), f_R=(1, -.12, .22), p_R=(-.1, 1, .1), e_R=(-1, -.2, -.6), c_R=H['flat'])
YOURS = mk(ST, hips=(0, .04, .87), hips_r=(12, 0, 0), spine=(14, 0, 0), chest=(8, 0, 0), head=(22, 16, 0), h_L=(.34, -.40, .98), f_L=(.45, -.9, .05), p_L=(-.2, .1, 1), e_L=(1, .4, -.5), c_L=H['open'], hs_R='c', h_R=(.03, -.235, .10), f_R=(1, -.12, .22), p_R=(-.1, 1, .1), e_R=(-1, -.2, -.6), c_R=H['flat'])
#        starts, seconds, pose
POSES = [(0, .01, LUNGE), (.25, .95, KNEE), (4.35, .4, BACK), (5.9, .5, SEEK), (8.75, .7, ASK), (10.6, .5, mk(ASK, head=(28, 27, 12), spine=(27, 5, 8))), (12.9, .8, THINK), (14.35, .4, TH2), (15.15, .4, TH3), (15.95, .4, TH4),
         (16.42, .5, AT), (17.3, .28, PULL), (17.72, .5, PUTIN), (18.55, .8, CHARGE), (20.25, .45, LISTEN), (21.5, .4, SHRUG), (22.55, .4, AWAY), (23.3, .5, WALK), (25.9, .5, PROUD), (28.0, .15, FREEZE), (28.55, .35, LOOKB), (28.98, .3, RUN), (30.2, .45, FEEL), (31.45, .25, RUN), (31.75, .35, PUTIN), (32.25, .2, mk(PUTIN, h_L=(.26, -.30, .80))), (32.36, .26, PUTIN), (32.70, .42, YOURS)]
LEAD = dict(head=(-.06, .8), chest=(-.02, .9), spine=(0, 1), hips=(.0, 1.05), hips_r=(0, 1.05))
# ------------------------------------------------------------------ camera: t, target, azimuth (0 = from the south, 90 = from the east), height angle, distance, lens, roll
FC, CK = (.10, -.22, 1.06), (.68, -.42, .56)
CAM = [(0.00, .40, -.30, .80, 58, -7, 1.50, 32, -9), (1.10, .33, -.28, .82, 30, -2, 1.85, 32, -3), (2.60, .18, -.24, .94, 14, 5, 1.45, 34, 4), (4.05, .20, -.16, 1.08, 40, 2, .86, 34, 7),
       (4.66, -2.7, .10, .95, 62, 7, 2.6, 26, -5), (5.45, -3.8, .28, .80, 74, 3, 2.05, 26, 3), (5.98, .60, -.05, .52, 72, 16, 1.55, 30, -7), (6.60, .98, .26, .20, 56, 16, 1.05, 30, -5), (7.45, 1.62, .92, .40, 36, 9, .86, 32, 4), (8.05, 1.45, .72, .50, 48, 9, 1.45, 30, 3), (8.75, .62, .02, .76, 74, 6, 2.25, 30, -2),
       (9.80, .34, -.26, .76, 88, -5, 1.62, 32, -7), (11.4, .38, -.28, .74, 54, -6, 1.45, 32, 3), (12.3, .62, -.40, .57, 34, 0, .95, 34, 5), (13.2, *CK, 29, 1, .50, 36, 1), (13.85, .56, -.38, .66, 40, 0, .92, 34, -3),
       (14.6, .36, -.30, .82, 66, -3, 1.50, 32, -7), (15.6, .32, -.30, .82, 38, -4, 1.45, 32, 0), (16.4, .36, -.30, .78, 6, -1, 1.60, 32, 7), (17.0, 1.58, .84, .54, 26, 7, 1.05, 32, -3), (17.7, 1.62, .88, .50, 48, 5, .90, 32, 3), (18.4, 1.62, .90, .52, 60, 3, .78, 34, 5), (19.1, 1.42, .50, 1.22, 66, -5, 1.05, 30, -4), (19.9, 1.34, .42, 1.62, 56, -4, .92, 32, -6),
       (20.6, .72, .90, 1.42, 26, 1, .72, 34, 4), (21.25, .74, .84, 1.40, 10, 0, .84, 34, 2), (21.9, 1.08, .10, 1.12, 10, 3, 2.45, 30, -3), (23.1, 1.02, .05, 1.06, 28, 5, 2.55, 30, 3),
       (24.2, .85, -.2, 1.45, 8, 6, 4.6, 27, 3), (25.4, .40, -.6, 2.4, 3, 8, 8.4, 24, -2), (26.3, .12, -.6, 3.05, 1, 9, 11.8, 23, 0), (26.95, .06, -.8, 2.95, -2, 8, 12.3, 23, 1),
       (27.35, .75, -1.35, 1.55, 6, 4, 5.2, 26, -4), (27.85, 1.12, -1.48, 1.06, 24, -2, 2.45, 28, -6), (28.55, 1.10, -1.42, 1.06, 38, 0, 2.15, 28, -2), (29.2, .92, -1.20, 1.02, 34, 3, 2.25, 28, 4), (29.95, .55, -.60, .84, 18, 6, 1.95, 28, 6), (30.6, .40, -.34, .82, 32, 7, 1.50, 32, 1), (31.35, .42, -.32, .82, 46, 8, 1.28, 32, -4),
       (31.95, 1.22, .56, .62, 40, 7, 1.65, 30, -4), (32.6, 1.60, .88, .52, 48, 5, .90, 32, 4), (33.10, 1.38, .36, 1.22, 62, -2, 1.45, 30, 2), (33.65, 1.26, .26, 1.18, 56, 0, 1.75, 30, -2), (34.10, .88, -.10, .68, 46, 6, 1.25, 32, -5), (34.42, CK[0], CK[1], CK[2], 36, 3, .72, 34, -3), (34.80, CK[0] + .05, CK[1] + .03, CK[2] - .015, 30, 0, .46, 36, 0), (35.4, CK[0] + .062, CK[1] + .036, CK[2] - .013, 30, 0, .33, 36, 1)]
HITS = ((.95, .010), (4.55, .012), (12.95, .010), (17.38, .016), (18.22, .014), (23.75, .010), (24.35, .010), (24.95, .010), (25.55, .012), (28.0, .010), (32.75, .014), (34.45, .012))
def cam_at(t):
    x, y, z, az, el, d, ln, ro = pchip(CAM, t); k = sum(a * math.exp(-8 * (t - h)) for h, a in HITS if t >= h); az += .6 * math.sin(t * 1.9); el += .5 * math.sin(t * 2.3 + 1)
    tg = V((x, y, z)) + V((math.sin(t * 61), math.sin(t * 47 + 1), math.sin(t * 53 + 2))) * d * k; a, e = rad(az), rad(el)
    dr = V((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))); p = tg + dr * d; X = V((0, 0, 1)).cross(dr).normalized(); return p, Matrix((X, dr.cross(X), dr)).transposed().to_quaternion() @ Quaternion((0, 0, 1), rad(ro) + k * .5 * math.sin(t * 70)), ln
# ------------------------------------------------------------------ building
G = {}
def mat(n, c):
    m = bpy.data.materials.get(n) or bpy.data.materials.new(n); m.diffuse_color = (*c, 1); return m
def mesh(n, v, f, m, par=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    me = bpy.data.meshes.new(n); me.from_pydata([tuple(p) for p in v], [], f); me.update(); o = bpy.data.objects.new(n, me); bpy.context.scene.collection.objects.link(o)
    if m: me.materials.append(m)
    o.parent = par; o.location = loc; o.rotation_euler = [rad(a) for a in rot]; return o
def box(n, c, s, m, par=None, rot=(0, 0, 0)):
    a, b, d = (q / 2 for q in s); return mesh(n, [(i * a, j * b, k * d) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m, par, c, rot)
def turn(n, prof, m, par=None, loc=(0, 0, 0), rot=(0, 0, 0), seg=20):
    v = [(r * math.cos(math.tau * i / seg), r * math.sin(math.tau * i / seg), z) for r, z in prof for i in range(seg)]; f = [(j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i) for j in range(len(prof) - 1) for i in range(seg)]
    return mesh(n, v, f + [tuple(range(seg))[::-1], tuple(range((len(prof) - 1) * seg, len(prof) * seg))], m, par, loc, rot)
def copy(o, loc, rot=(0, 0, 0), s=1., m=None):
    q = bpy.data.objects.new(o.name, o.data); bpy.context.scene.collection.objects.link(q); q.location = loc; q.rotation_euler = [rad(a) for a in rot]; q.scale = (s,) * 3
    if m: q.material_slots[0].link = 'OBJECT'; q.material_slots[0].material = m
    return q
def empty(n, loc=(0, 0, 0), rot=(0, 0, 0)):
    o = bpy.data.objects.new(n, None); bpy.context.scene.collection.objects.link(o); o.location = loc; o.rotation_euler = [rad(a) for a in rot]; return o
def show(o, on): o.hide_render = o.hide_viewport = not on
def cord(n, m, r=.007, k=26):
    c = bpy.data.curves.new(n, 'CURVE'); c.dimensions = '3D'; c.bevel_depth = r; c.bevel_resolution = 2; s = c.splines.new('POLY'); s.points.add(k - 1); o = bpy.data.objects.new(n, c); c.materials.append(m); bpy.context.scene.collection.objects.link(o); return o
def lay(o, P):
    """rounded line through the points"""
    s = o.data.splines[0].points; n = len(s); K = [(i, *p) for i, p in enumerate(P)]
    for i in range(n): q = pchip(K, i / (n - 1) * (len(P) - 1)); s[i].co = (q[0], q[1], max(q[2], .008), 1)


def build():
    S = bpy.context.scene; rng = random.Random(4)
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    with bpy.data.libraries.load(HERE + '/robot_light.blend') as (a, b): b.objects = a.objects
    for o in b.objects: S.collection.objects.link(o)
    R = {o.name.split('.')[0]: o for o in b.objects}; rig = G['rig'] = next(o for o in b.objects if o.type == 'ARMATURE'); head = G['head'] = R['head']; rig.location = (0, 0, 0); rig.rotation_euler = (0, 0, 0); bpy.context.view_layer.update(); G['po'] = PO.Poser(rig)
    for o in b.objects:
        for m in o.modifiers:
            if m.type == 'SUBSURF': m.levels = m.render_levels = 1
    # ---- colours
    for n_, c_ in dict(f_suit=(1., .36, .05), f_head=(.95, .93, .88), f_hands=(.95, .93, .88)).items(): bpy.data.materials[n_].diffuse_color = (*c_, 1)
    fl1, fl2 = mat('floor1', (.36, .37, .39)), mat('floor2', (.27, .28, .30)); wl, wl2 = mat('wall1', (.05, .33, .37)), mat('wall2', (.10, .48, .50)); wd, wd2 = mat('wood', (.42, .24, .10)), mat('wood2', (.30, .16, .07)); dk, mt = mat('dark', (.10, .11, .12)), mat('metal', (.40, .42, .45)); red, yel = mat('red', (.75, .05, .04)), mat('yellow', (.95, .65, .04)); wh, blk, blu = mat('white', (.9, .9, .88)), mat('black', (.02, .02, .025)), mat('blue', (.05, .22, .75))
    G['on'] = mat('clock_on', (1, .08, .03)); G['off'] = mat('clock_off', (.10, .03, .03)); G['bar'] = mat('bar', (1, .03, .02)); G['ink'] = mat('ink', (.02, .02, .02)); G['light'] = mat('lamp', (.3, .3, .3)); G['rlamp'] = mat('radiolamp', (.1, .3, .1)); G['sky'] = mat('outside', (1, .93, .70))
    # ---- hall
    for i in range(-9, 10):
        for j in range(-28, 4): box('tile', (i * .75, j * .75 - .1, -.02), (.75, .75, .04), fl1 if (i + j) % 2 else fl2)
    for i in range(-8, 9):
        for j in range(8): box('brick', (i * .58 + (.29 if j % 2 else 0), 1.10, .16 + j * .32), (.565, .10, .305), wl if j < 4 else wl2)
    box('rail', (0, 1.06, 2.60), (9.6, .16, .10), yel); bm = mat('back', (.16, .22, .30)); box('backwall', (0, 2.6, 5.4), (10, .1, 6.2), bm); box('roof', (0, -6, 8.6), (10, 18, .1), bm); [box('beam', (0, 1.5 - i * 2.6, 8.4), (9.6, .25, .3), mt) for i in range(6)]
    for sx in (-1, 1): box('sidewall', (sx * 4.75, -9.5, 4.2), (.1, 18, 8.4), bm)
    for k in range(4): box('westwall', (-4.70, (-1.55 if k < 2 else 1.0) + (0, 0, 0, 0)[k], (.6, 1.8, .6, 1.8)[k]), (.1, (2.7, 2.7, .3, .3)[k], 1.18), wl if k % 2 == 0 else wl2)
    box('lintel', (-4.70, -.1, 3.0), (.1, 5.6, 1.3), wl2); box('outside', (-5.3, .33, 1.2), (.05, 2.4, 2.8), G['sky'])
    G['door'] = empty('DOOR', (-4.66, .88, 0)); box('doorleaf', (0, -.54, 1.15), (.06, 1.08, 2.3), red, G['door']); box('doorbar', (.06, -.54, 1.05), (.05, .8, .06), wh, G['door'])
    G['helmet'] = empty('HELMET', (-3.15, -.25, 0)); turn('helm', [(.17, 0), (.165, .02), (.125, .025), (.12, .07), (.085, .125), (.03, .148)], yel, G['helmet']); box('helmrib', (0, 0, .135), (.20, .035, .04), yel, G['helmet'])
    G['chair'] = empty('CHAIR', (-3.75, -.55, 0)); box('seat', (0, 0, .48), (.44, .44, .07), blu, G['chair']); box('backrest', (0, .22, .82), (.42, .06, .5), blu, G['chair']); turn('stem', [(.03, .05), (.03, .46)], mt, G['chair']); [box('leg', (.14 * math.cos(a), .14 * math.sin(a), .05), (.30, .05, .04), dk, G['chair'], (0, 0, math.degrees(a))) for a in (0, 1.257, 2.513, 3.77, 5.027)]
    G['mug'] = turn('mug', [(.045, 0), (.045, .10)], wh, None, (-2.7, .35, .05)); G['paper'] = [box('paper', (0, 0, 0), (.21, .29, .004), wh) for _ in range(9)]
    # ---- rockets and racks
    rk = empty('ROCKET', (0, 0, -30)); tube = turn('rk', [(.02, -.62), (.02, -.22), (.085, -.22), (.085, .24), (.115, .24), (.05, .40), (.005, .46)], red, None, (0, 0, -30)); fin = G['fins'] = []
    cols = [red, yel, blu, wh, mat('orange', (.95, .35, .04)), mat('pink', (.85, .10, .40)), mat('green', (.10, .60, .22))]; n = 0; G['hid'] = []
    def dusk(c, k=.05):
        m = mat('dusk%d' % len(G['hid']), c); G['hid'].append((m, c)); return m
    RC = [dusk(c) for c in ((.9, .06, .05), (1, .72, .05), (.08, .28, .95), (.95, .95, .93), (1, .40, .04), (.95, .12, .48), (.10, .72, .26))]; sh = dusk((.42, .24, .10)); G['hid'].append((bm, (.16, .22, .30)))
    for j, z in enumerate((3.35, 4.70, 6.05, 7.40)):
        box('shelf', (0, 1.75, z - .72), (9.4, .8, .08), sh)
        for i in range(-10, 11): copy(tube, (i * .43 + (.2 if j % 2 else 0), 1.72 - rng.random() * .08, z), (0, 0, 0), 1.15, RC[(i * 3 + j * 2) % 7]); n += 1
    for sx in (-1, 1):
        for j, z in enumerate((.90, 2.30, 3.70, 5.10, 6.50)):
            box('shelf', (sx * 2.62, -9.6, z - .78), (.8, 9.8, .08), sh)
            for i in range(24): copy(tube, (sx * 2.45, -4.9 - i * .40, z), (0, 0, 0), 1.25, RC[(i * 2 + j * 3 + (sx > 0)) % 7]); n += 1
        for i in range(5): box('post', (sx * 2.18, -4.75 - i * 2.4, 3.3), (.09, .09, 6.6), mt)
    for x, y, a, s in ((-2.3, .45, 10, .62), (-2.35, .42, 22, .5), (-1.75, .60, -8, .5), (2.75, .35, -14, .66), (2.72, .32, 6, .5)): z = s / 2 if (x, y) not in ((-2.35, .42), (2.72, .32)) else .62 + .25; box('crate', (x, y, z), (s, s, s), wd, None, (0, 0, a)); box('band', (x, y, z), (s * 1.02, s * 1.02, s * .16), red, None, (0, 0, a))
    # ---- belt with boxes, lamps, wheel
    box('beltbody', (-1.35, -7.9, .42), (.70, 9.4, .10), dk); [box('beltleg', (-1.35, -3.6 - i * 2.1, .2), (.6, .08, .4), mt) for i in range(5)]; G['boxes'] = []
    for i in range(11):
        e = empty('BOX', (-1.35, 0, .47)); box('pack', (0, 0, .15), (.42, .42, .30), cols[i % 7], e); box('packlid', (0, 0, .31), (.45, .45, .04), wh, e); G['boxes'].append(e)
    G['lamps'] = []
    for i in range(6):
        m = mat('lamp%d' % i, (.12, .12, .12)); e = empty('LAMP', (1.05 * (-1) ** i, -.2 - i * 2.0, 6.6)); turn('shade', [(.06, .30), (.10, .22), (.42, .0)], dk, e); turn('bulb', [(.36, -.01), (.30, -.06), (.05, -.10)], m, e); turn('rod', [(.015, .28), (.015, 3.2)], dk, e); G['lamps'].append((e, m))
    G['wheel'] = empty('WHEEL', (2.55, .90, 1.95), (90, 0, 0)); turn('rim', [(.46, -.05), (.52, 0), (.46, .05)], yel, G['wheel']); [box('spoke', (0, 0, .07), (.86, .07, .03), dk, G['wheel'], (0, 0, a)) for a in (0, 60, 120)]
    # ---- bomb on its crate
    box('bcrate', (.64, -.24, .20), (.62, .46, .40), wd, None, (0, 0, BYAW - 14)); [box('bplank', (.64, -.24, z), (.635, .475, .03), wd2, None, (0, 0, BYAW - 14)) for z in (.10, .20, .30)]
    b_ = G['bomb'] = empty('BOMB', BOMB, (0, 0, BYAW)); box('bbody', (0, 0, .125), (.36, .20, .21), dk, b_); box('bframe', (0, -.101, .125), (.30, .012, .15), mt, b_); box('bglass', (0, -.106, .125), (.27, .010, .125), blk, b_)
    for i in (-1, 0, 1): turn('stick', [(.045, 0), (.045, .15)], red, b_, (i * .098, .02, .23)); turn('cap', [(.018, 0), (.018, .03)], yel, b_, (i * .098, .02, .38))
    D = G['digit'] = []; w, h, t = .036, .043, .012
    for x in (-.052, .052):
        q = {}
        for k, (cx, cz, sx, sz) in dict(a=(0, h * 1.02, w, t), g=(0, 0, w, t), d=(0, -h * 1.02, w, t), f=(-w * .72, h * .51, t, h * .84), b=(w * .72, h * .51, t, h * .84), e=(-w * .72, -h * .51, t, h * .84), c=(w * .72, -h * .51, t, h * .84)).items(): q[k] = box('seg', (x + cx, -.1125, .125 + cz), (sx, .004, sz), G['off'], b_)
        D.append(q)
    lb = G['lowbat'] = [box('lb', (cx, -.114, .125 + cz), (sx, .004, sz), G['on'], b_) for cx, cz, sx, sz in ((0, .040, .17, .008), (0, -.040, .17, .008), (-.085, 0, .008, .088), (.085, 0, .008, .088), (.097, 0, .014, .034), (-.062, 0, .024, .060))]
    # ---- socket, plugs, cords, radio
    box('sockplate', SOCK + V((0, .015, 0)), (.16, .03, .16), wh); [box('hole', SOCK + V((x, -.002, 0)), (.014, .01, .034), blk) for x in (-.022, .022)]; box('sockring', SOCK + V((0, .026, 0)), (.24, .02, .24), yel)
    def plug(n, m):
        e = empty(n); turn('pbody', [(.012, -.075), (.022, -.045), (.026, .015), (.026, .03)], m, e); [box('pin', (x, 0, .045), (.007, .010, .032), mt, e) for x in (-.011, .011)]; e.rotation_mode = 'QUATERNION'; e.scale = (1.35,) * 3; return e
    G['pb'], G['pr'] = plug('PLUG_B', dk), plug('PLUG_R', wh); G['cb'], G['cr'] = cord('CORD_B', yel, .0095), cord('CORD_R', blu, .0085)
    r = G['radio'] = empty('RADIO', RADIO); box('rbody', (0, 0, 0), (.24, .08, .15), red, r); turn('speaker', [(.052, 0), (.045, .012)], blk, r, (-.05, -.04, 0), (90, 0, 0)); box('rdial', (.065, -.042, .02), (.07, .01, .05), wh, r); box('rl', (.065, -.044, -.04), (.028, .012, .020), G['rlamp'], r); box('ant', (.10, 0, .22), (.008, .008, .32), mt, r, (0, 18, 0)); box('rshelf', (0, .02, -.095), (.36, .16, .03), wd)
    # ---- battery face, laid on the head
    from mathutils.bvhtree import BVHTree
    me = head.data; T = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons]); z0 = -.004
    def patch(u0, u1, v0, v1, m, lift=.0016, nu=8, disc=False):
        P = []; F = []
        for j in range(5 if not disc else 2):
            for i in range(nu + 1):
                if disc: a = math.tau * i / nu; u, v = u0 + v0 * math.cos(a) * j, u1 + v0 * math.sin(a) * j
                else: u, v = u0 + (u1 - u0) * i / nu, v0 + (v1 - v0) * j / 4
                a = u / .0775; d = V((math.sin(a), -math.cos(a), 0)); c = V((0, .012, z0 + v)); hit = T.ray_cast(c + d * .3, -d)[0]; P.append((hit or c + d * .08) + d * lift)
        for j in range(4 if not disc else 1):
            for i in range(nu): q = j * (nu + 1) + i; F.append((q, q + 1, q + nu + 2, q + nu + 1))
        o = mesh('face', P, F, m, head); return o
    W, H_, k = .058, .031, .0052
    [patch(*q, G['ink']) for q in ((-W, W, H_ - k, H_), (-W, W, -H_, -H_ + k), (-W, -W + k, -H_, H_), (W - k, W, -H_, H_), (W, W + .008, -.013, .013))]
    G['cells'] = [patch(-W + .010 + i * .0202, -W + .010 + i * .0202 + .0165, -H_ + .010, H_ - .010, G['bar'], .0018) for i in range(5)]
    G['dots'] = [patch(x, 0, .0098, 0, G['ink'], .002, 16, True) for x in (-.031, 0, .031)]
    # ---- camera and solid look
    c = bpy.data.cameras.new('Cam'); c.sensor_fit = 'VERTICAL'; c.sensor_height = 36; c.clip_start = .02; c.clip_end = 60; G['cam'] = o = bpy.data.objects.new('Cam', c); S.collection.objects.link(o); S.camera = o; o.rotation_mode = 'QUATERNION'
    d = S.display.shading; d.light = 'STUDIO'; d.color_type = 'MATERIAL'; d.show_shadows = True; d.shadow_intensity = .45; d.show_cavity = True; S.display.light_direction = (-.35, .5, .75); S.view_settings.view_transform = 'Standard'; S.view_settings.look = 'None'; S.view_settings.exposure = .75; S.render.fps = FPS; S.render.resolution_x, S.render.resolution_y = 540, 960; S.world = S.world or bpy.data.worlds.new('W'); G['world'] = S.world; S.display.render_aa = '8'
    solve_poses(); print('objects', len(bpy.data.objects), 'rockets', n)


def solve_poses():
    """hands in head or chest space are written as fixed places, so that all poses can be mixed"""
    po = G['po']; out = []
    for t, d, P in POSES:
        P = dict(P); po.last = {}; Q, C = po.solve(P)
        for q in 'LR':
            sp = P['hs_' + q]
            if sp != 'w':
                F, O = {'h': (Q['head'], po.hc), 'c': (Q['chest'], C['chest']), 'p': (Q['hips'], C['hips'])}[sp]; P['h_' + q] = tuple(O + F @ V(P['h_' + q])); P['f_' + q] = tuple(F @ V(P['f_' + q])); P['p_' + q] = tuple(F @ V(P['p_' + q])); P['hs_' + q] = 'w'
        out.append((t, d, P))
    G['P'] = out


def mix(a, b, u): return tuple(mix(x, y, u) for x, y in zip(a, b)) if isinstance(a, (tuple, list)) else a + (b - a) * u
def pose_at(t):
    P = dict(G['P'][0][2])
    for t0, d, B in G['P'][1:]:
        if t < t0 - .1: break
        for k, v in B.items():
            if isinstance(v, str): continue
            o, f = LEAD.get(k, (.03, 1.)); u = ss(t, t0 + o, t0 + o + d * f)
            if k[:2] in ('f_', 'p_'): n = V(mix(P[k], v, u)); P[k] = tuple(n.normalized() if n.length > .05 else V(v)) if 0 < u < 1 else (v if u else P[k])
            else: P[k] = mix(P[k], v, u)
    # breath, small sway
    b = math.sin(t * 2.6); c = P['chest']; P['chest'] = (c[0] + 1.2 * b, c[1] + .8 * math.sin(t * 1.3), c[2]); h = P['head']; P['head'] = (h[0] + 1.2 * math.sin(t * 2.1 + 1), h[1] + 1.5 * math.sin(t * 1.7), h[2] + 1.5 * math.sin(t * 1.1))
    # steps while the body travels and stands
    x0, y0, _ = root(t - .04); x1, y1, a1 = root(t + .04); sp = math.hypot(x1 - x0, y1 - y0) / .08; up = ss(P['hips'][2], .66, .84); w = ss(sp, .15, .9) * up
    if w > 0:
        a = rad(a1); fw = ((x1 - x0) * math.sin(a) - (y1 - y0) * math.cos(a)) / max(math.hypot(x1 - x0, y1 - y0), 1e-6); ph = walked(t) / .62 * math.pi; L = min(.30, .16 + sp * .06)
        for q, s in (('L', 1), ('R', -1)):
            f = math.sin(ph) * s; g = max(0, math.cos(ph) * s); r = ST['a_' + q]; P['a_' + q] = mix(P['a_' + q], (r[0], r[1] - f * L * fw, r[2] + .13 * g), w); hh = P['h_' + q]; P['h_' + q] = (hh[0], hh[1] + .22 * f * w, hh[2] + .03 * abs(f) * w)
        p = P['hips']; P['hips'] = (p[0], p[1], p[2] - .035 * w * abs(math.sin(ph)) - .02 * w)
    return P
W_ = []
def walked(t):
    if not W_:
        s = 0.; p = root(0)
        for i in range(1, NF + 60): q = root(i / FPS); s += math.hypot(q[0] - p[0], q[1] - p[1]); p = q; W_.append(s)
    i = min(int(t * FPS), len(W_) - 2); u = t * FPS - i; return W_[i] * (1 - u) + W_[i + 1] * u


SEG = {'0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc', '5': 'afgcd', '6': 'afgedc', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg', '-': 'g', ' ': ''}
def clock(t):
    if t < 14.15: return '%2d' % max(10, 22 - int(t))
    if t < 17.42: return '%2d' % max(1, 10 - int((t - 14.15) / .27))
    if t < 32.78: return '  '
    return '--' if t < 34.45 else ' 1'
def grip(po, q, up=.055, fwd=.075):
    """middle of the closed hand and its thumb side, world"""
    m = G['rig'].matrix_world; k = '.' + q; h = po.C['hand' + k]; Q = po.Q['hand' + k]; f = Q @ po.f0[q]; p = Q @ po.p0[q]; return m @ (h + f * fwd + p * .03), (m.to_3x3() @ f).normalized()
def aim(o, p, d): o.location = p; o.rotation_quaternion = V(d).to_track_quat('Z', 'Y')


def go(t):
    S = bpy.context.scene; po = G['po']; rig = G['rig']; x, y, a = root(t); rig.location = (x, y, 0); rig.rotation_euler[2] = rad(a); po.put(pose_at(t)); bpy.context.view_layer.update()
    p, q, ln = cam_at(t); c = G['cam']; c.location = p; c.rotation_quaternion = q; c.data.lens = ln
    # clock
    s = clock(t); low = 27.55 <= t < 32.3 and (t * 1.9) % 1 < .74
    for ch, D in zip(s, G['digit']):
        for k, o in D.items(): o.data.materials[0] = G['on'] if k in SEG[ch] else G['off']; show(o, not 27.55 <= t < 32.3)
    for o in G['lowbat']: show(o, low)
    # battery face
    dots = 13.3 <= t < 16.35; lvl = 5 * lin(t, 18.45, 19.9) if t < 29.75 else (.2 if t < 31.55 else 5); echo = 29.75 <= t < 31.55; n = max(1, math.ceil(lvl - 1e-6)); blink = not echo or low
    G['bar'].diffuse_color = (1, .03, .02, 1) if n == 1 else (1, .55, .02, 1) if n < 4 else (.05, .80, .16, 1)
    for i, o in enumerate(G['cells']): show(o, not dots and i < n and blink)
    for i, o in enumerate(G['dots']): show(o, dots and i <= int((t - 13.3) / .28) % 4)
    # plugs and cords
    gl, fl = grip(po, 'L'); gr, fr = grip(po, 'R'); IN = SOCK + V((0, -.062, 0)); N_ = V((0, 1, 0)); FL = V((1.42, .62, .03)); u = lin
    if t < 17.38: aim(G['pb'], IN, N_)
    elif t < 17.95: aim(G['pb'], IN.lerp(gr, snap(t, 17.38, 17.55)), N_.lerp(fr, .7))
    elif t < 31.98: k = u(t, 17.95, 18.25); aim(G['pb'], V((1.10, .30, .62)).lerp(FL, k * k), V((.6, .3, -.5 + .5 * k)))
    elif t < 32.72: aim(G['pb'], FL.lerp(gl, snap(t, 31.98, 32.12)).lerp(IN, ss(t, 32.52, 32.66)), N_)
    else: aim(G['pb'], IN, N_)
    if t < 18.0: aim(G['pr'], gl, V(fl).lerp(V((0, 0, 1)), .35 if t < 16.4 else 0))
    elif t < 32.15: aim(G['pr'], gl.lerp(IN, ss(t, 18.06, 18.24)), V(fl).lerp(N_, ss(t, 18.0, 18.15)))
    else: aim(G['pr'], IN.lerp(gr, snap(t, 32.15, 32.4)), N_.lerp(fr, .8))
    tail = lambda o: o.location + o.rotation_quaternion @ V((0, 0, -.10)); m = rig.matrix_world; belt = m @ (po.C['hips'] + po.Q['hips'] @ V((.10, .13, .06)))
    e = tail(G['pr']); far = (e - belt).length; sag = max(.0, .55 - far * .35); mid = lambda k: belt.lerp(e, k) - V((0, 0, sag * 4 * k * (1 - k) + (.9 * k * (1 - k) * 4 if far > 1.2 else 0))); lay(G['cr'], [belt, mid(.25), mid(.5), mid(.75), e])
    bx = G['bomb'].matrix_world @ V((.12, .10, .10)); e = tail(G['pb']); lay(G['cb'], [bx, bx + V((.10, .10, -.02)), V((1.02, .06, .16)), V((1.10, .20, .010)), V((1.22, .46, .010)), V((1.46, .60, .012)), e.lerp(V((1.5, .62, .02)), .45) - V((0, 0, .05)), e])
    # what the others left behind, the air of the slammed door
    G['door'].rotation_euler[2] = rad(-62 - 34 * math.exp(-.55 * max(t - 4, 0)) * math.cos((t - 4) * 5.2)) if t < 12 else rad(-62)
    G['helmet'].rotation_euler = (.16 * math.exp(-.25 * t) * math.sin(t * 13), .16 * math.exp(-.25 * t) * math.cos(t * 13), 9 * t * math.exp(-.02 * t) if t < 12 else 0); G['chair'].rotation_euler[2] = -6.5 * (1 - math.exp(-.16 * t)) / .5; G['mug'].rotation_euler = (rad(90), 3.5 * t, .4); G['mug'].location = (-2.9 + .22 * min(t, 9), .28, .05)
    for i, o in enumerate(G['paper']): f = (t * .22 + i * .37) % 1; o.location = (-4.1 + (i * .53) % 1.6 + .25 * math.sin(t * 2 + i), -.75 + (i * .31) % 1.4, max(1.9 * (1 - f), .01)); o.rotation_euler = (.9 * math.sin(t * 3.1 + i) * (f < .98), .8 * math.cos(t * 2.3 + i) * (f < .98), i + t); show(o, t < 12)
    # radio
    G['rlamp'].diffuse_color = (.1, 1, .2, 1) if 20.2 < t < 21.7 and (t * 7) % 1 < .6 else (.08, .22, .08, 1); G['radio'].rotation_euler[1] = .05 * math.sin(t * 58) if 20.25 < t < 21.5 else 0
    # work starts again
    li = 0
    for i, (o, m_) in enumerate(G['lamps']): v = ss(t, 23.65 + i * .42, 23.80 + i * .42) if t > 23 else 0; li += v / 6; m_.diffuse_color = (.12 + .88 * v, .12 + .80 * v, .12 + .45 * v, 1); o.rotation_euler = (.05 * math.sin(t * 2.2 + i), .04 * math.sin(t * 1.7 + i), 0)
    for i, o in enumerate(G['boxes']): o.location[1] = -12.4 + ((i * .84 + max(t - 24.0, 0) * 1.1) % 9.2)
    G['wheel'].rotation_euler[1] = max(t - 24.2, 0) * 2.4; k = .035 + .965 * li ** 1.3; [setattr(m_, 'diffuse_color', (*(c_ * k for c_ in c), 1)) for m_, c in G['hid']]; G['world'].color = (.02, .03, .04); d = S.display; d.shading.shadow_intensity = .55 - .20 * li


def shoot(L, out, name='%04d.png', key=lambda t: round(t * FPS)):
    S = bpy.context.scene; S.render.engine = 'BLENDER_WORKBENCH'; S.render.image_settings.file_format = 'PNG'; import time
    for t in L: t0 = time.time(); go(t); S.render.filepath = os.path.join(out, name % key(t)); bpy.ops.render.render(write_still=True); print('frame', key(t), round(time.time() - t0, 2), 's', flush=True)


if __name__ == '__main__' and bpy.app.background:
    build(); shoot([int(f) / FPS for f in os.environ['FRAMES'].split(',')], os.environ['OUT'])
