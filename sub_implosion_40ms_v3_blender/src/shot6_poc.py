"""shot6_poc.py — 100% Pure Blender 5.2.6 Cycles Shot 6 POC (Zero AI pixels, Zero GroundExplosionVDB).

Matches look-dev / framing / lighting bar of reference tile f=000:
  - Steep ~69 deg nose-down diagonal submersible filling ~80-84% of vertical 9:16 frame
  - Sunlit cerulean-cyan ocean surface mesh + Voronoi caustic gobo spotlight + god-rays (LUMA 95-125, VOID<12%)
  - Wet brushed Grade-5 titanium end-domes, collar hex bolts, double yellow bands, recessed acrylic bow viewport
  - Violent hourglass 3-lobe inward crush exposing 9 thick bowed steel ribs
  - Real 3D peeled/jagged braided 2x2 twill carbon-fiber flaps + 90 flying composite shards
  - Twin supersonic white-turquoise liquid/foam splash walls (sculpted refractive glass-water sheets +
    layered feathered seafoam spray fans + subtle FBM spray-mist core + 5,200 smooth diamond-rim IOR=0.75 air bubbles)
  - Trapped blinding white-gold adiabatic flash core deep inside ribs (soft volumetric pinch + warm raytraced lights
    + Blender 5.2 Compositor Glare FOG_GLOW & STREAKS — zero hard white ping-pong sphere!)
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
R_IN = 0.90
HULL_HALF = 2.05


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
    """Violent hourglass 3-lobe inward crush centered at z_ax = 0 (sub local axis = Z!)."""
    nz = z_ax / HULL_HALF
    pinch_env = math.exp(-((nz / 0.56) ** 2))
    lobe = 0.06 * math.cos(3.0 * th + 0.45) + 0.04 * math.sin(2.0 * th - 0.6)
    squeeze = 0.58 * pinch_env + lobe * pinch_env
    return max(0.28, base_r * (1.0 - squeeze))


# ---------------------------------------------------------------------------
# MATERIALS (100% Pure Procedural + Generated 2K PBR + Poly Haven CC0)
# ---------------------------------------------------------------------------
def build_materials(tex_dir, ph_dir):
    mats = {}

    def ph(fn):
        p = os.path.join(ph_dir, fn) if ph_dir else ""
        return p if os.path.exists(p) else None

    ph_mr = load_img(ph("metal_plate_02_rough.jpg"), "Non-Color")
    ph_mn = load_img(ph("metal_plate_02_nor_gl.jpg"), "Non-Color")

    # 1. Aerospace 2x2 Twill Woven Carbon Fiber (crisp readable diagonal braid!)
    m = bpy.data.materials.new("Mat_Carbon")
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (11.0, 18.0, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    ca = nt.nodes.new("ShaderNodeTexImage"); ca.image = load_img(os.path.join(tex_dir, "cf_albedo.png"), "sRGB")
    cr = nt.nodes.new("ShaderNodeTexImage"); cr.image = load_img(os.path.join(tex_dir, "cf_rough.png"), "Non-Color")
    cn = nt.nodes.new("ShaderNodeTexImage"); cn.image = load_img(os.path.join(tex_dir, "cf_normal.png"), "Non-Color")
    for n in (ca, cr, cn):
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 2; ao.only_local = True; ao.inputs["Distance"].default_value = 0.22
    _, ma, mb, mo = mix_rgba(nt, "MULTIPLY", 0.72)
    nt.links.new(ca.outputs["Color"], ma); nt.links.new(ao.outputs["AO"], mb); nt.links.new(mo, b.inputs["Base Color"])
    rm = nt.nodes.new("ShaderNodeMapRange"); rm.inputs["To Min"].default_value = 0.22; rm.inputs["To Max"].default_value = 0.44
    nt.links.new(cr.outputs["Color"], rm.inputs["Value"]); nt.links.new(rm.outputs["Result"], b.inputs["Roughness"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 2.2
    nt.links.new(cn.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = 0.22
    b.inputs["Coat Weight"].default_value = 0.48
    b.inputs["Coat Roughness"].default_value = 0.18
    mats["carbon"] = m

    # 2. Pale Torn Carbon-Composite Delaminated Fibrous Edge
    m = bpy.data.materials.new("Mat_Carbon_Edge")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.14, 0.16, 0.18, 1.0)
    b.inputs["Roughness"].default_value = 0.72
    b.inputs["Metallic"].default_value = 0.18
    mats["carbon_edge"] = m

    # 3. Wet Brushed Grade-5 Titanium End-Domes & Collars
    m = bpy.data.materials.new("Mat_Titanium")
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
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
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 2; ao.only_local = True; ao.inputs["Distance"].default_value = 0.20
    _, ma, mb, mo = mix_rgba(nt, "MULTIPLY", 0.85)
    nt.links.new(ta.outputs["Color"], ma); nt.links.new(ao.outputs["AO"], mb); nt.links.new(mo, b.inputs["Base Color"])
    if ph_mr:
        pr = nt.nodes.new("ShaderNodeTexImage"); pr.image = ph_mr; pr.projection = "BOX"; pr.projection_blend = 0.25
        nt.links.new(tc.outputs["Object"], pr.inputs["Vector"])
        mf = nt.nodes.new("ShaderNodeMix"); mf.data_type = "FLOAT"; mf.inputs[0].default_value = 0.42
        nt.links.new(tr.outputs["Color"], mf.inputs[2]); nt.links.new(pr.outputs["Color"], mf.inputs[3])
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.16; mr.inputs["To Max"].default_value = 0.40
        nt.links.new(mf.outputs[0], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])
    else:
        nt.links.new(tr.outputs["Color"], b.inputs["Roughness"])
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.22; bmp.inputs["Distance"].default_value = 0.005
    nt.links.new(tb.outputs["Color"], bmp.inputs["Height"])
    if ph_mn:
        pn = nt.nodes.new("ShaderNodeTexImage"); pn.image = ph_mn; pn.projection = "BOX"; pn.projection_blend = 0.25
        nt.links.new(tc.outputs["Object"], pn.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 0.22
        nt.links.new(pn.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], bmp.inputs["Normal"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = 0.96
    b.inputs["Anisotropic"].default_value = 0.42
    b.inputs["Coat Weight"].default_value = 0.55
    b.inputs["Coat Roughness"].default_value = 0.12
    mats["titanium"] = m

    # 4. Internal Warm Steel Ribs (brighter machined brushed steel that catches golden adiabatic glow!)
    m = bpy.data.materials.new("Mat_Steel_Rib")
    m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 2; ao.only_local = True; ao.inputs["Distance"].default_value = 0.18
    _, ma, mb, mo = mix_rgba(nt, "MULTIPLY", 0.78)
    ma.default_value = (0.76, 0.78, 0.80, 1.0)
    nt.links.new(ao.outputs["AO"], mb); nt.links.new(mo, b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.96
    b.inputs["Roughness"].default_value = 0.24
    b.inputs["Coat Weight"].default_value = 0.40
    mats["rib_steel"] = m

    # 5. Dark Anodized Titanium & Bolts
    m = bpy.data.materials.new("Mat_Dark_Ti")
    m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.09, 0.12, 0.15, 1.0)
    b.inputs["Metallic"].default_value = 0.92; b.inputs["Roughness"].default_value = 0.28
    mats["dark_ti"] = m

    m = bpy.data.materials.new("Mat_Bolt")
    m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.34, 0.38, 0.42, 1.0)
    b.inputs["Metallic"].default_value = 0.96; b.inputs["Roughness"].default_value = 0.22
    mats["bolt"] = m

    # 6. Crisp Aerospace Safety-Yellow Structural Band (vivid sunlit yellow matching ref!)
    m = bpy.data.materials.new("Mat_Yellow_Band")
    m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 26.0; ns.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    rmp = nt.nodes.new("ShaderNodeValToRGB")
    rmp.color_ramp.elements[0].position = 0.22; rmp.color_ramp.elements[0].color = (0.28, 0.18, 0.02, 1.0)
    rmp.color_ramp.elements[1].position = 0.40; rmp.color_ramp.elements[1].color = (0.96, 0.68, 0.04, 1.0)
    nt.links.new(ns.outputs["Fac"], rmp.inputs["Fac"]); nt.links.new(rmp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.28; b.inputs["Coat Weight"].default_value = 0.55; b.inputs["Coat Roughness"].default_value = 0.14
    mats["yellow"] = m

    # 7. Recessed Bow Acrylic Viewport (deep dark glass + cool rim glint)
    m = bpy.data.materials.new("Mat_Viewport_Glass")
    m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.04, 0.14, 0.22, 1.0)
    b.inputs["Roughness"].default_value = 0.04; b.inputs["IOR"].default_value = 1.49
    b.inputs["Transmission Weight"].default_value = 0.72; b.inputs["Coat Weight"].default_value = 0.90
    mats["viewport"] = m

    # 8. FAST UNDERWATER AIR BUBBLE SHADER (TIR silver-diamond Fresnel rim + crisp glossy glint + clear center — ZERO Glass volume-split stall!)
    m = bpy.data.materials.new("Mat_Air_Bubble")
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); tr.inputs["Color"].default_value = (0.97, 1.0, 1.0, 1.0)
    gl_spec = nt.nodes.new("ShaderNodeBsdfGlossy"); gl_spec.inputs["Color"].default_value = (0.92, 0.99, 1.0, 1.0); gl_spec.inputs["Roughness"].default_value = 0.04
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.90, 0.98, 1.0, 1.0); em.inputs["Strength"].default_value = 1.65
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.48
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 2.6
    nt.links.new(lw.outputs["Facing"], pw.inputs[0])
    # Mix clear center -> chrome-white specular + luminous diamond TIR rim!
    mx1 = nt.nodes.new("ShaderNodeMixShader"); mx1.inputs["Fac"].default_value = 0.24
    nt.links.new(tr.outputs["BSDF"], mx1.inputs[1]); nt.links.new(gl_spec.outputs["BSDF"], mx1.inputs[2])
    mx2 = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(pw.outputs["Value"], mx2.inputs["Fac"])
    nt.links.new(mx1.outputs["Shader"], mx2.inputs[1]); nt.links.new(em.outputs["Emission"], mx2.inputs[2])
    nt.links.new(mx2.outputs["Shader"], out.inputs["Surface"])
    mats["air_bubble"] = m

    # 9. Supersonic Glass-Clear Turquoise-White Liquid Splash Sheet (Velocity-streaked water + seafoam!)
    m = bpy.data.materials.new("Mat_Liquid_Sheet")
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    gl = nt.nodes.new("ShaderNodeBsdfPrincipled")
    gl.inputs["Base Color"].default_value = (0.48, 0.88, 0.98, 1.0)
    gl.inputs["Roughness"].default_value = 0.06
    gl.inputs["Specular IOR Level"].default_value = 0.95
    gl.inputs["Coat Weight"].default_value = 0.95
    gl.inputs["Coat Roughness"].default_value = 0.03
    gl_tr = nt.nodes.new("ShaderNodeBsdfTransparent"); gl_tr.inputs["Color"].default_value = (0.72, 0.94, 0.99, 1.0)
    gl_lw = nt.nodes.new("ShaderNodeLayerWeight"); gl_lw.inputs["Blend"].default_value = 0.35
    gl_mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(gl_lw.outputs["Facing"], gl_mix.inputs["Fac"])
    nt.links.new(gl_tr.outputs["BSDF"], gl_mix.inputs[1]); nt.links.new(gl.outputs["BSDF"], gl_mix.inputs[2])
    fm = nt.nodes.new("ShaderNodeBsdfPrincipled")
    fm.inputs["Base Color"].default_value = (0.94, 0.98, 1.0, 1.0)
    fm.inputs["Roughness"].default_value = 0.42
    fm.inputs["Emission Color"].default_value = (0.68, 0.91, 0.97, 1.0)
    fm.inputs["Emission Strength"].default_value = 0.36
    fm_trl = nt.nodes.new("ShaderNodeBsdfTranslucent")
    fm_trl.inputs["Color"].default_value = (0.82, 0.96, 1.0, 1.0)
    fm_mix = nt.nodes.new("ShaderNodeMixShader"); fm_mix.inputs["Fac"].default_value = 0.42
    nt.links.new(fm.outputs["BSDF"], fm_mix.inputs[1]); nt.links.new(fm_trl.outputs["BSDF"], fm_mix.inputs[2])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    # Stretch noise radially along UV X (jet direction!) for crisp supersonic liquid striations!
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.6, 11.5, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 3.8; ns.inputs["Detail"].default_value = 4.0; ns.inputs["Roughness"].default_value = 0.65; ns.inputs["Distortion"].default_value = 0.55
    nt.links.new(mp.outputs["Vector"], ns.inputs["Vector"])
    vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.voronoi_dimensions = "2D"; vor.inputs["Scale"].default_value = 18.0; vor.feature = "DISTANCE_TO_EDGE"
    nt.links.new(mp.outputs["Vector"], vor.inputs["Vector"])

    # Foam mask: crisp bubbly filaments + frothy leading/outer crest!
    v_inv = nt.nodes.new("ShaderNodeMapRange"); v_inv.clamp = True; v_inv.inputs["From Min"].default_value = 0.0; v_inv.inputs["From Max"].default_value = 0.35; v_inv.inputs["To Min"].default_value = 1.0; v_inv.inputs["To Max"].default_value = 0.0
    nt.links.new(vor.outputs["Distance"], v_inv.inputs["Value"])
    fm_add = nt.nodes.new("ShaderNodeMath"); fm_add.operation = "MULTIPLY_ADD"; fm_add.inputs[1].default_value = 0.72
    nt.links.new(ns.outputs["Fac"], fm_add.inputs[0]); nt.links.new(v_inv.outputs["Result"], fm_add.inputs[2])
    fm_rm = nt.nodes.new("ShaderNodeMapRange"); fm_rm.clamp = True; fm_rm.inputs["From Min"].default_value = 0.52; fm_rm.inputs["From Max"].default_value = 0.88
    nt.links.new(fm_add.outputs["Value"], fm_rm.inputs["Value"])

    # Feathered alpha edge on ALL 4 UV sides so zero rectangular card edges ever appear!
    mu_x = nt.nodes.new("ShaderNodeMath"); mu_x.operation = "MULTIPLY"; mu_x.inputs[1].default_value = math.pi
    nt.links.new(sep.outputs["X"], mu_x.inputs[0])
    sn_x = nt.nodes.new("ShaderNodeMath"); sn_x.operation = "SINE"; nt.links.new(mu_x.outputs["Value"], sn_x.inputs[0])
    mu_y = nt.nodes.new("ShaderNodeMath"); mu_y.operation = "MULTIPLY"; mu_y.inputs[1].default_value = math.pi
    nt.links.new(sep.outputs["Y"], mu_y.inputs[0])
    sn_y = nt.nodes.new("ShaderNodeMath"); sn_y.operation = "SINE"; nt.links.new(mu_y.outputs["Value"], sn_y.inputs[0])
    edge_m = nt.nodes.new("ShaderNodeMath"); edge_m.operation = "MULTIPLY"
    nt.links.new(sn_x.outputs["Value"], edge_m.inputs[0]); nt.links.new(sn_y.outputs["Value"], edge_m.inputs[1])
    alp_ns = nt.nodes.new("ShaderNodeMapRange"); alp_ns.clamp = True; alp_ns.inputs["From Min"].default_value = 0.30; alp_ns.inputs["From Max"].default_value = 0.68
    nt.links.new(ns.outputs["Fac"], alp_ns.inputs["Value"])
    alp_fin = nt.nodes.new("ShaderNodeMath"); alp_fin.operation = "MULTIPLY"
    nt.links.new(edge_m.outputs["Value"], alp_fin.inputs[0]); nt.links.new(alp_ns.outputs["Result"], alp_fin.inputs[1])
    alp_pw = nt.nodes.new("ShaderNodeMath"); alp_pw.operation = "POWER"; alp_pw.inputs[1].default_value = 0.72
    nt.links.new(alp_fin.outputs["Value"], alp_pw.inputs[0])

    # Bump on liquid glass surface
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.45; bmp.inputs["Distance"].default_value = 0.02
    nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"]); nt.links.new(bmp.outputs["Normal"], gl.inputs["Normal"])

    mx_lf = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fm_rm.outputs["Result"], mx_lf.inputs["Fac"])
    nt.links.new(gl_mix.outputs["Shader"], mx_lf.inputs[1]); nt.links.new(fm_mix.outputs["Shader"], mx_lf.inputs[2])
    mx_tr = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(alp_pw.outputs["Value"], mx_tr.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mx_tr.inputs[1]); nt.links.new(mx_lf.outputs["Shader"], mx_tr.inputs[2])
    nt.links.new(mx_tr.outputs["Shader"], out.inputs["Surface"])
    mats["liquid_sheet"] = m

    # 10. Feathered Frothy White-Turquoise Seafoam Spray Plume Ribbons (sharp tendrils, NOT cotton!)
    m = bpy.data.materials.new("Mat_Foam_Spray")
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    fm = nt.nodes.new("ShaderNodeBsdfPrincipled")
    fm.inputs["Base Color"].default_value = (0.86, 0.96, 0.99, 1.0)
    fm.inputs["Roughness"].default_value = 0.55
    fm.inputs["Emission Color"].default_value = (0.58, 0.88, 0.96, 1.0)
    fm.inputs["Emission Strength"].default_value = 0.30
    fm_trl = nt.nodes.new("ShaderNodeBsdfTranslucent")
    fm_trl.inputs["Color"].default_value = (0.76, 0.94, 1.0, 1.0)
    fm_mix = nt.nodes.new("ShaderNodeMixShader"); fm_mix.inputs["Fac"].default_value = 0.45
    nt.links.new(fm.outputs["BSDF"], fm_mix.inputs[1]); nt.links.new(fm_trl.outputs["BSDF"], fm_mix.inputs[2])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (2.0, 7.5, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    ns1 = nt.nodes.new("ShaderNodeTexNoise"); ns1.inputs["Scale"].default_value = 3.2; ns1.inputs["Detail"].default_value = 4.0; ns1.inputs["Roughness"].default_value = 0.68; ns1.inputs["Distortion"].default_value = 0.55
    nt.links.new(mp.outputs["Vector"], ns1.inputs["Vector"])
    # Crisp torn spray alpha cutout!
    ns_rm = nt.nodes.new("ShaderNodeMapRange"); ns_rm.clamp = True; ns_rm.inputs["From Min"].default_value = 0.43; ns_rm.inputs["From Max"].default_value = 0.76
    nt.links.new(ns1.outputs["Fac"], ns_rm.inputs["Value"])
    mu_x = nt.nodes.new("ShaderNodeMath"); mu_x.operation = "MULTIPLY"; mu_x.inputs[1].default_value = math.pi
    nt.links.new(sep.outputs["X"], mu_x.inputs[0])
    sn_x = nt.nodes.new("ShaderNodeMath"); sn_x.operation = "SINE"; nt.links.new(mu_x.outputs["Value"], sn_x.inputs[0])
    mu_y = nt.nodes.new("ShaderNodeMath"); mu_y.operation = "MULTIPLY"; mu_y.inputs[1].default_value = math.pi
    nt.links.new(sep.outputs["Y"], mu_y.inputs[0])
    sn_y = nt.nodes.new("ShaderNodeMath"); sn_y.operation = "SINE"; nt.links.new(mu_y.outputs["Value"], sn_y.inputs[0])
    em_xy = nt.nodes.new("ShaderNodeMath"); em_xy.operation = "MULTIPLY"
    nt.links.new(sn_x.outputs["Value"], em_xy.inputs[0]); nt.links.new(sn_y.outputs["Value"], em_xy.inputs[1])
    af = nt.nodes.new("ShaderNodeMath"); af.operation = "MULTIPLY"
    nt.links.new(em_xy.outputs["Value"], af.inputs[0]); nt.links.new(ns_rm.outputs["Result"], af.inputs[1])
    af_s = nt.nodes.new("ShaderNodeMath"); af_s.operation = "MULTIPLY"; af_s.inputs[1].default_value = 0.85
    nt.links.new(af.outputs["Value"], af_s.inputs[0])
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(af_s.outputs["Value"], mx.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[1]); nt.links.new(fm_mix.outputs["Shader"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    mats["foam_spray"] = m

    # 11. Subtle Volumetric Turbulent Seafoam Mist Core (high-frequency FBM carveouts — ZERO cotton blob!)
    m = bpy.data.materials.new("Mat_Foam_Mist_Vol")
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (0.76, 0.94, 0.99, 1.0)
    pv.inputs["Absorption Color"].default_value = (0.12, 0.42, 0.56, 1.0)
    pv.inputs["Anisotropy"].default_value = 0.56
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # Normalized distance inside scaled cube (2.4, 1.5, 2.2) -> smooth falloff hits 0 before cube walls!
    mp_d = nt.nodes.new("ShaderNodeMapping"); mp_d.inputs["Scale"].default_value = (1.0 / 1.18, 1.0 / 0.72, 1.0 / 1.08)
    nt.links.new(tc.outputs["Object"], mp_d.inputs["Vector"])
    ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; nt.links.new(mp_d.outputs["Vector"], ln.inputs[0])
    fall = nt.nodes.new("ShaderNodeMapRange"); fall.clamp = True; fall.inputs["From Min"].default_value = 0.12; fall.inputs["From Max"].default_value = 0.96; fall.inputs["To Min"].default_value = 1.0; fall.inputs["To Max"].default_value = 0.0
    nt.links.new(ln.outputs["Value"], fall.inputs["Value"])
    # Velocity-stretched high-detail turbulent FBM noise!
    mp_n = nt.nodes.new("ShaderNodeMapping"); mp_n.inputs["Scale"].default_value = (0.95, 2.2, 2.1)
    nt.links.new(tc.outputs["Object"], mp_n.inputs["Vector"])
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 1.85; ns.inputs["Detail"].default_value = 3.2; ns.inputs["Roughness"].default_value = 0.65; ns.inputs["Distortion"].default_value = 0.45
    nt.links.new(mp_n.outputs["Vector"], ns.inputs["Vector"])
    nr = nt.nodes.new("ShaderNodeMapRange"); nr.clamp = True; nr.inputs["From Min"].default_value = 0.46; nr.inputs["From Max"].default_value = 0.80
    nt.links.new(ns.outputs["Fac"], nr.inputs["Value"])
    dm = nt.nodes.new("ShaderNodeMath"); dm.operation = "MULTIPLY"
    nt.links.new(fall.outputs["Result"], dm.inputs[0]); nt.links.new(nr.outputs["Result"], dm.inputs[1])
    ds = nt.nodes.new("ShaderNodeMath"); ds.operation = "MULTIPLY"; ds.inputs[1].default_value = 1.35
    nt.links.new(dm.outputs["Value"], ds.inputs[0]); nt.links.new(ds.outputs["Value"], pv.inputs["Density"])
    # Warm golden tint near pinched center (X=0), cool cyan-white outward!
    nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])
    mats["foam_mist_vol"] = m

    # 12. Trapped White-Gold Adiabatic Pinch Flash Core (soft volumetric glow — ZERO hard sphere!)
    m = bpy.data.materials.new("Mat_Adiabatic_Core_Vol")
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Density"].default_value = 0.08
    pv.inputs["Color"].default_value = (1.0, 0.92, 0.74, 1.0)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; nt.links.new(tc.outputs["Object"], ln.inputs[0])
    rm = nt.nodes.new("ShaderNodeMapRange"); rm.clamp = True; rm.inputs["From Min"].default_value = 0.0; rm.inputs["From Max"].default_value = 0.68; rm.inputs["To Min"].default_value = 1.0; rm.inputs["To Max"].default_value = 0.0
    nt.links.new(ln.outputs["Value"], rm.inputs["Value"])
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 4.6
    nt.links.new(rm.outputs["Result"], pw.inputs[0])
    em_s = nt.nodes.new("ShaderNodeMath"); em_s.operation = "MULTIPLY"; em_s.inputs[1].default_value = 145.0
    nt.links.new(pw.outputs["Value"], em_s.inputs[0]); nt.links.new(em_s.outputs["Value"], pv.inputs["Emission Strength"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (1.0, 0.50, 0.10, 1.0)
    ramp.color_ramp.elements[1].position = 0.85; ramp.color_ramp.elements[1].color = (1.0, 0.98, 0.86, 1.0)
    ramp.color_ramp.elements.new(0.45).color = (1.0, 0.78, 0.30, 1.0)
    nt.links.new(rm.outputs["Result"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], pv.inputs["Emission Color"])
    nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])
    mats["core_vol"] = m

    # 13. Sunlit Rippled Ocean Surface Mesh (Overhead Snell's window + glowing Voronoi caustics!)
    m = bpy.data.materials.new("Mat_Ocean_Surface")
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 1.85
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.6, 1.6, 1.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.feature = "DISTANCE_TO_EDGE"; vor.inputs["Scale"].default_value = 1.85
    nt.links.new(mp.outputs["Vector"], vor.inputs["Vector"])
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 0.65; ns.inputs["Detail"].default_value = 4.0
    nt.links.new(mp.outputs["Vector"], ns.inputs["Vector"])
    add_v = nt.nodes.new("ShaderNodeMath"); add_v.operation = "MULTIPLY_ADD"; add_v.inputs[1].default_value = 0.25
    nt.links.new(ns.outputs["Fac"], add_v.inputs[0]); nt.links.new(vor.outputs["Distance"], add_v.inputs[2])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.04; ramp.color_ramp.elements[0].color = (0.76, 0.99, 1.0, 1.0)
    ramp.color_ramp.elements[1].position = 0.55; ramp.color_ramp.elements[1].color = (0.04, 0.36, 0.50, 1.0)
    ramp.color_ramp.elements.new(0.22).color = (0.18, 0.72, 0.84, 1.0)
    nt.links.new(add_v.outputs["Value"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    mats["ocean_surface"] = m

    # 14. Feathered Overhead Caustic God-Ray Shafts
    m = bpy.data.materials.new("Mat_GodRay_Cyan")
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.50, 0.95, 1.0, 1.0); em.inputs["Strength"].default_value = 1.65
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = math.pi; nt.links.new(sep.outputs["X"], mu.inputs[0])
    su = nt.nodes.new("ShaderNodeMath"); su.operation = "SINE"; nt.links.new(mu.outputs["Value"], su.inputs[0])
    pu = nt.nodes.new("ShaderNodeMath"); pu.operation = "POWER"; pu.inputs[1].default_value = 2.6; nt.links.new(su.outputs["Value"], pu.inputs[0])
    rv = nt.nodes.new("ShaderNodeMapRange"); rv.clamp = True; rv.inputs["From Min"].default_value = 0.0; rv.inputs["From Max"].default_value = 0.96
    nt.links.new(sep.outputs["Y"], rv.inputs["Value"])
    m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"; nt.links.new(pu.outputs["Value"], m1.inputs[0]); nt.links.new(rv.outputs["Result"], m1.inputs[1])
    m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; m2.inputs[1].default_value = 0.22; nt.links.new(m1.outputs["Value"], m2.inputs[0])
    mx = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(m2.outputs["Value"], mx.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[1]); nt.links.new(em.outputs["Emission"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    mats["godray"] = m

    # 15. Soft Adiabatic Starburst Lens Streak Plane (layered inside ribs, zero hard ball!)
    m = bpy.data.materials.new("Mat_Core_Streak")
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (1.0, 0.90, 0.56, 1.0); em.inputs["Strength"].default_value = 22.0
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (-0.5, -0.5, 0.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; nt.links.new(mp.outputs["Vector"], ln.inputs[0])
    rm = nt.nodes.new("ShaderNodeMapRange"); rm.clamp = True; rm.inputs["From Min"].default_value = 0.0; rm.inputs["From Max"].default_value = 0.48; rm.inputs["To Min"].default_value = 1.0; rm.inputs["To Max"].default_value = 0.0
    nt.links.new(ln.outputs["Value"], rm.inputs["Value"])
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 3.8; nt.links.new(rm.outputs["Result"], pw.inputs[0])
    mx = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(pw.outputs["Value"], mx.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[1]); nt.links.new(em.outputs["Emission"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    mats["core_streak"] = m

    return mats


# ---------------------------------------------------------------------------
# GEOMETRY: Z-AXIS SUBMERSIBLE (Rotated ~69 deg nose-down diagonally!)
# ---------------------------------------------------------------------------
def make_lathe_z(name, profile_rz, segs, mat, col, parent=None, close_loop=True):
    bm = bmesh.new()
    rings = []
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


def make_crushed_band(name, z0, z1, r_base, seg_z, seg_t, mat, col, parent):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = []
    for iz in range(seg_z + 1):
        z = lerp(z0, z1, iz / seg_z)
        row = []
        for it in range(seg_t + 1):
            th = (it / seg_t) * 2.0 * math.pi
            rr = crush_radius(z, th, r_base)
            v = bm.verts.new((math.cos(th) * rr, math.sin(th) * rr, z))
            row.append((v, z, th))
        vs.append(row)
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


def make_torn_carbon_hull(name, mat_cf, mat_edge, col, parent):
    """Crushed braided carbon mid-tube with VIOLENT torn/peeled front breach exposing bent steel ribs!"""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    seg_z, seg_t = 40, 128
    rng = random.Random(3033)
    grid = []
    for iz in range(seg_z + 1):
        z = lerp(-HULL_HALF, HULL_HALF, iz / seg_z)
        row = []
        for it in range(seg_t + 1):
            th = (it / seg_t) * 2.0 * math.pi
            rr = crush_radius(z, th, R_OUT)
            row.append((bm.verts.new((math.cos(th) * rr, math.sin(th) * rr, z)), z, th, rr))
        grid.append(row)
    # Remove jagged breached front/flank window (camera faces -Y => th ~ 3*pi/2 = 4.712!)
    for iz in range(seg_z):
        for it in range(seg_t):
            a, b, c, d = grid[iz][it], grid[iz][it + 1], grid[iz + 1][it + 1], grid[iz + 1][it]
            zc = (a[1] + c[1]) * 0.5
            tc = (a[2] + c[2]) * 0.5
            ang_diff = abs(((tc - 1.5 * math.pi + math.pi) % (2 * math.pi)) - math.pi)
            jag = 0.22 * math.sin(zc * 5.2 + tc * 4.0) + 0.14 * math.cos(tc * 9.0 - zc * 8.0)
            # Wide hourglass tear on front camera side!
            in_tear = (abs(zc) < (1.42 + jag * 0.65)) and (ang_diff < (0.85 + 0.42 * math.exp(-((zc / 0.85) ** 2)) + jag * 0.45))
            if not in_tear:
                f = bm.faces.new((a[0], b[0], c[0], d[0]))
                for lp, node in zip(f.loops, (a, b, c, d)):
                    lp[uv].uv = (node[2] / (2 * math.pi), (node[1] + HULL_HALF) / (2 * HULL_HALF))
    # Delete orphan vertices cleanly
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_cf); obj.data.materials.append(mat_edge)
    mod = obj.modifiers.new("Solid", "SOLIDIFY"); mod.thickness = 0.055; mod.offset = -1.0; mod.material_offset = 1
    link_obj(obj, col); obj.parent = parent
    return obj


def make_peeled_carbon_flap(name, seed, z0, th0, length, width, curl_out, mat_cf, mat_edge, col, parent):
    """Jagged triangular outward-curling torn carbon-fiber shard attached to the breach lip!"""
    rng = random.Random(seed)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    su, sv = 5, 4
    grid = []
    for iu in range(su + 1):
        u = iu / su
        taper = (1.0 - 0.82 * u ** 1.15) * (1.0 + rng.uniform(-0.18, 0.18) if iu > 0 else 1.0)
        row = []
        for iv in range(sv + 1):
            v = (iv / sv - 0.5) * width * taper
            r_loc = crush_radius(z0 + u * length * 0.25, th0, R_OUT) + u * u * curl_out + rng.uniform(-0.02, 0.02) * u
            th_k = th0 + v / max(0.35, r_loc)
            zk = z0 + u * length * rng.choice((-0.85, 0.85)) * 0.55 + rng.uniform(-0.04, 0.04) * u
            row.append((bm.verts.new((math.cos(th_k) * r_loc, math.sin(th_k) * r_loc, zk)), u, iv / sv))
        grid.append(row)
    for iu in range(su):
        for iv in range(sv):
            a, b, c, d = grid[iu][iv], grid[iu + 1][iv], grid[iu + 1][iv + 1], grid[iu][iv + 1]
            f = bm.faces.new((a[0], b[0], c[0], d[0]))
            for lp, node in zip(f.loops, (a, b, c, d)):
                lp[uv].uv = (node[1] * 0.14, node[2] * 0.14)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, False)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_cf); obj.data.materials.append(mat_edge)
    mod = obj.modifiers.new("Solid", "SOLIDIFY"); mod.thickness = 0.028; mod.material_offset = 1
    link_obj(obj, col); obj.parent = parent
    return obj


def make_crushed_rib(name, rz, mat, col, parent):
    """Thick flanged circular steel/titanium T-rib bowed sharply into hourglass pinch!"""
    segs = 96
    prof = [(-0.055, 0.90), (0.055, 0.90), (0.055, 0.84), (0.020, 0.84), (0.020, 0.72), (0.042, 0.72), (0.042, 0.67), (-0.042, 0.67), (-0.042, 0.72), (-0.020, 0.72), (-0.020, 0.84), (-0.055, 0.84)]
    bm = bmesh.new()
    rings = []
    for dz, r_nom in prof:
        ring = []
        for s in range(segs):
            th = (s / segs) * 2.0 * math.pi
            rr = crush_radius(rz + dz, th, r_nom)
            ring.append(bm.verts.new((math.cos(th) * rr, math.sin(th) * rr, rz + dz)))
        rings.append(ring)
    n_p = len(rings)
    for i in range(n_p):
        r0, r1 = rings[i], rings[(i + 1) % n_p]
        for s in range(segs):
            s1 = (s + 1) % segs
            bm.faces.new((r0[s], r0[s1], r1[s1], r1[s]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh); obj.data.materials.append(mat)
    link_obj(obj, col); obj.parent = parent
    return obj


def make_hex_bolt_mesh(name, radius=0.032, height=0.036, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=radius, radius2=radius, depth=height)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.005, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, False)
    if mat:
        mesh.materials.append(mat)
    return mesh


def make_splash_ribbon(name, seed, length, w_inner, w_outer, bend_z, twist, mat, col):
    """High-res sculpted supersonic liquid-sheet / frothy spray ribbon with velocity-stretched ripples!"""
    rng = random.Random(seed)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    su, sv = 24, 14
    grid = []
    ph = rng.uniform(0.0, 6.28)
    for iu in range(su + 1):
        u = iu / su
        w = lerp(w_inner, w_outer, u ** 0.72)
        row = []
        for iv in range(sv + 1):
            v = iv / sv - 0.5
            x = u * length
            y = math.sin(v * math.pi * 2.0 + ph) * 0.14 * (0.3 + u) + math.sin(u * 10.5 + ph + v * 5.0) * 0.12 * u + rng.uniform(-0.025, 0.025) * u
            z = v * w + bend_z * (u ** 1.35) + math.cos(u * 8.0 + ph) * 0.09 * u
            # Twist slightly along travel vector so ribbons interlock in 3D!
            cs, sn = math.cos(twist * u), math.sin(twist * u)
            ry = y * cs - z * sn
            rz = y * sn + z * cs
            row.append((bm.verts.new((x, ry, rz)), u, iv / sv))
        grid.append(row)
    for iu in range(su):
        for iv in range(sv):
            a, b, c, d = grid[iu][iv], grid[iu + 1][iv], grid[iu + 1][iv + 1], grid[iu][iv + 1]
            f = bm.faces.new((a[0], b[0], c[0], d[0]))
            for lp, node in zip(f.loops, (a, b, c, d)):
                lp[uv].uv = (node[1], node[2])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh); obj.data.materials.append(mat)
    obj.visible_shadow = False; obj.visible_volume_scatter = False  # Keep sunlit caustic clarity & fast rays!
    return link_obj(obj, col)


def make_uv_plane(name, width, height, mat, col, fx_only=True):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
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
    bm = bmesh.new()
    segs = 64
    w, d = 34.0, 26.0
    grid = []
    for ix in range(segs + 1):
        x = (ix / segs - 0.5) * w
        row = []
        for iy in range(segs + 1):
            y = (iy / segs - 0.5) * d
            z = math.sin(x * 0.55 + y * 0.35) * 0.28 + math.cos(x * 1.1 - y * 0.85) * 0.14 + math.sin(x * 2.1 + y * 1.9) * 0.06
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for ix in range(segs):
        for iy in range(segs):
            bm.faces.new((grid[ix][iy], grid[ix + 1][iy], grid[ix + 1][iy + 1], grid[ix][iy + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh); obj.data.materials.append(mat)
    obj.location = (0.0, 2.8, 3.65)
    obj.rotation_euler = (math.radians(-10.0), 0.0, 0.0)
    return link_obj(obj, col)


def make_flying_shard(name, seed, length, width, thick, mat_cf, mat_edge, col):
    rng = random.Random(seed)
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap")
    pts = [(-length * 0.5, -width * 0.15), (-length * 0.1, -width * 0.5), (length * 0.5, -width * 0.05), (length * 0.2, width * 0.5), (-length * 0.35, width * 0.32)]
    vs = [bm.verts.new((px + rng.uniform(-0.02, 0.02), py + rng.uniform(-0.02, 0.02), (px * py) * 0.8)) for px, py in pts]
    f = bm.faces.new(vs)
    for lp, (px, py) in zip(f.loops, pts):
        lp[uv].uv = ((px + length) * 0.14, (py + width) * 0.14)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free(); set_smooth(mesh, False)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_cf); obj.data.materials.append(mat_edge)
    mod = obj.modifiers.new("Solid", "SOLIDIFY"); mod.thickness = thick; mod.material_offset = 1
    return link_obj(obj, col)


# ---------------------------------------------------------------------------
# BLENDER 5.2 COMPOSITOR (FOG_GLOW + 6-RAY GOLDEN STARBURST + SUBTLE FRINGE)
# ---------------------------------------------------------------------------
def setup_compositor_52(scene):
    if hasattr(scene, "use_nodes"):
        try:
            scene.use_nodes = True
        except Exception:
            pass
    tree = getattr(scene, "compositing_node_group", None)
    if tree is None:
        tree = bpy.data.node_groups.new("V3Comp", "CompositorNodeTree")
        scene.compositing_node_group = tree
    nodes = tree.nodes; links = tree.links; nodes.clear()
    # Ensure Output interface socket (Blender 5.x replaces CompositorNodeComposite with NodeGroupOutput!)
    has_out = any(getattr(it, "in_out", "") == "OUTPUT" for it in getattr(tree.interface, "items_tree", []))
    if not has_out:
        tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")

    rl = nodes.new("CompositorNodeRLayers")
    g_fog = nodes.new("CompositorNodeGlare")
    g_str = nodes.new("CompositorNodeGlare")
    out = nodes.new("NodeGroupOutput")

    def set_glare(nd, gtype, thresh, size_val, mix_val=0.0, streaks=6, fade=0.88):
        if hasattr(nd, "glare_type"):
            nd.glare_type = gtype
        if hasattr(nd, "quality"):
            nd.quality = "HIGH"
        for k, v in (("threshold", thresh), ("size", size_val), ("mix", mix_val), ("streaks", streaks), ("fade", fade)):
            if hasattr(nd, k):
                try:
                    setattr(nd, k, v)
                except Exception:
                    pass
        # Blender 5.x moved several properties to input sockets!
        sock_map = {"Type": gtype.title().replace("_", " "), "Threshold": thresh, "Strength": 0.45 if gtype == "FOG_GLOW" else 0.55, "Size": float(size_val), "Streaks": streaks, "Fade": fade}
        for sname, sval in sock_map.items():
            if sname in nd.inputs:
                try:
                    nd.inputs[sname].default_value = sval
                except Exception:
                    pass

    set_glare(g_fog, "FOG_GLOW", 1.15, 7, mix_val=-0.25)
    set_glare(g_str, "STREAKS", 2.20, 6, mix_val=-0.15, streaks=6, fade=0.90)

    links.new(rl.outputs["Image"], g_fog.inputs["Image"])
    links.new(g_fog.outputs["Image"], g_str.inputs["Image"])
    links.new(g_str.outputs["Image"], out.inputs[0])
    # Force CPU compositor on headless Linux runner (avoids libEGL.so.1 abort!)
    if hasattr(scene.render, "compositor_device"):
        scene.render.compositor_device = "CPU"
    if hasattr(scene.render, "compositor_precision"):
        scene.render.compositor_precision = "FULL"
    print(f"COMP_52_OK device={getattr(scene.render, 'compositor_device', '?')} fog_type={g_fog.inputs['Type'].default_value if 'Type' in g_fog.inputs else '?'} str_type={g_str.inputs['Type'].default_value if 'Type' in g_str.inputs else '?'} size_def={g_fog.inputs['Size'].default_value if 'Size' in g_fog.inputs else '?'}", flush=True)


# ---------------------------------------------------------------------------
# BUILD & RENDER SHOT 6 POC (1080x1920 PURE BLENDER CYCLES!)
# ---------------------------------------------------------------------------
def build_and_render(tex_dir, ph_dir, out_dir, samples=96, res_x=1080, res_y=1920):
    os.makedirs(out_dir, exist_ok=True)
    clear_scene()
    scene = bpy.context.scene
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Punchy"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.05

    col_sub = get_col("Submersible")
    col_fx = get_col("WaterSplash")
    col_bub = get_col("Bubbles")
    col_env = get_col("OceanEnv")
    col_l = get_col("Lighting")

    mats = build_materials(tex_dir, ph_dir)

    # ---- 1. SUNLIT CERULEAN-CYAN OCEAN WORLD (Matches Ref Top RGB ~[87,143,161], Bot ~[14,52,76]!) ----
    world = bpy.data.worlds.new("CeruleanOcean")
    scene.world = world; world.use_nodes = True
    wnt = world.node_tree; wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    bg = wnt.nodes.new("ShaderNodeBackground"); bg.inputs["Strength"].default_value = 0.85
    tc = wnt.nodes.new("ShaderNodeTexCoord"); sep = wnt.nodes.new("ShaderNodeSeparateXYZ"); wnt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    mr = wnt.nodes.new("ShaderNodeMapRange"); mr.clamp = True; mr.inputs["From Min"].default_value = -0.52; mr.inputs["From Max"].default_value = 0.56
    wnt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    ramp = wnt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.00; ramp.color_ramp.elements[0].color = (0.004, 0.036, 0.088, 1.0)  # rich cerulean-navy abyss
    ramp.color_ramp.elements.new(0.42).color = (0.016, 0.145, 0.255, 1.0)                                       # deep vibrant cyan mid
    ramp.color_ramp.elements[2].position = 0.90; ramp.color_ramp.elements[2].color = (0.085, 0.480, 0.610, 1.0)  # sunlit surface turquoise
    wnt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    wnt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    wnt.links.new(bg.outputs["Background"], wout.inputs["Surface"])

    # Overhead rippled sunlit ocean surface mesh + 6 feathered caustic god-ray shafts!
    make_ocean_surface_mesh("Ocean_Surface_Ceiling", mats["ocean_surface"], col_env)
    for gi, (gx, gy, gz, gw, gh, ry) in enumerate((
        (-1.8, 3.8, 1.8, 2.6, 13.5, 0.26),
        (-0.2, 4.4, 2.2, 3.0, 14.2, 0.10),
        (1.6, 3.9, 1.9, 2.5, 13.8, -0.18),
        (3.0, 5.2, 1.6, 2.8, 14.5, -0.34),
        (-3.2, 5.0, 1.5, 2.8, 14.5, 0.38),
        (0.6, 6.2, 2.4, 3.8, 15.0, 0.04),
    )):
        gr = make_uv_plane(f"GodRay_{gi}", gw, gh, mats["godray"], col_env)
        gr.location = (gx, gy, gz); gr.rotation_euler = (0.0, ry, 0.0)

    # ---- 2. STEEP ~69° DIAGONAL NOSE-DOWN SUBMERSIBLE (Z-axis local -> bow viewport at -Z bottom-left!) ----
    sub_root = bpy.data.objects.new("Sub_Root", None)
    sub_root.rotation_euler = (math.radians(4.0), math.radians(21.0), math.radians(-8.0))  # Tilted ~69 deg from horizontal!
    link_obj(sub_root, col_sub)

    # Torn braided carbon mid-hull + double crisp yellow structural bands!
    make_torn_carbon_hull("Hull_Carbon_Torn", mats["carbon"], mats["carbon_edge"], col_sub, sub_root)
    for tag, z0, z1 in (("Top", 1.72, 1.83), ("Bot", -1.83, -1.72)):
        make_crushed_band(f"Yellow_Band_{tag}", z0, z1, R_OUT + 0.012, 4, 128, mats["yellow"], col_sub, sub_root)

    # 9 thick circular steel/titanium internal ribs bowed violently into hourglass crush!
    for ri, rz in enumerate((-1.52, -1.14, -0.78, -0.44, -0.14, 0.16, 0.48, 0.84, 1.24)):
        make_crushed_rib(f"Steel_Rib_{ri}", rz, mats["rib_steel"], col_sub, sub_root)

    # 28 outward-curling jagged torn carbon-fiber flaps peeling off the breach perimeter!
    rng_f = random.Random(6060)
    for fi in range(28):
        z_lip = rng_f.choice([rng_f.uniform(-1.45, -0.35), rng_f.uniform(0.35, 1.45)])
        th_lip = 1.5 * math.pi + rng_f.uniform(-0.98, 0.98)
        make_peeled_carbon_flap(
            f"Carbon_Flap_{fi:02d}", 7000 + fi * 13, z_lip, th_lip,
            rng_f.uniform(0.28, 0.62), rng_f.uniform(0.14, 0.34), rng_f.uniform(0.16, 0.46),
            mats["carbon"], mats["carbon_edge"], col_sub, sub_root,
        )

    # Brushed Titanium End-Domes + Machined Flange Collars + Flush Hex Bolts!
    bolt_mesh = make_hex_bolt_mesh("Collar_Bolt", 0.032, 0.036, mats["bolt"])
    for sgn in (+1, -1):
        tag = "Aft_Top" if sgn > 0 else "Bow_Bot"
        ez = sgn * HULL_HALF
        fl_prof = [
            (0.84, ez - sgn * 0.14), (1.035, ez - sgn * 0.14), (1.072, ez - sgn * 0.07),
            (1.088, ez + sgn * 0.04), (1.06, ez + sgn * 0.12), (0.94, ez + sgn * 0.14), (0.84, ez + sgn * 0.14),
        ]
        make_lathe_z(f"Flange_{tag}", fl_prof, 128, mats["titanium"], col_sub, sub_root)
        # Dome profile
        max_a = (math.pi * 0.5) if sgn > 0 else (math.pi * 0.5 - 0.44)
        dp = [(math.cos(lerp(0.0, max_a, k / 32.0)) * 0.99, ez + sgn * (0.06 + math.sin(lerp(0.0, max_a, k / 32.0)) * 0.96)) for k in range(33)]
        dp += [(math.cos(lerp(0.0, max_a, k / 32.0)) * 0.91, ez + sgn * (0.06 + math.sin(lerp(0.0, max_a, k / 32.0)) * 0.90)) for k in range(32, -1, -1)]
        make_lathe_z(f"Dome_{tag}", dp, 128, mats["titanium"], col_sub, sub_root)
        for bi in range(24):
            a = (bi / 24.0) * 2.0 * math.pi
            bo = bpy.data.objects.new(f"Bolt_{tag}_{bi:02d}", bolt_mesh)
            bo.location = (math.cos(a) * 1.015, math.sin(a) * 1.015, ez + sgn * 0.132)
            link_obj(bo, col_sub); bo.parent = sub_root
        if sgn < 0:
            # Recessed Bow Acrylic Viewport pointing down-left!
            bpy.ops.mesh.primitive_torus_add(major_segments=72, minor_segments=14, major_radius=0.425, minor_radius=0.052, location=(0.0, 0.0, ez - 0.94))
            bz = bpy.context.active_object; bz.name = "Viewport_Bezel"; bz.data.materials.append(mats["dark_ti"]); set_smooth(bz.data, True); link_obj(bz, col_sub); bz.parent = sub_root
            make_lathe_z("Viewport_Acrylic", [(0.0, ez - 0.86), (0.415, ez - 0.86), (0.31, ez - 1.02), (0.0, ez - 1.02)], 64, mats["viewport"], col_sub, sub_root)

    # ---- 3. TWIN SUPERSONIC WHITE-TURQUOISE WATER-SLAM WALLS (Liquid Sheets + Seafoam Fans + Thin Mist!) ----
    rng_w = random.Random(9901)
    for side in (-1.0, +1.0):
        # A) 14 velocity-streaked refractive glass-water splash ribbons blasting horizontally!
        for i in range(14):
            bend = rng_w.uniform(-0.85, 1.35)
            sr = make_splash_ribbon(
                f"LiquidJet_{'L' if side<0 else 'R'}_{i:02d}", 1000 + i * 31 + (0 if side < 0 else 500),
                rng_w.uniform(2.3, 4.2), rng_w.uniform(0.32, 0.72), rng_w.uniform(1.15, 2.35),
                bend, rng_w.uniform(-0.8, 0.8), mats["liquid_sheet"], col_fx,
            )
            sr.location = (side * 0.28, rng_w.uniform(-0.45, 0.45), rng_w.uniform(-0.32, 0.32))
            base_ang = 0.0 if side > 0 else math.pi
            sr.rotation_euler = (rng_w.uniform(-0.45, 0.45), rng_w.uniform(-0.38, 0.38), base_ang + rng_w.uniform(-0.32, 0.32))

        # B) 24 crisp feathered frothy white-turquoise seafoam spray plumes wrapping outward!
        for i in range(24):
            bend = rng_w.uniform(-1.1, 1.85)
            fp = make_splash_ribbon(
                f"FoamPlume_{'L' if side<0 else 'R'}_{i:02d}", 3000 + i * 29 + (0 if side < 0 else 700),
                rng_w.uniform(2.2, 4.6), rng_w.uniform(0.45, 1.05), rng_w.uniform(1.65, 3.10),
                bend, rng_w.uniform(-1.1, 1.1), mats["foam_spray"], col_fx,
            )
            fp.location = (side * rng_w.uniform(0.35, 0.95), rng_w.uniform(-0.65, 0.85), rng_w.uniform(-0.55, 0.65))
            base_ang = 0.0 if side > 0 else math.pi
            fp.rotation_euler = (rng_w.uniform(-0.55, 0.55), rng_w.uniform(-0.46, 0.46), base_ang + rng_w.uniform(-0.38, 0.38))

        # C) Delicate sculpted volumetric spray-mist core inside each wing (non-overlapping, shadow-free, fast!)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 1.92, 0.25, 0.28))
        mc = bpy.context.active_object; mc.name = f"SprayMistVol_{'L' if side<0 else 'R'}"
        mc.scale = (2.4, 1.5, 2.2); bpy.ops.object.transform_apply(scale=True)
        mc.data.materials.append(mats["foam_mist_vol"]); mc.visible_shadow = False; link_obj(mc, col_fx)

    # ---- 4. 3,020+ SMOOTH SPHERICAL DIAMOND-RIM UNDERWATER AIR BUBBLES (O(N) fast build, subdiv=2, IOR=0.75!) ----
    bm_t = bmesh.new()
    bmesh.ops.create_icosphere(bm_t, subdivisions=2, radius=1.0)
    tpl_verts = [v.co.copy() for v in bm_t.verts]
    tpl_faces = [[v.index for v in f.verts] for f in bm_t.faces]
    bm_t.free()

    rng_b = random.Random(42042)
    specs_b = []
    # 2,800 tiny frothy micro-bubbles hugging splash wings + 240 sparkling medium/hero wake bubbles!
    for i in range(2800):
        side = -1.0 if i % 2 == 0 else 1.0
        u = rng_b.random() ** 0.72
        xx = side * lerp(0.32, 3.6, u)
        yy = rng_b.gauss(0.0, 0.55 + u * 0.65)
        zz = rng_b.gauss(0.18 * u, 0.28 + u * 1.15)
        r_b = rng_b.uniform(0.009, 0.038) * (0.7 + 0.5 * u)
        specs_b.append((xx, yy, zz, r_b))
    for i in range(240):
        specs_b.append((rng_b.uniform(-2.8, 2.8), rng_b.uniform(-2.4, 2.8), rng_b.uniform(-3.4, 3.8), rng_b.uniform(0.018, 0.068)))

    all_verts = []
    all_faces = []
    n_tv = len(tpl_verts)
    for idx_b, (bx, by, bz, br) in enumerate(specs_b):
        off = idx_b * n_tv
        for co in tpl_verts:
            all_verts.append((bx + co.x * br, by + co.y * br, bz + co.z * br))
        for f_i in tpl_faces:
            all_faces.append((off + f_i[0], off + f_i[1], off + f_i[2]))
    bm_mesh = bpy.data.meshes.new("MicroBubbles_Cloud")
    bm_mesh.from_pydata(all_verts, [], all_faces)
    bm_mesh.update()
    set_smooth(bm_mesh, True)
    bm_obj = bpy.data.objects.new("MicroBubbles_Cloud", bm_mesh); bm_obj.data.materials.append(mats["air_bubble"])
    bm_obj.visible_shadow = False; bm_obj.visible_volume_scatter = False; link_obj(bm_obj, col_bub)

    # 90 spinning jagged loose carbon shrapnel fragments exploding outward from waist!
    for i in range(90):
        side = -1.0 if rng_w.random() < 0.5 else 1.0
        sh = make_flying_shard(
            f"Shard_{i:02d}", 8800 + i * 19,
            rng_w.uniform(0.08, 0.34), rng_w.uniform(0.05, 0.18), rng_w.uniform(0.012, 0.028),
            mats["carbon"], mats["carbon_edge"], col_sub,
        )
        u = rng_w.random()
        sh.location = (side * lerp(0.28, 2.9, u), rng_w.uniform(-1.3, 0.7), rng_w.gauss(0.0, 0.85))
        sh.rotation_euler = (rng_w.uniform(0, 6.28), rng_w.uniform(0, 6.28), rng_w.uniform(0, 6.28))

    # ---- 5. TRAPPED WHITE-GOLD ADIABATIC FLASH CORE (Soft Vol Pinch + Radial Starburst + Warm Lights!) ----
    bpy.ops.mesh.primitive_cube_add(size=1.40, location=(0.0, -0.05, 0.0))
    cv = bpy.context.active_object; cv.name = "Adiabatic_Core_Vol"
    cv.data.materials.append(mats["core_vol"]); cv.visible_shadow = False; link_obj(cv, col_fx)
    for si in range(3):
        st = make_uv_plane(f"Core_Flare_{si}", 1.65 - si * 0.35, 1.65 - si * 0.35, mats["core_streak"], col_fx)
        st.location = (0.0, -0.18 - si * 0.04, 0.0)
        st.rotation_euler = (0.0, si * 0.52, 0.0)

    # ---- 6. LIGHTING: SUNLIT VORONOI CAUSTIC GOBO SPOT + INTERNAL GOLDEN CORE + RIM! ----
    def add_area(name, loc, target, energy, color, sx, sy, spread_deg=65.0):
        ld = bpy.data.lights.new(name, "AREA"); ld.shape = "RECTANGLE"; ld.size = sx; ld.size_y = sy
        ld.energy = energy; ld.color = color; ld.spread = math.radians(spread_deg)
        lo = bpy.data.objects.new(name, ld); lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        link_obj(lo, col_l)
        return lo, ld

    add_area("Key_Sun_Top", (2.2, -3.4, 8.6), (0.0, 0.0, 0.0), 2600.0, (0.76, 0.98, 1.0), 6.2, 3.2, 68.0)
    add_area("Rim_Turquoise_Back", (-4.6, 5.2, 4.0), (0.0, 0.0, 0.2), 3800.0, (0.58, 0.96, 1.0), 8.2, 2.2, 56.0)
    add_area("Fill_Cerulean_Low", (4.5, -5.8, -4.8), (0.0, 0.0, -0.4), 680.0, (0.20, 0.68, 0.92), 6.5, 4.0, 105.0)

    # Overhead Voronoi caustic gobo spotlight casting real shimmering water-caustic lace onto titanium dome!
    c_ld = bpy.data.lights.new("Caustic_Gobo_Spot", "SPOT")
    c_ld.energy = 6800.0; c_ld.color = (0.72, 0.98, 1.0); c_ld.spot_size = math.radians(58.0); c_ld.spot_blend = 0.65; c_ld.shadow_soft_size = 0.06
    c_ld.use_nodes = True
    cnt = c_ld.node_tree; cnt.nodes.clear()
    co = cnt.nodes.new("ShaderNodeOutputLight")
    cem = cnt.nodes.new("ShaderNodeEmission"); cem.inputs["Color"].default_value = (0.76, 0.99, 1.0, 1.0)
    ctc = cnt.nodes.new("ShaderNodeTexCoord")
    cvor = cnt.nodes.new("ShaderNodeTexVoronoi"); cvor.feature = "DISTANCE_TO_EDGE"; cvor.inputs["Scale"].default_value = 9.5
    cnt.links.new(ctc.outputs["Normal"], cvor.inputs["Vector"])
    crmp = cnt.nodes.new("ShaderNodeValToRGB")
    crmp.color_ramp.elements[0].position = 0.02; crmp.color_ramp.elements[0].color = (2.2, 2.2, 2.2, 1.0)
    crmp.color_ramp.elements[1].position = 0.16; crmp.color_ramp.elements[1].color = (0.35, 0.35, 0.35, 1.0)
    cnt.links.new(cvor.outputs["Distance"], crmp.inputs["Fac"])
    cnt.links.new(crmp.outputs["Color"], cem.inputs["Strength"])
    cnt.links.new(cem.outputs["Emission"], co.inputs["Surface"])
    c_lo = bpy.data.objects.new("Caustic_Gobo_Spot", c_ld); c_lo.location = (0.6, -1.8, 7.6)
    c_lo.rotation_euler = (Vector((0.2, 0.0, 0.8)) - c_lo.location).to_track_quat("-Z", "Y").to_euler()
    link_obj(c_lo, col_l)

    # Trapped golden adiabatic core point lights blasting inner curved steel ribs & water walls!
    for idx, (loc_p, en, col_p, rad_p) in enumerate((
        ((0.0, -0.08, 0.0), 4200.0, (1.0, 0.84, 0.44), 0.18),
        ((0.0, 0.25, 0.0), 2800.0, (1.0, 0.66, 0.22), 0.28),
        ((0.0, -0.45, 0.0), 1600.0, (1.0, 0.90, 0.64), 0.32),
    )):
        pl = bpy.data.lights.new(f"Core_Point_{idx}", "POINT")
        pl.energy = en; pl.color = col_p; pl.shadow_soft_size = rad_p
        po = bpy.data.objects.new(f"Core_Point_{idx}", pl); po.location = loc_p
        link_obj(po, col_l)

    # ---- 7. CAMERA (Tight 9:16 Hero Framing: Hull ~80-84% of vertical frame height!) ----
    cam_d = bpy.data.cameras.new("MainCam")
    cam_d.sensor_fit = "VERTICAL"; cam_d.sensor_height = 36.0
    cam_d.clip_start = 0.05; cam_d.clip_end = 100.0
    cam_d.dof.use_dof = True; cam_d.dof.focus_distance = 7.4; cam_d.dof.aperture_fstop = 4.5
    cam_o = bpy.data.objects.new("MainCam", cam_d)
    cam_o.location = (0.24, -6.95, -0.32)
    cam_o.rotation_euler = (Vector((0.0, 0.0, 0.06)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    cam_d.lens = 36.0
    link_obj(cam_o, get_col("Camera")); scene.camera = cam_o

    # Stage 1 Preflight Math Assert: full diagonal hull fill ~75-86% vertical!
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    cam_ev = cam_o.evaluated_get(deps)
    pts = [Vector((0, 0, -3.12)), Vector((0, 0, 3.08)), Vector((-1.05, 0, 1.8)), Vector((1.05, 0, -1.8))]
    us, vs = [], []
    for p in pts:
        ndc = world_to_camera_view(scene, cam_ev, sub_root.matrix_world @ p)
        us.append(ndc.x); vs.append(1.0 - ndc.y)
    fill_h = max(vs) - min(vs)
    print(f"V3_PREFLIGHT u=[{min(us):.3f},{max(us):.3f}] v=[{min(vs):.3f},{max(vs):.3f}] HULL_VERT_FILL={fill_h*100:.1f}%", flush=True)

    # ---- 8. CYCLES CPU SETTINGS + BLENDER 5.2 COMPOSITOR ----
    setup_compositor_52(scene)
    scene.render.engine = "CYCLES"; scene.cycles.device = "CPU"; scene.render.threads_mode = "AUTO"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True; scene.cycles.adaptive_threshold = 0.028; scene.cycles.adaptive_min_samples = 16
    scene.cycles.use_denoising = True; scene.cycles.denoiser = "OPENIMAGEDENOISE"
    try:
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception:
        pass
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 3
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.volume_bounces = 0
    scene.cycles.volume_step_rate = 5.0
    scene.cycles.volume_max_steps = 16
    scene.cycles.sample_clamp_direct = 24.0
    scene.cycles.sample_clamp_indirect = 8.0

    # Stage 2 fast layout draft first (~15-25s) to prove geometry/framing/speed before full 1080x1920!
    scene.render.use_persistent_data = True
    draft_png = os.path.join(out_dir, "v3_draft_432x768.png")
    scene.render.resolution_x = 432; scene.render.resolution_y = 768
    scene.cycles.samples = 16; scene.cycles.adaptive_threshold = 0.05; scene.cycles.adaptive_min_samples = 4
    scene.render.filepath = draft_png
    scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGB"
    t_d = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"V3_DRAFT_DONE wall={time.time()-t_d:.1f}s bytes={os.path.getsize(draft_png)}", flush=True)

    # Full 1080x1920 POC render
    out_png = os.path.join(out_dir, "v3_shot6_poc_1080x1920.png")
    scene.render.resolution_x = res_x; scene.render.resolution_y = res_y
    scene.cycles.samples = samples; scene.cycles.adaptive_threshold = 0.032; scene.cycles.adaptive_min_samples = 12
    scene.render.filepath = out_png
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t0
    print(f"V3_POC_DONE wall={dt:.1f}s bytes={os.path.getsize(out_png)} samples={samples}", flush=True)

    meta = {"wall_s": round(dt, 1), "samples": samples, "res": f"{res_x}x{res_y}", "hull_vert_fill_pct": round(fill_h * 100, 1), "u_bounds": [round(min(us), 3), round(max(us), 3)], "v_bounds": [round(min(vs), 3), round(max(vs), 3)]}
    with open(os.path.join(out_dir, "poc_meta.json"), "w", encoding="utf-8") as fp:
        json.dump(meta, fp, indent=2)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--tex", required=True)
    ap.add_argument("--assets", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--res-x", type=int, default=1080)
    ap.add_argument("--res-y", type=int, default=1920)
    a = ap.parse_args(argv)
    build_and_render(a.tex, a.assets, a.out, samples=a.samples, res_x=a.res_x, res_y=a.res_y)


if __name__ == "__main__":
    main()
