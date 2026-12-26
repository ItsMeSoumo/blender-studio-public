"""Builds the 5 isolated sets of sub_implosion_40ms_v2_opus (100% Pure Blender 5.2.6 Cycles).

Preserves OLD sub_implosion_40ms_v2 (image.png) cylindrical carbon-fiber + brushed titanium end-dome
research sub silhouette (NO Alvin yellow fins, NO sail, NO side pod thrusters, NO rear boat-tail).
Integrates Claude Opus 5.6 engineering craft + poc_r8 carbon/gold/dome/starburst polish while beating
all 5 Claude bugs (exposure -0.38..-0.42, caus<=0.32, dark navy HUD pills, recessed cracks + flat
ribbon splinters, domain-warped aerated whitewater crowns, fast CPU bounce budget).

Usage:
  blender -b --factory-startup --python-exit-code 1 -P build_scene.py -- <A|B|C|D|E> <out.blend>
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
from lib import (
    CAUST,
    FOG_K,
    FPS,
    NT,
    area,
    bake_env,
    bake_fc,
    bake_mats,
    bake_matrix,
    bake_node,
    bake_vec,
    bolt_mesh,
    box,
    bubble_fast,
    camera,
    camera_only,
    carbon,
    clamp,
    emission,
    empty,
    ensure_nt,
    finish,
    fit,
    glass,
    hide_outside,
    ico,
    lathe,
    lerp,
    link,
    look,
    make_world,
    mesh_obj,
    new_mat,
    point,
    principled,
    ring_bolts,
    rounded_pill,
    shake,
    ss,
    sun,
    text,
    torus,
    tube,
    tube_geo,
)
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector, noise

RANGES = {"A": [(0, 141), (641, 719)], "B": [(142, 202)], "C": [(203, 291)], "D": [(292, 413)], "E": [(414, 640)]}
YEL = (0.98, 0.44, 0.01)  # rich safety gold under AgX + cyan ocean light (zero lime, zero peach!)
TX0, TX1, RAD = -1.75, 1.75, 1.00
rng = np.random.default_rng(11)
random.seed(5)


def reset(k, exposure=-0.38, trans_b=4, clamp_ind=6.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.name = f"Set_{k}"
    s.render.engine = "CYCLES"
    s.render.fps = FPS
    s.frame_start, s.frame_end = RANGES[k][0]
    r = s.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.5
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.use_persistent_data = True
    if hasattr(r, "compositor_device"):
        r.compositor_device = "CPU"
    s.view_settings.view_transform = "AgX"
    try:
        s.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        s.view_settings.look = "None"
    s.view_settings.exposure = exposure
    c = s.cycles
    c.device = "CPU"
    c.samples = 34
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    try:
        c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception:
        pass
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.042
    c.adaptive_min_samples = 8
    # Fast CPU bounce budget (targets <= 2.0h mean / 2.8h worst 20-way 720f on 4 vCPU!)
    c.max_bounces = 5
    c.diffuse_bounces = 1
    c.glossy_bounces = 2
    c.transmission_bounces = trans_b
    c.transparent_max_bounces = 6
    c.volume_bounces = 0
    c.volume_step_rate = 4.5
    c.volume_max_steps = 12
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.sample_clamp_direct = 16.0
    c.sample_clamp_indirect = clamp_ind
    c.blur_glossy = 0.55
    lib.MATS_T.clear()
    return s


def compositor(s, streak_frames=None, streak_fn=None, fog=0.14, thr=2.4):
    t = bpy.data.node_groups.new("Comp", "CompositorNodeTree")
    s.compositing_node_group = t
    N = NT(t)
    t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = N.n("CompositorNodeRLayers")
    rl.scene = s

    def glare(src, gtype, threshold, strength, size=0.55, streaks=8, fade=0.90, angle=0.22, tint=None):
        nd = t.nodes.new("CompositorNodeGlare")
        if hasattr(nd, "glare_type"):
            nd.glare_type = gtype
        if hasattr(nd, "quality"):
            nd.quality = "HIGH"
        t.links.new(src, nd.inputs["Image"])
        for k_n, val in (
            ("Type", gtype.title().replace("_", " ")),
            ("Threshold", threshold),
            ("Strength", strength),
            ("Size", float(size)),
            ("Streaks", streaks),
            ("Iterations", 4),
            ("Fade", fade),
            ("Angle Offset", angle),
            ("Tint", (*tint, 1.0) if (tint and len(tint) == 3) else tint),
        ):
            if val is not None and k_n in nd.inputs:
                try:
                    if isinstance(val, bpy.types.NodeSocket):
                        t.links.new(val, nd.inputs[k_n])
                    else:
                        nd.inputs[k_n].default_value = val
                except Exception:
                    pass
        return nd.outputs["Image"]

    out = glare(rl.outputs[0], "FOG_GLOW", thr, fog, size=0.55)
    if streak_fn is not None:
        k = N.val(0.0, "Streak")
        out = glare(out, "STREAKS", 5.5, k, streaks=8, fade=0.88, angle=0.22, tint=(1.0, 0.72, 0.28))
        out = glare(out, "FOG_GLOW", 4.0, k, size=0.72, tint=(1.0, 0.78, 0.40))
        bake_node(t, "Streak", streak_frames, streak_fn)
    N.n("NodeGroupOutput", _0=out)
    if hasattr(s.render, "compositor_device"):
        s.render.compositor_device = "CPU"


def cap_ellipse(x0, x1, r0, r1, n=22):
    return [(x0 + (x1 - x0) * math.sin(a), r1 + (r0 - r1) * math.cos(a)) for a in np.linspace(0, math.pi / 2, n)]


def chain(o):
    while o.parent:
        o = o.parent
        yield o


def sub_points(root):
    bpy.context.view_layer.update()
    pts = []
    inv = root.matrix_world.inverted()
    for o in bpy.data.objects:
        if o.type == "MESH" and any(p == root for p in chain(o)):
            src = o.bound_box if len(o.data.vertices) < 60 else [v.co for v in list(o.data.vertices)[::23]]
            for c in src:
                pts.append(tuple(inv @ o.matrix_world @ Vector(c)))
    return np.array(pts)


def orient(nose, up=(0, 0, 1)):
    x = Vector(nose).normalized()
    y = Vector(up).cross(x)
    if y.length < 1e-4:
        y = Vector((0, 1, 0)).cross(x)
    y.normalize()
    z = x.cross(y)
    return Matrix((x, y, z)).transposed().to_4x4()


def materials():
    M = {}
    M["yel"] = principled("SafetyYellow", YEL, rough=0.28, coat=0.55, caus=0.22, wear=0.22, noise_rough=0.05)
    M["ti"] = principled("BrushedTitanium", (0.70, 0.72, 0.74), 0.99, 0.21, caus=0.24, coat=0.68, brushed=(1.0, 9.0, 9.0), noise_rough=0.04)
    M["steel"] = principled("Steel", (0.46, 0.49, 0.52), 0.96, 0.28, caus=0.18, noise_rough=0.06)
    M["dark"] = principled("DarkRubber", (0.032, 0.042, 0.052), 0.05, 0.52, caus=0.14, bump=(32, 0.18))
    M["acryl"] = glass("Acrylic", 1.49, (0.80, 0.96, 1.0), edge=0.45)
    M["cyan_ring"] = emission("SensorCyan", (0.14, 0.88, 0.94), 2.2)
    M["carbon"] = carbon("CarbonHull", rough=0.34, caus=0.20, bands=None, scale=(12.0, 21.5), coat=0.24, yel=YEL, bump_str=0.46)
    M["port_in"] = principled("PortBacking", (0.03, 0.14, 0.20), 0.1, 0.6, emis=((0.10, 0.48, 0.62), 0.45))
    M["copper"] = principled("CopperPipe", (0.64, 0.34, 0.18), 0.94, 0.26, caus=0.12, noise_rough=0.05)
    return M


# ======================================================================
# EXACT OLD v2 (image.png) CYLINDRICAL RESEARCH SUB (NO FINS / NO SAIL!)
# ======================================================================
def build_sub(M, intact=True):
    root = empty("SubRoot")
    F = empty("Front", root)
    B = empty("Back", root)
    mid = empty("Mid", root)
    bt = bolt_mesh("HexBolt", M["ti"], 0.046, 0.046)
    bs = bolt_mesh("HexBoltS", M["steel"], 0.030, 0.028)

    hull_obj = None
    if intact:
        n = 144
        xs = np.linspace(TX0, TX1, 44)
        V, UV, Fc = [], [], []
        for i, x in enumerate(xs):
            for j in range(n + 1):
                t = 2 * math.pi * j / n
                V.append((x, math.cos(t), math.sin(t)))
                UV.append((i / 43, j / n))
        for i in range(43):
            for j in range(n):
                Fc.append((i * (n + 1) + j, i * (n + 1) + j + 1, (i + 1) * (n + 1) + j + 1, (i + 1) * (n + 1) + j))
        hull_obj = mesh_obj("CarbonTube", V, Fc, M["carbon"], mid, uv=UV)
        # Thin mid-hull center weld/sensor ring matching image.png f=0015-0045
        lathe("MidRing", [(-0.042, 1.002), (-0.036, 1.022), (0.036, 1.022), (0.042, 1.002)], M["steel"], mid, 128)
        lathe("MidSensor", [(-0.014, 1.023), (0.014, 1.023), (0.014, 1.018), (-0.014, 1.018)], M["cyan_ring"], mid, 128)

    # Stepped bolted titanium collars + rich safety-gold seal rings (BOTH ends match image.png!)
    for P, x, s in ((F, TX1, 1), (B, TX0, -1)):
        # Safety-gold seal band flush against rigid titanium collar (zero poke-through during crush!)
        lathe("YellowBand", [(x + s * a, r) for a, r in ((-0.068, 1.001), (-0.058, 1.028), (0.018, 1.028), (0.026, 1.001))], M["yel"], P, 128)
        # Dark O-ring seal groove
        lathe("SealGroove", [(x + s * 0.026, 0.96), (x + s * 0.026, 1.022), (x + s * 0.062, 1.022), (x + s * 0.062, 0.96)], M["dark"], P, 96)
        # Stepped machined titanium flange collar
        pr = [(0.055, 1.00), (0.065, 1.045), (0.09, 1.088), (0.23, 1.088), (0.25, 1.055), (0.28, 1.055), (0.30, 1.078), (0.41, 1.078), (0.43, 1.025)]
        lathe("Collar", [(x + s * a, r) for a, r in pr], M["ti"], P, 128)
        ring_bolts(bt, P, x + s * 0.16, 1.088, 24)
        ring_bolts(bs, P, x + s * 0.355, 1.078, 32, phase=0.5)
        lathe("EndPlate", [(x + s * 0.03, 0.98), (x + s * 0.04, 0.02)], M["steel"], P, 64)

    # Front brushed titanium hemisphere + recessed bow acrylic viewport (NO yellow nose!)
    xf = TX1 + 0.42
    pr_f = [(xf + 0.78 * math.sin(a), 1.02 * math.cos(a)) for a in np.linspace(0, 1.06, 28)]
    lathe("FrontDome", pr_f, M["ti"], F, 128)
    xe, re = pr_f[-1]
    lathe("PortRing", [(xe - 0.05, re + 0.08), (xe + 0.04, re + 0.09), (xe + 0.08, re + 0.04), (xe + 0.09, re - 0.04), (xe + 0.02, re - 0.06)], M["dark"], F, 96)
    ring_bolts(bs, F, xe + 0.072, re + 0.025, 18, radial=False)
    lathe("PortAcrylic", cap_ellipse(xe + 0.04, xe + 0.28, re - 0.03, 0.001, 20), M["acryl"], F, 72)
    lathe("PortInner", [(xe - 0.04, re - 0.04), (xe - 0.22, 0.24), (xe - 0.25, 0.001)], M["port_in"], F, 48)

    # Aft brushed titanium hemisphere + small machined hatch/lifting lug cap (exact cylindrical v2!)
    xb = TX0 - 0.42
    pr_b = [(xb - 0.78 * math.sin(a), 1.02 * math.cos(a)) for a in np.linspace(0, math.pi / 2 - 0.005, 30)]
    lathe("BackDome", pr_b, M["ti"], B, 128)
    torus("AftHatchRing", 0.34, 0.028, M["dark"], B, xb - 0.75, n=64, m=12)
    ring_bolts(bs, B, xb - 0.76, 0.34, 12, radial=False, face=-1)
    lathe("AftCap", [(xb - 0.73, 0.31), (xb - 0.80, 0.29), (xb - 0.81, 0.001)], M["steel"], B, 48)
    return dict(root=root, F=F, B=B, mid=mid, hull=hull_obj)


# ======================================================================
# SHARED FX: SHARDS, INWARD CHEVRONS, 120f BUBBLE CURTAIN
# ======================================================================
def shard_mesh(mat, seed=1):
    r = random.Random(seed)
    n = 11
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        q = 0.55 + 0.6 * r.random()
        pts.append((q * 1.5 * math.cos(t), q * 0.62 * math.sin(t)))
    V, F = [], []
    th = 0.042
    for z in (th, -th):
        for x, y in pts:
            V.append((x, y, z + 0.32 * y * y - 0.12 * x * x))
        for x, y in pts:
            V.append((x * 0.5, y * 0.5, z + 0.08 * y * y - 0.03 * x * x))
        V.append((0, 0, z))
    m = 2 * n + 1
    for s, o in ((0, 0), (1, m)):
        for i in range(n):
            j = (i + 1) % n
            q = [(o + i, o + j, o + n + j, o + n + i), (o + n + i, o + n + j, o + 2 * n)]
            F += q if not s else [a[::-1] for a in q]
    for i in range(n):
        j = (i + 1) % n
        F.append((i, m + i, m + j, j))
    me = bpy.data.meshes.new(f"Shard{seed}")
    me.from_pydata(V, [], F)
    me.update()
    uv = me.uv_layers.new()
    for l in me.loops:
        v = V[l.vertex_index]
        uv.data[l.index].uv = (v[0] * 0.16, v[1] * 0.16)
    me.materials.append(mat)
    return me


def build_pressure_chevrons(sub_root, fr, active_fn, mat_cm, xs=(-1.25, -0.05, 1.15), n_around=8):
    V = [(-0.18, 0.0, 0.15), (0.0, 0.0, 0.0), (0.18, 0.0, 0.15), (0.18, 0.0, 0.24), (0.0, 0.0, 0.09), (-0.18, 0.0, 0.24)]
    V = V + [(x, 0.045, z) for x, _, z in V]
    F = [
        (0, 1, 4, 5), (1, 2, 3, 4), (11, 10, 7, 6), (10, 9, 8, 7),
        (0, 6, 7, 1), (1, 7, 8, 2), (2, 8, 9, 3), (3, 9, 10, 4), (4, 10, 11, 5), (5, 11, 6, 0),
    ]
    out = []
    for ix, x in enumerate(xs):
        for j in range(n_around):
            for tier in (0, 1):
                g = empty("ChevA", sub_root)
                g.rotation_euler = (2 * math.pi * (j + 0.5 * ix) / n_around, 0, 0)
                o = mesh_obj("Chev", V, F, mat_cm, g, smooth=False)
                camera_only(o)
                ph = lambda f, ix=ix, tier=tier: ((f - 78) * 0.036 + ix * 0.15 + tier * 0.5) % 1
                bake_fc(o, "location", 0, fr, [x] * len(fr))
                bake_fc(o, "location", 2, fr, [1.72 - 0.58 * (ph(f) ** 1.45) for f in fr])
                sv = [
                    active_fn(f, ix) * ss(0, 0.18, ph(f)) * (1.0 - ss(0.84, 1.0, ph(f))) * 0.92 + 0.0001
                    for f in fr
                ]
                for c in range(3):
                    bake_fc(o, "scale", c, fr, sv)
                out.append(o)
    return out


def curtain(cam, lens, frames, mats):
    """120-frame silky smooth GN bubble curtain (subdiv>=2/3 — ZERO hex artifacts!) hiding Set E->A reset."""
    r = np.random.default_rng(77)
    bub, foam, carb = mats
    k = 18.0 / lens
    fr = [f for f in frames if 597 <= f <= 720] or [599]
    T = lambda f: (f - 640) / FPS

    def layer(name, n, z0, z1, size, spd, lo, hi, me, spin=False, pk=0.33, xs=1.15, conc=2.6):
        z = z0 + (z1 - z0) * r.random(n) ** 0.8
        h = z * k
        rad = size[0] * z ** 0.6 * (size[1] / size[0]) ** (r.random(n) ** 2.2)
        v = spd * (1.0 + 0.5 * r.random(n)) * h * 2.0
        half = (h * 1.12 + rad) / v * FPS
        a, b = lo + half, hi - half
        c = np.clip(r.beta(1 + conc * pk * 2, 1 + conc * (1 - pk) * 2, n), 0, 1)
        tc = a + (b - a) * c
        x = (2 * r.random(n) - 1) * h * 9 / 16 * xs
        V = np.c_[(r.random(n) - 0.5) * 0.45 * h, v, 0 * v]
        P = np.c_[x, 0 * x, -z] - V * ((tc - 640) / FPS)[:, None]
        o = lib.emitter(name, P, V, rad, me, fr, T, wobble=0.004, parent=cam, spin=spin)
        hide_outside(o, 599, 716)
        return o

    layer("CurtFar", 1400, 2.2, 6.2, (0.007, 0.032), 0.55, 599, 716, bub, conc=2.2)
    layer("CurtMid", 420, 1.0, 2.4, (0.008, 0.038), 0.72, 600, 716, bub, conc=2.6)
    layer("CurtNear", 55, 0.58, 1.1, (0.009, 0.026), 0.95, 603, 712, bub, conc=2.4)
    layer("CurtFoam", 4800, 1.1, 5.2, (0.004, 0.015), 0.62, 599, 716, foam, conc=3.0)
    m, N = new_mat("CurtainHaze")
    a = N.val(0.0, "A")
    tc = N.n("ShaderNodeTexCoord").outputs["Object"]
    t = N.val(0.0, "Th")
    p = N.v("SUBTRACT", tc, N.n("ShaderNodeCombineXYZ", Y=N.m("MULTIPLY", t, 6.5)).outputs[0])
    n1 = N.n("ShaderNodeTexNoise", Vector=N.v("MULTIPLY", p, (1.0, 0.65, 1.0)), Scale=1.05, Detail=5.5, Roughness=0.64).outputs[0]
    col = N.ramp(n1, [(0.28, (0.06, 0.34, 0.48)), (0.48, (0.34, 0.72, 0.86)), (0.68, (0.86, 0.96, 1.0))])
    al = N.m("ADD", N.m("MULTIPLY", a, 2.0), N.m("SUBTRACT", N.m("MULTIPLY", n1, 1.5), 1.32), clampit=True)
    al = N.m("MULTIPLY", al, N.smooth(a, 0.0, 0.06))
    finish(m, N, N.n("ShaderNodeMixShader", _0=al, _1=N.n("ShaderNodeBsdfTransparent"), _2=N.n("ShaderNodeEmission", _0=col)), fog=False)
    z = 6.6
    h = z * k * 1.15
    pl = mesh_obj("Haze", [(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)], [(0, 1, 2, 3)], m, cam)
    pl.location = (0, 0, -z)
    hide_outside(pl, 606, 706)
    pl.visible_shadow = pl.visible_diffuse = False
    bake_node(ensure_nt(m), "A", fr, lambda f: ss(604, 632, f) * (1.0 - ss(650, 698, f)))
    bake_node(ensure_nt(m), "Th", fr, lambda f: (f - 640) / FPS)


# ======================================================================
# SET A : Plunge + 3,800 m HUD (000-075), orbit intro (076-141), loop (641-719)
# ======================================================================
def set_A():
    s = reset("A", exposure=-0.38, trans_b=4)
    M = materials()
    lens = 40
    cam = camera(s, lens)
    sub = build_sub(M, intact=True)
    fr = list(range(-2, 144)) + list(range(639, 722))
    S = lambda f: f if f < 400 else min(f - 719, 0) if f <= 719 else f - 720
    P = sub_points(sub["root"])

    def nose(q):
        k = ss(76, 122, q)
        a = math.radians(lerp(56, 26, k))
        az = lerp(0.28, 0.36, k)
        return Vector((math.cos(a), -az, -math.sin(a)))

    def pose(q):
        return orient(nose(q)) @ Matrix.Rotation(math.radians(-22 + 5 * math.sin(q * 0.055) + 8 * ss(76, 130, q)), 4, "X")

    cache = {}

    def cammat(q):
        if q in cache:
            return cache[q]
        k = ss(74, 128, q)
        az = lerp(-0.18, 0.42, k) + 0.04 * math.sin(q * 0.04)
        el = lerp(0.05, 0.22, k)
        d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        w = np.array(pose(q))
        Q = (w @ np.c_[P, np.ones(len(P))].T).T[:, :3]
        push = 0.020 * math.sin(q * 0.06)
        r0 = (0.08, 0.13 + push, 0.80, 0.64 - push)  # clean clearance from right ruler u=0.915 & 3,800m pill!
        r1 = (0.10, 0.24, 0.90, 0.72)
        rect = [lerp(a, b, ss(72, 100, q)) for a, b in zip(r0, r1)]
        M4 = fit(d, lens, Q, rect, roll=0.022 * math.sin(q * 0.065))
        M4 = Matrix.Translation(M4.to_3x3() @ shake(q, 0.022, 3.0)) @ M4
        cache[q] = M4
        return cache[q]

    bake_matrix(cam, fr, lambda f: cammat(S(f)))
    bake_matrix(sub["root"], fr, lambda f: pose(S(f)))
    tf = lambda f: S(f) / FPS
    make_world(s, strength=0.92)
    bake_env(s, fr, lambda f: cammat(S(f)), tfn=lambda f: tf(f) * 1.5)
    bake_mats(fr, lambda f: tf(f) * 1.3)
    sun(CAUST["dir"], 4.4, (1.0, 0.98, 0.94))
    sun((0.8, -0.35, 0.15), 1.4, (0.48, 0.88, 1.0), 0.35, "Rim")
    sun((-0.15, -1.0, -0.3), 1.1, (0.55, 0.90, 1.0), 0.8, "Fill")

    bub = bubble_fast("Bubble", (0.86, 0.97, 1.0), edge=0.72, alpha=0.60)
    foamm = principled("MicroFoam", (0.82, 0.96, 1.0), 0.0, 0.32, emis=((0.45, 0.88, 1.0), 0.42))
    ib3, ib2, iff = ico("Ico3", 3, bub), ico("Ico2", 2, bub), ico("Foam2", 2, foamm)
    tn = pose(0).to_3x3() @ Vector((-1, 0, 0))
    box_ = lambda a: ((-a[0], -a[1], -a[2]), a)

    def field(nm, n, bx, rad, sp, me):
        Pn = (2 * rng.random((n, 3)) - 1) * np.array(bx)
        v = np.array(tn) * sp * (0.8 + 0.4 * rng.random(n))[:, None]
        lib.emitter(nm, Pn, v, rad[0] * (rad[1] / rad[0]) ** (rng.random(n) ** 2.4), me, fr, tf, 0.03, box_(bx))

    field("FieldFar", 1000, (11, 11, 12), (0.014, 0.042), 4.2, ib2)
    field("FieldFoam", 3200, (8, 9, 10), (0.005, 0.015), 5.6, iff)
    field("FieldNear", 180, (5, 7, 6.5), (0.009, 0.028), 5.8, ib3)
    for i, x in enumerate((TX1 + 0.2, TX0 - 0.2)):
        t = rng.random(420) * 6.28
        o = np.c_[x + 0 * t, 1.09 * np.cos(t), 1.09 * np.sin(t)]
        v = np.c_[-3.2 * (0.7 + 0.6 * rng.random(420)), 0.28 * np.cos(t), 0.28 * np.sin(t)]
        lib.emitter(f"Wake{i}", o, v, 0.008 * 4.5 ** (rng.random(420) ** 2), ib2, fr, tf, 0.02, parent=sub["root"], grow=(rng.random(420) * 1.4, 1.4, True))

    # Crisp dark-backed HUD pills (camera space, zero clip!)
    hh = 36.0 / lens
    hp = lambda u, v, z=0.0: ((u - 0.5) * hh * 9.0 / 16.0, (0.5 - v) * hh, -1.0 + z)
    wh = emission("HudWhite", (0.94, 0.99, 1.0), 3.0)
    cy = emission("HudCyan", (0.10, 0.85, 1.0), 2.3)
    am = emission("HudAmber", YEL, 2.4)
    nv, Nn = new_mat("HudNavyPill")
    finish(nv, Nn, Nn.n("ShaderNodeMixShader", _0=0.90, _1=Nn.n("ShaderNodeBsdfTransparent"), _2=Nn.n("ShaderNodeEmission", _0=(0.004, 0.028, 0.058), _1=1.0)), fog=False)

    # 3,800 m DIVE DEPTH pill (bottom-center above captions v=0.831!)
    dp = empty("DepthPill", cam)
    d_loc = hp(0.50, 0.725)
    d_items = rounded_pill("DPill", 0.305, 0.098, 0.018, nv, am, dp, d_loc)
    d_items += text("3,800 m", 0.044, wh, dp, (d_loc[0], d_loc[1] + 0.015, d_loc[2]), "CENTER")
    d_items += text("DIVE DEPTH", 0.021, cy, dp, (d_loc[0], d_loc[1] - 0.022, d_loc[2]), "CENTER")
    for o in d_items:
        bake_fc(o, "hide_render", None, [-5, 76, 686], [0, 1, 0], "CONSTANT")

    # Right scrolling depth tick rail (u=0.915, v=0.30..0.58 — clears dome cleanly on f=0036 & f=0710!)
    a_r, b_r = hp(0.915, 0.30), hp(0.915, 0.58)
    bar = box("RailBar", (0.0036, a_r[1] - b_r[1], 0.002), (a_r[0], (a_r[1] + b_r[1]) / 2, -1), wh, dp, 0)
    camera_only(bar)
    bake_fc(bar, "hide_render", None, [-5, 76, 686], [0, 1, 0], "CONSTANT")
    for i in range(13):
        w_t = 0.024 if i % 4 == 0 else 0.013
        o = box("Tick", (w_t, 0.0028, 0.002), (0, 0, 0), wh, dp, 0)
        camera_only(o)
        yy = [(i / 13.0 + S(f) * 0.020) % 1.0 for f in fr]
        for c, vals in ((0, [a_r[0] - w_t / 2 - 0.002] * len(fr)), (1, [b_r[1] + (a_r[1] - b_r[1]) * y for y in yy]), (2, [-1.0] * len(fr))):
            bake_fc(o, "location", c, fr, vals)
        bake_fc(o, "hide_render", None, [-5, 76, 686], [0, 1, 0], "CONSTANT")

    # Pressure header + chevrons (f=80..141)
    pr_g = empty("PSIPill", cam)
    p_loc = hp(0.50, 0.125)
    p_items = rounded_pill("PPill", 0.42, 0.095, 0.018, nv, cy, pr_g, p_loc)
    p_items += text("380 ATM · 5,500 PSI", 0.036, wh, pr_g, (p_loc[0], p_loc[1] + 0.014, p_loc[2]), "CENTER")
    p_items += text("HYDROSTATIC LOAD", 0.018, am, pr_g, (p_loc[0], p_loc[1] - 0.021, p_loc[2]), "CENTER")
    for o in p_items:
        hide_outside(o, 80, 141)
    chevs = build_pressure_chevrons(sub["root"], fr, lambda f, ix: ss(78 + 2 * ix, 86 + 2 * ix, f) * (1.0 if f < 400 else 0.0), cy)
    for o in chevs:
        hide_outside(o, 78, 141)

    curtain(cam, lens, [f for f in fr if f > 600], (ib2, iff, carbon("ShardCarbon", 0.48, 0.25, scale=(8, 8), coat=0.12)))
    compositor(s)
    return s


# ======================================================================
# SET B : 380 ATM · 5,500 PSI Squeeze + Inward Chevrons (142-202)
# Keeps exact OLD v2 cylindrical sub language, fixes ALL top/right clipping!
# ======================================================================
def set_B():
    s = reset("B", exposure=-0.38, trans_b=4)
    M = materials()
    lens = 38
    cam = camera(s, lens)
    sub = build_sub(M, intact=True)
    fr = list(range(140, 205))
    P = sub_points(sub["root"])

    # Subtle elastic inward compression shudder on the carbon cylinder!
    if sub["hull"] is not None:
        me = sub["hull"].data
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        ax = np.clip(1.0 - (co[:, 0] / 1.72) ** 2, 0.0, 1.0)
        c2 = co.copy()
        c2[:, 1] *= 1.0 - 0.055 * ax
        c2[:, 2] *= 1.0 - 0.055 * ax
        sub["hull"].shape_key_add(name="Basis")
        kb = sub["hull"].shape_key_add(name="Squeeze")
        kb.data.foreach_set("co", c2.ravel())
        bake_fc(me.shape_keys, 'key_blocks["Squeeze"].value', None, fr, [0.35 + 0.65 * ss(142, 198, f) + 0.08 * math.sin(f * 1.4) for f in fr])

    def pose(f):
        k = ss(142, 202, f)
        return orient(Vector((0.96, -0.18, -math.radians(lerp(14, 18, k))))) @ Matrix.Rotation(math.radians(-16 + 10 * k), 4, "X")

    def cm(f):
        k = ss(142, 202, f)
        az = lerp(0.16, -0.12, k)
        el = lerp(0.10, 0.16, k)
        d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        w = np.array(pose(f))
        Q = (w @ np.c_[P, np.ones(len(P))].T).T[:, :3]
        # Generous margins: text pill at v=0.07..0.165, captions at v=0.831!
        M4 = fit(d, lens, Q, (0.08, 0.25, 0.92, 0.72), roll=lerp(0.02, -0.02, k))
        return Matrix.Translation(M4.to_3x3() @ shake(f, 0.020 + 0.018 * k, 5.0, 1.3)) @ M4

    bake_matrix(cam, fr, cm)
    bake_matrix(sub["root"], fr, pose)
    make_world(s, strength=0.92)
    bake_env(s, fr, cm, tfn=lambda f: f / FPS * 1.6)
    bake_mats(fr, lambda f: f / FPS * 1.3)
    sun(CAUST["dir"], 4.4, (1.0, 0.98, 0.94))
    sun((0.8, -0.35, 0.15), 1.5, (0.45, 0.88, 1.0), 0.35, "Rim")
    sun((-0.15, -1.0, -0.25), 1.1, (0.55, 0.90, 1.0), 0.8, "Fill")

    bub = bubble_fast("Bubble", (0.86, 0.97, 1.0), edge=0.72, alpha=0.60)
    foamm = principled("MicroFoam", (0.82, 0.96, 1.0), 0.0, 0.32, emis=((0.45, 0.88, 1.0), 0.42))
    ib2, iff = ico("Ico2", 2, bub), ico("Foam2", 2, foamm)
    bx = (7.5, 6.5, 8.5)
    Pn = (2 * rng.random((1000, 3)) - 1) * np.array(bx)
    lib.emitter("SeaBub", Pn, np.c_[0 * Pn[:, 0], 0 * Pn[:, 0], 2.4 * (0.7 + 0.6 * rng.random(1000))], 0.010 * 3.2 ** (rng.random(1000) ** 2.3), ib2, fr, lambda f: f / FPS, 0.03, (tuple(-a for a in bx), bx))
    Pf = (2 * rng.random((2400, 3)) - 1) * np.array(bx)
    lib.emitter("SeaFoam", Pf, np.c_[0 * Pf[:, 0], 0 * Pf[:, 0], 2.8 * (0.7 + 0.6 * rng.random(2400))], 0.004 * 2.5 ** (rng.random(2400) ** 2.2), iff, fr, lambda f: f / FPS, 0.02, (tuple(-a for a in bx), bx))

    hh = 36.0 / lens
    hp = lambda u, v, z=0.0: ((u - 0.5) * hh * 9.0 / 16.0, (0.5 - v) * hh, -1.0 + z)
    wh = emission("HudWhite", (0.94, 0.99, 1.0), 3.0)
    cy = emission("HudCyan", (0.08, 0.88, 1.0), 2.5)
    am = emission("HudAmber", YEL, 2.4)
    nv, Nn = new_mat("HudNavyPill")
    finish(nv, Nn, Nn.n("ShaderNodeMixShader", _0=0.91, _1=Nn.n("ShaderNodeBsdfTransparent"), _2=Nn.n("ShaderNodeEmission", _0=(0.004, 0.028, 0.058), _1=1.0)), fog=False)

    pr_g = empty("PSIPill", cam)
    p_loc = hp(0.50, 0.125)
    rounded_pill("PPill", 0.46, 0.112, 0.020, nv, cy, pr_g, p_loc)
    text("380 ATM · 5,500 PSI", 0.039, wh, pr_g, (p_loc[0], p_loc[1] + 0.017, p_loc[2]), "CENTER")
    text("HYDROSTATIC LOAD", 0.020, am, pr_g, (p_loc[0], p_loc[1] - 0.024, p_loc[2]), "CENTER")

    # Pulsing 3-ring inward pressure chevrons wrapping the ENTIRE cylindrical hull!
    build_pressure_chevrons(sub["root"], fr, lambda f, ix: 0.95 + 0.10 * math.sin(f * 0.45 + ix), cy, xs=(-1.28, 0.0, 1.28), n_around=8)
    # 2 subtle glowing depth-pressure rings contracting radially around mid-hull
    for ri, rx in enumerate((-0.78, 0.78)):
        tr = torus(f"PRing_{ri}", 1.48, 0.014, cy, sub["root"], x=rx, n=72, m=10)
        camera_only(tr)
        ph = lambda f, ri=ri: ((f - 140) * 0.042 + ri * 0.5) % 1
        for c in (1, 2):
            bake_fc(tr, "scale", c, fr, [1.18 - 0.42 * ph(f) for f in fr])

    compositor(s)
    return s


# ======================================================================
# SET C : Macro Bolted Titanium Flange, Recessed Hairline Crack, Flat
#         Ribbon Splinters, Shearing Bolt & Water Needles (203-291)
# ======================================================================
def ribbon_splinter_geo(P, width, thick, taper=None, off=0):
    """Flat jagged carbon ribbon splinter (beats Claude's round wire-like FibreTow!)."""
    V, F = [], []
    up = Vector((0.31, 0.52, 0.79))
    m = len(P)
    for i, p in enumerate(P):
        t = P[min(i + 1, m - 1)] - P[max(i - 1, 0)]
        t = t.normalized() if t.length > 1e-9 else Vector((1, 0, 0))
        a = t.cross(up)
        if a.length < 1e-4:
            a = t.cross(Vector((0, 1, 0)))
        a.normalize()
        b = t.cross(a)
        sc = taper(i / max(1, m - 1)) if taper else 1.0
        w = width * sc * 0.5
        th = thick * 0.5
        V.extend([p - a * w - b * th, p + a * w - b * th, p + a * w + b * th, p - a * w + b * th])
    for i in range(m - 1):
        for k in range(4):
            k1 = (k + 1) % 4
            F.append((off + 4 * i + k, off + 4 * i + k1, off + 4 * (i + 1) + k1, off + 4 * (i + 1) + k))
    return V, F


def set_C():
    s = reset("C", exposure=-0.38, trans_b=2)
    M = materials()
    lens = 85
    cam = camera(s, lens)
    fr = list(range(201, 294))
    FOG_K.update(k=0.022, start=9.0)
    CAUST.update(dir=Vector((-0.62, -0.70, 0.35)).normalized(), scale=1.5)
    R = 3.0
    ti = principled("FlangeTi", (0.72, 0.74, 0.76), 0.99, 0.21, coat=0.62, brushed=(1.2, 1.2, 26), noise_rough=0.04, caus=0.22)
    lathe(
        "Flange",
        [(-0.004, 2.8), (-0.006, 3.022), (-0.018, 3.03), (-0.34, 3.03), (-0.352, 3.018), (-0.372, 3.018), (-0.384, 3.03), (-0.97, 3.03), (-0.985, 3.045), (-1.0, 3.15), (-1.02, 3.165), (-3.2, 3.165)],
        ti, None, 220, "Z", angle=0.4,
    )
    # Thin rich safety-gold seal ring hugging titanium seam (cracks cut cleanly across it!)
    lathe("SealBandGold", [(0.02, 3.002), (0.03, 3.026), (0.20, 3.026), (0.21, 3.002)], M["yel"], None, 220, "Z", angle=0.4)
    n = 280
    zs = np.linspace(0.004, 4.2, 60)
    V, UV, F = [], [], []
    for i, z in enumerate(zs):
        for j in range(n + 1):
            t = 2 * math.pi * j / n
            V.append((R * math.cos(t), R * math.sin(t), z))
            UV.append((z / 4.2, j / n))
    for i in range(59):
        for j in range(n):
            F.append((i * (n + 1) + j, i * (n + 1) + j + 1, (i + 1) * (n + 1) + j + 1, (i + 1) * (n + 1) + j))
    mesh_obj("CarbonMacro", V, F, carbon("CarbonM", 0.40, 0.16, bands=None, scale=(16.0, 72.0), coat=0.22, yel=YEL, bump_str=0.34, dark_mul=0.72), uv=UV)

    flr = lambda z: 3.165 if z <= -0.98 else (3.030 if z < 0.0 else (3.026 if z <= 0.21 else R))
    surf = lambda a, z, off=0.0: Vector(((flr(z) + off) * math.sin(a / R), -(flr(z) + off) * math.cos(a / R), z))

    big = bolt_mesh("FBolt", ti, 0.125, 0.13)
    bolts = []
    for i in range(-14, 15):
        a = i * 0.46 + 0.13
        o = link(bpy.data.objects.new("FlangeBolt", big))
        o.rotation_mode = "QUATERNION"
        p = surf(a, -0.67)
        o.location = p
        o.rotation_quaternion = Vector((p.x, p.y, 0)).normalized().to_track_quat("Z", "Y") @ Quaternion((0, 0, 1), rng.random())
        bolts.append((i, o))
    rm = lathe("Rivet", [(0, 0.036), (0.012, 0.034), (0.024, 0.022), (0.029, 0.001)], M["steel"], None, 32, "Z")
    rme = rm.data
    bpy.data.objects.remove(rm)
    for i in range(-38, 39):
        p = surf(i * 0.16, -0.18, -0.001)
        o = link(bpy.data.objects.new("Riv", rme))
        o.location = p
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = Vector((p.x, p.y, 0)).normalized().to_track_quat("X", "Z")

    # Recessed dark fracture groove + razor-thin crimson/white-hot core (beats Claude bug #3!)
    rr_c = random.Random(12)
    segs = []
    O = np.array((0.02, 0.02))

    def branch(p, ang, L, d0, w, depth):
        pts, ds, a = [p.copy()], [d0], ang
        nn = max(4, int(L / 0.055))
        for i in range(nn):
            a += rr_c.gauss(0, 0.14) + (ang - a) * 0.35
            st = L / nn * rr_c.uniform(0.75, 1.25)
            p = p + st * np.array((math.cos(a), math.sin(a)))
            pts.append(p.copy())
            ds.append(ds[-1] + st)
            if depth < 2 and rr_c.random() < (0.14 if depth else 0.18):
                branch(p.copy(), a + rr_c.choice((-1, 1)) * rr_c.uniform(0.45, 0.85), L * (1 - i / nn) * rr_c.uniform(0.38, 0.62), ds[-1], w * 0.56, depth + 1)
        segs.append((pts, ds, w))
        return pts, ds

    mains = [branch(O.copy(), 2 * math.pi * (i + rr_c.uniform(-0.18, 0.18)) / 5 + 0.28, rr_c.uniform(1.05, 1.65) * (1.2 if abs(math.cos(2 * math.pi * i / 5)) > 0.7 else 0.9), 0.0, 0.0085, 0) for i in range(5)]
    for q in (0.28, 0.58):
        for i in range(5):
            if rr_c.random() < 0.55:
                (p0, d0), (p1, d1) = mains[i], mains[(i + 1) % 5]
                k0 = min(range(len(d0)), key=lambda k: abs(d0[k] - q * rr_c.uniform(0.88, 1.12)))
                k1 = min(range(len(d1)), key=lambda k: abs(d1[k] - q))
                A, B = p0[k0], p1[k1]
                pts = [A * (1 - j / 6) + B * (j / 6) for j in range(7)]
                segs.append((pts, [q + 0.05 + j / 6 * 0.18 for j in range(7)], 0.0045))

    def ribbon(name, wmul, off, mat, depth_v=0.0):
        V, F, D = [], [], []
        for pts, ds, w in segs:
            b = len(V)
            L = len(pts)
            for i, p in enumerate(pts):
                t = pts[min(i + 1, L - 1)] - pts[max(i - 1, 0)]
                t = t / (np.linalg.norm(t) + 1e-9)
                nn_v = np.array((-t[1], t[0]))
                ww = w * wmul * (1.0 - 0.82 * i / max(1, L - 1)) * (0.78 + 0.44 * rr_c.random())
                for sg in (-1, 0, 1):
                    q = p + nn_v * ww * sg
                    V.append(surf(q[0], q[1], off + (depth_v if sg == 0 else 0.0)))
                    D.append(ds[i])
            for i in range(L - 1):
                for k in (0, 1):
                    F.append((b + 3 * i + k, b + 3 * i + k + 1, b + 3 * i + 4 + k, b + 3 * i + 3 + k))
        o = mesh_obj(name, V, F, mat)
        at = o.data.attributes.new("dist", "FLOAT", "POINT")
        at.data.foreach_set("value", np.array(D, np.float32))
        o.visible_shadow = False
        return o

    grow = lambda f: 1.05 * ss(206, 224, f) + 0.55 * ss(224, 236, f) + 0.65 * ss(238, 252, f)

    def crackmat(name, build):
        m, N = new_mat(name)
        g = N.val(0.0, "G")
        at = N.n("ShaderNodeAttribute", {"attribute_name": "dist"}).outputs["Fac"]
        sh = build(N, N.m("SUBTRACT", g, at))
        finish(m, N, N.n("ShaderNodeMixShader", _0=N.m("GREATER_THAN", g, at), _1=N.n("ShaderNodeBsdfTransparent"), _2=sh))
        bake_node(ensure_nt(m), "G", fr, grow)
        return m

    ribbon("CrackGroove", 3.6, 0.0018, crackmat("Groove", lambda N, d: N.n("ShaderNodeBsdfPrincipled", Base_Color=(0.005, 0.004, 0.006), Roughness=0.92)), depth_v=-0.0025)
    ribbon("CrackCore", 0.30, 0.0034, crackmat("CrackRed", lambda N, d: N.n("ShaderNodeEmission", _0=(1.0, 0.085, 0.012), _1=N.m("MULTIPLY_ADD", N.m("SUBTRACT", 1.0, N.smooth(d, 0.0, 0.18)), 5.8, 1.2))), depth_v=0.001)

    # Flat jagged carbon ribbon splinters (shorter matte laminate shards, NOT black kelp!)
    fm = principled("FlatSplinter", (0.028, 0.032, 0.038), 0.10, 0.56, bump=(36, 0.32), caus=0.10)
    for i in range(36):
        a = -1.05 + 2.1 * i / 35 + rng.normal(0, 0.015)
        ts = 228 + abs(a) * 12 + rng.random() * 6
        wd = 0.022 + 0.016 * rng.random()
        lean = rng.normal(0, 0.05)
        for sg in (-1, 1):
            L = 0.30 * sg if sg < 0 else 0.44
            P0 = [surf(a + lean * t * sg, L * t, 0.008 + 0.018 * (1 - t)) for t in np.linspace(0, 1, 13)]
            cu = rng.normal(0, 0.18)
            cz = rng.uniform(0.45, 0.95)
            P1 = [surf(a + lean * t * sg + cu * (1 - t) ** 2, L * t + sg * 0.14 * (1 - t) ** 2 * cz, 0.010 + 0.34 * (1 - t) ** 1.65 * cz) for t in np.linspace(0, 1, 13)]
            V, F = ribbon_splinter_geo(P0, wd, 0.0045, lambda t: 0.18 + 0.82 * min(1, t * 4))
            V1, _ = ribbon_splinter_geo(P1, wd, 0.0045, lambda t: 0.18 + 0.82 * min(1, t * 4))
            o = mesh_obj("Splinter", V, F, fm)
            o.shape_key_add(name="Basis")
            k = o.shape_key_add(name="Snap")
            k.data.foreach_set("co", np.array([tuple(v) for v in V1], np.float32).ravel())
            k.slider_max = 1.5
            tw = rng.uniform(0.82, 1.15)
            bake_fc(o.data.shape_keys, 'key_blocks["Snap"].value', None, fr, [0.0 if f < ts else tw * (1.0 - math.exp(-(f - ts) / 1.8) * math.cos((f - ts) * 1.1)) for f in fr])

    # Hero bolt shears straight toward camera starting f=246 (mid-flight at f=252!)
    FB = 246

    def cm(f):
        k = ss(203, 291, f)
        hit = math.exp(-max(f - FB, 0) / 8.0) * (f >= FB)
        az = lerp(-0.50, -0.18, k)
        D = lerp(8.3, 6.9, ss(203, 250, f)) - 0.8 * ss(262, 291, f)
        el = lerp(0.05, 0.18, k)
        tg = Vector((lerp(0.24, 0.10, k), -3.0, lerp(0.18, 0.08, k))) + shake(f, 0.08 * hit + 0.014, 4.0, 1.4)
        return look(tg + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * D, tg, roll=lerp(0.46, 0.30, k))

    hero = min(bolts, key=lambda b: abs(b[0]))[1]
    p0 = hero.location.copy()
    q0 = hero.rotation_quaternion.copy()
    target = cm(272) @ Vector((0.18, -0.20, 0.4))
    axis = Vector((0.7, 0.45, 0.55)).normalized()
    nrm = Vector((p0.x, p0.y, 0)).normalized()

    def hb(f):
        if f < FB:
            j = ss(232, FB, f)
            return Matrix.Translation(p0 + nrm * 0.05 * j) @ (q0 @ Quaternion((0, 0, 1), 0.45 * j)).to_matrix().to_4x4()
        t = (f - FB) / 18.0
        e = 0.40 * t + 0.60 * t * t
        return Matrix.Translation((p0 + nrm * 0.05).lerp(target, e)) @ (Quaternion(axis, (f - FB) * 0.36) @ q0).to_matrix().to_4x4()

    bake_matrix(hero, fr, hb)
    shank = lathe("Shank", [(-0.46, 0.001), (-0.46, 0.05), (-0.44, 0.062)] + [(-0.43 + i * 0.02, 0.062 + (0.010 if i % 2 else 0)) for i in range(20)] + [(0, 0.062)], M["steel"], hero, 48, "Z")
    hide_outside(hero, 0, 274)
    hide_outside(shank, 0, 274)
    # Chamfered threaded metallic bore hole (beats flat black disc!)
    hole_m = principled("HoleBore", (0.10, 0.12, 0.14), 0.85, 0.38, bump=(65, 0.35))
    lathe("Hole", [(0.002, 0.110), (-0.018, 0.094), (-0.028, 0.076), (-0.18, 0.076), (-0.20, 0.001)], hole_m, None, 48).matrix_local = Matrix.Translation(p0) @ nrm.to_track_quat("X", "Z").to_matrix().to_4x4()

    # 5 turbulent pressurized water spray needles erupting (broken organic core, NOT solid rods!)
    core, Nc = new_mat("NeedleCore")
    tcc = Nc.n("ShaderNodeTexCoord").outputs["Object"]
    tc_n = Nc.val(0.0, "T")
    lib.MATS_T.append(core)
    nc_ns = Nc.n("ShaderNodeTexNoise", Vector=Nc.v("ADD", Nc.v("MULTIPLY", tcc, (2.2, 42, 42)), Nc.n("ShaderNodeCombineXYZ", X=Nc.m("MULTIPLY", tc_n, -46.0)).outputs[0]), Scale=1.0, Detail=4.0).outputs[0]
    nc_al = Nc.smooth(nc_ns, 0.28, 0.56)
    finish(core, Nc, Nc.n("ShaderNodeMixShader", _0=nc_al, _1=Nc.n("ShaderNodeBsdfTransparent"), _2=Nc.n("ShaderNodeEmission", _0=(0.86, 0.98, 1.0), _1=4.8)), fog=False)
    sheath, Ns = new_mat("NeedleSheath")
    tc = Ns.n("ShaderNodeTexCoord").outputs["Object"]
    t_s = Ns.val(0.0, "T")
    lib.MATS_T.append(sheath)
    nn_s = Ns.n("ShaderNodeTexNoise", Vector=Ns.v("ADD", Ns.v("MULTIPLY", tc, (1.8, 36, 36)), Ns.n("ShaderNodeCombineXYZ", X=Ns.m("MULTIPLY", t_s, -42.0)).outputs[0]), Scale=1.0, Detail=4.5).outputs[0]
    lw = Ns.n("ShaderNodeLayerWeight", Blend=0.5).outputs["Facing"]
    al = Ns.m("MULTIPLY", Ns.smooth(nn_s, 0.40, 0.70), Ns.m("SUBTRACT", 1.0, Ns.m("POWER", lw, 1.5)))
    finish(sheath, Ns, Ns.n("ShaderNodeMixShader", _0=Ns.m("MULTIPLY", al, 0.65), _1=Ns.n("ShaderNodeBsdfTransparent"), _2=Ns.n("ShaderNodeEmission", _0=(0.60, 0.92, 1.0), _1=1.6)), fog=False)
    dm = ico("NDrop", 2, bubble_fast("NeedleDrop", (0.90, 0.98, 1.0), edge=0.85, alpha=0.68))
    fom = ico("NFoam", 2, principled("NFoamM", (0.88, 0.98, 1.0), 0.0, 0.32, emis=((0.60, 0.92, 1.0), 0.62)))
    for i, (o0, d, t0, w) in enumerate((
        ((0.02, 0.015), (0.58, -0.78, 0.52), 242, 1.0),
        ((-0.42, 0.01), (0.10, -0.80, 0.72), 246, 0.72),
        ((0.55, -0.02), (0.95, -0.62, 0.05), 250, 0.75),
        ((-0.12, 0.28), (-0.55, -0.80, 0.55), 258, 0.55),
        ((0.24, -0.30), (0.62, -0.80, -0.55), 264, 0.60),
    )):
        p = surf(*o0)
        d = Vector(d).normalized()
        g = empty("Jet")
        bake_matrix(g, fr, lambda f, p=p, d=d, i=i: Matrix.Translation(p) @ (d + shake(f, 0.020, i * 3.0, 2.0)).to_track_quat("X", "Z").to_matrix().to_4x4())
        xs = np.linspace(0, 5.2, 56)
        c = lathe("Core", [(x, 0.006 * w * (1 + 0.30 * math.sin(x * 29 + i)) * (1 + 0.16 * x)) for x in xs], core, g, 14, angle=None)
        h = lathe("Sheath", [(x, w * (0.018 + 0.042 * x)) for x in xs], sheath, g, 28, angle=None)
        for q in (c, h):
            bake_fc(q, "scale", 0, fr, [clamp((f - t0) / 3.0) + 0.001 for f in fr])
            hide_outside(q, t0, 400)
            q.visible_shadow = False
        for me, nn_, rr, sp, spr in ((dm, 160, (0.005, 0.024), 13, 0.075), (fom, 520, (0.003, 0.010), 16, 0.065)):
            v = np.c_[sp * (0.7 + 0.6 * rng.random(nn_)), rng.normal(0, spr * sp, nn_), rng.normal(0, spr * sp, nn_)]
            e = lib.emitter("JetD", 0 * v, v, rr[0] * w ** 0.5 * (rr[1] / rr[0]) ** (rng.random(nn_) ** 2), me, fr, lambda f, t0=t0: (f - t0) / FPS, 0, parent=g, grow=(rng.random(nn_) * 0.5, 0.5, True))
            hide_outside(e, t0 + 2, 400)

    # Standing wet droplets + shear chips + distant ocean bubbles
    n_c = 65
    vc = np.array(nrm) * 3.2 * (0.4 + rng.random(n_c))[:, None] + rng.normal(0, 1.1, (n_c, 3))
    ec = lib.emitter("Chips", np.tile(np.array(p0 + nrm * 0.05), (n_c, 1)), vc, 0.010 * 3.8 ** (rng.random(n_c) ** 2), shard_mesh(M["ti"], 6), fr, lambda f: (f - FB) / FPS, 0, spin=True, grow=(0 * rng.random(n_c), 1.6))
    hide_outside(ec, FB, 400)
    aa, zz = (rng.random(460) - 0.5) * 5.2, rng.random(460) * 4.0 - 2.0
    Pw = np.array([tuple(surf(a, z, 0.001)) for a, z in zip(aa, zz)])
    Pw = np.array([p for p in Pw if min((Vector(p) - b.location).length for _, b in bolts) > 0.22])
    lib.emitter("Wet", Pw, 0 * Pw, 0.005 * 5.0 ** (rng.random(len(Pw)) ** 2.6), ico("WetDrop", 2, glass("WetDropM", 1.333, edge=0.25)), fr, lambda f: 0, 0, stretch=(1, 1, 1.2))
    bx = (6.0, 4.0, 6.0)
    Pb = (2 * rng.random((200, 3)) - 1) * np.array(bx)
    gb = empty("BB")
    gb.location = (3.0, 5.0, 0.0)
    lib.emitter("BackBub", Pb, np.c_[0 * Pb[:, 0], 0 * Pb[:, 0], 2.4 * (0.7 + 0.6 * rng.random(200))], 0.018 * 3.6 ** (rng.random(200) ** 2), ico("BackB", 2, bubble_fast("Bubble", (0.86, 0.97, 1.0), edge=0.65, alpha=0.58)), fr, lambda f: f / FPS, 0.03, (tuple(-a for a in bx), bx), parent=gb)

    bake_matrix(cam, fr, cm)
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 3.0
    ft = empty("Focus")
    ft.location = (0.05, -3.03, 0.0)
    cam.data.dof.focus_object = ft
    make_world(s, strength=0.88)
    bake_env(s, fr, cm, tfn=lambda f: f / FPS * 1.5)
    bake_mats(fr)
    sun(CAUST["dir"], 3.0)
    area((-5, -8, 5), (0, -3, 0), (2.5, 6), 880, (1.0, 0.98, 0.94))
    area((6, -7, -1.5), (0, -3, 0), (1.2, 6), 580, (0.38, 0.86, 1.0))
    area((0, -9, -6), (0, -3, 0), (6, 1.2), 240, (0.65, 0.92, 1.0))
    pl = point((0.25, -4.0, 0.08), 0, (1.0, 0.03, 0.01), 0.22, "CrackLight")
    bake_fc(pl.data, "energy", None, fr, [14 * ss(208, 224, f) * (1 + 0.30 * math.sin(f * 0.9)) for f in fr])
    compositor(s, thr=2.4)
    return s


# ======================================================================
# ANALYTICAL FOLDED-HULL MATH (shared by Set D mini-sub + Set E collapse!)
# ======================================================================
def star(th, n, ph, tip, val):
    a = ((th - ph) * n / (2 * math.pi)) % 1.0
    k = np.floor((th - ph) * n / (2 * math.pi))
    left = a < 0.5
    f = np.where(left, a * 2.0, 2.0 - a * 2.0)
    at = ph + (k + np.where(left, 0.0, 1.0)) * 2 * math.pi / n
    av = ph + (k + 0.5) * 2 * math.pi / n
    return tip * np.cos(at) * (1 - f) + val * np.cos(av) * f, tip * np.sin(at) * (1 - f) + val * np.sin(av) * f


def crumple(x, th, amt, x0=TX0, x1=TX1, side=None, twist=0.95, short=0.52, val=0.22, seed=0.0):
    s = (x - x0) / (x1 - x0)
    jit = 0.032 * np.sin(3 * th + 1 + seed) + 0.026 * np.sin(7 * th + 2.0)
    w = np.clip(np.minimum((s - 0.085) / (0.24 + jit), (0.915 - s) / (0.24 - jit)), 0, 1)
    tri = np.abs(((s * 3.2 + 0.1) % 1) * 2 - 1)
    ph = twist * (0.50 * tri + 0.32 * s) + 0.4
    ya, za = star(th, 4, ph + 0.5, 1.03, val + 0.10 * np.sin(2 * th + seed))
    yb, zb = star(th, 3, ph, 1.08, val)
    side_m = (s > 0.5) if side is None else side
    ys, zs = np.where(side_m, yb, ya), np.where(side_m, zb, za)
    dent = 1.0 - 0.18 * np.abs(((s * 6.3 + th * 0.8) % 1) * 2 - 1) * w * (1 - 0.4 * w)
    y = np.cos(th) * (1 - w * amt) + ys * w * amt * dent
    z = np.sin(th) * (1 - w * amt) + zs * w * amt * dent
    y = y + w * amt * (0.08 * np.sin(s * 9))
    z = z + w * amt * (-0.10 * np.sin(s * 7 + 1))
    xx = x + short * amt * (0.5 - s)
    return xx, y, z, w


# ======================================================================
# SET D : Dramatic Cool Steel-Blue Cutaway Cabin + Leak Jets +
#         Dark-Backed Navy 40 ms vs 150 ms Blink Cards (292-413)
# ======================================================================
def dial_face_image():
    """512px crisp dark-navy submarine gauge dial texture (radial ticks + cyan/amber/red zones)."""
    if "dial_tex" in bpy.data.images:
        return bpy.data.images["dial_tex"]
    sz = 512
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    dx = (xx - sz * 0.5) / (sz * 0.5)
    dy = (yy - sz * 0.5) / (sz * 0.5)
    rr = np.hypot(dx, dy)
    ang = (np.degrees(np.arctan2(dy, dx)) + 360.0) % 360.0  # 0..360 CCW from +X
    # Gauge sweep: 225 deg (bottom-left) clockwise 270 deg -> -45/315 (bottom-right)
    sweep = (225.0 - ang) % 360.0
    in_arc = sweep <= 270.0
    px = np.zeros((sz, sz, 4), np.float32)
    px[..., 0] = 0.024
    px[..., 1] = 0.052
    px[..., 2] = 0.082
    px[..., 3] = 1.0
    # Subtle radial vignette
    vig = np.clip(1.0 - rr * 0.45, 0.55, 1.0)
    px[..., :3] *= vig[..., None]
    # Thin outer ring
    ring = (rr >= 0.88) & (rr <= 0.92)
    px[ring, :3] = (0.28, 0.48, 0.62)
    # Colored pressure zone band (cyan -> amber -> red danger)
    band = in_arc & (rr >= 0.72) & (rr <= 0.79)
    px[band & (sweep <= 165.0), :3] = (0.08, 0.78, 0.95)
    px[band & (sweep > 165.0) & (sweep <= 220.0), :3] = (0.98, 0.55, 0.05)
    px[band & (sweep > 220.0), :3] = (1.0, 0.12, 0.06)
    # Minor (every 9 deg) & major (every 27 deg) radial ticks
    mod9 = np.abs(((sweep + 4.5) % 9.0) - 4.5)
    mod27 = np.abs(((sweep + 13.5) % 27.0) - 13.5)
    t_min = in_arc & (rr >= 0.62) & (rr <= 0.70) & (mod9 < 0.75)
    t_maj = in_arc & (rr >= 0.54) & (rr <= 0.71) & (mod27 < 1.35)
    px[t_min, :3] = (0.68, 0.84, 0.92)
    px[t_maj, :3] = (0.95, 0.98, 1.0)
    # Center boss circle
    boss = rr <= 0.11
    px[boss, :3] = (0.16, 0.22, 0.28)
    im = bpy.data.images.new("dial_tex", sz, sz, float_buffer=True, is_data=False)
    im.pixels.foreach_set(px.ravel())
    im.pack()
    return im


def iris_image():
    """512px striated steel-blue/aqua iris texture for medical-grade Zack D. eye card."""
    if "iris_tex" in bpy.data.images:
        return bpy.data.images["iris_tex"]
    sz = 512
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    dx = (xx - sz * 0.5) / (sz * 0.5)
    dy = (yy - sz * 0.5) / (sz * 0.5)
    rr = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    # Radial organic iris fibers
    fib = (
        0.5
        + 0.24 * np.sin(ang * 44.0 + 1.8 * np.sin(rr * 9.0))
        + 0.16 * np.sin(ang * 83.0 - 2.4 * rr)
        + 0.10 * np.cos(ang * 131.0 + 3.0 * np.cos(rr * 11.0))
    )
    fib = np.clip(fib, 0.0, 1.0)
    # Dark limbal outer ring + bright mid-iris + warm subtle pupil collar
    limbal = np.clip((0.98 - rr) / 0.18, 0.0, 1.0)
    inner = np.clip((rr - 0.36) / 0.22, 0.0, 1.0)
    r_c = (0.04 + 0.14 * fib * inner) * limbal + 0.02
    g_c = (0.28 + 0.52 * fib * (0.55 + 0.45 * inner)) * limbal + 0.04
    b_c = (0.42 + 0.54 * fib * (0.65 + 0.35 * inner)) * limbal + 0.08
    px = np.ones((sz, sz, 4), np.float32)
    px[..., 0] = np.clip(r_c, 0.0, 1.0)
    px[..., 1] = np.clip(g_c, 0.0, 1.0)
    px[..., 2] = np.clip(b_c, 0.0, 1.0)
    im = bpy.data.images.new("iris_tex", sz, sz, float_buffer=True, is_data=False)
    im.pixels.foreach_set(px.ravel())
    im.pack()
    return im


def set_D():
    s = reset("D", exposure=-0.52, trans_b=1, clamp_ind=4.0)
    M = materials()
    lens = 26
    cam = camera(s, lens)
    fr = list(range(290, 416))
    FOG_K.update(k=0.015, start=3.5)
    R = 1.55
    L = 7.4
    # Moody cool deep-sea steel-blue industrial cabin (ZERO blown white, ZERO coral-pink ceiling!)
    pan = principled("CabinPanel", (0.08, 0.14, 0.20), 0.22, 0.46, coat=0.25, bump=(3.2, 0.18), wear=0.26)
    rib = principled("RibSteel", (0.48, 0.54, 0.60), 0.96, 0.28, noise_rough=0.07, brushed=(4, 4, 4))
    dark = principled("Console", (0.04, 0.07, 0.10), 0.12, 0.38, coat=0.28)
    pad = principled("Seat", (0.05, 0.18, 0.26), 0.0, 0.62, bump=(25, 0.28))

    g = empty("Cabin")
    g.rotation_euler = (0, 0, math.pi / 2)
    bow = lambda f: 0.16 * ss(310, 345, f) + 0.22 * ss(345, 366, f) + 0.60 * ss(368, 392, f)

    def bowed(o, amt=1.0):
        me = o.data
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        th = np.arctan2(co[:, 2], co[:, 1])
        r = np.hypot(co[:, 1], co[:, 2])
        ax = np.clip(np.sin(np.clip((co[:, 0] + 0.5) / (L + 0.5), 0, 1) * math.pi), 0, 1)
        k = np.abs(((3 * (th - 0.35) / (2 * math.pi) + 0.12 * np.sin(co[:, 0] * 1.7)) % 1) * 2 - 1)
        d = (0.58 * (1 - k) ** 1.5 - 0.06 * k) * ax * amt
        fac = (r - d * r / R) / np.maximum(r, 1e-6)
        c2 = co.copy()
        c2[:, 1] *= fac
        c2[:, 2] *= fac
        o.shape_key_add(name="Basis")
        kb = o.shape_key_add(name="Bow")
        kb.data.foreach_set("co", c2.ravel())
        kb.slider_max = 1.5
        bake_fc(me.shape_keys, 'key_blocks["Bow"].value', None, fr, [bow(f) + (0.006 * math.sin(f * 2.2) if f > 312 else 0) for f in fr])

    xs = np.linspace(-1.2, L, 84)
    bowed(lathe("Wall", [(x, R) for x in xs], pan, g, 144, angle=None))
    for i in range(9):
        x = -0.5 + i * 0.88
        pr = [(x - 0.072, R + 0.01), (x - 0.072, R - 0.05), (x - 0.024, R - 0.06), (x - 0.020, R - 0.17), (x - 0.068, R - 0.18), (x - 0.068, R - 0.21), (x + 0.068, R - 0.21), (x + 0.068, R - 0.18), (x + 0.020, R - 0.17), (x + 0.024, R - 0.06), (x + 0.072, R - 0.05), (x + 0.072, R + 0.01)]
        bowed(lathe("Rib", pr, rib, g, 144))
    for i in range(10):
        t = i * math.pi / 5 + 0.26
        bowed(tube("Stringer", [(x, (R - 0.035) * math.cos(t), (R - 0.035) * math.sin(t)) for x in xs[::3]], 0.022, rib if i % 3 else M["yel"], g, 8))

    # Forward acrylic viewport end-ring
    e = empty("Vp", g)
    e.location = (L, 0, 0)
    PR = 0.96
    lathe("EndRing", [(0, R + 0.05), (-0.05, R - 0.02), (-0.05, PR + 0.16), (-0.12, PR + 0.14), (-0.12, PR + 0.02), (-0.05, PR - 0.01), (0.3, PR - 0.01)], M["ti"], e, 112)
    ring_bolts(bolt_mesh("VB", M["steel"], 0.048, 0.048), e, -0.05, PR + 0.30, 20, radial=False, face=-1)
    lathe("VpY", [(-0.05, PR + 0.19), (-0.075, PR + 0.19), (-0.075, PR + 0.24), (-0.05, PR + 0.24)], M["yel"], e, 112)
    # Thin clear ocean viewport window (eliminates black lens-dot artifact & reveals royal cerulean ocean!)
    vp_m, Nvp = new_mat("VpAcr")
    vp_lw = Nvp.n("ShaderNodeLayerWeight", Blend=0.32).outputs["Facing"]
    vp_rim = Nvp.m("POWER", vp_lw, 2.8)
    finish(vp_m, Nvp, Nvp.n("ShaderNodeMixShader", _0=Nvp.m("MULTIPLY_ADD", vp_rim, 0.52, 0.05, clampit=True), _1=Nvp.n("ShaderNodeBsdfTransparent"), _2=Nvp.n("ShaderNodeEmission", _0=(0.48, 0.90, 1.0), _1=1.2)), fog=False, shadow_clear=True)
    lathe("VpGlass", cap_ellipse(0.08, 0.55, PR - 0.01, 0.001, 20), vp_m, e, 80, angle=None)

    # Industrial dark steel diamond-plate deck + cross-grate ribs (beats smooth escalator treads!)
    deck_m = principled("DeckPlate", (0.045, 0.062, 0.078), 0.72, 0.46, bump=(38, 0.34), noise_rough=0.09, wear=0.35)
    grate_m = principled("GrateSteel", (0.24, 0.28, 0.32), 0.92, 0.42, noise_rough=0.08)
    box("Deck", (1.52, L + 1.4, 0.06), (0, L / 2 - 0.4, -1.12), deck_m, None, 0.01)
    for sx_g in (-0.54, -0.18, 0.18, 0.54):
        box("GrateRail", (0.032, L + 1.2, 0.026), (sx_g, L / 2 - 0.4, -1.078), grate_m, None, 0.005)
    for i in range(18):
        box("Grate", (1.34, 0.034, 0.020), (0, i * 0.40, -1.080), grate_m, None, 0.004)
    red_em = principled("RedNeedle", (0.95, 0.06, 0.02), 0.0, 0.35, emis=((1.0, 0.08, 0.02), 2.8))
    face_m, Nf = new_mat("DialF")
    ftex = Nf.n("ShaderNodeTexImage", {"image": dial_face_image()}, Vector=Nf.n("ShaderNodeTexCoord").outputs["UV"]).outputs[0]
    fb = Nf.n("ShaderNodeBsdfPrincipled", Roughness=0.28, Coat_Weight=0.65, Coat_Roughness=0.08)
    Nf.set(fb, "Base Color", ftex)
    Nf.set(fb, "Emission Color", ftex)
    Nf.set(fb, "Emission Strength", 0.95)
    finish(face_m, Nf, fb.outputs[0], fog=False)
    brass = principled("Brass", (0.80, 0.46, 0.12), 1.0, 0.24, noise_rough=0.06)
    lamp_m = emission("Lamp", (0.68, 0.95, 1.0), 3.6)

    def dial(par, loc, r, t0):
        G = empty("Dial", par)
        G.location = loc
        lathe("DBez", [(0, r * 1.18), (0.05, r * 1.18), (0.07, r * 1.10), (0.07, r * 1.0), (0.03, r * 0.98)], brass, G, 40, "Z")
        dn = 40
        dv = [(0.0, 0.0, 0.028)] + [(r * math.cos(2 * math.pi * k / dn), r * math.sin(2 * math.pi * k / dn), 0.028) for k in range(dn)]
        duv = [(0.5, 0.5)] + [(0.5 + 0.5 * math.cos(2 * math.pi * k / dn), 0.5 + 0.5 * math.sin(2 * math.pi * k / dn)) for k in range(dn)]
        df = [(0, 1 + k, 1 + (k + 1) % dn) for k in range(dn)]
        mesh_obj("DFace", dv, df, face_m, G, uv=duv)
        nd = mesh_obj("DN", [(-0.18 * r, 0.045 * r, 0.044), (-0.18 * r, -0.045 * r, 0.044), (0.78 * r, 0, 0.044)], [(0, 1, 2)], red_em, G, smooth=False)
        bake_fc(nd, "rotation_euler", 2, fr, [math.radians(200 - 230 * ss(t0, t0 + 9, f)) for f in fr])

    for sx in (-1, 1):
        C = empty("ConsoleG")
        C.location = (sx * 1.02, 0, -0.42)
        C.rotation_euler = (0, sx * -0.62, 0)
        box("Cons", (0.62, 5.2, 0.10), (0, 3.6, 0), dark, C, 0.03)
        box("ConsTrim", (0.03, 5.2, 0.13), (-sx * 0.31, 3.6, 0), M["yel"], C, 0.01)
        for i in range(6):
            dial(C, (0, 1.55 + i * 0.72, 0.05), 0.20, 300 + i * 5)
            for k in range(3):
                box("Btn", (0.045, 0.045, 0.03), (sx * 0.24, 1.42 + i * 0.72 + k * 0.09, 0.06), [lamp_m, red_em, M["yel"]][(i + k) % 3], C, 0.008)
        box("ConsFoot", (0.10, 5.0, 0.8), (sx * 1.16, 3.6, -0.85), dark, None, 0.02)
        box("SeatB", (0.42, 0.46, 0.14), (sx * 0.40, 5.2, -0.78), pad, None, 0.04)
        box("SeatBack", (0.42, 0.13, 0.62), (sx * 0.40, 4.92, -0.40), pad, None, 0.04, (-0.12, 0, 0))

    # Subtle localized red alarm beacon (does NOT turn ceiling coral-pink!)
    B = empty("Beacon")
    B.location = (0.0, 2.95, 1.20)
    lathe("BBase", [(0.17, 0.15), (0.05, 0.15), (0.03, 0.13), (0.03, 0.001)], M["steel"], B, 40, "Z")
    bm_m, Nb = new_mat("BeaconLens")
    st_b = Nb.val(1.0, "E")
    lw_b = Nb.n("ShaderNodeLayerWeight", Blend=0.35).outputs["Facing"]
    finish(bm_m, Nb, Nb.n("ShaderNodeMixShader", _0=0.35, _1=Nb.n("ShaderNodeEmission", _0=Nb.mix(lw_b, (1.0, 0.14, 0.06), (0.85, 0.006, 0.004)), _1=st_b), _2=Nb.n("ShaderNodeBsdfGlossy", _0=(1, 0.5, 0.5), Roughness=0.08)), fog=False)
    lathe("BLens", [(0.04, 0.115), (-0.10, 0.112), (-0.16, 0.09), (-0.19, 0.05), (-0.20, 0.001)], bm_m, B, 40, "Z")
    fl_b = lambda f: max(0.0, math.sin((f - 292) * 2 * math.pi / 15)) ** 1.6
    bake_node(ensure_nt(bm_m), "E", fr, lambda f: 1.5 + 9.0 * fl_b(f))
    pl = point((0, 2.95, 0.94), 0, (1.0, 0.04, 0.02), 0.10, "BeaconL")
    bake_fc(pl.data, "energy", None, fr, [6 + 52 * fl_b(f) for f in fr])

    # 4 longer cool steel-blue overhead strips (2x faster interior Cycles!)
    lm = emission("StripGlow", (0.48, 0.88, 1.0), 3.0)
    for y in (1.1, 4.7):
        area((-0.55, y, 1.24), (0, y, 0), (0.12, 2.2), 34, (0.48, 0.88, 1.0), "Strip")
        area((0.55, y, 1.24), (0, y, 0), (0.12, 2.2), 34, (0.48, 0.88, 1.0), "Strip")
    for sx in (-1, 1):
        for y in (0.9, 2.5, 4.15, 5.8):
            box("StripM", (0.08, 0.58, 0.03), (sx * 0.62, y, 1.21), lm, None, 0.010, (0, sx * 0.45, 0))
    area((0, L + 0.6, 0.3), (0, 2, -0.2), (2.1, 2.1), 85, (0.24, 0.72, 0.96), "Day")
    area((0, -1.0, 0.6), (0, 4, -0.2), (2.0, 1.6), 44, (0.55, 0.88, 1.0), "Back")

    # Live leak water jets slicing across cabin (broken spray core, Jet 0 starts ahead of cam!)
    core, Nc_d = new_mat("NeedleCore")
    tcc_d = Nc_d.n("ShaderNodeTexCoord").outputs["Object"]
    tc_dn = Nc_d.val(0.0, "T")
    lib.MATS_T.append(core)
    nc_dns = Nc_d.n("ShaderNodeTexNoise", Vector=Nc_d.v("ADD", Nc_d.v("MULTIPLY", tcc_d, (2.2, 42, 42)), Nc_d.n("ShaderNodeCombineXYZ", X=Nc_d.m("MULTIPLY", tc_dn, -44.0)).outputs[0]), Scale=1.0, Detail=4.0).outputs[0]
    finish(core, Nc_d, Nc_d.n("ShaderNodeMixShader", _0=Nc_d.smooth(nc_dns, 0.30, 0.58), _1=Nc_d.n("ShaderNodeBsdfTransparent"), _2=Nc_d.n("ShaderNodeEmission", _0=(0.82, 0.97, 1.0), _1=4.2)), fog=False)
    sheath, Ns = new_mat("NeedleSheath")
    tc = Ns.n("ShaderNodeTexCoord").outputs["Object"]
    ts_v = Ns.val(0.0, "T")
    lib.MATS_T.append(sheath)
    nn_s = Ns.n("ShaderNodeTexNoise", Vector=Ns.v("ADD", Ns.v("MULTIPLY", tc, (1.8, 34, 34)), Ns.n("ShaderNodeCombineXYZ", X=Ns.m("MULTIPLY", ts_v, -40.0)).outputs[0]), Scale=1.0, Detail=4.5).outputs[0]
    lw = Ns.n("ShaderNodeLayerWeight", Blend=0.5).outputs["Facing"]
    al = Ns.m("MULTIPLY", Ns.smooth(nn_s, 0.40, 0.70), Ns.m("SUBTRACT", 1.0, Ns.m("POWER", lw, 1.6)))
    finish(sheath, Ns, Ns.n("ShaderNodeMixShader", _0=Ns.m("MULTIPLY", al, 0.62), _1=Ns.n("ShaderNodeBsdfTransparent"), _2=Ns.n("ShaderNodeEmission", _0=(0.52, 0.90, 1.0), _1=1.5)), fog=False)
    dm = ico("NDrop", 2, bubble_fast("NeedleDrop", (0.90, 0.98, 1.0), edge=0.82, alpha=0.65))
    fom = ico("NFoam", 2, principled("NFoamM", (0.85, 0.98, 1.0), 0.0, 0.3, emis=((0.55, 0.92, 1.0), 0.65)))
    for i, (a, b, t0, w) in enumerate((
        ((-1.12, 1.65, 0.76), (0.42, 6.0, -0.68), 292, 0.90),
        ((1.40, 2.2, 0.45), (-1.15, 4.2, -0.72), 305, 0.68),
        ((-1.36, 3.4, 0.55), (1.10, 4.6, -0.75), 332, 0.68),
        ((0.50, 4.6, 1.38), (-0.20, 5.2, -1.08), 350, 0.72),
    )):
        av, bv = Vector(a), Vector(b)
        d = bv - av
        Ln = d.length
        J = empty("Jet")
        bake_matrix(J, fr, lambda f, av=av, d=d, i=i: Matrix.Translation(av) @ (d.normalized() + shake(f, 0.010, i * 3.0, 2.0)).to_track_quat("X", "Z").to_matrix().to_4x4())
        xs2 = np.linspace(0, Ln, 50)
        c = lathe("Core", [(x, 0.0045 * w * (1 + 0.30 * math.sin(x * 27 + i)) * (1 + 0.14 * x)) for x in xs2], core, J, 14, angle=None)
        h = lathe("Sheath", [(x, w * (0.014 + 0.028 * x)) for x in xs2], sheath, J, 28, angle=None)
        for q in (c, h):
            bake_fc(q, "scale", 0, fr, [clamp((f - t0) / 4.0) + 0.001 for f in fr])
            hide_outside(q, t0, 500)
            q.visible_shadow = False
        for me, k_n, rr, sp, spr in ((dm, 130, (0.004, 0.018), 9, 0.048), (fom, 420, (0.002, 0.007), 11, 0.04)):
            v = np.c_[sp * (0.8 + 0.4 * rng.random(k_n)), rng.normal(0, spr * sp, k_n), rng.normal(0, spr * sp, k_n)]
            life = Ln / sp
            em = lib.emitter("JetD", 0 * v, v, rr[0] * (rr[1] / rr[0]) ** (rng.random(k_n) ** 2), me, fr, lambda f, t0=t0: (f - t0) / FPS, 0, parent=J, grow=(rng.random(k_n) * life, life, True))
            hide_outside(em, t0 + 3, 500)

    def cm(f):
        k = ss(290, 345, f)
        sh = 0.012 + 0.018 * ss(315, 366, f) + 0.045 * math.exp(-abs(f - 374) / 7.0)
        eye = Vector((lerp(-0.48, 0.08, k), lerp(-0.85, 0.90, k) + 0.30 * ss(345, 413, f), lerp(0.54, 0.08, k))) + shake(f, sh, 6.0, 1.2)
        tg = Vector((lerp(0.08, 0.0, k), lerp(5.4, 6.2, k), lerp(-0.22, 0.04, k))) + shake(f, sh * 2, 9.0, 1.2)
        return look(eye, tg, roll=lerp(-0.18, 0.02, k) + 0.02 * math.sin(f * 0.11))

    bake_matrix(cam, fr, cm)

    # ---- DARK-BACKED NAVY PILL CARDS: 40 ms IMPLOSION vs 150 ms BLINK (Z=0.14 strictly ahead of ALL leak jets!)
    Z = 0.14
    hh = 36.0 / lens * Z
    U = hh * 9.0 / 16.0
    hp = lambda u, v, z=0.0: Vector(((u - 0.5) * U, (0.5 - v) * hh, -Z + z * Z))
    wh = emission("HudWhite", (0.95, 0.99, 1.0), 3.0)
    am = emission("HudAmber", YEL, 2.5)
    cy = emission("HudCyan", (0.10, 0.86, 1.0), 2.4)
    tk = emission("HudTrack", (0.04, 0.14, 0.22), 1.0)
    gm, Ng = new_mat("CardNavy")
    finish(gm, Ng, Ng.n("ShaderNodeMixShader", _0=0.94, _1=Ng.n("ShaderNodeBsdfTransparent"), _2=Ng.n("ShaderNodeEmission", _0=(0.004, 0.026, 0.056), _1=1.0)), fog=False)
    pm_text, Np = new_mat("TextPillDark")
    finish(pm_text, Np, Np.n("ShaderNodeMixShader", _0=0.92, _1=Np.n("ShaderNodeBsdfTransparent"), _2=Np.n("ShaderNodeEmission", _0=(0.002, 0.014, 0.034), _1=1.0)), fog=False)

    H = empty("Shutter", cam)
    c0 = hp(0.5, 0.40)
    bake_vec(H, "location", fr, lambda f: tuple(c0))
    pop = lambda f, t0: ss(t0, t0 + 6, f) * (1 + 0.05 * math.sin(clamp((f - t0 - 2) / 8) * math.pi)) + 0.0001
    for i in range(3):
        bake_fc(H, "scale", i, fr, [pop(f, 364) for f in fr])
    rel = lambda u, v, z=0.0: hp(u, v, z) - c0
    items = []
    # Top card: 40 ms IMPLOSION (v=0.11..0.39) — coplanar pill so ZERO perspective bleed!
    items += rounded_pill("CardTop", U * 0.82, 0.280 * hh, 0.030 * Z, gm, am, H, rel(0.5, 0.250, -0.012), z_off=-0.004 * Z, border_r=0.0022 * Z)
    # Bottom card: 150 ms BLINK (v=0.42..0.70) — 13% gap above captions at v=0.831!
    items += rounded_pill("CardBot", U * 0.82, 0.280 * hh, 0.030 * Z, gm, cy, H, rel(0.5, 0.560, -0.012), z_off=-0.004 * Z, border_r=0.0022 * Z)

    # Mini cylindrical v2 sub (NO yellow fins!) crumpling in 40 ms — tucked cleanly inside CardTop!
    area((-0.45 * Z, 0.55 * Z, -0.2 * Z), (0, 0, -Z), (0.4 * Z, 0.4 * Z), 6.0 * Z * Z, name="CardKey", parent=cam)
    kf = lambda f: ss(371, 377, f)
    I = empty("MiniHull", H)
    I.location = rel(0.5, 0.212, 0.0)
    I.scale = (U * 0.068,) * 3
    I.rotation_euler = (0.38, 0.0, 0.14)
    ey = principled("IconTi", (0.72, 0.74, 0.76), 0.92, 0.26, coat=0.5, emis=((0.55, 0.78, 0.90), 0.25), fog=False)
    eg = principled("IconGold", YEL, 0.0, 0.35, coat=0.4, emis=(YEL, 0.40), fog=False)
    ec = principled("IconCarbon", (0.09, 0.12, 0.15), 0.25, 0.38, emis=((0.08, 0.20, 0.28), 0.28), fog=False)
    ew = principled("IconWhite", (0.90, 0.95, 0.97), 0.0, 0.35, coat=0.4, emis=((0.72, 0.92, 1.0), 0.25), fog=False)
    nx, nt = 72, 96
    X, TH = np.meshgrid(np.linspace(TX0, TX1, nx), np.linspace(0, 2 * math.pi, nt, endpoint=False), indexing="ij")
    X, TH = X.ravel(), TH.ravel()
    a_v = np.c_[X, np.cos(TH), np.sin(TH)]
    q_v = np.stack(crumple(X, TH, 1.0, short=0.95)[:3], 1)
    F_m = [(i * nt + j, i * nt + (j + 1) % nt, (i + 1) * nt + (j + 1) % nt, (i + 1) * nt + j) for i in range(nx - 1) for j in range(nt)]
    mo = mesh_obj("MiniTube", a_v.tolist(), F_m, ec, I)
    mo.shape_key_add(name="Basis")
    kb = mo.shape_key_add(name="C")
    kb.data.foreach_set("co", q_v.astype(np.float32).ravel())
    bake_fc(mo.data.shape_keys, 'key_blocks["C"].value', None, fr, [kf(f) for f in fr])
    items.append(mo)
    for sg, x in ((1, TX1), (-1, TX0)):
        o = lathe("MiniEnd", [(x - sg * 0.08, 1.02), (x + sg * 0.06, 1.08), (x + sg * 0.35, 1.08)] + [(x + sg * (0.35 + 0.80 * math.sin(t)), 1.02 * math.cos(t)) for t in np.linspace(0, math.pi / 2 - 0.01, 14)], ey, I, 48)
        g_b = lathe("MiniGold", [(x - sg * 0.12, 1.035), (x + sg * 0.02, 1.035), (x + sg * 0.02, 1.005), (x - sg * 0.12, 1.005)], eg, I, 48)
        for q_o in (o, g_b):
            bake_fc(q_o, "location", 0, fr, [-sg * 0.48 * kf(f) for f in fr])
            items.append(q_o)

    # 3D hinged eyeball with striated radial iris texture closing 25% in 40 ms (tucked cleanly inside CardBot!)
    E = empty("Eye", H)
    E.location = rel(0.5, 0.506, 0.0)
    E.scale = (U * 0.105,) * 3
    items.append(lathe("Ball", [(math.cos(t), math.sin(t)) for t in np.linspace(math.pi, 0.001, 32)], ew, E, 48, "Z"))
    ir_m, Nir = new_mat("IrisFiber")
    ir_tex = Nir.n("ShaderNodeTexImage", {"image": iris_image()}, Vector=Nir.n("ShaderNodeTexCoord").outputs["UV"]).outputs[0]
    ir_b = Nir.n("ShaderNodeBsdfPrincipled", Roughness=0.14, Coat_Weight=0.85, Coat_Roughness=0.04)
    Nir.set(ir_b, "Base Color", ir_tex)
    Nir.set(ir_b, "Emission Color", ir_tex)
    Nir.set(ir_b, "Emission Strength", 1.35)
    finish(ir_m, Nir, ir_b.outputs[0], fog=False)
    # Explicit polar UV-mapped Iris dome
    ir_n = 48
    ir_r = 0.53
    ir_v = [(0.0, 0.0, 1.022)] + [(ir_r * math.cos(2 * math.pi * k / ir_n), ir_r * math.sin(2 * math.pi * k / ir_n), math.sqrt(max(0.0, 1.0 - ir_r * ir_r)) * 1.016) for k in range(ir_n)]
    ir_uv = [(0.5, 0.5)] + [(0.5 + 0.48 * math.cos(2 * math.pi * k / ir_n), 0.5 + 0.48 * math.sin(2 * math.pi * k / ir_n)) for k in range(ir_n)]
    ir_f = [(0, 1 + k, 1 + (k + 1) % ir_n) for k in range(ir_n)]
    items.append(mesh_obj("Iris", ir_v, ir_f, ir_m, E, uv=ir_uv))
    for nm, r0, r1, mt, z in (("Pupil", 0.23, 0.0, emission("Pup", (0.002, 0.010, 0.016), 1.0), 0.030), ("IrisRim", 0.56, 0.50, emission("IR", (0.01, 0.14, 0.22), 1.0), 0.020)):
        ts = np.linspace(math.asin(r0), math.asin(r1) if r1 else 0.001, 10)
        items.append(lathe(nm, [(math.cos(t) * (1 + z), math.sin(t) * (1 + z)) for t in ts], mt, E, 48, "Z"))
    gl = lathe("Glint", [(1.03, 0.09), (1.032, 0.001)], wh, E, 20, "Z")
    gl.rotation_euler = (-0.33, -math.pi / 2 + 0.30, 0)
    items.append(gl)
    lid_m = principled("LidSlate", (0.14, 0.24, 0.34), 0.15, 0.42, coat=0.3, fog=False)
    close = lambda f: 0.25 * ss(371, 381, f)
    for sg in (1, -1):
        lid = empty("LidH", E)
        V, F = [], []
        nu, nv = 32, 22
        for i in range(nu + 1):
            for j in range(nv + 1):
                u = math.pi * i / nu
                v = math.pi * 0.62 * j / nv
                V.append((1.085 * math.cos(u), 1.085 * math.sin(u) * math.sin(v), 1.085 * math.sin(u) * math.cos(v)))
        for i in range(nu):
            for j in range(nv):
                F.append((i * (nv + 1) + j, i * (nv + 1) + j + 1, (i + 1) * (nv + 1) + j + 1, (i + 1) * (nv + 1) + j))
        o = mesh_obj("Lid", V, F, lid_m, lid)
        so = o.modifiers.new("s", "SOLIDIFY")
        so.thickness = 0.06
        so.offset = 1
        if sg < 0:
            lid.scale = (1, -1, 1)
        bake_fc(o, "rotation_euler", 0, fr, [-math.radians(52) * (1 - close(f)) for f in fr])
        items.append(o)

    # Dark-backed label pills with strict vertical clearance INSIDE each card!
    for v_txt, tx, sub_, mt, ms in ((0.300, "40 ms", "IMPLOSION", am, 40), (0.612, "150 ms", "BLINK", cy, 150)):
        items += rounded_pill(f"LPill_{ms}", U * 0.68, 0.052 * hh, 0.014 * Z, pm_text, None, H, rel(0.5, v_txt, -0.006), z_off=-0.004 * Z, border_r=0.0022 * Z)
        sz = 0.042 * hh
        items += text(tx, sz, wh, H, rel(0.460, v_txt, 0.004), "RIGHT")
        items += text(sub_, sz * 0.88, mt, H, rel(0.490, v_txt, 0.004), "LEFT")
        W_ = U * 0.64
        y_b = v_txt + 0.052
        x0_b = 0.5 - 0.32
        t1 = box("Track", (W_, 0.012 * Z, 0.001 * Z), rel(0.5, y_b, 0.01), tk, H, 0)
        bb = box("Fill", (1.0, 0.012 * Z, 0.001 * Z), (0, 0, 0), mt, H, 0)
        mk = box("Mark", (0.004 * Z, 0.024 * Z, 0.001 * Z), rel(x0_b + 0.64 * ms / 150, y_b, 0.012), wh, H, 0)
        items += [t1, bb, mk]
        el = lambda f: 40 * clamp((f - 371) / 6.0)
        wv = [max(W_ * el(f) / 150, 0.0005) for f in fr]
        bake_fc(bb, "scale", 0, fr, wv)
        p_b = rel(x0_b, y_b, 0.012)
        bake_fc(bb, "location", 0, fr, [p_b.x + w / 2 for w in wv])
        bake_fc(bb, "location", 1, fr, [p_b.y] * len(fr))
        bake_fc(bb, "location", 2, fr, [p_b.z] * len(fr))

    for o in items:
        hide_outside(o, 364, 500)
        o.visible_shadow = o.visible_diffuse = o.visible_glossy = False

    make_world(s, strength=0.72)
    bake_env(s, fr, cm, tfn=lambda f: f / FPS * 1.4)
    bake_mats(fr)
    compositor(s, thr=2.6)
    return s


# ======================================================================
# SET E : Angular 3/4-Lobe Collapse, Aerated Whitewater Crowns,
#         Golden Plasma Flash + 120f Curtain In (414-640)
# ZERO GroundExplosionVDB! Zero sphere-edge foam! Zero glassy thin blobs!
# ======================================================================
AX_E = Vector((-0.34, -0.18, -0.92)).normalized()


def water_crown_mat():
    """Bright frothy aerated whitewater crown + crisp aqua crests (glows warm peach-gold under flash, ZERO olive-green!)."""
    m, N = new_mat("Mat_Water_Crown_3D")
    water = N.n(
        "ShaderNodeBsdfPrincipled",
        Base_Color=(0.56, 0.88, 0.98),
        Roughness=0.055,
        IOR=1.333,
        Transmission_Weight=0.80,
        Specular_IOR_Level=0.92,
        Coat_Weight=0.90,
        Coat_Roughness=0.03,
    )
    foam = N.n(
        "ShaderNodeBsdfPrincipled",
        Base_Color=(0.95, 0.98, 1.0),
        Roughness=0.52,
        Specular_IOR_Level=0.45,
        Coat_Weight=0.18,
        Coat_Roughness=0.22,
        Emission_Color=(0.70, 0.90, 0.98),
        Emission_Strength=0.16,
    )
    foam_mix = N.n("ShaderNodeMixShader", _0=0.38, _1=foam.outputs[0], _2=N.n("ShaderNodeBsdfTranslucent", Color=(0.86, 0.95, 1.0)).outputs[0]).outputs[0]
    tc = N.n("ShaderNodeTexCoord")
    nw = N.n("ShaderNodeTexNoise", Vector=tc.outputs["Object"], Scale=2.8, Detail=5.0, Roughness=0.68).outputs["Color"]
    mix_p = N.n("ShaderNodeMix", {"data_type": "VECTOR"}, _0=0.44, _4=tc.outputs["Object"], _5=nw).outputs[1]
    ns = N.n("ShaderNodeTexNoise", Vector=mix_p, Scale=9.5, Detail=6.0, Roughness=0.76, Distortion=1.25).outputs[0]
    ns_f = N.n("ShaderNodeTexNoise", Vector=mix_p, Scale=24.0, Detail=4.0, Roughness=0.74).outputs[0]
    # ~75% frothy whitewater seafoam, ~25% glistening clear aqua spray streaks!
    fmask = N.smooth(N.m("MULTIPLY_ADD", ns, 0.68, ns_f), 0.56, 0.88)
    bmp = N.n("ShaderNodeBump", Strength=0.65, Distance=0.028, Height=ns).outputs[0]
    N.set(water, "Normal", bmp)
    N.set(foam, "Normal", bmp)
    mx = N.n("ShaderNodeMixShader", _0=fmask, _1=water.outputs[0], _2=foam_mix).outputs[0]
    # UV u-driven noise erosion -> feathery organic ocean spray tips (no blunt strips!)
    u = N.n("ShaderNodeSeparateXYZ", _0=tc.outputs["UV"]).outputs[0]
    tail = N.n("ShaderNodeMapRange", {"clamp": True}, Value=u, From_Min=0.36, From_Max=0.95, To_Min=1.0, To_Max=0.0).outputs[0]
    opac = N.smooth(N.m("MULTIPLY", tail, ns), 0.14, 0.40)
    sh = N.n("ShaderNodeMixShader", _0=opac, _1=N.n("ShaderNodeBsdfTransparent"), _2=mx).outputs[0]
    return finish(m, N, sh, fog=False, shadow_clear=True)


def aerofoam_vol_mat():
    """Domain-warped billowing bright whitewater seafoam cloud (ZERO sphere edge, ZERO olive tint!)."""
    m, N = new_mat("Mat_AeroFoam_Vol")
    pv = N.n("ShaderNodeVolumePrincipled", Color=(0.98, 0.99, 1.0), Absorption_Color=(0.88, 0.96, 1.0), Anisotropy=0.35)
    tc = N.n("ShaderNodeTexCoord").outputs["Object"]
    mp_d = N.n("ShaderNodeMapping", Vector=tc)
    mp_d.inputs["Scale"].default_value = (1.0 / 1.75, 1.0 / 0.95, 1.0 / 1.02)
    nw = N.n("ShaderNodeTexNoise", Vector=tc, Scale=1.65, Detail=3.5, Roughness=0.66).outputs["Color"]
    w_off = N.v("SCALE", N.v("ADD", nw, (-0.5, -0.5, -0.5)), scale=0.68)
    ln = N.v("LENGTH", N.v("ADD", mp_d.outputs[0], w_off))
    fall = N.n("ShaderNodeMapRange", {"clamp": True}, Value=ln, From_Min=0.08, From_Max=0.92, To_Min=1.0, To_Max=0.0).outputs[0]
    mp_n = N.n("ShaderNodeMapping", Vector=tc)
    mp_n.inputs["Scale"].default_value = (0.78, 2.0, 2.2)
    ns = N.n("ShaderNodeTexNoise", Vector=mp_n.outputs[0], Scale=2.5, Detail=5.0, Roughness=0.74, Distortion=0.95).outputs[0]
    nr = N.smooth(ns, 0.38, 0.70)
    den_scale = N.val(0.0, "Dens")
    N.set(pv, "Density", N.m("MULTIPLY", N.m("MULTIPLY", fall, nr), den_scale))
    N.n("ShaderNodeOutputMaterial", Volume=pv.outputs[0])
    return m


def make_liquid_finger(name, seed, p_start, dir_vec, length, r_base, r_tip, arch_z, curl_y, mat, parent=None):
    rl = random.Random(seed)
    V, UV, F = [], [], []
    nu, nv = 22, 10
    d = dir_vec.normalized()
    side_v = d.cross(Vector((0, 0, 1)))
    if side_v.length < 0.01:
        side_v = Vector((0, 1, 0))
    side_v.normalize()
    up_v = side_v.cross(d).normalized()
    ph = rl.uniform(0.0, 6.28)
    for iu in range(nu + 1):
        u = iu / nu
        flare = math.sin(u * math.pi) ** 0.52
        rad_w = lerp(r_base, r_tip, u ** 0.72) * (0.52 + 1.12 * flare) * (0.78 + 0.42 * math.sin(u * 13.0 + ph))
        rad_h = rad_w * lerp(0.30, 0.14, u)
        center = p_start + d * (u * length) + up_v * (arch_z * (u ** 1.35) + 0.16 * math.sin(u * 9.0 + ph) * u) + Vector((0, curl_y * math.sin(u * math.pi * 0.85), 0))
        for iv in range(nv):
            th = (iv / nv) * 2 * math.pi
            rib = 1.0 + 0.44 * math.sin(th * 3.0 + u * 8.0 + ph) + 0.26 * math.cos(th * 5.0 - u * 11.0)
            V.append(center + side_v * (math.cos(th) * rad_w * rib) + up_v * (math.sin(th) * rad_h * rib))
            UV.append((u, iv / nv))
    for iu in range(nu):
        for iv in range(nv):
            iv1 = (iv + 1) % nv
            F.append((iu * nv + iv, (iu + 1) * nv + iv, (iu + 1) * nv + iv1, iu * nv + iv1))
    o = mesh_obj(name, V, F, mat, parent, uv=UV)
    o.visible_shadow = False
    return o


def set_E():
    s = reset("E", exposure=-0.42, trans_b=3)
    M = materials()
    lens = 42
    cam = camera(s, lens)
    fr = list(range(412, 644))
    FOG_K.update(k=0.032, start=9.0)
    CAUST.update(scale=1.15)
    sub = build_sub(M, intact=False)
    rx = AX_E.to_track_quat("X", "Z").to_matrix().to_4x4()

    buck = lambda f: 0.08 * ss(415, 424, f) + 0.92 * (ss(425, 440, f) ** 1.35)
    late = lambda f: ss(434, 448, f) + 0.08 * math.sin((f - 448) * 0.8) * math.exp(-max(f - 448, 0) / 6.0) * (f > 448)
    bake_matrix(sub["root"], fr, lambda f: Matrix.Translation(shake(f, 0.14 * math.exp(-max(f - 432, 0) / 7.0) * (f >= 428), 1.0, 1.7)) @ rx @ Matrix.Rotation(math.radians(-18) + 0.08 * ss(425, 470, f) + 0.04 * math.sin(f * 0.03), 4, "X"))
    # Keep collars concentrically locked to rigid intact carbon rims (zero Y-tilt = zero yellow ring spikes!)
    SH = 0.24
    bake_matrix(sub["F"], fr, lambda f: Matrix.Translation((-SH * buck(f), 0, 0)) @ Matrix.Rotation(0.14 * buck(f), 4, "X"))
    bake_matrix(sub["B"], fr, lambda f: Matrix.Translation((SH * buck(f), 0, 0)))

    # Torn 2x2 twill carbon tube: rich dark wet charcoal carbon (zero chalky silver upper neck!)
    cm_ = carbon("CarbonTorn", 0.40, 0.04, bands=None, scale=(14.0, 25.0), coat=0.20, yel=YEL, bump_str=0.40, dark_mul=0.58)
    inner = principled("CarbonInner", (0.015, 0.018, 0.022), 0.08, 0.86, bump=(40, 0.55))
    nt = 360
    r = np.random.default_rng(8)
    th = np.linspace(0, 2 * math.pi, nt + 1)
    jag = r.normal(0, 1, nt)
    jag = np.convolve(np.r_[jag, jag[:3]], np.ones(3) / 3, "same")[:nt]
    jag = np.r_[jag, jag[0]]
    edge = 0.02 + 0.13 * np.sin(3 * th + 0.7) + 0.08 * np.sin(5 * th + 2.0) + 0.05 * np.sin(11 * th) + 0.055 * jag
    edge[-1] = edge[0]
    for side in (0, 1):
        nx = 96
        u = np.linspace(0, 1, nx)
        X = np.array([(TX0 + (e - TX0) * u ** 0.85) if side == 0 else (TX1 + (e - TX1) * u ** 0.85) for e in edge]).T
        T_g = np.tile(th, (nx, 1))
        X, T_g = X.ravel(), T_g.ravel()
        d = np.abs(X - np.tile(edge, nx))
        lip = np.clip(1.0 - d / 0.34, 0, 1) ** 1.6
        fr_ = 0.5 + 0.5 * np.sin(6 * T_g + side * 2) + 0.6 * np.sin(13 * T_g + side)

        def key(amt, opn):
            x, y, z, _w = crumple(X, T_g, amt, side=np.full(len(X), bool(side)), short=2 * SH)
            sg = 1 if side else -1
            x = x + sg * opn * (0.10 + 0.22 * lip * (0.5 + 0.5 * np.sin(3 * T_g + 0.5)))
            rr_v = np.hypot(y, z) + 1e-6
            out_ = lip ** 2 * np.clip(fr_, 0, 2) * 0.26 * opn
            y = y + y / rr_v * out_ + 0.045 * opn * lip * np.sin(17 * T_g)
            z = z + z / rr_v * out_ + 0.045 * opn * lip * np.cos(23 * T_g)
            return np.stack((x, y, z), 1)

        base = np.stack((X, np.cos(T_g), np.sin(T_g)), 1)
        m_w = nt + 1
        F = [(i * m_w + j, i * m_w + j + 1, (i + 1) * m_w + j + 1, (i + 1) * m_w + j) for i in range(nx - 1) for j in range(nt)]
        if side:
            F = [f[::-1] for f in F]
        uv = np.stack(((X - TX0) / (TX1 - TX0), T_g / (2 * math.pi)), 1)
        o = mesh_obj(f"TornTube{side}", base.tolist(), F, cm_, sub["mid"], uv=uv)
        o.data.materials.append(inner)
        so = o.modifiers.new("ply", "SOLIDIFY")
        so.thickness = 0.036
        so.offset = -1
        so.material_offset = 1
        so.use_rim = True
        o.shape_key_add(name="Basis")
        for nm, amt, op in (("Half", 0.5, 0.16), ("Full", 1.0, 1.0)):
            kb = o.shape_key_add(name=nm)
            kb.data.foreach_set("co", key(amt, op).astype(np.float32).ravel())
            kb.slider_min = -1
            kb.slider_max = 2
        kv = lambda f: (buck(f) * 2 if buck(f) < 0.5 else 2 - 2 * buck(f), 0.0 if buck(f) < 0.5 else 2 * buck(f) - 1)
        bake_fc(o.data.shape_keys, 'key_blocks["Half"].value', None, fr, [kv(f)[0] for f in fr])
        bake_fc(o.data.shape_keys, 'key_blocks["Full"].value', None, fr, [kv(f)[1] for f in fr])

        # 280 flat jagged delaminated carbon laminate flaps rooted right on the jagged tear lip (NOT porcupine wires!)
        Kf = key(1.0, 1.0)
        rng2 = np.random.default_rng(20 + side)
        V0, V1, FF = [], [], []
        li = (nx - 1) * m_w
        for _q in range(280):
            j = rng2.integers(0, nt)
            p = Vector(Kf[li + j])
            bk = Vector(Kf[li + j - 6 * m_w])
            d0 = (p - bk).normalized()
            L_f = 0.14 + 0.34 * rng2.random() ** 1.6
            cu = Vector(rng2.normal(0, 1, 3)) * 0.72
            pts = [p + d0 * L_f * t + cu * L_f * t * t for t in np.linspace(0, 1, 6)]
            wd = 0.012 + 0.024 * rng2.random()
            a_v, f_ = ribbon_splinter_geo(pts, wd, 0.004, lambda t: 1.0 - 0.85 * t, off=len(V1))
            V1 += a_v
            FF += f_
            V0 += [Vector(base[li + j]) * 0.985] * len(a_v)
        o2 = mesh_obj(f"Fray{side}", [tuple(v) for v in V0], FF, principled(f"Fibre{side}", (0.026, 0.032, 0.040), 0.08, 0.58, caus=0.10), sub["mid"])
        o2.shape_key_add(name="Basis")
        kb = o2.shape_key_add(name="Out")
        kb.data.foreach_set("co", np.array([tuple(v) for v in V1], np.float32).ravel())
        bake_fc(o2.data.shape_keys, 'key_blocks["Out"].value', None, fr, [kv(f)[1] for f in fr])
        hide_outside(o2, 426, 700)

    # 5 dark gunmetal internal I-beam ribs (2 crushed, 3 snapped & twisted asymmetrically) + 4 conduits
    rib_gun = principled("RibGunmetal", (0.44, 0.46, 0.48), 0.96, 0.28, caus=0.18, noise_rough=0.06)
    for i, (x, amt, gap, tilt, sh, sc) in enumerate((
        (-1.12, 1, 0, (0, 0, 0), (0, 0, 0), 0.88),
        (1.02, 1, 0, (0, 0, 0), (0, 0, 0), 0.88),
        (-0.42, 0, 0.9, (0.35, 0.55, 0.15), (-0.02, 0.10, 0.18), 0.72),
        (0.10, 0, 1.3, (-0.28, -0.40, 0.85), (0.04, -0.08, -0.14), 0.68),
        (0.50, 0, 0.6, (0.18, 0.65, -0.50), (0.08, 0.14, -0.08), 0.64),
    )):
        n_r = 128
        prof = [(-0.042, 0.94), (-0.042, 0.90), (-0.012, 0.895), (-0.012, 0.82), (-0.038, 0.815), (-0.038, 0.78), (0.038, 0.78), (0.038, 0.815), (0.012, 0.82), (0.012, 0.895), (0.042, 0.90), (0.042, 0.94)]
        m_p = len(prof)
        V, V1, F = [], [], []
        for a_i in range(n_r + 1):
            t = 2 * math.pi * a_i / n_r
            for px, pr_ in prof:
                pr_ -= 0.03
                V.append((x + px, pr_ * math.cos(t), pr_ * math.sin(t)))
                if amt:
                    q = crumple(np.array([x]), np.array([t]), 1.0, side=np.array([x > 0]), short=2 * SH)
                    k = pr_ / 0.94 * 0.90
                    V1.append((float(q[0][0]) + px, float(q[1][0]) * k, float(q[2][0]) * k))
                else:
                    t2 = gap / 2 + (2 * math.pi - gap) * a_i / n_r
                    e = abs(a_i / n_r - 0.5) * 2
                    k = pr_ * sc * (1 + 0.22 * e ** 3 + 0.08 * math.sin(3 * t2 + i))
                    vv = Vector((px + 0.28 * e ** 3 * (1 if a_i > n_r / 2 else -1), k * math.cos(t2 + i * 2.1), k * 0.84 * math.sin(t2 + i * 2.1)))
                    vv = Matrix.Rotation(tilt[2] * 0.4, 3, "X") @ Matrix.Rotation(tilt[1], 3, "Y") @ Matrix.Rotation(tilt[0], 3, "Z") @ vv
                    V1.append(vv + Vector((x * 0.55 + sh[0], sh[1], sh[2])))
        for a_i in range(n_r):
            for q in range(m_p):
                F.append((a_i * m_p + q, (a_i + 1) * m_p + q, (a_i + 1) * m_p + (q + 1) % m_p, a_i * m_p + (q + 1) % m_p))
        o = mesh_obj(f"InnerRib{i}", V, F, rib_gun if i > 1 else M["steel"], sub["mid"], angle=0.6)
        o.shape_key_add(name="Basis")
        kb = o.shape_key_add(name="Bent")
        kb.slider_max = 1.5
        kb.data.foreach_set("co", np.array([tuple(v) for v in V1], np.float32).ravel())
        bake_fc(o.data.shape_keys, 'key_blocks["Bent"].value', None, fr, [ss(424 + i * 0.8, 438 + i, f) + 0.04 * math.sin((f - 438) * 0.9) * math.exp(-abs(f - 438) / 6.0) * (f > 438) for f in fr])

    for ci, th_c in enumerate((0.45, 1.35, 2.15, 2.85)):
        pts = [(lerp(-1.45, 1.45, u), math.cos(th_c + 0.1 * math.sin(u * 8)) * 0.68, math.sin(th_c + 0.1 * math.sin(u * 8)) * 0.68) for u in np.linspace(0, 1, 18)]
        tube(f"Conduit_{ci}", pts, 0.020, M["copper"] if ci % 2 == 0 else M["steel"], sub["mid"], 8)

    # Fast crisp Fresnel GN bubble fields (subdiv>=2/3 — ZERO hex, ZERO giant crystal marbles!)
    bub = bubble_fast("Bubble", (0.86, 0.97, 1.0), edge=0.72, alpha=0.60)
    fo = principled("MicroFoam", (0.90, 0.98, 1.0), 0.0, 0.34, emis=((0.62, 0.92, 1.0), 0.48))
    ib3, ib2, iff = ico("Ico3", 3, bub), ico("Ico2", 2, bub), ico("Foam2", 2, fo)
    shc = carbon("ShardCarbon", 0.48, 0.16, scale=(14, 24), coat=0.14, dark_mul=0.65)
    T0 = 428
    tb = lambda f: 1.9 * (1.0 - math.exp(-max(f - T0, 0) / FPS / 1.1))
    for nm, n_b, me, rad, sp, life in (("BurstB", 780, ib2, (0.008, 0.036), 2.4, 1.9), ("BurstF", 3400, iff, (0.004, 0.013), 2.8, 1.9)):
        t_a = r.random(n_b) * 6.28
        x_a = (r.random(n_b) - 0.45) * 2.1
        o_a = np.c_[x_a, 0.8 * np.cos(t_a), 0.8 * np.sin(t_a)]
        v_a = np.c_[r.normal(0, 0.6, n_b), np.cos(t_a) * sp * (0.25 + r.random(n_b)), np.sin(t_a) * sp * (0.25 + r.random(n_b))]
        w_m = np.array(rx.to_3x3())
        e = lib.emitter(nm, o_a @ w_m.T, v_a @ w_m.T + np.array((0, 0, 0.5)), rad[0] * (rad[1] / rad[0]) ** (r.random(n_b) ** 2), me, fr, tb, 0.02, grow=(r.random(n_b) * 0.25, life))
        hide_outside(e, T0, 620)
    for i in (1, 2, 3):
        n_s = 14
        t_s = r.random(n_s) * 6.28
        w_m = np.array(rx.to_3x3())
        v_s = np.c_[r.normal(0, 0.5, n_s), np.cos(t_s) * (1 + r.random(n_s) * 2), np.sin(t_s) * (1 + r.random(n_s) * 2)]
        e = lib.emitter(f"DebS{i}", np.c_[(r.random(n_s) - 0.5) * 0.8, 0.8 * np.cos(t_s), 0.8 * np.sin(t_s)] @ w_m.T, v_s @ w_m.T, 0.03 * 3.8 ** (r.random(n_s) ** 1.5), shard_mesh(shc, i), fr, tb, 0.0, spin=True, grow=(0 * t_s, 5.0))
        hide_outside(e, T0, 640)
    tf = lambda f: f / FPS
    for nm, n_f, bx, rad, sp, me, ctr in (
        ("FieldFar", 780, (9, 6, 9), (0.011, 0.038), 2.2, ib2, (0, 5, 0)),
        ("FieldFoam", 2800, (6, 7, 8), (0.005, 0.014), 2.6, iff, (0, 0, 0)),
        ("FieldNear", 80, (3.5, 2, 5.5), (0.009, 0.026), 2.8, ib3, (0, -3.2, 0)),
    ):
        Pf = (2 * r.random((n_f, 3)) - 1) * np.array(bx)
        gf = empty(nm + "G")
        gf.location = ctr
        lib.emitter(nm, Pf, np.c_[0 * Pf[:, 0] + 0.18, 0 * Pf[:, 0], sp * (0.7 + 0.6 * r.random(n_f))], rad[0] * (rad[1] / rad[0]) ** (r.random(n_f) ** 2.4), me, fr, tf, 0.03, (tuple(-a for a in bx), bx), parent=gf)

    # Optional future hook for Mantaflow FLIP .npz (kept hidden when sculptural crowns run)
    wm = bpy.data.meshes.new("WaterMesh")
    wm.materials.append(glass("WaterWall", 1.333, (0.78, 0.96, 1.0), edge=0.45, foam=(2.6, 0.56, 0.74, 0.85)))
    wo = link(bpy.data.objects.new("WATER", wm))
    wo.hide_render = True

    # ---- SCULPTURAL ANIMATED MULTI-LAYER AERATED WHITEWATER CROWNS (beats glassy FLIP blobs & sphere edges!)
    wc_mat = water_crown_mat()
    af_mat = aerofoam_vol_mat()
    crown_root = empty("WaterCrowns")
    # Slam timing: tucked in tight at f=466, half-erupting at f=480, full roaring wall f=520..610!
    cr_sc = lambda f: 0.02 + 0.48 * ss(462, 488, f) + 0.62 * ss(488, 535, f) + 0.18 * ss(535, 600, f)
    for c_i in range(3):
        bake_fc(crown_root, "scale", c_i, fr, [cr_sc(f) for f in fr])
    hide_outside(crown_root, 464, 640)
    rng_f = random.Random(55101)
    for side in (-1.0, 1.0):
        clusters = (
            [(-0.08, 0.56, 1.5, 3.6), (0.28, 0.86, 1.1, 2.7), (-0.48, -0.14, 1.2, 2.9)]
            if side < 0
            else [(-0.24, 0.28, 1.4, 3.5), (0.32, 0.70, 0.9, 2.3), (-0.54, -0.22, 1.0, 2.5)]
        )
        for i in range(34):
            emin, emax, lmin, lmax = clusters[0 if i < 18 else (1 if i < 27 else 2)]
            dv = Vector((side * 1.0, rng_f.uniform(-0.76, 0.14), rng_f.uniform(emin, emax)))
            p0 = Vector((side * rng_f.uniform(0.30, 0.52), rng_f.uniform(-0.46, 0.12), rng_f.uniform(-0.26, 0.26)))
            make_liquid_finger(
                f"LiquidJet3D_{'L' if side < 0 else 'R'}_{i:02d}", 2000 + i * 37 + (0 if side < 0 else 900),
                p0, dv, rng_f.uniform(lmin, lmax), rng_f.uniform(0.14, 0.30), rng_f.uniform(0.010, 0.028),
                rng_f.uniform(-0.32, 0.62), rng_f.uniform(-0.56, -0.10), wc_mat, crown_root,
            )
        for j in range(6):
            p0 = Vector((side * rng_f.uniform(0.28, 0.44), rng_f.uniform(-0.54, -0.34), rng_f.uniform(-0.26, 0.28)))
            dv = Vector((side * 0.80, -0.58, rng_f.uniform(-0.38, 0.56)))
            make_liquid_finger(
                f"LiquidCrestFwd_{'L' if side < 0 else 'R'}_{j}", 4100 + j * 29 + (0 if side < 0 else 200),
                p0, dv, rng_f.uniform(0.65, 1.32), rng_f.uniform(0.09, 0.17), rng_f.uniform(0.010, 0.026),
                rng_f.uniform(-0.22, 0.38), rng_f.uniform(-0.28, -0.06), wc_mat, crown_root,
            )
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 2.18, -0.10, 0.18))
        af = bpy.context.active_object
        af.name = f"AeroFoamVol_{'L' if side < 0 else 'R'}"
        af.scale = (3.8, 2.0, 2.2)
        bpy.ops.object.transform_apply(scale=True)
        af.data.materials.append(af_mat)
        af.visible_shadow = False
        af.parent = crown_root
    bake_node(ensure_nt(af_mat), "Dens", fr, lambda f: 12.5 * ss(468, 520, f) * (1.0 - 0.35 * ss(595, 638, f)))

    # Dense crown spray droplets riding the slamming walls (fast crisp micro-droplets, ZERO giant marbles!)
    for nm, n_c, me, rad in (("CrownD", 820, ico("Drop3", 2, bubble_fast("Drop", (0.92, 0.98, 1.0), edge=0.78, alpha=0.64)), (0.007, 0.028)), ("CrownF", 5400, iff, (0.004, 0.013))):
        a_c = r.random(n_c) * 6.28
        sx = np.where(r.random(n_c) < 0.5, -1, 1)
        R0 = 0.65 + 0.7 * r.random(n_c)
        o_c = np.c_[sx * (0.30 + 1.2 * r.random(n_c) ** 1.4), 0.0 + 0.65 * np.cos(a_c) * R0, 1.05 * np.sin(a_c) * R0 + (r.random(n_c) - 0.5) * 1.1]
        d_c = np.c_[sx * 0.45 + r.normal(0, 0.3, n_c), np.cos(a_c) * 0.65 + r.normal(0, 0.25, n_c), np.sin(a_c) * 0.72 + r.normal(0, 0.3, n_c)]
        tw = lambda f: max(0.0, (f - 468) / FPS) if f < 516 else 48 / FPS + (f - 516) / FPS * 0.45
        e = lib.emitter(nm, o_c, d_c * (0.6 + 1.3 * r.random((n_c, 1))), rad[0] * (rad[1] / rad[0]) ** (r.random(n_c) ** 2.2), me, fr, tw, 0.014, grow=(r.random(n_c) * 1.2, 1.6))
        hide_outside(e, 468, 640)

    # ---- Adiabatic plasma flash (peaks right at f=565..569! Sun dims 40% during peak!)
    fl = lambda f: (ss(558, 564.5, f) if f <= 569 else math.exp(-(f - 569) / 6.0)) if f > 555 else 0.0
    pm, Np = new_mat("Plasma")
    tc = Np.n("ShaderNodeTexCoord").outputs["Object"]
    lw = Np.n("ShaderNodeLayerWeight", Blend=0.48).outputs["Facing"]
    ep = Np.val(0.0, "E")
    nn_p = Np.n("ShaderNodeTexNoise", Vector=tc, Scale=3.2, Detail=6.0, Distortion=1.2).outputs[0]
    core_p = Np.m("POWER", Np.m("SUBTRACT", 1.0, lw), 2.1)
    al = Np.m("MULTIPLY", Np.m("MULTIPLY", core_p, Np.smooth(nn_p, 0.24, 0.62)), 1.7, clampit=True)
    finish(pm, Np, Np.n("ShaderNodeMixShader", _0=al, _1=Np.n("ShaderNodeBsdfTransparent"), _2=Np.n("ShaderNodeEmission", _0=Np.mix(core_p, (1.0, 0.34, 0.02), (1.0, 0.94, 0.72)), _1=ep)), fog=False)
    bake_node(ensure_nt(pm), "E", fr, lambda f: 52.0 * fl(f) + 0.01)
    G = empty("Core")
    G.location = (0, -0.58, 0.0)
    pg = ico("PlasmaI", 5, pm)
    for v in pg.vertices:
        d = v.co.normalized()
        v.co = d * (0.52 + 0.72 * max(0, noise.noise(d * 2.6 + Vector((3, 1, 2)))) + 0.34 * abs(noise.noise(d * 6.0)) + 0.55 * max(0, noise.noise(d * 1.4 + Vector((9, 2, 0)))))
    po = link(bpy.data.objects.new("Plasma", pg), G)
    for i in range(3):
        bake_fc(po, "scale", i, fr, [(0.04 + (0.22, 0.19, 0.28)[i] * fl(f)) * (1 + 0.05 * math.sin(f * 2 + i)) for f in fr])
    bake_fc(po, "rotation_euler", 2, fr, [f * 0.21 for f in fr])
    hide_outside(po, 557, 592)
    po.visible_shadow = False

    sp_m = emission("Spark", (1.0, 0.72, 0.24), 22.0)
    Vs, Fs = [], []
    for _i in range(60):
        d = Vector(r.normal(0, 1, 3)).normalized()
        a_s = d * (0.14 + 0.24 * r.random())
        b_s = d * (0.40 + 0.76 * r.random() ** 1.45)
        q, f_ = tube_geo([a_s, a_s.lerp(b_s, 0.5) + Vector(r.normal(0, 0.022, 3)), b_s], 0.0028, 6, lambda t: 1.0 - 0.90 * t, off=len(Vs))
        Vs += q
        Fs += f_
    qo = mesh_obj("Sparks", Vs, Fs, sp_m, G)
    qo.visible_shadow = False
    for i in range(3):
        bake_fc(qo, "scale", i, fr, [0.2 + 1.25 * (1.0 - math.exp(-max(f - 560, 0) / 5.0)) for f in fr])
    hide_outside(qo, 560, 584)

    for loc, pw, rr in (((0, -0.32, 0), 2100, 0.14), ((0.1, -0.95, 0.15), 720, 0.20), ((-0.1, 0.85, -0.1), 540, 0.20)):
        lp_o = point(loc, 0, (1.0, 0.72, 0.34), rr, "FlashL")
        bake_fc(lp_o.data, "energy", None, fr, [pw * fl(f) for f in fr])

    def cm(f):
        a = ss(414, 470, f)
        b = ss(478, 565, f)
        c = ss(570, 600, f)
        D = lerp(10.8, 9.2, a) - 1.4 * b + 0.8 * c
        az = lerp(-0.28, 0.04, a) + 0.16 * b
        el = lerp(0.12, 0.04, a)
        hit = 0.09 * math.exp(-max(f - 429, 0) / 7.0) * (f >= 428) + 0.08 * math.exp(-max(f - 500, 0) / 8.0) * (f >= 498) + 0.09 * math.exp(-max(f - 565, 0) / 6.0) * (f >= 564)
        tg = Vector((0, 0, lerp(0.18, 0.0, a))) + shake(f, hit + 0.015, 7.0, 1.3)
        return look(tg + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * D, tg, roll=lerp(0.05, -0.02, a) + 0.04 * b)

    bake_matrix(cam, fr, cm)
    make_world(s, strength=0.86)
    bake_env(s, fr, cm, tfn=lambda f: f / FPS * 1.5)
    bake_mats(fr, lambda f: f / FPS * 1.2)
    dim = lambda f: 1.0 - 0.40 * fl(f)
    for l_o, en in (
        (sun(CAUST["dir"], 3.6, (1.0, 0.98, 0.94)), 3.6),
        (sun((0.8, -0.35, 0.15), 1.35, (0.48, 0.88, 1.0), 0.35, "Rim"), 1.35),
        (sun((-0.1, -1.0, -0.3), 1.0, (0.55, 0.90, 1.0), 0.8, "Fill"), 1.0),
    ):
        bake_fc(l_o.data, "energy", None, fr, [en * dim(f) for f in fr])
    # Tight dome key aimed strictly at upper titanium dome tip (never blasts carbon wall!)
    area((-1.8, -3.6, 5.6), (0.85, -0.10, 3.25), (2.0, 1.6), 380, (1.0, 0.99, 0.97), "DomeKey", spread_deg=22.0)

    curtain(cam, lens, [f for f in fr if f > 590], (ib2, iff, shc))
    compositor(s, fr, lambda f: 0.42 * fl(f), fog=0.18, thr=2.8)
    return s


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1 :]
    which, out = argv[0], os.path.abspath(argv[1])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    s = globals()[f"set_{which}"]()
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    print(f"BUILT {which} {len(bpy.data.objects)} objects -> {os.path.basename(out)}", flush=True)
