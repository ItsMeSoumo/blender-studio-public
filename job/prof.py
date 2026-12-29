import bpy, sys, os, time
T = time.time()
H = os.path.dirname(os.path.abspath(__file__))
W = os.environ.get('WORLD', os.path.join(H, 'world'))
sys.path[:0] = [W, H]
import world, views, layout as Lay, numpy as np
LIST = os.environ.get('SHOTS', 'm n o b p s l r a a a a b').replace('_', ' ').split()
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

def go(n, f, **k):
    old = {}
    for a, b in k.items():
        old[a] = getattr(c, a)
        setattr(c, a, b)
    t0 = time.time()
    sc.frame_set(f)
    t1 = time.time()
    sc.render.filepath = os.path.join(out, 'x.png')
    bpy.ops.render.render(write_still=False)
    print('PROF %-26s set %.2f render %.1f' % (n, t1 - t0, time.time() - t1), flush=True)
    for a, b in old.items():
        setattr(c, a, b)
t = time.time()
world.at(20.0)
print('PROF at() set', time.time() - t)
t = time.time()
world.at(20.03, False)
print('PROF at light same', time.time() - t)
t = time.time()
world.at(30.0, False)
print('PROF at switch', time.time() - t)
world.at(20.0, False)
views.cam('a')
go('first', 60)
go('base', 61)
go('base2', 62)
go('spp1', 63, samples=1)
go('spp1 again', 64, samples=1)
go('no light tree', 65, use_light_tree=False)
go('bounces', 66, max_bounces=4, diffuse_bounces=1, transparent_max_bounces=4)
go('thr .06', 67, adaptive_threshold=0.06)
O = bpy.data.objects
o = O['SEA']
[setattr(m, 'show_render', False) for m in o.modifiers]
[setattr(m, 'show_viewport', False) for m in o.modifiers]
go('sea still', 68)
go('sea still spp1', 69, samples=1)
for q in O:
    if q.name.startswith('PALM_F'):
        q.driver_remove('rotation_euler')
go('no wind spp1', 70, samples=1)
O['WASH'].hide_render = True
go('no wash spp1', 71, samples=1)
go('no wash', 72)
for n in ('JUNGLE', 'PALM_BELT', 'BUSHES', 'PLANTS'):
    O[n].hide_render = True
    go('hide ' + n, 73)
bpy.data.objects['SEA'].hide_render = True
go('hide sea', 74)
views.cam('b')
go('b hidden', 75)
open(os.path.join(out, '0000.png'), 'wb').write(b'x')
os._exit(0)
