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


def cloth(m):
    """the weave, small creases, sun-faded high places, oil and floor dust"""
    N, b, bu, src = nt(m); p = N.attr('rest', out='Vector'); x, y, z = N.n('SeparateXYZ', {0: p}).outputs; c = src(b.inputs['Base Color']); h = src(bu.inputs['Height'])
    c = N.mix(1., c, (.90, .86, .84), 'MULTIPLY'); mott = N.noise(p, 16., 7., .68); c = N.mix(N.mul(N.step(mott, .44, .70), .34), c, N.mix(1., c, (.50, .40, .36), 'MULTIPLY'))
    fade = N.mul(N.step(N.noise(p, 5.5, 5., .6), .50, .66), .26); c = N.mix(fade, c, (.72, .36, .17))
    a, d = N.noise(p, 9., 7., .74), N.noise(N.map(p, loc=(4, 2, 7)), 38., 6., .7); oil = N.mul(N.step(a, .585, .640), N.lin(d, .3, .7, .35, 1.)); c = N.mix(N.mul(oil, .66), c, (.055, .040, .032))
    dust = N.mul(N.step(z, .62, .30), N.step(N.noise(p, 13., 6., .7), .38, .66)); c = N.mix(N.mul(dust, .50), c, (.40, .33, .25))
    w = N.m('MULTIPLY', N.m('SINE', N.mul(N.add(x, z), 2300.)), N.m('SINE', N.mul(N.add(N.m('SUBTRACT', z, x), y), 2300.))); th = N.noise(N.map(p, (520, 520, 90)), 1., 2., .5); c = N.mix(N.mul(N.lin(w, -1., 1., 0., 1.), .16), c, N.mix(1., c, (.45, .42, .40), 'MULTIPLY'))
    cr = N.m('ABSOLUTE', N.m('SUBTRACT', N.noise(N.map(p, (1, 1, 1.9)), 27., 4., .55), .5)); h = N.add(h, N.mul(w, .55), N.mul(th, .5), N.mul(N.step(cr, .0, .09), 4.2)); N.put(b.inputs['Base Color'], c); N.put(bu.inputs['Height'], h); N.put(b.inputs['Roughness'], N.add(src(b.inputs['Roughness']), N.mul(oil, -.28)))


def go(X, head):
    shell(head.data.materials[0]); shell(X['hands'].data.materials[0], 'rest', .8, False); cloth(X['cloth'].data.materials[0])
