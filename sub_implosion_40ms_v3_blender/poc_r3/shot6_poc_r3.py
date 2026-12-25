"""shot6_poc_r3.py — 100% Pure Blender 5.2.6 Cycles Shot 6 POC #3 (Splash Pivot + Catastrophic Buckling).

Replaces flat UV wind ribbons (POC #1/#2 ceiling) and smooth dumbbell hull with:
  - Rigid full-diameter upper/lower collars + SHARP creased 3/4-lobe angular buckling
  - Wide jagged breach near both yellow collars, matte frayed multi-ply carbon edges, snapped twisted steel ribs
  - Option A+ (--mode option_a): Thick 3D sculpted curling water-crown shells wrapping FORWARD over waist edges
    + dense clustered 3D breaking-crest foam lumps + fine multi-scale droplets + hot golden pinch sparks
  - Option B (--mode option_b): Single-frame Mantaflow FLIP liquid domain (res=96, 12 frames, mesh + spray/foam)
  - Lifted cerulean abyss (target VOID<25 < 12%, bot_rgb ~[28,62,82]), diagonal god-rays, rising top-dome wake
  - Warm amber-orange safety-yellow bands (reads true yellow under AgX + cyan ambient)
  - Compact forward white-gold adiabatic starburst core lighting inner ribs & curling splash rims warm amber
"""
import argparse
import json
import math
import os
import random
import sys
import time

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

R_OUT = 1.00
HULL_HALF = 2.02


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_col(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def link_obj(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def set_smooth(mesh, smooth=True):
    mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()


def load_img(path, colorspace="sRGB"):
    if not path or not os.path.exists(path):
        return None
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def mix_rgba(nt, mode="MULTIPLY", fac=0.8):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = mode
    m.inputs[0].default_value = fac
    return m, m.inputs[6], m.inputs[7], m.outputs[2]


def crush_radius(z_ax, th, base_r):
    """Rigid stout barrels (|z|>=1.48) -> sharp angular buckling fold into pinched hourglass throat!"""
    az = abs(z_ax)
    if az >= 1.48:
        return base_r
    env = (1.0 - smoothstep(0.02, 1.46, az)) ** 1.08
    lobe3 = 1.0 - (abs(math.sin(1.5 * th + 0.52)) ** 0.72)
    lobe4 = 1.0 - (abs(math.sin(2.0 * th - 0.38)) ** 0.85)
    asym_dent = 0.08 * math.exp(-((th - 1.5 * math.pi + 0.35) / 0.72) ** 2)
    wrinkle = 0.028 * math.sin(z_ax * 5.8 + th * 3.0) * env
    squeeze = min(0.64, max(0.0, env * (0.47 + 0.13 * lobe3 + 0.05 * lobe4 + asym_dent) + wrinkle))
    return max(0.36, base_r * (1.0 - squeeze))


# ---------------------------------------------------------------------------
# MATERIALS (100% Pure Procedural + Generated 2K PBR + Poly Haven CC0)
# ---------------------------------------------------------------------------
def ensure_nt(id_block):
    if getattr(id_block, "node_tree", None) is None and hasattr(id_block, "use_nodes"):
        id_block.use_nodes = True
    return id_block.node_tree


def build_materials(tex_dir, ph_dir):
    mats = {}

    def ph(fn):
        p = os.path.join(ph_dir, fn) if ph_dir else ""
        return p if os.path.exists(p) else None

    ph_mr = load_img(ph("metal_plate_02_rough.jpg"), "Non-Color")
    ph_mn = load_img(ph("metal_plate_02_nor_gl.jpg"), "Non-Color")

    # 1. Matte-Tough 2x2 Twill Carbon Fiber (rougher near breach, crisp weave, zero smooth neck sheen!)
    m = bpy.data.materials.new("Mat_Carbon")
    nt = ensure_nt(m); nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (8.5, 13.5, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    ca = nt.nodes.new("ShaderNodeTexImage"); ca.image = load_img(os.path.join(tex_dir, "cf_albedo.png"), "sRGB")
    cr = nt.nodes.new("ShaderNodeTexImage"); cr.image = load_img(os.path.join(tex_dir, "cf_rough.png"), "Non-Color")
    cn = nt.nodes.new("ShaderNodeTexImage"); cn.image = load_img(os.path.join(tex_dir, "cf_normal.png"), "Non-Color")
    for n in (ca, cr, cn):
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 2; ao.only_local = True; ao.inputs["Distance"].default_value = 0.24
    # Deep rich charcoal aerospace carbon albedo so 2x2 weave pops sharply against golden bands & warm ribs!
    cf_hsv = nt.nodes.new("ShaderNodeHueSaturation"); cf_hsv.inputs["Value"].default_value = 0.48; cf_hsv.inputs["Saturation"].default_value = 0.90
    nt.links.new(ca.outputs["Color"], cf_hsv.inputs["Color"])
    _, ma, mb, mo = mix_rgba(nt, "MULTIPLY", 0.88)
    nt.links.new(cf_hsv.outputs["Color"], ma); nt.links.new(ao.outputs["AO"], mb); nt.links.new(mo, b.inputs["Base Color"])
    # Rougher matte fracture zone toward waist |Z| -> 0!
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    abz = nt.nodes.new("ShaderNodeMath"); abz.operation = "ABSOLUTE"; nt.links.new(sep.outputs["Z"], abz.inputs[0])
    fr = nt.nodes.new("ShaderNodeMapRange"); fr.clamp = True; fr.inputs["From Min"].default_value = 0.4; fr.inputs["From Max"].default_value = 1.65; fr.inputs["To Min"].default_value = 0.72; fr.inputs["To Max"].default_value = 0.36
    nt.links.new(abz.outputs["Value"], fr.inputs["Value"])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.40; mr.inputs["To Max"].default_value = 0.64
    nt.links.new(cr.outputs["Color"], mr.inputs["Value"])
    mxr = nt.nodes.new("ShaderNodeMath"); mxr.operation = "MAXIMUM"
    nt.links.new(mr.outputs["Result"], mxr.inputs[0]); nt.links.new(fr.outputs["Result"], mxr.inputs[1])
    nt.links.new(mxr.outputs["Value"], b.inputs["Roughness"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 4.2
    nt.links.new(cn.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = 0.16
    b.inputs["Coat Weight"].default_value = 0.16
    b.inputs["Coat Roughness"].default_value = 0.24
    mats["carbon"] = m

    # 2. Matte Frayed Delaminated Carbon Fracture Edge
    m = bpy.data.materials.new("Mat_Carbon_Frayed")
    nt = ensure_nt(m); b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.095, 0.105, 0.118, 1.0)
    b.inputs["Roughness"].default_value = 0.76
    b.inputs["Metallic"].default_value = 0.08
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 60.0; ns.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.72; bmp.inputs["Distance"].default_value = 0.008
    nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    mats["carbon_edge"] = m

    # 2b. Deep Soot-Dark Carbon Interior Liner (kills bright cream-beige wall under 1/r^2 core light!)
    m = bpy.data.materials.new("Mat_Hull_Interior")
    nt = ensure_nt(m); b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 18.0; ns.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    rmp = nt.nodes.new("ShaderNodeValToRGB")
    rmp.color_ramp.elements[0].position = 0.25; rmp.color_ramp.elements[0].color = (0.004, 0.005, 0.008, 1.0)
    rmp.color_ramp.elements[1].position = 0.80; rmp.color_ramp.elements[1].color = (0.018, 0.022, 0.026, 1.0)
    nt.links.new(ns.outputs["Fac"], rmp.inputs["Fac"]); nt.links.new(rmp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.90; b.inputs["Metallic"].default_value = 0.10; b.inputs["Specular IOR Level"].default_value = 0.12
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.42; bmp.inputs["Distance"].default_value = 0.012
    nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    mats["hull_interior"] = m

    # 2c. Hydraulic Copper/Dark Gunmetal Conduit Pipes inside crushed bay
    m = bpy.data.materials.new("Mat_Pipe_Copper")
    b = ensure_nt(m).nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.38, 0.24, 0.14, 1.0); b.inputs["Metallic"].default_value = 0.90; b.inputs["Roughness"].default_value = 0.34
    mats["pipe_copper"] = m

    # 3. Wet Brushed Grade-5 Titanium End-Domes & Collars (bright neutral silver-white caustic glint!)
    m = bpy.data.materials.new("Mat_Titanium")
    nt = ensure_nt(m); nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ta = nt.nodes.new("ShaderNodeTexImage"); ta.image = load_img(os.path.join(tex_dir, "ti_albedo.png"), "sRGB")
    tr = nt.nodes.new("ShaderNodeTexImage"); tr.image = load_img(os.path.join(tex_dir, "ti_rough.png"), "Non-Color")
    tb = nt.nodes.new("ShaderNodeTexImage"); tb.image = load_img(os.path.join(tex_dir, "ti_bump.png"), "Non-Color")
    for n in (ta, tr, tb):
        n.projection = "BOX"; n.projection_blend = 0.25
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 2; ao.only_local = True; ao.inputs["Distance"].default_value = 0.22
    # Neutral warm-silver brushed titanium (smooth wet caustic dome, minimal lathe banding!)
    hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.inputs["Value"].default_value = 1.50; hsv.inputs["Saturation"].default_value = 0.10
    nt.links.new(ta.outputs["Color"], hsv.inputs["Color"])
    _, ma, mb, mo = mix_rgba(nt, "MULTIPLY", 0.76)
    nt.links.new(hsv.outputs["Color"], ma); nt.links.new(ao.outputs["AO"], mb); nt.links.new(mo, b.inputs["Base Color"])
    if ph_mr:
        pr = nt.nodes.new("ShaderNodeTexImage"); pr.image = ph_mr; pr.projection = "BOX"; pr.projection_blend = 0.25
        nt.links.new(tc.outputs["Object"], pr.inputs["Vector"])
        mf = nt.nodes.new("ShaderNodeMix"); mf.data_type = "FLOAT"; mf.inputs[0].default_value = 0.50
        nt.links.new(tr.outputs["Color"], mf.inputs[2]); nt.links.new(pr.outputs["Color"], mf.inputs[3])
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.17; mr.inputs["To Max"].default_value = 0.28
        nt.links.new(mf.outputs[0], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])
    else:
        b.inputs["Roughness"].default_value = 0.22
    ti_ns = nt.nodes.new("ShaderNodeTexNoise"); ti_ns.inputs["Scale"].default_value = 45.0; ti_ns.inputs["Detail"].default_value = 5.0; ti_ns.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], ti_ns.inputs["Vector"])
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.018; bmp.inputs["Distance"].default_value = 0.0018
    nt.links.new(ti_ns.outputs["Fac"], bmp.inputs["Height"])
    if ph_mn:
        pn = nt.nodes.new("ShaderNodeTexImage"); pn.image = ph_mn; pn.projection = "BOX"; pn.projection_blend = 0.25
        nt.links.new(tc.outputs["Object"], pn.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 0.06
        nt.links.new(pn.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], bmp.inputs["Normal"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = 0.99
    b.inputs["Anisotropic"].default_value = 0.04
    b.inputs["Coat Weight"].default_value = 0.78
    b.inputs["Coat Roughness"].default_value = 0.05
    mats["titanium"] = m

    # 4. Mangled Internal Steel/Titanium Ribs (moodier gunmetal so rims glint warm gold!)
    m = bpy.data.materials.new("Mat_Steel_Rib")
    nt = ensure_nt(m); b = nt.nodes["Principled BSDF"]
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 2; ao.only_local = True; ao.inputs["Distance"].default_value = 0.22
    _, ma, mb, mo = mix_rgba(nt, "MULTIPLY", 0.85)
    ma.default_value = (0.50, 0.52, 0.54, 1.0)
    nt.links.new(ao.outputs["AO"], mb); nt.links.new(mo, b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.96; b.inputs["Roughness"].default_value = 0.28; b.inputs["Coat Weight"].default_value = 0.40
    mats["rib_steel"] = m

    # 5. Dark Anodized Titanium & Bolts
    m = bpy.data.materials.new("Mat_Dark_Ti")
    b = ensure_nt(m).nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.09, 0.13, 0.16, 1.0); b.inputs["Metallic"].default_value = 0.94; b.inputs["Roughness"].default_value = 0.26
    mats["dark_ti"] = m

    m = bpy.data.materials.new("Mat_Bolt")
    b = ensure_nt(m).nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.42, 0.44, 0.46, 1.0); b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = 0.20
    mats["bolt"] = m

    # 6. Rich Golden Safety-Yellow Band
    m = bpy.data.materials.new("Mat_Yellow_Band")
    nt = ensure_nt(m); b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 28.0; ns.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    rmp = nt.nodes.new("ShaderNodeValToRGB")
    rmp.color_ramp.elements[0].position = 0.20; rmp.color_ramp.elements[0].color = (0.34, 0.16, 0.004, 1.0)
    rmp.color_ramp.elements[1].position = 0.38; rmp.color_ramp.elements[1].color = (0.98, 0.54, 0.008, 1.0)
    nt.links.new(ns.outputs["Fac"], rmp.inputs["Fac"]); nt.links.new(rmp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.06; b.inputs["Roughness"].default_value = 0.28; b.inputs["Coat Weight"].default_value = 0.55; b.inputs["Coat Roughness"].default_value = 0.12
    mats["yellow"] = m

    # 7. Bow Acrylic Viewport (crisp cool-aqua Fresnel rim highlight!)
    m = bpy.data.materials.new("Mat_Viewport_Glass")
    nt = ensure_nt(m); b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.06, 0.30, 0.44, 1.0)
    b.inputs["Roughness"].default_value = 0.03; b.inputs["IOR"].default_value = 1.49
    b.inputs["Transmission Weight"].default_value = 0.85; b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Emission Color"].default_value = (0.20, 0.68, 0.88, 1.0); b.inputs["Emission Strength"].default_value = 0.55
    mats["viewport"] = m

    # 8. REAL 3D DEEP-AQUA REFRACTIVE WATER SHADER (50/50 glass-aqua + lacy foam + noise-eroded tail fade!)
    m = bpy.data.materials.new("Mat_Water_Crown_3D")
    nt = ensure_nt(m); nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    water = nt.nodes.new("ShaderNodeBsdfPrincipled")
    water.inputs["Base Color"].default_value = (0.04, 0.30, 0.46, 1.0)
    water.inputs["Roughness"].default_value = 0.032
    water.inputs["IOR"].default_value = 1.333
    water.inputs["Transmission Weight"].default_value = 0.90
    water.inputs["Specular IOR Level"].default_value = 0.96
    water.inputs["Coat Weight"].default_value = 1.0
    water.inputs["Coat Roughness"].default_value = 0.02

    foam = nt.nodes.new("ShaderNodeBsdfPrincipled")
    foam.inputs["Base Color"].default_value = (0.86, 0.95, 1.0, 1.0)
    foam.inputs["Roughness"].default_value = 0.36
    foam.inputs["Specular IOR Level"].default_value = 0.62
    foam.inputs["Coat Weight"].default_value = 0.36
    foam.inputs["Coat Roughness"].default_value = 0.14
    foam_trl = nt.nodes.new("ShaderNodeBsdfTranslucent")
    foam_trl.inputs["Color"].default_value = (0.56, 0.84, 0.96, 1.0)
    foam_mix = nt.nodes.new("ShaderNodeMixShader"); foam_mix.inputs["Fac"].default_value = 0.34
    nt.links.new(foam.outputs["BSDF"], foam_mix.inputs[1]); nt.links.new(foam_trl.outputs["BSDF"], foam_mix.inputs[2])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    # Domain-warp Object coordinates with multi-octave turbulence so seafoam looks organic, NOT Voronoi polygon web!
    nw = nt.nodes.new("ShaderNodeTexNoise"); nw.inputs["Scale"].default_value = 2.8; nw.inputs["Detail"].default_value = 5.0; nw.inputs["Roughness"].default_value = 0.68
    nt.links.new(tc.outputs["Object"], nw.inputs["Vector"])
    mix_p = nt.nodes.new("ShaderNodeMix"); mix_p.data_type = "VECTOR"; mix_p.inputs[0].default_value = 0.44
    nt.links.new(tc.outputs["Object"], mix_p.inputs[4]); nt.links.new(nw.outputs["Color"], mix_p.inputs[5])
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 9.5; ns.inputs["Detail"].default_value = 6.0; ns.inputs["Roughness"].default_value = 0.76; ns.inputs["Distortion"].default_value = 1.25
    nt.links.new(mix_p.outputs[1], ns.inputs["Vector"])
    ns_fine = nt.nodes.new("ShaderNodeTexNoise"); ns_fine.inputs["Scale"].default_value = 24.0; ns_fine.inputs["Detail"].default_value = 4.0; ns_fine.inputs["Roughness"].default_value = 0.74
    nt.links.new(mix_p.outputs[1], ns_fine.inputs["Vector"])
    # Rich dark-aqua ocean water contrasted sharply against bright white frothy crests!
    a1 = nt.nodes.new("ShaderNodeMath"); a1.operation = "MULTIPLY_ADD"; a1.inputs[1].default_value = 0.68
    nt.links.new(ns.outputs["Fac"], a1.inputs[0]); nt.links.new(ns_fine.outputs["Fac"], a1.inputs[2])
    fmask = nt.nodes.new("ShaderNodeMapRange"); fmask.clamp = True; fmask.inputs["From Min"].default_value = 0.90; fmask.inputs["From Max"].default_value = 1.16
    nt.links.new(a1.outputs["Value"], fmask.inputs["Value"])

    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.72; bmp.inputs["Distance"].default_value = 0.032
    nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], water.inputs["Normal"])
    nt.links.new(bmp.outputs["Normal"], foam.inputs["Normal"])

    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fmask.outputs["Result"], mx.inputs["Fac"])
    nt.links.new(water.outputs["BSDF"], mx.inputs[1]); nt.links.new(foam_mix.outputs["Shader"], mx.inputs[2])

    # UV u-driven organic noise erosion so outer ribbon tips dissolve into feathery spray (ZERO blunt ribbon ends!)
    uv_sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["UV"], uv_sep.inputs["Vector"])
    tail_mr = nt.nodes.new("ShaderNodeMapRange"); tail_mr.clamp = True; tail_mr.inputs["From Min"].default_value = 0.36; tail_mr.inputs["From Max"].default_value = 0.94; tail_mr.inputs["To Min"].default_value = 1.0; tail_mr.inputs["To Max"].default_value = 0.0
    nt.links.new(uv_sep.outputs["X"], tail_mr.inputs["Value"])
    erode = nt.nodes.new("ShaderNodeMath"); erode.operation = "MULTIPLY"
    nt.links.new(tail_mr.outputs["Result"], erode.inputs[0]); nt.links.new(ns.outputs["Fac"], erode.inputs[1])
    opac = nt.nodes.new("ShaderNodeMapRange"); opac.clamp = True; opac.inputs["From Min"].default_value = 0.18; opac.inputs["From Max"].default_value = 0.44
    nt.links.new(erode.outputs["Value"], opac.inputs["Value"])
    tr_tip = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx_end = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(opac.outputs["Result"], mx_end.inputs["Fac"])
    nt.links.new(tr_tip.outputs["BSDF"], mx_end.inputs[1]); nt.links.new(mx.outputs["Shader"], mx_end.inputs[2])
    nt.links.new(mx_end.outputs["Shader"], out.inputs["Surface"])
    mats["water_crown"] = m

    # 9. Wet Backlit 3D Breaking-Crest Seafoam Lumps (zero emission stack -> crisp golden/cyan shading!)
    m = bpy.data.materials.new("Mat_Foam_Lump_3D")
    nt = ensure_nt(m); nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    fm = nt.nodes.new("ShaderNodeBsdfPrincipled")
    fm.inputs["Base Color"].default_value = (0.86, 0.96, 1.0, 1.0)
    fm.inputs["Roughness"].default_value = 0.44
    fm.inputs["Coat Weight"].default_value = 0.48
    fm.inputs["Coat Roughness"].default_value = 0.14
    trl = nt.nodes.new("ShaderNodeBsdfTranslucent"); trl.inputs["Color"].default_value = (0.64, 0.90, 0.98, 1.0)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 18.0; ns.inputs["Detail"].default_value = 3.5
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.35; bmp.inputs["Distance"].default_value = 0.012
    nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], fm.inputs["Normal"])
    mx = nt.nodes.new("ShaderNodeMixShader"); mx.inputs["Fac"].default_value = 0.38
    nt.links.new(fm.outputs["BSDF"], mx.inputs[1]); nt.links.new(trl.outputs["BSDF"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    mats["foam_lump"] = m

    # 10. Crisp Underwater Micro-Bubble / Droplet (subtle diamond-silver rim, zero star-glare spam!)
    m = bpy.data.materials.new("Mat_Air_Bubble")
    nt = ensure_nt(m); nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); tr.inputs["Color"].default_value = (0.94, 0.99, 1.0, 1.0)
    gl_spec = nt.nodes.new("ShaderNodeBsdfGlossy"); gl_spec.inputs["Color"].default_value = (0.86, 0.97, 1.0, 1.0); gl_spec.inputs["Roughness"].default_value = 0.03
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.88, 0.97, 1.0, 1.0); em.inputs["Strength"].default_value = 0.85
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.44
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 2.6
    nt.links.new(lw.outputs["Facing"], pw.inputs[0])
    mx1 = nt.nodes.new("ShaderNodeMixShader"); mx1.inputs["Fac"].default_value = 0.24
    nt.links.new(tr.outputs["BSDF"], mx1.inputs[1]); nt.links.new(gl_spec.outputs["BSDF"], mx1.inputs[2])
    mx2 = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(pw.outputs["Value"], mx2.inputs["Fac"])
    nt.links.new(mx1.outputs["Shader"], mx2.inputs[1]); nt.links.new(em.outputs["Emission"], mx2.inputs[2])
    nt.links.new(mx2.outputs["Shader"], out.inputs["Surface"])
    mats["air_bubble"] = m

    # 11. Compact Hot White-Gold Adiabatic Spark Spray (droplets blasted from waist pinch!)
    m = bpy.data.materials.new("Mat_Hot_Spark")
    nt = ensure_nt(m); nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (1.0, 0.78, 0.34, 1.0); em.inputs["Strength"].default_value = 9.5
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    mats["hot_spark"] = m

    # 12. Compact Blinding White-Gold Adiabatic Pinch Core Vol
    m = bpy.data.materials.new("Mat_Adiabatic_Core_Vol")
    nt = ensure_nt(m); nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled"); pv.inputs["Density"].default_value = 0.04
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; nt.links.new(tc.outputs["Object"], ln.inputs[0])
    rm = nt.nodes.new("ShaderNodeMapRange"); rm.clamp = True; rm.inputs["From Min"].default_value = 0.0; rm.inputs["From Max"].default_value = 0.24; rm.inputs["To Min"].default_value = 1.0; rm.inputs["To Max"].default_value = 0.0
    nt.links.new(ln.outputs["Value"], rm.inputs["Value"])
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 5.0
    nt.links.new(rm.outputs["Result"], pw.inputs[0])
    em_s = nt.nodes.new("ShaderNodeMath"); em_s.operation = "MULTIPLY"; em_s.inputs[1].default_value = 185.0
    nt.links.new(pw.outputs["Value"], em_s.inputs[0]); nt.links.new(em_s.outputs["Value"], pv.inputs["Emission Strength"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (1.0, 0.42, 0.05, 1.0)
    ramp.color_ramp.elements[1].position = 0.85; ramp.color_ramp.elements[1].color = (1.0, 0.98, 0.84, 1.0)
    ramp.color_ramp.elements.new(0.42).color = (1.0, 0.70, 0.18, 1.0)
    nt.links.new(rm.outputs["Result"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], pv.inputs["Emission Color"])
    nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])
    mats["core_vol"] = m

    # 13. Organic Rippled Sunlit Ocean Surface (Noise-warped caustics + upper-left Snell's window!)
    m = bpy.data.materials.new("Mat_Ocean_Surface")
    nt = ensure_nt(m); nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.05, 1.35, 1.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nw = nt.nodes.new("ShaderNodeTexNoise"); nw.inputs["Scale"].default_value = 0.95; nw.inputs["Detail"].default_value = 4.0; nw.inputs["Roughness"].default_value = 0.62
    nt.links.new(mp.outputs["Vector"], nw.inputs["Vector"])
    mix_v = nt.nodes.new("ShaderNodeMix"); mix_v.data_type = "VECTOR"; mix_v.inputs[0].default_value = 0.48
    nt.links.new(mp.outputs["Vector"], mix_v.inputs[4]); nt.links.new(nw.outputs["Color"], mix_v.inputs[5])
    vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.voronoi_dimensions = "2D"; vor.feature = "DISTANCE_TO_EDGE"; vor.inputs["Scale"].default_value = 2.2
    nt.links.new(mix_v.outputs[1], vor.inputs["Vector"])
    ns2 = nt.nodes.new("ShaderNodeTexNoise"); ns2.inputs["Scale"].default_value = 1.5; ns2.inputs["Detail"].default_value = 4.0
    nt.links.new(mix_v.outputs[1], ns2.inputs["Vector"])
    add_v = nt.nodes.new("ShaderNodeMath"); add_v.operation = "MULTIPLY_ADD"; add_v.inputs[1].default_value = 0.42
    nt.links.new(ns2.outputs["Fac"], add_v.inputs[0]); nt.links.new(vor.outputs["Distance"], add_v.inputs[2])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.14; ramp.color_ramp.elements[0].color = (0.50, 0.90, 0.98, 1.0)
    ramp.color_ramp.elements[1].position = 0.62; ramp.color_ramp.elements[1].color = (0.03, 0.26, 0.42, 1.0)
    ramp.color_ramp.elements.new(0.36).color = (0.12, 0.56, 0.72, 1.0)
    nt.links.new(add_v.outputs["Value"], ramp.inputs["Fac"])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    snell_x = nt.nodes.new("ShaderNodeMapRange"); snell_x.clamp = True; snell_x.inputs["From Min"].default_value = -5.5; snell_x.inputs["From Max"].default_value = 6.5; snell_x.inputs["To Min"].default_value = 1.65; snell_x.inputs["To Max"].default_value = 0.48
    nt.links.new(sep.outputs["X"], snell_x.inputs["Value"])
    nt.links.new(snell_x.outputs["Result"], em.inputs["Strength"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    mats["ocean_surface"] = m

    # 9b. Domain-Warped Billowing Whitewater Plume (ZERO geometric sphere/balloon outline!)
    m = bpy.data.materials.new("Mat_AeroFoam_Vol")
    nt = ensure_nt(m); nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (0.94, 0.98, 1.0, 1.0)
    pv.inputs["Absorption Color"].default_value = (0.20, 0.50, 0.64, 1.0)
    pv.inputs["Anisotropy"].default_value = 0.56
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp_d = nt.nodes.new("ShaderNodeMapping"); mp_d.inputs["Scale"].default_value = (1.0 / 1.50, 1.0 / 0.85, 1.0 / 0.88)
    nt.links.new(tc.outputs["Object"], mp_d.inputs["Vector"])
    nw = nt.nodes.new("ShaderNodeTexNoise"); nw.inputs["Scale"].default_value = 1.65; nw.inputs["Detail"].default_value = 3.5; nw.inputs["Roughness"].default_value = 0.66
    nt.links.new(tc.outputs["Object"], nw.inputs["Vector"])
    sub_c = nt.nodes.new("ShaderNodeVectorMath"); sub_c.operation = "ADD"; sub_c.inputs[1].default_value = (-0.5, -0.5, -0.5)
    nt.links.new(nw.outputs["Color"], sub_c.inputs[0])
    scl_w = nt.nodes.new("ShaderNodeVectorMath"); scl_w.operation = "SCALE"; scl_w.inputs["Scale"].default_value = 0.68
    nt.links.new(sub_c.outputs["Vector"], scl_w.inputs[0])
    add_w = nt.nodes.new("ShaderNodeVectorMath"); add_w.operation = "ADD"
    nt.links.new(mp_d.outputs["Vector"], add_w.inputs[0]); nt.links.new(scl_w.outputs["Vector"], add_w.inputs[1])
    ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; nt.links.new(add_w.outputs["Vector"], ln.inputs[0])
    fall = nt.nodes.new("ShaderNodeMapRange"); fall.clamp = True; fall.inputs["From Min"].default_value = 0.06; fall.inputs["From Max"].default_value = 0.84; fall.inputs["To Min"].default_value = 1.0; fall.inputs["To Max"].default_value = 0.0
    nt.links.new(ln.outputs["Value"], fall.inputs["Value"])
    mp_n = nt.nodes.new("ShaderNodeMapping"); mp_n.inputs["Scale"].default_value = (0.78, 2.0, 2.2)
    nt.links.new(tc.outputs["Object"], mp_n.inputs["Vector"])
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 2.6; ns.inputs["Detail"].default_value = 5.0; ns.inputs["Roughness"].default_value = 0.74; ns.inputs["Distortion"].default_value = 0.95
    nt.links.new(mp_n.outputs["Vector"], ns.inputs["Vector"])
    nr = nt.nodes.new("ShaderNodeMapRange"); nr.clamp = True; nr.inputs["From Min"].default_value = 0.46; nr.inputs["From Max"].default_value = 0.76
    nt.links.new(ns.outputs["Fac"], nr.inputs["Value"])
    dm = nt.nodes.new("ShaderNodeMath"); dm.operation = "MULTIPLY"
    nt.links.new(fall.outputs["Result"], dm.inputs[0]); nt.links.new(nr.outputs["Result"], dm.inputs[1])
    ds = nt.nodes.new("ShaderNodeMath"); ds.operation = "MULTIPLY"; ds.inputs[1].default_value = 5.4
    nt.links.new(dm.outputs["Value"], ds.inputs[0]); nt.links.new(ds.outputs["Value"], pv.inputs["Density"])
    nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])
    mats["aerofoam_vol"] = m

    # 14. Crisp Upper-Left Sunlit God-Ray Shafts (subtle shafts, smooth bottom fade, rich dark ocean!)
    m = bpy.data.materials.new("Mat_GodRay_Cyan")
    nt = ensure_nt(m); nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.62, 0.96, 1.0, 1.0); em.inputs["Strength"].default_value = 2.15
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = math.pi; nt.links.new(sep.outputs["X"], mu.inputs[0])
    su = nt.nodes.new("ShaderNodeMath"); su.operation = "SINE"; nt.links.new(mu.outputs["Value"], su.inputs[0])
    pu = nt.nodes.new("ShaderNodeMath"); pu.operation = "POWER"; pu.inputs[1].default_value = 2.5; nt.links.new(su.outputs["Value"], pu.inputs[0])
    rv = nt.nodes.new("ShaderNodeMapRange"); rv.clamp = True; rv.inputs["From Min"].default_value = 0.14; rv.inputs["From Max"].default_value = 0.98
    nt.links.new(sep.outputs["Y"], rv.inputs["Value"])
    pv = nt.nodes.new("ShaderNodeMath"); pv.operation = "POWER"; pv.inputs[1].default_value = 2.2
    nt.links.new(rv.outputs["Result"], pv.inputs[0])
    m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"; nt.links.new(pu.outputs["Value"], m1.inputs[0]); nt.links.new(pv.outputs["Value"], m1.inputs[1])
    m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; m2.inputs[1].default_value = 0.24; nt.links.new(m1.outputs["Value"], m2.inputs[0])
    mx = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(m2.outputs["Value"], mx.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[1]); nt.links.new(em.outputs["Emission"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    mats["godray"] = m

    # 15. Forward Golden Starburst Flare Plane (tight blazing diamond + rich amber-gold 8-ray needles!)
    m = bpy.data.materials.new("Mat_Core_Starburst")
    nt = ensure_nt(m); nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 32.0
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (-0.5, -0.5, 0.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; nt.links.new(mp.outputs["Vector"], ln.inputs[0])
    rm = nt.nodes.new("ShaderNodeMapRange"); rm.clamp = True; rm.inputs["From Min"].default_value = 0.0; rm.inputs["From Max"].default_value = 0.48; rm.inputs["To Min"].default_value = 1.0; rm.inputs["To Max"].default_value = 0.0
    nt.links.new(ln.outputs["Value"], rm.inputs["Value"])
    cramp = nt.nodes.new("ShaderNodeValToRGB")
    cramp.color_ramp.elements[0].position = 0.04; cramp.color_ramp.elements[0].color = (1.0, 0.28, 0.01, 1.0)
    cramp.color_ramp.elements[1].position = 0.90; cramp.color_ramp.elements[1].color = (1.0, 0.98, 0.86, 1.0)
    cramp.color_ramp.elements.new(0.48).color = (1.0, 0.62, 0.08, 1.0)
    nt.links.new(rm.outputs["Result"], cramp.inputs["Fac"]); nt.links.new(cramp.outputs["Color"], em.inputs["Color"])
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 9.0
    nt.links.new(rm.outputs["Result"], pw.inputs[0])
    # 8-ray starburst modulation from atan2(y,x)!
    sp = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(mp.outputs["Vector"], sp.inputs["Vector"])
    at = nt.nodes.new("ShaderNodeMath"); at.operation = "ARCTAN2"; nt.links.new(sp.outputs["Y"], at.inputs[0]); nt.links.new(sp.outputs["X"], at.inputs[1])
    am = nt.nodes.new("ShaderNodeMath"); am.operation = "MULTIPLY"; am.inputs[1].default_value = 4.0; nt.links.new(at.outputs["Value"], am.inputs[0])
    cs = nt.nodes.new("ShaderNodeMath"); cs.operation = "COSINE"; nt.links.new(am.outputs["Value"], cs.inputs[0])
    ac = nt.nodes.new("ShaderNodeMath"); ac.operation = "ABSOLUTE"; nt.links.new(cs.outputs["Value"], ac.inputs[0])
    rp = nt.nodes.new("ShaderNodeMath"); rp.operation = "POWER"; rp.inputs[1].default_value = 12.0; nt.links.new(ac.outputs["Value"], rp.inputs[0])
    ray_fade = nt.nodes.new("ShaderNodeMath"); ray_fade.operation = "POWER"; ray_fade.inputs[1].default_value = 1.8; nt.links.new(rm.outputs["Result"], ray_fade.inputs[0])
    ray_m = nt.nodes.new("ShaderNodeMath"); ray_m.operation = "MULTIPLY"; nt.links.new(rp.outputs["Value"], ray_m.inputs[0]); nt.links.new(ray_fade.outputs["Value"], ray_m.inputs[1])
    add_c = nt.nodes.new("ShaderNodeMath"); add_c.operation = "MAXIMUM"; nt.links.new(pw.outputs["Value"], add_c.inputs[0]); nt.links.new(ray_m.outputs["Value"], add_c.inputs[1])
    mx = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(add_c.outputs["Value"], mx.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[1]); nt.links.new(em.outputs["Emission"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    mats["core_star"] = m

    return mats


# ---------------------------------------------------------------------------
# GEOMETRY: RIGID COLLARS + SHARP BUCKLED HULL + SNAPPED RIBS
# ---------------------------------------------------------------------------
def make_lathe_z(name, profile_rz, segs, mat, col, parent=None, close_loop=True):
    bm = bmesh.new(); rings = []
    for pr, pz in profile_rz:
        rings.append([bm.verts.new((math.cos(s / segs * 2 * math.pi) * pr, math.sin(s / segs * 2 * math.pi) * pr, pz)) for s in range(segs)])
    n_p = len(rings)
    for i in range(n_p if close_loop else n_p - 1):
        r0, r1 = rings[i], rings[(i + 1) % n_p]
        for s in range(segs):
            s1 = (s + 1) % segs
            bm.faces.new((r0[s], r0[s1], r1[s1], r1[s]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh); obj.data.materials.append(mat)
    link_obj(obj, col)
    if parent:
        obj.parent = parent
    return obj


def make_rigid_band(name, z0, z1, r_base, seg_z, seg_t, mat, col, parent):
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap"); vs = []
    for iz in range(seg_z + 1):
        z = lerp(z0, z1, iz / seg_z)
        vs.append([(bm.verts.new((math.cos(it / seg_t * 2 * math.pi) * r_base, math.sin(it / seg_t * 2 * math.pi) * r_base, z)), z, it / seg_t * 2 * math.pi) for it in range(seg_t + 1)])
    for iz in range(seg_z):
        for it in range(seg_t):
            a, b, c, d = vs[iz][it], vs[iz][it + 1], vs[iz + 1][it + 1], vs[iz + 1][it]
            f = bm.faces.new((a[0], b[0], c[0], d[0]))
            for lp, node in zip(f.loops, (a, b, c, d)):
                lp[uv].uv = (node[2] / (2 * math.pi), (node[1] + HULL_HALF) / (2 * HULL_HALF))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh); obj.data.materials.append(mat)
    link_obj(obj, col); obj.parent = parent
    return obj


def make_torn_carbon_hull(name, mat_cf, mat_edge, mat_int, col, parent):
    """Rigid collars -> sharp creased 3/4-lobe buckling + jagged splintered non-stair-stepped tear lip + dark interior liner!"""
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap")
    seg_z, seg_t = 96, 192
    grid = []
    for iz in range(seg_z + 1):
        z = lerp(-HULL_HALF, HULL_HALF, iz / seg_z)
        row = []
        for it in range(seg_t + 1):
            th = (it / seg_t) * 2.0 * math.pi
            rr = crush_radius(z, th, R_OUT)
            row.append((bm.verts.new((math.cos(th) * rr, math.sin(th) * rr, z)), z, th, rr))
        grid.append(row)
    for iz in range(seg_z):
        for it in range(seg_t):
            a, b, c, d = grid[iz][it], grid[iz][it + 1], grid[iz + 1][it + 1], grid[iz + 1][it]
            zc = (a[1] + c[1]) * 0.5; tc = (a[2] + c[2]) * 0.5
            ang_diff = abs(((tc - 1.5 * math.pi + math.pi) % (2 * math.pi)) - math.pi)
            jag = (
                0.24 * math.sin(zc * 5.8 + tc * 4.5)
                + 0.16 * math.cos(tc * 11.0 - zc * 9.0)
                + 0.10 * math.sin(zc * 23.0 + tc * 21.0)
            )
            zn = zc / 1.56
            base_w = 0.76 * (max(0.0, 1.0 - min(1.0, zn * zn)) ** 0.58)
            in_tear = (abs(zc) < 1.56) and (ang_diff < (base_w + jag * 0.34))
            if not in_tear:
                f = bm.faces.new((a[0], b[0], c[0], d[0]))
                for lp, node in zip(f.loops, (a, b, c, d)):
                    lp[uv].uv = (node[2] / (2 * math.pi), (node[1] + HULL_HALF) / (2 * HULL_HALF))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # Destroy grid stair-steps: displace every boundary fracture vertex diagonally into sharp splinter teeth!
    rng_j = random.Random(4041)
    for v in bm.verts:
        if v.is_boundary and abs(v.co.z) < 1.72:
            th = math.atan2(v.co.y, v.co.x)
            r_cur = math.hypot(v.co.x, v.co.y)
            dth = rng_j.uniform(-0.042, 0.042)
            dz = rng_j.uniform(-0.055, 0.055)
            dr = rng_j.uniform(-0.015, 0.045)
            v.co.x = math.cos(th + dth) * (r_cur + dr)
            v.co.y = math.sin(th + dth) * (r_cur + dr)
            v.co.z += dz
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_cf); obj.data.materials.append(mat_edge)
    es = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT"); es.split_angle = math.radians(38.0)
    mod = obj.modifiers.new("Solid", "SOLIDIFY"); mod.thickness = 0.052; mod.offset = -1.0; mod.material_offset = 1
    link_obj(obj, col); obj.parent = parent

    # Dark scorched inner liner shell behind the ribs (kills smooth cream-beige empty tube!)
    bm_in = bmesh.new()
    si_z, si_t = 36, 72
    ig = []
    for iz in range(si_z + 1):
        z = lerp(-1.82, 1.82, iz / si_z)
        row = []
        for it in range(si_t + 1):
            # Rear 200-deg arc facing camera (-Y -> rear is +Y, th in [0.05*pi, 0.95*pi] plus flanks!)
            th = lerp(-0.18 * math.pi, 1.18 * math.pi, it / si_t)
            rr = max(0.24, crush_radius(z, th, R_OUT) * 0.91)
            row.append(bm_in.verts.new((math.cos(th) * rr, math.sin(th) * rr, z)))
        ig.append(row)
    for iz in range(si_z):
        for it in range(si_t):
            bm_in.faces.new((ig[iz][it], ig[iz + 1][it], ig[iz + 1][it + 1], ig[iz][it + 1]))
    bmesh.ops.recalc_face_normals(bm_in, faces=bm_in.faces)
    m_in = bpy.data.meshes.new("Hull_Inner_Liner"); bm_in.to_mesh(m_in); bm_in.free(); set_smooth(m_in, True)
    o_in = bpy.data.objects.new("Hull_Inner_Liner", m_in); o_in.data.materials.append(mat_int)
    link_obj(o_in, col); o_in.parent = parent
    return obj


def build_internal_guts(col, parent, mat_int, mat_rib, mat_pipe):
    """Dark longitudinal stringers, snaking copper/gunmetal conduits, & recessed bulkhead rings inside breached bay!"""
    # 7 dark longitudinal I-beam stringers running behind ribs
    for si, th in enumerate((0.18, 0.42, 0.65, 0.92, 1.55, 2.22, 2.75)):
        bm = bmesh.new()
        seg_z = 28
        rings = []
        for iz in range(seg_z + 1):
            z = lerp(-1.72, 1.72, iz / seg_z)
            rr = max(0.26, crush_radius(z, th, R_OUT) * 0.86)
            cx, cy = math.cos(th) * rr, math.sin(th) * rr
            rings.append([bm.verts.new((cx + math.cos(a) * 0.035, cy + math.sin(a) * 0.035, z)) for a in (0, 1.57, 3.14, 4.71)])
        for iz in range(seg_z):
            for k in range(4):
                k1 = (k + 1) % 4
                bm.faces.new((rings[iz][k], rings[iz][k1], rings[iz + 1][k1], rings[iz + 1][k]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(f"Stringer_{si}"); bm.to_mesh(me); bm.free(); set_smooth(me, False)
        ob = bpy.data.objects.new(f"Stringer_{si}", me); ob.data.materials.append(mat_int)
        link_obj(ob, col); ob.parent = parent

    # 6 buckled hydraulic copper/dark conduits (2 snapped jutting into breach!)
    rng_p = random.Random(8181)
    for pi in range(6):
        th0 = rng_p.uniform(0.32, 2.78)
        bm = bmesh.new(); rings = []
        z_end = 1.62 if pi < 4 else rng_p.uniform(-0.18, 0.35)
        for iz in range(22):
            u = iz / 21.0
            z = lerp(-1.62, z_end, u)
            th = th0 + 0.09 * math.sin(u * 9.0 + pi)
            rr = max(0.24, crush_radius(z, th, R_OUT) * 0.78 - (0.10 * (u ** 3) if pi >= 4 else 0.0))
            cx, cy = math.cos(th) * rr, math.sin(th) * rr
            rad = 0.022 if pi % 2 == 0 else 0.016
            rings.append([bm.verts.new((cx + math.cos(k / 8 * 6.283) * rad, cy + math.sin(k / 8 * 6.283) * rad, z)) for k in range(8)])
        for iz in range(21):
            for k in range(8):
                k1 = (k + 1) % 8
                bm.faces.new((rings[iz][k], rings[iz][k1], rings[iz + 1][k1], rings[iz + 1][k]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(f"Conduit_{pi}"); bm.to_mesh(me); bm.free(); set_smooth(me, True)
        ob = bpy.data.objects.new(f"Conduit_{pi}", me); ob.data.materials.append(mat_pipe if pi % 2 == 0 else mat_rib)
        link_obj(ob, col); ob.parent = parent

    # 2 dark recessed internal bulkhead rings framing upper & lower chambers
    for sgn in (-1.0, 1.0):
        make_lathe_z(f"Bulkhead_{'Top' if sgn>0 else 'Bot'}", [(0.42, sgn * 1.54), (0.88, sgn * 1.54), (0.88, sgn * 1.66), (0.42, sgn * 1.66)], 48, mat_int, col, parent)


def make_peeled_carbon_flap(name, seed, z0, th0, length, width, curl_r, mat_cf, mat_edge, col, parent):
    """Multi-ply frayed torn carbon flap — jagged triangle curled outward OR crumpled inward!"""
    rng = random.Random(seed)
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap")
    su, sv = 6, 4
    sgn_z = 1.0 if z0 >= 0 else -1.0
    grid = []
    for iu in range(su + 1):
        u = iu / su
        taper = (1.0 - 0.85 * (u ** 1.08)) * (1.0 + rng.uniform(-0.16, 0.16) if iu > 0 else 1.0)
        row = []
        for iv in range(sv + 1):
            v = (iv / sv - 0.5) * width * taper
            zk = z0 + u * length * sgn_z * 0.45 + rng.uniform(-0.03, 0.03) * u
            r_loc = crush_radius(zk, th0, R_OUT) + (u ** 1.65) * curl_r
            th_k = th0 + v / max(0.35, r_loc)
            row.append((bm.verts.new((math.cos(th_k) * r_loc, math.sin(th_k) * r_loc, zk)), th_k / (2 * math.pi), (zk + HULL_HALF) / (2 * HULL_HALF)))
        grid.append(row)
    for iu in range(su):
        for iv in range(sv):
            a, b, c, d = grid[iu][iv], grid[iu + 1][iv], grid[iu + 1][iv + 1], grid[iu][iv + 1]
            f = bm.faces.new((a[0], b[0], c[0], d[0]))
            for lp, node in zip(f.loops, (a, b, c, d)):
                lp[uv].uv = (node[1], node[2])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, False)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_cf); obj.data.materials.append(mat_edge)
    mod = obj.modifiers.new("Solid", "SOLIDIFY"); mod.thickness = 0.024; mod.material_offset = 1
    link_obj(obj, col); obj.parent = parent
    return obj


def make_side_seam_strip(name, th_center, half_w, mat, col, parent):
    """Thin safety-yellow longitudinal structural trim hugging the pinched carbon flank."""
    bm = bmesh.new(); seg_z, seg_t = 64, 4; vs = []
    for iz in range(seg_z + 1):
        z = lerp(-1.73, 1.73, iz / seg_z)
        row = []
        for it in range(seg_t + 1):
            th = th_center + lerp(-half_w, half_w, it / seg_t)
            r = crush_radius(z, th, R_OUT) + 0.011
            row.append(bm.verts.new((math.cos(th) * r, math.sin(th) * r, z)))
        vs.append(row)
    for iz in range(seg_z):
        for it in range(seg_t):
            bm.faces.new((vs[iz][it], vs[iz][it + 1], vs[iz + 1][it + 1], vs[iz + 1][it]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh); obj.data.materials.append(mat)
    mod = obj.modifiers.new("Solid", "SOLIDIFY"); mod.thickness = 0.010; mod.offset = 1.0
    link_obj(obj, col); obj.parent = parent
    return obj


def make_snapped_rib(name, rz, broken_gap, tilt_x, tilt_y, dent_z, mat, col, parent):
    """Slim flanged T-rib seated strictly inside pinched hull (ZERO poke-out!)."""
    segs = 96
    prof = [(-0.036, 0.84), (0.036, 0.84), (0.036, 0.78), (0.014, 0.78), (0.014, 0.70), (0.030, 0.70), (0.030, 0.66), (-0.030, 0.66), (-0.030, 0.70), (-0.014, 0.70), (-0.014, 0.78), (-0.036, 0.78)]
    bm = bmesh.new(); rings = []
    g0, g1 = broken_gap if broken_gap else (99.0, 99.0)
    for dz, r_nom in prof:
        ring = []
        for s in range(segs):
            th = (s / segs) * 2.0 * math.pi
            signed_a = ((th - 1.5 * math.pi + math.pi) % (2 * math.pi)) - math.pi
            bend = 0.0
            if broken_gap:
                edge_dist = min(abs(signed_a - g0), abs(signed_a - g1))
                if edge_dist < 0.35:
                    bend = -0.14 * ((1.0 - edge_dist / 0.35) ** 1.5)
            rr = max(0.22, crush_radius(rz + dz, th, r_nom) * 0.94 + bend)
            zz = rz + dz + dent_z * math.sin(th * 2.0 + rz) + (0.06 * math.sin(signed_a * 2.2) if broken_gap else 0.0)
            ring.append(bm.verts.new((math.cos(th) * rr, math.sin(th) * rr, zz)))
        rings.append(ring)
    n_p = len(rings)
    for i in range(n_p):
        r0, r1 = rings[i], rings[(i + 1) % n_p]
        for s in range(segs):
            s1 = (s + 1) % segs
            th = ((s + 0.5) / segs) * 2.0 * math.pi
            signed_a = ((th - 1.5 * math.pi + math.pi) % (2 * math.pi)) - math.pi
            if broken_gap and (g0 <= signed_a <= g1):
                continue
            bm.faces.new((r0[s], r0[s1], r1[s1], r1[s]))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh); obj.data.materials.append(mat)
    obj.rotation_euler = (math.radians(tilt_x), math.radians(tilt_y), 0.0)
    link_obj(obj, col); obj.parent = parent
    return obj


def make_hex_bolt_mesh(name, radius=0.030, height=0.034, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=radius, radius2=radius, depth=height)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.004, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, False)
    if mat:
        mesh.materials.append(mat)
    return mesh


# ---------------------------------------------------------------------------
# OPTION A+: THICK 3D CURLING WATER-CROWN SHELLS + CLUSTERED FOAM LUMPS
# ---------------------------------------------------------------------------
def build_3d_water_crowns(col_fx, col_bub, mats):
    """Organic irregular 3D water-splash fingers & fine droplet mist (ZERO butterfly triangle wings, ZERO cotton balls!)."""
    crown_anchors = []

    def make_liquid_finger(name, seed, p_start, dir_vec, length, r_base, r_tip, arch_z, curl_y, mat):
        r_loc = random.Random(seed)
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        nu, nv = 22, 10
        d = dir_vec.normalized()
        up = Vector((0.0, 0.0, 1.0))
        side_v = d.cross(up)
        if side_v.length < 0.01:
            side_v = Vector((0.0, 1.0, 0.0))
        side_v.normalize()
        up_v = side_v.cross(d).normalized()
        ph = r_loc.uniform(0.0, 6.28)
        rings = []
        for iu in range(nu + 1):
            u = iu / nu
            flare = math.sin(u * math.pi) ** 0.52
            rad_w = lerp(r_base, r_tip, u ** 0.72) * (0.52 + 1.12 * flare) * (0.78 + 0.42 * math.sin(u * 13.0 + ph))
            rad_h = rad_w * lerp(0.30, 0.14, u)
            center = p_start + d * (u * length) + up_v * (arch_z * (u ** 1.35) + 0.16 * math.sin(u * 9.0 + ph) * u) + Vector((0.0, curl_y * math.sin(u * math.pi * 0.85), 0.0))
            ring = []
            for iv in range(nv):
                th = (iv / nv) * 2.0 * math.pi
                rib = 1.0 + 0.44 * math.sin(th * 3.0 + u * 8.0 + ph) + 0.26 * math.cos(th * 5.0 - u * 11.0)
                pt = center + side_v * (math.cos(th) * rad_w * rib) + up_v * (math.sin(th) * rad_h * rib)
                ring.append((bm.verts.new(pt), u, iv / nv))
                if u > 0.14 and r_loc.random() < 0.46:
                    crown_anchors.append((pt.copy(), u))
            rings.append(ring)
        for iu in range(nu):
            for iv in range(nv):
                iv1 = (iv + 1) % nv
                a, b, c, d_n = rings[iu][iv], rings[iu + 1][iv], rings[iu + 1][iv1], rings[iu][iv1]
                f = bm.faces.new((a[0], b[0], c[0], d_n[0]))
                for lp, node in zip(f.loops, (a, b, c, d_n)):
                    lp[uv].uv = (node[1], node[2])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, True)
        obj = bpy.data.objects.new(name, mesh); obj.data.materials.append(mat)
        obj.visible_shadow = False
        return link_obj(obj, col_fx)

    rng_f = random.Random(55101)
    for side in (-1.0, +1.0):
        # 3 asymmetric wave clusters per side (kills uniform peacock-fan symmetry — dark ocean gaps between waves!)
        clusters = (
            [(-0.08, 0.56, 1.5, 3.8), (0.30, 0.88, 1.1, 2.8), (-0.48, -0.14, 1.2, 3.0)]
            if side < 0
            else [(-0.24, 0.28, 1.4, 3.7), (0.34, 0.72, 0.9, 2.4), (-0.56, -0.22, 1.0, 2.6)]
        )
        for i in range(38):
            emin, emax, lmin, lmax = clusters[0 if i < 20 else (1 if i < 30 else 2)]
            elev = rng_f.uniform(emin, emax)
            fwd = rng_f.uniform(-0.78, 0.14)
            dv = Vector((side * 1.0, fwd, elev))
            p0 = Vector((side * rng_f.uniform(0.32, 0.54), rng_f.uniform(-0.46, 0.12), rng_f.uniform(-0.26, 0.26)))
            make_liquid_finger(
                f"LiquidJet3D_{'L' if side<0 else 'R'}_{i:02d}", 2000 + i * 37 + (0 if side < 0 else 900),
                p0, dv, rng_f.uniform(lmin, lmax), rng_f.uniform(0.14, 0.30), rng_f.uniform(0.008, 0.026),
                rng_f.uniform(-0.34, 0.64), rng_f.uniform(-0.58, -0.10), mats["water_crown"],
            )
        # 6 delicate wispy forward crests wrapping across pinched cheeks catching golden flash rim!
        for j in range(6):
            p0 = Vector((side * rng_f.uniform(0.28, 0.44), rng_f.uniform(-0.54, -0.34), rng_f.uniform(-0.26, 0.30)))
            dv = Vector((side * 0.80, -0.58, rng_f.uniform(-0.38, 0.58)))
            make_liquid_finger(
                f"LiquidCrestFwd_{'L' if side<0 else 'R'}_{j}", 4100 + j * 29 + (0 if side < 0 else 200),
                p0, dv, rng_f.uniform(0.65, 1.35), rng_f.uniform(0.09, 0.17), rng_f.uniform(0.010, 0.026),
                rng_f.uniform(-0.22, 0.38), rng_f.uniform(-0.28, -0.06), mats["water_crown"],
            )
        # Domain-warped billowing aerated whitewater plume (tighter Z, zero balloon overhang!)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 2.15, -0.12, 0.22))
        af = bpy.context.active_object; af.name = f"AeroFoamVol_{'L' if side<0 else 'R'}"
        af.scale = (3.3, 1.8, 1.85); bpy.ops.object.transform_apply(scale=True)
        af.data.materials.append(mats["aerofoam_vol"]); af.visible_shadow = False; link_obj(af, col_fx)

    def icosphere_tpl(subdiv, z_squash=1.0):
        bm_t = bmesh.new(); bmesh.ops.create_icosphere(bm_t, subdivisions=subdiv, radius=1.0)
        vs = [Vector((v.co.x, v.co.y, v.co.z * z_squash)) for v in bm_t.verts]
        fs = [[v.index for v in f.verts] for f in bm_t.faces]
        bm_t.free()
        return vs, fs

    tpl1_v, tpl1_f = icosphere_tpl(1)
    tpl2_v, tpl2_f = icosphere_tpl(2, 0.94)
    tpl3_v, tpl3_f = icosphere_tpl(3, 0.85)  # silky smooth slightly flattened underwater air bubbles!

    foam_verts, foam_faces = [], []
    rng_l = random.Random(77123)
    rng_l.shuffle(crown_anchors)
    idx = 0
    for anchor, u in crown_anchors[:2400]:
        for _ in range(4):
            ox, oy, oz = rng_l.gauss(0.0, 0.10), rng_l.gauss(-0.04, 0.08), rng_l.gauss(0.0, 0.10)
            rad = lerp(0.002, 0.008, rng_l.random() ** 2.3)
            off = idx * len(tpl1_v)
            for co in tpl1_v:
                foam_verts.append((anchor.x + ox + co.x * rad, anchor.y + oy + co.y * rad, anchor.z + oz + co.z * rad))
            for fi in tpl1_f:
                foam_faces.append((off + fi[0], off + fi[1], off + fi[2]))
            idx += 1
    fm_mesh = bpy.data.meshes.new("SprayMist_Clusters_3D")
    fm_mesh.from_pydata(foam_verts, [], foam_faces); fm_mesh.update(); set_smooth(fm_mesh, True)
    fm_obj = bpy.data.objects.new("SprayMist_Clusters_3D", fm_mesh); fm_obj.data.materials.append(mats["foam_lump"])
    fm_obj.visible_shadow = False; link_obj(fm_obj, col_fx)

    # Smooth multi-scale bubbles (subdiv=2 small, subdiv=3 hero — ZERO faceted hexagon bubbles!)
    bub_v, bub_f = [], []; rng_b = random.Random(42424); specs = []
    for i in range(1900):
        side = -1.0 if i % 2 == 0 else 1.0
        u = rng_b.random() ** 0.72
        specs.append((side * lerp(0.24, 3.6, u), rng_b.gauss(-0.30 * (1.0 - 0.5 * u), 0.34 + 0.40 * u), rng_b.gauss(0.14 * u, 0.22 + 0.72 * u), lerp(0.004, 0.022, rng_b.random() ** 2.5)))
    for i in range(2600):
        v = rng_b.random()
        specs.append((rng_b.gauss(0.40 + 0.50 * v, 0.16 + 0.34 * v), rng_b.gauss(0.28, 0.24 + 0.30 * v), lerp(2.08, 4.95, v), lerp(0.005, 0.052, rng_b.random() ** 2.4)))
    for i in range(36):
        zone = i % 3
        if zone == 0:
            specs.append((rng_b.uniform(-2.0, -0.9), rng_b.uniform(-0.8, 0.5), rng_b.uniform(0.9, 2.5), lerp(0.036, 0.092, rng_b.random() ** 1.6)))
        elif zone == 1:
            specs.append((rng_b.uniform(-1.8, -0.5), rng_b.uniform(-0.7, 0.5), rng_b.uniform(-2.9, -1.6), lerp(0.026, 0.068, rng_b.random() ** 1.8)))
        else:
            specs.append((rng_b.uniform(1.0, 2.2), rng_b.uniform(-0.6, 0.8), rng_b.uniform(1.2, 3.2), lerp(0.032, 0.085, rng_b.random() ** 1.7)))
    v_off = 0
    for bx, by, bz, br in specs:
        tv, tf = (tpl3_v, tpl3_f) if br >= 0.025 else (tpl2_v, tpl2_f)
        for co in tv:
            bub_v.append((bx + co.x * br, by + co.y * br, bz + co.z * br))
        for fi in tf:
            bub_f.append((v_off + fi[0], v_off + fi[1], v_off + fi[2]))
        v_off += len(tv)
    bm_mesh = bpy.data.meshes.new("SplashDroplets_Cloud")
    bm_mesh.from_pydata(bub_v, [], bub_f); bm_mesh.update(); set_smooth(bm_mesh, True)
    bm_obj = bpy.data.objects.new("SplashDroplets_Cloud", bm_mesh); bm_obj.data.materials.append(mats["air_bubble"])
    bm_obj.visible_shadow = False; link_obj(bm_obj, col_bub)


# ---------------------------------------------------------------------------
# OPTION B: SINGLE-FRAME MANTAFLOW FLIP LIQUID DOMAIN (RES=96, 12 COLLIDING FRAMES)
# ---------------------------------------------------------------------------
def build_mantaflow_flip(col_fx, hull_objs, mats, cache_dir):
    os.makedirs(cache_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.frame_start = 1; scene.frame_end = 12; scene.frame_set(1)

    # Collide only against main hull/domes (keeps Mantaflow voxelization super fast!)
    for ho in hull_objs:
        if ho.type != "MESH" or not (ho.name.startswith("Hull_Carbon") or ho.name.startswith("Dome_")):
            continue
        md = ho.modifiers.new("FluidEff", "FLUID")
        md.fluid_type = "EFFECTOR"
        md.effector_settings.effector_type = "COLLISION"
        md.effector_settings.use_plane_init = False

    # Domain enclosing waist blast
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.1))
    dom = bpy.context.active_object; dom.name = "FLIP_Domain"
    dom.scale = (7.2, 4.2, 5.2); bpy.ops.object.transform_apply(scale=True)
    link_obj(dom, col_fx)
    dm = dom.modifiers.new("Fluid", "FLUID"); dm.fluid_type = "DOMAIN"
    ds = dm.domain_settings
    ds.domain_type = "LIQUID"
    ds.resolution_max = 88
    ds.time_scale = 1.85
    ds.use_mesh = True
    ds.mesh_scale = 2
    ds.mesh_smoothen_pos = 1
    ds.mesh_smoothen_neg = 1
    ds.use_spray_particles = True
    ds.use_foam_particles = True
    ds.use_bubble_particles = True
    ds.cache_directory = cache_dir
    ds.cache_type = "ALL"
    ds.cache_mesh_format = "BOBJECT"
    dom.data.materials.append(mats["water_crown"])

    # Twin high-velocity colliding radial liquid inflow jets slamming outward from pinched waist!
    for side in (-1.0, +1.0):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.58, location=(side * 0.56, -0.18, 0.0))
        inf = bpy.context.active_object; inf.name = f"FLIP_Inflow_{'L' if side<0 else 'R'}"
        link_obj(inf, col_fx)
        im = inf.modifiers.new("Fluid", "FLUID"); im.fluid_type = "FLOW"
        fs = im.flow_settings
        fs.flow_type = "LIQUID"; fs.flow_behavior = "INFLOW"
        fs.use_initial_velocity = True
        fs.velocity_coord = (side * 18.0, -6.5, 3.6)
        inf.hide_render = True

    # Bake frames 1..12!
    t0 = time.time()
    bpy.context.view_layer.objects.active = dom
    dom.select_set(True)
    bpy.ops.fluid.bake_all()
    scene.frame_set(12)
    print(f"MANTA_BAKE_OK wall={time.time()-t0:.1f}s res=88 frame=12 verts={len(dom.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh().vertices)}", flush=True)


# ---------------------------------------------------------------------------
# HELPERS: OCEAN CEILING, GOD-RAYS, SHARDS, HOT SPARKS, COMPOSITOR 5.2
# ---------------------------------------------------------------------------
def make_uv_plane(name, width, height, mat, col, fx_only=True):
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap")
    v0 = bm.verts.new((-width * 0.5, 0.0, -height * 0.5))
    v1 = bm.verts.new((width * 0.5, 0.0, -height * 0.5))
    v2 = bm.verts.new((width * 0.5, 0.0, height * 0.5))
    v3 = bm.verts.new((-width * 0.5, 0.0, height * 0.5))
    f = bm.faces.new((v0, v1, v2, v3))
    for lp, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv].uv = c
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh); obj.data.materials.append(mat)
    if fx_only:
        obj.visible_shadow = False; obj.visible_diffuse = False; obj.visible_glossy = False; obj.visible_transmission = False
    return link_obj(obj, col)


def make_ocean_surface_mesh(name, mat, col):
    bm = bmesh.new(); segs = 64; w, d = 34.0, 26.0; grid = []
    for ix in range(segs + 1):
        x = (ix / segs - 0.5) * w; row = []
        for iy in range(segs + 1):
            y = (iy / segs - 0.5) * d
            z = math.sin(x * 0.55 + y * 0.35) * 0.28 + math.cos(x * 1.1 - y * 0.85) * 0.14
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for ix in range(segs):
        for iy in range(segs):
            bm.faces.new((grid[ix][iy], grid[ix + 1][iy], grid[ix + 1][iy + 1], grid[ix][iy + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh); obj.data.materials.append(mat)
    obj.location = (0.0, 4.8, 3.85); obj.rotation_euler = (math.radians(-4.5), math.radians(3.0), 0.0)
    return link_obj(obj, col)


def make_flying_shard(name, seed, length, width, thick, mat_cf, mat_edge, col):
    rng = random.Random(seed); bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap")
    pts = [(-length * 0.5, -width * 0.15), (-length * 0.1, -width * 0.5), (length * 0.5, -width * 0.05), (length * 0.2, width * 0.5), (-length * 0.35, width * 0.32)]
    vs = [bm.verts.new((px + rng.uniform(-0.02, 0.02), py + rng.uniform(-0.02, 0.02), (px * py) * 0.8)) for px, py in pts]
    f = bm.faces.new(vs)
    for lp, (px, py) in zip(f.loops, pts):
        lp[uv].uv = ((px + length) * 0.14, (py + width) * 0.14)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, False)
    obj = bpy.data.objects.new(name, mesh); obj.data.materials.append(mat_cf); obj.data.materials.append(mat_edge)
    mod = obj.modifiers.new("Solid", "SOLIDIFY"); mod.thickness = thick; mod.material_offset = 1
    return link_obj(obj, col)


def setup_compositor_52(scene):
    tree = getattr(scene, "compositing_node_group", None)
    if tree is None:
        tree = bpy.data.node_groups.new("V3R3Comp", "CompositorNodeTree")
        scene.compositing_node_group = tree
    nodes = tree.nodes; links = tree.links; nodes.clear()
    if not any(getattr(it, "in_out", "") == "OUTPUT" for it in getattr(tree.interface, "items_tree", [])):
        tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = nodes.new("CompositorNodeRLayers")
    g_fog = nodes.new("CompositorNodeGlare")
    g_str = nodes.new("CompositorNodeGlare")
    out = nodes.new("NodeGroupOutput")

    def cfg(nd, gtype, thresh, size_val, strength, streaks=6, fade=0.88):
        if hasattr(nd, "glare_type"):
            nd.glare_type = gtype
        if hasattr(nd, "quality"):
            nd.quality = "HIGH"
        for sname, sval in (("Type", gtype.title().replace("_", " ")), ("Threshold", thresh), ("Strength", strength), ("Size", float(size_val)), ("Streaks", streaks), ("Fade", fade)):
            if sname in nd.inputs:
                try:
                    nd.inputs[sname].default_value = sval
                except Exception:
                    pass

    cfg(g_fog, "FOG_GLOW", 4.20, 6, 0.26)
    cfg(g_str, "STREAKS", 8.50, 6, 0.48, streaks=6, fade=0.86)
    links.new(rl.outputs["Image"], g_fog.inputs["Image"])
    links.new(g_fog.outputs["Image"], g_str.inputs["Image"])
    links.new(g_str.outputs["Image"], out.inputs[0])
    if hasattr(scene.render, "compositor_device"):
        scene.render.compositor_device = "CPU"
    if hasattr(scene.render, "compositor_precision"):
        scene.render.compositor_precision = "FULL"
    print("COMP_52_OK device=CPU", flush=True)


# ---------------------------------------------------------------------------
# BUILD & RENDER
# ---------------------------------------------------------------------------
def build_and_render(mode, tex_dir, ph_dir, out_path, samples, res_x, res_y, meta_path=""):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    clear_scene()
    scene = bpy.context.scene
    scene.render.resolution_x = res_x; scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Punchy"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.44

    col_sub = get_col("Submersible")
    col_fx = get_col("WaterSplash")
    col_bub = get_col("Bubbles")
    col_env = get_col("OceanEnv")
    col_l = get_col("Lighting")

    mats = build_materials(tex_dir, ph_dir)

    # 1. RICH CERULEAN-CYAN OCEAN WORLD (VOID<25 ~ 3-6%, bot_rgb ~ [30,64,83], zero milky pastel wash!)
    world = bpy.data.worlds.new("CeruleanOceanR3")
    scene.world = world; wnt = ensure_nt(world); wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    bg = wnt.nodes.new("ShaderNodeBackground"); bg.inputs["Strength"].default_value = 0.80
    tc = wnt.nodes.new("ShaderNodeTexCoord"); sep = wnt.nodes.new("ShaderNodeSeparateXYZ"); wnt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    mr = wnt.nodes.new("ShaderNodeMapRange"); mr.clamp = True; mr.inputs["From Min"].default_value = -0.58; mr.inputs["From Max"].default_value = 0.56
    wnt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    ramp = wnt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.00; ramp.color_ramp.elements[0].color = (0.005, 0.036, 0.088, 1.0)
    ramp.color_ramp.elements.new(0.45).color = (0.014, 0.118, 0.215, 1.0)
    ramp.color_ramp.elements[2].position = 0.90; ramp.color_ramp.elements[2].color = (0.068, 0.405, 0.540, 1.0)
    wnt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    wnt.links.new(ramp.outputs["Color"], bg.inputs["Color"]); wnt.links.new(bg.outputs["Background"], wout.inputs["Surface"])

    make_ocean_surface_mesh("Ocean_Surface_Ceiling", mats["ocean_surface"], col_env)
    for gi, (gx, gy, gz, gw, gh, ry) in enumerate((
        (-2.20, 3.3, 3.15, 0.70, 7.6, 0.40),
        (-1.50, 3.4, 3.20, 0.80, 8.0, 0.34),
        (-0.85, 3.6, 3.22, 0.64, 7.6, 0.28),
    )):
        gr = make_uv_plane(f"GodRay_{gi}", gw, gh, mats["godray"], col_env)
        gr.location = (gx, gy, gz); gr.rotation_euler = (0.0, ry, 0.0)

    # 2. CATASTROPHIC RIGID-COLLAR ANGULARLY BUCKLED SUBMERSIBLE (~71 deg nose-down diagonal!)
    sub_root = bpy.data.objects.new("Sub_Root", None)
    sub_root.rotation_euler = (math.radians(5.0), math.radians(18.5), math.radians(-8.0))
    link_obj(sub_root, col_sub)

    hull_objs = []
    hull_objs.append(make_torn_carbon_hull("Hull_Carbon_Torn", mats["carbon"], mats["carbon_edge"], mats["hull_interior"], col_sub, sub_root))
    build_internal_guts(col_sub, sub_root, mats["hull_interior"], mats["rib_steel"], mats["pipe_copper"])
    for tag, z0, z1 in (("Top", 1.72, 1.84), ("Bot", -1.84, -1.72)):
        hull_objs.append(make_rigid_band(f"Yellow_Band_{tag}", z0, z1, R_OUT + 0.014, 4, 128, mats["yellow"], col_sub, sub_root))
    for tag, th_s in (("Side_L", math.pi - 0.04), ("Side_R", 0.04)):
        hull_objs.append(make_side_seam_strip(f"Yellow_Seam_{tag}", th_s, 0.070, mats["yellow"], col_sub, sub_root))

    # 6 slim flanged gunmetal ribs — modest tilt so ZERO ribs ever poke outside pinched hull!
    rib_specs = [
        (-1.42, None, 0.0, 0.0, 0.02),
        (-0.96, (-0.22, 0.36), -5.0, 3.5, 0.02),     # SNAPPED & bent!
        (-0.46, (-0.40, 0.16), 5.5, -3.5, -0.02),    # SNAPPED!
        (0.46, (-0.18, 0.42), -5.0, 3.0, 0.02),      # SNAPPED!
        (0.96, None, -3.0, 2.0, 0.015),
        (1.42, None, 1.5, -1.0, 0.0),
    ]
    for ri, (rz, gap, tx, ty, dz) in enumerate(rib_specs):
        hull_objs.append(make_snapped_rib(f"Steel_Rib_{ri}", rz, gap, tx, ty, dz, mats["rib_steel"], col_sub, sub_root))

    # 48 frayed multi-ply torn carbon flaps curled tightly hugging the narrower hourglass breach!
    rng_f = random.Random(62026)
    for fi in range(48):
        z_lip = rng_f.uniform(-1.54, 1.54)
        zn = z_lip / 1.56
        ang_lim = 0.76 * (max(0.0, 1.0 - min(1.0, zn * zn)) ** 0.58)
        side_s = rng_f.choice((-1.0, 1.0))
        th_lip = 1.5 * math.pi + side_s * rng_f.uniform(0.76 * ang_lim, 1.06 * ang_lim)
        curl = rng_f.choice((-0.18, 0.16, 0.24, -0.08))
        hull_objs.append(make_peeled_carbon_flap(
            f"Carbon_Flap_{fi:02d}", 9000 + fi * 17, z_lip, th_lip,
            rng_f.uniform(0.16, 0.36), rng_f.uniform(0.08, 0.18), curl,
            mats["carbon"], mats["carbon_edge"], col_sub, sub_root,
        ))

    # Sleeker machined titanium domes (0.80 height) + 28 hex bolts + bow viewport!
    bolt_mesh = make_hex_bolt_mesh("Collar_Bolt", 0.030, 0.034, mats["bolt"])
    for sgn in (+1, -1):
        tag = "Aft_Top" if sgn > 0 else "Bow_Bot"
        ez = sgn * HULL_HALF
        fl_prof = [
            (0.84, ez - sgn * 0.12), (1.024, ez - sgn * 0.12), (1.046, ez - sgn * 0.06),
            (1.054, ez + sgn * 0.03), (1.032, ez + sgn * 0.10), (0.94, ez + sgn * 0.12), (0.84, ez + sgn * 0.12),
        ]
        hull_objs.append(make_lathe_z(f"Flange_{tag}", fl_prof, 128, mats["titanium"], col_sub, sub_root))
        max_a = (math.pi * 0.5) if sgn > 0 else (math.pi * 0.5 - 0.46)
        dh = 0.80
        dp = [(math.cos(lerp(0.0, max_a, k / 32.0)) * 0.99, ez + sgn * (0.06 + math.sin(lerp(0.0, max_a, k / 32.0)) * dh)) for k in range(33)]
        dp += [(math.cos(lerp(0.0, max_a, k / 32.0)) * 0.91, ez + sgn * (0.06 + math.sin(lerp(0.0, max_a, k / 32.0)) * (dh - 0.06))) for k in range(32, -1, -1)]
        hull_objs.append(make_lathe_z(f"Dome_{tag}", dp, 128, mats["titanium"], col_sub, sub_root))
        for bi in range(28):
            a = (bi / 28.0) * 2.0 * math.pi
            bo = bpy.data.objects.new(f"Bolt_{tag}_{bi:02d}", bolt_mesh)
            bo.location = (math.cos(a) * 1.006, math.sin(a) * 1.006, ez + sgn * 0.114)
            link_obj(bo, col_sub); bo.parent = sub_root
        if sgn < 0:
            bpy.ops.mesh.primitive_torus_add(major_segments=72, minor_segments=14, major_radius=0.435, minor_radius=0.056, location=(0.0, 0.0, ez - 0.78))
            bz = bpy.context.active_object; bz.name = "Viewport_Bezel"; bz.data.materials.append(mats["dark_ti"]); set_smooth(bz.data, True); link_obj(bz, col_sub); bz.parent = sub_root
            hull_objs.append(make_lathe_z("Viewport_Acrylic", [(0.0, ez - 0.70), (0.425, ez - 0.70), (0.31, ez - 0.94), (0.0, ez - 0.94)], 64, mats["viewport"], col_sub, sub_root))

    # 3. SPLASH PIVOT: OPTION A+ (3D Curling Water Crowns) OR OPTION B (Mantaflow FLIP!)
    if mode == "option_b":
        build_mantaflow_flip(col_fx, hull_objs, mats, os.path.join(os.path.dirname(os.path.abspath(out_path)), "_manta_cache"))
    else:
        build_3d_water_crowns(col_fx, col_bub, mats)

    # 28 crisp spinning loose carbon shards tightly orbiting waist implosion (no stray upper-left tic-tac!)
    rng_s = random.Random(31337)
    for i in range(28):
        side = -1.0 if rng_s.random() < 0.5 else 1.0
        sh = make_flying_shard(
            f"Shard_{i:02d}", 8800 + i * 19,
            rng_s.uniform(0.05, 0.21), rng_s.uniform(0.035, 0.12), rng_s.uniform(0.010, 0.020),
            mats["carbon"], mats["carbon_edge"], col_sub,
        )
        u = rng_s.random()
        sh.location = (side * lerp(0.32, 1.85, u), rng_s.uniform(-0.9, 0.3), rng_s.gauss(0.0, 0.52))
        sh.rotation_euler = (rng_s.uniform(0, 6.28), rng_s.uniform(0, 6.28), rng_s.uniform(0, 6.28))

    # 4. COMPACT FORWARD STARBURST FLASH + HOT SPARK SPRAY
    bpy.ops.mesh.primitive_cube_add(size=0.50, location=(0.0, -0.28, 0.0))
    cv = bpy.context.active_object; cv.name = "Adiabatic_Core_Vol"
    cv.data.materials.append(mats["core_vol"]); cv.visible_shadow = False; link_obj(cv, col_fx)
    st = make_uv_plane("Core_Star_Hero", 1.50, 1.50, mats["core_star"], col_fx)
    st.location = (0.0, -0.56, 0.0)
    # 220 tiny incandescent golden adiabatic spark droplets radiating out of the pinch!
    bm_sp = bmesh.new()
    bmesh.ops.create_icosphere(bm_sp, subdivisions=1, radius=1.0)
    sv0 = [v.co.copy() for v in bm_sp.verts]; sf0 = [[v.index for v in f.verts] for f in bm_sp.faces]; bm_sp.free()
    spv, spf = [], []
    for i in range(220):
        ang = rng_s.uniform(0.0, 2.0 * math.pi)
        dist = lerp(0.06, 1.25, rng_s.random() ** 1.35)
        px = math.cos(ang) * dist * rng_s.uniform(0.45, 1.15)
        py = -0.36 + rng_s.uniform(-0.32, 0.24)
        pz = math.sin(ang) * dist * rng_s.uniform(0.55, 1.45)
        sr = lerp(0.004, 0.015, rng_s.random() ** 2.2)
        off = i * len(sv0)
        for co in sv0:
            spv.append((px + co.x * sr, py + co.y * sr, pz + co.z * sr))
        for fi in sf0:
            spf.append((off + fi[0], off + fi[1], off + fi[2]))
    sp_m = bpy.data.meshes.new("Core_Sparks"); sp_m.from_pydata(spv, [], spf); sp_m.update()
    sp_o = bpy.data.objects.new("Core_Sparks", sp_m); sp_o.data.materials.append(mats["hot_spark"])
    sp_o.visible_shadow = False; link_obj(sp_o, col_fx)

    # 5. LIGHTING: SUNLIT VORONOI CAUSTIC + NEUTRAL KEY (saves yellow bands!) + LIFTED CERULEAN LOWER FILL + WARM CORE!
    def add_area(name, loc, target, energy, color, sx, sy, spread_deg=65.0):
        ld = bpy.data.lights.new(name, "AREA"); ld.shape = "RECTANGLE"; ld.size = sx; ld.size_y = sy
        ld.energy = energy; ld.color = color; ld.spread = math.radians(spread_deg)
        lo = bpy.data.objects.new(name, ld); lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        link_obj(lo, col_l); return lo

    add_area("Key_Sun_Top", (2.4, -2.8, 8.8), (0.0, 0.0, 0.1), 2200.0, (0.98, 0.98, 0.96), 5.8, 3.2, 62.0)
    add_area("Sun_Dome_TopLeft", (-1.4, -3.5, 5.4), (0.50, -0.15, 2.55), 3200.0, (1.0, 0.99, 0.97), 2.8, 2.2, 38.0)
    add_area("Fill_Neutral_Front", (-0.8, -6.2, 0.8), (0.0, 0.0, 0.0), 160.0, (1.0, 0.96, 0.90), 5.0, 4.5, 95.0)
    add_area("Rim_Turquoise_Back", (-4.8, 5.2, 4.2), (0.0, 0.0, 0.2), 2600.0, (0.60, 0.95, 1.0), 8.0, 2.4, 58.0)
    add_area("Fill_Cerulean_Low", (3.8, -5.6, -5.2), (0.0, 0.0, -0.8), 490.0, (0.24, 0.72, 0.96), 7.8, 5.2, 130.0)
    add_area("Fill_Viewport_Bow", (-2.2, -5.4, -3.8), (-1.1, 0.0, -2.5), 760.0, (0.82, 0.95, 1.0), 2.8, 2.2, 68.0)

    c_ld = bpy.data.lights.new("Caustic_Gobo_Spot", "SPOT")
    c_ld.energy = 11800.0; c_ld.color = (0.88, 0.99, 1.0); c_ld.spot_size = math.radians(58.0); c_ld.spot_blend = 0.62; c_ld.shadow_soft_size = 0.05
    cnt = ensure_nt(c_ld); cnt.nodes.clear()
    co = cnt.nodes.new("ShaderNodeOutputLight"); cem = cnt.nodes.new("ShaderNodeEmission"); cem.inputs["Color"].default_value = (0.88, 0.99, 1.0, 1.0)
    ctc = cnt.nodes.new("ShaderNodeTexCoord"); cvor = cnt.nodes.new("ShaderNodeTexVoronoi"); cvor.feature = "DISTANCE_TO_EDGE"; cvor.inputs["Scale"].default_value = 8.0
    cnt.links.new(ctc.outputs["Normal"], cvor.inputs["Vector"])
    crmp = cnt.nodes.new("ShaderNodeValToRGB"); crmp.color_ramp.elements[0].position = 0.02; crmp.color_ramp.elements[0].color = (2.6, 2.6, 2.6, 1.0); crmp.color_ramp.elements[1].position = 0.16; crmp.color_ramp.elements[1].color = (0.35, 0.35, 0.35, 1.0)
    cnt.links.new(cvor.outputs["Distance"], crmp.inputs["Fac"]); cnt.links.new(crmp.outputs["Color"], cem.inputs["Strength"]); cnt.links.new(cem.outputs["Emission"], co.inputs["Surface"])
    c_lo = bpy.data.objects.new("Caustic_Gobo_Spot", c_ld); c_lo.location = (0.6, -1.8, 7.6)
    c_lo.rotation_euler = (Vector((0.2, 0.0, 0.9)) - c_lo.location).to_track_quat("-Z", "Y").to_euler()
    link_obj(c_lo, col_l)

    for idx, (loc_p, en, col_p, rad_p) in enumerate((
        ((0.0, -0.38, 0.0), 620.0, (1.0, 0.80, 0.34), 0.14),
        ((0.0, -0.76, 0.0), 440.0, (1.0, 0.56, 0.14), 0.22),
        ((0.0, 0.22, 0.0), 75.0, (1.0, 0.56, 0.12), 0.24),
    )):
        pl = bpy.data.lights.new(f"Core_Point_{idx}", "POINT"); pl.energy = en; pl.color = col_p; pl.shadow_soft_size = rad_p
        po = bpy.data.objects.new(f"Core_Point_{idx}", pl); po.location = loc_p; link_obj(po, col_l)

    # 6. CAMERA (78-80% vertical fill, full bow viewport glass dome peeking cleanly + top bubble wake room!)
    cam_d = bpy.data.cameras.new("MainCam")
    cam_d.sensor_fit = "VERTICAL"; cam_d.sensor_height = 36.0; cam_d.clip_start = 0.05; cam_d.clip_end = 100.0
    cam_d.dof.use_dof = True; cam_d.dof.focus_distance = 7.3; cam_d.dof.aperture_fstop = 2.2
    cam_o = bpy.data.objects.new("MainCam", cam_d)
    cam_o.location = (0.18, -6.95, -0.56)
    cam_o.rotation_euler = (Vector((0.0, 0.0, 0.02)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    cam_d.lens = 36.0; link_obj(cam_o, get_col("Camera")); scene.camera = cam_o

    bpy.context.view_layer.update(); deps = bpy.context.evaluated_depsgraph_get(); cam_ev = cam_o.evaluated_get(deps)
    pts = [Vector((0, 0, -2.96)), Vector((0, 0, 2.88)), Vector((-1.05, 0, 1.8)), Vector((1.05, 0, -1.8))]
    us, vs = [], []
    for p in pts:
        ndc = world_to_camera_view(scene, cam_ev, sub_root.matrix_world @ p)
        us.append(ndc.x); vs.append(1.0 - ndc.y)
    fill_h = max(vs) - min(vs)
    print(f"V3R3_PREFLIGHT mode={mode} u=[{min(us):.3f},{max(us):.3f}] v=[{min(vs):.3f},{max(vs):.3f}] HULL_VERT_FILL={fill_h*100:.1f}%", flush=True)

    setup_compositor_52(scene)
    scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"; scene.render.threads_mode = "AUTO"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.045 if samples <= 24 else 0.026
    scene.cycles.adaptive_min_samples = 4 if samples <= 24 else 14
    scene.cycles.use_denoising = True; scene.cycles.denoiser = "OPENIMAGEDENOISE"
    try:
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception:
        pass
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.volume_bounces = 2
    scene.cycles.volume_step_rate = 3.0
    scene.cycles.volume_max_steps = 24
    scene.cycles.sample_clamp_direct = 26.0
    scene.cycles.sample_clamp_indirect = 8.0

    scene.render.filepath = out_path
    scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGB"
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t0
    print(f"V3R3_RENDER_DONE mode={mode} wall={dt:.1f}s res={res_x}x{res_y} samples={samples} bytes={os.path.getsize(out_path)}", flush=True)
    if meta_path:
        with open(meta_path, "w", encoding="utf-8") as fp:
            json.dump({"mode": mode, "wall_s": round(dt, 1), "samples": samples, "res": f"{res_x}x{res_y}", "hull_vert_fill_pct": round(fill_h * 100, 1), "u_bounds": [round(min(us), 3), round(max(us), 3)], "v_bounds": [round(min(vs), 3), round(max(vs), 3)]}, fp, indent=2)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("option_a", "option_b"), default="option_a")
    ap.add_argument("--tex", required=True)
    ap.add_argument("--assets", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--meta", default="")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res-x", type=int, default=1080)
    ap.add_argument("--res-y", type=int, default=1920)
    a = ap.parse_args(argv)
    build_and_render(a.mode, a.tex, a.assets, a.out, a.samples, a.res_x, a.res_y, a.meta)


if __name__ == "__main__":
    main()
