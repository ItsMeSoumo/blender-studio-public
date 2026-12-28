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
    S.frame_set(f + 1); R.filepath = '%s/%04d.png' % (os.environ['OUT'], f); bpy.ops.render.render(write_still=True); print('frame %d %.1f s' % (f, time.time() - t1), flush=True)
