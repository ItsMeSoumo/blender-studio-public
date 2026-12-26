"""Standalone 1-shot Set D (frame_0315) Interior Cabin builder for Blender 5.2.6.

Combines Muse MCP dramatic dark-steel buckling + red caged lamp + cyan viewport mood
with crisp brass-bezel dark-navy pressure gauges, real numpy diamond-plate floor,
riveted hull plates, conduits, and ZERO banned elements (no human, no Voronoi cracks,
no Tron rib strips, no tombstone seats, no jelly beacon, no laser jets, no captions).

Safe for both live Blender MCP TCP look-dev and headless GH Actions Cycles 1080x1920.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

# Tunable look-dev params (mutated live over MCP TCP socket 127.0.0.1:9876!)
PARAMS = {
    "cam_pos": (-0.20, -0.55, -0.05),
    "cam_tgt": (0.04, 6.20, -0.08),
    "cam_lens": 25.0,
    "cam_roll_deg": -3.5,
    "exposure": -0.05,
    "buckle_right": 0.76,
    "buckle_left": 0.16,
    "red_power": 95.0,
    "red_color": (1.0, 0.11, 0.04),
    "red_radius": 0.045,
    "red_loc": (-0.82, 2.35, 0.90),
    "bulb_strength": 22.0,
    "cyan_power": 170.0,
    "cyan_color": (0.14, 0.78, 1.0),
    "rim_left_power": 8.0,
    "rim_right_power": 42.0,
    "floor_wet": 0.17,
    "wall_rough": 0.50,
    "rib_rough": 0.42,
    "dial_emis": 0.9,
    "ocean_glow": 1.1,
}


def ensure_nt(idb):
    if getattr(idb, "node_tree", None) is None and hasattr(idb, "use_nodes"):
        idb.use_nodes = True
    return idb.node_tree


class NT:
    def __init__(self, tree):
        self.t = tree

    def n(self, kind, props=None, **inp):
        nd = self.t.nodes.new(kind)
        for k, v in (props or {}).items():
            setattr(nd, k, v)
        for k, v in inp.items():
            self.set(nd, k, v)
        return nd

    def set(self, nd, key, v):
        key = (
            int(key[1:])
            if isinstance(key, str) and key[0] == "_" and key[1:].isdigit()
            else key.replace("_", " ")
            if isinstance(key, str)
            else key
        )
        sk = nd.inputs[key]
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sk)
        elif isinstance(v, bpy.types.Node):
            self.t.links.new(v.outputs[0], sk)
        else:
            if sk.type == "RGBA" and len(v) == 3:
                v = (*v, 1.0)
            sk.default_value = v


def link(o, parent=None, sc=None):
    (sc or bpy.context.scene).collection.objects.link(o)
    if parent:
        o.parent = parent
    return o


def mesh_obj(name, verts, faces, mat=None, parent=None, smooth=True, uv=None, angle=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    if smooth and len(me.polygons) > 0:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if angle is not None:
        me.set_sharp_from_angle(angle=angle)
    if uv is not None:
        l = me.uv_layers.new(name="UVMap")
        idx = np.empty(len(me.loops), int)
        me.loops.foreach_get("vertex_index", idx)
        l.data.foreach_set("uv", np.asarray(uv, np.float32)[idx].ravel())
    if mat:
        me.materials.append(mat)
    return link(bpy.data.objects.new(name, me), parent)


def empty(name, parent=None):
    return link(bpy.data.objects.new(name, None), parent)


def look(eye, target, roll=0.0, up=Vector((0, 0, 1))):
    eye, target = Vector(eye), Vector(target)
    z = (eye - target).normalized()
    x = up.cross(z)
    if x.length < 1e-5:
        x = Vector((1, 0, 0)).cross(z)
    x.normalize()
    y = z.cross(x)
    M = Matrix((x, y, z)).transposed().to_4x4()
    return Matrix.Translation(eye) @ M @ Matrix.Rotation(roll, 4, "Z")


def lathe(name, prof, mat, parent=None, n=96, axis="X", angle=0.6):
    verts, faces = [], []
    m = len(prof)
    for i in range(n):
        t = 2 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        for x, r in prof:
            verts.append((x, r * c, r * s))
    for i in range(n):
        j = (i + 1) % n
        for k in range(m - 1):
            faces.append((i * m + k, j * m + k, j * m + k + 1, i * m + k + 1))
    o = mesh_obj(name, verts, faces, mat, parent, angle=angle)
    if axis == "Z":
        o.rotation_euler = (0, -math.pi / 2, 0)
    if axis == "Y":
        o.rotation_euler = (0, 0, math.pi / 2)
    return o


def box(name, size, loc, mat, parent=None, bevel=0.01, rot=(0, 0, 0), seg=2):
    x, y, z = (s / 2 for s in size)
    verts = [(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = mesh_obj(name, verts, faces, mat, parent, angle=0.6)
    o.location = loc
    o.rotation_euler = rot
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width = bevel
        b.segments = seg
    return o


def tube(name, pts, r, mat, parent=None, n=10):
    verts, faces = [], []
    up = Vector((0.31, 0.52, 0.79))
    P = [Vector(p) for p in pts]
    m = len(P)
    for i, p in enumerate(P):
        t = P[min(i + 1, m - 1)] - P[max(i - 1, 0)]
        t = t.normalized() if t.length > 1e-9 else Vector((1, 0, 0))
        a = t.cross(up)
        if a.length < 1e-4:
            a = t.cross(Vector((0, 1, 0)))
        a.normalize()
        b = t.cross(a)
        for k in range(n):
            q = 2 * math.pi * k / n
            verts.append(p + (a * math.cos(q) + b * math.sin(q)) * r)
    for i in range(m - 1):
        for k in range(n):
            faces.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k))
    return mesh_obj(name, verts, faces, mat, parent)


def bolt_mesh(name, mat, r=0.04, h=0.036):
    verts, faces = [], []
    n = 24
    hexr = lambda t: r * math.cos(math.pi / 6) / math.cos((t % (math.pi / 3)) - math.pi / 6)
    rings = [
        (lambda t: r * 1.28, 0),
        (lambda t: r * 1.28, h * 0.24),
        (hexr, h * 0.28),
        (hexr, h * 0.90),
        (lambda t: hexr(t) * 0.85, h * 1.05),
        (lambda t: 1e-4, h * 1.08),
    ]
    for fn, z in rings:
        for i in range(n):
            t = 2 * math.pi * i / n
            verts.append((fn(t) * math.cos(t), fn(t) * math.sin(t), z))
    for k in range(len(rings) - 1):
        for i in range(n):
            faces.append((k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.set_sharp_from_angle(angle=0.5)
    me.materials.append(mat)
    return me


def ring_bolts(me, parent, x, R, n, radial=True, phase=0.0, face=1, axis="X"):
    out = []
    for i in range(n):
        t = 2 * math.pi * (i + phase) / n
        o = link(bpy.data.objects.new("bolt", me), parent)
        d = Vector((0, math.cos(t), math.sin(t)))
        o.location = (x, R * d.y, R * d.z)
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = (d if radial else Vector((face, 0, 0))).to_track_quat("Z", "Y")
        out.append(o)
    return out


# ------------------------------------------------------------------ procedural textures (numpy)
def pack_img(name, arr, is_data=True):
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    h, w = arr.shape[:2]
    im = bpy.data.images.new(name, w, h, float_buffer=True, is_data=is_data)
    px = np.ones((h, w, 4), np.float32)
    if arr.ndim == 2:
        px[..., 0] = arr
        px[..., 1] = arr
        px[..., 2] = arr
    else:
        px[..., :3] = arr
    im.pixels.foreach_set(px.ravel())
    im.pack()
    return im


def diamond_plate_imgs():
    """512px alternating raised lozenge diamond-plate height + wet roughness maps."""
    sz = 512
    tiles = 8.0
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz * tiles
    ci = np.floor(xx).astype(int)
    cj = np.floor(yy).astype(int)
    fx = (xx - ci) - 0.5
    fy = (yy - cj) - 0.5
    alt = ((ci + cj) % 2) == 0
    # Rotated 45/-45 elongated capsule lozenge
    a = np.where(alt, (fx + fy) * 0.7071, (fx - fy) * 0.7071)
    b = np.where(alt, (fx - fy) * 0.7071, (fx + fy) * 0.7071)
    d = np.hypot(a / 0.36, b / 0.12)
    h = np.clip((1.0 - d) * 3.8, 0.0, 1.0)
    h = h * h * (3.0 - 2.0 * h)
    # Subtle micro wear & puddles
    rng = np.random.default_rng(17)
    fq = np.fft.fftfreq(sz)
    lp = np.exp(-(fq[:, None] ** 2 + fq[None, :] ** 2) / (2 * 0.012 ** 2))
    n_s = np.real(np.fft.ifft2(np.fft.fft2(rng.random((sz, sz))) * lp))
    n_s = ((n_s - n_s.min()) / (n_s.max() - n_s.min())).astype(np.float32)
    # Raised treads slick/wet (low rough); valleys slightly rougher with damp pool spots
    rough = np.clip(0.56 - 0.38 * h - 0.16 * np.clip((n_s - 0.42) * 5.0, 0.0, 1.0), 0.10, 0.72)
    col = np.stack([
        0.040 + 0.055 * h + 0.012 * n_s,
        0.052 + 0.068 * h + 0.014 * n_s,
        0.066 + 0.082 * h + 0.018 * n_s,
    ], -1)
    return pack_img("dp_col", col, False), pack_img("dp_h", h, True), pack_img("dp_r", rough, True)


def riveted_panel_imgs():
    """512px dark riveted pressure-hull steel panels with vertical damp streaks (ZERO Voronoi!)."""
    sz = 512
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz
    # 4 x 2 panel grid seams
    sx = np.abs(((xx * 4.0) % 1.0) - 0.5)
    sy = np.abs(((yy * 2.0) % 1.0) - 0.5)
    seam = np.maximum(np.clip((sx - 0.482) / 0.012, 0.0, 1.0), np.clip((sy - 0.482) / 0.012, 0.0, 1.0))
    # Neat staggered rivet rows flanking every seam
    rx_u = (xx * 32.0) % 1.0 - 0.5
    ry_v = (yy * 16.0) % 1.0 - 0.5
    near_v = (np.abs(((xx * 4.0 + 0.055) % 1.0) - 0.5) < 0.025) | (np.abs(((xx * 4.0 - 0.055) % 1.0) - 0.5) < 0.025)
    near_h = (np.abs(((yy * 2.0 + 0.065) % 1.0) - 0.5) < 0.028) | (np.abs(((yy * 2.0 - 0.065) % 1.0) - 0.5) < 0.028)
    rd_v = np.hypot((xx * 4.0 % 1.0 - np.where((xx * 4.0 % 1.0) < 0.5, 0.055, 0.945)) * 18.0, ry_v * 1.8)
    rd_h = np.hypot(rx_u * 1.8, (yy * 2.0 % 1.0 - np.where((yy * 2.0 % 1.0) < 0.5, 0.065, 0.935)) * 16.0)
    riv_v = np.where(near_v, np.clip(1.0 - np.hypot((rx_u * 0.4), ry_v * 2.4), 0.0, 1.0), 0.0)
    riv_h = np.where(near_h, np.clip(1.0 - np.hypot(rx_u * 2.4, (ry_v * 0.4)), 0.0, 1.0), 0.0)
    # Clean crisp dot grid of rivets along seams
    gx = (xx * 4.0) % 1.0
    gy = (yy * 2.0) % 1.0
    d_riv = np.ones((sz, sz), np.float32) * 9.0
    for pos in (0.045, 0.955):
        for k in range(10):
            cy = (k + 0.5) / 10.0
            d_riv = np.minimum(d_riv, np.hypot((gx - pos) * 1.0, (gy - cy) * 2.0))
        for k in range(10):
            cx = (k + 0.5) / 10.0
            d_riv = np.minimum(d_riv, np.hypot((gx - cx) * 1.0, (gy - pos) * 2.0))
    rivet = np.clip((0.024 - d_riv) / 0.012, 0.0, 1.0)
    # Subtle vertical condensation streaking
    rng = np.random.default_rng(29)
    st = rng.random((1, 64)).astype(np.float32)
    streak = np.repeat(np.repeat(st, sz, axis=0), 8, axis=1)
    h = np.clip(0.45 - 0.35 * seam + 0.50 * rivet + 0.08 * streak, 0.0, 1.0)
    col = np.stack([
        0.042 + 0.042 * rivet - 0.024 * seam + 0.012 * streak,
        0.056 + 0.050 * rivet - 0.030 * seam + 0.016 * streak,
        0.074 + 0.060 * rivet - 0.036 * seam + 0.022 * streak,
    ], -1)
    col = np.clip(col, 0.01, 0.45)
    return pack_img("pan_col", col, False), pack_img("pan_h", h, True)


def dial_face_image():
    """512px crisp dark-navy submarine gauge dial texture (cyan/amber/red arcs + white ticks)."""
    sz = 512
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    dx = (xx - sz * 0.5) / (sz * 0.5)
    dy = (yy - sz * 0.5) / (sz * 0.5)
    rr = np.hypot(dx, dy)
    ang = (np.degrees(np.arctan2(dy, dx)) + 360.0) % 360.0
    sweep = (225.0 - ang) % 360.0
    in_arc = sweep <= 270.0
    px = np.zeros((sz, sz, 3), np.float32)
    px[..., 0], px[..., 1], px[..., 2] = 0.018, 0.042, 0.068
    px *= np.clip(1.0 - rr * 0.45, 0.55, 1.0)[..., None]
    px[(rr >= 0.87) & (rr <= 0.92)] = (0.32, 0.52, 0.68)
    band = in_arc & (rr >= 0.72) & (rr <= 0.80)
    px[band & (sweep <= 160.0)] = (0.08, 0.82, 1.0)
    px[band & (sweep > 160.0) & (sweep <= 215.0)] = (1.0, 0.56, 0.06)
    px[band & (sweep > 215.0)] = (1.0, 0.14, 0.06)
    mod9 = np.abs(((sweep + 4.5) % 9.0) - 4.5)
    mod27 = np.abs(((sweep + 13.5) % 27.0) - 13.5)
    px[in_arc & (rr >= 0.61) & (rr <= 0.70) & (mod9 < 0.80)] = (0.72, 0.88, 0.96)
    px[in_arc & (rr >= 0.52) & (rr <= 0.71) & (mod27 < 1.50)] = (0.98, 0.99, 1.0)
    px[rr <= 0.12] = (0.18, 0.24, 0.30)
    return pack_img("dial_tex", px, False)


def ocean_abyss_image():
    """512px moody deep-ocean abyss backdrop seen through circular riveted viewport."""
    sz = 512
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz
    # Diagonal top-left sunlit shaft fading into deep abyssal cyan-navy
    beam1 = np.exp(-(((xx - 0.38) + (yy - 0.55) * 0.58) ** 2) / 0.025) * np.clip(yy * 1.4, 0.0, 1.0)
    beam2 = np.exp(-(((xx - 0.62) + (yy - 0.62) * 0.55) ** 2) / 0.040) * np.clip(yy * 1.2, 0.0, 1.0)
    rng = np.random.default_rng(91)
    grad = np.clip(yy, 0.0, 1.0)
    r = 0.008 + 0.065 * (grad ** 1.8) + 0.08 * beam1 + 0.04 * beam2
    g = 0.048 + 0.280 * (grad ** 1.35) + 0.34 * beam1 + 0.20 * beam2
    b = 0.085 + 0.420 * (grad ** 1.25) + 0.44 * beam1 + 0.28 * beam2
    # Crisp micro marine-snow / rising bubbles inside ocean backdrop
    px = np.stack([r, g, b], -1)
    for _ in range(95):
        cx = int(rng.uniform(35, sz - 35))
        cy = int(rng.uniform(35, sz - 35))
        rad = rng.uniform(1.6, 4.8)
        y0, y1 = max(0, int(cy - rad - 1)), min(sz, int(cy + rad + 2))
        x0, x1 = max(0, int(cx - rad - 1)), min(sz, int(cx + rad + 2))
        dy, dx = np.mgrid[y0:y1, x0:x1]
        d = np.hypot(dx - cx, dy - cy) / rad
        sp = np.clip(1.0 - d, 0.0, 1.0) ** 1.8 * rng.uniform(0.35, 0.85)
        px[y0:y1, x0:x1, 0] += sp * 0.45
        px[y0:y1, x0:x1, 1] += sp * 0.85
        px[y0:y1, x0:x1, 2] += sp * 1.0
    return pack_img("ocean_vp", np.clip(px, 0.0, 1.0), False)


def make_mat_simple(name, color, metallic=0.0, rough=0.38, coat=0.0, emis=None, bump_scale=0.0, bump_str=0.0):
    m = bpy.data.materials.new(name)
    nt = ensure_nt(m)
    nt.nodes.clear()
    N = NT(nt)
    b = N.n("ShaderNodeBsdfPrincipled", Base_Color=color, Metallic=metallic, Roughness=rough, Coat_Weight=coat, Coat_Roughness=0.10)
    if emis:
        N.set(b, "Emission Color", emis[0])
        N.set(b, "Emission Strength", emis[1])
    if bump_scale > 0:
        tc = N.n("ShaderNodeTexCoord").outputs["Object"]
        ns = N.n("ShaderNodeTexNoise", Vector=tc, Scale=bump_scale, Detail=5.0).outputs[0]
        N.set(b, "Normal", N.n("ShaderNodeBump", Strength=bump_str, Distance=0.012, Height=ns).outputs[0])
    N.n("ShaderNodeOutputMaterial", _0=b.outputs[0])
    return m


def worn_steel(name, paint, rough):
    """Painted steel: rust blotches, bare metal on chipped edges (bevel-normal mask), pitted bump."""
    m = bpy.data.materials.new(name)
    N = NT(ensure_nt(m))
    N.t.nodes.clear()
    tc = N.n("ShaderNodeTexCoord").outputs["Object"]
    big = N.n("ShaderNodeTexNoise", Vector=tc, Scale=3.2, Detail=8.0, Roughness=0.68).outputs[0]
    fine = N.n("ShaderNodeTexNoise", Vector=tc, Scale=26.0, Detail=6.0, Roughness=0.65).outputs[0]
    rust = N.n("ShaderNodeMapRange", _0=big, _1=0.55, _2=0.68, _3=0.0, _4=0.75).outputs[0]
    bev = N.n("ShaderNodeBevel", {"samples": 4}, Radius=0.012).outputs[0]
    geo = N.n("ShaderNodeNewGeometry").outputs["Normal"]
    dot = N.n("ShaderNodeVectorMath", {"operation": "DOT_PRODUCT"}, _0=bev, _1=geo).outputs["Value"]
    edge = N.n("ShaderNodeMapRange", _0=dot, _1=0.985, _2=0.86, _3=0.0, _4=1.0).outputs[0]
    chip = N.n("ShaderNodeMapRange", _0=fine, _1=0.40, _2=0.56, _3=0.0, _4=1.0).outputs[0]
    worn = N.n("ShaderNodeMath", {"operation": "MULTIPLY"}, _0=edge, _1=chip).outputs[0]
    c1 = N.n("ShaderNodeMix", {"data_type": "RGBA"}, _0=rust, _6=paint, _7=(0.115, 0.048, 0.022)).outputs[2]
    c2 = N.n("ShaderNodeMix", {"data_type": "RGBA"}, _0=worn, _6=c1, _7=(0.42, 0.44, 0.47)).outputs[2]
    rg = N.n("ShaderNodeMapRange", _0=big, _1=0.35, _2=0.70, _3=rough - 0.10, _4=rough + 0.24).outputs[0]
    bp = N.n("ShaderNodeBump", Strength=0.28, Distance=0.010, Height=fine, Normal=bev).outputs[0]
    b = N.n("ShaderNodeBsdfPrincipled", Base_Color=c2, Metallic=0.35, Roughness=rg, Coat_Weight=0.15, Coat_Roughness=0.15, Normal=bp)
    N.n("ShaderNodeOutputMaterial", _0=b.outputs[0])
    return m


# ------------------------------------------------------------------ buckling displacement
def buckle_co(x, y, z, R, L):
    """Asymmetric catastrophic hydrostatic buckling matching Muse mood (big right cave-in!)."""
    th = np.arctan2(z, y)
    r = np.hypot(y, z)
    ax = np.clip(np.sin(np.clip((x + 0.4) / (L + 0.4), 0.0, 1.0) * math.pi), 0.0, 1.0) ** 1.25
    # Right side (+Y in cabin-local X->world Y frame, wait check cabin rotation!)
    # Cabin rotated (0,0,pi/2): local +X -> world +Y (forward), local +Y -> world -X (LEFT!), local -Y -> world +X (RIGHT!)
    # So right wall is around th = pi (or -pi), left wall is th = 0!
    d_right = np.exp(-((np.cos(th) + 1.0) ** 2) / 0.28) * np.exp(-((z + 0.02) ** 2) / 0.90)
    d_right_crease = np.exp(-(((th_wrap(th - (math.pi - 0.20))) / 0.42) ** 2)) * np.exp(-((z - 0.26) ** 2) / 0.26)
    d_top = np.exp(-(((th_wrap(th - 1.35)) / 0.65) ** 2)) * 0.22
    d_left = np.exp(-((np.cos(th) - 1.0) ** 2) / 0.55) * 0.16
    disp = (
        PARAMS["buckle_right"] * (0.65 * d_right + 0.55 * d_right_crease)
        + PARAMS["buckle_left"] * (d_left + d_top)
    ) * ax
    # Clamp so cabin stays open & dramatic
    disp = np.clip(disp, -0.08, 0.78)
    fac = np.maximum(0.42, (r - disp * (r / R))) / np.maximum(r, 1e-6)
    return x, y * fac, z * fac


def th_wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def apply_buckle(o, R, L):
    me = o.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    x, y, z = buckle_co(co[:, 0], co[:, 1], co[:, 2], R, L)
    co2 = np.stack([x, y, z], -1).astype(np.float32)
    me.vertices.foreach_set("co", co2.ravel())
    me.update()
    if len(me.polygons) > 0:
        me.set_sharp_from_angle(angle=0.55)


def rivet_rows(name, rx, R, L, mat, parent, count=52, rr=0.018):
    ri = R - 0.215
    rings = [(1.0, 0.0), (0.92, 0.42), (0.60, 0.78), (0.02, 0.92)]
    ns = 8
    V, F = [], []
    P = lambda x, t: np.array([float(c) for c in np.ravel(buckle_co(np.float64(x), ri * math.cos(t), ri * math.sin(t), R, L))])
    for row in (-0.056, 0.056):
        for k in range(count):
            t = 2 * math.pi * (k + 0.5) / count
            p = P(rx + row, t)
            tt = P(rx + row, t + 0.01) - P(rx + row, t - 0.01)
            tx = P(rx + row + 0.01, t) - P(rx + row - 0.01, t)
            tt /= np.linalg.norm(tt); tx /= np.linalg.norm(tx)
            n = np.cross(tt, tx); n /= np.linalg.norm(n)
            if n @ np.array([0.0, p[1], p[2]]) > 0:
                n = -n
            tx = np.cross(n, tt)
            base = len(V)
            for (a, h) in rings:
                for j in range(ns):
                    q = 2 * math.pi * j / ns
                    V.append(tuple(p + rr * (a * (math.cos(q) * tt + math.sin(q) * tx) + h * n)))
            for i in range(len(rings) - 1):
                for j in range(ns):
                    F.append((base + i * ns + j, base + i * ns + (j + 1) % ns, base + (i + 1) * ns + (j + 1) % ns, base + (i + 1) * ns + j))
    return mesh_obj(name, V, F, mat, parent)


def build_scene(engine="BLENDER_EEVEE", samples=24, res_x=540, res_y=960):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "Set_D_MCP"
    sc.render.engine = engine
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.use_motion_blur = False
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        sc.view_settings.look = "None"
    sc.view_settings.exposure = PARAMS["exposure"]

    if engine == "CYCLES":
        sc.cycles.device = "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
        try:
            sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        except Exception:
            pass
        sc.cycles.use_adaptive_sampling = True
        sc.cycles.adaptive_threshold = 0.040
        sc.cycles.adaptive_min_samples = 6
        sc.cycles.max_bounces = 5
        sc.cycles.diffuse_bounces = 2
        sc.cycles.glossy_bounces = 2
        sc.cycles.transmission_bounces = 2
        sc.cycles.transparent_max_bounces = 6
        sc.cycles.volume_bounces = 0
        sc.cycles.caustics_reflective = False
        sc.cycles.caustics_refractive = False
        sc.cycles.sample_clamp_direct = 18.0
        sc.cycles.sample_clamp_indirect = 5.0
        if hasattr(sc.render, "compositor_device"):
            sc.render.compositor_device = "CPU"
    else:
        # EEVEE Next / 5.2 fast preview tuning
        if hasattr(sc.eevee, "taa_render_samples"):
            sc.eevee.taa_render_samples = samples
        if hasattr(sc.eevee, "use_raytracing"):
            sc.eevee.use_raytracing = True

    # Dark abyssal world (no bright washed-out interior!)
    w = bpy.data.worlds.new("Abyss")
    sc.world = w
    nw = ensure_nt(w)
    nw.nodes.clear()
    Nw = NT(nw)
    Nw.n("ShaderNodeOutputWorld", _0=Nw.n("ShaderNodeBackground", Color=(0.008, 0.022, 0.036), Strength=0.35))

    # Materials
    pc, ph = riveted_panel_imgs()
    pan_m = bpy.data.materials.new("HullPanel")
    Np = NT(ensure_nt(pan_m))
    Np.t.nodes.clear()
    uv_p = Np.n("ShaderNodeTexCoord").outputs["UV"]
    mp_p = Np.n("ShaderNodeMapping", Vector=uv_p)
    mp_p.inputs["Scale"].default_value = (4.0, 4.0, 1.0)
    b_pan = Np.n("ShaderNodeBsdfPrincipled", Metallic=0.35, Roughness=PARAMS["wall_rough"], Coat_Weight=0.28, Coat_Roughness=0.14)
    Np.set(b_pan, "Base Color", Np.n("ShaderNodeTexImage", {"image": pc}, Vector=mp_p.outputs[0]).outputs[0])
    Np.set(b_pan, "Normal", Np.n("ShaderNodeBump", Strength=0.55, Distance=0.015, Height=Np.n("ShaderNodeTexImage", {"image": ph}, Vector=mp_p.outputs[0]).outputs[0]).outputs[0])
    Np.n("ShaderNodeOutputMaterial", _0=b_pan.outputs[0])

    dc, dh, dr = diamond_plate_imgs()
    dp_m = bpy.data.materials.new("DiamondDeck")
    Nd = NT(ensure_nt(dp_m))
    Nd.t.nodes.clear()
    uv_d = Nd.n("ShaderNodeTexCoord").outputs["UV"]
    mp_d = Nd.n("ShaderNodeMapping", Vector=uv_d)
    mp_d.inputs["Scale"].default_value = (2.2, 9.8, 1.0)
    b_dp = Nd.n("ShaderNodeBsdfPrincipled", Metallic=0.60, Coat_Weight=0.85, Coat_Roughness=PARAMS["floor_wet"])
    Nd.set(b_dp, "Base Color", Nd.n("ShaderNodeTexImage", {"image": dc}, Vector=mp_d.outputs[0]).outputs[0])
    Nd.set(b_dp, "Roughness", Nd.n("ShaderNodeTexImage", {"image": dr}, Vector=mp_d.outputs[0]).outputs[0])
    Nd.set(b_dp, "Normal", Nd.n("ShaderNodeBump", Strength=0.78, Distance=0.018, Height=Nd.n("ShaderNodeTexImage", {"image": dh}, Vector=mp_d.outputs[0]).outputs[0]).outputs[0])
    film = Nd.n("ShaderNodeTexNoise", Vector=Nd.n("ShaderNodeTexCoord").outputs["Object"], Scale=2.6, Detail=5.0).outputs[0]
    Nd.set(b_dp, "Coat Weight", Nd.n("ShaderNodeMapRange", _0=film, _1=0.38, _2=0.62, _3=0.15, _4=0.95).outputs[0])
    rip = Nd.n("ShaderNodeTexNoise", Vector=Nd.n("ShaderNodeTexCoord").outputs["Object"], Scale=9.0, Detail=3.0).outputs[0]
    b1 = Nd.n("ShaderNodeBump", Strength=0.35, Distance=0.03, Height=rip).outputs[0]
    Nd.set(b_dp, "Coat Normal", Nd.n("ShaderNodeBump", Strength=0.45, Distance=0.018, Height=Nd.n("ShaderNodeTexImage", {"image": dh}, Vector=mp_d.outputs[0]).outputs[0], Normal=b1).outputs[0])
    Nd.n("ShaderNodeOutputMaterial", _0=b_dp.outputs[0])

    rib_m = worn_steel("RibSteel", (0.095, 0.120, 0.148), PARAMS["rib_rough"])
    dark_m = make_mat_simple("DarkSteel", (0.045, 0.058, 0.072), 0.40, 0.36, coat=0.25)
    cage_m = make_mat_simple("CageIron", (0.06, 0.065, 0.072), 0.95, 0.34)
    yel_m = make_mat_simple("SafetyGold", (0.98, 0.44, 0.01), 0.05, 0.30, coat=0.55)
    brass_m = make_mat_simple("Brass", (0.82, 0.48, 0.13), 1.0, 0.22)
    pipe_m = make_mat_simple("CopperPipe", (0.58, 0.30, 0.14), 0.94, 0.28)
    rubber_m = make_mat_simple("RubberCable", (0.025, 0.030, 0.038), 0.05, 0.58)
    red_led = make_mat_simple("RedLED", (1.0, 0.08, 0.02), 0.0, 0.3, emis=((1.0, 0.08, 0.02), 1.5))
    cyan_led = make_mat_simple("CyanLED", (0.10, 0.85, 1.0), 0.0, 0.3, emis=((0.10, 0.85, 1.0), 1.3))
    amber_led = make_mat_simple("AmberLED", (1.0, 0.55, 0.04), 0.0, 0.3, emis=((1.0, 0.55, 0.04), 1.2))

    # Crisp 512px dial face material
    dial_im = dial_face_image()
    dial_m = bpy.data.materials.new("DialFace")
    Ndf = NT(ensure_nt(dial_m))
    Ndf.t.nodes.clear()
    dtex = Ndf.n("ShaderNodeTexImage", {"image": dial_im}, Vector=Ndf.n("ShaderNodeTexCoord").outputs["UV"]).outputs[0]
    dfb = Ndf.n("ShaderNodeBsdfPrincipled", Roughness=0.18, Coat_Weight=0.80, Coat_Roughness=0.05)
    Ndf.set(dfb, "Base Color", dtex)
    Ndf.set(dfb, "Emission Color", dtex)
    Ndf.set(dfb, "Emission Strength", PARAMS["dial_emis"])
    Ndf.n("ShaderNodeOutputMaterial", _0=dfb.outputs[0])

    # Ocean abyss viewport backdrop material
    oc_im = ocean_abyss_image()
    oc_m = bpy.data.materials.new("OceanViewport")
    No = NT(ensure_nt(oc_m))
    No.t.nodes.clear()
    otex = No.n("ShaderNodeTexImage", {"image": oc_im}, Vector=No.n("ShaderNodeTexCoord").outputs["UV"]).outputs[0]
    oem = No.n("ShaderNodeEmission", _0=otex, _1=PARAMS["ocean_glow"])
    No.n("ShaderNodeOutputMaterial", _0=oem.outputs[0])

    # Cabin dimensions
    R = 1.56
    L = 6.20
    cab = empty("Cabin")
    cab.rotation_euler = (0, 0, math.pi / 2)  # local +X -> world +Y, +Y -> world -X (LEFT), -Y -> world +X (RIGHT)

    # Hull wall cylinder WITH UV map for riveted plates!
    nx_w, nt_w = 56, 128
    xs = np.linspace(-1.0, L, nx_w)
    V, UV, Fc = [], [], []
    for i, x in enumerate(xs):
        for j in range(nt_w + 1):
            t = 2 * math.pi * j / nt_w
            V.append((x, R * math.cos(t), R * math.sin(t)))
            UV.append((i / (nx_w - 1), j / nt_w))
    for i in range(nx_w - 1):
        for j in range(nt_w):
            # Flip winding slightly so inside faces point inward
            Fc.append((i * (nt_w + 1) + j, (i + 1) * (nt_w + 1) + j, (i + 1) * (nt_w + 1) + j + 1, i * (nt_w + 1) + j + 1))
    wall = mesh_obj("Wall", V, Fc, pan_m, cab, uv=UV)
    apply_buckle(wall, R, L)

    # Heavy riveted I-beam ribs (9 arches along cabin spine!)
    rib_riv = bolt_mesh("RibRivet", rib_m, 0.022, 0.018)
    for idx in range(9):
        rx = -0.25 + idx * 0.72
        prof = [
            (rx - 0.088, R + 0.02),
            (rx - 0.088, R - 0.045),
            (rx - 0.028, R - 0.055),
            (rx - 0.024, R - 0.165),
            (rx - 0.082, R - 0.175),
            (rx - 0.082, R - 0.215),
            (rx + 0.082, R - 0.215),
            (rx + 0.082, R - 0.175),
            (rx + 0.024, R - 0.165),
            (rx + 0.028, R - 0.055),
            (rx + 0.088, R - 0.045),
            (rx + 0.088, R + 0.02),
        ]
        rib = lathe(f"Rib_{idx}", prof, rib_m, cab, 112, angle=0.55)
        apply_buckle(rib, R, L)
        rivet_rows(f"RibRivs_{idx}", rx, R, L, rib_m, cab)

    # Longitudinal conduits & hydraulic cable bundles (buckling WITH the hull!)
    for c_i, (th_c, rad_c, mat_c) in enumerate((
        (0.55, 0.024, pipe_m),
        (0.68, 0.018, rubber_m),
        (1.98, 0.020, rubber_m),
        (2.12, 0.028, pipe_m),
        (2.26, 0.016, rib_m),
        (-0.55, 0.022, rubber_m),
        (-2.55, 0.024, pipe_m),
    )):
        pts = []
        for x_p in np.linspace(-0.6, L - 0.1, 36):
            bx, by, bz = buckle_co(np.array([x_p]), np.array([(R - 0.068) * math.cos(th_c)]), np.array([(R - 0.068) * math.sin(th_c)]), R, L)
            pts.append((float(bx[0]), float(by[0]), float(bz[0])))
        tube(f"Conduit_{c_i}", pts, rad_c, mat_c, cab, 8)

    # Riveted circular viewport bulkhead (deep end, Muse silhouette + safety-gold collar!)
    vp = empty("Viewport", cab)
    vp.location = (L, 0, 0)
    PR = 0.66
    lathe("Bulkhead", [(0.0, R + 0.08), (-0.04, R + 0.04), (-0.04, PR + 0.18), (-0.12, PR + 0.16), (-0.12, PR + 0.02), (-0.02, PR - 0.02), (0.32, PR - 0.02)], rib_m, vp, 96)
    lathe("VpGoldRing", [(-0.042, PR + 0.25), (-0.082, PR + 0.25), (-0.082, PR + 0.195), (-0.042, PR + 0.195)], yel_m, vp, 96)
    lathe("VpInnerRim", [(-0.05, PR + 0.02), (-0.075, PR + 0.015), (-0.075, PR - 0.015), (0.04, PR - 0.02)], cyan_led, vp, 96)
    ring_bolts(bolt_mesh("VpBolt", rib_m, 0.042, 0.042), vp, -0.05, PR + 0.30, 20, radial=False, face=-1)
    ring_bolts(bolt_mesh("BhBolt", rib_m, 0.030, 0.030), vp, -0.04, 1.26, 36, radial=False, face=-1)
    for k in range(12):
        t = 2 * math.pi * (k + 0.5) / 12
        g = box(f"Gusset_{k}", (0.09, 0.26, 0.035), (-0.075, 1.11 * math.cos(t), 1.11 * math.sin(t)), rib_m, vp, 0.006)
        g.rotation_euler = (t, 0, 0)
    # torn-loose cables slung ACROSS the ceiling, rib to rib (lengthwise sag reads as hooks)
    for k, (x0, y0, z0, y1, z1, sag, rad) in enumerate(((2.05, 0.62, 1.16, -0.42, 1.18, 0.20, 0.015), (2.12, 0.70, 1.10, -0.30, 1.22, 0.29, 0.011), (3.45, 0.50, 1.20, -0.55, 1.08, 0.18, 0.013))):
        tube(f"SagCable_{k}", [(x0 + 0.10 * u, y0 + (y1 - y0) * u, z0 + (z1 - z0) * u - sag * 4 * u * (1 - u)) for u in np.linspace(0, 1, 28)], rad, rubber_m, cab, 10)
    # Recessed abyssal ocean disc right behind viewport
    od_n = 48
    ov = [(0.30, 0.0, 0.0)] + [(0.30, (PR + 0.04) * math.cos(2 * math.pi * k / od_n), (PR + 0.04) * math.sin(2 * math.pi * k / od_n)) for k in range(od_n)]
    ouv = [(0.5, 0.5)] + [(0.5 + 0.49 * math.cos(2 * math.pi * k / od_n), 0.5 + 0.49 * math.sin(2 * math.pi * k / od_n)) for k in range(od_n)]
    of = [(0, 1 + (k + 1) % od_n, 1 + k) for k in range(od_n)]
    mesh_obj("OceanBackdrop", ov, of, oc_m, vp, uv=ouv)
    # Subtle faint cyan glass sheen rim (ZERO black dot refraction!)
    gm = bpy.data.materials.new("VpRimGlass")
    Ng = NT(ensure_nt(gm))
    Ng.t.nodes.clear()
    lw = Ng.n("ShaderNodeLayerWeight", Blend=0.28).outputs["Facing"]
    em_g = Ng.n("ShaderNodeEmission", _0=(0.30, 0.85, 1.0), _1=0.65)
    Ng.n("ShaderNodeOutputMaterial", _0=Ng.n("ShaderNodeMixShader", _0=lw, _1=Ng.n("ShaderNodeBsdfTransparent"), _2=em_g).outputs[0])
    gd = mesh_obj("VpGlass", [(0.05, (PR - 0.01) * math.cos(2 * math.pi * k / od_n), (PR - 0.01) * math.sin(2 * math.pi * k / od_n)) for k in range(od_n)], [tuple(range(od_n - 1, -1, -1))], gm, vp)
    gd.visible_shadow = False

    # Wet dark diamond-plate floor deck (world space: +Y forward, Z=-1.04)
    dw, dy0, dy1 = 1.64, -1.0, L + 0.1
    dv = [(-dw / 2, dy0, -1.04), (dw / 2, dy0, -1.04), (dw / 2, dy1, -1.04), (-dw / 2, dy1, -1.04)]
    duv = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    mesh_obj("DiamondFloor", dv, [(0, 1, 2, 3)], dp_m, None, uv=duv)
    # Floor side curb rails + bolted tie-down strips
    for sx_f in (-0.78, 0.78):
        box(f"Curb_{sx_f}", (0.08, L + 1.0, 0.08), (sx_f, L / 2 - 0.4, -1.00), rib_m, None, 0.012)

    # Angled side consoles packed with crisp 512px dark-navy brass-bezel gauges!
    def dial(par, loc, r, needle_deg):
        G = empty("Dial", par)
        G.location = loc
        lathe("DBez", [(0, r * 1.18), (0.042, r * 1.18), (0.062, r * 1.10), (0.062, r * 0.99), (0.028, r * 0.97)], brass_m, G, 40, "Z")
        dn = 40
        dv_ = [(0.0, 0.0, 0.028)] + [(r * math.cos(2 * math.pi * k / dn), r * math.sin(2 * math.pi * k / dn), 0.028) for k in range(dn)]
        duv_ = [(0.5, 0.5)] + [(0.5 + 0.49 * math.cos(2 * math.pi * k / dn), 0.5 + 0.49 * math.sin(2 * math.pi * k / dn)) for k in range(dn)]
        df_ = [(0, 1 + k, 1 + (k + 1) % dn) for k in range(dn)]
        mesh_obj("DFace", dv_, df_, dial_m, G, uv=duv_)
        nd = mesh_obj("DN", [(-0.18 * r, 0.042 * r, 0.044), (-0.18 * r, -0.042 * r, 0.044), (0.80 * r, 0, 0.044)], [(0, 1, 2)], red_led, G, smooth=False)
        nd.rotation_euler = (0, 0, math.radians(needle_deg))

    for sx in (-1, 1):
        C = empty(f"Console_{'L' if sx < 0 else 'R'}")
        C.location = (sx * 0.98, 0.0, -0.46)
        C.rotation_euler = (0, sx * -0.68, 0)
        box("ConsBody", (0.58, 4.1, 0.09), (0, 2.35, 0), dark_m, C, 0.02)
        box("ConsTrim", (0.030, 4.1, 0.115), (-sx * 0.285, 2.35, 0.005), yel_m, C, 0.008)
        for i in range(5):
            y_d = 0.78 + i * 0.68
            # Needles angled into amber/red danger zone!
            dial(C, (-sx * 0.02, y_d, 0.045), 0.19, -35 - (i * 11) % 30)
            for k in range(3):
                box("Btn", (0.042, 0.042, 0.028), (sx * 0.22, y_d - 0.12 + k * 0.10, 0.055), [red_led, amber_led, cyan_led][(i + k) % 3], C, 0.006)
        box("ConsPedestal", (0.10, 3.9, 0.66), (sx * 1.12, 2.35, -0.82), dark_m, None, 0.015)

    # Real industrial caged emergency bulkhead lamp (upper-left rib, Muse position!)
    lamp_root = empty("RedCagedLamp")
    lamp_root.location = PARAMS["red_loc"]
    lamp_root.rotation_euler = (-0.18, -0.62, 0.25)
    lathe("LampBase", [(0.16, 0.12), (0.06, 0.12), (0.04, 0.145), (0.00, 0.145), (-0.01, 0.10)], dark_m, lamp_root, 32, "Z")
    # Inner glowing crimson filament bulb core
    bulb_m = make_mat_simple("BulbCore", PARAMS["red_color"], 0.0, 0.1, emis=(PARAMS["red_color"], PARAMS["bulb_strength"]))
    lathe("BulbGlass", [(0.0, 0.072), (-0.08, 0.070), (-0.135, 0.052), (-0.155, 0.026), (-0.16, 0.001)], bulb_m, lamp_root, 24, "Z")
    # Real 3D steel wire cage (6 curved meridian ribs + 2 equatorial rings!)
    for m_i in range(6):
        ang = 2 * math.pi * m_i / 6
        pts = [(0.108 * math.cos(a_s) * math.cos(ang), 0.108 * math.cos(a_s) * math.sin(ang), -0.01 - 0.185 * (1.0 - math.cos(a_s))) for a_s in np.linspace(0.0, math.pi * 0.52, 10)]
        tube(f"CageRib_{m_i}", pts, 0.009, cage_m, lamp_root, 6)
    for rz, rr in ((-0.075, 0.104), (-0.145, 0.086)):
        rpts = [(rr * math.cos(a), rr * math.sin(a), rz) for a in np.linspace(0, 2 * math.pi, 25)]
        tube(f"CageRing_{rz:.2f}", rpts, 0.009, cage_m, lamp_root, 6)

    # Lights: Red caged lamp (cast crisp cage shadows!) + cool cyan viewport rim flood + subtle bounce
    def add_point(name, loc, power, color, radius):
        ld = bpy.data.lights.new(name, "POINT")
        ld.energy = power
        ld.color = color
        ld.shadow_soft_size = radius
        o = link(bpy.data.objects.new(name, ld))
        o.location = loc
        return o

    def add_area(name, loc, tgt, size, power, color, spread_deg=None, glossy=True):
        ld = bpy.data.lights.new(name, "AREA")
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = size
        ld.energy = power
        ld.color = color
        if spread_deg is not None and hasattr(ld, "spread"):
            ld.spread = math.radians(spread_deg)
        o = link(bpy.data.objects.new(name, ld))
        o.matrix_local = look(loc, tgt)
        o.visible_camera = False
        o.visible_glossy = glossy
        ld.specular_factor = 1.0 if glossy else 0.0
        return o

    rl_p = PARAMS["red_loc"]
    add_point("RedLampLight", (rl_p[0] + 0.14, rl_p[1] - 0.10, rl_p[2] - 0.16), PARAMS["red_power"], PARAMS["red_color"], PARAMS["red_radius"])
    add_area("ViewportCyanKey", (0.0, L - 0.25, 0.05), (0.35, 1.8, -0.35), (1.35, 1.35), PARAMS["cyan_power"], PARAMS["cyan_color"], spread_deg=100.0, glossy=False)
    add_area("RightWallCoolRim", (0.10, 0.55, 0.95), (1.0, 3.0, 0.15), (0.5, 0.5), PARAMS["rim_right_power"], (0.18, 0.80, 1.0), spread_deg=70.0)
    add_area("LeftRibEdgeFill", (-0.65, 0.35, 0.72), (0.0, 2.6, -0.2), (0.6, 1.6), PARAMS["rim_left_power"], (0.32, 0.68, 0.90), glossy=False)
    # Subtle rear fill so dark steel never clips to pure #000000 dead black
    add_area("CabinBackBounce", (0.0, -0.95, 0.35), (0.0, 3.5, -0.3), (1.4, 1.2), 26.0, (0.26, 0.56, 0.78), glossy=False)

    # Camera
    cd = bpy.data.cameras.new("Cam")
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 36.0
    cd.lens = PARAMS["cam_lens"]
    cd.clip_start, cd.clip_end = 0.05, 60.0
    cam = link(bpy.data.objects.new("Cam", cd))
    cam.matrix_local = look(PARAMS["cam_pos"], PARAMS["cam_tgt"], roll=math.radians(PARAMS["cam_roll_deg"]))
    sc.camera = cam

    # Subtle bloom/glare compositor (CPU safe)
    t = bpy.data.node_groups.new("Comp", "CompositorNodeTree")
    sc.compositing_node_group = t
    Nc = NT(t)
    t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = Nc.n("CompositorNodeRLayers")
    rl.scene = sc
    gl = t.nodes.new("CompositorNodeGlare")
    if hasattr(gl, "glare_type"):
        gl.glare_type = "FOG_GLOW"
    if hasattr(gl, "quality"):
        gl.quality = "HIGH"
    if "Type" in gl.inputs:
        gl.inputs["Type"].default_value = "Fog Glow"
    t.links.new(rl.outputs[0], gl.inputs["Image"])
    for k_n, val in (("Threshold", 1.8), ("Strength", 0.22), ("Size", 0.55)):
        if k_n in gl.inputs:
            try:
                gl.inputs[k_n].default_value = val
            except Exception:
                pass
    Nc.n("NodeGroupOutput", _0=gl.outputs["Image"])
    if hasattr(sc.render, "compositor_device"):
        sc.render.compositor_device = "CPU"
    return sc


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    out_png = argv[0] if len(argv) > 0 else "frame_0315.png"
    eng = argv[1] if len(argv) > 1 else "CYCLES"
    spp = int(argv[2]) if len(argv) > 2 else 34
    rx = int(argv[3]) if len(argv) > 3 else 1080
    ry = int(argv[4]) if len(argv) > 4 else 1920
    sc = build_scene(engine=eng, samples=spp, res_x=rx, res_y=ry)
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    sc.render.filepath = os.path.abspath(out_png)
    import time
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED engine={eng} res={rx}x{ry} spp={spp} wall={time.time()-t0:.2f}s -> {out_png}", flush=True)
