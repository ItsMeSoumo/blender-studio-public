"""USS Scorpion (Skipjack class) + story props. Metres. X = along the ship, bow +X. -Y = camera side."""
import bpy, math, random, os
import numpy as np
from mathutils import Vector, Matrix, Euler
RING, SLIDE = -13.5, 15.2            # weak joint, 50 ft
TAU = 2 * math.pi
_P = [(-40.3,.45),(-39,.78),(-35.9,1.8),(-32,2.6),(-28.2,3.25),(-24.5,3.62),(-21,3.9),(-17,4.14),(-13.5,4.34),(-8,4.6),(-2.2,4.8),
      (3,4.9),(8.7,4.93),(14,4.87),(18.8,4.72),(23,4.4),(26.2,3.95),(29,3.4),(31.4,2.8),(33.3,2.12),(34.9,1.42),(35.9,.8),(36.4,0)]
_x = np.linspace(-40.3, 36.4, 1535); _q = np.interp(_x, [p[0] for p in _P], [p[1]**2 for p in _P])
_k = np.exp(-(np.arange(-40, 41)*.05)**2/(2*.9**2)); _k /= _k.sum()
_s = np.convolve(np.pad(_q, 40, mode='edge'), _k, 'valid'); _w = np.clip((36.4-_x)/3, 0, 1); _q = _s*_w + _q*(1-_w)
def R(x): return np.sqrt(np.maximum(np.interp(x, _x, _q), 0))

BLACK=(.036,.043,.052); RED=(.36,.030,.014); BRASS=(.72,.42,.13); GREEN=(.17,.30,.24); STEEL=(.27,.30,.34); CREAM=(.44,.41,.31)
BLUE=(.02,.16,1.); HOT=(1.,.012,.010)

class NT:
    def __init__(s, t): s.t = t; t.nodes.clear()
    def n(s, k, props=None, **i):
        d = s.t.nodes.new(k)
        for a, b in (props or {}).items(): setattr(d, a, b)
        for a, b in i.items(): s.set(d, int(a[1:]) if a[0] == '_' and a[1:].isdigit() else a.replace('_', ' '), b)
        return d
    def set(s, d, k, v):
        i = d.inputs[k]
        if isinstance(v, bpy.types.Node): v = v.outputs[0]
        if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, i)
        else: i.default_value = (*v, 1) if i.type == 'RGBA' and len(v) == 3 else v
    def m(s, op, a, b=0., c=None):
        d = s.n('ShaderNodeMath', {'operation': op}, _0=a, _1=b)
        if c is not None: s.set(d, 2, c)
        return d.outputs[0]
    def attr(s, name, kind='GEOMETRY', out='Fac'): return s.n('ShaderNodeAttribute', {'attribute_name': name, 'attribute_type': kind}).outputs[out]

def water_rgb(N, vec):
    """Ocean colour in a view direction: bright toward the surface, navy below; scene['deep'] 0..1 darkens it."""
    z = N.n('ShaderNodeSeparateXYZ', _0=vec).outputs[2]
    r = N.n('ShaderNodeValToRGB', _0=N.m('MULTIPLY_ADD', z, .5, .5)); e = r.color_ramp.elements
    e[0].position, e[0].color = .12, (.003,.022,.060,1); e[1].position, e[1].color = .95, (.13,.60,.84,1)
    for p, c in ((.40,(.010,.110,.235,1)), (.55,(.035,.290,.480,1)), (.74,(.055,.44,.71,1))): a = e.new(p); a.color = c
    d = N.attr('deep', 'VIEW_LAYER')
    fl = N.n('ShaderNodeVectorMath', {'operation': 'NORMALIZE'}, _0=N.n('ShaderNodeVectorMath', {'operation': 'MULTIPLY'}, _0=vec, _1=(1,1,.12)).outputs[0]).outputs[0]
    sh = N.m('SUBTRACT', N.n('ShaderNodeTexNoise', _0=fl, Scale=9., Detail=1.).outputs[0], .5)
    k = N.m('ADD', 1, N.m('MULTIPLY', sh, N.m('MULTIPLY', N.n('ShaderNodeMapRange', _0=z, _1=-.15, _2=.7).outputs[0], 1.0)))
    c = N.n('ShaderNodeVectorMath', {'operation': 'SCALE'}, _0=r.outputs[0]); N.set(c, 'Scale', k)
    return N.n('ShaderNodeMix', {'data_type': 'RGBA', 'blend_type': 'MULTIPLY'}, _0=d, _6=c.outputs[0], _7=(.22,.36,.55)).outputs[2]

def tex(N, f, vec, data=True, box=False):
    im = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tex', f), check_existing=True); im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    return N.n('ShaderNodeTexImage', {'image': im, 'projection': 'BOX', 'projection_blend': .15} if box else {'image': im}, Vector=vec).outputs[0]
def haze(N, sh, k=1/300):
    cam = N.n('ShaderNodeCameraData').outputs['View Distance']
    f = N.m('SUBTRACT', 1, N.m('EXPONENT', N.m('MULTIPLY', cam, -k)))
    f = N.m('MULTIPLY', f, N.n('ShaderNodeLightPath').outputs['Is Camera Ray'])
    inc = N.n('ShaderNodeVectorMath', {'operation': 'SCALE'}, _0=N.n('ShaderNodeNewGeometry').outputs['Incoming']); inc.inputs['Scale'].default_value = -1
    return N.n('ShaderNodeMixShader', _0=f, _1=sh, _2=N.n('ShaderNodeEmission', _0=water_rgb(N, inc.outputs[0])))

_M = {}
def mat(name, rough=.45, metal=0., kind=None, coat=0.):
    if name in _M: return _M[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; N = NT(m.node_tree); col = N.attr('Col', out='Color')
    if kind == 'glow':
        s = N.n('ShaderNodeEmission', _0=col, _1=N.m('MULTIPLY', N.attr('["glow"]', 'OBJECT'), 1.05))
        s = N.n('ShaderNodeMixShader', _0=N.m('MINIMUM', N.attr('["glow"]', 'OBJECT'), 1), _1=N.n('ShaderNodeBsdfTransparent'), _2=haze(N, s))
    elif kind == 'bubble':                         # air in water: clear in the middle, a silver mirror past the critical angle
        fr = N.n('ShaderNodeFresnel', IOR=.752); a = N.m('MINIMUM', N.m('MULTIPLY', fr.outputs[0], .92), 1)
        gl = N.n('ShaderNodeMixShader', _0=.42, _1=N.n('ShaderNodeBsdfAnisotropic', Color=(.86,.96,1.), Roughness=.05), _2=N.n('ShaderNodeEmission', _0=(.34,.66,.80), _1=.8))
        s = N.n('ShaderNodeMixShader', _0=a, _1=N.n('ShaderNodeBsdfTransparent', _0=(.95,.985,1)), _2=haze(N, gl))
    elif kind == 'foam':                           # micro-bubbles: they carry the colour of the water behind them, only rim and glint are bright
        inc = N.n('ShaderNodeVectorMath', {'operation': 'SCALE'}, _0=N.n('ShaderNodeNewGeometry').outputs['Incoming']); inc.inputs['Scale'].default_value = -1
        fr = N.n('ShaderNodeLayerWeight', Blend=.5).outputs['Facing']; c = N.n('ShaderNodeMix', {'data_type': 'RGBA'}, _0=N.m('MULTIPLY_ADD', N.m('POWER', fr, 1.7), .82, .12), _6=N.n('ShaderNodeMix', {'data_type': 'RGBA'}, _0=.30, _6=water_rgb(N, inc.outputs[0]), _7=(.40,.72,.85,1)).outputs[2], _7=(.80,.94,1.,1)).outputs[2]
        s = haze(N, N.n('ShaderNodeMixShader', _0=N.m('MULTIPLY_ADD', N.m('POWER', fr, 3.), .45, .10), _1=N.n('ShaderNodeEmission', _0=c, _1=.95), _2=N.n('ShaderNodeBsdfAnisotropic', Color=(.9,.97,1.), Roughness=.12)))
    elif kind == 'spray':
        fr = N.n('ShaderNodeLayerWeight', Blend=.5).outputs['Facing']; c = N.n('ShaderNodeMix', {'data_type': 'RGBA'}, _0=N.m('POWER', fr, 1.3), _6=(.42,.70,.80,1), _7=(.92,.98,1.,1)).outputs[2]
        s = haze(N, N.n('ShaderNodeBsdfPrincipled', Base_Color=c, Roughness=.12, Emission_Color=c, Emission_Strength=.42))
    elif kind == 'mist':                           # cavitation haze: soft, torn wisps
        fr = N.m('SUBTRACT', 1, N.n('ShaderNodeLayerWeight', Blend=.5).outputs['Facing']); ns = N.n('ShaderNodeTexNoise', _0=N.n('ShaderNodeNewGeometry').outputs['Position'], Scale=.95, Detail=6., Roughness=.70, Distortion=1.4)
        a = N.m('MULTIPLY', N.m('MULTIPLY', N.m('POWER', fr, 2.2), N.n('ShaderNodeMapRange', _0=ns.outputs[0], _1=.40, _2=.80).outputs[0]), .24)
        s = N.n('ShaderNodeMixShader', _0=a, _1=N.n('ShaderNodeBsdfTransparent'), _2=N.n('ShaderNodeEmission', _0=(.50,.80,.92), _1=.80))
    elif kind == 'xray':                           # frames through the plate: the near half brighter than the far half
        g = N.n('ShaderNodeNewGeometry'); f_ = N.n('ShaderNodeVectorMath', {'operation': 'DOT_PRODUCT'}, _0=N.n('ShaderNodeVectorMath', {'operation': 'NORMALIZE'}, _0=N.n('ShaderNodeVectorMath', {'operation': 'MULTIPLY'}, _0=g.outputs['Position'], _1=(0, 1, 1)).outputs[0]).outputs[0], _1=g.outputs['Incoming']).outputs['Value']
        s = N.n('ShaderNodeEmission', _0=(.10,.52,.86), _1=N.m('MULTIPLY', N.attr('["glow"]', 'OBJECT'), N.n('ShaderNodeMapRange', _0=f_, _1=-.6, _2=.7, _3=.10, _4=1.).outputs[0]))
        s = N.n('ShaderNodeMixShader', _0=N.m('MINIMUM', N.m('MULTIPLY', N.attr('["glow"]', 'OBJECT'), 1.4), 1), _1=N.n('ShaderNodeBsdfTransparent'), _2=haze(N, s))
    elif kind == 'screen':                         # old picture tube: a flip-book of black and white film frames behind curved glass
        uv = N.n('ShaderNodeSeparateXYZ', _0=N.attr('P0', out='Vector')); fr = N.attr('["fr"]', 'OBJECT'); row = N.m('FLOOR', N.m('DIVIDE', fr, 7.)); cl = N.m('SUBTRACT', fr, N.m('MULTIPLY', row, 7.))
        q = N.n('ShaderNodeCombineXYZ', _0=N.m('DIVIDE', N.m('ADD', uv.outputs[0], cl), 7.), _1=N.m('DIVIDE', N.m('ADD', uv.outputs[1], N.m('SUBTRACT', 3., row)), 4.))
        s = N.n('ShaderNodeEmission', _0=tex(N, 'tv_film.jpg', q.outputs[0], False), _1=N.m('MULTIPLY', N.attr('["glow"]', 'OBJECT'), 1.55)); s = N.n('ShaderNodeMixShader', _0=N.m('MULTIPLY', N.n('ShaderNodeFresnel', IOR=1.45).outputs[0], N.attr('["gloss"]', 'OBJECT')), _1=s, _2=N.n('ShaderNodeBsdfAnisotropic', Color=(.9,.9,.9), Roughness=.06))
    elif kind == 'arrow':
        g = N.m('MINIMUM', N.attr('["glow"]', 'OBJECT'), 1); s = N.n('ShaderNodeBsdfPrincipled', Base_Color=(.70,.90,1.), Roughness=.25, Coat_Weight=.6, Emission_Color=(.42,.80,1.), Emission_Strength=.42)
        s = N.n('ShaderNodeMixShader', _0=g, _1=N.n('ShaderNodeBsdfTransparent'), _2=haze(N, s))
    elif kind == 'water':
        fr = N.n('ShaderNodeLayerWeight', Blend=.35).outputs['Facing']; rp = N.n('ShaderNodeBump', Strength=.75, Distance=.1, Height=N.n('ShaderNodeTexNoise', {'noise_dimensions': '4D'}, W=N.m('MULTIPLY', N.attr('tm', 'VIEW_LAYER'), 5), Scale=1.6, Detail=2.).outputs[0]).outputs[0]
        ch = N.n('ShaderNodeTexNoise', {'noise_dimensions': '4D'}, W=N.m('MULTIPLY', N.attr('tm', 'VIEW_LAYER'), 7), Scale=.60, Detail=6., Roughness=.68, Distortion=1.8); N.set(ch, 'Vector', N.n('ShaderNodeTexCoord').outputs['Object']); chn = N.n('ShaderNodeMapRange', _0=ch.outputs[0], _1=.34, _2=.70).outputs[0]
        dp = N.n('ShaderNodeMapRange', _0=N.m('SUBTRACT', N.attr('["lv"]', 'OBJECT'), N.n('ShaderNodeSeparateXYZ', _0=N.n('ShaderNodeTexCoord').outputs['Object']).outputs[2]), _1=0., _2=5.).outputs[0]
        cl = N.n('ShaderNodeMix', {'data_type': 'RGBA'}, _0=chn, _6=(.006,.15,.27,1), _7=(.018,.29,.41,1)).outputs[2]
        s = N.n('ShaderNodeMixShader', _0=N.m('MINIMUM', N.m('ADD', N.m('MULTIPLY_ADD', fr, .22, .16), N.m('ADD', N.m('MULTIPLY', chn, .13), N.m('MULTIPLY', dp, .26))), .86), _1=N.n('ShaderNodeBsdfTransparent', _0=(.30,.70,.84)), _2=N.n('ShaderNodeBsdfPrincipled', Base_Color=cl, Roughness=.05, Normal=rp, Emission_Color=cl, Emission_Strength=.62))
        lz = N.m('SUBTRACT', N.attr('["lv"]', 'OBJECT'), N.n('ShaderNodeSeparateXYZ', _0=N.n('ShaderNodeTexCoord').outputs['Object']).outputs[2]); sd = N.m('LESS_THAN', N.n('ShaderNodeSeparateXYZ', _0=N.n('ShaderNodeNewGeometry').outputs['True Normal']).outputs[2], .7)
        ln = N.m('MULTIPLY', sd, N.m('LESS_THAN', lz, N.m('MULTIPLY_ADD', N.n('ShaderNodeTexNoise', _0=N.n('ShaderNodeTexCoord').outputs['Object'], Scale=5.5, Detail=5., Roughness=.7).outputs[0], .34, -.115)))
        s = N.n('ShaderNodeMixShader', _0=N.m('MULTIPLY', ln, .62), _1=s, _2=N.n('ShaderNodeEmission', _0=(.55,.86,.96), _1=.72))
    else:
        o = N.n('ShaderNodeTexCoord').outputs['Object']; b = N.n('ShaderNodeBsdfPrincipled', Roughness=rough, Metallic=metal, Coat_Weight=coat, Coat_Roughness=.12)
        if kind == 'hull':                         # worn riveted plates (Poly Haven CC0), wrapped round the hull at rest, so dents carry them along
            P0 = N.attr('P0', out='Vector'); q = N.n('ShaderNodeSeparateXYZ', _0=P0); x = q.outputs[2]; deep = N.attr('deep', 'VIEW_LAYER')
            fine = N.n('ShaderNodeVectorMath', {'operation': 'SCALE'}, _0=P0); near = N.m('LESS_THAN', N.n('ShaderNodeCameraData').outputs['View Distance'], .8); N.set(fine, 'Scale', N.m('MULTIPLY_ADD', near, 105., 7.3))      # real scratches again when the lens is a hand's width away
            dif = N.n('ShaderNodeHueSaturation', Saturation=.55, Value=3.1, Color=tex(N, 'metal_plate_02_diff_2k.jpg', P0, False)); scr = tex(N, 'green_metal_rust_disp_2k.jpg', fine.outputs[0])
            c = N.n('ShaderNodeMix', {'data_type': 'RGBA', 'blend_type': 'MULTIPLY'}, _0=1., _6=col, _7=dif).outputs[2]
            rg = tex(N, 'metal_plate_02_rough_2k.jpg', N.n('ShaderNodeMix', {'data_type': 'VECTOR'}, _0=near, _4=P0, _5=fine.outputs[0]).outputs[1]); chip = N.n('ShaderNodeMapRange', _0=rg, _1=.86, _2=.98).outputs[0]                          # chipped spots show bare steel
            mid = N.n('ShaderNodeMapRange', _0=N.n('ShaderNodeCameraData').outputs['View Distance'], _1=4.5, _2=1.2).outputs[0]; mv = N.n('ShaderNodeVectorMath', {'operation': 'SCALE'}, _0=P0); mv.inputs['Scale'].default_value = 34.; mt = tex(N, 'green_metal_rust_disp_2k.jpg', mv.outputs[0])
            c = N.n('ShaderNodeVectorMath', {'operation': 'SCALE'}, _0=c); N.set(c, 'Scale', N.m('ADD', 1, N.m('MULTIPLY', mid, N.m('MULTIPLY_ADD', mt, 2.4, -1.2)))); c = c.outputs[0]      # a middle size of wear for the metres in between
            torn = N.m('MULTIPLY', N.attr('["torn"]', 'OBJECT'), N.n('ShaderNodeMapRange', _0=N.m('ABSOLUTE', N.m('SUBTRACT', x, RING)), _1=.42, _2=.04).outputs[0])
            crk = N.n('ShaderNodeTexVoronoi', {'feature': 'DISTANCE_TO_EDGE'}, Scale=5.2, Randomness=1.); N.set(crk, 'Vector', N.n('ShaderNodeVectorMath', {'operation': 'MULTIPLY'}, _0=P0, _1=(5., 2.2, 0)).outputs[0])
            far_ = N.n('ShaderNodeMapRange', _0=N.m('ABSOLUTE', N.m('SUBTRACT', x, RING)), _1=2.6, _2=.2).outputs[0]; crack = N.m('MULTIPLY', N.attr('["torn"]', 'OBJECT'), N.m('LESS_THAN', crk.outputs['Distance'], N.m('MULTIPLY', far_, .040)))
            c = N.n('ShaderNodeMix', {'data_type': 'RGBA'}, _0=N.m('MAXIMUM', N.m('MULTIPLY', chip, N.m('MULTIPLY_ADD', near, .35, .16)), torn), _6=c, _7=(.15,.145,.14,1)).outputs[2]; c = N.n('ShaderNodeMix', {'data_type': 'RGBA'}, _0=crack, _6=c, _7=(.004,.005,.006,1)).outputs[2]
            fo = N.n('ShaderNodeSeparateXYZ', _0=N.attr('fold', out='Vector')); ta, tb = (N.m('MULTIPLY', N.m('PINGPONG', fo.outputs[i], .5), 2) for i in (0, 1)); fh = N.m('MINIMUM', ta, tb); tw = N.m('MULTIPLY', fo.outputs[2], N.attr('["torn"]', 'OBJECT'))
            uv_ = N.n('ShaderNodeVectorMath', {'operation': 'MULTIPLY'}, _0=P0, _1=(1, 1, 0)).outputs[0]; n1 = N.n('ShaderNodeTexNoise', Scale=30., Detail=6., Roughness=.75); N.set(n1, 'Vector', uv_); n2 = N.n('ShaderNodeTexNoise', Scale=9., Detail=3., Roughness=.6); N.set(n2, 'Vector', uv_); br = N.n('ShaderNodeMapRange', _0=n2.outputs[0], _1=.47, _2=.62).outputs[0]
            ridge = N.m('MULTIPLY', tw, N.m('MULTIPLY', N.m('MULTIPLY_ADD', br, .80, .08), N.n('ShaderNodeMapRange', _0=N.m('MULTIPLY_ADD', N.m('SUBTRACT', n1.outputs[0], .5), .30, fh), _1=.045, _2=.012).outputs[0])); vall = N.m('MULTIPLY', tw, N.n('ShaderNodeMapRange', _0=N.m('ABSOLUTE', N.m('SUBTRACT', ta, tb)), _1=.09, _2=.0).outputs[0])
            flake = N.m('MULTIPLY', tw, N.n('ShaderNodeMapRange', _0=N.m('ADD', n1.outputs[0], N.m('MULTIPLY', N.m('SUBTRACT', .25, fh), .20)), _1=.64, _2=.67).outputs[0]); bare = N.m('MAXIMUM', ridge, N.m('MULTIPLY', flake, .8))
            split = N.m('MULTIPLY', N.m('GREATER_THAN', tw, .35), N.m('LESS_THAN', fh, N.m('MULTIPLY', N.m('SUBTRACT', n2.outputs[0], .575), .42)))
            c = N.n('ShaderNodeMix', {'data_type': 'RGBA'}, _0=N.m('MULTIPLY', vall, .55), _6=c, _7=(.012,.014,.017,1)).outputs[2]; c = N.n('ShaderNodeMix', {'data_type': 'RGBA'}, _0=bare, _6=c, _7=(.15,.155,.16,1)).outputs[2]; c = N.n('ShaderNodeMix', {'data_type': 'RGBA'}, _0=split, _6=c, _7=(.002,.002,.003,1)).outputs[2]
            v = N.n('ShaderNodeTexNoise', {'noise_dimensions': '4D'}, Scale=.62, Detail=1., W=N.attr('tm', 'VIEW_LAYER')); N.set(v, 'Vector', N.n('ShaderNodeVectorMath', {'operation': 'MULTIPLY'}, _0=o, _1=(1,1,.3)).outputs[0])
            web = N.m('POWER', N.m('SUBTRACT', 1, N.m('ABSOLUTE', N.m('MULTIPLY_ADD', v.outputs[0], 2, -1))), 12.)       # thin moving light lines
            up = N.n('ShaderNodeSeparateXYZ', _0=N.n('ShaderNodeNewGeometry').outputs['Normal']).outputs[2]
            cau = N.m('MULTIPLY', N.m('MULTIPLY', web, N.m('MAXIMUM', up, 0)), N.m('MULTIPLY', N.m('SUBTRACT', 1, deep), 2.6))
            k = N.n('ShaderNodeVectorMath', {'operation': 'SCALE'}, _0=c); N.set(k, 'Scale', N.m('ADD', 1, cau)); N.set(b, 'Base Color', k.outputs[0])
            N.set(b, 'Roughness', N.m('ADD', N.m('MULTIPLY_ADD', rg, .42, .10), N.m('MULTIPLY', tw, N.m('MULTIPLY_ADD', bare, -.08, .17)))); N.set(b, 'Metallic', N.m('MULTIPLY', N.m('SUBTRACT', 1, split), N.m('MAXIMUM', N.m('MULTIPLY_ADD', torn, .35, .22), N.m('MULTIPLY', bare, .85)))); N.set(b, 'Coat Weight', N.m('MULTIPLY', coat, N.m('SUBTRACT', 1, tw)))
            micro = N.n('ShaderNodeTexNoise', _0=o, Scale=260., Detail=2.).outputs[0]
            h = N.m('ADD', N.m('MULTIPLY', tex(N, 'metal_plate_02_disp_2k.jpg', P0), .060), N.m('ADD', N.m('MULTIPLY', scr, N.m('MULTIPLY_ADD', near, -.0054, .006)), N.m('ADD', N.m('MULTIPLY', N.m('MULTIPLY', mt, mid), .0012), N.m('ADD', N.m('MULTIPLY', micro, .00007), N.m('ADD', N.m('MULTIPLY', bare, -.0016), N.m('MULTIPLY', split, -.03))))))
            N.set(b, 'Normal', N.n('ShaderNodeBump', Strength=.9, Distance=1., Height=h).outputs[0])
            heat = N.m('MULTIPLY', N.attr('["heat"]', 'OBJECT'), N.m('EXPONENT', N.m('MULTIPLY', N.m('POWER', N.m('ABSOLUTE', N.m('SUBTRACT', x, RING)), 1.3), -3.1)))
            N.set(b, 'Emission Color', (*HOT, 1)); N.set(b, 'Emission Strength', N.m('MULTIPLY', heat, 1.35))
        elif kind == 'paint':
            uv = N.n('ShaderNodeVectorMath', {'operation': 'SCALE'}, _0=o); uv.inputs['Scale'].default_value = .30
            c = N.n('ShaderNodeMix', {'data_type': 'RGBA', 'blend_type': 'MULTIPLY'}, _0=.85, _6=col, _7=N.n('ShaderNodeHueSaturation', Saturation=.6, Value=3.0, Color=tex(N, 'metal_plate_02_diff_2k.jpg', uv, False, True))).outputs[2]
            N.set(b, 'Base Color', c); N.set(b, 'Roughness', N.m('MULTIPLY_ADD', tex(N, 'metal_plate_02_rough_2k.jpg', uv, box=True), .55, .10)); N.set(b, 'Normal', N.n('ShaderNodeBump', Strength=.5, Distance=1., Height=N.m('MULTIPLY', tex(N, 'metal_plate_02_disp_2k.jpg', uv, box=True), .012)).outputs[0])
        elif kind in ('wood', 'wall'):
            uv = N.n('ShaderNodeVectorMath', {'operation': 'SCALE'}, _0=o); uv.inputs['Scale'].default_value = 1.35 if kind == 'wood' else 1.9; im_ = tex(N, 'walnut_1k.jpg' if kind == 'wood' else 'wall_60s.jpg', uv, False, True)
            N.set(b, 'Base Color', N.n('ShaderNodeMix', {'data_type': 'RGBA', 'blend_type': 'MULTIPLY'}, _0=1., _6=col, _7=N.n('ShaderNodeHueSaturation', Saturation=1.15 if kind == 'wood' else .9, Value=2.0 if kind == 'wood' else .9, Color=im_)).outputs[2])
        elif kind == 'leather':
            uv = N.n('ShaderNodeVectorMath', {'operation': 'SCALE'}, _0=N.attr('P0', out='Vector')); uv.inputs['Scale'].default_value = 2.6; c = N.n('ShaderNodeMix', {'data_type': 'RGBA', 'blend_type': 'MULTIPLY'}, _0=1., _6=col, _7=N.n('ShaderNodeHueSaturation', Saturation=.9, Value=3.2, Color=tex(N, 'brown_leather_albedo_1k.jpg', uv, False))).outputs[2]
            N.set(b, 'Base Color', c); N.set(b, 'Normal', N.n('ShaderNodeBump', Strength=.8, Distance=1., Height=N.m('MULTIPLY', tex(N, 'brown_leather_disp_1k.jpg', uv), .06)).outputs[0])
        elif kind == 'stamp':
            q = N.n('ShaderNodeSeparateXYZ', _0=o); uv = N.n('ShaderNodeCombineXYZ', _0=N.m('MULTIPLY_ADD', q.outputs[0], 1/22., .5), _1=N.m('MULTIPLY_ADD', q.outputs[1], 1/26., .5)); im_ = tex(N, 'stamp_6c.png', uv.outputs[0], False)
            N.set(b, 'Base Color', N.n('ShaderNodeHueSaturation', Value=.62, Color=im_)); N.set(b, 'Normal', N.n('ShaderNodeBump', Strength=.5, Distance=1., Height=N.m('MULTIPLY', N.n('ShaderNodeTexNoise', _0=o, Scale=2.6, Detail=3.).outputs[0], .000012)).outputs[0])
        elif kind == 'brass':
            uv = N.n('ShaderNodeVectorMath', {'operation': 'SCALE'}, _0=N.attr('P0', out='Vector')); uv.inputs['Scale'].default_value = 1.7; rg = tex(N, 'metal_plate_02_rough_2k.jpg', uv)
            N.set(b, 'Base Color', N.n('ShaderNodeMix', {'data_type': 'RGBA', 'blend_type': 'MULTIPLY'}, _0=N.m('MULTIPLY', N.m('SUBTRACT', 1, rg), .9), _6=col, _7=(.35,.22,.10,1)).outputs[2]); N.set(b, 'Roughness', N.m('MULTIPLY_ADD', rg, .30, .06))
        else: N.set(b, 'Base Color', col)
        s = haze(N, b)
        if kind == 'hull':
            fr = N.n('ShaderNodeLayerWeight', Blend=.18).outputs['Facing']
            gl = N.n('ShaderNodeMixShader', _0=N.m('MULTIPLY_ADD', N.m('POWER', fr, 3.6), .70, .012), _1=N.n('ShaderNodeBsdfTransparent'), _2=N.n('ShaderNodeEmission', _0=(.25,.72,1.), _1=1.1))
            peek = N.m('MULTIPLY', N.m('MULTIPLY', N.attr('["peek"]', 'OBJECT'), N.m('GREATER_THAN', N.n('ShaderNodeVectorMath', {'operation': 'DOT_PRODUCT'}, _0=N.n('ShaderNodeVectorMath', {'operation': 'NORMALIZE'}, _0=N.n('ShaderNodeVectorMath', {'operation': 'MULTIPLY'}, _0=N.n('ShaderNodeNewGeometry').outputs['Position'], _1=(0, 1, 1)).outputs[0]).outputs[0], _1=N.n('ShaderNodeNewGeometry').outputs['Incoming']).outputs['Value'], .02)), N.m('MULTIPLY', N.n('ShaderNodeMapRange', _0=x, _1=-34., _2=-29.).outputs[0], N.n('ShaderNodeMapRange', _0=x, _1=RING-.25, _2=RING-.9).outputs[0]))
            s = N.n('ShaderNodeMixShader', _0=N.m('MAXIMUM', N.attr('["glass"]', 'OBJECT'), N.m('MULTIPLY', peek, .93)), _1=s, _2=gl)
    N.n('ShaderNodeOutputMaterial', _0=s); _M[name] = m; return m

def mesh(name, V, F, col, m, parent=None, smooth=True, angle=.6, p0=None, **props):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], F); me.update()
    a = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT'); c = np.asarray(col, np.float32)
    c = np.tile(c, (len(V), 1)) if c.ndim == 1 else c
    a.data.foreach_set('color', np.hstack([c, np.ones((len(V), 1), np.float32)]).ravel())
    q = np.asarray([tuple(v) for v in V], np.float32).reshape(-1, 3); q = np.stack([(q[:,2]+.7*q[:,1])/10.26, q[:,0]/10.26, q[:,0]], -1) if p0 is None else p0
    me.attributes.new('P0', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', q.astype(np.float32).ravel())
    if smooth: me.polygons.foreach_set('use_smooth', [True]*len(F)); me.set_sharp_from_angle(angle=angle)
    me.materials.append(m); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    if parent: o.parent = parent
    for k, v in props.items(): o[k] = float(v)
    return o
def empty(name, loc=(0,0,0), parent=None):
    o = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(o); o.location = loc; o.parent = parent; return o
class Soup:                                       # merge many primitives into one mesh
    def __init__(s): s.V, s.F, s.C = [], [], []
    def add(s, V, F, c): n = len(s.V); s.V += [tuple(v) for v in V]; s.F += [tuple(i+n for i in f) for f in F]; s.C += [c]*len(V)
    def box(s, c, d, col, M=None):
        V = [Vector((c[0]+a*d[0]/2, c[1]+b*d[1]/2, c[2]+e*d[2]/2)) for a in (-1,1) for b in (-1,1) for e in (-1,1)]
        s.add([M@v for v in V] if M else V, [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)], col)
    def cyl(s, a, b, r, col, n=14, r2=None):
        a, b = Vector(a), Vector(b); d = (b-a).normalized(); u = d.orthogonal().normalized(); w = d.cross(u); r2 = r if r2 is None else r2
        V = [p+(u*math.cos(TAU*i/n)+w*math.sin(TAU*i/n))*q for p, q in ((a, r), (b, r2)) for i in range(n)]
        s.add(V, [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)]+[tuple(range(n))[::-1], tuple(range(n, 2*n))], col)
    def obj(s, name, m, parent=None, bevel=0, **k):
        o = mesh(name, s.V, s.F, s.C, m, parent, **k)
        if bevel: b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = 2; b.limit_method = 'ANGLE'
        return o

def two_tone(z): return np.where((z > 0)[:, None], np.array(BLACK), np.array(RED))
def shell(name, x0, x1, t0, t1, parent, nx, nt, thick=.09, bias=0):
    xs = np.linspace(x0, x1, nx)
    if bias > 0: xs = x0+(x1-x0)*np.linspace(0, 1, nx)**bias       # finer mesh where the plate tears
    if bias < 0: xs = x1-(x1-x0)*np.linspace(1, 0, nx)**-bias
    if x1 > 36: xs = x0+(x1-x0)*np.sin(np.linspace(0, math.pi/2, nx))
    th = np.linspace(t0, t1, nt); X, T = np.meshgrid(xs, th, indexing='ij'); r = R(X)
    V = np.stack([X, -r*np.sin(T), r*np.cos(T)], -1).reshape(-1, 3)
    F = [(i*nt+j, i*nt+j+1, (i+1)*nt+j+1, (i+1)*nt+j) for i in range(nx-1) for j in range(nt-1)]
    o = mesh(name, V, F, two_tone(V[:, 2]-.001), mat('hull', .46, .15, 'hull', .12), parent, glass=0, heat=0, torn=0, peek=0, p0=np.stack([T.ravel()/TAU*3, X.ravel()/10.26, X.ravel()], -1))
    cnt = np.zeros(len(o.data.edges), int); li = np.empty(len(o.data.loops), int); o.data.loops.foreach_get('edge_index', li); np.add.at(cnt, li, 1)
    for e in np.nonzero(cnt == 1)[0]: o.data.edges[int(e)].use_edge_sharp = True          # clean plate edges, no shading groove
    s = o.modifiers.new('ply', 'SOLIDIFY'); s.thickness = thick; s.offset = -1; return o
def key_shape(o, name, fn):
    if not o.data.shape_keys: o.shape_key_add(name='Basis')
    k = o.shape_key_add(name=name); co = np.empty(len(o.data.vertices)*3, np.float32); o.data.vertices.foreach_get('co', co)
    k.data.foreach_set('co', fn(co.reshape(-1, 3).copy()).astype(np.float32).ravel()); k.value = 0; return k
def noop(): pass
def tri(u): return 2*np.abs(u-np.floor(u+.5))
def knots(seed, n, lo, hi, alt=0.):                # closed, irregular, straight-sided profile round the hull: steel folds in flats and creases, not in waves
    g = np.random.default_rng(seed); a = (np.arange(n)+g.uniform(-.32, .32, n))/n*TAU; v = g.uniform(lo, hi, n)
    if alt: v[::2] = lo+(v[::2]-lo)*(1-alt); v[1::2] = hi-(hi-v[1::2])*(1-alt)
    return lambda t: np.interp(np.mod(t, TAU), np.r_[a[-1]-TAU, a, a[0]+TAU], np.r_[v[-1], v, v[0]])
def diamond(x, t, p, n): return np.minimum(tri(x/p+n*t/TAU), tri(x/p-n*t/TAU))      # the diamond pattern in which a thin cylinder really buckles
def lobes(t): return .5*np.sin(5*t+.7)+.3*np.sin(9*t+2.1)+.2*np.sin(17*t+.3)

def fin(S, root, tip, z0, z1, thick, col, axis='z', n=18):
    """Tapered foil. root/tip = (x_aft, x_fwd); axis z (vertical) or y."""
    V = []; prof = [(math.cos(TAU*i/n), math.sin(TAU*i/n)) for i in range(n)]
    for (a, b), h, tk in ((root, z0, thick), (tip, z1, thick*.6)):
        for c, s in prof:
            x = (a+b)/2+(b-a)/2*c; y = tk/2*s*(1+.45*c); V.append((x, y, h) if axis == 'z' else (x, h, y))
    S.add(V, [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)]+[tuple(range(n))[::-1], tuple(range(n, 2*n))], col)

def build_sub():
    G = {}; SUB = G['sub'] = empty('SUB'); TAIL = G['tail'] = empty('TAIL', parent=SUB); hull = mat('hull', .42, .15, 'hull', .18)
    a, b = math.radians(8), math.radians(172)
    G['near'] = shell('HullNear', RING, 14, a, b, SUB, 160, 130, bias=1.7); G['far'] = shell('HullFar', RING, 14, b, a+TAU, SUB, 160, 150, bias=1.7)
    G['bow'] = shell('HullBow', 14, 36.4, 0, TAU, SUB, 90, 160); G['aft'] = shell('HullTail', -40.3, RING, 0, TAU, TAIL, 400, 400, bias=-1.35)
    tooth, flare, star, star2 = knots(3, 26, 0, 1, .75), knots(4, 15, 0, 1, .6), knots(5, 13, 0, 1, .8), knots(6, 21, 0, 1, .5)
    def burst(c):                                 # the joint's lip is torn into sharp plates and forced outward
        t = np.arctan2(-c[:,1], c[:,2]); s = np.clip((RING+3.0-c[:,0])/3.0, 0, 1); u = np.maximum(s-.18, 0)/.82; q = 1+u*(.05+.40*flare(t)**1.4)+.05*np.sin(np.pi*s)*diamond(c[:,0], t, 1.5, 11); c[:,1] *= q; c[:,2] *= q
        c[:,0] += s**2*(.15+2.1*tooth(t)); return c
    def crush(c):                                 # the tail's mouth folds inward in a star; behind it the plate buckles in diamonds
        t = np.arctan2(-c[:,1], c[:,2]); u = np.clip((c[:,0]-RING+5)/5, 0, 1); w = np.clip((c[:,0]-RING+16)/12, 0, 1)**1.3
        q = 1-u**1.2*(.12+.26*star(t))-u*.05*star2(t)-w*(.165-.075*u)*(.55+.45*star(t+1.1))*diamond(c[:,0]+1.0*star2(t), t, 2.9, 8)-w*.022*diamond(c[:,0]+1.0*star2(t), t, 1.45, 16); c[:,1] *= q; c[:,2] *= q; return c
    co = np.empty(len(G['aft'].data.vertices)*3, np.float32); G['aft'].data.vertices.foreach_get('co', co); co = co.reshape(-1, 3); nt_ = 400; t = np.tile(np.linspace(0, TAU, nt_), len(co)//nt_); xs_ = (co[:,0]+1.0*star2(t))/2.9; w = np.clip(np.clip((co[:,0]-RING+16)/12, 0, 1)**1.3*1.6, 0, 1)
    G['aft'].data.attributes.new('fold', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.stack([xs_+8*t/TAU, xs_-8*t/TAU, w], -1).astype(np.float32).ravel())      # the two crease phases, so the shader can draw them razor sharp
    G['k_burst'] = [key_shape(G[k], 'burst', burst) for k in ('near', 'far')]; G['k_crush'] = [key_shape(G['aft'], 'crush', crush)]
    def dent(c):                                  # first buckle, before it lets go
        t = np.arctan2(-c[:,1], c[:,2]); a_ = np.abs(c[:,0]-RING+.35*(tooth(t)-.5)); u = np.clip(1-a_/2.3, 0, 1)**1.25; top_ = np.clip(np.cos(t+.35), 0, 1)**1.5; q = 1-u*(.055+.075*star(t)+.17*top_)+.030*np.clip(1-np.abs(a_-2.5)/1.1, 0, 1)*top_; c[:,1] *= q; c[:,2] *= q; return c
    G['k_dent'] = [key_shape(G[k], 'dent', dent) for k in ('near', 'far', 'aft')]; G['dent'] = dent
    # sail, planes, fairing, hatches
    S = Soup(); fin(S, (8.5, 19.2), (9.6, 18.7), 4.3, 11.9, 2.1, BLACK, n=40); PL = Soup(); fin(PL, (14.4, 17.6), (14.9, 17.1), -4.7, 0, .34, BLACK, 'y'); fin(PL, (14.4, 17.6), (14.9, 17.1), 4.7, 0, .34, BLACK, 'y')
    PL.V = [(x, y, z+7.6) for x, y, z in PL.V]; PL.obj('Planes', hull, SUB, .04, glass=0)
    fin(S, (-5, 9.5), (-3.5, 9), 4.4, 5.35, 1.7, BLACK, n=30); G['sail'] = S.obj('Sail', hull, SUB, .06, glass=0)
    S = Soup()
    for x in (-10.4, 24.5): z = float(R(x)); S.cyl((x, 0, z-.1), (x, 0, z+.10), .42, (.05,.055,.06), 28); S.cyl((x, 0, z+.1), (x, 0, z+.14), .34, (.07,.075,.08), 28)
    for i in range(16): x = -9+i*.62+(12 if i > 9 else 0); S.box((x, -.55 if i % 2 else .55, float(R(x))-.02), (.34, .16, .08), (.05,.055,.06))
    S.obj('DeckFit', mat('metal', .4, .6), SUB, .02)
    # tail fins + propeller (driven forward with the tail; on the wreck the shaft came away, but a loose propeller reads as a mistake at this size)
    S = Soup()
    for sg in (1, -1): fin(S, (-39.2, -35.2), (-38.4, -36.2), sg*.6, sg*5.4, .5, BLACK if sg > 0 else RED); fin(S, (-39.2, -35.2), (-38.4, -36.2), sg*.6, sg*5.2, .5, BLACK, 'y')
    G['fins'] = S.obj('TailFins', hull, TAIL, .04, glass=0)
    PROP = G['prop'] = empty('PROP', (-41, 0, 0), TAIL); S = Soup()
    S.cyl((-.55,0,0), (.65,0,0), .30, BRASS, 32, .47); S.cyl((-1.7,0,0), (-.55,0,0), .02, BRASS, 32, .30); S.cyl((.6,0,0), (15,0,0), .19, (.5,.52,.55), 24)
    for k in range(5):
        V = []; nr, nc = 14, 9
        for i in range(nr):
            u = i/(nr-1); r = .28+1.62*u; ch = .95*math.sin(math.pi*(.18+.74*u))**.8*(1-.25*u); pit = math.radians(68-44*u); sk = .35*u*u
            for j in range(nc):
                v = j/(nc-1)-.5; w = v*ch; ang = TAU*k/5+sk+w*math.cos(pit)/max(r, .3); V.append((w*math.sin(pit)+.06*(1-4*v*v), r*math.cos(ang), r*math.sin(ang)))
        S.add(V, [(i*nc+j, i*nc+j+1, (i+1)*nc+j+1, (i+1)*nc+j) for i in range(nr-1) for j in range(nc-1)], BRASS)
    o = S.obj('Prop', mat('brass', .24, 1., 'brass'), PROP); q = o.modifiers.new('s', 'SOLIDIFY'); q.thickness = .05
    # 589 on the sail
    for y, rz in ((-1.075, 0), (1.075, math.pi)):
        c = bpy.data.curves.new('n', 'FONT'); c.body = 'SCORPION'; c.size = 1.62; c.extrude = .015; c.space_character = 1.06; c.font = bpy.data.fonts.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Montserrat-ExtraBold.ttf'), check_existing=True); c.align_x = 'CENTER'; t = bpy.data.objects.new('tmp', c); bpy.context.scene.collection.objects.link(t)
        me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t)
        o = mesh('Num', [v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons], (.62,.64,.63), mat('scrap', .5, .35, 'paint'), SUB, smooth=False); k_ = 7.3/max(o.dimensions.x, .1); o.scale = (k_, k_, 1); o.location = (13.55, y, 9.35); o.rotation_euler = (math.pi/2, 0, rz)
    # inside
    rnd = random.Random(5); D = Soup(); H = Soup(); WHITE = (.50,.50,.47); NAVY = (.03,.07,.20); OLIVE = (.13,.16,.07); GREY = (.30,.34,.36); DARK = (.05,.055,.06); PIPE = ((.55,.05,.03), (.75,.48,.05), (.05,.22,.50), STEEL, BRASS)
    def disc(S, x, k, col):
        r = float(R(x))*k; n = 48; S.add([(x+d, -r*math.sin(TAU*i/n), r*math.cos(TAU*i/n)) for d in (0, .14) for i in range(n)], [tuple(range(n)), tuple(range(n, 2*n))[::-1]]+[(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)], col)
    RX = Soup()
    def ringweb(S, x0, x1, r0, r1, col, n=56, cy=0, cz=0): S.add([(x, cy+q*math.sin(TAU*i/n), cz+q*math.cos(TAU*i/n)) for i in range(n) for x, q in ((x0, r0), (x1, r0), (x1, r1), (x0, r1))], [(4*i+j, 4*i+(j+1)%4, 4*((i+1)%n)+(j+1)%4, 4*((i+1)%n)+j) for i in range(n) for j in range(4)], col)
    def bulk(S, x, k, sides=(-1, 1), col=(.085,.15,.12)):
        r = float(R(x))*k; rib = (.13,.21,.17)
        for sd in sides:
            f = lambda q: x+(.14 if sd > 0 else 0)+sd*q
            ringweb(S, f(0), f(.20), r*.58, r*.63, rib); ringweb(S, f(0), f(.26), r*.94, r, rib); ringweb(S, f(0), f(.14), .62, .80, (.20,.22,.22), 40, -1.2, -.1); ringweb(S, f(.16), f(.21), .30, .35, (.45,.05,.03), 32, -1.2, -.1); [S.box((0, 0, 0), (.04, .62, .04), (.45,.05,.03), Matrix.Translation((f(.18), -1.2, -.1))@Matrix.Rotation(TAU*i/6, 4, 'X')) for i in range(3)]
            for i in range(14):
                M = Matrix.Rotation(TAU*(i+.5)/14, 4, 'X'); lo = r*.63 if i % 2 else r*.24
                if lo < r*.5 and abs(((TAU*(i+.5)/14-math.atan2(1.2, -.1)+math.pi) % TAU)-math.pi) < .7: lo = r*.63
                S.box((f(.10), 0, (lo+r*.95)/2), (.20, .07, r*.95-lo), rib, M); S.box((f(.21), 0, (lo+r*.95)/2), (.035, .24, r*.95-lo), rib, M)
            for i in range(44): t = TAU*i/44; S.cyl((f(.26), r*.97*math.sin(t), r*.97*math.cos(t)), (f(.31), r*.97*math.sin(t), r*.97*math.cos(t)), .045, (.30,.31,.32), 6)
            for y_, w_, c_ in ((1.5, .10, (.30,.16,.05)), (1.85, .07, (.28,.03,.02)), (-2.6, .08, (.24,.25,.26))): S.cyl((f(.34), y_, -math.sqrt(max((r*.9)**2-y_*y_, .1))), (f(.34), y_, math.sqrt(max((r*.9)**2-y_*y_, .1))), w_, c_, 14)
    for x in (-2.5, 3.9, 18.8, 29.5): DD = RX if x < 0 else D; disc(DD, x, .955, (.085,.15,.12)); bulk(DD, x, .95); DD.cyl((x-.05, -1.2, -.1), (x+.20, -1.2, -.1), .62, (.20,.32,.27), 28); DD.cyl((x-.09, -1.2, -.1), (x+.24, -1.2, -.1), .10, (.6,.05,.03), 14)      # round watertight doors
    def deck(S, x0, x1, z, k=.955, col=(.24,.26,.27)):
        xs = np.linspace(x0, x1, 30); w = np.sqrt(np.maximum((R(xs)*k)**2-z*z, .01)); S.add([(x, sg*q, z-d) for d in (0, .13) for x, q in zip(xs, w) for sg in (-1, 1)], [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(29)]+[(60+2*i, 62+2*i, 63+2*i, 61+2*i) for i in range(29)]+[(2*i, 2*i+2, 62+2*i, 60+2*i) for i in range(29)], col)
    for z in (1.7, -.45, -2.6): deck(D, 4.0, 18.75, z); deck(D, 18.95, 29.4, z)
    def bunk(x, y, z, col):
        for px in (0, 1.95):
            for py in (0, .72): D.box((x+px, y+py, z+.98), (.05, .05, 1.96), STEEL)
        for h in (.30, .92, 1.54): D.box((x+.97, y+.36, z+h), (1.95, .74, .05), STEEL); D.box((x+.97, y+.36, z+h+.09), (1.86, .68, .12), WHITE); D.box((x+1.22, y+.36, z+h+.11), (1.34, .72, .12), col); D.box((x+.24, y+.36, z+h+.18), (.34, .50, .10), (.85,.85,.82))
    def chair(x, y, z): RD = (.13,.045,.03); D.cyl((x, y, z), (x, y, z+.42), .05, STEEL, 10); D.box((x, y, z+.47), (.44, .44, .09), RD); D.box((x+.0, y-.21, z+.80), (.42, .07, .55), RD)
    def console(x, y, z, w, scr):
        D.box((x+w/2, y+.35, z+.45), (w, .7, .9), GREY); D.box((x+w/2, y+.55, z+1.32), (w, .30, .85), GREY); D.box((x+w/2, y+.12, z+.93), (w*.96, .46, .05), DARK)
        D.box((x+w/2, y+.385, z+1.36), (w*.95, .03, .72), DARK); n = max(2, int(w/.30)); sc_ = n//2
        for i in range(n):
            cx = x+(i+.5)*w/n
            for h in (1.18, 1.44, 1.63):
                if abs(i-sc_) < 1 and h < 1.6: continue
                q = .098 if h < 1.6 else .05; D.cyl((cx, y+.38, z+h), (cx, y+.345, z+h), q*1.2, STEEL, 20); H.cyl((cx, y+.35, z+h), (cx, y+.338, z+h), q, scr[(i+int(h*10)) % len(scr)], 20); a_ = 2.1*i+h*9; D.box((cx+q*.4*math.cos(a_), y+.334, z+h+q*.4*math.sin(a_)), (max(.012, abs(q*.75*math.cos(a_))), .006, max(.012, abs(q*.75*math.sin(a_)))), DARK)
        cx = x+(sc_+.5)*w/n; D.cyl((cx, y+.38, z+1.31), (cx, y+.33, z+1.31), .21, STEEL, 32); H.cyl((cx, y+.34, z+1.31), (cx, y+.322, z+1.31), .175, (.02,.24,.07), 32); H.box((cx+.05, y+.318, z+1.36), (.012, .006, .15), (.5,1.,.6))
        for i in range(int(w/.16)): D.cyl((x+.1+i*.16, y+.05, z+.94), (x+.1+i*.16, y+.05, z+1.0), .028, (.5,.05,.03) if i % 4 == 0 else CREAM, 8)
        chair(x+w*.5, y-.55, z)
    CY, AM, GN = (.27,.24,.17), (.30,.15,.04), (.22,.23,.19)
    # control room under the sail, two periscopes, chart table
    console(4.6, .9, 1.7, 2.5, (CY, AM)); console(7.5, 1.0, 1.7, 1.9, (GN, CY)); console(15.2, .8, 1.7, 2.9, (AM, CY, GN)); console(9.7, 1.5, 1.7, 1.3, (GN,))
    for x in (12.0, 13.7): D.cyl((x, -.2, 1.7), (x, -.2, 11.3), .13, (.20,.22,.24), 24); D.cyl((x, -.2, 2.75), (x, -.2, 3.35), .26, DARK, 24); D.box((x, -.55, 3.05), (.24, .30, .26), DARK); [D.cyl((x, -.2, 2.9), (x+q, -.35, 2.8), .035, BRASS, 10) for q in (-.55, .55)]; D.cyl((x, -.2, 1.7), (x, -.2, 1.82), .75, STEEL, 32)
    D.box((10.5, -.9, 2.55), (1.5, .9, .09), (.55,.36,.18)); [D.box((10.5+a*.65, -.9+b*.36, 2.1), (.07, .07, .85), STEEL) for a in (-1, 1) for b in (-1, 1)]; H.box((10.5, -.9, 2.60), (1.2, .7, .01), (.75,.70,.45))
    # crew: bunks, lockers, mess tables
    for i, x in enumerate((4.5, 6.8, 9.1, 14.4, 16.6)): bunk(x, .5, -.45, (NAVY, OLIVE, (.30,.04,.03))[i % 3])
    for x in (11.6, 12.15, 12.7, 13.25): D.box((x, 1.0, .55), (.50, .5, 1.9), (.22,.34,.40)); D.box((x+.15, .74, .65), (.05, .03, .22), STEEL)
    for i, x in enumerate((19.4, 21.7, 24.0)): bunk(x, .5, 1.7, (OLIVE, NAVY)[i % 2])
    for x in (19.6, 22.4): D.box((x+1, .2, .30), (1.9, .8, .07), WHITE); D.cyl((x+1, .2, -.45), (x+1, .2, .3), .08, STEEL, 12); [D.box((x+1, .2+q, .0), (1.8, .32, .07), (.35,.04,.03)) for q in (-.8, .8)]
    # hold: pumps, tanks, batteries
    for x in (5.2, 8.1, 14.9): D.cyl((x, .3, -1.75), (x+2.1, .3, -1.75), .62, (.16,.34,.40), 32); [D.cyl((x+q, .3, -1.75), (x+q+.10, .3, -1.75), .66, STEEL, 32) for q in (.35, 1.6)]; D.cyl((x+1, .3, -1.2), (x+1, .3, -.6), .09, BRASS, 14)
    for x in (11.0, 11.9, 12.8, 13.7): D.box((x, .2, -2.05), (.76, 1.5, 1.0), DARK); [D.cyl((x+q, -.35, -1.55), (x+q, -.35, -1.42), .07, (.6,.05,.03) if q < 0 else STEEL, 10) for q in (-.2, .2)]
    for x in (19.6, 21.0, 22.4, 23.8): D.box((x, .2, -2.05), (1.1, 1.6, 1.0), (.20,.26,.24))
    for i in range(6):                              # pipe runs on the far wall and overhead
        q = math.radians((205, 222, 250, 292, 318, 335)[i]); xs = np.linspace(4.0, 29.2, 22)
        for u, v in zip(xs[:-1], xs[1:]): D.cyl((u, -float(R(u))*.90*math.sin(q), float(R(u))*.90*math.cos(q)), (v, -float(R(v))*.90*math.sin(q), float(R(v))*.90*math.cos(q)), .085 if i % 2 else .13, PIPE[i % 5], 10)
    for x in (10.9, 20.9):                          # ladders
        for z in (-2.6, -.45): [D.cyl((x+q, -.9, z), (x+q, -.7, z+2.2), .03, (.75,.48,.05), 8) for q in (-.2, .2)]; [D.cyl((x-.2, -.9+.2*h/2.2, z+h), (x+.2, -.9+.2*h/2.2, z+h), .022, (.75,.48,.05), 8) for h in np.arange(.25, 2.1, .3)]
    xs = np.linspace(-13.0, 29.3, 90); th = np.linspace(b+.02, a+TAU-.02, 60)                                                                # painted inner wall behind the rooms
    mesh('Liner', [(x, -float(R(x))*.945*math.sin(t), float(R(x))*.945*math.cos(t)) for x in xs for t in th], [(i*60+j, i*60+j+1, i*60+61+j, i*60+60+j) for i in range(89) for j in range(59)], (.28,.36,.31), mat('paint', .5, 0, 'paint'), SUB)
    for x in np.arange(-12.6, 29, 1.22):          # ring frames on the far wall
        r = float(R(x)); t = np.linspace(b, a+TAU, 40); D.add([(x+dx, -q*math.sin(v), q*math.cos(v)) for v in t for dx, q in ((-.05, r-.1), (-.05, r-.42), (.05, r-.42), (.05, r-.1))], [(4*i+j, 4*i+j+1, 4*i+j+5, 4*i+j+4) for i in range(39) for j in range(3)], GREEN)
    NW = Soup(); th2 = np.linspace(a-.03, b+.03, 48); xs2 = np.linspace(-13.2, 6, 40); n2 = len(th2)      # the near half of that wall, only there while the camera is inside
    NW.add([(x, -float(R(x))*.945*math.sin(t), float(R(x))*.945*math.cos(t)) for x in xs2 for t in th2], [(i*n2+j, i*n2+j+1, i*n2+n2+1+j, i*n2+n2+j) for i in range(39) for j in range(n2-1)], (.28,.36,.31))
    for x in np.arange(-12.6, 6, 1.22): r = float(R(x)); NW.add([(x+dx, -q*math.sin(v), q*math.cos(v)) for v in th2 for dx, q in ((-.056, r-.1), (-.056, r-.43), (.056, r-.43), (.056, r-.1))], [(4*i+j, 4*i+j+1, 4*i+j+5, 4*i+j+4) for i in range(n2-1) for j in range(3)], GREEN)
    for q_, w_, c_ in ((62, .11, PIPE[0]), (70, .07, PIPE[4]), (112, .13, PIPE[3]), (121, .08, PIPE[1])): q = math.radians(q_); NW.cyl((-13.1, -float(R(-13))*.83*math.sin(q), float(R(-13))*.83*math.cos(q)), (5.9, -float(R(5))*.83*math.sin(q), float(R(5))*.83*math.cos(q)), w_, c_, 12)
    G['nearwall'] = NW.obj('NearWall', mat('paint', .5, 0, 'paint'), SUB); G['alarm'] = []
    # the machinery room as the camera sees it from inside: a round tunnel, a walkway, machines on both sides, a row of ceiling lamps running to the torn ring
    A = Soup(); LG = Soup(); g_ = random.Random(8); X0, X1 = -12.9, 3.6; pol = lambda x, deg, k: (x, -float(R(x))*k*math.sin(math.radians(deg)), float(R(x))*k*math.cos(math.radians(deg)))
    for y in np.linspace(-1.05, 1.05, 9): A.box(((X0+X1)/2, y, -2.35), (X1-X0, .07, .07), STEEL)
    for x in np.arange(X0, X1, .33): A.box((x, 0, -2.40), (.05, 2.2, .05), STEEL)
    AF, A2 = A, Soup()                             # what stands on the open side is its own object: it steps out of the way when the camera flies in and out
    for sg in (-1, 1):
        A = A2 if sg < 0 else AF
        A.cyl((X0, sg*1.12, -1.35), (X1, sg*1.12, -1.35), .035, (.75,.48,.05), 10); A.cyl((X0, sg*1.12, -1.85), (X1, sg*1.12, -1.85), .025, (.75,.48,.05), 8)
        for x in np.arange(X0, X1, 1.65): A.cyl((x, sg*1.12, -2.4), (x, sg*1.12, -1.35), .035, (.75,.48,.05), 8)
        x = X0+.3
        while x < X1-1:
            k = g_.randrange(4); w = g_.uniform(1.3, 2.2)
            if k == 0: A.cyl((x, sg*2.35, -1.35), (x+w, sg*2.35, -1.35), .72, (.16,.34,.40), 32); [A.cyl((x+q*w, sg*2.35, -1.35), (x+q*w+.12, sg*2.35, -1.35), .79, STEEL, 32) for q in (.12, .5, .84)]; A.cyl((x+w*.5, sg*2.35, -.65), (x+w*.5, sg*2.35, .9), .12, BRASS, 16)
            elif k == 1:
                w = 1.25; A.box((x+w/2, sg*2.75, -.35), (w, .9, 2.5), (.30,.36,.35)); A.box((x+w/2, sg*2.28, -.35), (w*.90, .05, 2.3), (.24,.30,.29))
                for m_ in range(5): LG.box((x+.2+m_*.2, sg*2.245, .55), (.07, .02, .07), ((1.,.62,.20), (1.,.10,.03), (.2,1.,.35))[m_ % 3]); A.cyl((x+.2+m_*.2, sg*2.26, .15), (x+.2+m_*.2, sg*2.20, .15), .06, CREAM, 14)
            elif k == 2: A.cyl((x+.7, sg*2.6, -2.3), (x+.7, sg*2.6, .7), .60, CREAM, 32); A.cyl((x+.7, sg*2.6, .7), (x+.7, sg*2.6, 1.05), .60, CREAM, 32, .2); [A.cyl((x+.7, sg*2.6, z), (x+.7, sg*2.6, z+.08), .65, STEEL, 32) for z in (-1.6, -.4, .55)]; w = 1.4
            else: A.box((x+w/2, sg*2.5, -1.75), (w, 1.1, .9), GREEN); A.cyl((x+w*.3, sg*2.4, -1.3), (x+w*.3, sg*2.4, -.75), .30, STEEL, 24); A.cyl((x+w*.3, sg*2.4, -1.05), (x+w*.9, sg*2.4, -1.05), .14, BRASS, 16)
            if g_.random() < .6: vx = x+w*.5; A.cyl((vx, sg*3.05, 1.35), (vx, sg*2.75, 1.35), .05, STEEL, 10); ringweb(A, vx-.02, vx+.02, .0, .0, RED, 3); [A.cyl((vx+.26*math.cos(TAU*q/16), sg*2.75, 1.35+.26*math.sin(TAU*q/16)), (vx+.26*math.cos(TAU*(q+1)/16), sg*2.75, 1.35+.26*math.sin(TAU*(q+1)/16)), .035, (.62,.04,.03), 8) for q in range(16)]
            x += w+g_.uniform(.15, .45)
    A = AF
    for d_, k_, w_, c_ in ((48, .80, .13, CREAM), (58, .82, .07, PIPE[4]), (66, .83, .10, PIPE[0]), (-44, .80, .16, STEEL), (-55, .82, .07, PIPE[1]), (-63, .83, .09, PIPE[2]), (20, .84, .06, BRASS)): A.cyl(pol(X0, d_, k_), pol(X1, d_, k_), w_, c_, 14); [A.cyl(tuple(v+(.0 if n_ else 0) for n_, v in enumerate(pol(x, d_, k_))), tuple(v+(.10 if n_ == 0 else 0) for n_, v in enumerate(pol(x, d_, k_))), w_*1.5, STEEL, 14) for x in np.arange(X0+1, X1, 3.1)]
    for x in np.arange(X0+.5, X1, 1.5): A.box((x, 0, 3.52), (.90, .34, .10), DARK); LG.box((x, 0, 3.45), (.74, .20, .05), (1.,.80,.50))
    G['squash'] = empty('SQUASH', (X1, 0, 0), SUB)
    for o, k in ((A.obj('RoomIn', mat('paint', .5, 0, 'paint'), G['squash'], .008), 'roomin'), (A2.obj('RoomNear', mat('paint', .5, 0, 'paint'), G['squash'], .008), 'roomnear'), (LG.obj('RoomLamps', mat('glow', kind='glow'), G['squash'], glow=0), 'roomlamps')): o.location = (-X1, 0, 0); G[k] = o
    def light(col, sz, par, loc): l = bpy.data.lights.new('Alarm', 'POINT'); l.color = col; l.energy = 0; l.shadow_soft_size = sz; q = bpy.data.objects.new('Alarm', l); bpy.context.scene.collection.objects.link(q); q.parent = par; q.location = loc; q.visible_glossy = False; G['alarm'].append((l, q))
    for x in (-10.5, -6.0, -1.5, 2.4): light((1., .74, .44), .35, G['squash'], (x-X1, 0, 3.0))
    for t in (40, 130, 220, 310): light((.22, .62, 1.), .5, SUB, pol(-12.75, t, .88))
    q = np.random.default_rng(21); n = 420; t = q.uniform(0, TAU, n); rr = q.uniform(1.6, 3.7, n); p0 = np.stack([q.uniform(-.2, .2, n), rr*np.sin(t), rr*np.cos(t)], -1); p1 = p0+np.stack([q.uniform(1.5, 9., n), q.normal(0, 1.3, n), q.normal(-.5, 1.3, n)], -1); S = Soup()      # sparks off the tearing steel
    for v in p0: S.box(tuple(v), (.05, .028, .028), (1., .55, .16) if q.random() < .7 else (1., .85, .55))
    G['sparks'] = o = S.obj('Sparks', mat('glow', kind='glow'), empty('SPARK', (0, 0, 0), SUB), glow=0); G['spark0'] = o.parent; o.shape_key_add(name='Basis'); k_ = o.shape_key_add(name='out'); co = np.empty(len(o.data.vertices)*3, np.float32); o.data.vertices.foreach_get('co', co); k_.data.foreach_set('co', (co.reshape(-1, 3)+np.repeat(p1-p0, len(o.data.vertices)//n, 0)).astype(np.float32).ravel()); G['k_spark'] = k_
    light((1., .16, .05), .4, SUB, (-9.0, -.6, 2.6)); light((1., .86, .70), .8, SUB, (0, -1.0, 1.2))
    for k in range(6): y, z = -1.3+(k % 3)*1.15, -1.9+(k//3)*1.0; D.cyl((23.9, y, z), (28.4, y, z), .27, (.10,.30,.20), 22); D.cyl((28.4, y, z), (28.9, y, z), .27, (.60,.10,.04), 22, .10); D.cyl((23.4, y, z), (23.9, y, z), .12, BRASS, 16, .27)      # torpedoes
    RX.cyl((.7, .2, -3.4), (.7, .2, .9), 1.45, CREAM, 48); RX.cyl((.7, .2, .9), (.7, .2, 1.9), 1.45, CREAM, 48, .55); [RX.cyl((.7, .2, z), (.7, .2, z+.16), 1.56, STEEL, 48) for z in (-2.6, .75)]; [RX.cyl((.7+1.5*math.cos(q), .2+1.5*math.sin(q), .85), (.7+1.5*math.cos(q), .2+1.5*math.sin(q), 1.05), .07, BRASS, 10) for q in np.linspace(0, TAU, 21)[:-1]]
    for x in (-1.5, 2.95): RX.cyl((x, .4, -2.4), (x, .4, 2.6), .52, (.30,.40,.44), 32); RX.cyl((x, .4, 2.6), (x, .4, 3.0), .52, (.30,.40,.44), 32, .15); RX.cyl((x, .4, -1.4), (.7, .2, -1.4), .20, STEEL, 18); RX.cyl((x, .4, 2.0), (.7, .2, 1.4), .15, (.55,.05,.03), 18)
    rp = G['react'] = empty('REACT', (3.9, 0, 0), SUB); o = RX.obj('Reactor', mat('paint', .5, 0, 'paint'), rp); o.location = (-3.9, 0, 0)
    D.obj('Inside', mat('paint', .5, 0, 'paint'), SUB, 0); G['lamps'] = []
    for z in (4.05, 1.50, -.65):
        for x in np.arange(5.4, 28, 2.4): H.box((x, -.9, z-(.0 if z < 4 or x < 20 else (x-20)*.07)), (1.3, .14, .06), (1.,.74,.42))
    for x, z in ((7, 3.1), (15, 3.1), (9, .8), (16.5, .8), (22.5, 2.2)): l = bpy.data.lights.new('Lamp', 'POINT'); l.color = (1.,.66,.34); l.energy = 0; l.shadow_soft_size = .5; q = bpy.data.objects.new('Lamp', l); bpy.context.scene.collection.objects.link(q); q.parent = SUB; q.location = (x, -2.4, z); q.visible_glossy = False; G['lamps'].append(l)
    G['strips'] = H.obj('Strips', mat('glow', kind='glow'), SUB, glow=0)
    A = Soup()                                     # machinery room that gets crushed (scaled along x)
    for z in (1.7, -.9, -3.0):
        xs = np.linspace(-13.1, -2.7, 12); w = np.sqrt((R(xs)*.95)**2-z*z); A.add([(x, s*q, z) for x, q in zip(xs, w) for s in (-1, 1)], [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(11)], STEEL)
        x = -12.6
        while x < -3.6:
            w = rnd.uniform(.6, 1.6); h = rnd.uniform(.8, 1.5); A.box((x+w/2, rnd.uniform(-.5, 1.6), z+h/2), (w, 1.1, h), rnd.choice((GREEN, STEEL, CREAM))); x += w+rnd.uniform(.1, .4)
    for y, z in ((-1.4, 2.9), (-.9, 3.2), (1.6, 3.0), (-2.4, .6)): A.cyl((-13, y, z), (-2.8, y, z), .12, CREAM, 12)
    pv = empty('CRUSH', (-2.5, 0, 0), SUB); o = A.obj('AuxRoom', mat('paint', .5, 0, 'paint'), pv); o.location = (2.5, 0, 0); G['crush'] = pv
    T = Soup(); disc(T, RING-.05, .66, (.085,.15,.12)); bulk(T, RING-.05, .66, (1,)); [T.cyl((RING-.05, 1.9*math.cos(q), 1.9*math.sin(q)), (RING+.12, 1.9*math.cos(q), 1.9*math.sin(q)), .11, (.24,.25,.26), 12) for q in np.linspace(0, TAU, 9)[:-1]]; T.obj('TailBulk', mat('paint', .5, 0, 'paint'), TAIL)
    # weak ring glow + inward pressure arrows
    n, k = 160, 10; r0 = float(R(RING))+.004
    V = [(RING+.10*math.cos(TAU*j/k), (r0+.030*math.sin(TAU*j/k))*math.sin(TAU*i/n), (r0+.030*math.sin(TAU*j/k))*math.cos(TAU*i/n)) for i in range(n) for j in range(k)]
    G['ring'] = mesh('WeakRing', V, [(i*k+j, i*k+(j+1)%k, ((i+1)%n)*k+(j+1)%k, ((i+1)%n)*k+j) for i in range(n) for j in range(k)], HOT, mat('glow', kind='glow'), SUB, glow=0); G['k_dent'].append(key_shape(G['ring'], 'dent', G['dent']))
    S = Soup()                                     # frames seen through the ghosted plate: full size ahead of the ring, smaller and smaller behind it
    for i, x in enumerate(np.arange(RING-1.9, -31, -1.9)): r_ = float(R(x)); ringweb(S, x-.05, x+.05, r_-.30, r_-.11, (.42,.50,.54), 72)
    for a_ in range(8): xs_ = np.linspace(RING-.6, -31.5, 24); [S.cyl((u, -(float(R(u))-.2)*math.sin(TAU*(a_+.5)/8), (float(R(u))-.2)*math.cos(TAU*(a_+.5)/8)), (v, -(float(R(v))-.2)*math.sin(TAU*(a_+.5)/8), (float(R(v))-.2)*math.cos(TAU*(a_+.5)/8)), .028, STEEL, 6) for u, v in zip(xs_[:-1], xs_[1:])]
    G['frames'] = S.obj('TailFrames', mat('xray', kind='xray'), TAIL, smooth=False, glow=0)
    G['arrows'] = empty('ARROWS', (RING, 0, 0), SUB); S = Soup()
    for i in range(12):
        M = Matrix.Rotation(TAU*i/12, 4, 'X'); f = lambda p: M@Vector((p[0], p[1], p[2]+r0))
        S.cyl(f((0,0,4.1)), f((0,0,1.9)), .03, BLUE, 24, .20); S.cyl(f((0,0,1.95)), f((0,0,.55)), .47, BLUE, 32, .01)
    o = S.obj('Arrows', mat('arrow', kind='arrow'), G['arrows'], glow=0); G['arrow_mesh'] = o
    G['push'] = empty('PUSH', (0, 0, 0), TAIL); S = Soup()
    for i in range(8):
        M = Matrix.Rotation(TAU*(i+.5)/8, 4, 'X'); a_, b_, c_ = (M@Vector(v) for v in ((-47.5, 0, 6.9), (-41.2, 0, 4.6), (-37.6, 0, 3.29))); S.cyl(a_, b_, .05, BLUE, 24, .27); S.cyl(b_, c_, .66, BLUE, 32, .01)
    G['push_mesh'] = S.obj('PushArrows', mat('arrow', kind='arrow'), G['push'], glow=0)
    # water that seems to fill the hull: a lofted interior body clipped at a moving level
    xs = np.linspace(-13.3, 34, 80); nt = 72; V = [(x, -.93*float(R(x))*math.sin(TAU*j/nt), .93*float(R(x))*math.cos(TAU*j/nt)) for x in xs for j in range(nt)]
    F = [(i*nt+j, i*nt+(j+1)%nt, (i+1)*nt+(j+1)%nt, (i+1)*nt+j) for i in range(79) for j in range(nt)]+[tuple(range(nt)), tuple(range(79*nt, 80*nt))[::-1]]
    W = G['fill'] = mesh('Fill', V, F, (.05,.4,.8), mat('water', kind='water'), SUB, smooth=False, lv=0)
    g = bpy.data.node_groups.new('Level', 'GeometryNodeTree'); g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Level', in_out='INPUT', socket_type='NodeSocketFloat'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = NT(g); i = N.n('NodeGroupInput'); p = N.n('ShaderNodeSeparateXYZ', _0=N.n('GeometryNodeInputPosition')); lv = i.outputs[1]; wv = N.m('MINIMUM', p.outputs[2], lv)
    r2 = N.m('ADD', N.m('MULTIPLY', p.outputs[1], p.outputs[1]), N.m('MULTIPLY', p.outputs[2], p.outputs[2])); ch = N.m('SQRT', N.m('MAXIMUM', N.m('SUBTRACT', r2, N.m('MULTIPLY', wv, wv)), 0))          # stay inside the round hull at every level
    yy = N.m('MULTIPLY', N.m('SIGN', p.outputs[1]), N.m('MINIMUM', N.m('ABSOLUTE', p.outputs[1]), ch)); zz = N.m('MAXIMUM', wv, N.m('MULTIPLY', N.m('SQRT', r2), -1))
    q = N.n('ShaderNodeCombineXYZ', _0=p.outputs[0], _1=yy, _2=zz); N.n('NodeGroupOutput', _0=N.n('GeometryNodeSetPosition', Geometry=i.outputs[0], Position=q))
    md = W.modifiers.new('Level', 'NODES'); md.node_group = g; G['level'] = (W, md, [s.identifier for s in g.interface.items_tree if s.name == 'Level'][0])
    # burst: bubbles and torn plate thrown out of the joint (shape key = where they end up)
    def cloud(name, n, col, m, size, sp, shard=False, seed=1):
        q = random.Random(seed); S = Soup(); E = []
        ico = bpy.data.meshes.new('i'); import bmesh; bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1); iv = [v.co.copy() for v in bm.verts]; fc = [tuple(v.index for v in f.verts) for f in bm.faces]; bm.free()
        for _ in range(n):
            t = q.uniform(0, TAU); d = Vector((q.uniform(-.5, .75), -math.sin(t), math.cos(t))); s = size*q.uniform(.3, 1)**2; p0 = Vector((RING+q.uniform(-.4, .4), d.y*4.0, d.z*4.0)); p1 = p0+d*sp*q.uniform(.15, 1)**1.4+Vector((q.gauss(0, .5), q.gauss(0, .5), q.gauss(0, .5)))
            r0 = Euler([q.uniform(0, 6) for _ in range(3)]).to_matrix(); r1 = Euler([q.uniform(0, 9) for _ in range(3)]).to_matrix()
            if shard:                              # irregular torn plate, bent
                nn = 9; el = q.uniform(.45, 1.); out = [Vector((q.uniform(.45, 1.35)*math.cos(TAU*i/nn), q.uniform(.4, 1.2)*el*math.sin(TAU*i/nn), 0)) for i in range(nn)]; b1, b2 = q.uniform(-.7, .7), q.uniform(-.5, .5); bend = lambda v, h: Vector((v.x, v.y, h+b1*v.x*v.x+b2*v.x*v.y)); vv = [bend(v*k, h) for h in (-.03, .03) for k in (1, .5) for v in out]+[Vector((0, 0, -.03)), Vector((0, 0, .03))]
                L_ = lambda h, k, i: (2*h+k)*nn+i % nn; ff = [f for h, fl in ((0, 1), (1, 0)) for i in range(nn) for f in ([(L_(h, 0, i), L_(h, 0, i+1), L_(h, 1, i+1), L_(h, 1, i))[::-1 if fl else 1], (L_(h, 1, i), L_(h, 1, i+1), 4*nn+h)[::-1 if fl else 1]])]+[(L_(0, 0, i), L_(0, 0, i+1), L_(1, 0, i+1), L_(1, 0, i)) for i in range(nn)]; col = q.choice(((.030,.034,.040), (.030,.034,.040), (.10,.10,.10), (.17,.018,.010), (.09,.13,.11)))
            else: k_ = Vector((q.uniform(.85, 1.1), q.uniform(.85, 1.1), q.uniform(.62, .92))); vv, ff = [Vector((v.x*k_.x, v.y*k_.y, v.z*k_.z)) for v in iv], fc
            S.add([p0+r0@(v*s*.15) for v in vv], ff, col); E += [p1+r1@(v*s) for v in vv]
        o = S.obj(name, m, SUB, smooth=not shard); o.shape_key_add(name='Basis'); k = o.shape_key_add(name='out'); k.data.foreach_set('co', np.array([tuple(e) for e in E], np.float32).ravel()); return o, k
    G['bub'] = cloud('Bubbles', 620, (.75,.92,1), mat('bubble', kind='bubble'), .40, 8.0); G['shard'] = cloud('Shards', 190, (.16,.16,.16), mat('scrap', .5, .35, 'paint'), .62, 10, True, 3)
    def swarm(name, p0, p1, size, m, parent, sub=1, flat=1.):   # thousands of tiny beads: white water
        import bmesh; bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1); iv = np.array([v.co[:] for v in bm.verts]); fc = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free()
        n = len(p0); V0 = (p0[:,None]+iv[None]*(size*.25)[:,None,None]).reshape(-1,3); V1 = (p1[:,None]+iv[None]*size[:,None,None]).reshape(-1,3); F = (fc[None]+np.arange(n)[:,None,None]*len(iv)).reshape(-1,3).tolist()
        o = mesh(name, V0, F, (.8,.92,.97), m, parent, angle=3.2); o.shape_key_add(name='Basis'); k = o.shape_key_add(name='out'); k.data.foreach_set('co', V1.astype(np.float32).ravel()); return o, k
    g = np.random.default_rng(11); n = 12000; t = g.uniform(0, TAU, n); u = g.beta(1.05, 2.6, n); foam = mat('foam', kind='foam'); spray = mat('spray', kind='spray')
    clump = .75+.55*np.sin(3*t+1)*np.sin(7*t)+.3*np.sin(13*t+2); rr = 4.2+7.5*u*np.maximum(clump, .15); x1 = RING+g.normal(-.6, .9, n)*(1+2.2*u)-1.2*u
    G['foam'] = swarm('Foam', np.stack([RING+g.normal(0, .12, n), -4.15*np.sin(t), 4.15*np.cos(t)], -1), np.stack([x1, -rr*np.sin(t+.25*u), rr*np.cos(t+.25*u)], -1)+g.normal(0, .16, (n, 3)), (.012+.095*g.beta(1.0, 8, n))*(1+.8*u), foam, SUB, 2)
    n = 40; t = np.arange(n)/n*TAU*3+g.normal(0, .2, n); u = g.beta(1.3, 1.8, n); r1 = 4.5+5.2*u; x1 = RING+g.normal(-.8, .8, n)-1.6*u; G['mist'] = swarm('Mist', np.stack([RING+g.normal(0, .1, n), -4.2*np.sin(t), 4.2*np.cos(t)], -1), np.stack([x1, -r1*np.sin(t), r1*np.cos(t)], -1), .8+2.6*u*g.uniform(.6, 1.2, n), mat('mist', kind='mist'), SUB, 3); G['mist'][0].visible_shadow = False
    n = 1700; t = g.uniform(0, TAU, n); x = g.beta(1.1, 1.5, n); hull_r = R(RING+x*15.4)*.90; rr = hull_r-np.abs(g.normal(0, .26, n))
    G['wake'] = swarm('Wake', np.stack([RING+.2*x, -rr*np.sin(t), rr*np.cos(t)], -1), np.stack([RING+x*15.4, -rr*np.sin(t), rr*np.cos(t)], -1), .010+.050*g.beta(1.05, 8, n), foam, SUB)
    def jet(name, p, v, zend, n, spread, size, seed, per=8):          # beads travel exactly one pattern length per loop, so the stream never jumps
        g = np.random.default_rng(seed); T = (v[2]+math.sqrt(v[2]**2+2*9.8*(p[2]-zend)))/9.8; m = n//per; u0 = np.sort(g.random(m))/per; o_ = g.normal(0, 1, (m, 3)); sz = size*(.35+g.beta(1.2, 4, m)*1.6)
        def at(u): t = u*T; w = spread*(.12+u**1.3); return np.stack([p[0]+v[0]*t, p[1]+v[1]*t, p[2]+v[2]*t-4.9*t*t], -1)+np.tile(o_, (per, 1))*w[:, None]
        u = (np.arange(per)[:, None]/per+u0[None]).ravel(); return swarm(name, at(u), at(u+1/per), np.tile(sz, per)*(1+.4*u), spray, SUB)
    G['jets'] = [jet('JetA', (6.3, -.6, 3.75), (3.0, -.9, .4), 1.72, 5600, .15, .030, 21), jet('JetB', (18.6, -.9, 3.2), (-3.6, -.8, .8), 1.72, 5200, .14, .028, 22)]
    for o, k in G['jets']:                                             # swarm shrinks the start shape; a stream needs full-size beads in both
        a0 = o.data.shape_keys.key_blocks['Basis']; n_ = len(o.data.vertices)//12; A0 = np.empty(n_*36, np.float32); a0.data.foreach_get('co', A0); A0 = A0.reshape(n_, 12, 3); c0 = A0.mean(1, keepdims=True); A0 = c0+(A0-c0)*4; a0.data.foreach_set('co', A0.ravel()); o.data.vertices.foreach_set('co', A0.ravel())
    for p_ in ((6.3, -.45, 3.75), (18.75, -.75, 3.2)): S = Soup(); S.cyl((p_[0]-.5, p_[1]+.15, p_[2]), (p_[0]+.1, p_[1], p_[2]), .13, (.30,.05,.03), 18); S.obj('Burst pipe', mat('paint', .5, 0, 'paint'), SUB)
    g = np.random.default_rng(31); n = 5200; ang = g.uniform(0, TAU, n); rad = np.abs(g.normal(0, 1, n)); lft = g.random(n) < .5; cx = np.where(lft, 8.35, 16.3); cy = np.where(lft, -1.2, -1.4)      # splash where the jets hit the deck, thrown up and outward
    b0 = np.stack([cx+rad*.35*np.cos(ang), cy+rad*.30*np.sin(ang), np.full(n, 1.75)], -1); up = np.stack([cx+rad*1.25*np.cos(ang), cy+rad*1.0*np.sin(ang), 1.76+np.abs(g.normal(0, .42, n))*np.exp(-.5*rad)], -1); G['boil'] = swarm('Splash', b0, up, .012+.045*g.beta(1.1, 6, n), spray, SUB)
    n = 5200; x = g.uniform(4.2, 29, n); w_ = np.sqrt(np.maximum((R(x)*.92)**2-1.2, .1)); y = -w_*g.uniform(.0, 1, n)**.6; pt = np.stack([x, y, g.normal(.01, .02, n)], -1)[np.sin(x*2.1+y*1.7)+np.sin(x*.9-y*2.6)+g.normal(0, .5, n) > .55]; G['scum'] = swarm('Scum', pt, pt+g.normal(0, .12, pt.shape)*[1, 1, .15], .012+.045*g.beta(1.1, 5, len(pt)), spray, SUB)      # foam streaks riding on the rising surface
    # wreckage bulldozed ahead of the tail: bent plate, pipes, cabinets
    q = random.Random(8); S = Soup()
    for i in range(150):
        rad = 3.45*math.sqrt(q.random()); a_ = q.uniform(0, TAU); c = Vector((RING+q.uniform(.0, 1.0)+(3.5-rad)*.62*q.random(), rad*math.cos(a_), rad*math.sin(a_))); M = Matrix.Translation(c)@Euler([q.uniform(0, 6.3) for _ in range(3)]).to_matrix().to_4x4(); col = q.choice(((.10,.18,.14), (.17,.19,.21), (.22,.20,.15), (.07,.08,.09), (.17,.020,.012), (.16,.10,.03), (.15,.15,.14), (.07,.08,.09)))
        if i % 3 == 0:                              # bent sheet
            w, h, bend = q.uniform(.5, 1.5), q.uniform(.4, 1.0), q.uniform(-1.6, 1.6); nn = 7; V = [M@Vector((w*(k/(nn-1)-.5), sg*h/2+.1*math.sin(3*k), e+bend*w*((k/(nn-1)-.5)**2)+.10*math.sin(2.3*k+sg))) for e in (0, .04) for k in range(nn) for sg in (-1, 1)]; m2 = 2*nn
            S.add(V, [(2*k, 2*k+1, 2*k+3, 2*k+2) for k in range(nn-1)]+[(m2+2*k, m2+2*k+2, m2+2*k+3, m2+2*k+1) for k in range(nn-1)]+[(2*k, 2*k+2, m2+2*k+2, m2+2*k) for k in range(nn-1)]+[(2*k+1, m2+2*k+1, m2+2*k+3, 2*k+3) for k in range(nn-1)], col)
        elif i % 3 == 1:                            # kinked pipe
            pt = M@Vector((0, 0, 0)); d_ = M.to_3x3()@Vector((1, 0, 0)); e_ = M.to_3x3()@Vector((.5, .8, .2)).normalized(); l = q.uniform(.4, 1.3); w = q.uniform(.04, .11); S.cyl(pt-d_*l, pt, w, col, 12); S.cyl(pt, pt+e_*l*.8, w, col, 12)
        elif i % 6 == 2:                            # torn deck grating
            w, h = q.uniform(.7, 1.3), q.uniform(.5, .9); [S.box((-w/2+w*k_/6, 0, .10*math.sin(k_)), (.035, h, .05), (.13,.14,.15), M) for k_ in range(7)]; [S.box((0, -h/2+h*k_/3, 0), (w, .03, .03), (.13,.14,.15), M) for k_ in range(4)]
        else: S.box((0, 0, 0), (q.uniform(.3, .9), q.uniform(.2, .6), q.uniform(.3, .9)), col, M); S.box((0, 0, .1), (q.uniform(.2, .5), .66, q.uniform(.1, .3)), (.07,.08,.09), M); S.cyl(M@Vector((.2, .3, 0)), M@Vector((.2, .42, 0)), .10, (.30,.16,.05), 14)
    G['wreck'] = empty('WRECK', (RING-.4, 0, 0), TAIL); o = S.obj('Wreck', mat('scrap', .5, .35, 'paint'), G['wreck'], .012); o.location = (-(RING-.4), 0, 0)
    # the sawn edge of the cutaway
    S = Soup(); xs = np.linspace(RING+3.4, 36.1, 90)
    for t in (a, b):
        for k0, k1, col in ((1.004, .945, (.58,.58,.55)),):
            V = [(x, -float(R(x))*k*math.sin(t), float(R(x))*k*math.cos(t)) for x in xs for k in (k0, k1)]; S.add(V+[(p[0], p[1]-.012, p[2]) for p in V], [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(89)]+[(180+2*i, 182+2*i, 183+2*i, 181+2*i) for i in range(89)], col)
    G['edge'] = S.obj('CutEdge', mat('paint', .5, 0, 'paint'), SUB, smooth=False)
    return G

FISH = []
def build_fish(n=95, seed=5, skip=()):
    """A loose school of silver fish for scale and life near the surface."""
    q = random.Random(seed); S = Soup(); FISH.clear()
    for i_f in range(n):
        a = q.gauss(0, 1); c = Vector((a*13, q.gauss(0, 7), q.gauss(0, 4.2)+.10*a*a)); k = q.uniform(.55, 1.05); M = Matrix.Translation(c)@Euler((0, q.gauss(0, .10), q.gauss(0, .18))).to_matrix().to_4x4(); cv = q.uniform(-.16, .16); V, F = [], []; m = 8; FISH.append(c)
        if i_f in skip: continue
        for i, (x, h) in enumerate(((.95,.03), (.76,.13), (.42,.22), (0,.235), (-.40,.16), (-.80,.045))):
            for j in range(m): t = TAU*j/m; V.append((x*k, (cv*x*x+.52*h*math.sin(t))*k, h*k*math.cos(t)))
        F = [(i*m+j, i*m+(j+1)%m, (i+1)*m+(j+1)%m, (i+1)*m+j) for i in range(5) for j in range(m)]; t0 = len(V); V += [(-.78*k, cv*.6*k, 0), (-1.10*k, cv*1.2*k, .19*k), (-.95*k, cv*k, 0), (-1.10*k, cv*1.2*k, -.19*k), (.25*k, 0, .19*k), (-.15*k, 0, .36*k), (-.25*k, 0, .17*k)]; F += [(t0, t0+1, t0+2), (t0, t0+2, t0+3), (t0+4, t0+5, t0+6)]
        i0 = len(S.V); S.add([M@Vector(v) for v in V], F, (.20,.27,.31))
        for i in range(5*m+m): 
            if (i % m) in (0, 1, 7): S.C[i0+i] = (.02,.05,.08)
    return S.obj('Fish', mat('fish', .34, .35))
def build_piano():
    """Grand piano, 1.5 m, black lacquer, raised lid, on one steel post whose foot is the size of a stamp."""
    S = Soup(); K = (.012,.012,.014); GOLD = (.6,.36,.1)
    out = [(-.74,-.75),(.74,-.75),(.74,-.35),(.72,-.05),(.60,.20),(.42,.36),(.26,.55),(.08,.74),(-.18,.86),(-.44,.86),(-.64,.78),(-.74,.60)]
    P = []
    for i in range(len(out)):                      # Catmull-Rom outline, straight front and spine
        p0, p1, p2, p3 = (Vector((*out[(i+d) % len(out)], 0)) for d in (-1, 0, 1, 2))
        if i in (0, 1, 11): P.append(p1); continue
        P += [.5*((2*p1)+(p2-p0)*t+(2*p0-5*p1+4*p2-p3)*t*t+(3*p1-p0-3*p2+p3)*t**3) for t in (0, .25, .5, .75)]
    n = len(P)
    def slab(z0, z1, k, col, M=None):
        V = [Vector((p.x*k, p.y*k, z)) for z in (z0, z1) for p in P]; S.add([M@v for v in V] if M else V, [tuple(range(n))[::-1], tuple(range(n, 2*n))]+[(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)], col)
    slab(.55, .86, 1, K); slab(.861, .868, .93, (.42,.17,.05)); [S.cyl((-.60+i*.062, -.45, .885), (-.62+i*.040, .74-i*.045, .885), .006, (.85,.70,.40), 6) for i in range(19)]; S.box((0, -.44, .885), (1.25, .09, .03), GOLD); S.cyl((-.66, -.40, .885), (-.60, .78, .885), .035, GOLD, 10); S.cyl((.62, -.40, .885), (-.30, .76, .885), .035, GOLD, 10); lid = Matrix.Translation((-.74, 0, .87))@Matrix.Rotation(math.radians(-38), 4, 'Y')@Matrix.Translation((.74, 0, 0)); slab(0, .025, 1.01, K, lid); slab(-.006, -.001, .95, (.34,.135,.036), lid)
    S.box((0, -.86, .64), (1.48, .24, .10), K); S.box((0, -.87, .70), (1.24, .16, .02), (.85,.83,.76))
    for i in range(36):
        if i % 7 not in (2, 6): S.box((-.61+(i+.5)*1.24/36*1.0, -.84, .72), (.017, .10, .022), (.01,.01,.01))
    S.box((0, -.60, 1.0), (.62, .02, .24), K); S.cyl((.55, .05, .87), (.30, .05, 1.55), .012, K, 10)
    S.cyl((0, 0, .55), (0, 0, .42), .16, GOLD, 24, .06); S.cyl((0, 0, .42), (0, 0, .10), .062, (.62,.65,.70), 28, .030); S.cyl((0, 0, .10), (0, 0, .0), .030, (.62,.65,.70), 28, .011)
    o = S.obj('Piano', mat('lacquer', .07, 0, coat=1), None, .006); return o
def build_stamp():
    w, h = .022, .026; S = Soup(); V = []; c = 11
    for sx, sy, ax, m in ((-1,-1,(1,0),c), (1,-1,(0,1),c+2), (1,1,(-1,0),c), (-1,1,(0,-1),c+2)):   # perforated edge
        L = w if ax[0] else h
        for i in range(m*8):
            u = i/(m*8); q = .5*(1+math.cos(u*m*TAU)); d = .00075*q; V.append((sx*w/2+ax[0]*L*u+(-ax[1])*d, sy*h/2+ax[1]*L*u+ax[0]*d, 0))
    n = len(V); T_ = [(x, y, .00010) for x, y, _ in V]; a_, b_ = w*.42, h*.42; I_ = [(max(-a_, min(a_, x)), max(-b_, min(b_, y)), z) for x, y, z in T_]
    S.add([tuple(1000*c_ for c_ in v) for v in V+T_+I_+[(-a_, -b_, .00010), (a_, -b_, .00010), (a_, b_, .00010), (-a_, b_, .00010)]], [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)]+[(n+i, n+(i+1)%n, 2*n+(i+1)%n, 2*n+i) for i in range(n)]+[(3*n, 3*n+1, 3*n+2, 3*n+3)], (.85,.83,.76))      # built 1000 times larger, scaled down: clean normals
    o = S.obj('Stamp', mat('stamp', .75, 0, 'stamp'), smooth=False); o.scale = (.001,)*3; return o
def build_telescope():
    """Brass spyglass, three draws; same direction as the ship's tail (closes toward +X)."""
    root = empty('SCOPE'); BRASS = (1.,.47,.17)
    def tube(name, x0, x1, r, body, parent):
        pr = [(x0, r*.82), (x0, r*1.10), (x0+.25, r*1.13), (x0+.5, r*1.10), (x0+.52, r), (x1-.6, r), (x1-.58, r*1.09), (x1-.3, r*1.13), (x1, r*1.09), (x1, r*.82), (x0, r*.82)]
        n = 72; V = [(x, q*math.sin(TAU*i/n), q*math.cos(TAU*i/n)) for i in range(n) for x, q in pr]; m = len(pr)
        C = [body if j in (4, 5) else BRASS for i in range(n) for j in range(m)]
        return mesh(name, V, [(i*m+j, i*m+j+1, ((i+1)%n)*m+j+1, ((i+1)%n)*m+j) for i in range(n) for j in range(m-1)], C, mat('brass', .24, 1., 'brass'), parent, angle=.4)
    a = tube('Barrel', -2, 7, 1.75, BRASS, root); G = Soup(); n = 72; xs = np.linspace(-1.35, 6.25, 10)
    mesh('Grip', [(x, 1.80*math.sin(TAU*i/n), 1.80*math.cos(TAU*i/n)) for x in xs for i in range(n+1)], [(i*(n+1)+j, i*(n+1)+j+1, (i+1)*(n+1)+j+1, (i+1)*(n+1)+j) for i in range(9) for j in range(n)], (.23,.105,.06), mat('leather', .55, 0, 'leather'), root, p0=np.array([(3*i/n, x/3.77, x) for x in xs for i in range(n+1)]))
    for x in (-1.25, 6.12):                         # stitching
        for i in range(60): t = TAU*i/60; M = Matrix.Rotation(-t, 4, 'X'); G.box((x, 0, 1.815), (.035, .11, .035), (.75,.62,.40), M)
    for x in (-1.42, 2.4, 2.62, 6.33): G.V, G.F, G.C = G.V, G.F, G.C; m0 = len(G.V); G.add([(x+.05*math.cos(TAU*j/8), (1.81+.05*math.sin(TAU*j/8))*math.sin(TAU*i/n), (1.81+.05*math.sin(TAU*j/8))*math.cos(TAU*i/n)) for i in range(n) for j in range(8)], [(i*8+j, i*8+(j+1)%8, ((i+1)%n)*8+(j+1)%8, ((i+1)%n)*8+j) for i in range(n) for j in range(8)], BRASS)
    G.obj('Rings', mat('brass', .24, 1., 'brass'), root); a = a; m1 = empty('D1', parent=root); b = tube('Draw1', -9.2, -1.2, 1.38, BRASS, m1); m2 = empty('D2', parent=m1); c = tube('Draw2', -16, -8.4, 1.05, BRASS, m2)
    nr, nt = 14, 64; V = [(6.50+.52*math.cos(.5*math.pi*i/(nr-1))**1.0, 1.52*math.sin(.5*math.pi*i/(nr-1))*math.sin(TAU*j/nt), 1.52*math.sin(.5*math.pi*i/(nr-1))*math.cos(TAU*j/nt)) for i in range(nr) for j in range(nt)]
    mesh('Lens', V, [(i*nt+j, i*nt+(j+1)%nt, (i+1)*nt+(j+1)%nt, (i+1)*nt+j) for i in range(nr-1) for j in range(nt)], (.004,.010,.022), mat('lens', .03, 0, coat=1), root, angle=3.2)
    return root, m1, m2
def build_snow(n=1500, seed=2):
    q = random.Random(seed); S = Soup()
    for _ in range(n):
        p = Vector((q.uniform(-75, 70), q.uniform(-60, 45), q.uniform(-35, 40))); s = q.uniform(.015, .06)
        S.add([p+Vector(d)*s for d in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1))], [(0,2,4),(2,1,4),(1,3,4),(3,0,4),(2,0,5),(1,2,5),(3,1,5),(0,3,5)], (.6,.8,.9))
    return S.obj('Snow', mat('snow', .8))
def build_world():
    sc = bpy.context.scene; sc['deep'] = 0.
    w = bpy.data.worlds.new('Sea'); sc.world = w; w.use_nodes = True; N = NT(w.node_tree)
    N.n('ShaderNodeOutputWorld', _0=N.n('ShaderNodeBackground', _0=water_rgb(N, N.n('ShaderNodeTexCoord').outputs['Generated']), _1=1.))
    def sun(name, rot, e, col, ang):
        l = bpy.data.lights.new(name, 'SUN'); l.energy = e; l.color = col; l.angle = math.radians(ang); o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.rotation_euler = [math.radians(v) for v in rot]; return o
    return dict(key=sun('Key', (28, -22, 0), 6.8, (.82,.95,1), 6), rim=sun('Rim', (-68, 12, 0), 3.4, (.35,.75,1), 12), fill=sun('Fill', (78, 0, 18), 2.0, (.55,.80,1), 30))


def build_tv():
    """Wooden 1960s television on a sideboard, in a closed little room. Screen centre = origin, looking toward -Y."""
    T = empty('TV'); W, Hh = .250, .1875; wood = mat('walnut', .30, 0, 'wood', .5); ON = (1, 1, 1)
    def ring(k, y, n=96, p=5.): return [(W*k*math.copysign(abs(math.cos(TAU*i/n))**(2/p), math.cos(TAU*i/n)), y, Hh*k*math.copysign(abs(math.sin(TAU*i/n))**(2/p), math.sin(TAU*i/n))) for i in range(n)]
    V = [(0, -.012, 0)]; n = 96; ks = np.linspace(0, 1, 13)[1:]
    for k in ks: V += ring(k, -.012*(1-k*k))
    F = [(0, 1+(i+1)%n, 1+i) for i in range(n)]+[(1+j*n+i, 1+j*n+(i+1)%n, 1+(j+1)*n+(i+1)%n, 1+(j+1)*n+i) for j in range(len(ks)-1) for i in range(n)]
    scr = mesh('Screen', V, F, ON, mat('screen', kind='screen'), T, angle=3.2, glow=1, fr=0, gloss=1, p0=np.array([(v[0]/(2*W)+.5, v[2]/(2*Hh)+.5, 0) for v in V], np.float32))
    def rim(name, prof, col, m):                  # rounded frames round the tube
        P = [ring(k, y) for k, y in prof]; V = [v for r_ in P for v in r_]; mesh(name, V, [(j*n+i, j*n+(i+1)%n, (j+1)*n+(i+1)%n, (j+1)*n+i) for j in range(len(P)-1) for i in range(n)], col, m, T, angle=.5)
    rim('Mask', ((.985, .004), (1.0, -.004), (1.06, -.020), (1.085, -.024)), (.035,.033,.030), mat('tvmask', .55)); rim('Trim', ((1.085, -.020), (1.09, -.030), (1.105, -.032), (1.12, -.028), (1.122, -.016)), (.85,.56,.22), mat('tvgold', .22, 1.))
    S = Soup(); x0, x1, z0, z1 = -.325, .475, -.262, .262; cx, w = (x0+x1)/2, x1-x0; t = .022                                      # cabinet: four boards, so the front is recessed
    for c, d in (((cx, .17, z1), (w+t, .44, t)), ((cx, .17, z0), (w+t, .44, t)), ((x0, .17, 0), (t, .44, z1-z0)), ((x1, .17, 0), (t, .44, z1-z0)), ((cx, .38, 0), (w, .01, z1-z0))): S.box(c, d, ON)
    for sx in (x0+.05, x1-.05):
        for y in (.0, .33): S.cyl((sx, y, z0-.01), (sx+(.02 if sx > 0 else -.02), y+(-.015 if y < .1 else .015), -.375), .017, ON, 20, .010)
    S.obj('Cabinet', wood, T, .006)
    V = ring(1.12, -.018); O = []
    for v in V: a, b = v[0]/(1.12*W), v[2]/(1.12*Hh); q = max(abs(a), abs(b)); O.append(((x0+.300)/2+a/q*(.300-x0)/2, -.018, b/q*z1))
    mesh('Fascia', V+O, [(i, n+i, n+(i+1)%n, (i+1)%n) for i in range(n)], (.62,.55,.42), mat('tvface', .42, 0, None, .2), T, smooth=False)
    S = Soup(); S.box((.3875, -.010, 0), (.175, .012, z1-z0), (.10,.075,.055))                                                       # control panel: speaker slats, two dials, small knobs
    for i in range(15): S.box((.3875, -.020, -.225+i*.0145), (.150, .012, .0065), (.55,.40,.20))
    S.obj('Panel', mat('tvpanel', .5), T, .0015); S = Soup()
    for z, r in ((.185, .042), (.085, .042)):
        S.cyl((.3875, -.016, z), (.3875, -.030, z), r, (.80,.55,.24), 48, r*.96); S.cyl((.3875, -.030, z), (.3875, -.058, z), r*.52, (.92,.86,.72), 40, r*.46); S.box((.3875, -.060, z+r*.2), (.004, .004, r*.42), (.25,.10,.05))
        for i in range(12): a = TAU*i/12; S.box((.3875+r*.80*math.sin(a), -.0312, z+r*.80*math.cos(a)), (.004, .002, .004), (.12,.06,.03))
    for x in (.345, .3875, .430): S.cyl((x, -.014, .018), (x, -.036, .018), .0095, (.92,.86,.72), 24, .008)
    S.obj('Dials', mat('tvgold2', .28, .55), T, .0008); S = Soup()                                                                    # rabbit ears
    S.cyl((.06, .14, z1+.008), (.06, .14, z1+.045), .050, (.05,.045,.04), 40, .030)
    for dx in (-.30, .24): a = Vector((.06, .14, z1+.045)); b = a+Vector((dx, .02, .46)); S.cyl(a, a.lerp(b, .5), .0042, (.8,.8,.82), 12); S.cyl(a.lerp(b, .5), b, .0028, (.8,.8,.82), 12); S.cyl(b, b+Vector((dx, 0, .46)).normalized()*.012, .006, (.8,.8,.82), 12)
    S.obj('Ears', mat('chrome', .18, 1.), T)
    S = Soup(); S.box((0, .30, -.395), (2.6, .95, .035), ON); S.box((0, .33, -.86), (2.4, .85, .90), ON); S.obj('Sideboard', wood, T, .006)
    r = 2.2; S = Soup(); S.add([(-r, .84, -1.4), (r, .84, -1.4), (r, .84, 1.7), (-r, .84, 1.7)], [(0, 1, 2, 3)], (1, 1, 1)); S.obj('Wallpaper', mat('wallpaper', .85, 0, 'wall'), T, smooth=False)
    S = Soup(); q = (.20,.13,.08); y0 = -3.2
    S.add([(-r, y0, -1.4), (r, y0, -1.4), (r, .84, -1.4), (-r, .84, -1.4), (-r, y0, 1.7), (r, y0, 1.7), (r, .84, 1.7), (-r, .84, 1.7)], [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (0, 3, 7, 4), (1, 5, 6, 2)], q); S.obj('Room', mat('room', .9), T, smooth=False)
    S = Soup(); lx, ly = -.62, .36; S.cyl((lx, ly, -.377), (lx, ly, -.36), .085, (.7,.42,.16), 40); S.cyl((lx, ly, -.36), (lx, ly, -.20), .060, (.75,.30,.08), 40, .075); S.cyl((lx, ly, -.20), (lx, ly, -.06), .075, (.75,.30,.08), 40, .022); S.cyl((lx, ly, -.06), (lx, ly, .05), .008, (.8,.6,.3), 16); S.obj('LampBase', mat('ceramic', .15, 0, None, 1.), T)
    n2 = 48; V = [(lx+q_*math.sin(TAU*i/n2), ly+q_*math.cos(TAU*i/n2), z) for z, q_ in ((.0, .19), (.29, .115)) for i in range(n2)]; o = mesh('Shade', V, [(i, (i+1)%n2, n2+(i+1)%n2, n2+i) for i in range(n2)], (1.,.60,.26), mat('glow', kind='glow'), T, glow=1.15); o.visible_shadow = False
    def light(name, loc, e, col, size, look):
        l = bpy.data.lights.new(name, 'AREA'); l.energy = e; l.color = col; l.size = size; o = bpy.data.objects.new(name, l); bpy.context.scene.collection.objects.link(o); o.parent = T; o.location = loc; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = (Vector(look)-Vector(loc)).to_track_quat('-Z', 'Y'); return o
    L = [light('LampL', (-.62, .20, .62), 9, (1.,.62,.30), .25, (-.45, .60, -.1)), light('RoomKey', (-1.2, -1.9, 1.35), 30, (1.,.74,.48), .7, (0, 0, -.1)), light('TubeGlow', (0, -.10, 0), 1.6, (.72,.86,1.), .3, (0, -1, -.35))]
    return T, scr, L

def build_barrel():
    """A plain 200-litre steel drum. Built ten times larger and scaled down, so textures and folds keep their detail."""
    B = empty('BARREL'); rr, hh = 2.92, 4.40; pr = [(0, -4.18), (1.5, -4.18), (2.70, -4.18), (2.76, -4.40), (3.0, -4.42), (3.02, -4.28), (rr, -4.18)]
    for z in np.linspace(-4.05, 4.05, 110): pr.append((rr+.13*math.exp(-((abs(z)-1.45)/.16)**2)+.035*math.exp(-((abs(abs(z)-3.1))/.10)**2), z))
    pr += [(a, -b) for a, b in pr[:7][::-1]]; n = 170; m = len(pr); t = np.linspace(0, TAU, n); P = np.array(pr); V = np.stack([np.outer(P[:,0], np.sin(t)), -np.outer(P[:,0], np.cos(t)), np.repeat(P[:,1:2], n, 1)], -1).reshape(-1, 3)
    F = [(i*n+j, i*n+j+1, (i+1)*n+j+1, (i+1)*n+j) for i in range(m-1) for j in range(n-1)]; z = V[:,2]; T_ = np.tile(t, m); col = np.where((np.abs(z) < 1.32)[:, None], np.array((.62,.60,.52)), np.array((.60,.150,.020)))
    st = knots(12, 7, 0, 1, .8); st2 = knots(13, 11, 0, 1, .5); env = np.clip(1-(np.abs(z)/4.15)**2.4, 0, 1)
    o = mesh('Drum', V, F, col, mat('hull', .42, .15, 'hull', .18), B, angle=.5, glass=0, heat=0, torn=0, peek=0, p0=np.stack([T_/TAU*1.0, z/11., np.full(len(V), 100.)], -1)); ph = (z+.9*st2(T_))/2.6
    o.data.attributes.new('fold', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.stack([ph+5*T_/TAU, ph-5*T_/TAU, np.clip(env*1.3, 0, 1)], -1).astype(np.float32).ravel())
    def sq(c, a, b, f, short, tw):
        q = 1-env*(a+b*st(T_+.35*c[:,2]))-env*f*diamond(c[:,2]+.9*st2(T_), T_, 2.6, 5); an = tw*c[:,2]/4.4*env**.3; x, y = c[:,0]*q, c[:,1]*q; ca, sa = np.cos(an), np.sin(an); zz = c[:,2]*(1-short)
        return np.stack([x*ca-y*sa+1.05*short*3*env*np.sin(zz*.62+.5), (x*sa+y*ca)*(1-.62*short*(.35+env)), zz+.62*short*2*x*.30], -1)
    k1 = key_shape(o, 'press', lambda c: sq(c, .03, .10, .03, .01, 0)); k2 = key_shape(o, 'crushed', lambda c: sq(c, .16, .42, .26, .34, .75)); o.scale = (.1,)*3; return B, o, k1, k2

def build_barrel_bubbles():
    """Air squeezed out of the drum: starts on its skin, bursts outward, then climbs."""
    import bmesh; out = []
    for name, n, sub, size, kind, seed in (('DrumAir', 260, 2, .050, 'bubble', 41), ('DrumFoam', 2600, 1, .017, 'foam', 42)):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1); iv = np.array([v.co[:] for v in bm.verts]); fc = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free()
        g = np.random.default_rng(seed); t = g.uniform(0, TAU, n); z = g.uniform(-.38, .38, n); u = g.beta(1.2, 2.2, n); rad = np.stack([np.sin(t), np.cos(t), np.zeros(n)], -1); p0 = rad*.24+np.stack([0*z, 0*z, z], -1); p1 = p0+rad*(.12+.75*u)[:, None]+g.normal(0, .07, (n, 3))+np.stack([0*z, 0*z, .35+1.5*g.beta(1.6, 1.6, n)], -1); sz = size*(.25+g.beta(1.1, 3.5, n)*1.6)
        V0 = (p0[:, None]+iv[None]*(sz*.3)[:, None, None]).reshape(-1, 3); V1 = (p1[:, None]+iv[None]*sz[:, None, None]).reshape(-1, 3); F = (fc[None]+np.arange(n)[:, None, None]*len(iv)).reshape(-1, 3).tolist()
        o = mesh(name, V0, F, (.8,.92,.97), mat(kind, kind=kind), None, angle=3.2); o.shape_key_add(name='Basis'); k = o.shape_key_add(name='out'); k.data.foreach_set('co', V1.astype(np.float32).ravel()); out.append((o, k))
    return out
