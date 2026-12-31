import bpy, sys, os, time, math, numpy as np
T0 = time.time()
H = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [H + q for q in ('', '/film', '/man', '/world', '/props')]
from mathutils import Matrix, Vector, Quaternion
import layout as Y
W = int(os.environ.get('W', 360))
SPP = int(os.environ.get('SPP', 48))
FR = [int(x) for x in os.environ['FRAMES'].split(',')]
OUT = os.environ['OUT']
PARTS = os.environ.get('SHOW', 'world,man,props').split(',')
LM = os.environ.get('LISTMAP')
VIEW = os.environ.get('VIEW', '').split(',') if os.environ.get('VIEW') else None
EMO = os.environ.get('EMO', '').split(',') if os.environ.get('EMO') else None
if LM:
    LM = [float(x) for x in LM.split(',')]

def log(*a):
    print('[%5.1f]' % (time.time() - T0), *a, flush=True)
S = bpy.context.scene
O = bpy.data.objects
for o in list(O):
    O.remove(o)
import world as WD
if 'world' in PARTS:
    WD.build('day', 'full')
    log('world')
with bpy.data.libraries.load(H + '/man/pk/man.blend') as (a, b):
    b.objects = [n for n in a.objects]
for o in b.objects:
    S.collection.objects.link(o)
import props
props.load(['PHONE', 'CRAB', 'BAG', 'POWERBANK'])
log('man and props')
import play, rig as RG, clothplay as CP, camera as CA, acting as AC, actors as AT
play.GREY = False
a = RG.setup()
import headweights, undermask
if not O['Man'].get('headweights'):
    log('face to head', headweights.fix(O['Man']))
log('skin under the shorts', undermask.fix(O['Skin'], [O['Shorts']]))
CLO = os.path.exists(H + '/cloth/0_Shirt.npz')
for n in ('Shirt', 'Shorts') if CLO else ():
    o = O[n]
    o.parent = None
    o.matrix_world = Matrix()
    for m in list(o.modifiers):
        if m.type == 'ARMATURE':
            o.modifiers.remove(m)
    o.shape_key_add(name='Basis')
    o.shape_key_add(name='p')
    o.shape_key_add(name='n')
play.start(H + '/bake.npz')
CP.use(H + '/cloth')
B = play.B
ST = B['state']
cam = bpy.data.cameras.new('Cam')
co = O.new('Cam', cam)
S.collection.objects.link(co)
S.camera = co
from bpy_extras import anim_utils

class Keys:

    def __init__(s):
        s.c = {}

    def set(s, idb, path, vals, f):
        v = np.atleast_2d(np.asarray(vals, float))
        v = v if v.shape[0] == 3 else v.T
        k = (idb.name_full, idb.bl_rna.identifier, path)
        L = s.c.get(k)
        if L is None:
            ad = idb.animation_data or idb.animation_data_create()
            if not ad.action:
                ad.action = bpy.data.actions.new('K_' + idb.name)
            L = []
            for i in range(v.shape[1]):
                fc = ad.action.fcurve_ensure_for_datablock(idb, path, index=i) if v.shape[1] > 1 else ad.action.fcurve_ensure_for_datablock(idb, path)
                fc.keyframe_points.clear() if hasattr(fc.keyframe_points, 'clear') else None
                fc.keyframe_points.add(3)
                [setattr(p, 'interpolation', 'LINEAR') for p in fc.keyframe_points]
                L.append(fc)
            s.c[k] = L
        for i, fc in enumerate(L):
            fc.keyframe_points.foreach_set('co', np.array([f - 1, v[0, i], f, v[1, i], f + 1, v[2, i]], float))
            fc.update()
K = Keys()

def seg(f, g):
    return g if 0 <= g <= B['frames'][-1] and ST[play.near(g)] == ST[play.near(f)] else f

def same(q):
    q = np.array(q)
    for i in (0, 2):
        if (q[i] * q[1]).sum() < 0:
            q[i] = -q[i]
    return q

def obj(o, Ms, f):
    o.rotation_mode = 'QUATERNION'
    D = [M.decompose() for M in Ms]
    K.set(o, 'location', [d[0][:] for d in D], f)
    K.set(o, 'rotation_quaternion', same([d[1][:] for d in D]), f)
    o.scale = D[1][2]

def mesh(n, f, F):
    st = int(ST[play.near(f)])
    o = O[n]
    P = [CP.get(g, st, n) for g in F]
    kb = o.data.shape_keys.key_blocks
    if P[0] is None:
        return
    o.data.vertices.foreach_set('co', P[1].ravel())
    for k, p in zip(('Basis', 'p', 'n'), (P[1], P[0], P[2])):
        kb[k].data.foreach_set('co', p.ravel())
    sk = o.data.shape_keys
    K.set(sk, 'key_blocks["p"].value', [[1], [0], [0]], f)
    K.set(sk, 'key_blocks["n"].value', [[0], [0], [1]], f)
    o.data.update()

def frame(f):
    t = f / Y.FPS
    F = [seg(f, f - 1), f, seg(f, f + 1)]
    I = [play.near(g) for g in F]
    if 'world' in PARTS:
        WD.at(t, False)
    obj(a, [Matrix(B['rig'][i].tolist()) for i in I], f)
    pb = a.pose.bones
    for j, n in enumerate(B['names']):
        q = B['pose'][I, j]
        b = pb[n]
        if np.abs(q[:, :3]).max() > 1e-07:
            K.set(a, f'pose.bones["{n}"].location', q[:, :3], f)
        else:
            b.location = (0, 0, 0)
        K.set(a, f'pose.bones["{n}"].rotation_quaternion', same(q[:, 3:]), f)
    for q in bpy.data.collections['CRAB'].objects:
        q.animation_data_clear()
    day = t < Y.CUT - 1e-06
    th = O['PHONE_ROOT' if day else 'POWERBANK_ROOT']
    play.things(f)
    obj(th, [Matrix(B['thing'][i].tolist()) for i in I], f)
    if day:
        if 27.0 < t < Y.CUT:
            for g in F:
                AT.crab_key(g / Y.FPS, g)
    else:
        obj(O['BAG_ROOT'], [AT.bagm(g / Y.FPS) for g in F], f)
    if not day and t < play.DROP:
        obj(O['PHONE_ROOT'], [Matrix(B['thing'][i].tolist()) @ Matrix.Translation((0, 0, 0.004)) for i in I], f)
    for n in ('Shirt', 'Shorts') if CLO else ():
        mesh(n, f, F)
    c0 = Y.CUT
    Cv = []
    for g in (f - 1, f, f + 1):
        u = g / Y.FPS
        if (u < c0 - 1e-06) != (t < c0 - 1e-06) or g < 0 or g > B['frames'][-1]:
            u = t
        play.cam(u * Y.FPS)
        Cv.append((co.location[:], co.rotation_quaternion[:], cam.lens, cam.dof.focus_distance, cam.dof.aperture_fstop))
    vw = VIEW[NOW % len(VIEW)] if VIEW else ''
    if vw in ('f', 'q', 's'):
        j = play.near(f)
        e, fw, up = [Vector(B[k][j].tolist()) for k in ('eyes', 'fwd', 'up')]
        r = fw.cross(up)
        d = {'f': fw, 's': r, 'q': (fw + r * 0.7).normalized()}[vw]
        p = e + d * 1.3 - up * 0.03
        Cv = [(p[:], (e - up * 0.035 - p).to_track_quat('-Z', 'Y')[:], 100.0, 1.3 if vw == 'f' else 1.28, 4.0)] * 3
    K.set(co, 'location', [c[0] for c in Cv], f)
    K.set(co, 'rotation_quaternion', same([c[1] for c in Cv]), f)
    for p, i in (('lens', 2), ('dof.focus_distance', 3), ('dof.aperture_fstop', 4)):
        K.set(cam, p, [[c[i]] for c in Cv], f)
    S.frame_set(f)
    play.face(f)
    if EMO:
        import emotions
        ad = a.animation_data
        a.animation_data_clear()
        play.man(f)
        bpy.context.view_layer.update()
        emotions.put(EMO[NOW % len(EMO)])
        K.c = {k: v for k, v in K.c.items() if k[0] != a.name_full}
    fill(t)
    hand(t, FH[NOW % len(FH)])
    if not day:
        AT.crab(t)
        bpy.context.view_layer.update()
L = bpy.data.lights.new('Bounce', 'AREA')
L.shape = 'DISK'
L.size = 0.9
lo = O.new('Bounce', L)
S.collection.objects.link(lo)
lo.visible_camera = False
lo.visible_glossy = True
E_ = bpy.data.lights.new('Catch', 'AREA')
E_.shape = 'DISK'
E_.size = 0.22
eo = O.new('Catch', E_)
S.collection.objects.link(eo)
eo.visible_camera = False
eo.visible_diffuse = False
HL = bpy.data.lights.new('Hand', 'AREA')
HL.shape = 'DISK'
HL.size = 0.5
ho = O.new('Hand', HL)
S.collection.objects.link(ho)
ho.visible_camera = False
ho.visible_glossy = False
FH = [float(x) for x in os.environ.get('FH', '5').split(',')]
SK = [(n, list(n.inputs['Subsurface Radius'].default_value)) for m in bpy.data.materials if m.use_nodes and m.name.startswith('Skin_') for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']

def hand(t, k=None):
    M = Matrix(B['thing'][play.near(t * Y.FPS)].tolist())
    p = M.translation
    z = M.col[2].to_3d().normalized()
    y = M.col[1].to_3d().normalized()
    x = M.col[0].to_3d().normalized()
    d = (co.matrix_world.translation - p).length
    w = max(0, min(1, (0.75 - d) / 0.3)) if 9.6 < t < 14.5 or 19.1 < t < 23.9 or 26.1 < t < 27.93 else 0
    w = w * w * (3 - 2 * w)
    q = p + z * 0.5 + x * 0.42 + y * 0.34
    ho.matrix_world = Matrix.Translation(q) @ (q - (p - y * 0.05)).to_track_quat('Z', 'Y').to_matrix().to_4x4()
    HL.color = (1, 0.94, 0.86)
    HL.energy = w * (k if k is not None else FH[0])
    ho.hide_render = w < 0.01
    for n, r in SK:
        n.inputs['Subsurface Radius'].default_value = (r[0] * 0.5, r[1] * 0.8, r[2] * 0.9) if t >= Y.CUT - 1e-06 or os.environ.get('RED', '1') == '1' else r

def fill(t):
    i = play.near(t * Y.FPS)
    e = Vector(B['eyes'][i].tolist())
    fw = Vector(B['fwd'][i].tolist())
    up = Vector(B['up'][i].tolist())
    c = co.matrix_world.translation
    to = c - e
    to = to.normalized() if to.length > 0.01 else fw
    d = (fw * 0.6 + to * 0.6 + Vector((0, 0, 0.35))).normalized()
    lo.matrix_world = Matrix.Translation(e + d * 1.5) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    d2 = (fw * 1.0 + Vector((0, 0, 0.55)) + to * 0.3).normalized()
    eo.matrix_world = Matrix.Translation(e + d2 * 1.2) @ d2.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    n = 'day' if t < 27.93 else 'sunset' if t < Y.CUT - 1e-06 else 'morning'
    L.energy, L.color = dict(day=(float(os.environ.get('FD', 5)), (1, 0.95, 0.88)), sunset=(float(os.environ.get('FS', 6)), (1, 0.86, 0.72)), morning=(float(os.environ.get('FM', 7)), (1, 0.93, 0.86)))[n]
    E_.energy = float(os.environ.get('CATCH', 3.2))
    E_.color = L.color
R = S.render
R.engine = 'CYCLES'
c = S.cycles
c.device = 'CPU'
c.samples = SPP
c.use_adaptive_sampling = True
c.adaptive_threshold = 0.03
c.use_denoising = True
c.denoiser = 'OPENIMAGEDENOISE'
c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
c.max_bounces = 7
c.diffuse_bounces = 3
c.glossy_bounces = 3
c.transmission_bounces = 6
c.transparent_max_bounces = 16
c.volume_bounces = 0
c.caustics_reflective = c.caustics_refractive = False
c.sample_clamp_indirect = 6
c.sample_clamp_direct = 0
c.blur_glossy = 0.5
R.resolution_x = W
R.resolution_y = W * 16 // 9
R.resolution_percentage = 100
R.use_persistent_data = True
R.use_motion_blur = os.environ.get('MB', '1') == '1'
R.motion_blur_shutter = 0.5
R.image_settings.file_format = 'PNG'
R.film_transparent = False
S.render.fps = 30
c.use_auto_tile = False
try:
    R.hair_type = 'STRIP'
    S.cycles_curves.shape = 'RIBBONS'
except Exception:
    pass
G = os.environ.get('GAIN')
props.gain(float(G)) if G else None
for m in O['Man'].modifiers:
    if m.type == 'SUBSURF':
        m.render_levels = 2 if W > 400 else 1
        m.show_render = True
log('ready; memory', os.popen('grep VmHWM /proc/self/status').read().strip())
NOW = 0
for f in FR:
    NOW = f if LM else 0
    t1 = time.time()
    g = round(LM[f] * Y.FPS) if LM else f
    frame(g)
    t2 = time.time()
    R.filepath = f'{OUT}/{f:04d}.png'
    bpy.ops.render.render(write_still=True)
    print('frame', f, '%.1f s' % (time.time() - t1), '(scene %.1f)' % (t2 - t1), 'at %.2f' % (g / Y.FPS), flush=True)
log('end', os.popen('grep VmHWM /proc/self/status').read().strip())
for o in bpy.data.objects:
    if o.type == 'MESH' and (o.name in ('Man', 'Skin', 'Shirt', 'Shorts') or any((c.name in ('CRAB', 'BAG', 'POWERBANK', 'PHONE') for c in o.users_collection))):
        m = o.data
        print('OBJ', o.name, len(m.vertices), [u.name for u in m.uv_layers], [a.name for a in m.attributes if not a.name.startswith('.')][:16], [(x.type, getattr(x, 'render_levels', '')) for x in o.modifiers], [k.name for k in m.materials if k], [round(q, 3) for q in o.dimensions])
        if o.name in ('Shirt', 'Shorts', 'Skin'):
            for ul in m.uv_layers:
                n = len(m.loops)
                uv = np.empty(n * 2)
                ul.data.foreach_get('uv', uv)
                uv = uv.reshape(-1, 2)
                cc = np.empty(len(m.vertices) * 3)
                m.vertices.foreach_get('co', cc)
                cc = cc.reshape(-1, 3)
                e = np.empty((len(m.edges), 2), int)
                vi = np.empty(n, int)
                m.loops.foreach_get('vertex_index', vi)
                j = np.arange(n)[:-1]
                d = np.linalg.norm(cc[vi[j]] - cc[vi[j + 1]], axis=1)
                u = np.linalg.norm(uv[j] - uv[j + 1], axis=1)
                k = (d > 0.0001) & (d < 0.05) & (u > 1e-07) & (u < 0.1)
                print('   UV', ul.name, uv.min(0), uv.max(0), 'm/unit', np.percentile(d[k] / u[k], [10, 50, 90]))
for m in bpy.data.materials:
    if m.use_nodes and m.users:
        print('MAT', m.name, [(n.type, n.image.name if n.type == 'TEX_IMAGE' and n.image else getattr(n, 'attribute_name', '')) for n in m.node_tree.nodes if n.type in ('TEX_IMAGE', 'ATTRIBUTE', 'UVMAP', 'TEX_COORD', 'NEW_GEOMETRY')])
