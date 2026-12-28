"""Robot body: Rocketbox worker (MIT) on our own clean skeleton, our head, neck and shell hands. build() -> dict"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector, Matrix
import rb, mats as M, head as H
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\', '/')
HC = Vector((0, -.030, 1.692)); HS = 1.10         # head centre and size
CLAY = '--clay' in sys.argv
FN = ['thumb', 'index', 'middle', 'ring', 'little']


def nice(n):
    """Bip01 L Finger21 -> middle2.L"""
    n = n.replace('Bip01 ', ''); s = ''
    if n[:2] in ('L ', 'R '):
        s = '.' + n[0]; n = n[2:]
    if n.startswith('Finger'):
        d = n[6:]; return FN[int(d[0])] + str(int(d[1]) + 1 if len(d) > 1 else 1) + s
    return {'Pelvis': 'hips', 'Spine': 'spine1', 'Spine1': 'spine2', 'Spine2': 'chest', 'Neck': 'neck', 'Head': 'head', 'Clavicle': 'clav', 'UpperArm': 'upperarm', 'Forearm': 'forearm', 'Hand': 'hand', 'Thigh': 'thigh', 'Calf': 'shin', 'Foot': 'foot', 'Toe0': 'toe'}.get(n, None) and {'Pelvis': 'hips', 'Spine': 'spine1', 'Spine1': 'spine2', 'Spine2': 'chest', 'Neck': 'neck', 'Head': 'head', 'Clavicle': 'clav', 'UpperArm': 'upperarm', 'Forearm': 'forearm', 'Hand': 'hand', 'Thigh': 'thigh', 'Calf': 'shin', 'Foot': 'foot', 'Toe0': 'toe'}[n] + s


def skeleton(old):
    """our own armature: every bone runs from joint to joint, world scale 1"""
    J = {}
    for b in old.data.bones:
        k = nice(b.name)
        if k:
            J[k] = old.matrix_world @ b.head_local
    ends = {'head': J['head'] + Vector((0, 0, .20))}
    for s in ('.L', '.R'):
        for f in FN:
            a, b = J[f + '2' + s], J[f + '3' + s]; ends[f + '3' + s] = b + (b - a).normalized() * (.026 if f != 'thumb' else .028)
        ends['toe' + s] = J['toe' + s] + (J['toe' + s] - J['foot' + s]).normalized() * .07
        ends['hand' + s] = J['middle1' + s]
    nxt = {'hips': 'spine1', 'spine1': 'spine2', 'spine2': 'chest', 'chest': 'neck', 'neck': 'head'}
    for s in ('.L', '.R'):
        nxt.update({'clav' + s: 'upperarm' + s, 'upperarm' + s: 'forearm' + s, 'forearm' + s: 'hand' + s, 'thigh' + s: 'shin' + s, 'shin' + s: 'foot' + s, 'foot' + s: 'toe' + s})
        for f in FN:
            nxt.update({f + '1' + s: f + '2' + s, f + '2' + s: f + '3' + s})
    par = {'spine1': 'hips', 'spine2': 'spine1', 'chest': 'spine2', 'neck': 'chest', 'head': 'neck'}
    for s in ('.L', '.R'):
        par.update({'clav' + s: 'chest', 'upperarm' + s: 'clav' + s, 'forearm' + s: 'upperarm' + s, 'hand' + s: 'forearm' + s, 'thigh' + s: 'hips', 'shin' + s: 'thigh' + s, 'foot' + s: 'shin' + s, 'toe' + s: 'foot' + s})
        for f in FN:
            par.update({f + '1' + s: 'hand' + s, f + '2' + s: f + '1' + s, f + '3' + s: f + '2' + s})
    A = bpy.data.armatures.new('rig'); o = bpy.data.objects.new('rig', A); rb.link(o); bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT')
    for k, h in J.items():
        b = A.edit_bones.new(k); b.head = h; b.tail = ends.get(k) or J[nxt[k]]
        b.align_roll(Vector((0, -1, 0)) if not k.startswith(('foot', 'toe')) else Vector((0, 0, 1)))
    for k, p in par.items():
        A.edit_bones[k].parent = A.edit_bones[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    return o, J


def pick(me, img):
    """mean picture colour of every face"""
    h, w = img.shape[:2]; uv = np.zeros(len(me.loops) * 2); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2); out = np.zeros((len(me.polygons), 3))
    for p in me.polygons:
        q = uv[p.loop_indices].mean(0) % 1; out[p.index] = img[min(h - 1, int((1 - q[1]) * h)), min(w - 1, int(q[0] * w)), :3]
    return out


def split(src, name, keep, mats, rig):
    """copy of the mesh with only the faces keep (bool array)"""
    me = src.data.copy(); me.name = name; bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep[f.index]], context='FACES')
    bmesh.ops.join_triangles(bm, faces=bm.faces[:], angle_face_threshold=math.radians(40), angle_shape_threshold=math.radians(50), cmp_uvs=True, cmp_materials=True)
    for f in bm.faces:
        f.material_index = 0; f.smooth = True
    bm.to_mesh(me); bm.free(); me.materials.clear()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me); rb.link(o)
    for g in src.vertex_groups:
        o.vertex_groups.new(name=g.name)
    if rig:
        o.parent = rig; a = o.modifiers.new('rig', 'ARMATURE'); a.object = rig; a.use_deform_preserve_volume = True
    r = me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT'); co = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('co', co); r.data.foreach_set('vector', co)
    return o


def seams(o, J):
    """corner value 'seam': distance along the finger from the next joint, exact inside each face; 'nail' unused"""
    me = o.data; at = me.attributes.new('seam', 'FLOAT', 'CORNER'); V = np.zeros(len(at.data)) + 9.
    L = []
    for s in ('.L', '.R'):
        for f in FN:
            for i in (1, 2, 3) if f != 'thumb' else (2, 3):
                a = J[f + str(i) + s]; prev = J['hand' + s] if i == 1 else J[f + str(i - 1) + s]; nx = J[f + str(i + 1) + s] if i < 3 else a + (a - prev)
                ax = ((nx - a).normalized() + (a - prev).normalized() * (0 if i == 1 else 1)).normalized(); off = .012 if i == 1 else 0.
                L.append((np.array(a + ax * off), np.array(ax)))
        w = J['hand' + s]; ax = (J['middle1' + s] - w).normalized(); L.append((np.array(w + ax * .012), np.array(ax)))
    for p in me.polygons:
        c = np.array(p.center); best = min(L, key=lambda q: np.linalg.norm(c - q[0]))
        if np.linalg.norm(c - best[0]) < .055:
            for li in p.loop_indices:
                V[li] = float(np.dot(np.array(me.vertices[me.loops[li].vertex_index].co) - best[0], best[1]))
    at.data.foreach_set('value', V)


def hand_mat():
    m = H.shell_mat('shell_hand', seed=7., coord='rest', dirt=1.3); N = M.NT.__new__(M.NT); N.t = m.node_tree
    pb = next(n for n in N.t.nodes if n.type == 'BSDF_PRINCIPLED'); bc = pb.inputs['Base Color'].links[0].from_socket; bu = pb.inputs['Normal'].links[0].from_node; hh = bu.inputs['Height'].links[0].from_socket
    a = N.m('ABSOLUTE', N.attr('seam')); ln, soft = N.step(a, .00075, .00040), N.step(a, .0042, .0006)
    c = N.mix(N.mul(soft, .42), bc, (.30, .23, .16)); c = N.mix(ln, c, (.022, .020, .020)); N.put(pb.inputs['Base Color'], c); N.put(bu.inputs['Height'], N.add(hh, N.mul(ln, -6.)))
    return m


BURN = (.165, -.055, .640)      # small burn mark on the thigh, his left


def cloth_mat():
    """orange worker cloth: photo texture (recoloured), folds from the normal map, weave, dust, grey bands"""
    m, N = M.new('cloth', (.75, .2, .02)); uv = N.n('TexCoord').outputs['UV']; p = N.attr('rest', out='Vector')
    def img(f, data):
        im = bpy.data.images.load(f, check_existing=True)
        if data:
            im.colorspace_settings.name = 'Non-Color'
        return N.n('TexImage', {0: uv}, image=im).outputs[0]
    if CLAY:
        N.out(N.pbr(col=(.75, .2, .02), rough=.8)); return m
    c = img(P + '/tex/body_orange.png', False); nm = img(P + '/tex/body_normal.png', True)
    s = N.n('SeparateXYZ', {0: p}); x, y, z = s.outputs; ax = N.m('ABSOLUTE', x)
    big, fine = N.noise(p, 7., 6., .65), N.noise(p, 120., 6., .7)
    # grey bands: round the legs and the upper arms, sewn on
    leg = N.mul(N.step(N.m('ABSOLUTE', N.m('SUBTRACT', z, .33)), .0275, .0265), N.step(ax, .30, .29))
    t = N.add(N.mul(N.m('SUBTRACT', ax, .21), .72), N.mul(N.m('SUBTRACT', 1.428, z), .69)); arm = N.mul(N.step(N.m('ABSOLUTE', N.m('SUBTRACT', t, .155)), .0255, .0245), N.step(ax, .235, .24), N.step(z, 1.1, 1.12))
    band = N.m('MAXIMUM', leg, arm); lum = N.n('RGBToBW', {0: c}).outputs[0]
    q = N.m('MAXIMUM', N.mul(N.step(N.m('ABSOLUTE', N.m('SUBTRACT', N.m('ABSOLUTE', N.m('SUBTRACT', z, .33)), .0235)), .0009, .0004), leg), N.mul(N.step(N.m('ABSOLUTE', N.m('SUBTRACT', N.m('ABSOLUTE', N.m('SUBTRACT', t, .155)), .0215)), .0009, .0004), arm))
    g = N.mix(1., (.60, .61, .60), N.n('CombineColor', {0: N.lin(lum, .05, .42, .35, 1.25), 1: N.lin(lum, .05, .42, .35, 1.25), 2: N.lin(lum, .05, .42, .36, 1.25)}).outputs[0], 'MULTIPLY'); g = N.mix(q, g, (.12, .12, .12))
    c = N.mix(band, c, g)
    d = N.add(N.mul(N.step(z, .60, .0), .40), N.mul(N.step(big, .50, .78), .30)); d = N.mul(d, N.lin(fine, .3, .7, .5, 1.1))
    c = N.mix(d, c, (.36, .27, .18)); sp = N.mul(N.step(N.noise(p, 24., 5., .7), .66, .73), .55); c = N.mix(sp, c, (.07, .05, .04))
    gr = N.mul(N.step(N.add(N.noise(p, 11., 6., .7), N.mul(N.step(N.m('ABSOLUTE', N.m('SUBTRACT', z, .80)), .22, .0), .10)), .60, .76), .20); c = N.mix(gr, c, N.mix(1., c, (.34, .27, .24), 'MULTIPLY'))
    bd = N.n('VectorMath', {0: p, 1: BURN}, operation='DISTANCE').outputs['Value']; bn = N.add(N.m('DIVIDE', bd, .040), N.mul(N.m('SUBTRACT', N.noise(p, 60., 8., .72), .5), 1.7))
    c = N.mix(N.mul(N.step(bn, 1.5, .7), .75), c, (.13, .050, .020)); c = N.mix(N.mul(N.step(bn, .85, .35), .85), c, (.018, .013, .010))
    w = N.n('TexWave', {0: uv, 'Scale': 260., 'Distortion': .6}, bands_direction='DIAGONAL').outputs[1]
    ro = N.fmix(band, .86, .42)
    nn = N.n('NormalMap', {'Color': nm, 'Strength': 1.9}).outputs[0]
    N.out(N.pbr(col=c, rough=ro, spec=.35, normal=N.bump(N.add(N.mul(w, .5), N.mul(fine, .12), N.mul(band, 1.2)), .00030, .5, nn)))
    b = next(n for n in N.t.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Sheen Weight'].default_value = .12; b.inputs['Sheen Roughness'].default_value = .5
    return m


def build(sub=2, belt=True):
    with bpy.data.libraries.load(P + '/work/rocketbox_03.blend') as (a, b):
        b.objects = [n for n in a.objects if n != 'Bip01 Footsteps' and n != 'c']
    src = next(o for o in b.objects if o.type == 'MESH'); old = next(o for o in b.objects if o.type == 'ARMATURE')
    for o in (src, old):
        rb.link(o)
    old.animation_data_clear(); old.data.pose_position = 'REST'; bpy.context.view_layer.update()
    rig, J = skeleton(old); mw = src.matrix_world.copy(); src.data.transform(mw); src.parent = None; src.modifiers.clear(); src.matrix_world = Matrix()
    G = {}
    for g in src.vertex_groups:
        k = nice(g.name); g.name = k if k else ('head_' + g.name)
    f = P + '/tex/body_small.npy'; tex = np.load(f).astype(float) / 255 if os.path.exists(f) else np.ones((8, 8, 3)) * np.array((1, .5, .3)); me = src.data
    mi = np.array([p.material_index for p in me.polygons]); hand = np.zeros(len(mi), bool); names = {g.index: g.name for g in src.vertex_groups}
    hv = np.array([sum(g.weight for g in v.groups if names[g.group].split('.')[0].rstrip('123') in ('hand', *FN)) for v in me.vertices]); col = pick(me, tex)
    for p in me.polygons:
        if mi[p.index] == 0 and np.mean([hv[v] for v in p.vertices]) > .35:
            r, gg, bb = col[p.index]; hand[p.index] = r > bb * 1.12
    print('faces: hand', hand.sum(), 'body', (mi == 0).sum())
    X = {}; uvs = np.zeros(len(me.loops) * 2); me.uv_layers[0].data.foreach_get('uv', uvs); uvs = uvs.reshape(-1, 2) % 1; bk = np.zeros(len(mi), bool)
    for p in me.polygons:
        if mi[p.index] == 3:
            u, v = uvs[p.loop_indices].mean(0); bk[p.index] = u > .5 or .62 < 1 - v < .745
    X['cloth'] = split(src, 'suit', (mi == 0) & ~hand, [cloth_mat()], rig); X['hands'] = split(src, 'hands', hand, [hand_mat()], rig); seams(X['hands'], J)
    if belt and CLAY:
        X['belt'] = split(src, 'belt', bk, [rb.flat('belt', (.35, .22, .1), .6)], rig)
    elif belt:
        m, N = M.new('belt', (.3, .2, .1)); uv = N.n('TexCoord').outputs['UV']; im = bpy.data.images.load(P + '/tex/tools.png', check_existing=True); nr = bpy.data.images.load(P + '/tex/tools_normal.png', check_existing=True); nr.colorspace_settings.name = 'Non-Color'
        N.out(N.pbr(col=N.n('TexImage', {0: uv}, image=im).outputs[0], rough=.55, normal=N.n('NormalMap', {'Color': N.n('TexImage', {0: uv}, image=nr).outputs[0], 'Strength': 1.}).outputs[0])); X['belt'] = split(src, 'belt', bk, [m], rig)
    for k in ('cloth', 'hands'):
        s = X[k].modifiers.new('smooth', 'SUBSURF'); s.levels = min(sub, 1); s.render_levels = sub; s.boundary_smooth = 'PRESERVE_CORNERS'
    bpy.data.objects.remove(src); bpy.data.objects.remove(old)
    # head and neck
    D = H.build(); ctl = rb.empty('head_ctl', HC); ctl.scale = (HS,) * 3; D['head'].parent = ctl
    bpy.context.view_layer.update(); mw = ctl.matrix_world.copy(); ctl.parent = rig; ctl.parent_type = 'BONE'; ctl.parent_bone = 'head'; bpy.context.view_layer.update(); ctl.matrix_world = mw
    nk = rb.lathe('neck', [(0, -.075), (.0700, -.075), (.0650, -.045), (.0600, -.015), (.0570, .012), (.0563, .0165), (.0545, .0172), (.0545, .0188), (.0563, .0195), (.0555, .045), (.0555, .080), (.0520, .100), (.0400, .117), (.020, .124), (0, .125)], D['mats'][1], seg=72, r=.0012)
    nk.location = (0, .004, 1.545); nk.rotation_euler[0] = math.radians(6); bpy.context.view_layer.update(); mw = nk.matrix_world.copy(); nk.parent = rig; nk.parent_type = 'BONE'; nk.parent_bone = 'neck'; bpy.context.view_layer.update(); nk.matrix_world = mw; ring = None
    X.update(rig=rig, head=D['head'], head_ctl=ctl, neck=nk, seal=ring, J=J)
    return X
