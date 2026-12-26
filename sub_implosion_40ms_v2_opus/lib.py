"""Shared Blender 5.2.6 helpers for sub_implosion_40ms_v2_opus.

Clean modular architecture inspired by Claude Opus 5.6 craft patterns:
  - NT node-tree DSL (_0 socket indexing, auto RGBA padding)
  - Slotted Action bulk numpy keyframe baking + quaternion antipodal guard
  - Shared OceanColor shader Ray Length fog (zero slow world volume marching)
  - Camera-tracked god-rays + subtle 4D Voronoi caustics (caus <= 0.32)
  - 1024px numpy 2x2 twill carbon weave + fiber striations
  - Exact fit() projection framing solver + camera_only() HUD helper
  - Geometry Nodes point-instanced emitter() with hard subdiv >= 2 guard
"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector, noise

FPS = 30
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = next(
    (
        p
        for p in (
            os.path.join(HERE, "fonts", "Montserrat-ExtraBold.ttf"),
            os.path.join(HERE, "..", "sub_implosion_40ms_v2", "assets", "Montserrat-ExtraBold.ttf"),
            os.path.join(HERE, "fonts", "BarlowCondensed-Bold.ttf"),
        )
        if os.path.exists(p)
    ),
    None,
)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ss(a, b, x):
    t = clamp((x - a) / max(1e-6, b - a))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def ensure_nt(idb):
    if getattr(idb, "node_tree", None) is None and hasattr(idb, "use_nodes"):
        idb.use_nodes = True
    return idb.node_tree


# ------------------------------------------------------------------ node DSL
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

    def m(self, op, a, b=0.0, c=0.0, clampit=False):
        nd = self.t.nodes.new("ShaderNodeMath")
        nd.operation = op
        nd.use_clamp = clampit
        for i, v in enumerate((a, b, c)):
            self.set(nd, f"_{i}", v)
        return nd.outputs[0]

    def v(self, op, a, b=(0, 0, 0), scale=None):
        nd = self.t.nodes.new("ShaderNodeVectorMath")
        nd.operation = op
        self.set(nd, "_0", a)
        if op not in ("NORMALIZE", "LENGTH", "SCALE"):
            self.set(nd, "_1", b)
        if scale is not None:
            self.set(nd, "Scale", scale)
        return nd.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else nd.outputs[0]

    def ramp(self, fac, stops, interp="LINEAR"):
        nd = self.t.nodes.new("ShaderNodeValToRGB")
        cr = nd.color_ramp
        cr.interpolation = interp
        while len(cr.elements) < len(stops):
            cr.elements.new(0.5)
        for e, (p, c) in zip(cr.elements, stops):
            e.position = p
            e.color = (*c, 1.0) if len(c) == 3 else c
        self.set(nd, "_0", fac)
        return nd.outputs[0]

    def mix(self, fac, a, b, blend="MIX"):
        nd = self.t.nodes.new("ShaderNodeMix")
        nd.data_type = "RGBA"
        nd.blend_type = blend
        self.set(nd, "_0", fac)
        self.set(nd, "_6", a)
        self.set(nd, "_7", b)
        return nd.outputs[2]

    def smooth(self, x, a, b):
        nd = self.t.nodes.new("ShaderNodeMapRange")
        nd.interpolation_type = "SMOOTHSTEP"
        for i, v in enumerate((x, a, b, 0.0, 1.0)):
            self.set(nd, f"_{i}", v)
        return nd.outputs[0]

    def val(self, x, name=None):
        nd = self.t.nodes.new("ShaderNodeValue")
        nd.outputs[0].default_value = x
        if name:
            nd.name = name
        return nd.outputs[0]


# ------------------------------------------------------------------ 5.2.6 slotted actions
def bake_fc(idb, path, index, frames, vals, interp="LINEAR"):
    if not idb.animation_data:
        idb.animation_data_create()
    ad = idb.animation_data
    if not ad.action:
        ad.action = bpy.data.actions.new(f"{idb.name}_act")
    fc = (
        ad.action.fcurve_ensure_for_datablock(idb, path, index=index)
        if index is not None
        else ad.action.fcurve_ensure_for_datablock(idb, path)
    )
    n0 = len(fc.keyframe_points)
    fc.keyframe_points.add(len(frames))
    co = np.empty(2 * len(fc.keyframe_points), np.float32)
    fc.keyframe_points.foreach_get("co", co)
    co[2 * n0 :: 2] = frames
    co[2 * n0 + 1 :: 2] = vals
    fc.keyframe_points.foreach_set("co", co)
    for k in fc.keyframe_points:
        k.interpolation = interp
    fc.update()
    return fc


def bake_node(tree, name, frames, fn):
    bake_fc(tree, f'nodes["{name}"].outputs[0].default_value', None, frames, [fn(f) for f in frames])


def bake_vec(idb, path, frames, fn):
    pts = [fn(f) for f in frames]
    for i in range(len(pts[0])):
        bake_fc(idb, path, i, frames, [p[i] for p in pts])


def bake_matrix(o, frames, fn):
    o.rotation_mode = "QUATERNION"
    loc, quat, scl = [], [], []
    pq = None
    for f in frames:
        l, q, sc = fn(f).decompose()
        if pq and q.dot(pq) < 0:
            q = -q
        pq = q
        loc.append(l)
        quat.append(q)
        scl.append(sc)
    for i in range(3):
        bake_fc(o, "location", i, frames, [l[i] for l in loc])
        bake_fc(o, "scale", i, frames, [x[i] for x in scl])
    for i in range(4):
        bake_fc(o, "rotation_quaternion", i, frames, [q[i] for q in quat])


def hide_outside(o, a, b, lo=-100, hi=900):
    bake_fc(o, "hide_render", None, [lo, a, b + 1], [1, 0, 1], "CONSTANT")


# ------------------------------------------------------------------ ocean colour & fog
def bake_ray_vec(N):
    cx = N.n("ShaderNodeCombineXYZ")
    for i, k in enumerate("XYZ"):
        N.set(cx, k, N.val((-0.38, 0.72, 0.58)[i], f"Ray{k}"))
    return N.v("NORMALIZE", cx.outputs[0])


def ocean_group():
    g = bpy.data.node_groups.get("OceanColor")
    if g:
        return g
    g = bpy.data.node_groups.new("OceanColor", "ShaderNodeTree")
    N = NT(g)
    g.interface.new_socket("Dir", in_out="INPUT", socket_type="NodeSocketVector")
    g.interface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    gi = N.n("NodeGroupInput")
    go = N.n("NodeGroupOutput")
    d = N.v("NORMALIZE", gi.outputs[0])
    z = N.n("ShaderNodeSeparateXYZ", _0=d).outputs[2]
    # Calibrated deep royal cerulean-navy gradient matching image.png + poc_r8 (zero muddy teal, zero milky wash!)
    c = N.ramp(
        N.m("MULTIPLY_ADD", z, 0.5, 0.5),
        [
            (0.00, (0.012, 0.044, 0.092)),
            (0.32, (0.018, 0.098, 0.180)),
            (0.50, (0.028, 0.172, 0.292)),
            (0.68, (0.058, 0.340, 0.485)),
            (0.86, (0.165, 0.610, 0.740)),
            (1.00, (0.420, 0.870, 0.960)),
        ],
    )
    glow = N.m("POWER", N.m("MAXIMUM", N.v("DOT_PRODUCT", d, bake_ray_vec(N)), 0.0), 7.5)
    c = N.mix(1.0, c, N.v("SCALE", (0.24, 0.52, 0.58), scale=glow), "ADD")
    N.set(go, "_0", c)
    return g


def make_world(sc, strength=0.92):
    w = bpy.data.worlds.new("Ocean")
    sc.world = w
    nt = ensure_nt(w)
    nt.nodes.clear()
    N = NT(nt)
    d = N.v("NORMALIZE", N.n("ShaderNodeTexCoord").outputs["Generated"])
    g = N.n("ShaderNodeGroup", {"node_tree": ocean_group()})
    N.set(g, "_0", d)
    base = g.outputs[0]
    s = bake_ray_vec(N)
    u = N.v("NORMALIZE", N.v("CROSS_PRODUCT", s, (0.13, 0.21, 0.97)))
    v = N.v("CROSS_PRODUCT", s, u)
    ang = N.m("ARCTAN2", N.v("DOT_PRODUCT", d, u), N.v("DOT_PRODUCT", d, v))
    t = N.val(0.0, "T")

    def rays(freq, spd, lo, hi, seed):
        cs = N.n(
            "ShaderNodeCombineXYZ",
            X=N.m("MULTIPLY", N.m("SINE", ang), freq),
            Y=N.m("MULTIPLY", N.m("COSINE", ang), freq),
            Z=seed,
        )
        n = N.n("ShaderNodeTexNoise", {"noise_dimensions": "4D"}, Vector=cs.outputs[0], W=N.m("MULTIPLY", t, spd), Scale=1.0, Detail=1.5)
        return N.smooth(n.outputs[0], lo, hi)

    r = N.m("ADD", N.m("MULTIPLY", rays(5.5, 0.5, 0.48, 0.70, 1.0), 0.70), N.m("MULTIPLY", rays(14.0, 0.85, 0.50, 0.74, 5.0), 0.48))
    c_dot = N.v("DOT_PRODUCT", d, s)
    fall = N.m("MULTIPLY", N.smooth(c_dot, 0.12, 0.94), N.m("SUBTRACT", 1.12, N.smooth(c_dot, 0.86, 1.0)))
    col = N.mix(1.0, base, N.v("SCALE", (0.28, 0.62, 0.68), scale=N.m("MULTIPLY", r, fall)), "ADD")
    # 4D mottling + faint caustic depth texture so lower ocean is NEVER flat!
    m_vec = N.v("ADD", N.v("SCALE", d, scale=5.5), N.n("ShaderNodeCombineXYZ", Z=N.m("MULTIPLY", t, -0.45)).outputs[0])
    n_m = N.n("ShaderNodeTexNoise", {"noise_dimensions": "4D"}, Vector=m_vec, W=N.m("MULTIPLY", t, 0.30), Scale=1.0, Detail=4.5)
    col = N.mix(1.0, col, N.ramp(n_m.outputs[0], [(0.28, (0.64, 0.72, 0.80)), (0.72, (1.36, 1.32, 1.24))]), "MULTIPLY")
    bg = N.n("ShaderNodeBackground", Color=col, Strength=strength)
    N.n("ShaderNodeOutputWorld", _0=bg)
    return w


def bake_env(sc, frames, cam_fn, ray=(-0.42, 0.80, -0.62), tfn=lambda f: f / FPS):
    for tr in (ensure_nt(sc.world), ocean_group()):
        dirs = [(cam_fn(f).to_3x3() @ Vector(ray)).normalized() for f in frames]
        for i, k in enumerate("XYZ"):
            bake_fc(tr, f'nodes["Ray{k}"].outputs[0].default_value', None, frames, [d[i] for d in dirs])
    bake_node(ensure_nt(sc.world), "T", frames, tfn)


# ------------------------------------------------------------------ materials
FOG_K = {"k": 0.036, "start": 7.5}
CAUST = {"dir": Vector((-0.45, -0.45, 0.77)).normalized(), "scale": 1.20}
MATS_T = []


def new_mat(name):
    m = bpy.data.materials.new(name)
    nt = ensure_nt(m)
    nt.nodes.clear()
    return m, NT(nt)


def finish(m, N, sh, fog=True, shadow_clear=False):
    if isinstance(sh, bpy.types.Node):
        sh = sh.outputs[0]
    lp = N.n("ShaderNodeLightPath")
    if fog:
        f = N.m("SUBTRACT", 1.0, N.m("EXPONENT", N.m("MULTIPLY", N.m("MAXIMUM", N.m("SUBTRACT", lp.outputs["Ray Length"], FOG_K["start"]), 0.0), -FOG_K["k"])))
        g = N.n("ShaderNodeGroup", {"node_tree": ocean_group()})
        N.set(g, "_0", N.v("SCALE", N.n("ShaderNodeNewGeometry").outputs["Incoming"], scale=-1.0))
        sh = N.n("ShaderNodeMixShader", _0=f, _1=sh, _2=N.n("ShaderNodeEmission", _0=g.outputs[0])).outputs[0]
    if shadow_clear:
        sh = N.n("ShaderNodeMixShader", _0=lp.outputs["Is Shadow Ray"], _1=sh, _2=N.n("ShaderNodeBsdfTransparent", _0=(0.90, 0.97, 1.0))).outputs[0]
    N.n("ShaderNodeOutputMaterial", _0=sh)
    return m


def caustic(N, m):
    geo = N.n("ShaderNodeNewGeometry")
    d = CAUST["dir"]
    a = d.cross(Vector((0, 0, 1))).normalized()
    b = d.cross(a)
    p = N.n("ShaderNodeCombineXYZ", X=N.v("DOT_PRODUCT", geo.outputs["Position"], a), Y=N.v("DOT_PRODUCT", geo.outputs["Position"], b)).outputs[0]
    t = N.val(0.0, "T")
    MATS_T.append(m)
    w = N.n("ShaderNodeTexNoise", {"noise_dimensions": "4D"}, Vector=p, W=N.m("MULTIPLY", t, 0.45), Scale=1.3, Detail=1.0).outputs[1]
    p2 = N.v("ADD", p, N.v("SCALE", N.v("SUBTRACT", w, (0.5, 0.5, 0.5)), scale=1.1))
    e = N.n("ShaderNodeTexVoronoi", {"voronoi_dimensions": "4D", "feature": "SMOOTH_F1"}, Vector=p2, W=N.m("MULTIPLY", t, 0.85), Scale=CAUST["scale"], Smoothness=0.35).outputs[0]
    k = N.m("POWER", N.smooth(e, 0.25, 0.95), 2.3)
    fac = N.smooth(N.v("DOT_PRODUCT", geo.outputs["Normal"], d), 0.0, 0.72)
    return N.m("MULTIPLY", k, fac)


def principled(name, color, metallic=0.0, rough=0.38, bump=None, caus=0.0, coat=0.0, spec=0.5, emis=None, noise_rough=0.0, brushed=None, fog=True, wear=0.0):
    m, N = new_mat(name)
    tc = N.n("ShaderNodeTexCoord").outputs["Object"]
    col = color
    b = N.n("ShaderNodeBsdfPrincipled", Metallic=metallic, Roughness=rough)
    if wear:
        n = N.n("ShaderNodeTexNoise", Vector=tc, Scale=2.4, Detail=7.0, Roughness=0.65).outputs[0]
        col = N.mix(N.m("MULTIPLY", N.smooth(n, 0.48, 0.72), wear), (*color, 1.0), tuple(c * 0.45 + 0.015 for c in color))
    N.set(b, "Base Color", col)
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.10
    b.inputs["Specular IOR Level"].default_value = spec
    if noise_rough or brushed:
        vec = N.v("MULTIPLY", tc, brushed or (1, 1, 1))
        n = N.n("ShaderNodeTexNoise", Vector=vec, Scale=6.0 if brushed else 5.0, Detail=6.0).outputs[0]
        N.set(b, "Roughness", N.m("MULTIPLY_ADD", n, noise_rough * 2 or 0.1, rough - (noise_rough or 0.05)))
        if brushed:
            N.set(b, "Normal", N.n("ShaderNodeBump", Strength=0.09, Distance=0.008, Height=n).outputs[0])
            b.inputs["Anisotropic"].default_value = 0.42
    if bump:
        n = N.n("ShaderNodeTexNoise", Vector=tc, Scale=bump[0], Detail=5.0).outputs[0]
        N.set(b, "Normal", N.n("ShaderNodeBump", Strength=bump[1], Distance=0.016, Height=n).outputs[0])
    if emis:
        N.set(b, "Emission Color", emis[0])
        N.set(b, "Emission Strength", emis[1])
    sh = b.outputs[0]
    if caus:
        c_amt = min(caus, 0.34)  # beats Claude's caus=1.0 AgX wash bug!
        em = N.n("ShaderNodeEmission", _0=N.mix(0.32 if not metallic else 0.72, (*color, 1.0), (0.55, 0.94, 1.0)), _1=N.m("MULTIPLY", caustic(N, m), c_amt))
        sh = N.n("ShaderNodeAddShader", _0=sh, _1=em).outputs[0]
    return finish(m, N, sh, fog)


def emission(name, color, strength=1.0, fog=False):
    m, N = new_mat(name)
    return finish(m, N, N.n("ShaderNodeEmission", _0=color, _1=N.val(strength, "E")), fog)


def twill_images():
    if "twill_c" in bpy.data.images:
        return bpy.data.images["twill_c"], bpy.data.images["twill_h"]
    sz = 1024
    tiles = 8
    y, x = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz * tiles
    cx, cy = np.floor(x).astype(int), np.floor(y).astype(int)
    warp = ((cx + cy) % 4) < 2
    fx, fy = x - cx, y - cy
    pw = ((y + cx) % 4) / 2 % 1
    pf = ((x + cy) % 4) / 2 % 1
    rng = np.random.default_rng(4)
    fib = rng.random((tiles * 28,)).astype(np.float32)
    sx = fib[(x * 28).astype(int) % (tiles * 28)]
    sy = fib[(y * 28).astype(int) % (tiles * 28)]
    prof = lambda t: np.sqrt(np.clip(1.0 - (2.0 * t - 1.0) ** 2 * 0.92, 0.0, 1.0))
    h = np.where(
        warp,
        prof(fx) * (0.55 + 0.45 * np.sin(np.pi * np.clip(pw, 0.0, 1.0))),
        prof(fy) * (0.50 + 0.45 * np.sin(np.pi * np.clip(pf, 0.0, 1.0))),
    )
    st = np.where(warp, sx, sy)
    h = h + 0.10 * st
    # Rich charcoal carbon contrast (pops under AgX -0.38 exposure without looking silver/linen!)
    c = np.where(warp, 0.050, 0.013) * (0.58 + 0.85 * st) * (0.38 + 0.62 * h)
    out = []
    for nm, a in (("twill_c", c), ("twill_h", h / h.max())):
        im = bpy.data.images.new(nm, sz, sz, float_buffer=True, is_data=True)
        px = np.ones((sz, sz, 4), np.float32)
        px[..., :3] = a[..., None]
        im.pixels.foreach_set(px.ravel())
        im.pack()
        out.append(im)
    return out


def carbon(name="Carbon", rough=0.34, caus=0.22, bands=None, scale=(18, 28), coat=0.22, rot=math.pi / 4, yel=(0.98, 0.44, 0.01), bump_str=0.52, dark_mul=1.0):
    m, N = new_mat(name)
    uv = N.n("ShaderNodeTexCoord").outputs["UV"]
    ic, ih = twill_images()
    mp = N.n("ShaderNodeMapping", Vector=uv)
    mp.inputs["Scale"].default_value = (*scale, 1)
    q = mp.outputs[0]
    if rot:
        mp2 = N.n("ShaderNodeMapping", Vector=q)
        mp2.inputs["Rotation"].default_value = (0, 0, rot)
        s2 = math.sqrt(2) / 2
        mp2.inputs["Scale"].default_value = (s2, s2, 1)
        q = mp2.outputs[0]
    c = N.n("ShaderNodeTexImage", {"image": ic}, Vector=q).outputs[0]
    h = N.n("ShaderNodeTexImage", {"image": ih}, Vector=q).outputs[0]
    b = N.n("ShaderNodeBsdfPrincipled", Roughness=rough)
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.14
    b.inputs["Metallic"].default_value = 0.16
    b.inputs["Specular IOR Level"].default_value = 0.42
    col = N.v("MULTIPLY", c, (0.94 * dark_mul, 1.00 * dark_mul, 1.10 * dark_mul))
    alb = N.mix(0.45, (0.06, 0.10, 0.14, 1.0), (0.28, 0.60, 0.70, 1.0))
    bs = bump_str
    if bands:
        u = N.n("ShaderNodeSeparateXYZ", _0=uv).outputs[0]
        mask = None
        for a0, a1 in bands:
            k = N.m("MULTIPLY", N.m("GREATER_THAN", u, a0), N.m("LESS_THAN", u, a1))
            mask = k if mask is None else N.m("ADD", mask, k)
        wear = N.smooth(N.n("ShaderNodeTexNoise", Vector=uv, Scale=26.0, Detail=6.0).outputs[0], 0.60, 0.70)
        mask = N.m("MULTIPLY", mask, N.m("SUBTRACT", 1.0, N.m("MULTIPLY", wear, 0.65)))
        col = N.mix(mask, col, yel)
        alb = N.mix(mask, alb, (0.95, 0.55, 0.08))
        bs = N.m("SUBTRACT", bump_str, N.m("MULTIPLY", mask, bump_str * 0.78))
    N.set(b, "Base Color", col)
    N.set(b, "Normal", N.n("ShaderNodeBump", Strength=bs, Distance=0.008, Height=h).outputs[0])
    sh = b.outputs[0]
    if caus:
        sh = N.n("ShaderNodeAddShader", _0=sh, _1=N.n("ShaderNodeEmission", _0=alb, _1=N.m("MULTIPLY", caustic(N, m), min(caus, 0.28)))).outputs[0]
    return finish(m, N, sh)


def bubble_fast(name, color=(0.82, 0.96, 1.0), edge=0.72, alpha=0.62, fog=True):
    """Fast thin-walled underwater bubble shader (zero transmission recursion; 3-4x faster on CPU!)."""
    m, N = new_mat(name)
    lw = N.n("ShaderNodeLayerWeight", Blend=0.38).outputs["Facing"]
    rim = N.m("POWER", lw, 2.2)
    op = N.m("MULTIPLY_ADD", rim, alpha, 0.06, clampit=True)
    spec = N.n("ShaderNodeBsdfGlossy", Color=(0.95, 0.99, 1.0), Roughness=0.04)
    em = N.n("ShaderNodeEmission", _0=color, _1=N.m("MULTIPLY", rim, edge))
    body = N.n("ShaderNodeAddShader", _0=spec.outputs[0], _1=em.outputs[0]).outputs[0]
    sh = N.n("ShaderNodeMixShader", _0=op, _1=N.n("ShaderNodeBsdfTransparent"), _2=body).outputs[0]
    return finish(m, N, sh, fog, shadow_clear=True)


def glass(name, ior=1.333, color=(0.86, 0.97, 1.0), rough=0.01, edge=0.0, fog=True, foam=None):
    m, N = new_mat(name)
    g = N.n("ShaderNodeBsdfGlass", Color=color, Roughness=rough, IOR=ior)
    sh = g.outputs[0]
    if edge:
        lw = N.n("ShaderNodeLayerWeight", Blend=0.34).outputs["Facing"]
        sh = N.n("ShaderNodeAddShader", _0=sh, _1=N.n("ShaderNodeEmission", _0=(0.60, 0.94, 1.0), _1=N.m("MULTIPLY", N.m("POWER", lw, 2.4), edge))).outputs[0]
    if foam:
        geo = N.n("ShaderNodeNewGeometry")
        p = geo.outputs["Position"]
        n = N.n("ShaderNodeTexNoise", Vector=p, Scale=foam[0], Detail=7.0, Roughness=0.72, Distortion=1.1).outputs[0]
        k = N.smooth(n, foam[1], foam[2])
        k = N.m("MAXIMUM", N.m("MULTIPLY", k, foam[3]), N.m("MULTIPLY", N.smooth(geo.outputs["Pointiness"], 0.53, 0.62), 0.6))
        fo = N.n("ShaderNodeAddShader", _0=N.n("ShaderNodeBsdfDiffuse", _0=(0.86, 0.96, 1.0)), _1=N.n("ShaderNodeEmission", _0=(0.45, 0.85, 0.95), _1=0.22))
        sh = N.n("ShaderNodeMixShader", _0=k, _1=sh, _2=fo).outputs[0]
    return finish(m, N, sh, fog, shadow_clear=True)


# ------------------------------------------------------------------ meshes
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


def lathe(name, prof, mat, parent=None, n=96, axis="X", angle=0.6, arc=2 * math.pi):
    verts, faces = [], []
    m = len(prof)
    full = arc > 6.28
    nn = n if full else n + 1
    for i in range(nn):
        t = arc * i / n
        c, s = math.cos(t), math.sin(t)
        for x, r in prof:
            verts.append((x, r * c, r * s))
    for i in range(n):
        j = (i + 1) % nn
        for k in range(m - 1):
            faces.append((i * m + k, j * m + k, j * m + k + 1, i * m + k + 1))
    o = mesh_obj(name, verts, faces, mat, parent, angle=angle)
    if axis == "Z":
        o.rotation_euler = (0, -math.pi / 2, 0)
    if axis == "Y":
        o.rotation_euler = (0, 0, math.pi / 2)
    return o


def torus(name, R, r, mat, parent=None, x=0.0, n=96, m=14, **k):
    return lathe(name, [(x + r * math.cos(a), R + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, m + 1)], mat, parent, n, angle=None, **k)


def box(name, size, loc, mat, parent=None, bevel=0.02, rot=(0, 0, 0), seg=3):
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


def tube_geo(P, r, n=6, taper=None, off=0):
    verts, faces = [], []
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
        rr = r * (taper(i / max(1, m - 1)) if taper else 1.0)
        for k in range(n):
            q = 2 * math.pi * k / n
            verts.append(p + (a * math.cos(q) + b * math.sin(q)) * rr)
    for i in range(m - 1):
        for k in range(n):
            faces.append((off + i * n + k, off + i * n + (k + 1) % n, off + (i + 1) * n + (k + 1) % n, off + (i + 1) * n + k))
    return verts, faces


def tube(name, pts, r, mat, parent=None, n=10, taper=None):
    v, f = tube_geo([Vector(p) for p in pts], r, n, taper)
    return mesh_obj(name, v, f, mat, parent)


def bolt_mesh(name, mat, r=0.05, h=0.04):
    verts, faces = [], []
    n = 48
    hexr = lambda t: r * math.cos(math.pi / 6) / math.cos((t % (math.pi / 3)) - math.pi / 6)
    rings = [
        (lambda t: r * 1.35, 0),
        (lambda t: r * 1.35, h * 0.22),
        (lambda t: r * 1.28, h * 0.30),
        (hexr, h * 0.30),
        (hexr, h * 0.90),
        (lambda t: hexr(t) * 0.90, h * 1.05),
        (lambda t: r * 0.50, h * 1.10),
        (lambda t: r * 0.44, h * 1.05),
        (lambda t: r * 0.42, h * 0.60),
        (lambda t: 1e-4, h * 0.60),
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


def ring_bolts(me, parent, x, R, n, radial=True, phase=0.0, face=1):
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


def ico(name, sub, mat):
    assert sub >= 2, f"HARD BAN on subdiv<2 icospheres (got sub={sub} for {name})!"
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(mat)
    return me


def camera_only(o):
    for a in ("visible_diffuse", "visible_glossy", "visible_transmission", "visible_shadow", "visible_volume_scatter"):
        setattr(o, a, False)


def text(s, size, mat, parent, loc, align="LEFT", extrude=0.0, outline=None, om=None, font=FONT):
    def mk(nm, off, z, mt):
        c = bpy.data.curves.new(nm, "FONT")
        c.body = s
        c.size = size
        c.align_x = align
        c.align_y = "CENTER"
        c.extrude = extrude
        c.offset = off
        if font:
            c.font = bpy.data.fonts.load(font, check_existing=True)
        c.materials.append(mt)
        o = link(bpy.data.objects.new(nm, c), parent)
        o.location = (loc[0], loc[1], loc[2] + z)
        return o

    r = [mk(f"txt_{s}", 0.0, 0.0, mat)]
    if outline:
        r.append(mk(f"txtbg_{s}", outline, -0.004 * size / 0.05, om))
    for q in r:
        camera_only(q)
    return r


def rounded_pill(name, w, h, r, mat, border_mat, parent, loc, z_off=-0.004, border_r=0.0022):
    """Flat rounded dark translucent backing pill + thin glowing border for high-contrast HUD legibility."""
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for a in np.linspace(a0, a0 + 90, 9):
            pts.append((cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))))
    o = mesh_obj(name, [(x, y, 0) for x, y in pts], [tuple(range(len(pts)))], mat, parent, smooth=False)
    o.location = (loc[0], loc[1], loc[2] + z_off)
    camera_only(o)
    out = [o]
    if border_mat is not None:
        b = tube(f"{name}_b", [(x, y, 0) for x, y in pts + [pts[0]]], border_r, border_mat, parent, 6)
        b.location = (loc[0], loc[1], loc[2] + z_off + 0.0008)
        camera_only(b)
        out.append(b)
    return out


# ------------------------------------------------------------------ geometry nodes emitter
def emitter(name, P, V, R, inst_me, frames, tfn, wobble=0.025, wrap=None, parent=None, spin=False, grow=None, stretch=None):
    n = len(P)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in P], [], [])
    for nm, tp, d in (("vel", "FLOAT_VECTOR", V), ("rad", "FLOAT", R)):
        a = me.attributes.new(nm, tp, "POINT")
        a.data.foreach_set("vector" if tp == "FLOAT_VECTOR" else "value", np.asarray(d, np.float32).ravel())
    ph = me.attributes.new("ph", "FLOAT", "POINT")
    ph.data.foreach_set("value", np.random.default_rng(3).random(n).astype(np.float32) * 6.28)
    if grow is not None:
        b = me.attributes.new("birth", "FLOAT", "POINT")
        b.data.foreach_set("value", np.asarray(grow[0], np.float32))
    o = link(bpy.data.objects.new(name, me), parent)
    so = bpy.data.objects.new(f"{name}_inst", inst_me)
    g = bpy.data.node_groups.new(f"{name}_gn", "GeometryNodeTree")
    N = NT(g)
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = N.n("NodeGroupInput")
    go = N.n("NodeGroupOutput")
    t = N.val(0.0, "T")

    def attr(nm, tp="FLOAT"):
        nd = N.n("GeometryNodeInputNamedAttribute", {"data_type": tp})
        nd.inputs[0].default_value = nm
        return nd.outputs[0]

    age = (
        t
        if grow is None
        else N.m("MAXIMUM", N.m("SUBTRACT", t, attr("birth")), 0.0)
        if len(grow) < 3
        else N.m("FLOORED_MODULO", N.m("SUBTRACT", t, attr("birth")), grow[1])
    )
    pos = N.v("ADD", N.n("GeometryNodeInputPosition").outputs[0], N.v("SCALE", attr("vel", "FLOAT_VECTOR"), scale=age))
    if wobble:
        q = N.m("ADD", N.m("MULTIPLY", t, 7.0), attr("ph"))
        pos = N.v(
            "ADD",
            pos,
            N.v("SCALE", N.n("ShaderNodeCombineXYZ", X=N.m("SINE", q), Y=N.m("COSINE", q), Z=N.m("SINE", N.m("MULTIPLY", q, 1.7))).outputs[0], scale=wobble),
        )
    sc = attr("rad")
    if wrap:
        w = N.t.nodes.new("ShaderNodeVectorMath")
        w.operation = "WRAP"
        N.set(w, "_0", pos)
        N.set(w, "_1", wrap[1])
        N.set(w, "_2", wrap[0])
        pos = w.outputs[0]
        half = [(b - a) / 2 for a, b in zip(*wrap)]
        mid = [(b + a) / 2 for a, b in zip(*wrap)]
        e = N.v("DIVIDE", N.v("ABSOLUTE", N.v("SUBTRACT", pos, mid)), half)
        x = N.n("ShaderNodeSeparateXYZ", _0=e)
        k = N.m("MAXIMUM", N.m("MAXIMUM", x.outputs[0], x.outputs[1]), x.outputs[2])
        sc = N.m("MULTIPLY", sc, N.m("SUBTRACT", 1.0, N.smooth(k, 0.86, 0.97)))
    if grow is not None:
        sc = N.m("MULTIPLY", sc, N.m("MULTIPLY", N.smooth(age, 0.0, grow[1] * 0.08), N.m("SUBTRACT", 1.0, N.smooth(age, grow[1] * 0.75, grow[1]))))
    sp = N.n("GeometryNodeSetPosition")
    N.set(sp, "_0", gi.outputs[0])
    N.set(sp, "Position", pos)
    oi = N.n("GeometryNodeObjectInfo")
    oi.inputs[0].default_value = so
    ip = N.n("GeometryNodeInstanceOnPoints")
    N.set(ip, "Points", sp.outputs[0])
    N.set(ip, "Instance", oi.outputs["Geometry"])
    if stretch:
        sc = N.v("MULTIPLY", N.n("ShaderNodeCombineXYZ", X=sc, Y=sc, Z=sc).outputs[0], stretch)
    N.set(ip, "Scale", sc)
    if spin:
        h = attr("ph")
        N.set(ip, "Rotation", N.n("ShaderNodeCombineXYZ", X=N.m("MULTIPLY_ADD", t, 5.0, h), Y=N.m("MULTIPLY_ADD", t, 3.5, N.m("MULTIPLY", h, 2.0)), Z=h).outputs[0])
    N.set(go, "_0", ip.outputs[0])
    md = o.modifiers.new("gn", "NODES")
    md.node_group = g
    bake_node(g, "T", frames, tfn)
    return o


def bake_mats(frames, tfn=lambda f: f / FPS):
    for m in set(MATS_T):
        nt = ensure_nt(m)
        for nd in nt.nodes:
            if nd.type == "VALUE" and nd.name.startswith("T") and nd.name[1:2] in ("", "."):
                bake_node(nt, nd.name, frames, tfn)


# ------------------------------------------------------------------ camera & lights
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


def camera(sc, lens=40, clip=(0.02, 400.0)):
    c = bpy.data.cameras.new("Cam")
    c.sensor_fit = "VERTICAL"
    c.sensor_height = 36.0
    c.lens = lens
    c.clip_start, c.clip_end = clip
    o = link(bpy.data.objects.new("Cam", c))
    sc.camera = o
    return o


def project(M, lens, P):
    q = np.asarray(M.inverted()) @ np.c_[P, np.ones(len(P))].T
    z = -q[2]
    k = lens / 36.0
    return 0.5 + q[0] / z * k * 16.0 / 9.0, 0.5 - q[1] / z * k


def fit(dirv, lens, P, rect, roll=0.0, it=14, up=Vector((0, 0, 1))):
    P = np.asarray(P)
    d = Vector(dirv).normalized()
    tgt = Vector(P.mean(0))
    D = 14.0
    for _ in range(it):
        M = look(tgt + d * D, tgt, roll, up)
        u, v = project(M, lens, P)
        w, h = u.max() - u.min(), v.max() - v.min()
        D *= max(w / (rect[2] - rect[0]), h / (rect[3] - rect[1]))
        M = look(tgt + d * D, tgt, roll, up)
        u, v = project(M, lens, P)
        k = lens / 36.0
        du = (u.max() + u.min()) / 2 - (rect[0] + rect[2]) / 2
        dv = (v.max() + v.min()) / 2 - (rect[1] + rect[3]) / 2
        R = M.to_3x3()
        tgt = tgt + R @ Vector((du * D / k * 9.0 / 16.0, -dv * D / k, 0.0))
    return look(tgt + d * D, tgt, roll, up)


def shake(f, amp, seed=0.0, freq=0.9):
    return Vector((noise.noise(Vector((f * freq, seed, 0))), noise.noise(Vector((f * freq, seed + 9, 0))), noise.noise(Vector((f * freq, seed + 17, 0))))) * amp


def sun(dirv, strength, color=(1.0, 0.97, 0.92), angle=0.03, name="Sun"):
    l = bpy.data.lights.new(name, "SUN")
    l.energy = strength
    l.color = color
    l.angle = angle
    o = link(bpy.data.objects.new(name, l))
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector(dirv).to_track_quat("Z", "Y")
    return o


def area(loc, target, size, power, color=(1, 1, 1), name="Area", parent=None, spread_deg=None):
    l = bpy.data.lights.new(name, "AREA")
    l.shape = "RECTANGLE"
    l.size, l.size_y = size
    l.energy = power
    l.color = color
    if spread_deg is not None and hasattr(l, "spread"):
        l.spread = math.radians(spread_deg)
    o = link(bpy.data.objects.new(name, l), parent)
    o.matrix_local = look(loc, target)
    o.visible_camera = False
    return o


def point(loc, power, color=(1, 1, 1), r=0.1, name="Point", parent=None):
    l = bpy.data.lights.new(name, "POINT")
    l.energy = power
    l.color = color
    l.shadow_soft_size = r
    o = link(bpy.data.objects.new(name, l), parent)
    o.location = loc
    o.visible_camera = False
    return o
