"""farm: env FRAMES (30 per second), OUT, RES (height), SP, BLUR"""
import sys, os, time; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import bpy, numpy as np
import film3 as F, act3 as A
S = bpy.context.scene; t0 = time.time(); G = F.W.build(live=False); G['cords'] = np.load(H + '/cords.npz')['p']; F.aimcam(); print('build %.0f s' % (time.time() - t0), flush=True)
R = S.render; R.engine = 'CYCLES'; h = int(os.environ.get('RES', 768)); R.resolution_x, R.resolution_y, R.resolution_percentage = round(h * 9 / 16), h, 100; c = S.cycles; c.samples = int(os.environ.get('SP', 12)); c.use_adaptive_sampling = True; c.adaptive_threshold = .05; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.max_bounces = 4; c.diffuse_bounces = 2; c.glossy_bounces = 2; c.transmission_bounces = 3; c.transparent_max_bounces = 6; c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 5
R.use_persistent_data = True; S.view_settings.view_transform = 'Filmic'; S.view_settings.look = 'High Contrast'; S.view_settings.exposure = .25; R.image_settings.file_format = 'PNG'; R.threads_mode = 'AUTO'
blur = os.environ.get('BLUR', '1') == '1'; R.use_motion_blur = blur; R.motion_blur_shutter = .45
try: R.motion_blur_position = 'CENTER'
except AttributeError: pass
cam = G['cam']
def post():
    """air, glow and grade: thin haze that grows with the distance, bloom round everything that shines, a soft S in colour"""
    L = S.view_layers[0]; L.use_pass_mist = True; S.world.mist_settings.start = 1.2; S.world.mist_settings.depth = 15.; S.world.mist_settings.falloff = 'LINEAR'
    T = bpy.data.node_groups.new('post', 'CompositorNodeTree'); T.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor'); S.compositing_node_group = T; R.use_compositing = True; n = T.nodes; k = T.links.new
    rl = n.new('CompositorNodeRLayers'); out = n.new('NodeGroupOutput'); mix = n.new('ShaderNodeMix'); mix.data_type = 'RGBA'; ma = n.new('ShaderNodeMath'); ma.operation = 'MULTIPLY'; ma.inputs[1].default_value = .3
    C = lambda b, nm: next(i for i in b if i.name == nm and i.type == 'RGBA'); k(rl.outputs['Mist'], ma.inputs[0]); k(ma.outputs[0], next(i for i in mix.inputs if i.name == 'Factor' and i.type == 'VALUE')); k(rl.outputs['Image'], C(mix.inputs, 'A')); g = n.new('CompositorNodeGlare'); I = {i.name: i for i in g.inputs}; print('glare', {a: getattr(b, 'default_value', None) for a, b in I.items() if a != 'Image'}, flush=True)
    for a, v in (('Type', 'Bloom'), ('Quality', 'High'), ('Threshold', 1.1), ('Smoothness', .4), ('Strength', .38), ('Size', .55), ('Saturation', 1.), ('Maximum', 12.)):
        try: I[a].default_value = v
        except Exception as e: print('glare', a, e, flush=True)
    k(next(o for o in mix.outputs if o.type == 'RGBA'), I['Image']); k(g.outputs['Image'], out.inputs[0]); return ma, C(mix.inputs, 'B')
try: HAZE = post() if os.environ.get('POST', '1') == '1' else None
except Exception as e:
    import traceback; traceback.print_exc(); HAZE = None; S.compositing_node_group = None
print('post', bool(HAZE), flush=True)
def linear(i):
    for l in i.animation_data.action.layers:
        for st in l.strips:
            for bag in st.channelbags:
                for fc in bag.fcurves:
                    for k in fc.keyframe_points: k.interpolation = 'LINEAR'
for f in map(int, os.environ['FRAMES'].split(',')):
    t1 = time.time(); t = f / A.FPS; cam.animation_data_clear(); F.go(t, live=False)
    if blur:
        q0 = cam.rotation_quaternion.copy()
        for i in (-1, 0, 1):
            p, q, ln, d = F.cam_at(min(max(t + i / A.FPS, 0), A.END)); q = -q if q.dot(q0) < 0 else q; cam.location = p; cam.rotation_quaternion = q; cam.keyframe_insert('location', frame=f + 1 + i); cam.keyframe_insert('rotation_quaternion', frame=f + 1 + i)
        linear(cam)
    for m in F.CR.WORLD:                                    # the runners are blurred along their way
        m.ob.animation_data_clear(); L = [m.place(t + i / A.FPS) for i in (-1, 0, 1)]
        if blur and all(L):
            for i, q in zip((-1, 0, 1), L): m.ob.location = (*q[2], 0); m.ob.keyframe_insert('location', frame=f + 1 + i)
            linear(m.ob)
    if HAZE:
        w = G['lampsum']; HAZE[0].inputs[1].default_value = .19 + .01 * w; HAZE[1].default_value = tuple(a + (b - a) * w for a, b in zip((.030, .062, .078), (.19, .165, .125))) + (1.,)
    S.frame_set(f + 1); R.filepath = '%s/%04d.png' % (os.environ['OUT'], f); bpy.ops.render.render(write_still=True); print('frame %d %.1f s' % (f, time.time() - t1), flush=True)
