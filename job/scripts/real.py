"""real.py -- wear and tear on top of the finished materials: shell head and hands, worker cloth"""
import bpy
import mats as M


def nt(m):
    N = M.NT.__new__(M.NT); N.t = m.node_tree; b = next(n for n in N.t.nodes if n.type == 'BSDF_PRINCIPLED'); bump = b.inputs['Normal'].links[0].from_node
    src = lambda s: s.links[0].from_socket if s.is_linked else s.default_value
    return N, b, bump, src


def shell(m, coord='Object', k=1., seams=True):
    """scuffs that can be seen from two metres, finger grease in the gloss, yellowed low parts, panel gaps"""
    N, b, bu, src = nt(m); p = N.n('TexCoord').outputs['Object'] if coord == 'Object' else N.attr(coord, out='Vector'); c = src(b.inputs['Base Color']); h = src(bu.inputs['Height']); ro = src(b.inputs['Roughness'])
    c = N.mix(1., c, (.86, .85, .83), 'MULTIPLY'); patch = N.noise(N.map(p, loc=(3.1, 1.7, .4)), 9., 5., .6); c = N.mix(N.mul(N.step(patch, .46, .70), .42 * k), c, (.50, .43, .33))
    s = None
    for r, sc, w, cut in (((.4, .9, .2), (5, 95, 95), .0105, .55), ((-.9, .3, .7), (90, 90, 4), .0095, .56), ((.2, -.6, 1.2), (110, 6, 110), .0090, .57)):
        q = N.noise(N.map(p, sc, r), 1., 2., .5); l = N.mul(N.step(N.m('ABSOLUTE', N.m('SUBTRACT', q, .5)), w, w * .35), N.step(N.noise(N.map(p, loc=(sc[1], 2, 0)), 16., 3.), cut, cut + .06)); s = l if s is None else N.m('MAXIMUM', s, l)
    c = N.mix(N.mul(s, .70 * k), c, (.17, .145, .12)); rub = N.mul(N.step(N.noise(N.map(p, (30, 30, 110), (.5, .3, .1)), 1., 5., .7), .57, .70), N.step(patch, .40, .56)); c = N.mix(N.mul(rub, .50 * k), c, (.23, .20, .17)); h = N.add(h, N.mul(s, -1.6), N.mul(rub, -.5))
    if seams:
        x, y, z = N.n('SeparateXYZ', {0: p}).outputs; a = N.m('ABSOLUTE', N.m('SUBTRACT', y, .022)); gap, soft = N.step(a, .0011, .0006), N.step(a, .0065, .0008); c = N.mix(N.mul(soft, .35), c, (.27, .22, .17)); c = N.mix(gap, c, (.020, .019, .019)); h = N.add(h, N.mul(gap, -7.))
    grease = N.noise(N.map(p, loc=(.6, 4., 2.)), 22., 5., .6); ro = N.add(N.mul(ro, .80), N.mul(N.step(grease, .42, .66), .20), N.mul(rub, .16)); N.put(b.inputs['Base Color'], c); N.put(b.inputs['Roughness'], ro); N.put(bu.inputs['Height'], h)


TWILL = .56                      # metres that one picture of the cloth covers (real .27: a little larger, so that the threads can be seen in the film)
def fabric():
    import os; h = os.path.dirname(os.path.abspath(__file__)); return next(q for q in (h + '/../src/ph/fabric_twill/', h + '/../assets/ph/fabric_twill/') if os.path.isdir(q))
def box(N, f, vec, data):
    im = bpy.data.images.load(f, check_existing=True); im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; o = N.n('TexImage', {0: vec}, image=im, projection='BOX', projection_blend=.25); return o.outputs[0]


def cloth(m):
    """the weave, small creases, sun-faded high places, oil and floor dust"""
    N, b, bu, src = nt(m); p = N.attr('rest', out='Vector'); x, y, z = N.n('SeparateXYZ', {0: p}).outputs; c = src(b.inputs['Base Color']); h = src(bu.inputs['Height'])
    c = N.mix(1., c, (.90, .86, .84), 'MULTIPLY'); mott = N.noise(p, 16., 7., .68); c = N.mix(N.mul(N.step(mott, .44, .70), .17), c, N.mix(1., c, (.50, .40, .36), 'MULTIPLY'))
    fade = N.mul(N.step(N.noise(p, 5.5, 5., .6), .50, .66), .13); c = N.mix(fade, c, (.72, .36, .17))
    a, d = N.noise(p, 9., 7., .74), N.noise(N.map(p, loc=(4, 2, 7)), 38., 6., .7); oil = N.mul(N.step(a, .585, .640), N.lin(d, .3, .7, .35, 1.)); c = N.mix(N.mul(oil, .66), c, (.055, .040, .032))
    dust = N.mul(N.step(z, .62, .30), N.step(N.noise(p, 13., 6., .7), .38, .66)); c = N.mix(N.mul(dust, .50), c, (.40, .33, .25))
    d_ = fabric(); tw = lambda q, x: box(N, d_ + 'twill_%s.jpg' % q, N.map(p, (1 / TWILL,) * 3), x)      # scanned work cloth (Poly Haven, CC0): threads in the colour and in the height
    g = N.n('RGBToBW', {0: tw('diff', False)}).outputs[0]; hh = N.n('RGBToBW', {0: tw('disp', True)}).outputs[0]; v = N.mul(N.lin(g, .045, .140, .76, 1.34), N.lin(hh, .28, .68, .74, 1.20)); c = N.mix(1., c, N.n('CombineColor', {0: v, 1: v, 2: v}).outputs[0], 'MULTIPLY'); th = N.noise(N.map(p, (520, 520, 90)), 1., 2., .5)
    cr = N.m('ABSOLUTE', N.m('SUBTRACT', N.noise(N.map(p, (1, 1, 1.9)), 27., 4., .55), .5)); h = N.add(h, N.mul(hh, 4.5), N.mul(th, .3), N.mul(N.step(cr, .0, .09), 4.2)); N.put(b.inputs['Base Color'], c); N.put(bu.inputs['Height'], h); N.put(b.inputs['Roughness'], N.add(src(b.inputs['Roughness']), N.mul(oil, -.28)))


def plates(m):
    """the head is built from plates: chin piece in darker plastic, a service flap with vents at the back"""
    N, b, bu, src = nt(m); p = N.n('TexCoord').outputs['Object']; x, y, z = N.n('SeparateXYZ', {0: p}).outputs; c = src(b.inputs['Base Color']); h = src(bu.inputs['Height']); A = lambda v: N.m('ABSOLUTE', v); sub = lambda a, q: N.m('SUBTRACT', a, q)
    j = N.add(N.add(z, .0560), N.mul(y, -.16)); chin = N.step(j, .0004, -.0004); c = N.mix(N.mul(chin, .92), c, N.mix(1., c, (.50, .51, .53), 'MULTIPLY')); gap = N.step(A(j), .0012, .0006); soft = N.step(A(j), .0060, .0008)
    back = N.step(y, .030, .032); q = N.m('MAXIMUM', sub(A(x), .034), sub(A(sub(z, .018)), .030)); g2 = N.mul(N.step(A(q), .0010, .0005), back); s2 = N.mul(N.step(A(q), .0050, .0008), back); slot = N.mul(N.mul(N.step(A(sub(N.m('FRACT', N.mul(N.add(z, .2), 95.)), .5)), .22, .17), N.step(A(x), .0235, .0225)), N.mul(N.step(A(sub(z, .018)), .0165, .0160), back))
    gap = N.m('MAXIMUM', N.m('MAXIMUM', gap, g2), slot); soft = N.m('MAXIMUM', soft, s2); c = N.mix(N.mul(soft, .45), c, (.20, .165, .13)); c = N.mix(gap, c, (.012, .012, .013)); N.put(b.inputs['Base Color'], c); N.put(bu.inputs['Height'], N.add(h, N.mul(gap, -8.)))


def joints(m):
    """machine hands: white plates on the back of every finger bone, black rubber at the joints and in the palm"""
    N, b, bu, src = nt(m); web = N.mul(N.m('POWER', N.m('MAXIMUM', N.m('SUBTRACT', N.attr('web'), .0125), 0.), 2.), 120.)
    for x in [x for x in N.t.nodes if x.type == 'MATH' and x.operation == 'ABSOLUTE' and x.inputs[0].is_linked and getattr(x.inputs[0].links[0].from_node, 'attribute_name', '') == 'seam']:      # the older thin line below ends in the same place
        to = [l.to_socket for l in x.outputs[0].links]; y = N.add(x.outputs[0], web); [N.put(q, y) for q in to]
    a = N.add(N.m('ABSOLUTE', N.attr('seam')), web); pa = N.attr('palm'); c = src(b.inputs['Base Color']); h = src(bu.inputs['Height']); r = src(b.inputs['Roughness']); p = N.attr('rest', out='Vector')
    band = N.step(a, .0030, .0026); edge = N.mul(N.step(a, .0042, .0030), N.step(a, .0020, .0028)); pad = N.step(pa, .36, .42); lip = N.mul(N.step(pa, .28, .35), N.step(pa, .46, .40)); rub = N.m('MAXIMUM', band, pad); grain = N.noise(p, 700., 3., .6); rib = N.m('SINE', N.mul(N.attr('seam'), 3800.))
    c = N.mix(rub, c, N.mix(grain, (.050, .051, .056), (.105, .107, .115))); c = N.mix(N.mul(N.m('MAXIMUM', edge, lip), .75), c, (.012, .012, .013)); N.put(b.inputs['Base Color'], c); N.put(b.inputs['Roughness'], N.fmix(rub, r, .62)); N.put(bu.inputs['Height'], N.add(N.add(h, N.mul(N.m('MAXIMUM', edge, lip), -7.)), N.add(N.mul(N.mul(band, rib), 1.6), N.mul(N.mul(pad, grain), 1.8))))


def screws(head):
    """countersunk screws where the plates meet"""
    import math, numpy as np, rb, head as HD
    from mathutils import Vector as V
    st, dk = M.metal('screw6', (.34, .35, .37), .34, 9.), M.paint('screwhole', (.02, .02, .022), wear=.1, seed=2.)
    D = [(math.sin(math.radians(a)), -.02, math.cos(math.radians(a))) for a in (-62, -24, 24, 62)] + [(s * .92, .62, -.62) for s in (-1, 1)] + [(s * .62, -.62, -.98) for s in (-1, 1)] + [(s * .43, 1., .62) for s in (-1, 1)] + [(s * .43, 1., -.18) for s in (-1, 1)]
    P = HD.egg(np.array(D)); e = 1e-3
    for d, q in zip(D, P):
        u = V(d).normalized(); t1 = u.orthogonal().normalized(); t2 = u.cross(t1); a, b = (V(HD.egg(np.array([tuple(u + t * e)]))[0]) - V(q) for t in (t1, t2)); n = a.cross(b).normalized(); n = n if n.dot(u) > 0 else -n
        for nm, L, m in (('scr_h', [(0, .0002), (.0052, .0002), (.0052, .0004), (0, .0005)], dk), ('scr_', [(0, .0004), (.0040, .0004), (.0036, .0013), (0, .0015)], st)): o = rb.lathe(nm, L, m, seg=20); o.parent = head; o.location = q; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = n.to_track_quat('Z', 'Y')
        s = rb.box('scr_s', (.0062, .0010, .0008), dk, r=0, parent=head); s.location = V(q) + n * .0013; s.rotation_mode = 'QUATERNION'; s.rotation_quaternion = n.to_track_quat('Z', 'Y')


def belt_(m):
    N = M.NT.__new__(M.NT); N.t = m.node_tree; return N, next(n for n in N.t.nodes if n.type == 'BSDF_PRINCIPLED'), None, lambda s: s.links[0].from_socket if s.is_linked else s.default_value


def bellows(o, m, pitch=.0105, deep=.0030):
    """the neck is a ribbed rubber boot, real rings in the mesh"""
    import numpy as np, bmesh, math
    me = o.data; bm = bmesh.new(); bm.from_mesh(me)
    for k in range(1, 48): z = -.074 + k * .003; g = bm.verts[:] + bm.edges[:] + bm.faces[:]; bmesh.ops.bisect_plane(bm, geom=g, plane_co=(0, 0, z), plane_no=(0, 0, 1))
    for v in bm.verts:
        q = math.hypot(v.co.x, v.co.y)
        if q > .03: d = deep * (.5 - .5 * math.cos(2 * math.pi * v.co.z / pitch)); v.co.x *= 1 - d / q; v.co.y *= 1 - d / q
    for f in bm.faces: f.smooth = True
    bm.to_mesh(me); bm.free(); me.update()


def thumb_band(me, po):
    """'web': distance from the thumb's middle joint, only on the faces that carry its band: the band ends round on the thumb and does not run into the palm"""
    import numpy as np
    at = me.attributes.new('web', 'FLOAT', 'CORNER'); S = me.attributes['seam'].data; out = np.zeros(len(at.data)); J = {k + s: np.array(po.R[k + s].translation) for k in ('thumb1', 'thumb2', 'thumb3') for s in ('.L', '.R')}; u = lambda v: v / np.linalg.norm(v)
    for p in me.polygons:
        s = '.L' if p.center.x > 0 else '.R'; a = J['thumb2' + s]; ax = u(u(J['thumb3' + s] - a) + u(a - J['thumb1' + s])); d = np.array([me.vertices[v].co for v in p.vertices]) - a; h = d @ ax
        if max(abs(h[i] - S[l].value) for i, l in enumerate(p.loop_indices)) < 2e-4: out[list(p.loop_indices)] = np.linalg.norm(d, axis=1)
    at.data.foreach_set('value', out); print('thumb band faces', int((out > 0).sum() // 4))


def go(X, head, po):
    import numpy as np
    me = X['hands'].data; at = me.attributes.new('palm', 'FLOAT', 'POINT'); at.data.foreach_set('value', [float(v.normal.dot(po.p0['L' if v.co.x > 0 else 'R'])) for v in me.vertices])
    thumb_band(me, po)
    shell(head.data.materials[0]); plates(head.data.materials[0]); shell(X['hands'].data.materials[0], 'rest', .8, False); joints(X['hands'].data.materials[0]); cloth(X['cloth'].data.materials[0]); screws(head)
    m = M.rubber('neck6', (.026, .027, .030)); X['neck'].data.materials.clear(); X['neck'].data.materials.append(m); bellows(X['neck'], m)
    N, b, bu, src = nt(X['belt'].data.materials[0]) if any(l.from_node.type == 'BUMP' for l in next(n for n in X['belt'].data.materials[0].node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Normal'].links) else (*belt_(X['belt'].data.materials[0]),)
    c = src(b.inputs['Base Color']); l = N.n('RGBToBW', {0: c}).outputs[0]; N.put(b.inputs['Base Color'], N.mix(N.step(l, .11, .05), c, (.150, .078, .036)))      # black buckle -> brown leather
