"""Scorpion short: timing, camera choreography and render. 30 fps, one world, moves of ~0.5 s then a slow orbit."""
import bpy, math, sys, os, json
import numpy as np
from mathutils import Vector, Matrix, Quaternion
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import model as M
FPS = 30; DUR = 23.3; NF = int(DUR*FPS); RING = M.RING; SL = M.SLIDE
def ss(t, a, b): u = min(max((t-a)/(b-a), 0), 1); return u*u*u*(u*(u*6-15)+10)
def lin(t, a, b): return min(max((t-a)/(b-a), 0), 1)
def snap(t, a, b): u = lin(t, a, b); return 1-(1-u)**3                    # violent start, hard stop

CUTS = [2.76, 18.2, 19.40, 21.46]                                          # only four hard cuts
def slide(t):
    if t < 2.76: return 1.1+1.5*lin(t, 0, .84)+8.6*snap(t, .84, 1.02)+(SL-11.2)*ss(t, .98, 1.75)
    if t < 15.55: return 0
    if t < 18.2: return 8.4*snap(t, 16.40, 16.60)+(SL-8.4)*ss(t, 16.54, 17.62)+.10*math.sin(t*70)*ss(t, 16.5, 16.6)*(1-ss(t, 17.4, 17.6))      # breaks loose, then grinds forward
    if t < 19.40: return SL*snap(t, 18.70, 19.06)                          # the ship repeats the telescope's move behind it
    if t < 21.46: return SL*lin(t, 19.50, 21.05)**.92                        # the whole collapse again, slowed about 42 times, while the clock runs to 0.037 s
    return SL*snap(t, 22.02, 22.06)                                          # and once at real speed: one frame
SCOPE = Vector((54, -33.6, 0))
STAMP = Vector((-7.2, 0, float(M.R(-7.2))))
top = (STAMP.x, 0, STAMP.z)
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
 wide(0.00, -56, 15, 30, -20, 0, .90), (0.80, (-17.5,-.5,.6), -44, 13, 29, 30, -18),
 (1.15, (-10,0,.5), -4, 9, 24, 30, 4), wide(1.75, 58, 13, 32, 12), wide(2.76, 69, 17, 32, 16),
 # 1968, sinks
 wide(2.76, 74, -12, 28, 8, 13, 1.04), wide(3.70, 61, -6, 28, 6, 12, 1.0), (4.55, (14.6,-1,7.6), 28, 3, 19, 32, 0), (5.30, (14.2,-1,7.2), 10, 7, 21, 32, 0),
 wide(5.85, 58, 20, 32, 10, 8), wide(6.45, 65, 24, 32, 13, 1),
 # stamp -> piano lands on it -> hundreds of pianos
 (6.88, top, 20, 40, .125, 40, 0), (7.55, top, 44, 34, .105, 40, 3), (8.28, top, 58, 30, .125, 40, 4),
 (8.62, (top[0],0,top[2]+1.0), 62, 5, 4.6, 34, 0), (9.32, (top[0],0,top[2]+.85), 78, 9, 3.9, 34, 0),
 (9.86, (-1,-.4,3.2), 66, 31, 31, 32, 13), (10.06, (-1,-.4,3.2), 63, 29, 30, 32, 12),
 # "slowly fill with water"
 (10.58, (11.5,0,1.9), 40, 10, 24, 30, 13), (11.98, (12.3,0,1.0), 14, 5, 18.5, 30, 9),
 # the weak ring
 (12.58, (RING,0,0), -44, 13, 15.5, 30, -15), (13.10, (RING,0,0), -30, 10, 14.5, 30, -13), (13.80, (-21,0,-2.6), 30, 13, 40, 32, 8), (14.95, (-21,0,-2.4), 54, 19, 36, 32, 12),
 (15.45, (RING,-2.6,2.2), 26, 12, 7.5, 32, 6), (16.10, (RING,-2.6,2.2), 12, 8, 7.0, 32, 4),
 (16.42, (-9.5,0,.3), -30, 11, 21, 30, 17), (16.70, (-5.6,0,.3), -14, 11, 20, 30, 16), (17.45, (-2.4,0,.3), 6, 14, 17.5, 30, 15), (18.20, (-.4,0,.3), 24, 18, 14, 30, 17),
 # closing telescope (own little set, same framing as the ship)
 (18.20, sc_(-2.2,4.2), 50, 14, 30, 32, 13), (18.68, sc_(-2.2,4.1), 53, 15, 28.5, 32, 14), (19.10, sc_(1.6,3.3), 57, 18, 19, 32, 9), (19.40, sc_(1.6,3.2), 60, 19, 17.5, 32, 11),
 # frozen moment
 (19.40, (RING+2,0,1.0), -50, 2, 18.5, 26, -16), (20.20, (RING+4.2,0,1.2), -26, 11, 19, 26, -12), (21.05, (RING+9.0,0,1.0), 10, 20, 18.5, 26, 9), (21.46, (RING+9.6,0,1.0), 22, 23, 17.5, 26, 14),
 # through your eyes: the blink loses
 (21.46, (-12.2,0,.4), -20, 10, 23.5, 30, -16), (22.00, (-12.2,0,.4), -24, 11, 22, 30, -17), (22.34, (-12.0,0,.4), -26, 12, 21.5, 30, -18), wide(23.30, -56, 15, 30, -20, 0, .95)]
def cam_at(t):
    seg = 0
    for i in range(len(CAM)-1):
        if CAM[i][0] <= t+1e-6 and CAM[i+1][0] > CAM[i][0]: seg = i
    a, b = CAM[seg], CAM[seg+1]; u = lin(t, a[0], b[0])
    whip = b[0]-a[0] < .72; e = ss(u, 0, 1) if whip else .55*u+.45*ss(u, 0, 1)
    f = lambda i: a[i]+(b[i]-a[i])*e
    tg = Vector(a[1]).lerp(Vector(b[1]), e); d = math.exp(math.log(a[4])+(math.log(b[4])-math.log(a[4]))*e)
    hop = 34*4*e*(1-e) if a[0] == 9.32 else 0                            # jump over the hull and sail on the piano pull-back
    if a[0] == 6.45: hop = 16*4*e*(1-e); tg = Vector(b[1])+(Vector(a[1])-Vector(b[1]))*(d-b[4])/(a[4]-b[4])*(1-e)      # dive onto the stamp: it stays in frame all the way down
    elif hop: tg.z = a[1][2]+(b[1][2]-a[1][2])*e**3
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
    bake(G['tail'], 'location', series(slide)); d = np.array(series(slide)); s = np.clip(d/1.3, 0, 1)
    for k, v in (('k_burst', s), ('k_crush', s), ('k_dent', np.array(series(lambda t: (ss(t, 15.58, 15.80)*(.75+.25*ss(t, 15.95, 16.3))) if 15 < t < 18.2 else 0))*(1-s))):
        for kb in G[k]: bake(kb, f'key_blocks["{kb.name}"].value', list(v), idb=kb.id_data)
    bake(G['react'], 'scale', list(np.clip((3.9-(RING+d+2.2))/6.4, .16, 1))); bake(G['react'], 'rotation_euler', list(.16*np.clip((d-9.5)/5, 0, 1)), 1)
    cr = np.clip((-2.5-(RING+d))/10.9, .08, 1); bake(G['crush'], 'scale', list(cr)); [bake(G['crush'], 'scale', list(1-.30*(1-cr)), i) for i in (1, 2)]; bake(G['crush'], 'location', list(np.maximum(-2.5, RING+d+1.3)))      # flattened, then carried along in front
    bake(G['prop'], 'rotation_euler', series(lambda t: -t*(5 if t < 15 else 2.2)))
    pit = series(lambda t: math.radians(13)*(ss(t, 2.7, 2.77)-ss(t, 5.4, 6.6)) if t > 2.76 else 0); bake(G['sub'], 'rotation_euler', pit, 1); bake(G['sub'], 'location', series(lambda t: .12*math.sin(t*1.3)*(0 if 6.4 < t < 9.2 else 1)), 2)
    # --- glass hull: water-filling thought, then the cutaway
    fillg = lambda t: ss(t, 10.15, 10.55)*(1-ss(t, 12.0, 12.12))
    cut = lambda t: ss(t, 16.15, 16.38) if 16 < t < 18.2 else (1. if t < 2.76 and False else 0.)
    for k in ('bow', 'sail'): bake(G[k], '["glass"]', series(fillg))
    ng = series(lambda t: max(fillg(t), cut(t), 1. if 19.39 < t < 21.46 else 0)); bake(G['near'], '["glass"]', ng); bake(G['near'], 'hide_render', series(lambda t: 16.38 <= t < 18.2 or 19.40 <= t < 21.46), const=True); bake(G['edge'], 'hide_render', [v < .5 for v in ng], const=True)
    bake(G['wreck'], 'scale', list(np.clip(s*1.05, .001, 1))); bake(G['wreck'], 'hide_render', [False]*NF, const=True); [bake(G['wreck'], 'scale', list(np.clip(.55+.45*s, .001, 1)), i) for i in (1, 2)]
    for o in G['wreck'].children: bake(o, 'hide_render', list(s <= .02), const=True)
    for k in ('near', 'far', 'aft'): bake(G[k], '["torn"]', list(s))
    far = [o for o in bpy.data.objects if o.name.startswith(('Num', 'Planes'))]
    for o in far: bake(o, 'hide_render', series(lambda t: fillg(t) > .05), const=True)
    W, md, sid = G['level']; bake(W, f'modifiers["Level"].properties.inputs.{sid}.value', series(lambda t: -4.6+6.9*lin(t, 10.62, 11.95))); bake(W, '["lv"]', series(lambda t: -4.6+6.9*lin(t, 10.62, 11.95))); bake(W, 'hide_render', series(lambda t: not 10.6 < t < 12.08), const=True)
    lit = lambda t: max(fillg(t), .7*cut(t), .7 if 19.40 <= t < 21.46 else 0); bake(G['strips'], '["glow"]', series(lambda t: 1.5*lit(t)))
    for l in G['lamps']: bake(l, 'energy', series(lambda t: 520*max(fillg(t), .45*cut(t), .45 if 19.40 <= t < 21.46 else 0)))
    lv = lambda t: -4.6+6.9*lin(t, 10.62, 11.95)
    for (o, k), sp in zip(G['jets'], (7.1, 6.6)): bake(k, 'key_blocks["out"].value', series(lambda t: (t*sp) % 1), idb=k.id_data); bake(o, 'hide_render', series(lambda t: not 10.36 < t < 12.06), const=True)
    o, k = G['boil']; bake(k, 'key_blocks["out"].value', series(lambda t: .55+.45*math.sin(t*41)*math.sin(t*17+1)), idb=k.id_data); bake(o, 'hide_render', series(lambda t: not 10.42 < t < 12.06), const=True)
    o, k = G['scum']; bake(o, 'location', series(lv), 2); bake(o, 'scale', series(lambda t: math.sqrt(max(4.45**2-lv(t)**2, .01))/4.45), 1); bake(k, 'key_blocks["out"].value', series(lambda t: .5+.5*math.sin(t*9)), idb=k.id_data); bake(o, 'hide_render', series(lambda t: not 10.75 < t < 12.06), const=True)
    # --- weak ring, pressure arrows, burst
    peek = series(lambda t: ss(t, 13.25, 13.55)*(1-ss(t, 14.95, 15.2)))
    for k in ('near', 'far', 'aft'): bake(G[k], '["peek"]', peek)
    bake(G['frames'], 'hide_render', [v < .01 for v in peek], const=True); bake(G['frames'], '["glow"]', [.80*v for v in peek])
    for i in (1, 2): bake(G['ring'], 'scale', series(lambda t: 1-.055*ss(t, 15.58, 15.80) if t < 17 else 1), i)
    bake(G['ring'], '["glow"]', series(lambda t: (ss(t, 12.45, 12.65)*(.65+.35*math.cos((t-12.6)*7)) if 12.4 < t < 16.4 else .8*(1-ss(t, 22.02, 22.05)) if t > 21.46 else 0)))
    for k in ('near', 'far', 'aft'): bake(G[k], '["heat"]', series(lambda t: 1.15*(ss(t, 12.45, 12.65)*(.62+.38*math.cos((t-12.6)*7)) if 12.4 < t < 16.4 else .5*(1-ss(t, 16.4, 16.8)) if 16.4 <= t < 18.2 else 1.*(1-ss(t, 22.02, 22.05)) if t > 21.46 else 0)))
    bake(G['arrow_mesh'], '["glow"]', series(lambda t: .8*ss(t, 13.75, 14.05)*(1-ss(t, 14.95, 15.2)) if 13.5 < t < 15.3 else 0)); pr = series(lambda t: 1.22-.20*((t*1.6) % 1)**.6)
    for i in (1, 2): bake(G['arrows'], 'scale', pr, i)
    def boom(t): return .22+.10*lin(t,0,.84)+.68*snap(t,.84,2.2) if t < 2.76 else snap(t, 16.40, 17.9)*.95 if 16.4 < t < 18.2 else .8*snap(t, 18.70, 19.7) if 18.2 <= t < 19.40 else .62*lin(t, 19.50, 21.8)**.8 if 19.39 < t < 21.46 else snap(t, 22.02, 23.5) if t > 22 else 0
    b = series(boom)
    bake(G['wake'][1], 'key_blocks["out"].value', list(np.clip(d/SL, 0, 1)), idb=G['wake'][1].id_data); bake(G['wake'][0], 'hide_render', list(d < .3), const=True)
    for o, k in (G['bub'], G['shard'], G['foam'], G['mist']): bake(k, 'key_blocks["out"].value', b, idb=k.id_data); bake(o, 'hide_render', [v <= 0 for v in b], const=True)
    # --- depth ruler
    rl = M.empty('RULER'); dep = lambda t: 1540*(.25*lin(t, 2.76, 6.3)+.75*ss(t, 2.9, 6.05)); wh = M.mat('label', kind='glow'); S = M.Soup(); K = .062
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
        t = i/FPS; tg, dr, ds, _, _ = cam_at(t); hz = Vector((dr.x, dr.y, 0)).normalized(); rt = Vector((-hz.y, hz.x, 0)); k = ds/70*.85; mv = ss(t, 5.25, 5.85); q = tg+rt*(.05-.40*mv)*ds-hz*.22*ds; RP.append((q.x, q.y, tg.z+dep(t)*K*k+(.02-.25*mv)*ds, k, math.atan2(rt.y, rt.x)))
    for i in range(3): bake(rl, 'location', [v[i] for v in RP], i); bake(rl, 'scale', [v[3] for v in RP], i)
    bake(rl, 'rotation_euler', [v[4] for v in RP], 2)
    for o in objs: bake(o, 'hide_render', series(lambda t: not 2.76 <= t < (5.55 if o in objs[1:3] else 6.50)), const=True)      # at the end only the depth being spoken stays
    for o in objs[1:]: o.rotation_euler = (math.radians(90), 0, 0)
    sc['deep'] = 0.; sc['tm'] = 0.; bake(sc, '["tm"]', series(lambda t: t*.55)); bake(sc, '["deep"]', series(lambda t: .25 if t < 2.76 else .55*ss(t, 2.9, 6.2)+(.33*ss(t, 16.28, 16.5) if 16 < t < 18.2 else .20 if 18.2 <= t < 19.40 else .12 if 19.40 <= t < 21.46 else 0)))
    bake(snow, 'location', series(lambda t: (dep(t)*.02-30 if t > 2.76 else 0)+.35*t), 2)
    fish.rotation_euler = (0, 0, math.radians(200)); bake(fish, 'location', series(lambda t: 30-3.0*t), 0); bake(fish, 'location', [16]*NF, 1); bake(fish, 'location', series(lambda t: -14+16*(t-2.76)+2*ss(t, 2.8, 4.2)), 2); bake(fish, 'hide_render', series(lambda t: not 2.76 <= t < 5.8), const=True)
    # --- stamp, red frame, pianos
    sc.frame_set(215); hit, loc, nrm, *_ = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), (STAMP.x, 0, 12), (0, 0, -1)); assert hit and abs(loc.z-STAMP.z) < .05, (hit, loc, STAMP); flat = Vector((0, 0, 1)).rotation_difference(nrm)
    st = M.build_stamp(); st.location = loc+nrm*.00004; st.rotation_mode = 'QUATERNION'; st.rotation_quaternion = flat; bake(st, 'hide_render', series(lambda t: not 6.4 < t < 9.6), const=True)
    fr = M.Soup(); a, c, e = .0135, .0155, .0009
    for p, q in (((0, c, 0), (2*a+e, e, .0002)), ((0, -c, 0), (2*a+e, e, .0002)), ((a, 0, 0), (e, 2*c-e, .0002)), ((-a, 0, 0), (e, 2*c-e, .0002))): fr.box(p, q, M.HOT)
    fr = fr.obj('StampFrame', M.mat('glow'), None, smooth=False, glow=0); fr.location = loc+nrm*.00022; fr.rotation_mode = 'QUATERNION'; fr.rotation_quaternion = flat; fr.visible_shadow = False; bake(fr, '["glow"]', series(lambda t: (1. if t < 6.95 else .78+.22*math.cos((t-6.95)*9))*ss(t, 6.36, 6.42)*(1-ss(t, 9.40, 9.55)) if 6.36 < t < 9.6 else 0))
    for i in range(3): bake(fr, 'scale', series(lambda t: max(cam_at(t)[2]/.125*.86*(1-ss(t, 6.86, 7.0)), 1) if 6.3 < t < 7.1 else 1+6.5*ss(t, 8.28, 8.62)), i)      # the red frame shrinks with the dive, from the whole stern down to one stamp
    P = M.build_piano(); P.rotation_euler = (0, 0, math.radians(75)); P.location = STAMP
    bake(P, 'location', series(lambda t: STAMP.z+.002+4.6*(1-lin(t, 8.34, 8.90)**1.4)+.05*math.exp(-9*max(t-8.9, 0))*abs(math.sin((t-8.9)*26))*(t > 8.9)), 2); bake(P, 'hide_render', series(lambda t: not 8.33 < t < 10.25), const=True); [bake(P, 'scale', series(lambda t: 1+.9*ss(t, 9.45, 9.65)), i) for i in range(3)]
    rnd = np.random.default_rng(4)                                          # two dozen pianos, all standing upright on the deck, each on its own stamp-sized foot
    for n, x in enumerate(np.arange(-33.5, 34, 4.9)):
        r = float(M.R(x)); lim = min(.44, 1.7/r)
        for th in ((-lim, lim) if n % 2 == 0 or -7 < x < 21 else (0,)):
            p = Vector((x, -r*math.sin(th), r*math.cos(th)))
            if (p-STAMP).length < 3.4: continue
            o = bpy.data.objects.new('P', P.data); sc.collection.objects.link(o); o.location = p; o.rotation_euler = (0, 0, math.radians(75)+rnd.normal(0, .06))
            t0 = 9.52+min((p-STAMP).length/130, .30); f0 = t0*FPS+1
            for f, v in ((f0, .001), (f0+3, 2.2), (f0+5, 1.9), (304, 1.9), (310, .001)): o.scale = (v, v, v); o.keyframe_insert('scale', frame=f)
            for f, v in ((1, True), (f0, False), (311, True)): o.hide_render = v; o.keyframe_insert('hide_render', frame=f)
    # --- telescope
    root, d1, d2 = M.build_telescope(); root.location = SCOPE; q = series(lambda t: snap(t, 18.70, 19.06)); bake(d1, 'location', [7.0*v for v in q]); bake(d2, 'location', [7.0*v for v in q])
    for sc_k, x_ in ((.40, -1.6),):                                # air squeezed out of both joints as it snaps shut
        for src in ('bub', 'foam'):
            o = bpy.data.objects.new('Puff', G[src][0].data); sc.collection.objects.link(o); o.scale = (sc_k,)*3; o.location = SCOPE+Vector((x_-RING*sc_k, 0, 0)); bake(o, 'hide_render', series(lambda t: not 18.84 < t < 19.40), const=True)
    # --- "37 ms" hanging in the frozen water
    glyph = {}
    for ch in '0123456789.s':
        g_ = label(ch, (0, 0, 0), 2.6, None); xs = [v.co.x for v in g_.data.vertices]; glyph[ch] = ([tuple(v.co) for v in g_.data.vertices], [tuple(p.vertices) for p in g_.data.polygons], (min(xs)+max(xs))/2, max(xs)-min(xs)); bpy.data.objects.remove(g_)
    cell = max(glyph[c_][3] for c_ in '0123456789')+.10; lb = M.empty('CLOCK'); ms = lambda t: min(int(37*lin(t, 19.50, 21.05)+1e-6), 37); clock = []
    for k in range(38):                                                      # fixed cells, so the digits do not jitter
        V, F, x = [], [], 0
        for ch in f'{k/1000:.3f}s':
            v_, f_, mid, wd = glyph[ch]; w_ = .80 if ch == '.' else cell; x += .55 if ch == 's' else 0; n_ = len(V); V += [(q[0]-mid+x+w_/2, q[1], q[2]) for q in v_]; F += [tuple(i_+n_ for i_ in q) for q in f_]; x += w_
        o = M.mesh(f'Clock{k}', [(q[0]-x/2, q[1], q[2]) for q in V], F, (1, 1, 1) if k < 37 else (1., .93, .90), wh, lb, smooth=False, glow=1.12); o.rotation_euler = (math.radians(90), 0, 0); bake(o, 'hide_render', series(lambda t: not (19.44 < t < 21.46 and ms(t) == k)), const=True); clock.append(o)
    for i, f in enumerate((lambda c: c[0]+Vector((0, 0, 7.0)), )):
        q = [f(cam_at(k/FPS)) for k in range(NF)]; az = [cam_at(k/FPS)[1] for k in range(NF)]
        for j in range(3): bake(lb, 'location', [v[j] for v in q], j)
        bake(lb, 'rotation_euler', [math.atan2(v.x, -v.y) for v in az], 2)
    for o in (G['ring'], G['arrow_mesh'], G['strips'], fr):
        fc = next(c for c in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if 'glow' in c.data_path); v = np.empty(2*NF, np.float32); fc.keyframe_points.foreach_get('co', v); bake(o, 'hide_render', list(v[1::2] <= .002), const=True)
    # --- camera
    cd = bpy.data.cameras.new('Cam'); cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 36; cd.clip_start = .008; cd.clip_end = 900; cd.dof.use_dof = True; cam = bpy.data.objects.new('Cam', cd); sc.collection.objects.link(cam); sc.camera = cam; cam.rotation_mode = 'QUATERNION'
    X = []; last = None
    for i in range(NF):
        t = i/FPS; tg, dr, ds, ln, ro = cam_at(t); shake = sum(.028*math.exp(-7*(t-h)) for h in (.95, 1.12, 16.5, 16.7, 17.0, 17.3, 19.06, 22.06) if t >= h)+(.009*math.exp(-8*(t-8.9)) if t >= 8.9 else 0)
        tg = tg+Vector((math.sin(t*61), math.sin(t*47+1), math.sin(t*53+2)))*ds*shake; pos = tg+dr*ds; z = dr; x = Vector((0,0,1)).cross(z).normalized(); y = z.cross(x)
        qn = (Matrix((x, y, z)).transposed()).to_quaternion()@Quaternion((0, 0, 1), ro+shake*.4*math.sin(t*70))
        if last and last.dot(qn) < 0: qn.negate()
        last = qn; X.append((*pos, *qn, ln, ds, ln/1000/((.0075*ds if t < 21.46 else .003)*(1-.85*ss(t, 6.4, 6.5)*(1-ss(t, 6.84, 6.95))))))
    X = np.array(X)
    for i in range(3): bake(cam, 'location', X[:, i], i)
    for i in range(4): bake(cam, 'rotation_quaternion', X[:, 3+i], i)
    bake(cd, 'lens', X[:, 7]); bake(cd, 'dof.focus_distance', X[:, 8]); bake(cd, 'dof.aperture_fstop', X[:, 9])
    # --- eyelids
    lm = bpy.data.materials.new('lid'); lm.use_nodes = True; N = M.NT(lm.node_tree); N.n('ShaderNodeOutputMaterial', _0=N.n('ShaderNodeEmission', _0=(.010,.004,.003), _1=1.))
    lids = lambda t: 1.06*(ss(t, 22.05, 22.13)-ss(t, 22.17, 22.31)) if t > 21.46 else 0      # 0.1 s to shut: the hull is already gone
    for sg in (1, -1):
        n = 40; V = []
        for i in range(n+1): x = -.05+.1*i/n; V += [(x, sg*.012*(1-(x/.022)**2), 0), (x, sg*.16, 0)]
        o = M.mesh('Lid', V, [(2*i, 2*i+2, 2*i+3, 2*i+1) for i in range(n)], (0,0,0), lm, cam, smooth=False); o.location = (0, 0, -.06)
        bake(o, 'location', series(lambda t: sg*(.038-.0505*lids(t))), 1); bake(o, 'hide_render', series(lambda t: t < 21.46), const=True); o.visible_shadow = False
    # --- render
    r = sc.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100; c = sc.cycles; c.device = 'CPU'; c.samples = spp; c.use_adaptive_sampling = spp > 16; c.adaptive_threshold = .04
    c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.max_bounces = 4; c.diffuse_bounces = 1; c.use_light_tree = False; sc.world.cycles.sampling_method = 'NONE'; c.glossy_bounces = 2; c.transmission_bounces = 2; c.transparent_max_bounces = 28; c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 4
    r.use_persistent_data = True; r.use_motion_blur = blur; r.motion_blur_shutter = .5; bake(sc, 'render.motion_blur_shutter', series(lambda t: .5-.34*ss(t, 6.45, 6.52)*(1-ss(t, 6.8, 6.9)))); r.motion_blur_position = 'START'; r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'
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
