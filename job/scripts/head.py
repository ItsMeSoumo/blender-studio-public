"""The robot head: a smooth egg without a face, a printed battery that shows the charge, flat ear caps. Local origin = head centre, front = -Y, metres.
Object properties on the head: level 0..1 (charge), blink 0..1 (light of the lit bars), dots 0..1 (three dots instead of the battery), dotp 0..3 (which dot is strong)."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import mats as M
import rb

SHELL = (.80, .765, .70)
POWER = 1.7
INK = (.018, .020, .024)


def hit(d, c, r):
    """distance from the origin to the ellipsoid (centre c, radii r) along the unit directions d"""
    d = d / r; o = -np.asarray(c) / r
    A = (d * d).sum(1); B = (d * o).sum(1); C = (o * o).sum() - 1
    return (-B + np.sqrt(np.maximum(B * B - A * C, 0))) / A


def egg(d):
    d = np.asarray(d, float); n = np.linalg.norm(d, axis=1, keepdims=True); d = d / n
    a = hit(d, np.array((0, .012, .026)), np.array((.0775, .0960, .0890)))      # skull
    b = hit(d, np.array((0, -.016, -.034)), np.array((.0630, .0730, .0840)))    # face and chin
    p = 14.
    return d * (((a ** p + b ** p) / 1.25) ** (1 / p))[:, None]


def head_mesh(cuts=36):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    X = np.array([v.co[:] for v in bm.verts]); X = np.tan(X * math.pi / 4); X = egg(X)
    for v, x in zip(bm.verts, X):
        v.co = x
    return bm


def shell_mat(name='shell', col=SHELL, face=False, seed=0., coord='Object', dirt=1.):
    """matte warm white shell with fine scratches, small marks and dirt; face=True adds the battery"""
    m, N = M.new(name, col)
    p0 = N.n('TexCoord').outputs['Object'] if coord == 'Object' else N.attr(coord, out='Vector')
    p = N.map(p0, loc=(seed, seed * .7, seed * .3))
    big, mid, fine = N.noise(p, 14., 5., .6), N.noise(p, 55., 6., .66), N.noise(p, 260., 4., .6)
    c = N.mix(N.mul(N.step(big, .38, .72), .45), col, (col[0] * .90, col[1] * .86, col[2] * .77))
    scr = None
    for r, s, w in (((.5, .3, .9), (12, 200, 200), .0065), ((-.7, .9, .2), (180, 180, 9), .0060), ((1.2, -.4, .5), (260, 14, 260), .0050)):
        q = N.noise(N.map(p, s, r), 1., 1., .5)
        line = N.mul(N.step(N.m('ABSOLUTE', N.m('SUBTRACT', q, .5)), w, w * .3), N.step(N.noise(N.map(p, loc=(s[0], 0, 0)), 20., 2.), .54, .64))
        scr = line if scr is None else N.m('MAXIMUM', scr, line)
    spot = N.mul(N.step(mid, .635, .69), N.step(big, .45, .58))              # small chips and marks
    smear = N.mul(N.step(N.noise(N.map(p, (9, 9, 26), (.3, .2, .4)), 1., 6., .68), .50, .74), .62 * dirt)
    ao = N.n('AmbientOcclusion', {'Distance': .022}, samples=6).outputs['AO']
    cor = N.mul(N.step(N.add(ao, N.mul(N.m('SUBTRACT', mid, .5), .5)), .88, .35), .85 * dirt)
    c = N.mix(N.mul(scr, .72), c, (.26, .22, .18)); c = N.mix(N.mul(spot, .60 * dirt), c, (.34, .28, .22)); c = N.mix(smear, c, (.52, .43, .32)); c = N.mix(cor, c, (.16, .115, .075))
    ro = N.add(N.lin(mid, .3, .7, .40, .54), N.mul(smear, .25), N.mul(scr, .1))
    h = N.add(N.mul(scr, -.6), N.mul(spot, -.5), N.mul(fine, .10), N.mul(mid, .10))
    kw = {}
    if face:
        s = N.n('SeparateXYZ', {0: p0}); x, y, z = s.outputs
        u = N.mul(N.m('ARCTAN2', x, N.m('SUBTRACT', .012, y)), .0775); v = N.m('SUBTRACT', z, FACE['z'])
        lvl, blink, dots, dotp = (N.attr(k, 'OBJECT') for k in ('level', 'blink', 'dots', 'dotp'))
        front = N.step(y, .0, -.01)
        sub = lambda a, b: N.m('SUBTRACT', a, b)

        def rrect(cx, hw, hh, r):
            qx, qy = sub(N.m('ABSOLUTE', sub(u, cx)), hw - r), sub(N.m('ABSOLUTE', v), hh - r)
            a, b = N.m('MAXIMUM', qx, 0.), N.m('MAXIMUM', qy, 0.)
            return sub(N.add(N.m('SQRT', N.add(N.mul(a, a), N.mul(b, b))), N.m('MINIMUM', N.m('MAXIMUM', qx, qy), 0.)), r)
        e = .00035; W, H, T, g = FACE['w'], FACE['h'], FACE['t'], FACE['gap']
        d = rrect(0., W, H, FACE['r'])
        ring = N.step(N.m('ABSOLUTE', N.add(d, T / 2)), T / 2 + e, T / 2 - e)
        nub = N.mul(N.step(rrect(W + .0045, .0032, H * .42, .0022), e, -e), 1.)
        batt = N.m('MAXIMUM', ring, nub)
        # inner bars: five cells, lit from the left
        iw, ih = W - T - g, H - T - g; cw = 2 * iw / 5
        un = N.m('DIVIDE', N.add(u, iw), cw)                      # 0..5
        fr = N.m('FRACT', un); gp = FACE['cg'] / cw / 2
        cell = N.mul(N.step(fr, gp - .02, gp + .02), N.step(fr, 1 - gp + .02, 1 - gp - .02))
        inside = N.step(rrect(0., iw, ih, .0016), e, -e)
        edge = N.m('MAXIMUM', N.mul(lvl, 5.), .72)
        lit = N.mul(inside, cell, N.step(sub(un, edge), .02, -.02))
        # soft light round the lit part, as if it shone through the shell
        cxl = N.add(N.mul(edge, cw / 2), -iw); hwl = N.mul(edge, cw / 2)
        qx, qy = N.m('MAXIMUM', sub(N.m('ABSOLUTE', sub(u, cxl)), hwl), 0.), N.m('MAXIMUM', sub(N.m('ABSOLUTE', v), ih), 0.)
        dl = N.m('SQRT', N.add(N.mul(qx, qx), N.mul(qy, qy)))
        halo = N.mul(N.m('EXPONENT', N.mul(dl, -75.)), .85)
        col3 = N.mix(N.step(lvl, .12, .35), (1., .004, .003), (1., .27, .002)); col3 = N.mix(N.step(lvl, .60, .90), col3, (.006, .72, .035))
        nd = N.inv(dots); batt = N.mul(batt, front); lit = N.mul(lit, nd, front); on = N.lin(blink, 0, 1, .06, 1.)
        dd = None                                                 # three equal dots inside the outline, one after the other strong
        for i in range(3):
            k = N.step(N.m('ABSOLUTE', sub(dotp, float(i))), 1.0, .1); du = sub(u, (i - 1) * .0265); q = sub(N.m('SQRT', N.add(N.mul(du, du), N.mul(v, v))), .0084)
            a = N.mul(N.step(q, e, -e), N.lin(k, 0, 1, .30, 1.)); dd = a if dd is None else N.m('MAXIMUM', dd, a)
        dd = N.mul(dd, dots, front)
        ink = N.m('MAXIMUM', batt, dd); worn = N.lin(N.step(fine, .30, .44), 0, 1, .90, 1.)
        c = N.mix(N.mul(ink, worn), c, INK); c = N.mix(lit, c, N.mix(on, (.16, .035, .03), col3))
        ro = N.fmix(N.m('MAXIMUM', ink, lit), ro, .34); h = N.add(h, N.mul(N.m('MAXIMUM', ink, lit), -.25))
        kw = dict(emit=col3, power=N.mul(N.add(N.mul(lit, POWER), N.mul(halo, nd, front, N.inv(batt))), on))
    N.out(N.pbr(col=c, rough=ro, normal=N.bump(h, .00022, .7), coat=.18, coat_rough=.28, sss=.06, sss_scale=.006, **kw))
    return m


FACE = dict(z=-.002, w=.0550, h=.0305, t=.0068, gap=.0036, r=.0105, cg=.0034)


def neck_prof():
    return [(.0, -.150), (.0660, -.150), (.0590, -.120), (.0555, -.095), (.0540, -.070), (.0520, -.050), (.040, -.046), (0, -.045)]


def build(ears=True):
    """returns dict(head, neck, objs); head parts are children of the empty 'head_ctl' at the head centre"""
    sh = shell_mat('shell_head', face=True); sn = shell_mat('shell_neck', seed=3.); gum = M.rubber('gum', (.020, .020, .022)); 
    h = rb.obj('head', head_mesh(), sh, angle=0)
    for k, v in dict(level=.01, blink=1., dots=0., dotp=0.).items():
        h[k] = v; h.id_properties_ui(k).update(min=0., max=3. if k == 'dotp' else 1.)
    out = [h]
    if ears:
        for s in (-1, 1):
            y, z = .012, -.006; x = float(egg([(s * .078, y, z)])[0][0]); 
            e = rb.lathe('ear', [(0, .0055), (.0125, .0055), (.0135, .0045), (.0150, .0045), (.0160, .0062), (.0215, .0052), (.0240, .0020), (.0246, -.010)], sn, seg=64, axis='X', r=.0012, n=4)
            e.data.transform(Matrix.Diagonal((s, 1, 1.12, 1))); 
            if s < 0:
                e.data.flip_normals()
            e.location = (x - s * .0005, y, z); e.rotation_euler = (0, 0, s * math.radians(-4)); e.parent = h; out.append(e)
    return dict(head=h, mats=(sh, sn, gum), objs=out)
