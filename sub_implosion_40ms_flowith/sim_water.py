"""Mantaflow FLIP bake of the two water walls that slam onto the crushed waist (frames 474-640).
   blender -b --python sim_water.py -- <resolution> <cache_dir> [last_frame]
"""
import bpy, sys, math, os
from mathutils import Vector, noise
a = sys.argv[sys.argv.index('--')+1:]
RES = int(a[0]); CACHE = os.path.abspath(a[1]); LAST = int(a[2]) if len(a) > 2 else 640
F0 = 474
AX = Vector((-0.42, -0.25, -0.87)).normalized()     # nose direction, same as set E in build_scene.py

bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene; s.render.fps = 30; s.frame_start = F0; s.frame_end = LAST
s.gravity = (0, 0, 0); s.use_gravity = False

def link(name, verts, faces):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    o = bpy.data.objects.new(name, me); s.collection.objects.link(o); return o

def cyl(name, x0, x1, r0, r1, n=40):
    q = AX.to_track_quat('X', 'Z'); v = []
    for x, r in ((x0, r0), (x1, r1)):
        for i in range(n):
            t = 2*math.pi*i/n; v.append(q @ Vector((x, r*math.cos(t), r*math.sin(t))))
    f = [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2*n))]
    return link(name, v, f)

def fluid(o, kind):
    m = o.modifiers.new('Fluid', 'FLUID'); m.fluid_type = kind; return m

# obstacles: rigid collars + crushed waist (hour-glass proxy)
for i, (x0, x1, r0, r1) in enumerate(((-4.2, -1.3, .5, 1.02), (1.3, 3.0, 1.02, .6), (-1.35, -.1, .85, .33), (.1, 1.35, .33, .85))):
    m = fluid(cyl('Obst%d' % i, x0, x1, r0, r1), 'EFFECTOR')
    m.effector_settings.surface_distance = .3; m.effector_settings.effector_type = 'COLLISION'

# two water walls with a fingered leading face
def wall(name, sx):
    ny, nz = 26, 70; v = []; f = []
    y0, y1, z0, z1 = -.95, 1.35, -3.9, 3.9
    for layer in (0, 1):
        for j in range(nz+1):
            for i in range(ny+1):
                y = y0+(y1-y0)*i/ny; z = z0+(z1-z0)*j/nz
                if layer: x = 3.45
                else:
                    n = noise.noise(Vector((y*1.5, z*1.3, 7*sx)))*.55+noise.noise(Vector((y*3.6, z*3.4, 3*sx)))*.25
                    edge = abs(y-.1)/1.25
                    x = 2.62+.42*n + .16*(z*z)/9 - .35*edge**2 + .1*sx
                v.append((sx*x, y, z+.15*sx))
    N = (nx := ny+1)*(nz+1)
    idx = lambda l, i, j: l*N+j*nx+i
    for j in range(nz):
        for i in range(ny):
            for l in (0, 1):
                q = (idx(l, i, j), idx(l, i+1, j), idx(l, i+1, j+1), idx(l, i, j+1)); f.append(q if l else q[::-1])
    for j in range(nz):
        for i in (0, ny): f.append((idx(0, i, j), idx(0, i, j+1), idx(1, i, j+1), idx(1, i, j)))
    for i in range(ny):
        for j in (0, nz): f.append((idx(0, i, j), idx(1, i, j), idx(1, i+1, j), idx(0, i+1, j)))
    o = link(name, v, f)
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT'); o.select_set(False)
    m = fluid(o, 'FLOW').flow_settings
    m.flow_type = 'LIQUID'; m.flow_behavior = 'GEOMETRY'; m.use_initial_velocity = True
    m.velocity_coord = (-sx*2.9, -.35, .25*sx)
wall('WallL', -1); wall('WallR', 1)

bpy.ops.mesh.primitive_cube_add(size=1, location=(0, .1, 0)); d = bpy.context.object; d.name = 'WaterFLIP'
d.dimensions = (7.0, 4.4, 8.6); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
D = fluid(d, 'DOMAIN').domain_settings
D.domain_type = 'LIQUID'; D.resolution_max = RES; D.cache_directory = CACHE; D.cache_type = 'ALL'
D.cache_frame_start = F0; D.cache_frame_end = LAST
for b in ('front', 'back', 'left', 'right', 'top', 'bottom'): setattr(D, 'use_collision_border_'+b, False)
D.use_mesh = True; D.mesh_scale = 2; D.mesh_particle_radius = 1.6; D.mesh_smoothen_pos = 2; D.mesh_smoothen_neg = 1
for _a in ('use_spray_particles', 'use_foam_particles', 'use_bubble_particles'):
    if hasattr(D, _a): setattr(D, _a, False)
D.use_speed_vectors = False; D.flip_ratio = .97; D.timesteps_max = 3; D.particle_radius = 1.1
D.use_diffusion = True; D.surface_tension = .02; D.viscosity_exponent = 5
# bullet time: real speed for the slam, slowing to ~1/3 for the crown and the flash, then resuming
for fr, ts in ((F0, 1.0), (500, 1.0), (516, .42), (572, .30), (600, .6), (LAST, .8)):
    D.time_scale = ts; D.keyframe_insert('time_scale', frame=fr)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(CACHE), 'water_sim.blend'))
bpy.context.view_layer.objects.active = d; d.select_set(True)
import time; t = time.time()
print('BAKE', bpy.ops.fluid.bake_all(), round(time.time()-t, 1), 's')
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(CACHE), 'water_sim.blend'))


# Export evaluated liquid surface mesh per frame to compact .npz (zero cache path coupling)
import numpy as np
export_dir = os.path.abspath(a[3]) if len(a) > 3 else None
if export_dir:
    os.makedirs(export_dir, exist_ok=True)
    deps = bpy.context.evaluated_depsgraph_get()
    exported = 0
    for fr in range(F0, LAST + 1):
        s.frame_set(fr)
        deps.update()
        eo = d.evaluated_get(deps)
        me = eo.to_mesh()
        me.calc_loop_triangles()
        nv = len(me.vertices); nt = len(me.loop_triangles)
        if nv > 0 and nt > 0:
            V = np.empty(nv * 3, np.float32); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3)
            M = np.array(eo.matrix_world, dtype=np.float32)
            Vw = (V @ M[:3, :3].T) + M[:3, 3]
            T = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get('vertices', T); T = T.reshape(-1, 3)
            np.savez_compressed(os.path.join(export_dir, f'water_{fr:04d}.npz'), v=Vw, t=T)
            exported += 1
        eo.to_mesh_clear()
        if fr % 20 == 0 or fr in (475, 500, 520, 569, 600):
            print(f'EXPORT f={fr:04d} nv={nv} nt={nt}', flush=True)
    print(f'EXPORT_DONE count={exported} dir={export_dir}', flush=True)
