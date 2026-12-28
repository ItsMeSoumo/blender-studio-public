"""farm: render.py clip | still | feel.   env FRAMES = "0,20,40" (from 0), OUT = folder"""
import sys, os, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
import rb, body as BD, pose as PO, scene as SC, anim as AN, cloth as CL, limbs as LB
mode = sys.argv[sys.argv.index('--') + 1]; F = [int(f) for f in os.environ['FRAMES'].split(',')]; OUT = os.environ['OUT']; S = bpy.context.scene; W = BD.P + '/work/'; R = S.render; SP = int(os.environ.get('SP', 40)); Q = float(os.environ.get('Q', 1))
S.render.threads_mode = 'AUTO'; GREY = 'GREY' in os.environ; done = lambda f, t: print('frame %d %.1f s' % (f, time.time() - t), flush=True)


def linear(id_):
    a = id_.animation_data.action
    for l in a.layers:
        for st in l.strips:
            for bag in st.channelbags:
                for c in bag.fcurves:
                    for k in c.keyframe_points: k.interpolation = 'LINEAR'


if mode == 'still':
    X = SC.build(PO.KNEEL, sub=2, suit=W + 'suit_KNEEL.npy'); SC.cycles(S, 1080, 1920, SP); n = int(os.environ.get('BANDS', 8)); R.use_border = R.use_crop_to_border = True; R.border_min_x, R.border_max_x = 0, 1
    for f in F:                                       # band f from the top, 40 lines more on both sides
        t = time.time(); y0, y1 = max(0, f * 1920 // n - 40), min(1920, (f + 1) * 1920 // n + 40); R.border_min_y, R.border_max_y = 1 - y1 / 1920, 1 - y0 / 1920; rb.shot('%s/%04d.png' % (OUT, f)); done(f, t)
elif mode == 'feel':
    import feel
    feel.color(F, OUT, 0 if GREY else SP, done)
else:
    d = np.load(W + 'suit16.npz'); suit = lambda i: d_[min(max(i, 0), AN.N - 1)].astype('f') * float(d['q']) ; d_ = d['p']; X = SC.build(PO.KNEEL, sub=2); LB.belt_out(X['belt'], X['po']); CL.exact(X['cloth'], W + 'suitmesh.npz'); CL.freeze(X, suit(0)); o = X['cloth']; po = X['po']; cam = X['cam']; SC.cycles(S, round(1080 * Q), round(1920 * Q), SP)
    R.use_motion_blur = True; R.motion_blur_shutter = .45
    try: R.motion_blur_position = 'CENTER'
    except AttributeError: pass
    if GREY: SC.clay(S, 270, 480); R.use_motion_blur = False
    kb = o.shape_key_add(name='b'); kp = o.shape_key_add(name='p'); kn = o.shape_key_add(name='n')
    for f in F:
        t = time.time(); f1 = f + 1; X['rig'].animation_data_clear(); cam.animation_data_clear(); cam.data.animation_data_clear(); o.data.shape_keys.animation_data_clear(); po.last = {}
        for k, i in ((kb, f), (kp, f - 1), (kn, f + 1)): k.data.foreach_set('co', suit(i).ravel())
        for k, v in ((kp, (1., 0., 0.)), (kn, (0., 0., 1.))):
            for i in (-1, 0, 1): k.value = v[i + 1]; k.keyframe_insert('value', frame=f1 + i)
        for i in (-1, 0, 1):
            g = min(max(f1 + i, 1), AN.N); po.put(AN.P(g), f1 + i); loc, tg, lens = AN.cam(f1 + i); cam.location = loc; cam.data.lens = lens; q = cam.rotation_euler.copy(); rb.aim(cam, tg); cam.rotation_mode = 'XYZ' if cam.rotation_mode == 'QUATERNION' else cam.rotation_mode
            cam.keyframe_insert('location', frame=f1 + i); cam.keyframe_insert('rotation_euler', frame=f1 + i); cam.data.keyframe_insert('lens', frame=f1 + i)
        for x in (X['rig'], cam, cam.data, o.data.shape_keys): linear(x)
        for k, v in AN.face(f1).items(): X['head'][k] = float(v)
        X['head'].update_tag(); S.frame_set(f1); rb.shot('%s/%04d.png' % (OUT, f)); done(f, t)
