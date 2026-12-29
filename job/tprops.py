"""tprops.py : test pictures of the props, one number = one shot. Reads FRAMES, OUT, SPP."""
import bpy, os, sys, math, time
from mathutils import Vector, Matrix, Euler
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import props
S = bpy.context.scene; V = Vector; pi = math.pi
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
S.render.engine = 'CYCLES'; c = S.cycles; c.samples = int(os.environ.get('SPP', 96)); c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.use_denoising = True; c.max_bounces = 8; c.transparent_max_bounces = 16; c.glossy_bounces = 4; c.transmission_bounces = 6; c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 6; c.sample_clamp_direct = 0
S.render.resolution_x, S.render.resolution_y = 360, 640; S.view_settings.view_transform = 'AgX'
for l in ('AgX - Punchy', 'Punchy'):
    try: S.view_settings.look = l; break
    except TypeError: pass
SUN_U, SUN_EL = .605, math.radians(70)
def sky(sun_az, k=1.0):
    """sun_az = compass angle (radians, from +X) where the sun of the picture stands"""
    w = bpy.data.worlds.get('T') or bpy.data.worlds.new('T'); S.world = w; w.use_nodes = True; t = w.node_tree; t.nodes.clear(); n = t.nodes.new; tc, mp, e, b, o = n('ShaderNodeTexCoord'), n('ShaderNodeMapping'), n('ShaderNodeTexEnvironment'), n('ShaderNodeBackground'), n('ShaderNodeOutputWorld'); e.image = bpy.data.images.load(H + '/hdr/sky.hdr', check_existing=True); a0 = (.5 - SUN_U) * 2 * pi; mp.inputs['Rotation'].default_value = (0, 0, a0 - sun_az)
    t.links.new(tc.outputs[0], mp.inputs[0]); t.links.new(mp.outputs[0], e.inputs[0]); t.links.new(e.outputs[0], b.inputs[0]); b.inputs[1].default_value = k; t.links.new(b.outputs[0], o.inputs[0]); w.cycles.sampling_method = 'MANUAL'; w.cycles.sample_map_resolution = 2048
def ground(tex='sand', size=.6, z=0, wet=0.0, noise_h=.006, box=1.6):
    m = bpy.data.materials.get('G_' + tex) or bpy.data.materials.new('G_' + tex); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = lambda k, **kw: (lambda q: ([setattr(q, a, b) for a, b in kw.items()], q)[1])(t.nodes.new('ShaderNode' + k)); g = lambda f, d: (lambda i: (setattr(i.image.colorspace_settings, 'name', 'Non-Color' if d else 'sRGB'), i)[1])(n('TexImage', image=bpy.data.images.load(H + '/hdr/%s_%s.jpg' % (tex, f), check_existing=True)))
    tc, mp, p, o, nm, ar, h = n('TexCoord'), n('Mapping'), n('BsdfPrincipled'), n('OutputMaterial'), n('NormalMap'), n('SeparateColor'), n('HueSaturation'); mp.inputs['Scale'].default_value = (1 / size,) * 3; t.links.new(tc.outputs['Object'], mp.inputs[0]); I = {f: g(f, f != 'diff') for f in ('diff', 'nor_gl', 'arm')}
    for i in I.values(): t.links.new(mp.outputs[0], i.inputs[0])
    h.inputs['Value'].default_value = 1.25 if wet < .5 else .8; h.inputs['Saturation'].default_value = 1.1; t.links.new(I['diff'].outputs[0], h.inputs['Color']); t.links.new(h.outputs[0], p.inputs['Base Color']); t.links.new(I['nor_gl'].outputs[0], nm.inputs['Color']); t.links.new(nm.outputs[0], p.inputs['Normal']); t.links.new(I['arm'].outputs[0], ar.inputs[0]); t.links.new(ar.outputs[1], p.inputs['Roughness']); p.inputs['Coat Weight'].default_value = wet; p.inputs['Coat Roughness'].default_value = .12; t.links.new(p.outputs[0], o.inputs[0])
    import mathutils; k = 160; vs = []; 
    for j in range(k + 1):
        for i in range(k + 1): x, y = (i / k - .5) * box, (j / k - .5) * box; vs.append((x, y, z + noise_h * mathutils.noise.fractal(V((x * 9, y * 9, 3)), 1., 2., 4)))
    me = bpy.data.meshes.new('G'); me.from_pydata(vs, [], [(j * (k + 1) + i, j * (k + 1) + i + 1, (j + 1) * (k + 1) + i + 1, (j + 1) * (k + 1) + i) for j in range(k) for i in range(k)]); me.shade_smooth(); me.materials.append(m); ob = bpy.data.objects.new('G', me); S.collection.objects.link(ob); return ob
CAM = bpy.data.objects.new('C', bpy.data.cameras.new('C')); S.collection.objects.link(CAM); S.camera = CAM; CAM.data.clip_start = .005
def look(pos, to, lens=50, f=2.8, focus=None, roll=0):
    p, q = V(pos), V(to); CAM.location = p; CAM.rotation_euler = ((q - p).to_track_quat('-Z', 'Y') @ Euler((0, 0, roll)).to_quaternion()).to_euler(); CAM.data.lens = lens; d = CAM.data.dof; d.use_dof = True; d.aperture_fstop = f; d.focus_distance = ((V(focus) if focus else q) - p).dot((q - p).normalized())
def put(name, loc, rot): R = bpy.data.objects[name + '_ROOT']; R.location = loc; R.rotation_mode = 'XYZ'; R.rotation_euler = rot; return R
def only(*n):
    props.load(list(n)); bpy.context.view_layer.update()
def phone_shot(i):
    only('PHONE'); props.gain(1.6)
    if i == 0: sky(2.2); props.screen('hold', 3); put('PHONE', (0, 0, 0), (math.radians(66), 0, .16)); look((0, -.30, .05), (0, 0, 0), 60, 5.6)
    if i == 1: sky(1.7); props.screen('home_nosignal'); R = put('PHONE', (0, 0, .02), (math.radians(28), math.radians(-8), .35)); look((-.07, -.17, .20), (-.004, .012, .025), 60, 5.6, focus=(-.02, .04, .03))
    if i == 2: sky(1.2); props.screen('dead', 1); put('PHONE', (0, 0, 0), (math.radians(52), 0, -.25)); look((.02, -.28, .06), (0, 0, 0), 60, 5.6)
    if i == 3: sky(-1.6); put('PHONE', (0, 0, 0), (math.radians(80), 0, pi + .5)); look((-.06, -.26, .05), (0, 0, 0), 60, 5.6)
    if i == 4: sky(2.6); ground(); props.screen('incoming', .45); put('PHONE', (0, 0, .004), (math.radians(3), math.radians(2), .5)); look((.04, -.17, .16), (0, .006, .005), 55, 4)
def crab_shot(i):
    only('CRAB'); r = math.radians
    if i == 10: sky(-2.3); ground(); props.crab(.3, 'idle'); put('CRAB', (0, 0, 0), (0, 0, .35)); look((.03, -.36, .085), (0, -.02, .045), 60, 4, focus=(0, -.05, .06))
    if i == 11: sky(-.9); ground(); props.crab(1, 'look_up'); put('CRAB', (0, 0, 0), (0, 0, -.5)); look((-.08, -.52, .22), (0, 0, .03), 55, 2.8)
    if i == 12: sky(-2.2); ground(); props.crab(.8, 'stare'); put('CRAB', (0, 0, 0), (0, 0, 0)); look((.02, -.55, .27), (0, -.01, .04), 60, 2.8)
    if i == 13: sky(-2.2); ground(); props.crab(2.6, 'offended', start=3.25 * 60 / 112, beat0=0.); put('CRAB', (0, 0, 0), (0, 0, .1)); look((.02, -.55, .27), (0, -.01, .05), 55, 2.8)
    if i >= 20: sky(-2.2); ground(); props.crab((i - 20) * 60 / 112 * .5 + .02, 'dance', beat0=0.); put('CRAB', (0, 0, 0), (0, 0, 0)); look((.05, -.62, .42), (0, -.01, .05), 50, 2.8)
def bank_shot(i):
    if i < 40:
        only('BAG'); sky(-.8 if i == 30 else 2.3); ground('wet', .7, wet=.9); put('BAG', (0, 0, .002), (0, 0, .45 if i == 30 else -.3))
        if i == 30: look((.03, -.56, .40), (0, .01, .02), 50, 2.8)
        else: look((.02, -.33, .20), (0, -.02, .02), 50, 3.5)
    else:
        only('POWERBANK'); props.bank('on'); sky(2.2)
        if i == 40: put('POWERBANK', (0, 0, 0), (math.radians(64), 0, .2)); look((0, -.34, .07), (0, 0, 0), 60, 5.6)
        if i == 41: put('POWERBANK', (0, 0, 0), (math.radians(50), 0, -.2)); look((0, -.62, .25), (0, 0, 0), 50, 2.8)
        if i == 42: ground(); put('POWERBANK', (0, 0, .004), (0, 0, -.5)); look((.03, -.19, .16), (0, .0, .015), 50, 4)
SHOTS = {i: (phone_shot, i) for i in range(5)} | {i: (crab_shot, i) for i in list(range(10, 14)) + list(range(20, 28))} | {i: (bank_shot, i) for i in (30, 31, 40, 41, 42)}
def main():
    for f in map(int, os.environ['FRAMES'].split(',')):
        t = time.time()
        for o in list(bpy.data.objects):
            if o.name.startswith('G') and o.type == 'MESH' and len(o.name) < 6: bpy.data.objects.remove(o)
        for n in props.NAMES:
            k = bpy.data.collections.get(n)
            if k and k.name in S.collection.children: S.collection.children.unlink(k)
        fn, a = SHOTS[f]; fn(a); S.render.filepath = '%s/%04d.png' % (os.environ['OUT'], f); bpy.ops.render.render(write_still=True); print('frame', f, round(time.time() - t, 1), 's', flush=True)
if __name__ == '__main__': main()
