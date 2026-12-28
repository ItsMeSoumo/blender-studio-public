"""Small modelling library for the robot test. Units: metres, Z up, the robot looks to -Y."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix, Euler

pi = math.pi


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.curves, bpy.data.images):
        for b in list(coll):
            coll.remove(b)


def link(o, coll=None):
    (coll or bpy.context.scene.collection).objects.link(o)
    return o


def obj(name, me, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, angle=35, coll=None):
    """object from a mesh or bmesh, smooth with sharp edges over `angle` degrees"""
    if isinstance(me, bmesh.types.BMesh):
        m = bpy.data.meshes.new(name)
        me.to_mesh(m)
        me.free()
        me = m
    me.shade_smooth()
    if angle:
        me.set_sharp_from_angle(angle=math.radians(angle))
    o = bpy.data.objects.new(name, me)
    o.location = loc
    o.rotation_euler = rot
    if mat:
        me.materials.clear()
        for m in (mat if isinstance(mat, (list, tuple)) else [mat]):
            me.materials.append(m)
    link(o, coll)
    if parent:
        o.parent = parent
    return o


def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    o.location = loc
    o.rotation_euler = rot
    o.empty_display_size = .03
    link(o)
    o.parent = parent
    return o


def fillet(pts, rad, n=5):
    """rounds the inner corners of an open 2D polyline. rad: one number or a list for each point"""
    out = []
    N = len(pts)
    P = [Vector(p) for p in pts]
    for i, p in enumerate(P):
        r = rad[i] if isinstance(rad, (list, tuple)) else rad
        if i in (0, N - 1) or r <= 0:
            out.append(tuple(p))
            continue
        a = (P[i - 1] - p)
        b = (P[i + 1] - p)
        la, lb = a.length, b.length
        if la < 1e-7 or lb < 1e-7:
            continue
        a /= la
        b /= lb
        ang = math.acos(max(-1, min(1, a.dot(b))))
        if ang > pi - .02:
            out.append(tuple(p))
            continue
        t = min(r / math.tan(ang / 2), la * .49, lb * .49)
        r2 = t * math.tan(ang / 2)
        c = p + (a + b).normalized() * (r2 / math.sin(ang / 2))
        s, e = p + a * t, p + b * t
        v0, v1 = s - c, e - c
        th = math.atan2(v0.x * v1.y - v0.y * v1.x, v0.dot(v1))
        for k in range(n + 1):
            q = th * k / n
            out.append((c.x + v0.x * math.cos(q) - v0.y * math.sin(q), c.y + v0.x * math.sin(q) + v0.y * math.cos(q)))
    return out


def lathe_bm(prof, seg=64, axis='Z', a0=0., a1=2 * pi):
    """turns a profile [(radius, height)] round the axis"""
    bm = bmesh.new()
    full = abs(a1 - a0 - 2 * pi) < 1e-6
    n = seg if full else seg + 1
    rings = []
    for r, z in prof:
        if r < 1e-6 and full:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(a0 + (a1 - a0) * k / seg), r * math.sin(a0 + (a1 - a0) * k / seg), z)) for k in range(n)])
    for A, B in zip(rings, rings[1:]):
        for k in range(seg):
            j = (k + 1) % n
            if len(A) == 1 and len(B) == 1:
                continue
            if len(A) == 1:
                f = (A[0], B[j], B[k])
            elif len(B) == 1:
                f = (A[k], A[j], B[0])
            else:
                f = (A[k], A[j], B[j], B[k])
            try:
                bm.faces.new(f)
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if axis == 'Y':     # the profile axis points to -Y (to the front)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(pi / 2, 3, 'X'))
    if axis == 'X':     # the profile axis points to +X
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(pi / 2, 3, 'Y'))
    return bm


def lathe(name, prof, mat=None, seg=64, axis='Z', r=0., n=4, **kw):
    if r:
        prof = fillet(prof, r, n)
    a0, a1 = kw.pop('a0', 0.), kw.pop('a1', 2 * pi)
    return obj(name, lathe_bm(prof, seg, axis, a0, a1), mat, **kw)


def box_bm(size, r=.004, seg=3):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if r:
        bmesh.ops.bevel(bm, geom=list(bm.edges) + list(bm.verts), offset=r, segments=seg, profile=.5, affect='EDGES', clamp_overlap=True)
    return bm


def box(name, size, mat=None, r=.004, seg=3, **kw):
    return obj(name, box_bm(size, r, seg), mat, **kw)


def sup(a, b, e, n=64):
    """superellipse outline with half axes a, b and exponent e (2 = ellipse, 5 = rounded box)"""
    out = []
    for k in range(n):
        t = 2 * pi * k / n
        c, s = math.cos(t), math.sin(t)
        out.append((a * abs(c) ** (2 / e) * (1 if c >= 0 else -1), b * abs(s) ** (2 / e) * (1 if s >= 0 else -1)))
    return out


def loft_bm(rings, cap=True):
    """rings: lists of 3D points with the same count"""
    bm = bmesh.new()
    R = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(R[0])
    for A, B in zip(R, R[1:]):
        for k in range(n):
            j = (k + 1) % n
            bm.faces.new((A[k], A[j], B[j], B[k]))
    if cap:
        bm.faces.new(R[0][::-1])
        bm.faces.new(R[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def tube(name, pts, r, mat=None, res=6, kind='NURBS', parent=None, loc=(0, 0, 0)):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = r
    cu.bevel_resolution = res
    cu.use_fill_caps = True
    s = cu.splines.new(kind)
    s.points.add(len(pts) - 1)
    for p, q in zip(s.points, pts):
        p.co = (*q, 1)
    if kind == 'NURBS':
        s.order_u = 4
        s.use_endpoint_u = True
        s.resolution_u = 12
    if mat:
        cu.materials.append(mat)
    o = bpy.data.objects.new(name, cu)
    o.location = loc
    link(o)
    o.parent = parent
    return o


def modify(o, kind, apply=True, **kw):
    m = o.modifiers.new(kind, kind)
    for k, v in kw.items():
        setattr(m, k, v)
    if apply:
        bake(o)
    return o


def bake(o):
    """applies all modifiers"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
    o.modifiers.clear()
    old = o.data
    o.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return o


def cut(o, cutter, op='DIFFERENCE', angle=35, keep=False):
    modify(o, 'BOOLEAN', object=cutter, operation=op, solver='EXACT')
    if not keep:
        bpy.data.objects.remove(cutter)
    o.data.shade_smooth()
    o.data.set_sharp_from_angle(angle=math.radians(angle))
    return o


def join(name, objs):
    """joins meshes in world space, keeps the material slots"""
    bpy.context.view_layer.update()
    bm = bmesh.new()
    mats = []
    for o in objs:
        me = o.data
        if o.type != 'MESH':
            dg = bpy.context.evaluated_depsgraph_get()
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        n0 = len(bm.faces)
        v0 = len(bm.verts)
        idx = []
        for m in (me.materials or [None]):
            if m not in mats:
                mats.append(m)
            idx.append(mats.index(m))
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bmesh.ops.transform(bm, matrix=o.matrix_world, verts=bm.verts[v0:])
        for f in bm.faces[n0:]:
            f.material_index = idx[min(f.material_index, len(idx) - 1)] if idx else 0
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    for o in objs:
        bpy.data.objects.remove(o)
    o = bpy.data.objects.new(name, me)
    link(o)
    return o


def flat(name, col, rough=.5, metal=0., emit=0.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*col, 1)
        b.inputs['Emission Strength'].default_value = emit
    m.diffuse_color = (*col, 1)
    return m


def aim(o, target, roll=0.):
    d = Vector(target) - Vector(o.location)
    o.rotation_euler = (d.to_track_quat('-Z', 'Y').to_matrix() @ Matrix.Rotation(roll, 3, 'Z')).to_euler()
    return o


def camera(loc, target, lens=50, name='Cam'):
    c = bpy.data.cameras.new(name)
    c.lens = lens
    c.clip_start = .02
    o = bpy.data.objects.new(name, c)
    o.location = loc
    link(o)
    aim(o, target)
    bpy.context.scene.camera = o
    return o


def area(name, loc, target, size, power, col=(1, 1, 1), size_y=None):
    l = bpy.data.lights.new(name, 'AREA')
    l.energy = power
    l.color = col
    l.size = size
    if size_y:
        l.shape = 'RECTANGLE'
        l.size_y = size_y
    o = bpy.data.objects.new(name, l)
    o.location = loc
    link(o)
    aim(o, target)
    return o


def world(col, power=1.):
    w = bpy.data.worlds.new('W')
    w.use_nodes = True
    b = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    b.inputs[0].default_value = (*col, 1)
    b.inputs[1].default_value = power
    bpy.context.scene.world = w
    return w


def eevee(w, h, spp=16, rt=False, look='AgX - Medium High Contrast', ev=0.):
    s = bpy.context.scene
    s.render.engine = 'BLENDER_EEVEE'
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.resolution_percentage = 100
    s.eevee.taa_render_samples = spp
    s.eevee.use_raytracing = rt
    s.view_settings.view_transform = 'AgX'
    s.view_settings.look = look
    s.view_settings.exposure = ev
    s.render.image_settings.file_format = 'PNG'
    return s


def shot(path):
    s = bpy.context.scene
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)
