"""Corner of the room, the socket and the bomb. room.build(wall='coral') -> dict of objects; room.lights()"""
import tools as RB
from tools import *
import mats as M

import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\', '/')
SRC = ROOT + '/src/' if os.path.exists(ROOT + '/src/painted_worn_brick') else os.path.dirname(ROOT) + '/robot/src/'
WALL_Y = 1.05
BOMB = Vector((.52, -.60, 0)); BOMB_ROT = rad(-38); BOMB_S = 1.75; PATH = None
SOCK = Vector((.62, WALL_Y, .40))

WALLS = dict(teal=((.010, .125, .165), (.022, .300, .345)), coral=((.62, .085, .040), (.80, .55, .33)), mustard=((.70, .33, .025), (.80, .66, .42)), plum=((.30, .035, .17), (.78, .50, .36)), blue=((.03, .10, .36), (.70, .66, .55)))


def img(N, path, vec, data=True, box=False):
    im = bpy.data.images.load(path, check_existing=True)
    if data:
        im.colorspace_settings.name = 'Non-Color'
    o = N.n('TexImage', {'Vector': vec}, image=im)
    return o.outputs[0]


def wall_mat(low, high, split=1.18):
    """painted brick, two colours with a hand-painted line, worn"""
    m, N = M.new('wall', low)
    p = N.n('NewGeometry').outputs['Position']; s = N.n('SeparateXYZ', {0: p})
    uv = N.n('CombineXYZ', {0: N.add(s.outputs[0], s.outputs[1]), 1: s.outputs[2]}).outputs[0]; uv = N.map(uv, (1 / 1.15, 1 / 1.15, 1), loc=(.13, .02, 0))
    d = SRC + 'painted_worn_brick/painted_worn_brick_'
    dif, ro, nor, dis = img(N, d + 'diff_2k.jpg', uv, False), img(N, d + 'rough_2k.jpg', uv), img(N, d + 'nor_gl_2k.jpg', uv), img(N, d + 'disp_2k.jpg', uv)
    g = N.n('RGBToBW', {0: dif}).outputs[0]
    big, fine = N.noise(p, 3.2, 6., .62), N.noise(p, 38., 7., .68)
    line = N.add(s.outputs[2], N.mul(N.m('SUBTRACT', N.noise(p, 14., 3.), .5), .012))
    c = N.mix(N.step(line, split - .0015, split + .0015), low, high)
    c = N.mix(N.mul(N.step(big, .40, .72), .55), c, N.mix(1., c, (.58, .50, .50), 'MULTIPLY'))
    c = N.mix(1., c, N.n('CombineColor', {0: N.lin(g, .10, .52, .45, 1.45), 1: N.lin(g, .10, .52, .42, 1.42), 2: N.lin(g, .10, .52, .40, 1.40)}).outputs[0], 'MULTIPLY')
    # paint gone: brick and old plaster under it
    f = N.add(fine, N.mul(big, .62), N.mul(N.step(s.outputs[2], .34, .0), .11), N.mul(dis, .10))
    gone, edge = N.step(f, 1.105, 1.122), N.step(f, 1.080, 1.095)
    brick = N.mix(N.step(fine, .4, .7), (.27, .085, .045), (.42, .22, .14))
    c = N.mix(edge, c, (.62, .56, .48)); c = N.mix(gone, c, brick)
    dirt = N.mul(N.step(s.outputs[2], .22, .0), N.lin(big, .3, .7, .35, .85))
    run = N.mul(N.step(N.noise(N.map(p, (13, 13, .9)), 1., 5., .6), .56, .78), .35)
    c = N.mix(N.m('MAXIMUM', dirt, run), c, (.075, .055, .04))
    nm = N.n('NormalMap', {'Color': nor, 'Strength': 1.5}).outputs[0]
    N.out(N.pbr(col=c, rough=N.lin(ro, .2, .9, .42, .85), normal=N.bump(N.add(N.mul(edge, -.4), N.mul(gone, -.6), N.mul(dis, 3.)), .0022, .9, nm)))
    return m


POWDER = 0.      # colour powder on the floor, 0 = none


def floor_mat():
    """worn concrete, old yellow line, spilled colour powder, scratches"""
    m, N = M.new('floor', (.4, .4, .42))
    p = N.n('NewGeometry').outputs['Position']; s = N.n('SeparateXYZ', {0: p}); uv = N.map(p, (1 / 1.5, 1 / 1.5, 1), (0, 0, .5), (.35, .1, 0))
    d = SRC + 'concrete_floor_worn_001/concrete_floor_worn_001_'
    dif, ro, nor = img(N, d + 'diff_2k.jpg', uv, False), img(N, d + 'rough_2k.jpg', uv), img(N, d + 'nor_gl_2k.jpg', uv)
    big, fine = N.noise(p, 4., 5., .6), N.noise(p, 60., 7., .7)
    c = N.mix(1., dif, (1.20, 1.16, 1.18), 'MULTIPLY')
    c = N.mix(N.mul(N.step(big, .45, .75), .5), c, N.mix(1., c, (.45, .42, .45), 'MULTIPLY'))
    # painted safety line, almost worn off, runs across behind the robot
    q = N.add(N.mul(s.outputs[1], .94), N.mul(s.outputs[0], .34))
    line = N.mul(N.step(q, .168, .171), N.step(q, .242, .239)); keep = N.mul(line, N.step(N.add(fine, N.mul(big, .55)), .86, .78))
    c = N.mix(keep, c, (.80, .43, .03))
    # colour powder: three spills
    pw = None
    for (x, y, r, col, sd) in ((-.42, -.22, .20, (.85, .03, .22), 0.), (.46, .20, .22, (.02, .28, .85), 4.), (-.05, .42, .20, (.95, .55, .02), 8.), (.02, -.62, .20, (.03, .55, .38), 11.)):
        dd = N.n('VectorMath', {0: N.map(p, (1, 1, 0)), 1: (x, y, 0)}, operation='DISTANCE').outputs['Value']
        k = N.step(N.add(N.m('DIVIDE', dd, r), N.mul(N.m('SUBTRACT', N.noise(p, 11. + sd, 9., .72), .5), 2.0)), .85, .30)
        k = N.mul(k, N.step(fine, .28, .60))
        c = N.mix(N.mul(k, POWDER), c, col); pw = k if pw is None else N.m('MAXIMUM', pw, k)
    nm = N.n('NormalMap', {'Color': nor, 'Strength': 1.}).outputs[0]
    r = N.fmix(N.m('MAXIMUM', N.mul(pw, POWDER), keep), N.lin(ro, .2, .9, .26, .66), .82)
    N.out(N.pbr(col=c, rough=r, normal=N.bump(N.add(N.mul(pw, .7 * POWDER), N.mul(keep, .3), N.mul(fine, .3)), .0012, .7, nm)))
    return m


def plane(name, sx, sy, mat, loc, rot=(0, 0, 0), cuts=1):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=cuts, y_segments=cuts, size=.5); bmesh.ops.scale(bm, vec=(sx, sy, 1), verts=bm.verts)
    return obj(name, bm, mat, loc=loc, rot=rot, angle=0)


def give_attr(objs, reach=.05):
    """same wear attributes as the robot; world position = rest position"""
    L = [join(o.name, [o]) if o.type == 'MESH' and not o.get('nocast') else o for o in objs]
    RB.attributes(L, rays=16, reach=reach)
    return L


SEG = {'0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc', '5': 'afgcd', '6': 'afgedc', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg'}


def digit(name, w, h, t, mat, loc, parent):
    """seven segments as real glowing bars; custom property s0..s6 on seven objects"""
    out = []; s = .12
    P = {'a': (0, h / 2, 0), 'g': (0, 0, 0), 'd': (0, -h / 2, 0), 'f': (-w / 2, h / 4, 1), 'b': (w / 2, h / 4, 1), 'e': (-w / 2, -h / 4, 1), 'c': (w / 2, -h / 4, 1)}
    for k, (x, z, up) in P.items():
        L = (h / 2 if up else w) - t * .35; bm = bmesh.new(); hx = [(-L / 2, 0), (-L / 2 + t / 2, t / 2), (L / 2 - t / 2, t / 2), (L / 2, 0), (L / 2 - t / 2, -t / 2), (-L / 2 + t / 2, -t / 2)]
        if up:
            hx = [(b, a) for a, b in hx][::-1]
        v = [bm.verts.new((a + x + (b + z) * s, 0, b + z)) for a, b in hx]; bm.faces.new(v); bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.002)
        o = obj('%s_%s' % (name, k), bm, mat, loc=loc, parent=parent, angle=30); o['on'] = 0.; out.append(o)
    return dict(zip(P, out))


def show(B, n):
    """number on the clock"""
    for D, ch in zip(B['digits'], '%02d' % n):
        for k, o in D.items():
            o['on'] = 1. if k in SEG[ch] else 0.; o.update_tag()


def bomb():
    m = dict(paper=M.paint('stick', (.60, .018, .014), wear=.55, seed=12., gloss=.50, metal=(.42, .22, .12), primer=(.62, .36, .25), rust=1., dust=.8), end=M.paint('stick_end', (.55, .40, .24), wear=.5, seed=14., gloss=.7, metal=(.4, .25, .14), rust=1.),
             case=M.paint('clock_case', (.055, .058, .066), wear=1., seed=16., gloss=.42, primer=(.22, .22, .23)), tape=M.rubber('tape', (.75, .50, .06), 18., .8, .45), black=M.rubber('blk2', (.012, .012, .013)), steel=M.metal('steel2', (.5, .48, .46), .32, 20.),
             brass=M.metal('brass2', (.82, .58, .25), .26, 21., dust=.5), red=M.lamp('digit', (1., .035, .012), (.045, .010, .008), 'on', 11.), amber=M.lamp('amber', (1., .42, .05), (.3, .12, .03), 'on', 2.6), glass=M.cornea('clock_glass'),
             wr=M.simple('wire_red', (.75, .012, .012), .35, coat=.4), wb=M.simple('wire_blue', (.012, .10, .55), .35, coat=.4), wy=M.simple('wire_yellow', (.80, .48, .02), .35, coat=.4), cord=M.simple('cord', (.70, .62, .50), .5))
    O = []; r, h = .0225, .172
    cs = [(-.050, .030), (-.0025, .030), (.045, .030), (-.0265, .0105 + .058), (.0215, .0105 + .058)]
    for i, (x, y) in enumerate(cs):
        z = .002 * ((i * 7) % 4); O.append(turn('stick', [(0, .001 + z), (r - .003, .001 + z), (r, .004 + z), (r, h + z - .003), (r - .0025, h + z), (r - .005, h + z - .002), (r - .0055, h + z - .007)], m['paper'], r=.0008, seg=48, loc=(x, y, 0), rot=(0, 0, i)))
        O.append(turn('end', [(0, h + z - .0055), (r - .005, h + z - .006)], m['end'], r=0, seg=40, loc=(x, y, 0), step=.003))
        O.append(turn('fuse', [(0, h + z - .010), (.0045, h + z - .010), (.0045, h + z + .010), (.0035, h + z + .012), (0, h + z + .012)], m['brass'], r=.0008, seg=20, loc=(x, y, 0)))
    # tape straps round the bundle
    hull = [(-.050 - r, .030), (-.050, .030 - r), (.045, .030 - r), (.045 + r, .030), (.0215 + r * .85, .0685 + r * .55), (.0215, .0685 + r), (-.0265, .0685 + r), (-.0265 - r * .85, .0685 + r * .55)]
    q = [Vector(p) for p in hull]; cen = sum(q, Vector((0, 0))) / len(q); ring = fillet([tuple(a) for a in (q + q[:2])], .018, 5)[1:-1]
    for z in (.040, .138):
        rr = [[(x + (x - cen.x) * k, y + (y - cen.y) * k, z + dz) for x, y in ring] for k, dz in ((.012, -.0095), (.026, -.0088), (.026, .0088), (.012, .0095))]; O.append(obj('strap', loft_bm(rr, cap=False), m['tape'], angle=40))
    # clock: a box with rounded edges, window with depth, hood, two lamps like eyes above the number, a speaker below
    W, H, D, cz = .176, .128, .046, .086; y0 = -.016
    c = grid_box('case', (W, D, H), m['case'], r=.008, step=.007, loc=(0, y0, cz))
    win = box('w', (.132, .03, .064), None, r=.006, loc=(0, y0 - D / 2, cz - .006)); cut(c, win); modify(c, 'BEVEL', width=.0012, segments=2, limit_method='ANGLE', angle_limit=rad(50)); O.append(c)
    yf = y0 - D / 2; O.append(box('back', (.134, .002, .066), m['black'], r=0, loc=(0, yf + .0135, cz - .006)))
    fr = grid_box('frame', (.146, .006, .078), m['steel'], r=.003, step=.005, loc=(0, yf - .001, cz - .006)); w2 = box('w', (.128, .03, .060), None, r=.005, loc=(0, yf, cz - .006)); cut(fr, w2); modify(fr, 'BEVEL', width=.0008, segments=2, limit_method='ANGLE', angle_limit=rad(50)); O.append(fr)
    lamps = []
    for sx in (-1, 1):
        x = sx * .040; O.append(turn('lring', [(.0085, -.002), (.0120, -.002), (.0120, .004), (.0095, .0065), (.0085, .005)], m['steel'], r=.0008, seg=40, axis='Y', loc=(x, yf, cz + .046), step=.002))
        l = turn('lampb', [(.0090, .001), (.0090, .004), (.0065, .0085), (.0030, .0105), (0, .0108)], m['amber'], r=.001, seg=32, axis='Y', loc=(x, yf, cz + .046), step=.002); lamps.append(l)
        for sz in (-1, 1):
            O.append(screw('scr', m['steel'], (sx * .080, yf - .0002, cz - .003 + sz * .054), (0, -1, 0), .0036))
    for k in (-1, 0, 1):      # speaker: three long slots (short upright ones looked like letters)
        O.append(box('slot', (.040 - abs(k) * .008, .003, .0026), m['black'], r=0, loc=(0, yf - .0001, cz + .046 + k * .0062)))
    for x in (-.052, -.018, .040):
        O.append(turn('post', [(0, 0), (.0055, 0), (.0055, .006), (.003, .008), (.003, .015), (0, .016)], m['brass'], r=.0006, seg=20, loc=(x, y0 + .004, cz + H / 2 - .001)))
    root = empty('bomb'); D2 = []
    for i, x in enumerate((-.030, .030)):
        D2.append(digit('dig%d' % i, .029, .044, .0080, m['red'], (x, yf + .009, cz - .006), root))
    gl = box('glass', (.128, .001, .060), m['glass'], r=0, loc=(0, yf + .0002, cz - .006)); gl['nocast'] = 1
    top = cz + H / 2 + .012; s0 = .182
    wires = [tube('w_red', [(-.052, y0 + .004, top), (-.055, y0 - .010, top + .045), (-.095, y0 + .010, top + .055), (-.090, .030, top + .050), (-.050, .030, s0 + .012), (-.050, .030, s0 - .004)], .0032, m['wr'], res=5),
             tube('w_blue', [(-.018, y0 + .004, top), (-.016, y0, top + .038), (.004, .040, top + .055), (-.0025, .030, s0 + .010), (-.0025, .030, s0 - .004)], .0026, m['wb'], res=5),
             tube('w_yel', [(.040, y0 + .004, top), (.045, y0 - .004, top + .030), (.066, .020, top + .040), (.045, .030, s0 + .012), (.045, .030, s0 - .004)], .0026, m['wy'], res=5)]
    L = give_attr(O + lamps)
    for o in L + [gl] + wires:
        o.parent = root
    for o in L:
        if o.name.startswith('lampb'):
            o['on'] = 1.
    root.location = BOMB; root.rotation_euler[2] = BOMB_ROT; root.scale = (BOMB_S,) * 3
    return dict(root=root, digits=D2, lamps=[o for o in L if o.name.startswith('lampb')], mats=m)


def stage(wall='teal', power=1.):
    """floor, two walls, light"""
    lo, hi = WALLS[wall]; wm = wall_mat(lo, hi); fm = floor_mat()
    plane('floor', 9, 8, fm, (0, -2.6, 0)); plane('wall', 9, 3.4, wm, (0, WALL_Y, 1.7), (pi / 2, 0, 0)); plane('wall_l', 8, 3.4, wm, (-2.4, -2.6, 1.7), (pi / 2, 0, pi / 2))
    sk = give_attr([grid_box('skirt', (7., .018, .11), M.paint('skirting', tuple(c * .30 for c in lo), wear=1.2, seed=40., dust=1.4), r=.004, step=.08, loc=(0, WALL_Y - .009, .055))], .06)
    return lights(power)


def socket(B=None, path=None):
    """wall box with one outlet, steel pipe, the plug and the cord of the bomb"""
    m = B['mats'] if B else {}; bl, st = m.get('black') or M.rubber('blk2', (.012, .012, .013)), m.get('steel') or M.metal('steel2', (.5, .48, .46), .32, 20.)
    gm = M.paint('box_grey', (.42, .44, .44), wear=1.1, seed=30.); pm = M.paint('pipe', (.34, .37, .38), wear=1.3, seed=33.); ivory = M.paint('outlet', (.72, .64, .50), wear=.4, seed=35., gloss=.4); O = []; s = SOCK
    O.append(grid_box('sbox', (.115, .050, .140), gm, r=.006, step=.010, loc=(s.x, s.y - .025, s.z))); O.append(grid_box('splate', (.127, .005, .152), st, r=.002, step=.010, loc=(s.x, s.y - .052, s.z)))
    O.append(turn('outlet', [(0, 0), (.030, 0), (.030, .004), (.0275, .006), (0, .006)], ivory, r=.0014, seg=64, axis='Y', loc=(s.x, s.y - .053, s.z), step=.003))
    for sz in (-1, 1):
        O.append(screw('scr', st, (s.x, s.y - .0547, s.z + sz * .062), (0, -1, 0), .0052))
    O.append(turn('conduit', [(.0145, 0), (.0145, 2.9)], pm, r=0, seg=32, loc=(s.x, s.y - .024, s.z + .06), step=.03)); O.append(turn('coup', [(.014, 0), (.0195, 0), (.0195, .022), (.0165, .027), (.0145, .027)], st, r=.001, seg=32, loc=(s.x, s.y - .024, s.z + .069)))
    O.append(turn('bplug', [(0, 0), (.0195, 0), (.0205, .005), (.0200, .024), (.0140, .036), (.0085, .043), (.0074, .062), (0, .062)], bl, r=.002, seg=40, axis='Y', loc=(s.x, s.y - .060, s.z), step=.004))
    give_attr(O, .06)
    if B:
        e = Vector((s.x, s.y - .122, s.z)); end = [(e.x + .10, e.y - .16, .0075), (e.x + .05, e.y - .04, .012), (e.x + .01, e.y - .07, .14), (e.x, e.y - .050, s.z - .015), tuple(e), (s.x, s.y - .10, s.z)]
        if path:
            tube('cord', [tuple(q) for q in path] + end, .0062, m['cord'], res=5); return
        W = B['root'].matrix_basis; b1, b2 = W @ Vector((.03, .085, .03)), W @ Vector((.045, .15, .004)); b2.z = .008; e = Vector((s.x, s.y - .122, s.z)); mid = b2.lerp(Vector((e.x, e.y, 0)), .5)
        tube('cord', [tuple(b1), tuple(b1.lerp(b2, .5)), tuple(b2), (mid.x + .16, mid.y - .16, .0075), (mid.x - .10, mid.y + .02, .0075), (mid.x + .10, mid.y + .22, .0075), (e.x + .06, e.y - .02, .010), (e.x + .01, e.y - .07, .14), (e.x, e.y - .050, s.z - .015), tuple(e), (s.x, s.y - .10, s.z)], .0062, m['cord'], res=5)


def crate(loc, rot, s=1.):
    """old wooden box (Poly Haven wooden_crate_01, CC0)"""
    old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=ROOT + '/src/wooden_crate_01/wooden_crate_01_1k.gltf'); new = [o for o in bpy.data.objects if o not in old]
    e = empty('crate', loc, (0, 0, rad(rot))); e.scale = (s,) * 3
    for o in new:
        if o.parent is None:
            o.parent = e
    return e


def build(wall='teal', power=1.):
    L = stage(wall, power); B = bomb(); socket(B, PATH); B['light'] = L; show(B, 10); return B


def lights(power=1.):
    """warm sun through a window on the left, cold sky light from the front right"""
    w = bpy.data.worlds.new('W'); w.use_nodes = True; bpy.context.scene.world = w; N = M.NT(w); g = N.n('TexCoord').outputs['Generated']
    e = N.n('TexEnvironment', {0: N.map(g, rot=(0, 0, rad(100)))}); e.image = bpy.data.images.load(SRC + 'industrial_workshop_foundry/industrial_workshop_foundry_1k.hdr', check_existing=True)
    b = N.n('Background', {0: N.mix(1., e.outputs[0], (.80, .92, 1.10), 'MULTIPLY'), 1: .55 * power}); N.n('OutputWorld', {0: b.outputs[0]})
    sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 5.5 * power; sun.color = (1., .80, .54); sun.angle = rad(1.4); so = bpy.data.objects.new('sun', sun); link(so); so.location = (-3.2, -4.2, 4.6); aim(so, (.1, .2, .9))
    a = area('sky', (3.2, -3.4, 2.7), (0, 0, .9), 2.4, 120 * power, (.50, .74, 1.)); r = area('rim', (-1.9, .75, 2.3), (0, 0, 1.2), .8, 60 * power, (1., .70, .42)); r2 = area('rim2', (1.7, .80, 2.2), (0, 0, 1.3), .7, 38 * power, (.45, .80, 1.))
    gl = area('clockglow', (.40, -.62, .50), (-.12, -.28, .34), .22, 5.5 * power, (1., .22, .07)); lw = area('low', (-1.5, -1.7, .75), (.0, -.15, .25), .9, 26 * power, (1., .74, .48)); rl = area('legrim', (-1.35, .55, .85), (-.05, .05, .25), .5, 30 * power, (1., .66, .34))
    return dict(sun=so, sky=a, rim=r, rim2=r2, glow=gl, low=lw, legrim=rl)
