import bpy, sys, os, time
T = time.time()
H = os.path.dirname(os.path.abspath(__file__))
W = os.environ.get('WORLD', os.path.join(H, 'world'))
sys.path[:0] = [W, H]
import world, views, layout as Lay, numpy as np
LIST = os.environ.get('SHOTS', 's t u f m t2 s2 g').replace('_', ' ').split()
fr = [int(x) for x in os.environ['FRAMES'].split(',')]
out = os.environ['OUT']
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
world.build('day', 'full')
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
c = sc.cycles
c.device = 'CPU'
c.samples = int(os.environ.get('SPP', 48))
c.use_adaptive_sampling = True
c.adaptive_threshold = 0.03
c.use_denoising = True
c.denoiser = 'OPENIMAGEDENOISE'
c.max_bounces = 6
c.diffuse_bounces = 2
c.glossy_bounces = 2
c.transmission_bounces = 2
c.transparent_max_bounces = 8
c.caustics_reflective = c.caustics_refractive = False
c.sample_clamp_indirect = 4
sc.render.use_persistent_data = True
sc.render.resolution_x, sc.render.resolution_y = (360, 640)
sc.render.resolution_percentage = int(os.environ.get('PCT', 100))
sc.render.image_settings.file_format = 'PNG'

def stand():
    m = bpy.data.materials.new('st')
    m.use_nodes = True
    m.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (0.35, 0.36, 0.38, 1)
    col = bpy.data.collections.new('STAND')
    sc.collection.children.link(col)

    def b(p, s, shape='ball', r=(0, 0, 0)):
        (bpy.ops.mesh.primitive_uv_sphere_add if shape == 'ball' else bpy.ops.mesh.primitive_cube_add)(location=p, rotation=r)
        o = bpy.context.object
        o.scale = s
        o.data.materials.append(m)
        [f.__setattr__('use_smooth', shape == 'ball') for f in o.data.polygons]
        o.name = 'ST_%s' % shape
    x, y = Lay.MAN_BEACH
    z = float(world.ground(x, y)[0])
    b((x, y, z + 1.68), (0.1, 0.11, 0.13))
    b((x, y, z + 1.2), (0.2, 0.14, 0.34))
    b((x - 0.09, y, z + 0.45), (0.08, 0.09, 0.47))
    b((x + 0.09, y, z + 0.45), (0.08, 0.09, 0.47))
    b((1.6, -3.4, float(world.ground(1.6, -3.4)[0]) + 0.05), (0.08, 0.05, 0.045))
    b((3.0, -13.4, 0.25 + 0.09), (0.13, 0.1, 0.09), 'cube', (0, 0, 0.4))
    return m

def vari(f):
    bpy.ops.render.render()
    vs = sc.view_settings
    A = []
    e0 = vs.exposure
    for tr, look, e in (('AgX', 'AgX - Punchy', e0), ('Khronos PBR Neutral', 'None', e0 - 0.35), ('Filmic', 'High Contrast', e0), ('Standard', 'None', e0 - 0.55)):
        vs.view_transform = tr
        for l in (look, 'Filmic - ' + look):
            try:
                vs.look = l
                break
            except TypeError:
                pass
        vs.exposure = e
        p = os.path.join(out, 'v.png')
        bpy.data.images['Render Result'].save_render(p)
        i = bpy.data.images.load(p)
        i.colorspace_settings.name = 'Non-Color'
        w, h = i.size
        b = np.empty(w * h * 4, np.float32)
        i.pixels.foreach_get(b)
        A.append(b.reshape(h, w, 4))
        bpy.data.images.remove(i)
        os.remove(p)
        print('look', tr, vs.look)
    A = np.concatenate(A, 1)
    i = bpy.data.images.new('t', A.shape[1], A.shape[0])
    i.colorspace_settings.name = 'Non-Color'
    i.pixels.foreach_set(A.ravel())
    i.filepath_raw = os.path.join(out, '%04d.png' % f)
    i.file_format = 'PNG'
    i.save()
    vs.exposure = e0
m = stand()
ph = None
print('built', round(time.time() - T, 1), flush=True)
cur = 'day'
for f in fr:
    t0 = time.time()
    k = LIST[f]
    v = views.V[k]
    if v[5] != cur:
        world.set_light(v[5])
        cur = v[5]
    views.cam(k)
    sc.frame_set(v[4])
    sc.render.filepath = os.path.join(out, '%04d.png' % f)
    if os.environ.get('VARI'):
        vari(f)
    else:
        bpy.ops.render.render(write_still=True)
    print('frame %d %.1f s' % (f, time.time() - t0), k, 'peak MB', __import__('resource').getrusage(0).ru_maxrss // 1024, flush=True)
