"""build_scene.py — Ultra-Real DhP0sJ3Bmkz-grade Blender 5.2.6 Cycles scene for sub_implosion_40ms.

Usage:
  blender -b --factory-startup --python-exit-code 1 -P sub_implosion_40ms/src/build_scene.py -- \
    --assets /tmp/sub_assets --out build_out --pack
"""
import argparse
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJ_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
TIMELINE_PATH = os.path.join(PROJ_DIR, "assets", "camera_timeline.json")

R_OUT = 1.00
R_IN = 0.91
HULL_L = 4.20
HULL_HALF = HULL_L * 0.5
CUT_T0 = -0.14 * math.pi
CUT_T1 = 0.64 * math.pi
CUT_X0 = -1.68
CUT_X1 = 1.68


def t2b(p):
    """Exact right-handed Three.js Y-up -> Blender Z-up mapping."""
    return Vector((float(p[0]), -float(p[2]), float(p[1])))


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(e1 - e0, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def buckle_delta(x, th, amt):
    if amt <= 1e-4:
        return 0.0
    nx = max(-1.0, min(1.0, x / HULL_HALF))
    ax_env = math.pow(max(0.0, math.cos(nx * math.pi * 0.5)), 1.2)
    seam_bias = 1.0 + 0.28 * math.exp(-((x - 1.12) / 0.82) ** 2)
    lobe3 = math.cos(3.0 * th + 0.52)
    lobe2 = math.cos(2.0 * th - 0.85)
    profile = -0.50 + 0.38 * lobe3 + 0.24 * lobe2
    twist = 0.07 * math.sin(x * 1.45 + th * 2.0)
    return max(-0.84, min(0.16, amt * ax_env * seam_bias * (profile + twist) * 1.08))


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_col(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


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


def set_interp(obj_or_data, data_path, mode="LINEAR"):
    ad = obj_or_data.animation_data
    if not ad or not ad.action:
        return
    # Blender 5.x layered action compatibility
    try:
        for fc in ad.action.fcurves:
            if data_path in fc.data_path:
                for kp in fc.keyframe_points:
                    kp.interpolation = mode
    except AttributeError:
        for layer in ad.action.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    for fc in cb.fcurves:
                        if data_path in fc.data_path:
                            for kp in fc.keyframe_points:
                                kp.interpolation = mode


def key_hide(obj, vis_ranges, total=720):
    """vis_ranges = list of (f_start, f_end) inclusive where object IS visible."""
    def is_vis(f):
        return any(a <= f <= b for a, b in vis_ranges)

    marks = {0, total - 1}
    for a, b in vis_ranges:
        for k in (a - 1, a, b, b + 1):
            if 0 <= k < total:
                marks.add(k)
    for f in sorted(marks):
        h = not is_vis(f)
        obj.hide_render = h
        obj.hide_viewport = h
        obj.keyframe_insert("hide_render", frame=f)
        obj.keyframe_insert("hide_viewport", frame=f)
    set_interp(obj, "hide_render", "CONSTANT")
    set_interp(obj, "hide_viewport", "CONSTANT")


# ---------------------------------------------------------------------------
# MATERIALS (DhP0sJ3Bmkz 10:1 ultra-real physical wear + crevice AO!)
# ---------------------------------------------------------------------------
def mix_rgba_node(nt, blend_type="MULTIPLY", factor=0.8):
    """Blender 4+/5.x safe RGBA ShaderNodeMix (explicit indices avoid FLOAT/RGBA 'A' name collision!)."""
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = blend_type
    m.inputs[0].default_value = factor
    return m, m.inputs[6], m.inputs[7], m.outputs[2]


def mix_float_node(nt, factor=0.5):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "FLOAT"
    m.inputs[0].default_value = factor
    return m, m.inputs[2], m.inputs[3], m.outputs[0]


def build_materials(tex_dir, ph_dir):
    mats = {}

    def ph(name):
        p = os.path.join(ph_dir, name) if ph_dir else ""
        return p if os.path.exists(p) else None

    ph_metal_rgh = load_img(ph("metal_plate_02_rough.jpg"), "Non-Color")
    ph_metal_nor = load_img(ph("metal_plate_02_nor_gl.jpg"), "Non-Color")
    ph_rust_rgh = load_img(ph("rusty_metal_02_rough.jpg"), "Non-Color")

    # 1. Woven Carbon-Fiber Pressure Hull (2x2 twill + resin micro-roughness + crevice AO)
    m = bpy.data.materials.new("Mat_Carbon")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (9.0, 5.5, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    cf_a = nt.nodes.new("ShaderNodeTexImage")
    cf_a.image = load_img(os.path.join(tex_dir, "cf_albedo.png"), "sRGB")
    cf_r = nt.nodes.new("ShaderNodeTexImage")
    cf_r.image = load_img(os.path.join(tex_dir, "cf_rough.png"), "Non-Color")
    cf_n = nt.nodes.new("ShaderNodeTexImage")
    cf_n.image = load_img(os.path.join(tex_dir, "cf_normal.png"), "Non-Color")
    for n in (cf_a, cf_r, cf_n):
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.16
    nt.links.new(cf_a.outputs["Color"], ao.inputs["Color"])
    _, ma_a, ma_b, ma_out = mix_rgba_node(nt, "MULTIPLY", 0.72)
    nt.links.new(cf_a.outputs["Color"], ma_a)
    nt.links.new(ao.outputs["AO"], ma_b)
    nt.links.new(ma_out, bsdf.inputs["Base Color"])

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.15
    nt.links.new(cf_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    # Clearcoat subtle micro-wear from Poly Haven metal_plate_02
    if ph_metal_rgh:
        mp2 = nt.nodes.new("ShaderNodeMapping")
        mp2.inputs["Scale"].default_value = (2.2, 2.2, 1.0)
        nt.links.new(tc.outputs["Object"], mp2.inputs["Vector"])
        pr = nt.nodes.new("ShaderNodeTexImage")
        pr.image = ph_metal_rgh
        pr.projection = "BOX"
        pr.projection_blend = 0.2
        nt.links.new(mp2.outputs["Vector"], pr.inputs["Vector"])
        mr_c = nt.nodes.new("ShaderNodeMapRange")
        mr_c.inputs["From Min"].default_value = 0.2
        mr_c.inputs["From Max"].default_value = 0.85
        mr_c.inputs["To Min"].default_value = 0.11
        mr_c.inputs["To Max"].default_value = 0.34
        nt.links.new(pr.outputs["Color"], mr_c.inputs["Value"])
        nt.links.new(mr_c.outputs["Result"], bsdf.inputs["Coat Roughness"])
    else:
        bsdf.inputs["Coat Roughness"].default_value = 0.18

    nt.links.new(cf_r.outputs["Color"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.18
    bsdf.inputs["Coat Weight"].default_value = 0.56
    bsdf.inputs["Specular IOR Level"].default_value = 0.62
    mats["carbon"] = m

    # Cutaway peel-able copy (supports animated Alpha!)
    m_slice = m.copy()
    m_slice.name = "Mat_Carbon_Slice"
    mats["carbon_slice"] = m_slice

    # 2. Inner Carbon Matte Wall
    m = bpy.data.materials.new("Mat_Carbon_Inner")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.045, 0.052, 0.064, 1.0)
    b.inputs["Roughness"].default_value = 0.68
    b.inputs["Metallic"].default_value = 0.18
    mats["carbon_inner"] = m

    # 3. Cut Laminate Ply Cross-Section Edge (stacked composite layers — NO white frame!)
    m = bpy.data.materials.new("Mat_Cut_Edge")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = "X"
    wv.inputs["Scale"].default_value = 42.0
    wv.inputs["Distortion"].default_value = 2.8
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.06, 0.07, 0.085, 1.0)
    ramp.color_ramp.elements[1].color = (0.28, 0.31, 0.35, 1.0)
    nt.links.new(wv.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.62
    b.inputs["Metallic"].default_value = 0.28
    mats["cut_edge"] = m

    # 4. Brushed Aerospace Grade-5 Titanium (scratches + crevice AO!)
    m = bpy.data.materials.new("Mat_Titanium")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.8, 2.2, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    ti_a = nt.nodes.new("ShaderNodeTexImage")
    ti_a.image = load_img(os.path.join(tex_dir, "ti_albedo.png"), "sRGB")
    ti_r = nt.nodes.new("ShaderNodeTexImage")
    ti_r.image = load_img(os.path.join(tex_dir, "ti_rough.png"), "Non-Color")
    ti_b = nt.nodes.new("ShaderNodeTexImage")
    ti_b.image = load_img(os.path.join(tex_dir, "ti_bump.png"), "Non-Color")
    for n in (ti_a, ti_r, ti_b):
        n.projection = "BOX"
        n.projection_blend = 0.25
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])

    # Darken crevices around ALL 48 hex bolts, washers, weld bead, and flange seams!
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.14
    _, mt_a, mt_b, mt_out = mix_rgba_node(nt, "MULTIPLY", 0.82)
    nt.links.new(ti_a.outputs["Color"], mt_a)
    nt.links.new(ao.outputs["AO"], mt_b)
    nt.links.new(mt_out, bsdf.inputs["Base Color"])

    if ph_metal_rgh:
        pr = nt.nodes.new("ShaderNodeTexImage")
        pr.image = ph_metal_rgh
        pr.projection = "BOX"
        pr.projection_blend = 0.3
        mp_ph = nt.nodes.new("ShaderNodeMapping")
        mp_ph.inputs["Scale"].default_value = (1.6, 1.6, 1.6)
        nt.links.new(tc.outputs["Object"], mp_ph.inputs["Vector"])
        nt.links.new(mp_ph.outputs["Vector"], pr.inputs["Vector"])
        _, mr_a, mr_b, mr_out = mix_float_node(nt, 0.42)
        nt.links.new(ti_r.outputs["Color"], mr_a)
        nt.links.new(pr.outputs["Color"], mr_b)
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = 0.20
        mr.inputs["To Max"].default_value = 0.48
        nt.links.new(mr_out, mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    else:
        nt.links.new(ti_r.outputs["Color"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(ti_b.outputs["Color"], bump.inputs["Height"])
    if ph_metal_nor:
        pn = nt.nodes.new("ShaderNodeTexImage")
        pn.image = ph_metal_nor
        pn.projection = "BOX"
        pn.projection_blend = 0.25
        mp_pn = nt.nodes.new("ShaderNodeMapping")
        mp_pn.inputs["Scale"].default_value = (2.1, 2.1, 2.1)
        nt.links.new(tc.outputs["Object"], mp_pn.inputs["Vector"])
        nt.links.new(mp_pn.outputs["Vector"], pn.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.22
        nt.links.new(pn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Metallic"].default_value = 0.94
    bsdf.inputs["Anisotropic"].default_value = 0.36
    bsdf.inputs["Anisotropic Rotation"].default_value = 0.25
    mats["titanium"] = m

    # 5. Dark Anodized Structural Titanium (shroud, bezel, skids, washers)
    m = bpy.data.materials.new("Mat_Dark_Ti")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.12
    _, md_a, md_b, md_out = mix_rgba_node(nt, "MULTIPLY", 0.78)
    md_a.default_value = (0.12, 0.15, 0.185, 1.0)
    nt.links.new(ao.outputs["AO"], md_b)
    nt.links.new(md_out, b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.92
    b.inputs["Roughness"].default_value = 0.30
    mats["dark_ti"] = m

    # 6. Machined Hex Bolts (slightly brighter raw gunmetal steel w/ crisp crevice darkening)
    m = bpy.data.materials.new("Mat_Hex_Bolt")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.08
    _, mb_a, mb_b, mb_out = mix_rgba_node(nt, "MULTIPLY", 0.85)
    mb_a.default_value = (0.36, 0.40, 0.46, 1.0)
    nt.links.new(ao.outputs["AO"], mb_b)
    nt.links.new(mb_out, b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.96
    b.inputs["Roughness"].default_value = 0.24
    mats["bolt"] = m

    # 7. Industrial Safety Yellow Bands with subtle chipped edge wear
    m = bpy.data.materials.new("Mat_Safety_Amber")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 34.0
    ns.inputs["Detail"].default_value = 10.0
    ns.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    if ph_rust_rgh:
        pr = nt.nodes.new("ShaderNodeTexImage")
        pr.image = ph_rust_rgh
        pr.projection = "BOX"
        nt.links.new(tc.outputs["Object"], pr.inputs["Vector"])
        _, mw_a, mw_b, mw_out = mix_float_node(nt, 0.5)
        nt.links.new(ns.outputs["Fac"], mw_a)
        nt.links.new(pr.outputs["Color"], mw_b)
        wear_src = mw_out
    else:
        wear_src = ns.outputs["Fac"]
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.24
    ramp.color_ramp.elements[0].color = (0.09, 0.10, 0.11, 1.0)  # chipped steel/carbon edge!
    ramp.color_ramp.elements[1].position = 0.34
    ramp.color_ramp.elements[1].color = (0.86, 0.54, 0.04, 1.0)  # rich industrial safety amber
    nt.links.new(wear_src, ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.18
    b.inputs["Roughness"].default_value = 0.34
    b.inputs["Coat Weight"].default_value = 0.38
    mats["amber"] = m

    # 8. Matte Nitrile O-Ring Rubber
    m = bpy.data.materials.new("Mat_ORing")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.025, 0.028, 0.032, 1.0)
    b.inputs["Roughness"].default_value = 0.72
    b.inputs["Specular IOR Level"].default_value = 0.32
    mats["oring"] = m

    # 9. Thick Conical Acrylic Viewport Glass (IOR 1.49 + faint aqua absorption)
    m = bpy.data.materials.new("Mat_Acrylic_Glass")
    m.use_nodes = True
    nt = m.node_tree
    out = nt.nodes["Material Output"]
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.86, 0.96, 1.0, 1.0)
    b.inputs["Roughness"].default_value = 0.025
    b.inputs["IOR"].default_value = 1.49
    b.inputs["Transmission Weight"].default_value = 0.97
    b.inputs["Coat Weight"].default_value = 0.65
    b.inputs["Coat Roughness"].default_value = 0.02
    vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
    vol.inputs["Color"].default_value = (0.62, 0.92, 0.98, 1.0)
    vol.inputs["Density"].default_value = 0.65
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    mats["acrylic"] = m

    # 10. Diamond-Plate Floor Deck
    m = bpy.data.materials.new("Mat_Deck")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (6.0, 2.2, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    da = nt.nodes.new("ShaderNodeTexImage")
    da.image = load_img(os.path.join(tex_dir, "deck_albedo.png"), "sRGB")
    db = nt.nodes.new("ShaderNodeTexImage")
    db.image = load_img(os.path.join(tex_dir, "deck_bump.png"), "Non-Color")
    nt.links.new(mp.outputs["Vector"], da.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], db.inputs["Vector"])
    nt.links.new(da.outputs["Color"], b.inputs["Base Color"])
    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.35
    nt.links.new(db.outputs["Color"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = 0.78
    b.inputs["Roughness"].default_value = 0.38
    mats["deck"] = m

    # 11. Warm Interior Chamber LED Strip (gold-amber practicals contrasting cold titanium!)
    m = bpy.data.materials.new("Mat_Warm_LED")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (1.0, 0.74, 0.34, 1.0)
    b.inputs["Emission Color"].default_value = (1.0, 0.68, 0.24, 1.0)
    b.inputs["Emission Strength"].default_value = 9.0
    mats["warm_led"] = m

    # 12. Console Telemetry Display
    m = bpy.data.materials.new("Mat_Console_Screen")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    img_n = nt.nodes.new("ShaderNodeTexImage")
    img_n.image = load_img(os.path.join(tex_dir, "console_screen.png"), "sRGB")
    nt.links.new(img_n.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(img_n.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 2.6
    b.inputs["Roughness"].default_value = 0.12
    mats["console_screen"] = m

    # 13. Razor-Sharp Hairline Fracture Core (blazing hot orange-white!) & Crimson Lip
    m = bpy.data.materials.new("Mat_Crack_Core")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (1.0, 0.90, 0.72, 1.0)
    b.inputs["Emission Color"].default_value = (1.0, 0.78, 0.42, 1.0)
    b.inputs["Emission Strength"].default_value = 58.0
    mats["crack_core"] = m

    m = bpy.data.materials.new("Mat_Crack_Rim")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.95, 0.08, 0.04, 1.0)
    b.inputs["Emission Color"].default_value = (1.0, 0.09, 0.04, 1.0)
    b.inputs["Emission Strength"].default_value = 14.0
    mats["crack_rim"] = m

    # 14. Refractive Water Droplets & Cavitation Bubbles (real Cycles glass refraction IOR 1.333!)
    m = bpy.data.materials.new("Mat_Water_Bubble")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.25
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.68, 0.92, 1.0, 1.0)
    ramp.color_ramp.elements[1].color = (0.96, 1.0, 1.0, 1.0)
    nt.links.new(lw.outputs["Fresnel"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["IOR"].default_value = 1.333
    b.inputs["Transmission Weight"].default_value = 0.98
    b.inputs["Roughness"].default_value = 0.015
    b.inputs["Coat Weight"].default_value = 0.75
    b.inputs["Coat Roughness"].default_value = 0.01
    # Subtle pearl rim emission so bubbles gleam against pitch-black abyssal water
    b.inputs["Emission Color"].default_value = (0.55, 0.88, 1.0, 1.0)
    em_sc = nt.nodes.new("ShaderNodeMath")
    em_sc.operation = "MULTIPLY"
    em_sc.inputs[1].default_value = 0.42
    nt.links.new(lw.outputs["Facing"], em_sc.inputs[0])
    nt.links.new(em_sc.outputs["Value"], b.inputs["Emission Strength"])
    mats["bubble"] = m

    # 15. Wispy Converging Water-Jet Mist Cone (organic turbulent translucent shader!)
    m = bpy.data.materials.new("Mat_Water_Plume")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.36, 0.84, 1.0, 1.0)
    em.inputs["Strength"].default_value = 4.2
    mix = nt.nodes.new("ShaderNodeMixShader")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 14.0
    ns.inputs["Detail"].default_value = 7.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    # Fade softly at ends and grazing edges
    r1 = nt.nodes.new("ShaderNodeMapRange")
    r1.inputs["From Min"].default_value = 0.0
    r1.inputs["From Max"].default_value = 0.35
    nt.links.new(sep.outputs["Z"], r1.inputs["Value"])
    r2 = nt.nodes.new("ShaderNodeMapRange")
    r2.inputs["From Min"].default_value = 0.55
    r2.inputs["From Max"].default_value = 1.0
    r2.inputs["To Min"].default_value = 1.0
    r2.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["Z"], r2.inputs["Value"])
    m1 = nt.nodes.new("ShaderNodeMath")
    m1.operation = "MULTIPLY"
    nt.links.new(r1.outputs["Result"], m1.inputs[0])
    nt.links.new(r2.outputs["Result"], m1.inputs[1])
    m2 = nt.nodes.new("ShaderNodeMath")
    m2.operation = "MULTIPLY"
    nt.links.new(m1.outputs["Value"], m2.inputs[0])
    nt.links.new(ns.outputs["Fac"], m2.inputs[1])
    m3 = nt.nodes.new("ShaderNodeMath")
    m3.operation = "MULTIPLY"
    m3.inputs[1].default_value = 0.42
    nt.links.new(m2.outputs["Value"], m3.inputs[0])
    inv_f = nt.nodes.new("ShaderNodeMath")
    inv_f.operation = "SUBTRACT"
    inv_f.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv_f.inputs[1])
    m4 = nt.nodes.new("ShaderNodeMath")
    m4.operation = "MULTIPLY"
    nt.links.new(m3.outputs["Value"], m4.inputs[0])
    nt.links.new(inv_f.outputs["Value"], m4.inputs[1])
    nt.links.new(m4.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    mats["water_plume"] = m

    # 16. Thin Gaussian Shockwave Ring Sheet (zero donut tube!)
    m = bpy.data.materials.new("Mat_Shock_Ring")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.58, 0.92, 1.0, 1.0)
    em.inputs["Strength"].default_value = 6.5
    mix = nt.nodes.new("ShaderNodeMixShader")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (-1.0, -1.0, 0.0)
    mp.inputs["Scale"].default_value = (2.0, 2.0, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    nt.links.new(mp.outputs["Vector"], ln.inputs[0])
    # Primary crisp thin ring at r=0.68 + faint secondary harmonic at r=0.48
    sub1 = nt.nodes.new("ShaderNodeMath")
    sub1.operation = "SUBTRACT"
    sub1.inputs[1].default_value = 0.68
    nt.links.new(ln.outputs["Value"], sub1.inputs[0])
    ab1 = nt.nodes.new("ShaderNodeMath")
    ab1.operation = "ABSOLUTE"
    nt.links.new(sub1.outputs["Value"], ab1.inputs[0])
    rm1 = nt.nodes.new("ShaderNodeMapRange")
    rm1.inputs["From Min"].default_value = 0.0
    rm1.inputs["From Max"].default_value = 0.048
    rm1.inputs["To Min"].default_value = 0.82
    rm1.inputs["To Max"].default_value = 0.0
    nt.links.new(ab1.outputs["Value"], rm1.inputs["Value"])

    sub2 = nt.nodes.new("ShaderNodeMath")
    sub2.operation = "SUBTRACT"
    sub2.inputs[1].default_value = 0.48
    nt.links.new(ln.outputs["Value"], sub2.inputs[0])
    ab2 = nt.nodes.new("ShaderNodeMath")
    ab2.operation = "ABSOLUTE"
    nt.links.new(sub2.outputs["Value"], ab2.inputs[0])
    rm2 = nt.nodes.new("ShaderNodeMapRange")
    rm2.inputs["From Min"].default_value = 0.0
    rm2.inputs["From Max"].default_value = 0.045
    rm2.inputs["To Min"].default_value = 0.35
    rm2.inputs["To Max"].default_value = 0.0
    nt.links.new(ab2.outputs["Value"], rm2.inputs["Value"])

    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    add.use_clamp = True
    nt.links.new(rm1.outputs["Result"], add.inputs[0])
    nt.links.new(rm2.outputs["Result"], add.inputs[1])
    nt.links.new(add.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    mats["shock_ring"] = m

    # 17. Diegetic Sleek Emissive Rings / Arrows / Labels
    def make_emissive(name, rgba, strength):
        mm = bpy.data.materials.new(name)
        mm.use_nodes = True
        bb = mm.node_tree.nodes["Principled BSDF"]
        bb.inputs["Base Color"].default_value = rgba
        bb.inputs["Emission Color"].default_value = rgba
        bb.inputs["Emission Strength"].default_value = strength
        bb.inputs["Roughness"].default_value = 0.20
        return mm

    mats["ring_green"] = make_emissive("Mat_Ring_Green", (0.04, 0.96, 0.42, 1.0), 4.5)
    mats["ring_cyan"] = make_emissive("Mat_Ring_Cyan", (0.14, 0.84, 1.0, 1.0), 4.2)
    mats["ring_red"] = make_emissive("Mat_Ring_Red", (1.0, 0.14, 0.10, 1.0), 5.0)
    mats["ring_white"] = make_emissive("Mat_Ring_White", (1.0, 1.0, 1.0, 1.0), 4.5)
    mats["arrow_blue"] = make_emissive("Mat_Arrow_Blue", (0.12, 0.78, 1.0, 1.0), 4.0)
    mats["snow"] = make_emissive("Mat_Snow", (0.72, 0.90, 1.0, 1.0), 1.6)

    def make_label_mat(name, png_name, strength=2.4):
        mm = bpy.data.materials.new(name)
        mm.use_nodes = True
        nt = mm.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = strength
        mix = nt.nodes.new("ShaderNodeMixShader")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = load_img(os.path.join(tex_dir, png_name), "sRGB")
        tex.extension = "CLIP"
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
        nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        return mm

    mats["lbl_depth"] = make_label_mat("Mat_Lbl_Depth", "lbl_depth_3400.png", 2.2)
    mats["lbl_psi"] = make_label_mat("Mat_Lbl_PSI", "lbl_psi_380.png", 2.2)
    mats["lbl_40ms"] = make_label_mat("Mat_Lbl_40ms", "lbl_40ms.png", 2.6)
    mats["lbl_blink"] = make_label_mat("Mat_Lbl_Blink", "lbl_blink.png", 2.4)

    # 18. Real Cycles Volumetric Adiabatic Plasma Flash (NO sharp sphere border!)
    def make_plasma_vol(name, temp_min, temp_max, peak_em, fall_pow, scale_noise):
        mm = bpy.data.materials.new(name)
        mm.use_nodes = True
        nt = mm.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        pv = nt.nodes.new("ShaderNodeVolumePrincipled")
        pv.inputs["Density"].default_value = 0.0  # emission-driven clean luminous plasma!
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Location"].default_value = (-1.0, -1.0, -1.0)
        mp.inputs["Scale"].default_value = (2.0, 2.0, 2.0)
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        ln = nt.nodes.new("ShaderNodeVectorMath")
        ln.operation = "LENGTH"
        nt.links.new(mp.outputs["Vector"], ln.inputs[0])
        rm = nt.nodes.new("ShaderNodeMapRange")
        rm.inputs["From Min"].default_value = 0.0
        rm.inputs["From Max"].default_value = 0.96
        rm.inputs["To Min"].default_value = 1.0
        rm.inputs["To Max"].default_value = 0.0
        nt.links.new(ln.outputs["Value"], rm.inputs["Value"])
        pw = nt.nodes.new("ShaderNodeMath")
        pw.operation = "POWER"
        pw.inputs[1].default_value = fall_pow
        nt.links.new(rm.outputs["Result"], pw.inputs[0])
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = scale_noise
        ns.inputs["Detail"].default_value = 6.0
        nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
        n_rm = nt.nodes.new("ShaderNodeMapRange")
        n_rm.inputs["From Min"].default_value = 0.25
        n_rm.inputs["From Max"].default_value = 0.85
        n_rm.inputs["To Min"].default_value = 0.35
        n_rm.inputs["To Max"].default_value = 1.35
        nt.links.new(ns.outputs["Fac"], n_rm.inputs["Value"])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        nt.links.new(pw.outputs["Value"], mul.inputs[0])
        nt.links.new(n_rm.outputs["Result"], mul.inputs[1])
        mul2 = nt.nodes.new("ShaderNodeMath")
        mul2.operation = "MULTIPLY"
        mul2.inputs[1].default_value = peak_em
        nt.links.new(mul.outputs["Value"], mul2.inputs[0])
        bb = nt.nodes.new("ShaderNodeBlackbody")
        t_rm = nt.nodes.new("ShaderNodeMapRange")
        t_rm.inputs["To Min"].default_value = temp_min
        t_rm.inputs["To Max"].default_value = temp_max
        nt.links.new(rm.outputs["Result"], t_rm.inputs["Value"])
        nt.links.new(t_rm.outputs["Result"], bb.inputs["Temperature"])
        nt.links.new(bb.outputs["Color"], pv.inputs["Emission Color"])
        nt.links.new(mul2.outputs["Value"], pv.inputs["Emission Strength"])
        nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])
        return mm

    mats["flash_core"] = make_plasma_vol("Mat_Flash_Core", 3600.0, 7400.0, 145.0, 2.8, 3.2)
    mats["flash_corona"] = make_plasma_vol("Mat_Flash_Corona", 1600.0, 3200.0, 22.0, 3.4, 2.4)

    return mats


# ---------------------------------------------------------------------------
# PARAMETRIC HULL, ENDCAPS, BOLTS, RIBS, SHARDS & CRACK
# ---------------------------------------------------------------------------
def make_hull_shell(name, r, x_min, x_max, t_min, t_max, seg_x, seg_t, mat, col, inward=False):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    cols = seg_t + 1
    verts = []
    base_xt = []
    for ix in range(seg_x + 1):
        x = lerp(x_min, x_max, ix / seg_x)
        for it in range(cols):
            th = lerp(t_min, t_max, it / seg_t)
            v = bm.verts.new((x, -math.cos(th) * r, math.sin(th) * r))
            verts.append(v)
            base_xt.append((x, th))
    bm.verts.ensure_lookup_table()
    for ix in range(seg_x):
        for it in range(seg_t):
            a = ix * cols + it
            b = a + 1
            c = a + cols
            d = c + 1
            quad = (verts[a], verts[b], verts[d], verts[c]) if inward else (verts[a], verts[c], verts[d], verts[b])
            f = bm.faces.new(quad)
            for loop in f.loops:
                idx = loop.vert.index
                x0, th0 = base_xt[idx]
                loop[uv_layer].uv = ((x0 + HULL_HALF) / HULL_L, th0 / (2.0 * math.pi))

    # Enforce radial normal direction explicitly
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        c = f.calc_center_median()
        rad = Vector((0.0, c.y, c.z))
        if rad.length > 1e-5:
            want = -rad if inward else rad
            if f.normal.dot(want) < 0:
                f.normal_flip()

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    link_obj(obj, col)

    # Add exact non-linear Shape Keys (Basis -> Mid=0.41 -> Full=1.0)
    obj.shape_key_add(name="Basis", from_mix=False)
    for sk_name, amt in (("Buckle_Mid", 0.41), ("Buckle_Full", 1.00)):
        sk = obj.shape_key_add(name=sk_name, from_mix=False)
        for i, (x0, th0) in enumerate(base_xt):
            nr = max(0.06, r + buckle_delta(x0, th0, amt))
            pinch = 1.0 - amt * 0.085 * (1.0 - abs(x0) / HULL_HALF)
            sk.data[i].co = (x0 * pinch, -math.cos(th0) * nr, math.sin(th0) * nr)
    return obj


def make_cut_edge_ring(name, x_pos, t_min, t_max, seg_t, mat, col):
    bm = bmesh.new()
    base_xt = []
    pairs = []
    for it in range(seg_t + 1):
        th = lerp(t_min, t_max, it / seg_t)
        vi = bm.verts.new((x_pos, -math.cos(th) * R_IN, math.sin(th) * R_IN))
        vo = bm.verts.new((x_pos, -math.cos(th) * R_OUT, math.sin(th) * R_OUT))
        pairs.append((vi, vo))
        base_xt.extend([(x_pos, th, R_IN), (x_pos, th, R_OUT)])
    for it in range(seg_t):
        a0, a1 = pairs[it]
        b0, b1 = pairs[it + 1]
        bm.faces.new((a0, a1, b1, b0))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh, False)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    link_obj(obj, col)
    obj.shape_key_add(name="Basis", from_mix=False)
    for sk_name, amt in (("Buckle_Mid", 0.41), ("Buckle_Full", 1.00)):
        sk = obj.shape_key_add(name=sk_name, from_mix=False)
        for i, (x0, th0, r0) in enumerate(base_xt):
            nr = max(0.05, r0 + buckle_delta(x0, th0, amt))
            pinch = 1.0 - amt * 0.085 * (1.0 - abs(x0) / HULL_HALF)
            sk.data[i].co = (x0 * pinch, -math.cos(th0) * nr, math.sin(th0) * nr)
    return obj


def make_cut_edge_long(name, th, x_min, x_max, seg_x, mat, col):
    bm = bmesh.new()
    base_xt = []
    pairs = []
    for ix in range(seg_x + 1):
        x = lerp(x_min, x_max, ix / seg_x)
        vi = bm.verts.new((x, -math.cos(th) * R_IN, math.sin(th) * R_IN))
        vo = bm.verts.new((x, -math.cos(th) * R_OUT, math.sin(th) * R_OUT))
        pairs.append((vi, vo))
        base_xt.extend([(x, th, R_IN), (x, th, R_OUT)])
    for ix in range(seg_x):
        a0, a1 = pairs[ix]
        b0, b1 = pairs[ix + 1]
        bm.faces.new((a0, a1, b1, b0))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh, False)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    link_obj(obj, col)
    obj.shape_key_add(name="Basis", from_mix=False)
    for sk_name, amt in (("Buckle_Mid", 0.41), ("Buckle_Full", 1.00)):
        sk = obj.shape_key_add(name=sk_name, from_mix=False)
        for i, (x0, th0, r0) in enumerate(base_xt):
            nr = max(0.05, r0 + buckle_delta(x0, th0, amt))
            pinch = 1.0 - amt * 0.085 * (1.0 - abs(x0) / HULL_HALF)
            sk.data[i].co = (x0 * pinch, -math.cos(th0) * nr, math.sin(th0) * nr)
    return obj


def make_lathe_x(name, profile_xr, segs, mat, col, close_loop=True):
    """Revolve profile [(x, r), ...] around the X axis."""
    bm = bmesh.new()
    rings = []
    for px, pr in profile_xr:
        ring = []
        for s in range(segs):
            a = (s / segs) * 2.0 * math.pi
            ring.append(bm.verts.new((px, math.cos(a) * pr, math.sin(a) * pr)))
        rings.append(ring)
    n_p = len(rings)
    last = n_p if close_loop else n_p - 1
    for i in range(last):
        r0 = rings[i]
        r1 = rings[(i + 1) % n_p]
        for s in range(segs):
            s1 = (s + 1) % segs
            bm.faces.new((r0[s], r1[s], r1[s1], r0[s1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    link_obj(obj, col)
    return obj


def make_hex_bolt_mesh(name, radius=0.032, height=0.036, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=radius, radius2=radius, depth=height)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.0055, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh, False)
    if mat:
        mesh.materials.append(mat)
    return mesh


def make_t_rib(name, rx, mat, col):
    prof = [
        (rx - 0.048, 0.904),
        (rx + 0.048, 0.904),
        (rx + 0.048, 0.874),
        (rx + 0.016, 0.874),
        (rx + 0.016, 0.798),
        (rx + 0.038, 0.798),
        (rx + 0.038, 0.770),
        (rx - 0.038, 0.770),
        (rx - 0.038, 0.798),
        (rx - 0.016, 0.798),
        (rx - 0.016, 0.874),
        (rx - 0.048, 0.874),
    ]
    obj = make_lathe_x(name, prof, 64, mat, col, close_loop=True)
    orig = [v.co.copy() for v in obj.data.vertices]
    obj.shape_key_add(name="Basis", from_mix=False)
    for sk_name, amt in (("Buckle_Mid", 0.41), ("Buckle_Full", 1.00)):
        sk = obj.shape_key_add(name=sk_name, from_mix=False)
        for i, co in enumerate(orig):
            r0 = math.hypot(co.y, co.z)
            th = math.atan2(co.z, -co.y)
            nr = max(0.06, r0 + buckle_delta(co.x, th, amt))
            sc = nr / max(r0, 1e-4)
            pinch = 1.0 - amt * 0.085 * (1.0 - abs(rx) / HULL_HALF)
            sk.data[i].co = (co.x * pinch, co.y * sc, co.z * sc)
    return obj


def make_weld_bead(name, x_pos, radius, col, mat):
    """Micro-rippled machined weld bead collar circling dome-to-flange seam."""
    bm = bmesh.new()
    segs = 128
    tube = 12
    rings = []
    for i in range(segs):
        a = (i / segs) * 2.0 * math.pi
        rip = 1.0 + 0.14 * math.sin(i * 1.9) + 0.08 * math.cos(i * 4.3)
        tr = 0.012 * rip
        cy, cz = math.cos(a) * radius, math.sin(a) * radius
        ring = []
        for j in range(tube):
            b = (j / tube) * 2.0 * math.pi
            px = x_pos + math.cos(b) * tr * 1.15
            pr = radius + math.sin(b) * tr
            ring.append(bm.verts.new((px, math.cos(a) * pr, math.sin(a) * pr)))
        rings.append(ring)
    for i in range(segs):
        r0 = rings[i]
        r1 = rings[(i + 1) % segs]
        for j in range(tube):
            j1 = (j + 1) % tube
            bm.faces.new((r0[j], r1[j], r1[j1], r0[j1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    return link_obj(obj, col)


def make_lug(name, x_pos, col, mat):
    bm = bmesh.new()
    # Extruded beveled pad-eye plate with bore hole
    segs = 24
    outer = [(-0.15, 0.0), (0.15, 0.0)]
    for i in range(segs + 1):
        a = (i / segs) * math.pi
        outer.append((math.cos(a) * 0.135, 0.22 + math.sin(a) * 0.135))
    inner = [(math.cos((i / segs) * 2 * math.pi) * 0.056, 0.22 + math.sin((i / segs) * 2 * math.pi) * 0.056) for i in range(segs)]
    curve = bpy.data.curves.new(name + "_c", "CURVE")
    curve.dimensions = "2D"
    curve.fill_mode = "BOTH"
    curve.extrude = 0.028
    curve.bevel_depth = 0.009
    curve.bevel_resolution = 3
    sp = curve.splines.new("POLY")
    sp.points.add(len(outer) - 1)
    for i, (px, py) in enumerate(outer):
        sp.points[i].co = (px, py, 0.0, 1.0)
    sp.use_cyclic_u = True
    sp2 = curve.splines.new("POLY")
    sp2.points.add(len(inner) - 1)
    for i, (px, py) in enumerate(inner):
        sp2.points[i].co = (px, py, 0.0, 1.0)
    sp2.use_cyclic_u = True
    obj = bpy.data.objects.new(name, curve)
    obj.location = (x_pos, 0.0, 1.01)
    obj.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
    obj.data.materials.append(mat)
    bm.free()
    return link_obj(obj, col)


def make_crack_branch(name, pts_xt, rad_base, rad_tip, mat, col):
    """Tapered jagged razor-sharp fracture curve seated flush on carbon collar edge."""
    curve = bpy.data.curves.new(name + "_crv", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = rad_base
    curve.bevel_resolution = 3
    sp = curve.splines.new("POLY")
    sp.points.add(len(pts_xt) - 1)
    n = max(1, len(pts_xt) - 1)
    for i, (x, th, r) in enumerate(pts_xt):
        u = i / n
        taper = math.sin(u * math.pi) * 0.85 + 0.15 if rad_tip == rad_base else (1.0 - u) * 0.85 + 0.15
        sp.points[i].co = (x, -math.cos(th) * r, math.sin(th) * r, 1.0)
        sp.points[i].radius = taper
    obj = bpy.data.objects.new(name, curve)
    obj.data.materials.append(mat)
    return link_obj(obj, col)


def make_curved_shard(name, seed, arc_len, width, thick, mat_outer, mat_edge, col):
    """Thick curved jagged torn carbon-fiber composite shell arc (dual-material!)."""
    rng = random.Random(seed * 997)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    su, sv = 6, 5
    r_mid = 0.96
    top_v, bot_v = [], []
    for side in (0, 1):
        rad = r_mid + (thick * 0.5 if side == 0 else -thick * 0.5)
        grid = []
        for iu in range(su + 1):
            u = iu / su - 0.5
            row = []
            for iv in range(sv + 1):
                v = iv / sv - 0.5
                edge = (iu in (0, su) or iv in (0, sv))
                jx = (rng.uniform(-0.5, 0.5) * width * 0.45) if edge else 0.0
                jt = (rng.uniform(-0.5, 0.5) * arc_len * 0.52) if edge else 0.0
                x = u * width + jx
                th = v * arc_len + jt
                curl = (u * u + v * v) * rng.uniform(0.18, 0.36)
                co = (x, math.cos(th) * rad - r_mid - curl, math.sin(th) * rad)
                row.append(bm.verts.new(co))
            grid.append(row)
        if side == 0:
            top_v = grid
        else:
            bot_v = grid

    for iu in range(su):
        for iv in range(sv):
            f0 = bm.faces.new((top_v[iu][iv], top_v[iu + 1][iv], top_v[iu + 1][iv + 1], top_v[iu][iv + 1]))
            f0.material_index = 0
            for lp in f0.loops:
                lp[uv_layer].uv = (iu / su, iv / sv)
            f1 = bm.faces.new((bot_v[iu][iv], bot_v[iu][iv + 1], bot_v[iu + 1][iv + 1], bot_v[iu + 1][iv]))
            f1.material_index = 1  # pale frayed composite inner side!
    # Perimeter jagged thickness edges
    for iu in range(su):
        for iv_e in (0, sv):
            f = bm.faces.new((top_v[iu][iv_e], bot_v[iu][iv_e], bot_v[iu + 1][iv_e], top_v[iu + 1][iv_e]))
            f.material_index = 1
    for iv in range(sv):
        for iu_e in (0, su):
            f = bm.faces.new((top_v[iu_e][iv], top_v[iu_e][iv + 1], bot_v[iu_e][iv + 1], bot_v[iu_e][iv]))
            f.material_index = 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh, False)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_outer)
    obj.data.materials.append(mat_edge)
    return link_obj(obj, col)


def make_label_arc(name, tex_mat, width, height, radius, col, flat=False):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs = 20 if not flat else 1
    span = width / radius if not flat else 0.0
    pairs = []
    for i in range(segs + 1):
        u = i / segs
        if flat:
            x = (u - 0.5) * width
            y = 0.0
        else:
            ang = (u - 0.5) * span
            x = math.sin(ang) * radius
            y = -(math.cos(ang) * radius - radius)
        vb = bm.verts.new((x, y, -height * 0.5))
        vt = bm.verts.new((x, y, height * 0.5))
        pairs.append((vb, vt, u))
    for i in range(segs):
        b0, t0, u0 = pairs[i]
        b1, t1, u1 = pairs[i + 1]
        f = bm.faces.new((b0, b1, t1, t0))
        uvs = [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]
        for lp, uv in zip(f.loops, uvs):
            lp[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(tex_mat)
    return link_obj(obj, col)


# ---------------------------------------------------------------------------
# BUILD FULL ANIMATED SCENE
# ---------------------------------------------------------------------------
def build_scene(assets_dir, tex_dir, out_dir, do_pack=False):
    os.makedirs(out_dir, exist_ok=True)
    clear_scene()
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.frame_start = 0
    scene.frame_end = 719

    # Color Management: AgX - Punchy (cinematic contrast!)
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Punchy"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

    # ---- PITCH-DARK ABYSSAL WORLD (#010408 -> #05121D, 10:1 contrast!) ----
    world = bpy.data.worlds.new("AbyssalWorld")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    bg = wnt.nodes.new("ShaderNodeBackground")
    tc = wnt.nodes.new("ShaderNodeTexCoord")
    sep = wnt.nodes.new("ShaderNodeSeparateXYZ")
    wnt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = wnt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.001, 0.004, 0.008, 1.0)
    el_mid = ramp.color_ramp.elements.new(0.55)
    el_mid.color = (0.003, 0.012, 0.022, 1.0)
    ramp.color_ramp.elements[2].position = 1.0
    ramp.color_ramp.elements[2].color = (0.008, 0.036, 0.058, 1.0)
    wnt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    wnt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.85
    wnt.links.new(bg.outputs["Background"], wout.inputs["Surface"])

    # Bounded subtle abyssal mist box (fast volume raymarch, zero flat grey wash!)
    col_env = get_col("Env")
    bpy.ops.mesh.primitive_cube_add(size=22.0, location=(0.0, 0.0, 0.0))
    mist = bpy.context.active_object
    mist.name = "Abyssal_Mist_Box"
    m_mat = bpy.data.materials.new("Mat_Abyssal_Mist")
    m_mat.use_nodes = True
    mnt = m_mat.node_tree
    mnt.nodes.clear()
    mout = mnt.nodes.new("ShaderNodeOutputMaterial")
    pv = mnt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (0.28, 0.68, 0.88, 1.0)
    pv.inputs["Density"].default_value = 0.0042
    pv.inputs["Anisotropy"].default_value = 0.60
    mnt.links.new(pv.outputs["Volume"], mout.inputs["Volume"])
    mist.data.materials.append(m_mat)
    link_obj(mist, col_env)

    mats = build_materials(tex_dir, assets_dir)

    # Load locked 720-frame timeline JSON
    tl = json.load(open(TIMELINE_PATH, encoding="utf-8"))
    frames = tl["frames"]

    # ---- SUBMERSIBLE ROOT ----
    col_sub = get_col("Submersible")
    sub_root = bpy.data.objects.new("Sub_Root", None)
    link_obj(sub_root, col_sub)

    # Hull shells (outer + inner, permanent + peelable cutaway window)
    hull_objs = []
    slice_objs = []
    hull_objs.append(make_hull_shell("Hull_Out_Main", R_OUT, -HULL_HALF, HULL_HALF, CUT_T1, CUT_T0 + 2 * math.pi, 64, 80, mats["carbon"], col_sub, False))
    hull_objs.append(make_hull_shell("Hull_Out_AftBand", R_OUT, -HULL_HALF, CUT_X0, CUT_T0, CUT_T1, 12, 32, mats["carbon"], col_sub, False))
    hull_objs.append(make_hull_shell("Hull_Out_BowBand", R_OUT, CUT_X1, HULL_HALF, CUT_T0, CUT_T1, 12, 32, mats["carbon"], col_sub, False))
    hull_objs.append(make_hull_shell("Hull_In_Main", R_IN, -HULL_HALF, HULL_HALF, CUT_T1, CUT_T0 + 2 * math.pi, 64, 80, mats["carbon_inner"], col_sub, True))
    hull_objs.append(make_hull_shell("Hull_In_AftBand", R_IN, -HULL_HALF, CUT_X0, CUT_T0, CUT_T1, 12, 32, mats["carbon_inner"], col_sub, True))
    hull_objs.append(make_hull_shell("Hull_In_BowBand", R_IN, CUT_X1, HULL_HALF, CUT_T0, CUT_T1, 12, 32, mats["carbon_inner"], col_sub, True))

    slice_objs.append(make_hull_shell("Cutaway_Slice_Out", R_OUT + 0.001, CUT_X0, CUT_X1, CUT_T0, CUT_T1, 48, 36, mats["carbon_slice"], col_sub, False))
    slice_objs.append(make_hull_shell("Cutaway_Slice_In", R_IN - 0.001, CUT_X0, CUT_X1, CUT_T0, CUT_T1, 48, 36, mats["carbon_inner"], col_sub, True))

    edge_objs = [
        make_cut_edge_ring("Cut_Edge_Aft", CUT_X0, CUT_T0, CUT_T1, 32, mats["cut_edge"], col_sub),
        make_cut_edge_ring("Cut_Edge_Bow", CUT_X1, CUT_T0, CUT_T1, 32, mats["cut_edge"], col_sub),
        make_cut_edge_long("Cut_Edge_Bot", CUT_T0, CUT_X0, CUT_X1, 48, mats["cut_edge"], col_sub),
        make_cut_edge_long("Cut_Edge_Top", CUT_T1, CUT_X0, CUT_X1, 48, mats["cut_edge"], col_sub),
    ]

    # Safety amber bands (x=±1.78, with chipped paint wear!)
    for tag, sx in (("Aft", -1.78), ("Bow", 1.78)):
        hull_objs.append(make_hull_shell(f"Safety_Band_{tag}", R_OUT + 0.004, sx - 0.028, sx + 0.028, 0.0, 2 * math.pi, 4, 80, mats["amber"], col_sub, False))

    # 6 Machined Titanium T-Ring Stiffener Ribs + tiny recessed rivets
    rib_objs = []
    rivet_mesh = make_hex_bolt_mesh("Rivet_Stud_Mesh", radius=0.011, height=0.010, mat=mats["bolt"])
    for idx, rx in enumerate((-1.52, -0.92, -0.31, 0.31, 0.92, 1.52)):
        rib = make_t_rib(f"T_Rib_{idx}", rx, mats["titanium"], col_sub)
        rib_objs.append(rib)
        # Rivet ring inside rib flange
        for r_i in range(18):
            ang = (r_i / 18) * 2 * math.pi
            rv = bpy.data.objects.new(f"Rib_{idx}_Rivet_{r_i}", rivet_mesh)
            rv.location = (rx, -math.cos(ang) * 0.774, math.sin(ang) * 0.774)
            rv.rotation_euler = (0.0, ang, math.pi * 0.5)
            link_obj(rv, col_sub)
            rv.parent = rib

    # Interior Diamond-Plate Deck + Warm LED Strips + Aft Bulkhead + Console
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, -0.50))
    deck = bpy.context.active_object
    deck.name = "Interior_Deck"
    deck.scale = (3.88, 1.38, 0.055)
    bpy.ops.object.transform_apply(scale=True)
    deck.data.materials.append(mats["deck"])
    link_obj(deck, col_sub)
    deck.parent = sub_root

    for sgn in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, sgn * 0.65, -0.458))
        led = bpy.context.active_object
        led.name = f"Deck_LED_{'L' if sgn < 0 else 'R'}"
        led.scale = (3.42, 0.024, 0.018)
        bpy.ops.object.transform_apply(scale=True)
        led.data.materials.append(mats["warm_led"])
        link_obj(led, col_sub)
        led.parent = sub_root

    # Minimalist chamfered empty instrument console (ZERO humans!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.22, 0.05, -0.20))
    con = bpy.context.active_object
    con.name = "Console_Base"
    con.scale = (0.46, 0.64, 0.56)
    bpy.ops.object.transform_apply(scale=True)
    mod = con.modifiers.new("Bev", "BEVEL")
    mod.width = 0.02
    mod.segments = 3
    con.data.materials.append(mats["dark_ti"])
    link_obj(con, col_sub)
    con.parent = sub_root

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.13, 0.05, 0.14), rotation=(0.0, -0.48, 0.0))
    con_top = bpy.context.active_object
    con_top.name = "Console_Head"
    con_top.scale = (0.36, 0.68, 0.08)
    bpy.ops.object.transform_apply(scale=True)
    con_top.data.materials.append(mats["titanium"])
    link_obj(con_top, col_sub)
    con_top.parent = sub_root

    scr = make_label_arc("Console_Screen", mats["console_screen"], 0.56, 0.28, 1.0, col_sub, flat=True)
    scr.location = (1.09, 0.05, 0.185)
    scr.rotation_euler = (0.98, 0.0, -math.pi * 0.5)
    scr.parent = sub_root

    # Aft bulkhead hatch + wheel
    bh = make_lathe_x("Aft_Bulkhead", [(-2.06, 0.01), (-2.06, 0.89), (-1.98, 0.89), (-1.98, 0.01)], 48, mats["dark_ti"], col_sub)
    bh.parent = sub_root
    bpy.ops.mesh.primitive_torus_add(major_radius=0.36, minor_radius=0.042, location=(-1.95, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    hr = bpy.context.active_object
    hr.name = "Hatch_Ring"
    hr.data.materials.append(mats["titanium"])
    link_obj(hr, col_sub)
    hr.parent = sub_root
    bpy.ops.mesh.primitive_torus_add(major_radius=0.14, minor_radius=0.018, location=(-1.90, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    vw = bpy.context.active_object
    vw.name = "Valve_Wheel"
    vw.data.materials.append(mats["amber"])
    link_obj(vw, col_sub)
    vw.parent = sub_root

    # ---- ENDCAPS, WELD BEADS, 48 BEVELED HEX BOLTS, CONICAL VIEWPORT, THRUSTER ----
    bolt_mesh = make_hex_bolt_mesh("Flange_Hex_Bolt_Mesh", radius=0.032, height=0.036, mat=mats["bolt"])
    wash_mesh = make_hex_bolt_mesh("Flange_Washer_Mesh", radius=0.048, height=0.014, mat=mats["dark_ti"])
    vbolt_mesh = make_hex_bolt_mesh("Viewport_Hex_Bolt_Mesh", radius=0.019, height=0.022, mat=mats["bolt"])

    bolt_count = 0
    prop_obj = None
    for sgn in (+1, -1):
        tag = "Bow" if sgn > 0 else "Aft"
        ex = sgn * HULL_HALF
        fl_prof = [
            (ex - sgn * 0.14, 0.86),
            (ex - sgn * 0.14, 1.045),
            (ex - sgn * 0.10, 1.078),
            (ex - sgn * 0.02, 1.098),
            (ex + sgn * 0.08, 1.098),
            (ex + sgn * 0.13, 1.06),
            (ex + sgn * 0.13, 0.945),
            (ex + sgn * 0.09, 0.92),
            (ex + sgn * 0.09, 0.86),
        ]
        fl = make_lathe_x(f"Flange_Collar_{tag}", fl_prof, 96, mats["titanium"], col_sub)
        fl.parent = sub_root

        # Dark O-ring seal seated in groove
        bpy.ops.mesh.primitive_torus_add(major_segments=80, minor_segments=16, major_radius=1.005, minor_radius=0.022, location=(ex - sgn * 0.138, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
        og = bpy.context.active_object
        og.name = f"ORing_{tag}"
        og.data.materials.append(mats["oring"])
        set_smooth(og.data, True)
        link_obj(og, col_sub)
        og.parent = sub_root

        # Raised machined weld bead collar!
        wb = make_weld_bead(f"Weld_Bead_{tag}", ex + sgn * 0.118, 0.992, col_sub, mats["titanium"])
        wb.parent = sub_root

        # 24 beveled hex bolts + stepped washers per endcap (48 total!)
        for i in range(24):
            a = (i / 24) * 2.0 * math.pi
            br = 1.028
            wy, wz = -math.cos(a) * br, math.sin(a) * br
            w_obj = bpy.data.objects.new(f"Washer_{tag}_{i:02d}", wash_mesh)
            w_obj.location = (ex + sgn * 0.128, wy, wz)
            w_obj.rotation_euler = (a, 0.0, 0.0)
            link_obj(w_obj, col_sub)
            w_obj.parent = sub_root

            b_obj = bpy.data.objects.new(f"HexBolt_{tag}_{i:02d}", bolt_mesh)
            b_obj.location = (ex + sgn * 0.153, wy, wz)
            b_obj.rotation_euler = (a, 0.0, 0.0)
            link_obj(b_obj, col_sub)
            b_obj.parent = sub_root
            bolt_count += 1

        # Lifting lug
        lug = make_lug(f"Lifting_Lug_{tag}", ex, col_sub, mats["titanium"])
        lug.parent = sub_root

        if sgn > 0:
            # Bow titanium hemisphere with conical opening for acrylic viewport
            dome_prof = []
            for k in range(29):
                ang = lerp(0.0, math.pi * 0.5 - 0.44, k / 28.0)
                dome_prof.append((ex + 0.06 + math.sin(ang) * 0.99, math.cos(ang) * 0.99))
            for k in range(28, -1, -1):
                ang = lerp(0.0, math.pi * 0.5 - 0.44, k / 28.0)
                dome_prof.append((ex + 0.06 + math.sin(ang) * 0.92, math.cos(ang) * 0.92))
            bow_dome = make_lathe_x("Bow_Dome", dome_prof, 80, mats["titanium"], col_sub)
            bow_dome.parent = sub_root

            # Viewport retaining bezel + 12 hex bolts + rubber seat + thick conical acrylic!
            bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=18, major_radius=0.425, minor_radius=0.052, location=(ex + 0.94, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
            bz = bpy.context.active_object
            bz.name = "Viewport_Bezel"
            bz.data.materials.append(mats["dark_ti"])
            set_smooth(bz.data, True)
            link_obj(bz, col_sub)
            bz.parent = sub_root

            for i in range(12):
                a = (i / 12) * 2.0 * math.pi
                vb = bpy.data.objects.new(f"VP_Bolt_{i:02d}", vbolt_mesh)
                vb.location = (ex + 0.992, -math.cos(a) * 0.435, math.sin(a) * 0.435)
                vb.rotation_euler = (a, 0.0, 0.0)
                link_obj(vb, col_sub)
                vb.parent = sub_root

            vp = make_lathe_x(
                "Viewport_Acrylic",
                [(ex + 0.86, 0.0), (ex + 0.86, 0.415), (ex + 1.02, 0.30), (ex + 1.02, 0.0)],
                56, mats["acrylic"], col_sub, close_loop=True,
            )
            vp.parent = sub_root

            bpy.ops.mesh.primitive_torus_add(major_segments=48, minor_segments=12, major_radius=0.39, minor_radius=0.018, location=(ex + 0.92, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
            vg = bpy.context.active_object
            vg.name = "Viewport_ORing"
            vg.data.materials.append(mats["oring"])
            link_obj(vg, col_sub)
            vg.parent = sub_root
        else:
            dome_prof = [(ex - 0.06 - math.sin(lerp(0.0, math.pi * 0.5, k / 28.0)) * 0.99, math.cos(lerp(0.0, math.pi * 0.5, k / 28.0)) * 0.99) for k in range(29)]
            dome_prof += [(ex - 0.06 - math.sin(lerp(0.0, math.pi * 0.5, k / 28.0)) * 0.92, math.cos(lerp(0.0, math.pi * 0.5, k / 28.0)) * 0.92) for k in range(28, -1, -1)]
            aft_dome = make_lathe_x("Aft_Dome", dome_prof, 80, mats["titanium"], col_sub)
            aft_dome.parent = sub_root

            shroud_prof = [
                (ex - 1.38, 0.36), (ex - 1.34, 0.415), (ex - 1.02, 0.415),
                (ex - 0.98, 0.36), (ex - 1.12, 0.34), (ex - 1.38, 0.36),
            ]
            shroud = make_lathe_x("Aft_Thruster_Shroud", shroud_prof, 56, mats["dark_ti"], col_sub)
            shroud.parent = sub_root

            prop_grp = bpy.data.objects.new("Propeller_Root", None)
            prop_grp.location = (ex - 1.14, 0.0, 0.0)
            link_obj(prop_grp, col_sub)
            prop_grp.parent = sub_root
            prop_obj = prop_grp

            hub = make_lathe_x("Prop_Hub", [(-0.18, 0.075), (0.16, 0.115), (0.16, 0.001), (-0.18, 0.001)], 24, mats["titanium"], col_sub)
            hub.parent = prop_grp
            for i in range(5):
                a = (i / 5) * 2.0 * math.pi
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -math.cos(a) * 0.19, math.sin(a) * 0.19))
                bl = bpy.context.active_object
                bl.name = f"Prop_Blade_{i}"
                bl.scale = (0.024, 0.11, 0.27)
                bl.rotation_euler = (a + 0.35, 0.42, 0.22)
                bpy.ops.object.transform_apply(scale=True)
                bl.data.materials.append(mats["amber"])
                link_obj(bl, col_sub)
                bl.parent = prop_grp

            for i in range(4):
                a = (i / 4) * 2.0 * math.pi + math.pi * 0.25
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ex - 0.92, -math.cos(a) * 0.56, math.sin(a) * 0.56))
                fn = bpy.context.active_object
                fn.name = f"Aft_Fin_{i}"
                fn.scale = (0.42, 0.032, 0.42)
                fn.rotation_euler = (a + math.pi * 0.5, 0.0, 0.0)
                bpy.ops.object.transform_apply(scale=True)
                fn.data.materials.append(mats["dark_ti"])
                link_obj(fn, col_sub)
                fn.parent = sub_root

    # ---- BENDABLE LANDING SKID RAILS + STRUTS ----
    skid_objs = []
    for sgn in (-1, 1):
        bm = bmesh.new()
        segs_x = 32
        segs_r = 16
        rings = []
        orig_pts = []
        for ix in range(segs_x + 1):
            x = lerp(-1.825, 1.825, ix / segs_x)
            ring = []
            for ir in range(segs_r):
                a = (ir / segs_r) * 2.0 * math.pi
                co = Vector((x, sgn * 0.68 + math.cos(a) * 0.048, -1.04 + math.sin(a) * 0.048))
                ring.append(bm.verts.new(co))
                orig_pts.append(co.copy())
            rings.append(ring)
        for ix in range(segs_x):
            for ir in range(segs_r):
                ir1 = (ir + 1) % segs_r
                bm.faces.new((rings[ix][ir], rings[ix + 1][ir], rings[ix + 1][ir1], rings[ix][ir1]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(f"Skid_Rail_{'L' if sgn < 0 else 'R'}")
        bm.to_mesh(mesh)
        bm.free()
        set_smooth(mesh, True)
        rail = bpy.data.objects.new(mesh.name, mesh)
        rail.data.materials.append(mats["dark_ti"])
        link_obj(rail, col_sub)
        rail.parent = sub_root
        rail.shape_key_add(name="Basis", from_mix=False)
        for sk_name, amt in (("Buckle_Mid", 0.41), ("Buckle_Full", 1.00)):
            sk = rail.shape_key_add(name=sk_name, from_mix=False)
            for i, co in enumerate(orig_pts):
                env = math.pow(max(0.0, math.cos(min(1.0, abs(co.x) / 1.85) * math.pi * 0.5)), 1.35)
                kink = (0.14 if co.x > 0.02 else -0.06) * amt if abs(co.x) < 0.25 else 0.0
                sk.data[i].co = (co.x * (1.0 - amt * 0.08), co.y - sgn * env * amt * 0.28, co.z + env * amt * 0.62 + kink * env)
        skid_objs.append(rail)

        for sx in (-1.45, 0.0, 1.45):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sgn * 0.56, -0.89))
            st = bpy.context.active_object
            st.name = f"Skid_Strut_{'L' if sgn < 0 else 'R'}_{sx:.1f}"
            st.scale = (0.10, 0.065, 0.34)
            st.rotation_euler = (-sgn * 0.42, 0.0, 0.0)
            bpy.ops.object.transform_apply(scale=True)
            st.data.materials.append(mats["titanium"])
            link_obj(st, col_sub)
            st.parent = sub_root

    # Parent hull/slice/edge/rib meshes to Sub_Root & keyframe buckling shape keys!
    all_deform = hull_objs + slice_objs + edge_objs + rib_objs + skid_objs
    for o in all_deform:
        o.parent = sub_root

    key_frames_bk = [0, 36, 135, 252, 378, 413, 435, 456, 480, 510, 540, 570, 598, 599, 660, 719]
    for o in all_deform:
        if not o.data.shape_keys:
            continue
        sk_m = o.data.shape_keys.key_blocks["Buckle_Mid"]
        sk_f = o.data.shape_keys.key_blocks["Buckle_Full"]
        for fi in key_frames_bk:
            bk = float(frames[fi]["buckle_amount"])
            if bk <= 0.41:
                sk_m.value = bk / 0.41
                sk_f.value = 0.0
            else:
                u = (bk - 0.41) / 0.59
                sk_m.value = 1.0 - u
                sk_f.value = u
            sk_m.keyframe_insert("value", frame=fi)
            sk_f.keyframe_insert("value", frame=fi)

    # Animate Cutaway Peel Alpha smoothly (visible f=0..203, fully peeled f=230..598)
    for m_sl in (mats["carbon_slice"],):
        bsdf_sl = m_sl.node_tree.nodes["Principled BSDF"]
        for fi in (0, 200, 204, 218, 232, 252, 598, 599, 719):
            a = 1.0 - float(frames[fi]["cutaway_alpha"])
            bsdf_sl.inputs["Alpha"].default_value = a
            bsdf_sl.inputs["Alpha"].keyframe_insert("default_value", frame=fi)
    for o in slice_objs:
        key_hide(o, [(0, 231), (599, 719)])
    for o in edge_objs:
        key_hide(o, [(204, 598)])

    # Animate Sub_Root pitch/bob/visibility & propeller spin
    for fi in range(0, 720, 6):
        fr = frames[fi]
        sub_root.rotation_euler = (0.0, -float(fr["dive_pitch"]), 0.0)
        sub_root.location = (0.0, 0.0, float(fr["bob_y"]) * (1.0 - float(fr["buckle_amount"])))
        sub_root.keyframe_insert("rotation_euler", frame=fi)
        sub_root.keyframe_insert("location", frame=fi)
    fr_last = frames[719]
    sub_root.rotation_euler = (0.0, -float(fr_last["dive_pitch"]), 0.0)
    sub_root.location = (0.0, 0.0, float(fr_last["bob_y"]))
    sub_root.keyframe_insert("rotation_euler", frame=719)
    sub_root.keyframe_insert("location", frame=719)
    key_hide(sub_root, [(0, 598), (676, 719)])
    # Also hide all children cleanly via explicit range sync when sub_root hidden (Blender hides parent only in viewport; recurse for render!)
    for ch in col_sub.objects:
        if ch in slice_objs or ch in edge_objs or ch is sub_root:
            continue
        key_hide(ch, [(0, 598), (676, 719)])

    if prop_obj:
        for fi in (0, 36, 135, 252, 378, 456, 570, 598, 719):
            prop_obj.rotation_euler = (fi * 0.28, 0.0, 0.0)
            prop_obj.keyframe_insert("rotation_euler", frame=fi)

    # ---- MINIMALIST DIEGETIC OVERLAYS (ZERO busy red wireframe!) ----
    col_fx = get_col("Diegetic_FX")

    # 1. Slim LED waist ring (Emerald -> Cyan -> subtle Red)
    bpy.ops.mesh.primitive_torus_add(major_segments=96, minor_segments=16, major_radius=1.032, minor_radius=0.012, location=(0.0, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    ring_g = bpy.context.active_object
    ring_g.name = "Hull_Ring_Green"
    ring_g.data.materials.append(mats["ring_green"])
    link_obj(ring_g, col_fx)
    ring_g.parent = sub_root
    key_hide(ring_g, [(0, 74), (678, 719)])

    ring_c = ring_g.copy()
    ring_c.data = ring_g.data.copy()
    ring_c.name = "Hull_Ring_Cyan"
    ring_c.data.materials[0] = mats["ring_cyan"]
    link_obj(ring_c, col_fx)
    ring_c.parent = sub_root
    key_hide(ring_c, [(75, 202)])

    ring_r = ring_g.copy()
    ring_r.data = ring_g.data.copy()
    ring_r.name = "Hull_Ring_Red"
    ring_r.data.materials[0] = mats["ring_red"]
    link_obj(ring_r, col_fx)
    ring_r.parent = sub_root
    key_hide(ring_r, [(203, 412)])

    # 2. Dive Depth curved label (f=10..74, hero f=36)
    lbl_d = make_label_arc("Label_Depth_3400m", mats["lbl_depth"], 2.35, 0.50, 2.0, col_fx)
    lbl_d.location = (0.18, -0.35, -1.58)
    lbl_d.rotation_euler = (0.0, 0.0, 0.42)
    lbl_d.parent = sub_root
    key_hide(lbl_d, [(10, 74)])

    # 3. 12 Sleek Beveled Blue Pressure Arrows + High PSI Label (f=75..202, hero f=135)
    arrow_objs = []
    for ax in (-0.92, 0.92):
        for i in range(6):
            th = (i / 6.0) * 2.0 * math.pi + (math.pi / 6.0 if ax > 0 else 0.0)
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.020, radius2=0.020, depth=0.46)
            bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 0.34))
            ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.072, radius2=0.002, depth=0.22)
            bmesh.ops.rotate(bm, verts=ret["verts"], cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi, 3, "X"))
            bmesh.ops.translate(bm, verts=ret["verts"], vec=(0, 0, 0.06))
            mesh = bpy.data.meshes.new(f"Arrow_{ax:.1f}_{i}")
            bm.to_mesh(mesh)
            bm.free()
            set_smooth(mesh, True)
            ao = bpy.data.objects.new(mesh.name, mesh)
            ao.data.materials.append(mats["arrow_blue"])
            link_obj(ao, col_fx)
            ao.parent = sub_root
            dvec = Vector((0.0, -math.cos(th), math.sin(th))).normalized()
            ao.rotation_mode = "QUATERNION"
            ao.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(dvec)
            # Clamp upper arrows strictly below PSI ribbon!
            rad = 1.24 if dvec.z > 0.45 else 1.48
            ao.location = Vector((ax, 0.0, 0.0)) + dvec * rad
            key_hide(ao, [(75, 202)])
            arrow_objs.append(ao)

    lbl_p = make_label_arc("Label_PSI_380", mats["lbl_psi"], 3.15, 0.56, 2.5, col_fx)
    lbl_p.location = (0.0, -0.35, 2.38)
    lbl_p.rotation_euler = (0.0, 0.0, 0.24)
    lbl_p.parent = sub_root
    key_hide(lbl_p, [(75, 202)])

    # 4. RAZOR-SHARP BRANCHED HAIRLINE FRACTURE + REFRACTIVE MICRO-JET (f=248..520, hero f=252)
    rng_c = random.Random(2026)
    main_pts = []
    for i in range(44):
        u = i / 43.0
        th = -0.06 * math.pi + u * 0.48 * math.pi
        zig = math.sin(u * 61.0) * 0.013 + math.cos(u * 29.0) * 0.008 + rng_c.uniform(-0.004, 0.004)
        main_pts.append((1.922 + zig, th, R_OUT + 0.006))
    cr_core = make_crack_branch("Crack_Main_Core", main_pts, 0.0038, 0.0012, mats["crack_core"], col_fx)
    cr_rim = make_crack_branch("Crack_Main_Rim", main_pts, 0.0095, 0.0030, mats["crack_rim"], col_fx)
    cr_core.parent = sub_root
    cr_rim.parent = sub_root
    key_hide(cr_core, [(248, 520)])
    key_hide(cr_rim, [(248, 520)])

    # 3 tiny razor-thin side forks branching cleanly off the main fracture
    for fi_idx, (u_start, d_x, d_th) in enumerate(((0.28, -0.09, 0.06), (0.52, -0.12, -0.04), (0.72, -0.08, 0.08))):
        base_pt = main_pts[int(u_start * (len(main_pts) - 1))]
        f_pts = [(base_pt[0] + d_x * (k / 7.0) + rng_c.uniform(-0.005, 0.005), base_pt[1] + d_th * (k / 7.0), R_OUT + 0.006) for k in range(8)]
        fc = make_crack_branch(f"Crack_Fork_{fi_idx}", f_pts, 0.0022, 0.0005, mats["crack_core"], col_fx)
        fr_o = make_crack_branch(f"Crack_ForkRim_{fi_idx}", f_pts, 0.0052, 0.0012, mats["crack_rim"], col_fx)
        fc.parent = sub_root
        fr_o.parent = sub_root
        key_hide(fc, [(248, 520)])
        key_hide(fr_o, [(248, 520)])

    # Micro-jet glossy IOR 1.333 water droplets spraying sharply inward from fracture!
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(0, 0, -50))
    drop_proto = bpy.context.active_object
    drop_mesh = drop_proto.data
    drop_mesh.materials.append(mats["bubble"])
    set_smooth(drop_mesh, True)
    bpy.data.objects.remove(drop_proto, do_unlink=True)

    mj_rng = random.Random(314)
    for i in range(65):
        u = mj_rng.random()
        d_obj = bpy.data.objects.new(f"MicroJet_Drop_{i:02d}", drop_mesh)
        d_obj.location = (
            lerp(1.91, 0.72, u) + mj_rng.uniform(-0.04, 0.04) * u,
            lerp(-0.84, -0.05, u) + mj_rng.uniform(-0.08, 0.08) * u,
            lerp(0.42, 0.02, u) + mj_rng.uniform(-0.07, 0.07) * u,
        )
        sc = mj_rng.uniform(0.009, 0.026) * (0.65 + u * 0.7)
        d_obj.scale = (sc * 2.2, sc, sc)
        d_obj.rotation_euler = (0.0, 0.25, -0.45)
        link_obj(d_obj, col_fx)
        d_obj.parent = sub_root
        key_hide(d_obj, [(249, 465)])

    # 5. Clean 40 ms vs 150 ms BLINK arcs (f=292..412, hero f=378!)
    clock_root = bpy.data.objects.new("Clock_40ms_Root", None)
    clock_root.location = (0.0, -1.35, 0.0)
    link_obj(clock_root, col_fx)
    clock_root.parent = sub_root

    def make_arc(name, rad, thick, span_rad, z_ang_start, mat):
        crv = bpy.data.curves.new(name + "_c", "CURVE")
        crv.dimensions = "3D"
        crv.bevel_depth = thick
        crv.bevel_resolution = 4
        sp = crv.splines.new("POLY")
        segs = 64
        sp.points.add(segs)
        for i in range(segs + 1):
            a = z_ang_start - (i / segs) * span_rad
            sp.points[i].co = (math.cos(a) * rad, 0.0, math.sin(a) * rad, 1.0)
        obj = bpy.data.objects.new(name, crv)
        obj.data.materials.append(mat)
        link_obj(obj, col_fx)
        obj.parent = clock_root
        return obj

    g_span = math.pi * 1.45
    g_start = math.pi * 1.225
    arc_40 = make_arc("Arc_40ms_Red", 1.66, 0.030, g_span * (40.0 / 150.0), g_start, mats["ring_red"])
    arc_bl = make_arc("Arc_150ms_White", 1.82, 0.022, g_span, g_start, mats["ring_white"])
    lbl_40 = make_label_arc("Label_40ms", mats["lbl_40ms"], 1.95, 0.52, 2.0, col_fx, flat=True)
    lbl_40.location = (0.0, -0.05, 2.15)
    lbl_40.parent = clock_root
    lbl_bl = make_label_arc("Label_Blink", mats["lbl_blink"], 2.55, 0.54, 2.0, col_fx, flat=True)
    lbl_bl.location = (0.0, -0.05, -2.08)
    lbl_bl.parent = clock_root
    for o in (arc_40, arc_bl, lbl_40, lbl_bl):
        key_hide(o, [(292, 412)])
    # Face camera gently at f=378
    clock_root.rotation_euler = (0.0, 0.0, 0.24)

    # ---- 56 TORN CURVED LAMINATED CARBON & TITANIUM SHARDS ----
    col_deb = get_col("Debris_Implosion")
    s_rng = random.Random(9001)
    for i in range(56):
        is_ti = (i % 4 == 0)
        sz = 0.52 + ((i * 7) % 5) * 0.16
        if is_ti:
            crv = bpy.data.curves.new(f"RibShard_{i:02d}_c", "CURVE")
            crv.dimensions = "3D"
            crv.bevel_depth = 0.024
            crv.bevel_resolution = 2
            sp = crv.splines.new("POLY")
            sp.points.add(10)
            rad_s = (0.36 + (i % 3) * 0.12) * sz
            ang_s = 0.75 + (i % 4) * 0.22
            for k in range(11):
                a = (k / 10.0 - 0.5) * ang_s
                sp.points[k].co = (0.0, math.cos(a) * rad_s - rad_s, math.sin(a) * rad_s, 1.0)
            sh = bpy.data.objects.new(f"RibShard_{i:02d}", crv)
            sh.data.materials.append(mats["titanium"])
            link_obj(sh, col_deb)
        else:
            sh = make_curved_shard(
                f"CfShard_{i:02d}", i + 1,
                (0.30 + (i % 4) * 0.09) * sz,
                (0.26 + (i % 5) * 0.07) * sz,
                0.044, mats["carbon"], mats["cut_edge"], col_deb,
            )

        th = (i / 56.0) * 2.0 * math.pi * 3.0 + i * 0.43
        x0 = ((i % 9) - 4) * 0.34
        r0 = R_OUT + 0.02 + (i % 3) * 0.06
        vr_out = 2.0 + ((i * 19) % 10) * 0.36
        vx_out = (((i * 13) % 11) - 5) * 0.32
        vy_sink = -0.14 - ((i * 7) % 5) * 0.07
        spin = Vector((s_rng.uniform(0.3, 0.9), s_rng.uniform(0.3, 0.9), s_rng.uniform(0.3, 0.9)))

        for fi in (418, 435, 456, 485, 520, 550, 570, 599, 624, 665, 700):
            fr = frames[fi]
            p_in = float(fr["debris_inward"])
            p_out = float(fr["debris_outward"])
            rad_in = lerp(r0, 0.28 + abs(x0) * 0.14, p_in * p_in)
            rad = rad_in + p_out * vr_out * 2.10
            px = x0 * (1.0 - p_in * 0.30) + p_out * vx_out * 2.10
            py = -math.cos(th) * rad
            pz = math.sin(th) * rad + p_out * p_out * vy_sink * 3.2
            sh.location = (px, py, pz)
            sp_amt = p_in * 2.8 + p_out * 5.2
            sh.rotation_euler = (spin.x * sp_amt, spin.y * sp_amt, spin.z * sp_amt)
            sh.keyframe_insert("location", frame=fi)
            sh.keyframe_insert("rotation_euler", frame=fi)
        key_hide(sh, [(418, 695)])

    # ---- CONVERGING WATER-JET SPRAY (f=435..562, peak f=456 — zero barcode lines!) ----
    wj_rng = random.Random(555)
    for i in range(10):
        th = (i / 10.0) * 2.0 * math.pi + 0.14
        bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.14, radius2=0.46, depth=2.15, end_fill_type="NOTHING")
        pl = bpy.context.active_object
        pl.name = f"Water_Plume_{i:02d}"
        pl.data.materials.append(mats["water_plume"])
        set_smooth(pl.data, True)
        link_obj(pl, col_fx)
        dvec = Vector((0.0, -math.cos(th), math.sin(th))).normalized()
        pl.rotation_mode = "QUATERNION"
        pl.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(dvec)
        x_off = ((i % 3) - 1) * 0.56
        pl.location = Vector((x_off, 0.0, 0.0)) + dvec * 1.65
        key_hide(pl, [(435, 562)])

    for i in range(130):
        th = wj_rng.uniform(0, 2 * math.pi)
        rr = wj_rng.uniform(0.75, 2.35)
        xx = wj_rng.uniform(-1.15, 1.15)
        dr = bpy.data.objects.new(f"WaterJet_Drop_{i:03d}", drop_mesh)
        dvec = Vector((0.0, -math.cos(th), math.sin(th))).normalized()
        dr.location = Vector((xx, 0.0, 0.0)) + dvec * rr
        sc = wj_rng.uniform(0.014, 0.042)
        dr.scale = (sc, sc, sc * 3.1)
        dr.rotation_mode = "QUATERNION"
        dr.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(dvec)
        link_obj(dr, col_fx)
        key_hide(dr, [(435, 562)])

    # ---- REAL CYCLES VOLUMETRIC ADIABATIC PLASMA FLASH (f=558..598, peak f=570!) ----
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.45, location=(0.0, 0.0, 0.0))
    fl_core = bpy.context.active_object
    fl_core.name = "Adiabatic_Flash_Core"
    fl_core.scale = (1.35, 0.88, 0.88)
    bpy.ops.object.transform_apply(scale=True)
    fl_core.data.materials.append(mats["flash_core"])
    set_smooth(fl_core.data, True)
    link_obj(fl_core, col_fx)
    key_hide(fl_core, [(558, 598)])

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=2.75, location=(0.0, 0.0, 0.0))
    fl_cor = bpy.context.active_object
    fl_cor.name = "Adiabatic_Flash_Corona"
    fl_cor.scale = (1.42, 0.96, 0.96)
    bpy.ops.object.transform_apply(scale=True)
    fl_cor.data.materials.append(mats["flash_corona"])
    set_smooth(fl_cor.data, True)
    link_obj(fl_cor, col_fx)
    key_hide(fl_cor, [(558, 598)])

    # ---- REAL CYCLES REFRACTIVE CAVITATION BUBBLE CLUSTER (f=599..690, hero f=624!) ----
    col_cav = get_col("Cavitation")
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=0.92, location=(0.0, 0.0, 0.0))
    main_b = bpy.context.active_object
    main_b.name = "Cav_Main_Bubble"
    b_rng = random.Random(777)
    for v in main_b.data.vertices:
        wob = 1.0 + 0.05 * math.sin(v.co.x * 5.0) * math.cos(v.co.y * 6.0) + 0.03 * math.sin(v.co.z * 8.0)
        v.co *= wob
    main_b.data.materials.append(mats["bubble"])
    set_smooth(main_b.data, True)
    link_obj(main_b, col_cav)
    key_hide(main_b, [(599, 690)])

    for i in range(36):
        a1 = i * 2.39996
        y_off = ((i / 35.0) * 2.0 - 1.0) * 1.15
        rad = math.sqrt(max(0.05, 1.85 - y_off * y_off * 0.65))
        sb = bpy.data.objects.new(f"Cav_Sat_{i:02d}", drop_mesh)
        sc = 0.08 + (i % 5) * 0.055
        sb.scale = (sc, sc, sc)
        sb.location = (math.cos(a1) * rad * 0.92, math.sin(a1) * rad * 0.92, y_off * 0.92)
        link_obj(sb, col_cav)
        key_hide(sb, [(599, 690)])

    for i in range(190):
        u = b_rng.uniform(0, 2 * math.pi)
        v_ang = math.acos(2 * b_rng.random() - 1)
        rr = b_rng.uniform(0.95, 2.55)
        mb = bpy.data.objects.new(f"Cav_Micro_{i:03d}", drop_mesh)
        sc = b_rng.uniform(0.015, 0.048)
        mb.scale = (sc, sc, sc)
        mb.location = (rr * math.sin(v_ang) * math.cos(u), rr * math.sin(v_ang) * math.sin(u), rr * math.cos(v_ang) * 0.78)
        link_obj(mb, col_cav)
        key_hide(mb, [(599, 690)])

    # Ultra-thin radial Gaussian shockwave ring sheet (NO opaque donut!)
    bpy.ops.mesh.primitive_plane_add(size=10.5, location=(0.0, 0.0, 0.0), rotation=(0.14, 0.0, 0.0))
    shock = bpy.context.active_object
    shock.name = "Cav_Shockwave_Ring"
    shock.data.materials.append(mats["shock_ring"])
    link_obj(shock, col_cav)
    key_hide(shock, [(599, 690)])

    # ---- SUBTLE MARINE SNOW FOR DEPTH & CREAMY DOF BOKEH ----
    sn_rng = random.Random(101)
    for i in range(140):
        sn = bpy.data.objects.new(f"Snow_{i:03d}", drop_mesh.copy())
        sn.data.materials[0] = mats["snow"]
        sc = sn_rng.uniform(0.006, 0.020)
        sn.scale = (sc, sc, sc)
        sn.location = (sn_rng.uniform(-6.5, 6.5), sn_rng.uniform(-5.5, 6.5), sn_rng.uniform(-5.5, 5.5))
        link_obj(sn, col_env)

    # ---- 10:1 DhP0sJ3Bmkz STUDIO LIGHTING RIG ----
    col_l = get_col("Lighting")

    def add_area(name, loc, target, energy, color, sx, sy, spread_deg=60.0):
        ld = bpy.data.lights.new(name, "AREA")
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.energy = energy
        ld.color = color
        ld.spread = math.radians(spread_deg)
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        direction = Vector(target) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        link_obj(lo, col_l)
        return lo, ld

    key_o, key_d = add_area("Key_Overhead_Softbox", (3.2, -4.6, 6.8), (0.3, 0.0, 0.0), 1850.0, (0.76, 0.92, 1.0), 5.2, 2.0, 56.0)
    rim_o, rim_d = add_area("Rim_SilverBlue_Edge", (-4.8, 5.4, 4.2), (0.2, 0.0, 0.2), 2150.0, (0.58, 0.88, 1.0), 6.5, 0.9, 44.0)
    fill_o, fill_d = add_area("Fill_Abyss_Subtle", (5.0, -5.8, -3.5), (0.0, 0.0, 0.0), 195.0, (0.35, 0.68, 0.92), 5.0, 3.0, 95.0)
    # Practical warm chamber glow carving interior ribs against cold brushed titanium!
    int_o, int_d = add_area("Interior_Warm_Strip", (0.1, -0.35, -0.25), (0.1, 0.3, 0.5), 110.0, (1.0, 0.68, 0.28), 3.4, 0.35, 110.0)

    crack_ld = bpy.data.lights.new("Crack_Point", "POINT")
    crack_ld.energy = 0.0
    crack_ld.color = (1.0, 0.22, 0.06)
    crack_ld.shadow_soft_size = 0.04
    crack_o = bpy.data.objects.new("Crack_Point", crack_ld)
    crack_o.location = (1.92, -0.88, 0.44)
    link_obj(crack_o, col_l)
    crack_o.parent = sub_root

    flash_ld = bpy.data.lights.new("Flash_Point", "POINT")
    flash_ld.energy = 0.0
    flash_ld.color = (1.0, 0.56, 0.16)
    flash_ld.shadow_soft_size = 0.55
    flash_o = bpy.data.objects.new("Flash_Point", flash_ld)
    flash_o.location = (0.0, 0.0, 0.0)
    link_obj(flash_o, col_l)

    # Keyframe studio dim around adiabatic flash (f=548..598) so shards silhouette crisply!
    for fi in (0, 36, 135, 252, 378, 456, 528, 558, 570, 588, 602, 719):
        dim = 1.0 - float(frames[fi]["flash_darken"]) * 0.88
        key_d.energy = 1850.0 * dim
        rim_d.energy = 2150.0 * dim
        fill_d.energy = 195.0 * dim
        int_d.energy = 110.0 * dim if 204 <= fi <= 598 else 0.0
        fl_i = float(frames[fi]["flash_intensity"])
        flash_ld.energy = fl_i * 36000.0
        cr_i = float(frames[fi]["crack_progress"]) if fi < 520 else 0.0
        if fi == 252:
            cr_i = 1.0  # tack-visible hot fracture on hero macro!
        crack_ld.energy = cr_i * 115.0
        for ld in (key_d, rim_d, fill_d, int_d, flash_ld, crack_ld):
            ld.keyframe_insert("energy", frame=fi)

    # ---- CAMERA (Mirrors camera_timeline.json + tightened f/2.0 macro at f=252!) ----
    cam_d = bpy.data.cameras.new("MainCam")
    cam_d.sensor_fit = "VERTICAL"
    cam_d.sensor_height = 36.0
    cam_d.clip_start = 0.05
    cam_d.clip_end = 150.0
    cam_d.dof.use_dof = True
    cam_o = bpy.data.objects.new("MainCam", cam_d)
    link_obj(cam_o, get_col("Camera"))
    scene.camera = cam_o

    macro_pos = Vector((2.78, -2.55, 0.86))
    macro_tgt = Vector((1.88, -0.78, 0.30))
    macro_fov = 38.0
    crack_focus_world = Vector((1.92, -0.84, 0.42))

    cam_key_frames = sorted(set(list(range(0, 720, 6)) + [0, 36, 135, 228, 252, 276, 378, 456, 570, 598, 599, 624, 719]))
    for fi in cam_key_frames:
        fr = frames[fi]
        p_b = t2b(fr["cam_pos"])
        t_b = t2b(fr["cam_target"])
        fov = float(fr["fov"])

        # Smooth DhP0sJ3Bmkz surgical macro push-in around f=252 (t=8.40s)!
        w_mac = smoothstep(226, 248, fi) * (1.0 - smoothstep(262, 290, fi))
        if w_mac > 0.001:
            p_b = p_b.lerp(macro_pos, w_mac)
            t_b = t_b.lerp(macro_tgt, w_mac)
            fov = lerp(fov, macro_fov, w_mac)

        cam_o.location = p_b
        direction = (t_b - p_b).normalized()
        cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        cam_d.lens = 18.0 / math.tan(math.radians(fov) * 0.5)
        cam_d.dof.focus_distance = (crack_focus_world - p_b).length if w_mac > 0.4 else (t_b - p_b).length
        cam_d.dof.aperture_fstop = lerp(5.0, 2.0, w_mac)

        cam_o.keyframe_insert("location", frame=fi)
        cam_o.keyframe_insert("rotation_euler", frame=fi)
        cam_d.keyframe_insert("lens", frame=fi)
        cam_d.dof.keyframe_insert("focus_distance", frame=fi)
        cam_d.dof.keyframe_insert("aperture_fstop", frame=fi)

    # Hard cut #1 interpolation lock between f=598 and f=599
    set_interp(cam_o, "location", "LINEAR")
    set_interp(cam_o, "rotation_euler", "LINEAR")

    # ---- STAGE 1 PREFLIGHT MATH ASSERTS ----
    print("=== STAGE 1 PREFLIGHT MATH ===")
    check_frames = [0, 36, 135, 252, 378, 456, 570, 624, 719]
    corners = [
        Vector((-3.2, -1.0, -1.0)), Vector((3.1, 1.0, 1.0)),
        Vector((-3.2, 1.0, 0.0)), Vector((3.1, -1.0, 0.0)),
        Vector((0.0, -1.05, 1.1)), Vector((0.0, 1.05, -1.1)),
    ]
    report = {"bolts": bolt_count, "checks": {}}
    deps = bpy.context.evaluated_depsgraph_get()
    for fi in check_frames:
        scene.frame_set(fi)
        bpy.context.view_layer.update()
        cam_ev = cam_o.evaluated_get(deps)
        us, vs = [], []
        for c in corners:
            cw = sub_root.matrix_world @ c
            ndc = world_to_camera_view(scene, cam_ev, cw)
            us.append(ndc.x)
            vs.append(1.0 - ndc.y)
        mu, xu, mv, xv = min(us), max(us), min(vs), max(vs)
        print(f"PREFLIGHT f={fi:03d} (t={fi/30.0:5.2f}s) u=[{mu:.3f},{xu:.3f}] v=[{mv:.3f},{xv:.3f}] lens={cam_d.lens:.1f}mm f/{cam_d.dof.aperture_fstop:.1f}")
        report["checks"][str(fi)] = {"minU": round(mu, 3), "maxU": round(xu, 3), "minV": round(mv, 3), "maxV": round(xv, 3)}
        if fi != 252:  # macro close-up intentionally crops full hull!
            assert 0.02 < mu < 0.98 and 0.02 < xu < 0.98, f"Frame {fi} X clipped: u=[{mu:.3f},{xu:.3f}]"
            assert 0.15 < mv < 0.85 and 0.15 < xv < 0.85, f"Frame {fi} Y clipped: v=[{mv:.3f},{xv:.3f}]"

    # Loop parity assert (f=0 vs f=719)
    scene.frame_set(0)
    bpy.context.view_layer.update()
    p0 = cam_o.location.copy()
    scene.frame_set(719)
    bpy.context.view_layer.update()
    p1 = cam_o.location.copy()
    loop_delta = (p0 - p1).length
    print(f"LOOP_PARITY |cam(0)-cam(719)| = {loop_delta:.4f}m BOLTS={bolt_count}")
    assert loop_delta < 0.08, f"Loop mismatch: {loop_delta:.4f}m"
    assert bolt_count == 48, f"Expected 48 bolts, got {bolt_count}"

    report["loop_delta_m"] = round(loop_delta, 4)
    with open(os.path.join(out_dir, "preflight.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    if do_pack:
        bpy.ops.file.pack_all()
        blend_path = os.path.join(out_dir, "scene.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        print(f"SAVED_PACKED_BLEND {blend_path} bytes={os.path.getsize(blend_path)}")


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", default="")
    ap.add_argument("--tex", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pack", action="store_true")
    return ap.parse_args(argv)


if __name__ == "__main__":
    a = parse_args()
    build_scene(a.assets, a.tex, a.out, do_pack=a.pack)
