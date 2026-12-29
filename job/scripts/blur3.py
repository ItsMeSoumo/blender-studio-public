"""blur3.py -- real motion blur for everything that moves: robot, suit, cords, plugs, people, papers. The state a little before and a little after the picture is keyed, the renderer blurs between them"""
import bpy, math, numpy as np
H = .225                                                    # half the open time, in pictures (shutter .45)
def linear(i):
    a = i.animation_data
    for l in a.action.layers if a and a.action else ():
        for st in l.strips:
            for bag in st.channelbags:
                for fc in bag.fcurves:
                    for k in fc.keyframe_points: k.interpolation = 'LINEAR'
def soft(G, W): return [G['cloth']] + [m.ob for m in W] + [G['cb'], G['cr']]
def pts(o): return (o.data.splines[0].points, 4) if o.type == 'CURVE' else (o.data.vertices, 3)
def read(o): p, n = pts(o); a = np.zeros(len(p) * n, 'f'); p.foreach_get('co', a); return a.reshape(-1, n)[:, :3].copy()
def rp(o): return 'rotation_quaternion' if o.rotation_mode == 'QUATERNION' else 'rotation_axis_angle' if o.rotation_mode == 'AXIS_ANGLE' else 'rotation_euler'
def state(G, W):
    cam = G['cam']; return {o.name: (o.location[:], getattr(o, rp(o))[:], o.scale[:], o.hide_render) for o in bpy.context.scene.objects if o != cam}, {b.name: (b.location[:], b.rotation_quaternion[:]) for b in G['rig'].pose.bones}, {o.name: read(o) for o in soft(G, W)}
DONE = []
def clear():
    for o in DONE:
        ac = o.animation_data.action if o.animation_data else None; o.animation_data_clear()
        if ac: bpy.data.actions.remove(ac)
        if o.type in ('MESH', 'CURVE') and o.data.shape_keys:
            k = o.data.shape_keys; ac = k.animation_data.action if k.animation_data else None; o.shape_key_clear()
            if ac: bpy.data.actions.remove(ac)
    DONE.clear()
def put(F, t, f, live=False):
    """leaves the scene at second t with keys around scene frame f"""
    clear(); G = F.G; W = F.CR.WORLD; h = H / F.FPS; F.go(t - h if t > h else t, live=live); a = state(G, W); F.go(t + h, live=live); b = state(G, W); F.go(t, live=live); c = state(G, W); T = (f - H, f + H); n = 0; info = {}
    A_, B_, C_ = (np.array(s[0][G['rig'].name][0]) for s in (a, b, c)); jump = np.linalg.norm(B_ - A_) > .12 or abs(a[0][G['rig'].name][1][2] - b[0][G['rig'].name][1][2]) > .6      # his place changes here (same picture, other numbers): nothing to blur
    for k, y in b[0].items():
        x, z = a[0].get(k), c[0].get(k); o = bpy.data.objects[k]
        if not x or x[3] or y[3] or z[3] or (jump and o == G['rig']): continue
        q = rp(o); r0, r1 = np.array(x[1]), np.array(y[1])
        if q == 'rotation_quaternion': r0 = -r0 if r0 @ r1 < 0 else r0
        elif q == 'rotation_euler': r0 = r0 + 2 * math.pi * np.round((r1 - r0) / (2 * math.pi))
        P = [(p, u, v) for p, u, v in (('location', x[0], y[0]), (q, r0, r1), ('scale', x[2], y[2])) if np.abs(np.subtract(u, v)).max() > 1e-6]
        if not P or np.linalg.norm(np.subtract(x[0], y[0])) > .4: continue
        if o.animation_data and o.animation_data.action and o not in DONE: continue
        for p, u, v in P:
            for w, s in ((u, T[0]), (v, T[1])): setattr(o, p, w); o.keyframe_insert(p, frame=s)
        DONE.append(o); n += 1; info[k] = 1
    rig = G['rig']
    if not jump:
        for k, y in b[1].items():
            x = a[1][k]; pb = rig.pose.bones[k]; r0 = np.array(x[1]); r0 = -r0 if r0 @ np.array(y[1]) < 0 else r0
            for p, u, v in (('location', x[0], y[0]), ('rotation_quaternion', r0, y[1])):
                if np.abs(np.subtract(u, v)).max() > 1e-6:
                    for w, s in ((u, T[0]), (v, T[1])): setattr(pb, p, w); pb.keyframe_insert(p, frame=s)
        if rig not in DONE: DONE.append(rig)
    for o in soft(G, W):
        if o.hide_render or (jump and o == G['cloth']): continue
        x, y = a[2][o.name], b[2][o.name]; d = (y - x) / 2
        if not 1e-5 < np.abs(d).max() < .4: continue
        o.shape_key_add(name='mid'); k = o.shape_key_add(name='mv'); k.slider_min = -1; k.data.foreach_set('co', (c[2][o.name] + d).astype('f').ravel())
        for v, s in ((-1., T[0]), (1., T[1])): k.value = v; k.keyframe_insert('value', frame=s)
        linear(o.data.shape_keys); info[o.name] = round(float(np.linalg.norm(2 * d, axis=1).max()) * 1000, 1)
        if o not in DONE: DONE.append(o)
    for o in DONE: linear(o)
    return dict(jump=bool(jump), things=n, mm={k: v for k, v in info.items() if v != 1 or k in ('pb', 'pr')})
