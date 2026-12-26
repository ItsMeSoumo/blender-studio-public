"""Scorpion short: timing, camera choreography and render. 30 fps, one world, moves of ~0.5 s then a slow orbit."""
import bpy, math, sys, os, json
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import model as M
FPS = 30; DUR = 28.5; NF = int(DUR*FPS); RING = M.RING; SL = M.SLIDE
def ss(t, a, b): u = min(max((t-a)/(b-a), 0), 1); return u*u*u*(u*(u*6-15)+10)
def lin(t, a, b): return min(max((t-a)/(b-a), 0), 1)
def snap(t, a, b): u = lin(t, a, b); return 1-(1-u)**3                    # violent start, hard stop

# voice: hook 0 | 1968 3.95 | down here 7.95 | stronger 10.95, weak ring 13.2, narrows 14.2 | buckled 16.37, nothing holds it 17.1, rammed 19.11, inside 20.0, telescope 21.23 | 37 ms 22.6 | blink 24.64
CUTS = [3.92, 5.75]                                                        # into the old television, and out through its screen; everything else is one move
def slide(t):
    if t < 3.92: return 9.2*snap(t, 2.42, 2.64)+(SL-9.2)*ss(t, 2.56, 3.20)
    if t < 17.0: return 0
    if t < 21.98:
        loose = .34*ss(t, 17.02, 17.22)+.26*ss(t, 18.0, 18.9)+.035*math.sin(t*31)*ss(t, 17.1, 17.3)*(1-ss(t, 18.9, 19.05))      # nothing holds the tail any more
        return loose+(9.0*snap(t, 19.08, 19.29)+(SL-9.6)*ss(t, 19.24, 20.30)+.10*math.sin(t*70)*ss(t, 19.2, 19.3)*(1-ss(t, 20.1, 20.3)))
    if t < 22.50: return SL*(1-ss(t, 22.0, 22.42))                         # rewind
    if t < 24.02: return SL*lin(t, 22.56, 23.92)**.92                      # again, slowed about 37 times, while the clock runs to 0.037 s
    if t < 24.50: return SL*(1-ss(t, 24.02, 24.36))
    return SL*snap(t, 24.62, 24.66)                                        # and once at real speed: one frame
SCOPE = Vector((54, -33.6, 0)); TVP = Vector((0, 300, 60)); BAR = Vector((4.6, -8.8, 3.1))
def bar_at(t): return BAR+Vector((.10*math.sin(t*1.3), 0, 3.4*(1-lin(t, 7.85, 8.75))**2-.30*(t-8.75)*(t > 8.75)-1.6*max(t-10.75, 0)))
def frame_axes(az, el, roll):
    az, el, ro = map(math.radians, (az, el, roll)); z = Vector((math.sin(az)*math.cos(el), -math.cos(az)*math.cos(el), math.sin(el))); x = Vector((0,0,1)).cross(z).normalized(); y = z.cross(x)
    return x*math.cos(ro)+y*math.sin(ro), y*math.cos(ro)-x*math.sin(ro), z
def wide(t, az, el, lens, roll, pitch=0, fill=.94):
    """Whole ship in a portrait frame: solve the distance and target instead of guessing them."""
    q = Matrix.Rotation(math.radians(pitch), 3, 'Y'); H = [q@Vector((x, float(M.R(x))*math.cos(a), float(M.R(x))*math.sin(a))) for x in np.linspace(-37.5, 37.8, 24) for a in np.linspace(0, math.tau, 13)[:-1]]+[q@Vector((x, 0, 11)) for x in (9, 17)]
    X, Y, Z = frame_axes(az, el, roll); k = lens/18; lo, hi = 20, 200
    def shot(d):
        tg = Vector((0,0,0))
        for _ in range(12):
            P = [(k*(p-tg).dot(X)/(d-(p-tg).dot(Z))/.5625, k*(p-tg).dot(Y)/(d-(p-tg).dot(Z))) if (p-tg).dot(Z) < d-1 else (9, 9) for p in H]
            u = [p[0] for p in P]; v = [p[1] for p in P]; cu, cv = (max(u)+min(u))/2, (max(v)+min(v))/2-.06; tg = tg+X*max(min(cu, 1), -1)*.5625*d/k*.8+Y*max(min(cv, 1), -1)*d/k*.8
        return tg, max((max(u)-min(u))/2, (max(v)-min(v))/2/.62)
    for _ in range(18):
        d = (lo+hi)/2; tg, e = shot(d); lo, hi = (d, hi) if e > fill else (lo, d)
    return (t, tuple(shot(hi)[0]), az, el, hi, lens, roll)
def sc_(x, z): return (SCOPE.x+x, SCOPE.y, SCOPE.z+z)
#  time, target, azimuth (0 = side, 90 = ahead, -90 = astern), elevation, distance, lens, roll
CAM = [
 # hook: the sea squeezes the waist, then the tail shoots inside
 wide(0.00, -50, 12, 30, -20, 0, .92), (2.34, (RING,0,.1), -40, 11, 20, 30, -12), (2.78, (-10.0,0,.2), -26, 11, 22.5, 30, 2), (3.40, (-6.5,0,.2), -8, 12, 24, 30, 6), (3.92, (-4.5,0,.2), 6, 14, 26, 30, 8),
 # 1968 on the television, then in through the screen
 (3.92, tuple(TVP+Vector((.06,0,.03))), -17, 6, 1.72, 34, 4), (5.16, tuple(TVP+Vector((.03,0,.012))), -7, 3, 1.38, 34, 2), (5.75, tuple(TVP), 0, 0, .372*34/36, 34, 0),
 # the ship sinks
 (5.75, (14.6,-1,8.7), 5, 2, 18.5, 32, 0), (6.35, (14.4,-1,8.2), 16, 5, 19.5, 32, 0), wide(7.10, 58, 19, 32, 11, 5), wide(7.88, 63, 22, 32, 12, 1),
 # a steel barrel at the same depth
 (8.46, tuple(bar_at(8.9)), 30, 5, 2.75, 34, -7), (9.42, tuple(bar_at(9.42)), 16, 3, 2.15, 34, -3), (10.72, tuple(bar_at(10.72)), -12, 8, 2.35, 34, 5),
 (11.38, (13,0,2.2), 60, -9, 27, 27, 9), (12.44, (7,0,1.8), 42, -5, 30, 27, 5),
 # the weak ring, the narrowing tail
 (13.02, (RING,0,0), -44, 13, 16.0, 30, -15), (13.98, (RING,0,0), -31, 10, 14.5, 30, -13), (14.62, (-21,0,-2.6), 30, 13, 40, 32, 8), (15.74, (-21,0,-2.4), 52, 19, 36, 32, 12),
 (16.26, (RING,-2.6,2.2), 26, 12, 7.5, 32, 6), (16.92, (RING,-2.6,2.2), 13, 8, 7.0, 32, 4),
 # nothing holds it: round the torn ring, in through the open side, and there it comes
 (17.42, (-19.5,0,-.4), 19, 8, 41, 30, 11), (18.08, (-16.6,0,0), 41, 9, 27, 30, 6),
 (18.60, (-13.2,-.2,.1), 85, 1.5, 11.2, 20, 3), (19.07, (-13.0,-.2,.1), 85, 1.5, 10.2, 20, -1),
 (19.31, (-6.0,-.2,.1), 85, 2, 7.6, 20, 4), (19.62, (-3.2,-.2,.1), 82, 3, 6.0, 20, -3), (19.98, (-3.6,-.2,.2), 28, 9, 11.0, 24, 5), (20.42, (.4,0,.3), 8, 14, 19, 30, 13),
 # one whip over to the telescope, the crushed ship still behind it
 (20.98, sc_(-2.2,4.2), 50, 14, 30, 32, 13), (21.22, sc_(-1.8,4.1), 52, 15, 28.5, 32, 13), (21.66, sc_(1.6,3.3), 57, 18, 19.5, 32, 9), (21.98, sc_(1.6,3.2), 59, 19, 18.5, 32, 10),
 # rewind, and again in slow motion, from above: the tail drives up the frame
 (22.50, (RING+4.0,-.6,0), -14, 48, 25, 26, -66), (23.20, (RING+7.4,-.6,0), -5, 53, 24, 26, -74), (24.02, (RING+10.4,-.6,0), 5, 56, 22.5, 26, -81),
 # through your eyes: the blink loses
 (24.40, (-12.2,0,.4), -22, 10, 23.0, 30, -17), (24.96, (-12.0,0,.4), -26, 12, 21.5, 30, -18), wide(26.30, -50, 12, 30, -20, 0, .95), wide(28.50, -50, 12, 30, -20, 0, .92)]
CAM_FILM = [(3.90, (14.8,-1,21.6), -7, -3, 20.5, 32, 0), (4.88, (14.8,-1,20.6), -3, -2, 20.0, 32, 0), next(k for k in CAM if k[0] == 5.75 and k[4] > 5)]      # what the television shows: the same sea, running into the live shot
FILM = False
def cam_at(t):
    K_ = CAM_FILM if FILM and 3.9 <= t < 5.75 else CAM; seg = 0
    for i in range(len(K_)-1):
        if K_[i][0] <= t+1e-6 and K_[i+1][0] > K_[i][0]: seg = i
    a, b = K_[seg], K_[seg+1]; u = lin(t, a[0], b[0])
    whip = b[0]-a[0] < .72; e = ss(u, 0, 1) if whip else .55*u+.45*ss(u, 0, 1)
    f = lambda i: a[i]+(b[i]-a[i])*e
    tg = Vector(a[1]).lerp(Vector(b[1]), e); d = math.exp(math.log(a[4])+(math.log(b[4])-math.log(a[4]))*e)
    hop = 0
    if b[0] == 5.75: e = u**2.4; tg = Vector(a[1]).lerp(Vector(b[1]), e**.6); d = math.exp(math.log(a[4])+(math.log(b[4])-math.log(a[4]))*e)      # dives into the screen, faster and faster
    az, el = math.radians(f(2)), math.radians(f(3)+hop); return tg, Vector((math.sin(az)*math.cos(el), -math.cos(az)*math.cos(el), math.sin(el))), d, f(5), math.radians(f(6))

def bake(owner, path, vals, idx=0, const=False, idb=None):
    idb = idb or owner; ad = idb.animation_data_create()
    if not ad.action: ad.action = bpy.data.actions.new(idb.name)
    fc = ad.action.fcurve_ensure_for_datablock(idb, path, index=idx); n = len(vals); fc.keyframe_points.add(n-len(fc.keyframe_points))
    c = np.empty(2*n, np.float32); c[::2] = np.arange(n)+1; c[1::2] = vals; fc.keyframe_points.foreach_set('co', c)
    last = {math.ceil(c*FPS-1e-6)-1 for c in CUTS}                            # hold the last key of a shot, so motion blur never smears over a cut
    fc.keyframe_points.foreach_set('interpolation', [0 if const or i in last else 1 for i in range(n)]); fc.update()
def series(fn): return [fn(i/FPS) for i in range(NF)]

def build(w=1080, h=1920, spp=32, blur=False):
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for db in (bpy.data.meshes, bpy.data.materials, bpy.data.actions, bpy.data.lights, bpy.data.cameras, bpy.data.worlds, bpy.data.node_groups, bpy.data.curves):
        for x in list(db): db.remove(x)
    M._M.clear(); sc = bpy.context.scene; sc.frame_start, sc.frame_end = 1, NF; sc.render.fps = FPS
    L = M.build_world(); G = M.build_sub(); snow = M.build_snow(); fish = M.build_fish(); font = bpy.data.fonts.load(os.path.join(HERE, 'Montserrat-ExtraBold.ttf'), check_existing=True)
    # --- hull state
    bake(G['tail'], 'location', series(slide)); d = np.array(series(slide)); s = np.clip(d/1.3, 0, 1); inside = lambda a, b: (lambda t: a <= t < b); hide = lambda o, *w: bake(o, 'hide_render', series(lambda t: not any(a <= t < b for a, b in w)), const=True)
    bake(G['tail'], 'rotation_euler', series(lambda t: math.radians(2.3)*math.sin(t*9)*ss(t, 17.05, 17.4)*(1-ss(t, 18.9, 19.05))), 1); bake(G['tail'], 'rotation_euler', series(lambda t: math.radians(2.0)*math.sin(t*6.3+1)*ss(t, 17.05, 17.4)*(1-ss(t, 18.9, 19.05))), 2)
    def dent(t):
        if t < 3.92: return .18+.30*ss(t, .28, .55)+.52*ss(t, 1.48, 1.72)+.05*math.sin(t*37)*(1-ss(t, 2.2, 2.4))
        if 16 < t < 21: return ss(t, 16.32, 16.48)*(.80+.10*math.exp(-9*max(t-16.48, 0))*math.cos((t-16.48)*38)+.20*ss(t, 16.7, 17.0))
        return .45*ss(t, 24.42, 24.60) if t > 24.40 else 0
    for k, v in (('k_burst', s), ('k_crush', s), ('k_dent', np.array(series(dent))*(1-s))):
        for kb in G[k]: bake(kb, f'key_blocks["{kb.name}"].value', list(v), idb=kb.id_data)
    bake(G['react'], 'scale', list(np.clip((3.9-(RING+d+2.2))/6.4, .16, 1))); bake(G['react'], 'rotation_euler', list(.16*np.clip((d-9.5)/5, 0, 1)), 1)
    cr = np.clip((-2.5-(RING+d))/10.9, .08, 1); bake(G['crush'], 'scale', list(cr)); [bake(G['crush'], 'scale', list(1-.30*(1-cr)), i) for i in (1, 2)]; bake(G['crush'], 'location', list(np.maximum(-2.5, RING+d+1.3)))      # flattened, then carried along in front
    bake(G['prop'], 'rotation_euler', series(lambda t: -t*2.4))
    pit = series(lambda t: math.radians(13)*(1-ss(t, 6.7, 7.8)) if 3.9 < t < 24 else math.radians(15)*ss(t, 25.2, 28.4)); bake(G['sub'], 'rotation_euler', pit, 1); fall = lambda t: 5.2*max(t-25.35, 0)**2; bake(G['sub'], 'location', series(lambda t: .12*math.sin(t*1.3)-fall(t)), 2)
    # --- cutaway: the near side fades to glass, then is gone
    OPEN = ((2.42, 3.92), (18.16, 20.62), (22.24, 24.18)); glassy = lambda t: max([ss(t, a-.16, a)*(t < b) for a, b in OPEN if t < 23]+[1. if 22.24 <= t < 24.18 else 0])
    ng = series(glassy); bake(G['near'], '["glass"]', ng); bake(G['near'], 'hide_render', series(lambda t: any(a <= t < b for a, b in OPEN)), const=True); bake(G['edge'], 'hide_render', [v < .5 for v in ng], const=True)
    bake(G['wreck'], 'scale', list(np.clip(s*1.05, .001, 1))); [bake(G['wreck'], 'scale', list(np.clip(.55+.45*s, .001, 1)), i) for i in (1, 2)]
    for o in G['wreck'].children: bake(o, 'hide_render', list(d <= .8), const=True)
    for k in ('near', 'far', 'aft'): bake(G[k], '["torn"]', list(s))
    lit = lambda t: .7*glassy(t); bake(G['strips'], '["glow"]', series(lambda t: 1.5*lit(t)))
    for l in G['lamps']: bake(l, 'energy', series(lambda t: 520*.45*glassy(t)))
    for o in [G['level'][0], G['boil'][0], G['scum'][0]]+[q[0] for q in G['jets']]: o.hide_render = True                             # no flooding in this story any more
    # --- the camera inside the machinery room: the near wall closes behind it, a red lamp, cold light through the torn ring
    def within(t): tg, dr, ds, _, _ = cam_at(t); p = tg+dr*ds; return 18 < t < 20.4 and math.hypot(p.y, p.z) < float(M.R(p.x))*.93
    IN = series(within); print('inside the hull: %.2f to %.2f s' % (IN.index(True)/FPS, (NF-1-IN[::-1].index(True))/FPS)); bake(G['nearwall'], 'hide_render', [not v for v in IN], const=True)
    for o in [*G['react'].children, *G['crush'].children]: hide(o, (0, 18.16), (20.02, 99))
    for o in (G['roomin'], G['roomlamps']): hide(o, (18.16, 20.02))
    hide(G['roomnear'], (18.46, 19.66))
    F_ = np.maximum(RING+d+1.0, -13.3); sq = np.clip((3.6-F_)/16.9, .05, 1); bake(G['squash'], 'scale', list(sq)); blink_ = lambda t: ss(t, 18.0, 18.2)*(1. if t < 19.08 else (1.5 if int(t*30) % 3 else .3)*(1-.8*ss(t, 19.35, 19.8)))      # the lamps flicker and die as the room folds up
    bake(G['roomlamps'], '["glow"]', series(lambda t: .9*blink_(t) if 18 < t < 20.4 else 0))
    for k, (l, q) in enumerate(G['alarm']):
        if k < 4: bake(l, 'energy', series(lambda t: 190*blink_(t) if 18 < t < 20.4 else 0))
        elif k < 8: bake(l, 'energy', series(lambda t: (260*ss(t, 18.0, 18.3)+190*ss(t, 19.06, 19.14))*(1-ss(t, 19.72, 19.95)) if 18 < t < 20 else 0)); bake(q, 'location', list(np.clip(F_+.4, -12.75, 2.6)))      # cold light keeps pouring in round the tail as it comes
        elif k == 8: bake(l, 'energy', series(lambda t: (420+500*ss(t, 19.08, 19.2))*(.7+.3*math.sin(t*19))*ss(t, 18.0, 18.3)*(1-ss(t, 19.9, 20.1)) if 18 < t < 20.4 else 0)); bake(q, 'location', [min(f+5.0, 3.) for f in F_])
        else: bake(l, 'energy', series(lambda t: 1050*ss(t, 19.06, 19.16)*(1-ss(t, 19.9, 20.1)) if 18 < t < 20.4 else 0)); bake(q, 'location', [min((cam_at(i/FPS)[0]+cam_at(i/FPS)[1]*cam_at(i/FPS)[2]).x-.6, 3.2) if 18 < i/FPS < 20.4 else 0 for i in range(NF)])
    bake(G['k_spark'], 'key_blocks["out"].value', series(lambda t: snap(t, 19.08, 19.62)), idb=G['k_spark'].id_data); bake(G['sparks'], '["glow"]', series(lambda t: 6*(1-ss(t, 19.35, 19.72)) if 19.08 <= t < 19.72 else 0)); hide(G['sparks'], (19.10, 19.72)); bake(G['spark0'], 'location', [min(f+.6, 2.) for f in F_])
    for i in (1, 2): bake(G['wreck'], 'scale', series(lambda t: (.55+.45*min(slide(t)/1.3, 1))*(.62+.38*ss(t, 19.72, 20.0) if 18 < t < 21 else 1)), i)      # from inside, the tail's own bulkhead shows behind the heap
    # --- weak ring, pressure arrows, burst
    def hot(t, a, b): h = ss(t, 16.12, 16.32); return ss(t, 12.72, 12.90)*((a+b*math.cos((t-13.25)*7))*(1-h)+1.15*h)      # throbs, then burns steadily from the word 'buckled' until it tears
    hook = lambda t: (.45+.35*ss(t, 1.4, 1.7)+.10*math.cos(t*9))*(1-ss(t, 2.40, 2.44))
    peek = series(lambda t: ss(t, 14.12, 14.42)*(1-ss(t, 15.74, 15.98)))
    for k in ('near', 'far', 'aft'): bake(G[k], '["peek"]', peek)
    bake(G['frames'], 'hide_render', [v < .01 for v in peek], const=True); bake(G['frames'], '["glow"]', [.80*v for v in peek])
    bake(G['ring'], '["glow"]', series(lambda t: hook(t) if t < 3 else hot(t, .65, .35)*(1-ss(t, 17.0, 17.08)) if 12.7 < t < 17.1 else .8*ss(t, 24.30, 24.40)*(1-ss(t, 24.62, 24.65)) if t > 24.2 else 0))
    for k in ('near', 'far', 'aft'): bake(G[k], '["heat"]', series(lambda t: 1.1*hook(t) if t < 3 else 1.15*hot(t, .62, .38)*(1-.55*ss(t, 17.0, 17.2))*(1-ss(t, 19.1, 19.6)) if 12.7 < t < 19.6 else ss(t, 24.30, 24.40)*(1-ss(t, 24.62, 24.65)) if t > 24.2 else 0))
    bake(G['arrow_mesh'], '["glow"]', series(lambda t: .8*(ss(t, .10, .42)*(1-ss(t, 2.30, 2.42)) if t < 3 else ss(t, 14.55, 14.85)*(1-ss(t, 15.62, 15.86))))); pr = series(lambda t: 1.22-.20*((t*1.6) % 1)**.6)
    for i in (1, 2): bake(G['arrows'], 'scale', pr, i)
    bake(G['push_mesh'], '["glow"]', series(lambda t: 0)); bake(G['push'], 'location', series(lambda t: -1.5*(1-((t*1.7) % 1)**.6)*(1-ss(t, 18.9, 19.08))))
    def boom(t):
        if t < 3.92: return .03+.09*ss(t, 1.5, 2.3)+.86*snap(t, 2.42, 4.1)
        if t < 17.0: return 0
        if t < 22.50: return (.10*ss(t, 17.02, 17.5)+.05*ss(t, 17.5, 18.9)+.80*snap(t, 19.08, 20.7))*(1-ss(t, 22.0, 22.42))
        if t < 24.50: return .62*lin(t, 22.56, 24.7)**.8*(1-ss(t, 24.02, 24.36))
        return snap(t, 24.62, 26.1)
    b = series(boom)
    bake(G['wake'][1], 'key_blocks["out"].value', list(np.clip(d/SL, 0, 1)), idb=G['wake'][1].id_data); bake(G['wake'][0], 'hide_render', list(d < .8), const=True)
    for o, k in (G['bub'], G['shard'], G['foam'], G['mist']): bake(k, 'key_blocks["out"].value', b, idb=k.id_data); bake(o, 'hide_render', [v <= 0 or (o == G['mist'][0] and (i_/FPS < 2.44 or 17 < i_/FPS < 19.1)) for i_, v in enumerate(b)], const=True)
    for k, up in (('bub', 1.10), ('foam', .97), ('mist', .93), ('shard', .45)): bake(G[k][0], 'location', series(lambda t: up*fall(t)), 2)
    def puff(src, sc_k, loc, rot, a, z, t0, t1, amp):                        # the same burst, small, somewhere else, on its own clock
        o = bpy.data.objects.new('Puff', G[src][0].data.copy()); sc.collection.objects.link(o); o.scale = (sc_k,)*3; o.rotation_euler = rot; o.location = Vector(loc)-Euler(rot).to_matrix()@Vector((RING*sc_k, 0, 0)); hide(o, (a, z)); ky = o.data.shape_keys; kb = ky.key_blocks['out']; bake(kb, 'key_blocks["out"].value', series(lambda t: amp*snap(t, t0, t1)), idb=ky); return o
    # --- depth ruler
    rl = M.empty('RULER'); dep = lambda t: 1540*(.22*lin(t, 5.75, 7.3)+.78*ss(t, 5.85, 7.22)); wh = M.mat('label', kind='glow'); S = M.Soup(); K = .062
    S.box((0,0,-800*K), (.30,.30,1600*K), (.75,.9,1))
    for f in range(0, 1601, 50): S.box((.6 if f % 250 else 1.2, 0, -f*K), (1.2 if f % 250 else 2.4, .26, .26), (.75,.9,1))
    o = S.obj('Ruler', wh, rl, smooth=False, glow=.35); objs = [o]
    def label(txt, loc, size, par, col=(.85,.95,1), g=.2):
        c = bpy.data.curves.new(txt, 'FONT'); c.body = txt; c.font = font; c.size = size; c.extrude = size*.05; c.align_y = 'CENTER'; q = bpy.data.objects.new('t', c); sc.collection.objects.link(q)
        me = bpy.data.meshes.new_from_object(q.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(q)
        o = M.mesh('L'+txt, [v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons], col, wh, par, smooth=False, glow=g); o.location = loc; return o
    for f in (500, 1000, 1500): objs.append(label(f'{f:,} ft', (2.6, 0, -f*K), 5.6 if f < 1500 else 6.4, rl, g=.75 if f < 1500 else .9))
    RP = []
    for i in range(NF):
        t = i/FPS; tg, dr, ds, _, _ = cam_at(t); hz = Vector((dr.x, dr.y, 0)).normalized(); rt = Vector((-hz.y, hz.x, 0)); k = ds/70*.85; mv = ss(t, 6.35, 7.10); q = tg+rt*(.05-.40*mv)*ds-hz*.22*ds; RP.append((q.x, q.y, tg.z+dep(t)*K*k+(.02-.25*mv)*ds, k, math.atan2(rt.y, rt.x)))
    for i in range(3): bake(rl, 'location', [v[i] for v in RP], i); bake(rl, 'scale', [v[3] for v in RP], i)
    bake(rl, 'rotation_euler', [v[4] for v in RP], 2)
    for o in objs: bake(o, 'hide_render', series(lambda t: not 5.75 <= t < (6.95 if o in objs[1:3] else 8.05)), const=True)      # at the end only the depth being spoken stays
    for o in objs[1:]: o.rotation_euler = (math.radians(90), 0, 0)
    sc['deep'] = 0.; sc['tm'] = 0.; bake(sc, '["tm"]', series(lambda t: t*.55)); bake(sc, '["deep"]', series(lambda t: .22 if t < 3.92 else .06+.46*ss(t, 5.9, 7.5)-.12*ss(t, 7.95, 8.4)+.12*ss(t, 10.8, 11.3)+.26*ss(t, 18.9, 19.2)-.56*ss(t, 20.45, 20.95)-.08*ss(t, 22.0, 22.4)+.08*ss(t, 24.7, 25.6)+.30*ss(t, 25.6, 27.8)))
    bake(snow, 'location', series(lambda t: (dep(t)*.02-30 if t > 3.9 else 0)+.35*t), 2)
    bad = set(); fz = lambda t: -12+16*(t-5.75)+2*ss(t, 5.8, 6.9); RZ = Matrix.Rotation(math.radians(200), 3, 'Z')
    for i in range(173, 212, 2):
        t = i/FPS; tg, dr, ds, ln, ro = cam_at(t); X_, Y_, Z_ = frame_axes(math.degrees(math.atan2(dr.x, -dr.y)), math.degrees(math.asin(dr.z)), math.degrees(ro)); ps = tg+dr*ds; pj = lambda p: (ln/18*(p-ps).dot(X_)/-(p-ps).dot(Z_), ln/18*(p-ps).dot(Y_)/-(p-ps).dot(Z_)); q = RP[i]; k = q[3]
        for f in (500, 1000):
            for a_ in (0, 6, 12, 18):
                u0, v0 = pj(Vector((q[0], q[1], q[2]-f*K*k))+Vector((math.cos(q[4]), math.sin(q[4]), 0))*a_*k)
                for j, c in enumerate(M.FISH):
                    u1, v1 = pj(RZ@c+Vector((38-3.0*t, 16, fz(t))))
                    if abs(u1-u0) < .10 and abs(v1-v0) < .065: bad.add(j)
    n_ = len(M.FISH); bpy.data.objects.remove(fish); fish = M.build_fish(skip=bad); print('fish left out near the labels: %d of %d' % (len(bad), n_))
    fish.rotation_euler = (0, 0, math.radians(200)); bake(fish, 'location', series(lambda t: 38-3.0*t), 0); bake(fish, 'location', [16]*NF, 1); bake(fish, 'location', series(fz), 2); hide(fish, (3.9, 7.9))
    # --- the television of 1968
    T, scr, TL = M.build_tv(); T.location = TVP; bake(scr, '["fr"]', series(lambda t: min(max(int((t-3.92)*15+1e-6), 0), 27)), const=True); bake(scr, '["glow"]', series(lambda t: (.93+.07*math.sin(t*83)*math.sin(t*31))*(.25+.75*ss(t, 3.92, 4.02)))); bake(scr, '["gloss"]', series(lambda t: 1-ss(t, 5.35, 5.70)))
    for o in [*T.children]: hide(o, (3.92, 5.75)) if not FILM else setattr(o, 'hide_render', True)
    # --- the barrel: drops in beside the ship, creaks, then folds like a can
    B, drum, k1, k2 = M.build_barrel(); hide(drum, (7.80, 12.5)); q = [bar_at(i/FPS) for i in range(NF)]; [bake(B, 'location', [v[i] for v in q], i) for i in range(3)]
    bake(B, 'rotation_euler', series(lambda t: math.radians(-16+9*math.sin(t*1.1)+16*snap(t, 9.44, 9.9))), 1); bake(B, 'rotation_euler', series(lambda t: math.radians(8*math.cos(t*.9))), 0); bake(B, 'rotation_euler', series(lambda t: .55*t+.9*snap(t, 9.44, 10.3)), 2)
    squeeze = lambda t: snap(t, 9.44, 9.56)*.86+.14*ss(t, 9.60, 9.95); bake(k1, 'key_blocks["press"].value', series(lambda t: (.45*ss(t, 8.95, 9.02)+.55*ss(t, 9.18, 9.25))*(1-squeeze(t))), idb=k1.id_data); bake(k2, 'key_blocks["crushed"].value', series(squeeze), idb=k2.id_data); bake(drum, '["torn"]', series(squeeze))
    bq = bar_at(9.6)
    for o, k in M.build_barrel_bubbles(): o.location = bq; hide(o, (9.45, 10.95)); bake(k, 'key_blocks["out"].value', series(lambda t: .55*snap(t, 9.44, 9.80)+.45*lin(t, 9.5, 10.9)), idb=k.id_data)
    # --- telescope
    root, d1, d2 = M.build_telescope(); root.location = SCOPE; q = series(lambda t: snap(t, 21.24, 21.60)); bake(d1, 'location', [7.0*v for v in q]); bake(d2, 'location', [7.0*v for v in q])
    for o in bpy.data.objects:
        if o.name.startswith(('Barrel', 'Grip', 'Rings', 'Draw1', 'Draw2', 'Lens')): hide(o, (20.44, 22.36))
    [puff(src, .40, SCOPE+Vector((-1.6, 0, 0)), (0, 0, 0), 21.36, 22.2, 21.30, 22.3, .8) for src in ('bub', 'foam')]      # air squeezed out of the joints as it snaps shut
    # --- "37 ms" hanging in the frozen water
    glyph = {}
    for ch in '0123456789.s':
        g_ = label(ch, (0, 0, 0), 2.6, None); xs = [v.co.x for v in g_.data.vertices]; glyph[ch] = ([tuple(v.co) for v in g_.data.vertices], [tuple(p.vertices) for p in g_.data.polygons], (min(xs)+max(xs))/2, max(xs)-min(xs)); bpy.data.objects.remove(g_)
    cell = max(glyph[c_][3] for c_ in '0123456789')+.10; lb = M.empty('CLOCK'); ms = lambda t: min(int(37*lin(t, 22.56, 23.92)+1e-6), 37); clock = []
    for k in range(38):                                                      # fixed cells, so the digits do not jitter
        V, F, x = [], [], 0
        for ch in f'{k/1000:.3f}s':
            v_, f_, mid, wd = glyph[ch]; w_ = .80 if ch == '.' else cell; x += .55 if ch == 's' else 0; n_ = len(V); V += [(q[0]-mid+x+w_/2, q[1], q[2]) for q in v_]; F += [tuple(i_+n_ for i_ in q) for q in f_]; x += w_
        o = M.mesh(f'Clock{k}', [(q[0]-x/2, q[1], q[2]) for q in V], F, (1, 1, 1) if k < 37 else (1., .93, .90), wh, lb, smooth=False, glow=1.12); o.rotation_euler = (math.radians(90), 0, 0); bake(o, 'hide_render', series(lambda t: not (22.46 < t < 24.10 and ms(t) == k)), const=True); clock.append(o)
    lb.rotation_mode = 'QUATERNION'; LQ = []; prev = None
    for k in range(NF):
        tg, dr, ds, ln, ro = cam_at(k/FPS); X_, Y_, Z_ = frame_axes(math.degrees(math.atan2(dr.x, -dr.y)), math.degrees(math.asin(dr.z)), math.degrees(ro)); hh = 18/ln*(ds-7)
        q = (Matrix((X_, Y_, Z_)).transposed()@Matrix.Rotation(math.radians(-90), 3, 'X')).to_quaternion()
        if prev and prev.dot(q) < 0: q.negate()
        prev = q; LQ.append((*(tg+Z_*7+Y_*.60*hh), *q))
    for j in range(3): bake(lb, 'location', [v[j] for v in LQ], j)
    for j in range(4): bake(lb, 'rotation_quaternion', [v[3+j] for v in LQ], j)
    for o in (G['ring'], G['arrow_mesh'], G['push_mesh'], G['strips']):
        fc = next(c for c in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if 'glow' in c.data_path); v = np.empty(2*NF, np.float32); fc.keyframe_points.foreach_get('co', v); bake(o, 'hide_render', list(v[1::2] <= .002), const=True)
    # --- camera
    cd = bpy.data.cameras.new('Cam'); cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 36; cd.clip_start = .008; cd.clip_end = 900; cd.dof.use_dof = True; cam = bpy.data.objects.new('Cam', cd); sc.collection.objects.link(cam); sc.camera = cam; cam.rotation_mode = 'QUATERNION'
    X = []; last = None
    for i in range(NF):
        t = i/FPS; tg, dr, ds, ln, ro = cam_at(t); shake = sum(k_*math.exp(-7*(t-h)) for h, k_ in ((2.46, .028), (2.62, .022), (9.46, .016), (16.36, .012), (17.04, .010), (19.10, .034), (19.30, .026), (19.70, .014), (21.58, .020), (24.66, .028)) if t >= h)
        tg = tg+Vector((math.sin(t*61), math.sin(t*47+1), math.sin(t*53+2)))*ds*shake; pos = tg+dr*ds; z = dr; x = Vector((0,0,1)).cross(z).normalized(); y = z.cross(x)
        qn = (Matrix((x, y, z)).transposed()).to_quaternion()@Quaternion((0, 0, 1), ro+shake*.4*math.sin(t*70))
        if last and last.dot(qn) < 0: qn.negate()
        last = qn; X.append((*pos, *qn, ln, ds, ln/1000/(.0075*ds if t < 3.92 or 5.75 <= t < 24.3 else .003 if t > 6 else .010*ds*(1-.8*ss(t, 5.2, 5.7)))))
    X = np.array(X)
    for i in range(3): bake(cam, 'location', X[:, i], i)
    for i in range(4): bake(cam, 'rotation_quaternion', X[:, 3+i], i)
    bake(cd, 'lens', X[:, 7]); bake(cd, 'dof.focus_distance', X[:, 8]); bake(cd, 'dof.aperture_fstop', X[:, 9])
    # --- eyelids
    lm = bpy.data.materials.new('lid'); lm.use_nodes = True; N = M.NT(lm.node_tree); N.n('ShaderNodeOutputMaterial', _0=N.n('ShaderNodeEmission', _0=(.010,.004,.003), _1=1.))
    lids = lambda t: 1.06*(ss(t, 24.68, 24.76)-ss(t, 24.80, 24.94)) if t > 24.3 else 0      # 0.1 s to shut: the hull is already gone
    for sg in (1, -1):
        n = 40; V = []
        for i in range(n+1): x = -.05+.1*i/n; V += [(x, sg*.012*(1-(x/.022)**2), 0), (x, sg*.16, 0)]
        o = M.mesh('Lid', V, [(2*i, 2*i+2, 2*i+3, 2*i+1) for i in range(n)], (0,0,0), lm, cam, smooth=False); o.location = (0, 0, -.06)
        bake(o, 'location', series(lambda t: sg*(.038-.0505*lids(t))), 1); bake(o, 'hide_render', series(lambda t: t < 24.4), const=True); o.visible_shadow = False
    # --- render
    r = sc.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100; c = sc.cycles; c.device = 'CPU'; c.samples = spp; c.use_adaptive_sampling = spp > 16; c.adaptive_threshold = .04
    c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.max_bounces = 4; c.diffuse_bounces = 1; c.use_light_tree = False; sc.world.cycles.sampling_method = 'NONE'; c.glossy_bounces = 2; c.transmission_bounces = 2; c.transparent_max_bounces = 28; c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 4
    r.use_persistent_data = True; r.use_motion_blur = blur; r.motion_blur_shutter = .5; r.motion_blur_position = 'START'; r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - High Contrast'; sc.view_settings.exposure = .15
    g = bpy.data.node_groups.new('Post', 'CompositorNodeTree'); g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor'); a = g.nodes.new('CompositorNodeRLayers'); gl = g.nodes.new('CompositorNodeGlare'); z = g.nodes.new('NodeGroupOutput')
    def put(k, v):
        if k in gl.inputs: gl.inputs[k].default_value = v
    put('Type', 'Bloom'); put('Quality', 'High'); put('Threshold', 1.0); put('Smoothness', .4); put('Strength', .55); put('Size', .45); put('Saturation', 1.); put('Clamp', True); put('Maximum', 4.)
    g.links.new(a.outputs['Image'], gl.inputs['Image']); g.links.new(gl.outputs['Image'], z.inputs[0]); sc.compositing_node_group = g; r.use_compositing = True
    return G

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; out, frames, w, h, spp = a[0], a[1], int(a[2]), int(a[3]), int(a[4]); import time
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    t0 = time.time(); build(w, h, spp, blur=len(a) > 5 and a[5] == 'blur'); print('build %.1fs' % (time.time()-t0), flush=True); os.makedirs(out, exist_ok=True)
    fr = range(*[int(v) for v in frames.split(':')]) if ':' in frames else [int(v) for v in frames.split(',')]
    for f in fr:
        t0 = time.time(); bpy.context.scene.frame_set(f); bpy.context.scene.render.filepath = os.path.join(os.path.abspath(out), f'f{f:04d}.png'); bpy.ops.render.render(write_still=True); print(f'FRAME {f} {time.time()-t0:.1f}s', flush=True)
