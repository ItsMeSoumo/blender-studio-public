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
SHOTS = {i: (phone_shot, i) for i in range(5)}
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
