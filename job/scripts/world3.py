"""The place and the things, with real surfaces. build() -> G (dict). Parts of robot2/scripts are used: bomb, crate, wall, floor, plug, robot."""
import bpy, bmesh, math, random, os
import numpy as np
from mathutils import Vector as V, Matrix
import rb, mats as M, body as BD, pose as PO, room as RM, cable as CB, cloth as CL, limbs as LB, scene as SC, head as HD
from tools import turn, grid_box, screw
import act3 as A
rad = math.radians; G = {}
def P_(n, c, rough=.45, metal=0., emit=0., coat=0.):
    m = bpy.data.materials.get(n); return m or M.simple(n, c, rough, metal, emit, coat)
def empty(n, loc=(0, 0, 0), rot=(0, 0, 0), par=None): return rb.empty(n, loc, [rad(a) for a in rot], par)
def bx(n, c, s, m, par=None, rot=(0, 0, 0), r=.006): return rb.box(n, s, m, r=min(r, min(s) * .3), seg=2, loc=c, rot=[rad(a) for a in rot], parent=par)
def tn(n, prof, m, par=None, loc=(0, 0, 0), rot=(0, 0, 0), seg=32, r=.002, axis='Z'): return rb.lathe(n, prof, m, seg=seg, axis=axis, r=r, n=2, loc=loc, rot=[rad(a) for a in rot], parent=par)
def inst(o, loc, rot=(0, 0, 0), s=1.):
    q = bpy.data.objects.new(o.name, o.data); bpy.context.scene.collection.objects.link(q); q.location = loc; q.rotation_euler = [rad(a) for a in rot]; q.scale = (s,) * 3; return q
def show(o, on):
    if o.hide_render == on: o.hide_render = o.hide_viewport = not on
def cord(n, m, r, k):
    c = bpy.data.curves.new(n, 'CURVE'); c.dimensions = '3D'; c.bevel_depth = r; c.bevel_resolution = 3; c.use_fill_caps = True; s = c.splines.new('NURBS'); s.points.add(k - 1); s.order_u = 4; s.use_endpoint_u = True; s.resolution_u = 3; c.materials.append(m); o = bpy.data.objects.new(n, c); bpy.context.scene.collection.objects.link(o); return o
PH = next((p for p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'ph'), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'ph')) if os.path.isdir(p)), ''); LIBR = {}
def ph(name, loc, rot=(0, 0, 0), s=1., parts=None, skip=()):
    """a Poly Haven model (CC0), loaded once, then copies that share the mesh. parts / skip: names of pieces"""
    if name not in LIBR:
        old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath='%s/%s/%s.gltf' % (PH, name, name)); L = []; bpy.context.view_layer.update()
        for o in [o for o in bpy.data.objects if o not in old]:
            if o.type == 'MESH': L.append((o.name.split('.')[0], o.data, o.matrix_world.copy()))
            bpy.data.objects.remove(o)
        LIBR[name] = L
    e = empty(name, loc, rot); e.scale = (s,) * 3
    for n, me, mw in LIBR[name]:
        k = n.replace(name, '').strip('_')
        if (parts is None or k in parts) and k not in skip: q = bpy.data.objects.new(n, me); bpy.context.scene.collection.objects.link(q); q.parent = e; q.matrix_local = mw
    return e
def rocket(i, c, c2):
    """one firework rocket: tube with paper bands, cone, fuse, stick"""
    a, b, w, st = P_('rk_a%d' % i, c, .38, coat=.3), P_('rk_b%d' % i, c2, .38, coat=.3), P_('rk_paper', (.86, .82, .72), .7), P_('rk_stick', (.55, .36, .17), .75); e = P_('rk_fuse', (.10, .30, .12), .7)
    L = [turn('t', [(0, -.24), (.062, -.24), (.070, -.232), (.070, .222), (.062, .23), (0, .23)], a, r=.003, seg=24, step=.2, n=2), turn('t', [(.0712, -.19), (.0725, -.188), (.0725, -.122), (.0712, -.12)], b, r=0, seg=24, step=.2), turn('t', [(.0712, .06), (.0722, .062), (.0722, .158), (.0712, .16)], w, r=0, seg=24, step=.2), turn('t', [(0, .215), (.098, .215), (.101, .224), (.006, .405), (0, .408)], b, r=.003, seg=24, step=.2, n=2)]
    s = rb.box('s', (.016, .016, .78), st, r=.003, seg=1, loc=(0, .078, -.33)); f = rb.tube('f', [(0, 0, -.235), (.01, -.005, -.27), (.004, -.012, -.30)], .004, e, res=2); f2 = bpy.data.objects.new('f2', bpy.data.meshes.new_from_object(f)); rb.link(f2); bpy.data.objects.remove(f)
    o = rb.join('rocket%d' % i, L + [s, f2]); o.location = (0, 0, -40); return o


def dull(m):
    """matt rubber: the mirror image of the bright floor on the neck, between the shadows of the fingers, looked like a finger inside the plug"""
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); L = m.node_tree.links; [L.remove(l) for s in ('Roughness', 'Specular IOR Level', 'Coat Weight') for l in list(b.inputs[s].links)]; b.inputs['Coat Weight'].default_value = 0.; b.inputs['Roughness'].default_value = .62; b.inputs['Specular IOR Level'].default_value = .12; return m


def build(live=True):
    S = bpy.context.scene; rb.clear(); G.clear(); LIBR.clear(); rng = random.Random(4)
    # ------------------------------------------------------------ robot
    X = G['X'] = BD.build(sub=2); rig = G['rig'] = X['rig']; G['po'] = po = PO.Poser(rig); o = CL.fine(X['cloth']); G['suit'] = LB.Suit(o); G['cloth'] = o; me = o.data; r = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('co', r); G['rest'] = r; head = G['head'] = X['head']
    pale = HD.shell_mat('shell_plain', face=False); head.data.materials.clear(); head.data.materials.append(pale); import real; real.go(X, head, po)
    # ------------------------------------------------------------ hall
    lo, hi = (.012, .085, .112), (.022, .205, .235); wm = RM.wall_mat(lo, hi); fm = floor_mat(); RM.plane('floor', 13, 19, fm, (0, -6.4, 0)); RM.plane('wall', 10.9, 2.62, wm, (1.05, RM.WALL_Y, 1.31), (math.pi / 2, 0, 0)); RM.plane('wall_w', 9, 2.62, wm, (-4.4, -5.06, 1.31), (math.pi / 2, 0, math.pi / 2)); RM.plane('wall_w2', .50, 2.62, wm, (-4.4, .82, 1.31), (math.pi / 2, 0, math.pi / 2))
    RM.plane('wall_w3', 1.13, .48, wm, (-4.4, .005, 2.38), (math.pi / 2, 0, math.pi / 2)); bx('rail_w', (-4.37, -4., 2.66), (.14, 10.2, .10), P_('railyel', (.72, .40, .02), .5)); steel, dark, yel, red, wh = M.metal('steel3', (.42, .43, .45), .42, 3.), P_('dark', (.03, .033, .038), .5), M.paint('safety', (.80, .44, .02), wear=.9, seed=7., gloss=.42), M.paint('redpaint', (.55, .022, .016), wear=.8, seed=9., gloss=.4), P_('ivory', (.80, .76, .66), .45, coat=.2); G['yel'] = yel
    bx('rail', (1.05, 1.02, 2.66), (10.9, .14, .10), P_('railyel', (.72, .40, .02), .5)); hallm = hall_mat(); bx('back', (0, 2.9, 5.5), (13, .1, 6.2), hallm); bx('roof', (0, -7, 8.7), (13, 20, .1), hallm); S_ = [bx('sideh', (s * 6.2, -7, 4.3), (.1, 20, 8.6), hallm) for s in (-1, 1)]; S_[0].visible_camera = False; yard(hallm); [bx('beam', (0, 1.5 - i * 2.4, 8.35), (12, .22, .34), P_('beam', (.16, .18, .19), .6, .6)) for i in range(7)]
    # door, slammed open by the ones who ran
    d = G['door'] = empty('DOOR', (-4.36, .52, 0)); bx('leaf', (0, -.52, 1.04), (.05, 1.02, 2.06), red, d, r=.01); [bx('panel', (.03, -.52, z), (.016, .74, h), P_('redin', (.36, .012, .010), .5), d, r=.005) for z, h in ((.50, .66), (1.52, .72))]; bx('bar', (.075, -.52, 1.02), (.03, .82, .045), steel, d, r=.012); [bx('barend', (.05, y, 1.02), (.05, .05, .09), dark, d) for y in (-.14, -.90)]
    [bx('frame', p, s, steel) for p, s in (((-4.36, -.54, 1.06), (.12, .07, 2.12)), ((-4.36, .56, 1.06), (.12, .07, 2.12)), ((-4.36, .01, 2.13), (.12, 1.17, .07)))]
    h = G['helmet'] = empty('HELMET', (-3.44, .32, 0)); shell = P_('helm', (.86, .52, .02), .28, coat=.5); tn('hs', [(.150, .012), (.147, .030), (.135, .085), (.105, .130), (.060, .152), (0, .160)], shell, h, seg=48); tn('brim', [(.146, .010), (.186, .006), (.189, .012), (.148, .022)], shell, h, seg=48); [bx('ridge', (0, y, .146), (.20, .018, .020), shell, h, r=.006) for y in (-.03, 0, .03)]; h.rotation_euler = (math.pi - .12, .1, 0)
    c = G['chair'] = empty('CHAIR', (-2.35, -.85, 0), (0, 0, 75)); q = ph('SchoolChair_01', (0, 0, 0)); q.parent = c; q.location = (0, -.30, 0)      # stands until somebody runs into it
    G['mug'] = tn('mug', [(0, 0), (.040, 0), (.042, .004), (.042, .098), (.038, .098), (.037, .008), (0, .008)], wh, None, seg=40); G['paper'] = []
    for i in range(16):
        q = RM.plane('sheet', .21, .29, P_('paper', (.85, .84, .80), .8), (0, 0, 0), cuts=6)
        for v_ in q.data.vertices: v_.co.z = .035 * math.sin(v_.co.x * 13 + i) + .02 * math.sin(v_.co.y * 11 + i * 2)
        G['paper'].append(q)
    # ------------------------------------------------------------ rockets: behind the wall and along the aisle, dark until the lamps go on
    cols = (((.62, .020, .016), (.82, .50, .03)), ((.02, .10, .52), (.80, .78, .72)), ((.80, .42, .02), (.60, .02, .02)), ((.03, .32, .12), (.85, .60, .04)), ((.60, .03, .24), (.80, .78, .72)), ((.72, .70, .64), (.62, .02, .02)), ((.78, .20, .015), (.03, .10, .45)))
    RK = [rocket(i, *c_) for i, c_ in enumerate(cols)]; wood = P_('plank', (.30, .17, .075), .75); n = 0
    for j, z in enumerate((3.36, 4.66, 5.96, 7.26)):
        bx('shelf', (0, 1.75, z - .77), (12, .8, .05), wood)
        for i in range(-13, 14): inst(RK[(i * 3 + j * 2) % 7], (i * .42 + (.2 if j % 2 else 0), 1.66 - rng.random() * .10, z), (0, 0, rng.random() * 60 - 30), 1.12); n += 1
    for sx in (-1, 1):
        for j, z in enumerate((.92, 2.32, 3.72, 5.12, 6.52)):
            bx('shelf', (sx * 2.72, -9.9, z - .80), (.85, 10.4, .05), wood); bx('lip', (sx * 2.28, -9.9, z - .77), (.04, 10.4, .11), P_('orangesteel', (.62, .16, .015), .45, .2))
            for i in range(25): inst(RK[(i * 2 + j * 3 + (sx > 0)) % 7], (sx * 2.58 + (rng.random() - .5) * .08, -4.95 - i * .41, z), (0, 0, rng.random() * 360), 1.22); n += 1
        for i in range(5): bx('post', (sx * 2.28, -4.78 - i * 2.5, 3.6), (.08, .10, 7.2), P_('bluesteel', (.03, .10, .26), .45, .2))
    ph('worn_metal_rack', (-2.62, .70, 0), (0, 0, 2), 1.12); [ph('cardboard_box_01', (-2.62 + x, .68, z), (0, 0, a), k) for x, z, a, k in ((-.24, .16, 8, .92), (.22, .16, -6, .86), (-.05, 1.62, 14, .9), (.20, 1.10, 92, .8))]
    for x, y, z, a, k in ((-1.62, .66, 0, 12, 1.15), (-1.20, .74, 0, -9, 1.05), (-1.48, .68, .39, 30, .95), (2.62, .66, 0, 6, 1.2), (2.66, .66, .41, -20, 1.05)): ph('cardboard_box_01', (x, y, z), (0, 0, a), k)
    for x, y, a in ((1.98, .66, 20), (3.25, .62, 140), (3.86, .60, 250)): ph('Barrel_01', (x, y, .01), (0, 0, a))
    ph('hand_truck', (-.62, .86, 0), (-9, 0, 8)); ph('korean_fire_extinguisher_01', (1.46, .82, 0), (0, 0, -12)); ph('metal_toolbox', (-.40, -.62, 0), (0, 0, 58), 1.12, skip=('handle', 'handle_latch_l', 'handle_latch_r')); ph('tool_cart', (-3.80, -3.0, 0), (0, 0, 74))
    # ------------------------------------------------------------ roller belt with boxes
    for sx in (-1, 1): bx('beltrail', (-1.35 + sx * .30, -8.4, .50), (.045, 9.4, .11), P_('orangesteel', (.62, .16, .015)), r=.01)
    rl = tn('roller', [(0, -.27), (.028, -.27), (.028, .27), (0, .27)], steel, None, (0, 0, -40), (0, 90, 0), seg=16); [inst(rl, (-1.35, -3.75 - i * .155, .53), (0, 90, 0)) for i in range(60)]; [bx('leg', (-1.35 + sx * .30, -3.9 - i * 1.8, .24), (.05, .05, .48), steel) for i in range(6) for sx in (-1, 1)]
    G['boxes'] = []
    for i in range(12):
        e = empty('BOX', (-1.35, 0, .56)); q = ph('cardboard_box_01', (0, .03, .008), (0, 0, 90 + rng.random() * 12 - 6), .98); q.parent = e; G['boxes'].append(e)
    G['lamps'] = []
    for i in range(6):
        e = empty('LAMP', (1.05 * (-1) ** i, -.9 - i * 2.0, 8.3)); m, N = M.new('bulb%d' % i, (1., .82, .52)); vv = N.attr('on', 'OBJECT'); N.out(N.pbr(col=(.5, .45, .35), rough=.3, emit=(1., .80, .50), power=N.mul(vv, 22.))); q = ph('hanging_industrial_lamp', (0, 0, 0), s=1.7); q.parent = e; b = tn('bulb', [(0, -.075), (.05, -.06), (.07, 0), (.05, .06), (0, .075)], m, e, (0, 0, -1.98)); b['on'] = 0.
        l = bpy.data.lights.new('lampl', 'AREA'); l.shape = 'DISK'; l.size = .9; l.energy = 0; l.color = (1., .84, .62); lo_ = bpy.data.objects.new('lampl', l); S.collection.objects.link(lo_); lo_.parent = e; lo_.location = (0, 0, -2.36); G['lamps'].append((e, b, l))
    big = bpy.data.lights.new('hallfill', 'AREA'); big.shape = 'RECTANGLE'; big.size, big.size_y = 3.4, 12; big.energy = 0; big.color = (1., .90, .74); bo = bpy.data.objects.new('hallfill', big); S.collection.objects.link(bo); bo.location = (0, -5.5, 8.1); G['fill'] = big
    # ------------------------------------------------------------ the bomb on its crate
    B0 = A.BOMB; e = RM.crate((B0.x, B0.y, 0), A.BYAW - 90 + 84, 1.2408); RM.BOMB = V((B0.x + .03, B0.y - .05, A.CTOP)); RM.BOMB_ROT = rad(A.BYAW); RM.BOMB_S = 1.36; B = G['B'] = RM.bomb(); root = B['root']; bpy.context.view_layer.update(); rebuild(root); wall_x = side_of_box(root, .0085, .046); G['gland'] = root.matrix_world @ V((wall_x, .0085, .046)); G['gdir'] = (root.matrix_world.to_3x3() @ V((1, 0, 0))).normalized(); eu = tuple(math.degrees(a) for a in G['gdir'].to_track_quat('Z', 'Y').to_euler()); tn('gland', [(0, -.020), (.0185, -.020), (.0185, .0045), (.0150, .0055), (.0150, .013), (.0115, .024), (.0088, .026), (0, .026)], dark, None, G['gland'], eu, seg=6, r=.0006); tn('glandring', [(.0150, .0035), (.0205, .0035), (.0205, .0060), (.0150, .0060)], steel, None, G['gland'], eu, seg=32, r=.0006); parcel(root); details(steel, dark, wh)
    G['glass'] = [o for o in bpy.data.objects if o.name.split('.')[0] == 'glass' and o.parent == root]; lb = G['lowbat'] = []; lm = P_('digit_low', (1., .010, .004), .3, 0, 3.0); yf = -.0408
    for cx, cz, sx, sz in ((0, .021, .088, .0050), (0, -.021, .088, .0050), (-.0415, 0, .0050, .047), (.0415, 0, .0050, .047), (.0480, 0, .0070, .018), (-.0290, 0, .0130, .030)): q = rb.box('lowb', (sx, .0016, sz), lm, r=0, loc=(cx, yf + .0045, .080 + cz), parent=root); lb.append(q)
    # ------------------------------------------------------------ power post with the one socket, radio on top
    sd = A.SDIR; ya = math.degrees(math.atan2(-sd.x, sd.y)); p = A.POST; post = G['post'] = empty('POST', p, (0, 0, ya)); q = ph('utility_box_01', (0, 0, 0), s=A.BOXS); q.parent = post
    ls = post.matrix_basis.inverted() @ A.SOCK; f = -A.BOXD; bx('plate', (ls.x, f - .003, ls.z), (.112, .010, .112), P_('plate', (.055, .058, .062), .4), post, r=.004); tn('ring', [(.030, 0), (.0345, 0), (.0345, .006), (.030, .009), (.0265, .006)], steel, post, (ls.x, f - .008, ls.z), (90, 0, 0), seg=48); tn('face', [(0, 0), (.0275, 0), (.0275, .004), (0, .004)], wh, post, (ls.x, f - .008, ls.z), (90, 0, 0), seg=48); [bx('hole', (ls.x + x, f - .0125, ls.z), (.0055, .002, .014), P_('hole', (0, 0, 0), 1.), post, r=0) for x in (-.0095, .0095)]
    [tn('scr', [(0, 0), (.005, 0), (.004, .003), (0, .003)], steel, post, (ls.x + sx * .046, f - .008, ls.z + sz * .046), (90, 0, 0), seg=16) for sx in (-1, 1) for sz in (-1, 1)]; g_, N = M.new('pilot', (.05, 1., .2)); vv = N.attr('on', 'OBJECT'); N.out(N.pbr(col=(.02, .10, .03), rough=.25, emit=(.05, 1., .18), power=N.mul(vv, 6.))); G['pilot'] = tn('pilot', [(0, 0), (.008, 0), (.007, .005), (0, .007)], g_, post, (ls.x, f - .001, ls.z + .085), (90, 0, 0), seg=20); G['pilot']['on'] = 1.
    r_ = G['radio'] = empty('RADIO', (p.x, p.y, A.BOXH), (0, 0, ya + 5)); q = ph('vintage_radio_transceiver', (-.01, .0, 0), s=1.05, skip=('antenna', 'cable', 'cables', 'microphone', 'microphone_plug', 'morse_key_arm', 'morse_key_base', 'morse_key_plug')); q.parent = r_
    rl_, N = M.new('rlamp', (1., .55, .05)); vv = N.attr('on', 'OBJECT'); N.out(N.pbr(col=(.16, .07, .02), rough=.25, emit=(1., .42, .05), power=N.mul(vv, 12.))); G['rlamp'] = tn('rlamp', [(0, -.004), (.0095, -.004), (.0095, 0), (.0085, .006), (0, .009)], rl_, r_, (.118, -.128, .118), (90, 0, 0), seg=24); G['rlamp']['on'] = 0.; tn('ant', [(.0038, 0), (.0038, .16), (.0028, .16), (.0028, .32), (.0018, .32), (.0018, .46), (.0042, .462), (.0042, .470), (0, .472)], steel, r_, (-.13, .06, .135), (0, -9, 0), seg=12, r=0)
    # ------------------------------------------------------------ plugs and cords
    G['pb'] = CB.plug('plug_b'); G['pr'] = CB.plug('plug_r')
    for k in ('pb', 'pr'): G[k].scale = (1.12,) * 3; G[k].rotation_mode = 'QUATERNION'
    G['pr'].data.materials[0] = dull(P_('plug_blue', (.015, .075, .36), .42, coat=.25)); G['cb'] = cord('CORD_B', P_('cordy', (.80, .42, .015), .42, coat=.2), .0074, 46); G['cr'] = cord('CORD_R', P_('cordb', (.02, .13, .55), .42, coat=.2), .0066, 46)
    G['port'] = rb.lathe('port', [(0, -.012), (.0245, -.012), (.0262, -.009), (.0262, -.001), (.0245, .0015), (.0165, .0025), (.0150, .006), (.0150, .013), (.0132, .0145), (.0132, .0175), (.0142, .019), (.0136, .026), (.0118, .0275), (.0118, .0305), (.0126, .032), (.0112, .046), (.0092, .056), (.0060, .058)], P_('portrub', (.030, .031, .034), .5)); G['port'].rotation_mode = 'QUATERNION'
    for nd in bpy.data.materials['digit'].node_tree.nodes:
        if nd.type == 'MATH' and nd.operation == 'MULTIPLY':
            for i_ in nd.inputs:
                if not i_.is_linked and abs(i_.default_value - 11.) < .01: i_.default_value = 3.4
    face(); bubble()
    # ------------------------------------------------------------ light, camera
    L = G['L'] = RM.lights(1.); L['sky'].data.energy *= .60; L['sun'].data.energy *= 1.12; L['rim'].data.energy *= 1.5; L['rim2'].data.energy *= 1.6; next(n for n in bpy.context.scene.world.node_tree.nodes if n.type == 'BACKGROUND').inputs[1].default_value *= .66; SC.dim_head(X, 1.); L['glow'].location = (.62, -1.22, .70); L['glow'].data.energy *= .22; dl = G['doorlight_'] = rb.area('doorlight', (-4.15, .0, 1.25), (-1.8, -.5, .7), 1.0, 85, (1., .84, .60), 1.8); rb.area('hallsoft', (-2.2, -3.2, 3.0), (-3.4, .2, .8), 2.2, 45, (.50, .72, 1.)); c = bpy.data.cameras.new('Cam'); c.sensor_fit = 'VERTICAL'; c.sensor_height = 36; c.clip_start = .02; c.clip_end = 60; c.dof.use_dof = True; o = G['cam'] = bpy.data.objects.new('Cam', c); S.collection.objects.link(o); S.camera = o; o.rotation_mode = 'QUATERNION'
    S.render.fps = A.FPS; S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = 540, 960, 100; import crew4; crew4.build(); G['ptrack'] = crew4.papers(len(G['paper'])); G['doorlight'] = bpy.data.lights['doorlight']; A.play(po); print('objects', len(bpy.data.objects), 'rockets', n); return G


def hall_mat():
    """ribbed steel sheets, old paint, streaks"""
    m, N = M.new('hall', (.045, .075, .095)); p = N.n('NewGeometry').outputs['Position']; s = N.n('SeparateXYZ', {0: p}).outputs; rib = N.m('SINE', N.mul(N.add(s[0], s[1]), 42.)); run = N.noise(N.map(p, (5, 5, .35)), 1.3, 6., .65); c = N.mix(N.lin(run, .35, .7, 0., 1.), (.050, .088, .110), (.022, .034, .042)); c = N.mix(N.mul(N.step(N.noise(p, 2.2, 7., .7), .60, .68), .5), c, (.12, .055, .025)); N.out(N.pbr(col=c, rough=.55, normal=N.bump(rib, .012, .9))); return m
def yard(hallm):
    """behind the door: a real factory yard (Poly Haven picture, CC0) on the ground and all round, real things in front of it"""
    u = bx('upw', (-4.62, -7, 5.68), (.1, 20, 6.0), hallm); u.visible_shadow = False; u = bx('loww', (-4.62, -13.6, 1.3), (.1, 8, 2.7), hallm); u.visible_shadow = False
    f = next(p for p in (PH + '/../yard.jpg', PH + '/../../yard.jpg') if os.path.exists(p)); im = bpy.data.images.load(os.path.normpath(f), check_existing=True); C = (-4.4, 0, 1.55)
    def mat(n, glow):
        m, N = M.new(n, (.55, .55, .52)); s = N.n('SeparateXYZ', {0: N.n('VectorMath', {0: N.n('VectorMath', {0: N.n('NewGeometry').outputs['Position'], 1: C}, operation='SUBTRACT').outputs[0]}, operation='NORMALIZE').outputs[0]}).outputs
        w = N.add(.365, N.m('DIVIDE', N.m('ARCTAN2', s[1], N.mul(s[0], -1.)), 2 * math.pi)); v = N.add(.5, N.m('DIVIDE', N.m('ARCSINE', s[2]), math.pi)); t = N.n('TexImage', {'Vector': N.n('CombineXYZ', {0: w, 1: v}).outputs[0]}, image=im).outputs[0]; N.out(N.pbr(col=t, rough=.9, emit=t, power=glow)); return m
    RM.plane('yardfloor', 24, 34, mat('yard_ground', .55), (-16.42, 0, -.012), cuts=1); R = 15.; n = 48; P = [(C[0] - R * math.cos(a), R * math.sin(a), z) for z in (-.02, 13.) for a in [(-.5 + i / n) * math.pi for i in range(n + 1)]]; o = rb.obj('yardsky', bpy.data.meshes.new('yardsky'), None, angle=0); o.data.from_pydata(P, [], [(i, i + 1, i + n + 2, i + n + 1) for i in range(n)]); o.data.materials.append(mat('yard_sky', 1.15)); o.visible_shadow = False
    ph('covered_car', (-10.6, 2.9, 0), (0, 0, 62)); ph('concrete_road_barrier', (-9.2, -2.5, 0), (0, 0, 74)); ph('concrete_road_barrier', (-9.7, -4.2, 0), (0, 0, 70)); ph('trashbag', (-5.2, 1.0, 0), (0, 0, 30)); ph('trashbag', (-5.6, 1.35, 0), (0, 0, 140), .9); ph('metal_jerrycan_green', (-5.1, -.95, 0), (0, 0, 20))
def floor_mat():
    """old polished concrete: worn matt lanes, smooth patches that mirror the lamps, a few damp spots, the painted line"""
    m, N = M.new('floor6', (.4, .4, .42)); p = N.n('NewGeometry').outputs['Position']; s = N.n('SeparateXYZ', {0: p}); uv = N.map(p, (1 / 1.5, 1 / 1.5, 1), (0, 0, .5), (.35, .1, 0)); d = RM.SRC + 'concrete_floor_worn_001/concrete_floor_worn_001_'
    dif, ro, nor = RM.img(N, d + 'diff_2k.jpg', uv, False), RM.img(N, d + 'rough_2k.jpg', uv), RM.img(N, d + 'nor_gl_2k.jpg', uv); big, mid, fine = N.noise(p, .9, 4., .6), N.noise(p, 4., 5., .6), N.noise(p, 60., 7., .7)
    c = N.mix(1., dif, (1.02, .98, .98), 'MULTIPLY'); c = N.mix(N.mul(N.step(mid, .42, .74), .6), c, N.mix(1., c, (.42, .39, .40), 'MULTIPLY'))
    scr = N.step(N.noise(N.map(p, (1.4, 26, 1), (0, 0, .7)), 3., 6., .7), .62, .70); c = N.mix(N.mul(scr, .22), c, (.55, .54, .52)); tyre = N.mul(N.step(N.noise(N.map(p, (.55, 9, 1), (0, 0, 1.45)), 1.2, 3.), .60, .72), N.step(fine, .30, .55)); c = N.mix(N.mul(tyre, .55), c, (.035, .034, .034))
    joint = N.m('MINIMUM', N.m('ABSOLUTE', N.m('SUBTRACT', N.m('FRACT', N.mul(N.add(s.outputs[0], 1.35), .37)), .5)), N.m('ABSOLUTE', N.m('SUBTRACT', N.m('FRACT', N.mul(N.add(s.outputs[1], .62), .37)), .5))); jo = N.step(joint, .0022, .0012); c = N.mix(N.mul(jo, .85), c, (.02, .02, .02))
    q = N.add(N.mul(s.outputs[1], .94), N.mul(s.outputs[0], .34)); line = N.mul(N.step(q, .168, .171), N.step(q, .242, .239)); keep = N.mul(line, N.step(N.add(fine, N.mul(mid, .55)), .86, .78)); c = N.mix(keep, c, (.80, .43, .03))
    wet = N.step(N.add(big, N.mul(mid, .20)), .660, .700); c = N.mix(N.mul(wet, .55), c, N.mix(1., c, (.40, .40, .42), 'MULTIPLY')); nm = N.n('NormalMap', {'Color': nor, 'Strength': .55}).outputs[0]
    rg = N.fmix(keep, N.lin(ro, .2, .9, .13, .46), .50); rg = N.add(rg, N.mul(N.step(mid, .45, .7), .10), N.mul(tyre, .2)); rg = N.fmix(wet, rg, .045); N.out(N.pbr(col=c, rough=rg, normal=N.bump(N.add(N.mul(keep, .3), N.mul(fine, N.mul(N.inv(wet), .25)), N.mul(jo, -2.)), .0012, .6, nm))); return m
def side_of_box(root, y, z):
    """where the end wall of the ammunition box is (root space)"""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update(); inv = root.matrix_world.inverted(); best = 0.
    for o in G['ammo'].children_recursive:
        if o.type == 'MESH':
            T = BVHTree.FromPolygons([inv @ (o.matrix_world @ v.co) for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]); h = T.ray_cast(V((.5, y, z)), V((-1, 0, 0)))[0]; best = max(best, h.x if h else 0.)
    print('end wall of the box at', round(best, 4)); return best
def words(s, size, loc, rot, m, par, w=None):
    c = bpy.data.curves.new('tx', 'FONT'); c.body = s; f = os.path.join(BD.P, 'work', 'Montserrat-ExtraBold.ttf'); f = f if os.path.exists(f) else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Montserrat-ExtraBold.ttf'); c.font = bpy.data.fonts.load(f, check_existing=True); c.size = size; c.align_x = 'CENTER'; c.align_y = 'CENTER'; c.resolution_u = 4; q = bpy.data.objects.new('tx', c); bpy.context.scene.collection.objects.link(q); me = bpy.data.meshes.new_from_object(q.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(q); me.materials.clear(); me.materials.append(m); o = bpy.data.objects.new('words', me); bpy.context.scene.collection.objects.link(o); o.parent = par; o.location = loc; o.rotation_euler = [rad(a) for a in rot]
    if w: o.scale = (w / o.dimensions.x,) * 3
    return o
def card_mat():
    m, N = M.new('card6', (.40, .26, .14)); p = N.n('TexCoord').outputs['Object']; a, b = N.noise(N.map(p, (1, 1, 14)), 22., 6., .65), N.noise(p, 190., 4., .7); c = N.mix(N.lin(a, .3, .7, 0., 1.), (.34, .205, .105), (.47, .315, .175)); c = N.mix(N.mul(N.step(b, .55, .75), .35), c, (.22, .13, .07)); flute = N.m('SINE', N.mul(N.n('SeparateXYZ', {0: p}).outputs[0], 1100.)); N.out(N.pbr(col=c, rough=.86, normal=N.bump(N.add(N.mul(flute, .12), a, N.mul(b, .4)), .0010, .6))); return m
def parcel(root):
    """how the bomb came here: it still stands in its courier parcel, torn open, with the sticker that explains the plug"""
    import random as RD
    rn = RD.Random(11); e = G['parcel'] = empty('PARCEL', (root.location.x, root.location.y, A.CTOP), (0, 0, A.BYAW)); m = card_mat(); x0, x1, y0, y1, t = -.232, .172, -.088, .182, .0042
    def sheet(n, P, th=t):
        """a cardboard wall from its outline in its own plane: P = [(along, up)], bent and torn a little"""
        bm = bmesh.new(); v = [bm.verts.new((a, 0, b)) for a, b in P]; bm.faces.new(v); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
        for q in bm.verts: q.co.y += (0. if n == 1 else .0028) * math.sin(q.co.x * 31 + n) * min(q.co.z / .05, 1.)
        o = rb.obj('card', bm, m, angle=30, parent=e); d = o.modifiers.new('s', 'SOLIDIFY'); d.thickness = th; d.offset = 0; return o
    def torn(a, b, h, k, j): return [(a, 0.), (b, 0.)] + [(b + (a - b) * i / k, h + rn.uniform(-j, j) * (0 < i < k)) for i in range(k + 1)]
    w, d_ = x1 - x0, y1 - y0; bx('cardfloor', ((x0 + x1) / 2, (y0 + y1) / 2, .0024), (w, d_, .004), m, e, r=.001)
    f = sheet(1, [(x0, 0), (x1, 0), (x1, .057), (x1 - .015, .060), (x0 + .02, .060), (x0, .058)]); f.location = (0, y0, .001); f.rotation_euler = (rad(7), 0, 0); k = sheet(2, torn(x0, x1, .125, 14, .006)); k.location = (0, y1, .001); k.rotation_euler = (rad(-5), 0, 0)
    l = sheet(3, [(y0, 0), (y1, 0), (y1, .125), (.05, .12), (.02, .085), (y0 + .03, .07), (y0, .05)]); l.rotation_euler = (rad(-5), 0, rad(90)); l.location = (x0, 0, .001); q = sheet(4, [(y0, 0), (y1, 0), (y1, .12), (.12, .105), (.085, .034), (.045, .022), (-.02, .026), (-.045, .046), (y0, .05)]); q.rotation_euler = (rad(4), 0, rad(90)); q.location = (x1, 0, .001)
    fl = sheet(5, torn(x0 + .01, x1 - .01, .115, 12, .009)); fl.location = (0, y1 + .008, .122); fl.rotation_euler = (rad(-118), 0, 0); fl = sheet(6, torn(y0 + .10, y1 - .01, .10, 8, .008)); fl.rotation_euler = (rad(-122), 0, rad(90)); fl.location = (x0 - .014, 0, .121)
    tape = P_('parceltape', (.50, .30, .12), .16, coat=.6)
    for a, b, wd in ((x0 + .055, .030, .046),):                                   # the torn strip of parcel tape over the front
        bm = bmesh.new(); g = [[bm.verts.new((a + (j - .5) * wd + .004 * math.sin(i * 1.7) * (i > 7), -.0030 - .012 * max(0, i - 7) / 3, .049 - i * .0060)) for j in (0, 1)] for i in range(8)]
        for i in range(7): bm.faces.new((g[i][0], g[i][1], g[i + 1][1], g[i + 1][0]))
        o = rb.obj('tape', bm, tape, angle=0, parent=e); o.location = (0, y0, .001); o.rotation_euler = (rad(7), 0, 0)
    fr = empty('FRONT', (0, y0 - .0028, .001), (7, 0, 0), e); white, ink, yel = P_('lab_white', (.80, .79, .76), .5), P_('lab_ink', (.012, .012, .014), .5), P_('lab_yel', (.86, .56, .02), .42, coat=.2)
    bx('lab', (.012, -.0002, .0288), (.302, .0010, .0530), yel, fr, r=.0003); bx('labb', (.012, -.0006, .0288), (.295, .0008, .0475), ink, fr, r=.0002); bx('labc', (.012, -.0010, .0288), (.291, .0008, .0440), yel, fr, r=.0002); words('CHARGE FULLY', .02, (.012, -.0016, .0395), (90, 0, 0), ink, fr, .190); words('BEFORE FIRST USE', .02, (.012, -.0016, .0192), (90, 0, 0), ink, fr, .222)
    bx('ship', (x0 + .052, -.0040, .0262), (.082, .0008, .0400), white, fr, (0, -3, 0), r=.0002); xx = x0 + .018
    while xx < x0 + .084: k_ = rn.choice((.0010, .0018, .0030)); bx('bar', (xx + k_ / 2, -.0046, .0330), (k_, .0004, .0165), ink, fr, r=0); xx += k_ + rn.choice((.0011, .0018, .0026))
    [bx('ln', (x0 + .050 - (1 - l_) * .033, -.0046, z), (.066 * l_, .0004, .0020), ink, fr, r=0) for z, l_ in ((.0200, 1.), (.0155, .72), (.0110, .86))]
    pap, N = M.new('kraft6', (.55, .42, .28)); p = N.n('TexCoord').outputs['Object']; N.out(N.pbr(col=N.mix(N.noise(p, 30., 5., .6), (.44, .31, .19), (.62, .47, .31)), rough=.8))
    for i, (cx, cy, r_) in enumerate(((-.205, .10, .034), (-.17, .155, .036), (-.09, .165, .024), (.150, .150, .034), (.155, .088, .022), (-.212, .02, .026), (-.02, .168, .020), (.06, .165, .022), (-.150, -.072, .014), (.150, -.066, .014))):       # crumpled packing paper
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=r_)
        from mathutils import noise as NO
        for v in bm.verts: n_ = v.co.normalized(); a = sum(abs(NO.noise(n_ * f_ + V((i * 3.1, f_, 0)))) / g_ for f_, g_ in ((1.6, 1.), (3.7, 1.7), (7.5, 3.4))); v.co = n_ * r_ * (.62 + .85 * a)
        o = rb.obj('crumple', bm, pap, angle=18, parent=e); o.location = (cx, cy, r_ * .82 + .004)
def details(steel, dark, wh):
    """what a real hall has on its walls (Poly Haven models, CC0): lamps that make the light patches, pipes, fuse box with conduits to the post, alarm, camera, tools"""
    y = RM.WALL_Y; glow = {}
    for x, z, c in ((-1.62, 2.44, (1., .80, .55)), (1.72, 2.40, (.62, .86, 1.))):
        q = ph('mounted_fluorescent_lights', (0, 0, 0), parts=('f',)); h = empty('TUBE', (x, y - .09, z), (62, 0, 0)); q.parent = h; q.location = (0, -.20, 0); m = P_('tube%.1f' % x, c, .3, 0, 14.); t = tn('tubeglow', [(0, -.40), (.011, -.40), (.011, .40), (0, .40)], m, h, (0, 0, -.034), (0, 90, 0), seg=14); t.visible_diffuse = False
    pm = M.paint('pipe6', (.30, .33, .34), wear=1.2, seed=33.); Y = y - .035
    def conduit(P, r_=.0125): q = rb.tube('conduit', [tuple(a) for a in P], r_, pm, res=8); return q
    bxp = (1.16, y - .055, 1.52); ph('power_box_01', bxp, (0, 0, 0), .92); post = A.POST
    conduit([(1.10, Y, 1.76), (1.10, Y, 2.05), (1.10, Y, 2.60)]); conduit([(1.20, Y, 1.30), (1.20, Y, 1.0), (1.20, Y, .60), (1.20, Y, .22), (1.19, Y - .02, .10), (1.12, Y - .12, .030), (1.0, .80, .022), (post.x + .06, post.y + .20, .022), (post.x + .05, post.y + .12, .04)], .0105)
    for z in (.45, .95, 1.95, 2.35): bx('clip', (1.20 if z < 1.2 else 1.10, y - .020, z), (.052, .030, .016), steel, r=.003)
    [ph('modular_industrial_pipes_01', (x, y - .10, z), (0, 0, 0), .86, parts=('pipe02',)) for x, z in ((-.98 + .52, .86), (-.98 + .52, 2.52), (2.36 + .52, .86), (2.36 + .52, 2.52))]
    a = ph('fire_alarm', (-4.392, -.86, 1.42), (0, 0, 90), 1.25); ph('security_camera_01', (-4.05, .92, 2.36), (0, 0, 38), 1.); ph('clipboard', (1.52, y - .006, 1.44), (90, 0, 0), .95); ph('plastic_broom', (-3.45, .55, 0), (0, 0, 0), 1.05); ph('metal_trash_can', (-4.0 + .52, .74, 0), (0, 0, 0), .80, parts=('rust', 'rust_handle_left', 'rust_handle_right'))
    pl = G['pliers'] = ph('pliers', (A.BOMB.x + .345, A.BOMB.y + .030, A.CTOP + .010), (90, 0, 10), 1.1); G['plrest'] = pl.location.copy(), pl.rotation_euler.to_quaternion(); ph('adjustable_wrench', (-.16, -.78, .016), (90, 0, 70), 1.25); ph('measuring_tape_01', (-.30, -.86, 0), (0, 0, 40), 1.1)
    ph('ladder_sectioned_01', (.20, y - .40, 0), (-10.5, 0, 2), 1.06, parts=('ladder_section_01', 'section_01')); ph('wall_clock', (.66, y - .004, 2.16), (0, 0, 0), 1.15)
    sm, N = M.new('stencil', (.6, .6, .55)); q = N.n('NewGeometry').outputs['Position']; k_ = N.step(N.add(N.noise(q, 26., 6., .72), N.mul(N.noise(q, 4., 3.), .5)), .80, .90); N.out(N.pbr(col=N.mix(k_, (.50, .52, .47), (.03, .20, .23)), rough=.75)); words('3', .62, (-.15, y - .0015, 1.86), (90, 0, 0), sm, None, .50)
    sg = empty('EXIT', (-4.335, .01, 2.345), (0, 0, 90)); bx('exb', (0, 0, 0), (.46, .06, .19), dark, sg, r=.01); bx('exg', (0, -.032, 0), (.43, .004, .16), P_('exgreen', (.004, .10, .035), .3, 0, .0), sg, r=.002); words('EXIT', .1, (0, -.036, 0), (90, 0, 0), P_('extext', (.10, 1., .42), .4, 0, 5.), sg, .32)
    fm_, wn = P_('winframe', (.05, .06, .065), .6), M.new('winglow', (.6, .7, .8)); m, N = wn; p = N.n('TexCoord').outputs['Object']; N.out(N.pbr(col=(.1, .12, .14), rough=.25, emit=N.mix(N.noise(p, 3., 4., .6), (.20, .36, .55), (.42, .60, .78)), power=.75))
    for yy in (-.55, -2.75, -4.95, -7.15):                                             # high dusty windows, evening sky behind them
        RM.plane('win', 1.55, 1.25, m, (-4.555, yy, 4.55), (math.pi / 2, 0, math.pi / 2)); [bx('wf', (-4.545, yy + a_, 4.55), (.05, .045, 1.32), fm_) for a_ in (-.79, -.263, .263, .79)]; [bx('wf', (-4.545, yy, 4.55 + b_), (.05, 1.62, .045), fm_) for b_ in (-.64, 0, .64)]
def rebuild(root):
    """the bomb, new: a real ammunition box with the big digital clock in its side, dynamite strapped behind it, a circuit board, loose wires"""
    for o in list(root.children_recursive):
        n = o.name.split('.')[0]
        if n in ('case', 'lring', 'lampb', 'slot', 'scr', 'glass') or n.startswith('w_'): bpy.data.objects.remove(o)
        elif n in ('stick', 'end', 'fuse', 'strap'): o.location.y += .036
        elif n == 'post': o.location.z -= .0225; o.location.y += .026
    G['B']['lamps'] = []; e = G['ammo'] = ph('ammo_box', (0, 0, 0), (0, 0, -90), .80); e.parent = root; e.location = (0, .0085, 0); c = ph('circuit_board', (0, 0, 0), (0, 0, 0), .27); c.parent = root; c.location = (-.142, -.018, .060); c.rotation_euler = (rad(78), 0, rad(-24)); red, blu, yel = P_('nw_red', (.70, .010, .008), .35, coat=.4), P_('nw_blue', (.010, .09, .55), .35, coat=.4), P_('nw_yel', (.82, .46, .015), .35, coat=.4)
    def w(n, p, r, m): return rb.tube(n, p, r, m, res=6, parent=root)
    w('nw1', [(-.052, .008, .128), (-.056, .000, .165), (-.092, .010, .196), (-.088, .046, .205), (-.050, .066, .196), (-.050, .066, .176)], .0030, red); w('nw2', [(-.018, .008, .128), (-.014, .002, .160), (.006, .018, .192), (.004, .054, .204), (-.0025, .066, .192), (-.0025, .066, .176)], .0026, blu); w('nw3', [(.040, .008, .128), (.054, -.008, .162), (.068, .008, .191), (.062, .048, .204), (.045, .066, .194), (.045, .066, .176)], .0028, yel)
    w('nw4', [(-.110, -.010, .085), (-.130, -.030, .120), (-.102, -.026, .150), (-.072, -.004, .142), (-.060, .006, .126)], .0022, yel); w('nw5', [(-.118, -.010, .040), (-.150, -.050, .020), (-.120, -.062, .006), (-.085, -.046, .010), (-.080, -.022, .024)], .0022, red); G['bled'] = tn('bled', [(0, 0), (.0042, 0), (.0040, .004), (0, .0065)], P_('bled', (1., .02, .01), .3, 0, 6.), root, (.088, -.0245, .118), (90, 0, 0), seg=20)
STYLE = 'panel'
def face():
    """a battery laid on the round shell: dark glass inside a thick outline, glowing cells, a big number, three dots"""
    from mathutils.bvhtree import BVHTree
    head = G['head']; me = head.data; T = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons]); z0 = -.004
    def lay(u, v, lift): a = u / .0775; d = V((math.sin(a), -math.cos(a), 0)); c = V((0, .012, z0 + v)); hit = T.ray_cast(c + d * .3, -d)[0]; return (hit or c + d * .08) + d * lift
    def put(name, P, F, m, lift): o = rb.obj(name, bpy.data.meshes.new(name), m, angle=0, parent=head); o.data.from_pydata([lay(u, v, lift) for u, v in P], [], F); o.data.materials.clear(); o.data.materials.append(m); o.data.shade_smooth(); return o
    def rr0(w, h, r, n=8): return [(sx * (w - r) + r * math.cos(a), sy * (h - r) + r * math.sin(a)) for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))) for i in range(n + 1) for a in [math.pi / 2 * (q + i / n)]]
    def rr(w, h, r, n=8, step=.004):
        O = rr0(w, h, r, n); out = []
        for p, q in zip(O, O[1:] + O[:1]): k = max(1, math.ceil(math.dist(p, q) / step)); out += [(p[0] + (q[0] - p[0]) * i / k, p[1] + (q[1] - p[1]) * i / k) for i in range(k)]
        return out
    def slab(name, w, h, r, m, lift, cx=0., cz=0., rings=12):
        O = rr(w, h, r); n = len(O); P = []; F = []
        for k in range(rings + 1): s = 1 - k / rings; P += [(cx + x * s, cz + y * s) for x, y in O]
        for k in range(rings): F += [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for i in range(n)]
        return put(name, P, F, m, lift)
    ink, glass = P_('ink', (.012, .012, .014), .45), P_('panel', (.010, .012, .016), .12, coat=.6); W, H = .0640, .0360
    slab('rim', W, H, .013, ink, .0010); slab('nub', .0055, .0150, .003, ink, .0010, W + .0050); slab('glass', W - .0050, H - .0050, .009, glass, .0018)
    G['red'], G['amb'], G['grn'], G['ice'] = P_('f_red', (1., .008, .004), .3, 0, 2.6), P_('f_amb', (1., .26, .006), .3, 0, 2.4), P_('f_grn', (.012, .85, .06), .3, 0, 1.9), P_('f_ice', (.75, .92, 1.), .3, 0, 2.5)
    G['c1'] = slab('cell', .0072, .0225, .0030, G['red'], .0024, -.0330, 0, 5); x0 = -W + .0155; G['cells'] = [slab('cell', .0086, .0225, .0030, G['red'], .0024, x0 + i * .0242, 0, 4) for i in range(5)]; G['dots'] = [slab('dot', .0088, .0088, .0087, G['ice'], .0024, x, 0, 4) for x in (-.030, 0, .030)]
    def text(s, size, cx, m):
        c = bpy.data.curves.new('tx', 'FONT'); c.body = s; f = os.path.join(BD.P, 'work', 'Montserrat-ExtraBold.ttf'); f = f if os.path.exists(f) else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Montserrat-ExtraBold.ttf'); c.font = bpy.data.fonts.load(f, check_existing=True); c.size = size; c.align_x = 'CENTER'; c.align_y = 'CENTER'; c.resolution_u = 5; q = bpy.data.objects.new('tx', c); bpy.context.scene.collection.objects.link(q); m_ = bpy.data.meshes.new_from_object(q.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(q); P = [(v.co.x + cx, v.co.y) for v in m_.vertices]; return put('num', P, [tuple(p.vertices) for p in m_.polygons], m, .0026)
    G['one'] = text('1%', .046, .0105, G['red']); G['full'] = text('100', .043, 0, G['grn'])
    b = [(.004, .030), (-.019, -.003), (-.003, -.003), (-.007, -.030), (.019, .006), (.003, .006)]; G['bolt'] = put('bolt', b, [(0, 1, 2, 5), (2, 3, 4, 5)], G['ice'], .0034)


def bubble():
    """a thought: three puffs that rise from his head to a soft white cloud with pictures in it. Local: x right, y up, z to the camera, about 1 wide"""
    e = G['bub'] = empty('BUBBLE'); e.rotation_mode = 'QUATERNION'; m, N = M.new('cloud', (.97, .97, .95)); N.out(N.pbr(col=(.95, .96, .97), rough=.6, emit=(.85, .92, 1.), power=.55)); bm = bmesh.new()
    for x, y, r in ((0, 0, .30), (-.26, .02, .23), (.27, .03, .23), (-.14, .17, .21), (.13, .18, .22), (-.15, -.15, .20), (.14, -.15, .20), (.37, -.06, .15), (-.37, -.05, .15)): bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=r, matrix=Matrix.Translation((x, y, 0)) @ Matrix.Diagonal((1, 1, .42, 1)))
    c = rb.obj('cloud', bm, m, angle=0, parent=e); md = c.modifiers.new('r', 'REMESH'); md.mode = 'VOXEL'; md.voxel_size = .018; md.use_smooth_shade = True; s = c.modifiers.new('s', 'SMOOTH'); s.iterations = 8; G['cloud'] = c; G['puffs'] = []
    for x, y, r in ((-.27, -.270, .062), (-.345, -.310, .042), (-.405, -.335, .027)):
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=16, radius=r); q = rb.obj('puff', bm, m, angle=0, parent=e, loc=(x, y, 0)); G['puffs'].append(q)
    ink = P_('b_ink', (.05, .07, .10), .5); z = .16; G['bdots'] = [tn('bd', [(0, 0), (.050, 0), (.050, .010), (0, .020)], ink, e, (x, 0, z - .02), seg=32) for x in (-.16, 0, .16)]
    # picture 1: the plug leaves one battery and goes into the other one; picture 2: full and green, with a lamp of an idea
    def icon(par, w, h, m, x=0, y=0): return [bx('ic', (x + a, y + b, z), (sx, sy, .012), m, par, r=.003) for a, b, sx, sy in ((0, h, 2 * w, .020), (0, -h, 2 * w, .020), (-w, 0, .020, 2 * h + .02), (w, 0, .020, 2 * h + .02), (w + .022, 0, .026, h))]
    p1 = G['pic1'] = empty('PIC1', par=e); icon(p1, .115, .065, ink, .17, .02); G['picbar'] = bx('ib', (.085, .02, z), (.030, .09, .014), P_('b_red', (.95, .04, .03), .4, 0, 1.2), p1, r=.003); q = G['picplug'] = empty('PICPLUG', par=p1)
    bx('pp', (0, 0, z), (.11, .085, .03), ink, q, r=.018); [bx('pn', (.075, dy, z), (.05, .014, .012), ink, q, r=.002) for dy in (-.022, .022)]; bx('pt', (-.10, 0, z), (.10, .026, .02), P_('b_cord', (.85, .50, .04), .5), q, r=.008)
    p2 = G['pic2'] = empty('PIC2', par=e); icon(p2, .17, .090, ink); [bx('ig', (-.115 + i * .0575, 0, z), (.040, .13, .014), P_('b_grn', (.03, .72, .16), .4, 0, 1.2), p2, r=.003) for i in range(5)]
