"""build_scene.py — Ultra-Real DhP0sJ3Bmkz-grade Blender 5.2.6 Cycles scene (Run #6 — Cinema 9.5+ Push).

Upgrades over Run #5 (8307e7e):
  1. Deep-ocean atmosphere: 3 feathered diagonal teal light-shaft planes (~0s Cycles overhead,
     zero world-space fog) + 10 camera-relative soft DOF foreground bokeh motes (replaces dots).
  2. Hero exterior micro-realism: titanium crevice AO + noise-driven saltwater Coat micro-sheen,
     yellow band edge AO, recessed bow viewport cockpit glow, and 10 feathered flow wisps (f=0135).
  3. Macro f=0252 polish (composition/crack/bolts/weave locked): 16 motion-blurred rising
     micro-bubbles right off the visible fissure lip + whisper titanium moisture sheen.
  4. Cutaway f=0378 complexity: backlit LED status clusters + glowing pressure dial face,
     3 sagging braided umbilical cable looms, chamfered rib rivets, refined cool-teal depth bounce.
  5. f=0456 sharper sculptural slate-cyan mist + 100 motion-blurred radial water-spray streaks;
     f=0624 seamless Z-fade + wider mid-bridge VDB_Cav_Mid (no hourglass!) + 2 noise-faded
     pressure-ripple shockwave wisps + foreground DOF bokeh bubbles.
  6. f=0570 R5 regression fix (em_l 6.2->1.3, prox max 2.65->1.35, density^2.2 turbulence gate)
     + 45 incandescent motion-blurred spark streaks + localized cyan-white pinch flash core.
  7. Bonus UV fix on CfPlate_* & FG_Splinter_* (true continuous 1:1 twill UVs, zero checkerboard).
"""
import argparse
import json
import math
import os
import random
import re
import sys

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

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


def mix_rgba_node(nt, blend_type="MULTIPLY", factor=0.8):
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


def set_interp(obj_or_data, data_path, mode="LINEAR"):
    ad = obj_or_data.animation_data
    if not ad or not ad.action:
        return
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
# MATERIALS (Run #3 — Matte-Satin Twill Carbon, Gunmetal Liner, Volumetric FX)
# ---------------------------------------------------------------------------
def build_materials(tex_dir, ph_dir):
    mats = {}

    def ph(name):
        p = os.path.join(ph_dir, name) if ph_dir else ""
        return p if os.path.exists(p) else None

    ph_metal_rgh = load_img(ph("metal_plate_02_rough.jpg"), "Non-Color")
    ph_metal_nor = load_img(ph("metal_plate_02_nor_gl.jpg"), "Non-Color")
    ph_rust_rgh = load_img(ph("rusty_metal_02_rough.jpg"), "Non-Color")

    # 1. Matte-Satin 2x2 Twill Woven Carbon Fiber (fixed UVs + salt/smudge wear, ZERO thermos glare!)
    m = bpy.data.materials.new("Mat_Carbon")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (8.5, 13.0, 1.0)  # 2.5x finer aerospace 2x2 twill weave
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
    ao.samples = 4
    ao.inputs["Distance"].default_value = 0.16
    _, ma_a, ma_b, ma_out = mix_rgba_node(nt, "MULTIPLY", 0.78)
    nt.links.new(cf_a.outputs["Color"], ma_a)
    nt.links.new(ao.outputs["AO"], ma_b)
    nt.links.new(ma_out, bsdf.inputs["Base Color"])

    # Combine weave roughness + subtle salt/handling variation (0.28..0.52)
    mr_cf = nt.nodes.new("ShaderNodeMapRange")
    mr_cf.inputs["From Min"].default_value = 0.15
    mr_cf.inputs["From Max"].default_value = 0.75
    mr_cf.inputs["To Min"].default_value = 0.28
    mr_cf.inputs["To Max"].default_value = 0.50
    nt.links.new(cf_r.outputs["Color"], mr_cf.inputs["Value"])
    if ph_metal_rgh:
        pr = nt.nodes.new("ShaderNodeTexImage")
        pr.image = ph_metal_rgh
        pr.projection = "BOX"
        pr.projection_blend = 0.2
        mp2 = nt.nodes.new("ShaderNodeMapping")
        mp2.inputs["Scale"].default_value = (1.8, 1.8, 1.8)
        nt.links.new(tc.outputs["Object"], mp2.inputs["Vector"])
        nt.links.new(mp2.outputs["Vector"], pr.inputs["Vector"])
        _, mf_a, mf_b, mf_out = mix_float_node(nt, 0.28)
        nt.links.new(mr_cf.outputs["Result"], mf_a)
        nt.links.new(pr.outputs["Color"], mf_b)
        nt.links.new(mf_out, bsdf.inputs["Roughness"])
    else:
        nt.links.new(mr_cf.outputs["Result"], bsdf.inputs["Roughness"])

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.9
    nt.links.new(cf_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Metallic"].default_value = 0.14
    bsdf.inputs["Coat Weight"].default_value = 0.20  # low restrained satin coat (zero mirror band!)
    bsdf.inputs["Coat Roughness"].default_value = 0.36
    bsdf.inputs["Specular IOR Level"].default_value = 0.45
    mats["carbon"] = m

    m_slice = m.copy()
    m_slice.name = "Mat_Carbon_Slice"
    mats["carbon_slice"] = m_slice

    # 2. Dark Gunmetal Anodized-Slate Machined Interior Liner (panel seams + rivets, NO beige wall!)
    m = bpy.data.materials.new("Mat_Liner")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.6, 3.0, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    la = nt.nodes.new("ShaderNodeTexImage")
    la.image = load_img(os.path.join(tex_dir, "liner_albedo.png"), "sRGB")
    lr = nt.nodes.new("ShaderNodeTexImage")
    lr.image = load_img(os.path.join(tex_dir, "liner_rough.png"), "Non-Color")
    lb = nt.nodes.new("ShaderNodeTexImage")
    lb.image = load_img(os.path.join(tex_dir, "liner_bump.png"), "Non-Color")
    for n in (la, lr, lb):
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 4
    ao.inputs["Distance"].default_value = 0.22
    _, ml_a, ml_b, ml_out = mix_rgba_node(nt, "MULTIPLY", 0.85)
    nt.links.new(la.outputs["Color"], ml_a)
    nt.links.new(ao.outputs["AO"], ml_b)
    nt.links.new(ml_out, bsdf.inputs["Base Color"])
    nt.links.new(lr.outputs["Color"], bsdf.inputs["Roughness"])
    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.45
    bmp.inputs["Distance"].default_value = 0.008
    nt.links.new(lb.outputs["Color"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Metallic"].default_value = 0.84
    mats["liner"] = m

    # 3. Dark Sheared Carbon-Composite Cut Edge (charcoal layered plies, zero bright grey foil!)
    m = bpy.data.materials.new("Mat_Cut_Edge")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = "X"
    wv.inputs["Scale"].default_value = 54.0
    wv.inputs["Distortion"].default_value = 3.2
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.02, 0.025, 0.032, 1.0)
    ramp.color_ramp.elements[1].color = (0.095, 0.11, 0.13, 1.0)
    nt.links.new(wv.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.78
    b.inputs["Metallic"].default_value = 0.15
    mats["cut_edge"] = m

    # 4. Brushed Aerospace Grade-5 Titanium (AO=4 fast, scratches + crevice grime!)
    m = bpy.data.materials.new("Mat_Titanium")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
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

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 4
    ao.inputs["Distance"].default_value = 0.18
    ao_pw = nt.nodes.new("ShaderNodeMath")
    ao_pw.operation = "POWER"
    ao_pw.inputs[1].default_value = 1.35
    nt.links.new(ao.outputs["AO"], ao_pw.inputs[0])
    _, mt_a, mt_b, mt_out = mix_rgba_node(nt, "MULTIPLY", 0.88)
    nt.links.new(ti_a.outputs["Color"], mt_a)
    nt.links.new(ao_pw.outputs["Value"], mt_b)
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
        mr.inputs["To Min"].default_value = 0.22
        mr.inputs["To Max"].default_value = 0.50
        nt.links.new(mr_out, mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    else:
        nt.links.new(ti_r.outputs["Color"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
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
        nm.inputs["Strength"].default_value = 0.24
        nt.links.new(pn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    # Subtle wet saltwater/condensation moisture sheen micro-variation (safe for f=0252 macro!)
    ns_wet = nt.nodes.new("ShaderNodeTexNoise")
    ns_wet.inputs["Scale"].default_value = 6.5
    ns_wet.inputs["Detail"].default_value = 6.0
    ns_wet.inputs["Roughness"].default_value = 0.60
    nt.links.new(tc.outputs["Object"], ns_wet.inputs["Vector"])
    mr_cw = nt.nodes.new("ShaderNodeMapRange"); mr_cw.clamp = True
    mr_cw.inputs["From Min"].default_value = 0.28
    mr_cw.inputs["From Max"].default_value = 0.74
    mr_cw.inputs["To Min"].default_value = 0.14
    mr_cw.inputs["To Max"].default_value = 0.34
    nt.links.new(ns_wet.outputs["Fac"], mr_cw.inputs["Value"])
    nt.links.new(mr_cw.outputs["Result"], bsdf.inputs["Coat Weight"])
    mr_cr = nt.nodes.new("ShaderNodeMapRange"); mr_cr.clamp = True
    mr_cr.inputs["From Min"].default_value = 0.25
    mr_cr.inputs["From Max"].default_value = 0.75
    mr_cr.inputs["To Min"].default_value = 0.36
    mr_cr.inputs["To Max"].default_value = 0.16
    nt.links.new(ns_wet.outputs["Fac"], mr_cr.inputs["Value"])
    nt.links.new(mr_cr.outputs["Result"], bsdf.inputs["Coat Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.94
    bsdf.inputs["Anisotropic"].default_value = 0.36
    bsdf.inputs["Anisotropic Rotation"].default_value = 0.25
    mats["titanium"] = m

    # 5. Dark Anodized Structural Titanium (shroud, bezel, skids, washers, racks)
    m = bpy.data.materials.new("Mat_Dark_Ti")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 4
    ao.inputs["Distance"].default_value = 0.12
    _, md_a, md_b, md_out = mix_rgba_node(nt, "MULTIPLY", 0.80)
    md_a.default_value = (0.10, 0.125, 0.155, 1.0)
    nt.links.new(ao.outputs["AO"], md_b)
    nt.links.new(md_out, b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.92
    b.inputs["Roughness"].default_value = 0.32
    mats["dark_ti"] = m

    # 6. Weathered Oil/Salt Hex Bolts (crevice AO + subtle roughness grime + edge sheen!)
    m = bpy.data.materials.new("Mat_Hex_Bolt")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 38.0
    ns.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 4
    ao.inputs["Distance"].default_value = 0.08
    _, mb_a, mb_b, mb_out = mix_rgba_node(nt, "MULTIPLY", 0.88)
    mb_a.default_value = (0.28, 0.31, 0.36, 1.0)
    nt.links.new(ao.outputs["AO"], mb_b)
    nt.links.new(mb_out, b.inputs["Base Color"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = 0.18
    mr.inputs["To Max"].default_value = 0.46
    nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])
    b.inputs["Metallic"].default_value = 0.96
    mats["bolt"] = m

    # 7. Torque-Witness Paint Stripe (faded aerospace inspection lacquer on flange bolts)
    m = bpy.data.materials.new("Mat_Torque_Mark")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.72, 0.16, 0.10, 1.0)
    b.inputs["Roughness"].default_value = 0.52
    b.inputs["Metallic"].default_value = 0.05
    mats["torque"] = m

    # 8. Industrial Safety Yellow Band (worn, chipped dark edges)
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
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (0.05, 0.06, 0.07, 1.0)
    ramp.color_ramp.elements[1].position = 0.42
    ramp.color_ramp.elements[1].color = (0.64, 0.34, 0.018, 1.0)
    nt.links.new(wear_src, ramp.inputs["Fac"])
    ao_y = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_y.samples = 4
    ao_y.inputs["Distance"].default_value = 0.12
    _, my_a, my_b, my_out = mix_rgba_node(nt, "MULTIPLY", 0.62)
    nt.links.new(ramp.outputs["Color"], my_a)
    nt.links.new(ao_y.outputs["AO"], my_b)
    nt.links.new(my_out, b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.14
    b.inputs["Roughness"].default_value = 0.44
    b.inputs["Coat Weight"].default_value = 0.26
    mats["amber"] = m

    # 9. Matte Nitrile O-Ring Rubber
    m = bpy.data.materials.new("Mat_ORing")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.024, 0.028, 1.0)
    b.inputs["Roughness"].default_value = 0.72
    mats["oring"] = m

    # 10. Cable Looms (matte braided slate + dark copper-orange conduit)
    m = bpy.data.materials.new("Mat_Cable_Slate")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.05, 0.065, 0.08, 1.0)
    b.inputs["Roughness"].default_value = 0.68
    mats["cable_slate"] = m

    m = bpy.data.materials.new("Mat_Cable_Amber")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.42, 0.16, 0.03, 1.0)
    b.inputs["Roughness"].default_value = 0.56
    mats["cable_amber"] = m

    # 11. Conical Acrylic Viewport Glass (IOR 1.49)
    m = bpy.data.materials.new("Mat_Acrylic_Glass")
    m.use_nodes = True
    nt = m.node_tree
    out = nt.nodes["Material Output"]
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.82, 0.94, 1.0, 1.0)
    b.inputs["Roughness"].default_value = 0.025
    b.inputs["IOR"].default_value = 1.49
    b.inputs["Transmission Weight"].default_value = 0.97
    vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
    vol.inputs["Color"].default_value = (0.58, 0.90, 0.96, 1.0)
    vol.inputs["Density"].default_value = 0.7
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    mats["acrylic"] = m

    # 12. Diamond-Plate Floor Deck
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
    b.inputs["Metallic"].default_value = 0.80
    b.inputs["Roughness"].default_value = 0.38
    mats["deck"] = m

    # 13. Subtle Cool-Blue + Amber Interior LEDs (NO beige wash!)
    def make_em(name, rgba, strength, rough=0.2, alpha=1.0):
        mm = bpy.data.materials.new(name)
        mm.use_nodes = True
        bb = mm.node_tree.nodes["Principled BSDF"]
        bb.inputs["Base Color"].default_value = rgba
        bb.inputs["Emission Color"].default_value = rgba
        bb.inputs["Emission Strength"].default_value = strength
        bb.inputs["Roughness"].default_value = rough
        bb.inputs["Alpha"].default_value = alpha
        return mm

    mats["led_cool"] = make_em("Mat_LED_Cool", (0.28, 0.78, 1.0, 1.0), 5.5)
    mats["led_amber"] = make_em("Mat_LED_Amber", (1.0, 0.56, 0.16, 1.0), 3.6)
    mats["led_red"] = make_em("Mat_LED_Red", (1.0, 0.18, 0.10, 1.0), 5.0)
    mats["spark_white"] = make_em("Mat_Spark_White", (1.0, 0.78, 0.46, 1.0), 54.0)
    mats["spark_amber"] = make_em("Mat_Spark_Amber", (1.0, 0.42, 0.08, 1.0), 34.0)
    mats["spray_streak"] = make_em("Mat_Spray_Streak", (0.58, 0.88, 0.98, 1.0), 1.35, rough=0.15, alpha=0.58)

    # 14. Console Telemetry Screen
    m = bpy.data.materials.new("Mat_Console_Screen")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    img_n = nt.nodes.new("ShaderNodeTexImage")
    img_n.image = load_img(os.path.join(tex_dir, "console_screen.png"), "sRGB")
    nt.links.new(img_n.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(img_n.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 2.4
    b.inputs["Roughness"].default_value = 0.14
    mats["console_screen"] = m

    # 15. Physical Recessed Fracture Void + Deep Internal Amber Spill (ZERO orange sticker!)
    m = bpy.data.materials.new("Mat_Crack_Void")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.008, 0.008, 0.010, 1.0)
    b.inputs["Roughness"].default_value = 0.92
    mats["crack_void"] = m

    mats["crack_core"] = make_em("Mat_Crack_Core", (1.0, 0.62, 0.24, 1.0), 26.0)
    mats["crack_rim"] = make_em("Mat_Crack_Rim", (0.85, 0.10, 0.02, 1.0), 6.5)

    # 16. Delicate Refractive Micro-Bubbles (tiny glistening underwater spheres)
    m = bpy.data.materials.new("Mat_Micro_Bubble")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.30
    b.inputs["Base Color"].default_value = (0.62, 0.88, 0.98, 1.0)
    b.inputs["IOR"].default_value = 1.333
    b.inputs["Transmission Weight"].default_value = 0.95
    b.inputs["Roughness"].default_value = 0.06
    b.inputs["Emission Color"].default_value = (0.35, 0.78, 0.95, 1.0)
    em_sc = nt.nodes.new("ShaderNodeMath")
    em_sc.operation = "MULTIPLY"
    em_sc.inputs[1].default_value = 0.30
    nt.links.new(lw.outputs["Fresnel"], em_sc.inputs[0])
    nt.links.new(em_sc.outputs["Value"], b.inputs["Emission Strength"])
    mats["bubble"] = m

    # 17. Soft Out-of-Focus Bokeh Marine Snow (NO white starfield pinpricks!)
    m = bpy.data.materials.new("Mat_Snow")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bs.inputs["Base Color"].default_value = (0.18, 0.50, 0.66, 1.0)
    bs.inputs["Emission Color"].default_value = (0.20, 0.54, 0.72, 1.0)
    bs.inputs["Emission Strength"].default_value = 0.18
    bs.inputs["Roughness"].default_value = 0.90
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.14
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(bs.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    mats["snow"] = m

    # 18. Volumetric Converging Implosion Water-Mist Spray Curtain (f=456 — ZERO Tic-Tacs!)
    m = bpy.data.materials.new("Mat_Spray_Vol")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (0.42, 0.82, 0.96, 1.0)
    pv.inputs["Anisotropy"].default_value = 0.45
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # Cylindrical radial distance in Object coords inside big domain box (0..3.6m)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["Y"], comb.inputs["Y"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Z"])
    rad = nt.nodes.new("ShaderNodeVectorMath")
    rad.operation = "LENGTH"
    nt.links.new(comb.outputs["Vector"], rad.inputs[0])
    # Mask axially (|x| < 1.35m) AND radially (0.35 < r < 2.45m, fading softly to 0!)
    absx = nt.nodes.new("ShaderNodeMath")
    absx.operation = "ABSOLUTE"
    nt.links.new(sep.outputs["X"], absx.inputs[0])
    ax_m = nt.nodes.new("ShaderNodeMapRange")
    ax_m.inputs["From Min"].default_value = 0.15
    ax_m.inputs["From Max"].default_value = 1.45
    ax_m.inputs["To Min"].default_value = 1.0
    ax_m.inputs["To Max"].default_value = 0.0
    nt.links.new(absx.outputs["Value"], ax_m.inputs["Value"])
    r_in = nt.nodes.new("ShaderNodeMapRange")
    r_in.inputs["From Min"].default_value = 0.25
    r_in.inputs["From Max"].default_value = 0.85
    nt.links.new(rad.outputs["Value"], r_in.inputs["Value"])
    r_out = nt.nodes.new("ShaderNodeMapRange")
    r_out.inputs["From Min"].default_value = 0.95
    r_out.inputs["From Max"].default_value = 2.45
    r_out.inputs["To Min"].default_value = 1.0
    r_out.inputs["To Max"].default_value = 0.0
    nt.links.new(rad.outputs["Value"], r_out.inputs["Value"])
    # Stretch noise radially for rushing high-speed water curtain streaks!
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (3.8, 1.3, 1.3)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 2.8
    ns.inputs["Detail"].default_value = 8.0
    ns.inputs["Roughness"].default_value = 0.65
    nt.links.new(mp.outputs["Vector"], ns.inputs["Vector"])
    n_ramp = nt.nodes.new("ShaderNodeMapRange")
    n_ramp.inputs["From Min"].default_value = 0.44
    n_ramp.inputs["From Max"].default_value = 0.78
    nt.links.new(ns.outputs["Fac"], n_ramp.inputs["Value"])
    m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"
    nt.links.new(ax_m.outputs["Result"], m1.inputs[0]); nt.links.new(r_in.outputs["Result"], m1.inputs[1])
    m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"
    nt.links.new(m1.outputs["Value"], m2.inputs[0]); nt.links.new(r_out.outputs["Result"], m2.inputs[1])
    m3 = nt.nodes.new("ShaderNodeMath"); m3.operation = "MULTIPLY"
    nt.links.new(m2.outputs["Value"], m3.inputs[0]); nt.links.new(n_ramp.outputs["Result"], m3.inputs[1])
    m4 = nt.nodes.new("ShaderNodeMath"); m4.operation = "MULTIPLY"; m4.inputs[1].default_value = 1.65
    nt.links.new(m3.outputs["Value"], m4.inputs[0])
    nt.links.new(m4.outputs["Value"], pv.inputs["Density"])
    # Subtle scatter glow so mist reads cleanly against deep teal water
    pv.inputs["Emission Color"].default_value = (0.36, 0.78, 0.96, 1.0)
    em_m = nt.nodes.new("ShaderNodeMath"); em_m.operation = "MULTIPLY"; em_m.inputs[1].default_value = 0.55
    nt.links.new(m3.outputs["Value"], em_m.inputs[0])
    nt.links.new(em_m.outputs["Value"], pv.inputs["Emission Strength"])
    nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])
    mats["spray_vol"] = m

    # 19. Unbounded Feathered Volumetric Adiabatic Plasma Flash (f=570 — ZERO hard oval edge!)
    m = bpy.data.materials.new("Mat_Plasma_Unbounded")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # Domain cube is 14x10x10m! Normalize Object coords to plasma ellipsoid (3.6, 2.2, 2.2) so density=0 well before boundary!
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / 3.6, 1.0 / 2.2, 1.0 / 2.2)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    nt.links.new(mp.outputs["Vector"], ln.inputs[0])
    # Swirling 3D turbulence warps distance for organic wispy adiabatic filaments!
    ns_w = nt.nodes.new("ShaderNodeTexNoise")
    ns_w.inputs["Scale"].default_value = 1.65
    ns_w.inputs["Detail"].default_value = 7.0
    ns_w.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], ns_w.inputs["Vector"])
    nw_off = nt.nodes.new("ShaderNodeMapRange")
    nw_off.inputs["From Min"].default_value = 0.0
    nw_off.inputs["From Max"].default_value = 1.0
    nw_off.inputs["To Min"].default_value = -0.22
    nw_off.inputs["To Max"].default_value = 0.24
    nt.links.new(ns_w.outputs["Fac"], nw_off.inputs["Value"])
    d_add = nt.nodes.new("ShaderNodeMath"); d_add.operation = "ADD"
    nt.links.new(ln.outputs["Value"], d_add.inputs[0]); nt.links.new(nw_off.outputs["Result"], d_add.inputs[1])
    fall = nt.nodes.new("ShaderNodeMapRange")
    fall.clamp = True
    fall.inputs["From Min"].default_value = 0.0
    fall.inputs["From Max"].default_value = 0.88
    fall.inputs["To Min"].default_value = 1.0
    fall.inputs["To Max"].default_value = 0.0
    nt.links.new(d_add.outputs["Value"], fall.inputs["Value"])
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 3.8
    nt.links.new(fall.outputs["Result"], pw.inputs[0])
    # Fine filament breakup
    ns_f = nt.nodes.new("ShaderNodeTexNoise")
    ns_f.inputs["Scale"].default_value = 3.8
    ns_f.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], ns_f.inputs["Vector"])
    nf_rm = nt.nodes.new("ShaderNodeMapRange")
    nf_rm.inputs["From Min"].default_value = 0.25
    nf_rm.inputs["From Max"].default_value = 0.82
    nf_rm.inputs["To Min"].default_value = 0.28
    nf_rm.inputs["To Max"].default_value = 1.45
    nt.links.new(ns_f.outputs["Fac"], nf_rm.inputs["Value"])
    em_raw = nt.nodes.new("ShaderNodeMath"); em_raw.operation = "MULTIPLY"
    nt.links.new(pw.outputs["Value"], em_raw.inputs[0]); nt.links.new(nf_rm.outputs["Result"], em_raw.inputs[1])
    em_str = nt.nodes.new("ShaderNodeMath"); em_str.operation = "MULTIPLY"; em_str.inputs[1].default_value = 165.0
    nt.links.new(em_raw.outputs["Value"], em_str.inputs[0])
    # Temperature gradient: hot blue-white core (9200K) -> molten amber filaments (1900K)!
    bb = nt.nodes.new("ShaderNodeBlackbody")
    t_rm = nt.nodes.new("ShaderNodeMapRange")
    t_rm.inputs["From Min"].default_value = 0.0
    t_rm.inputs["From Max"].default_value = 0.92
    t_rm.inputs["To Min"].default_value = 1750.0
    t_rm.inputs["To Max"].default_value = 9200.0
    nt.links.new(fall.outputs["Result"], t_rm.inputs["Value"])
    nt.links.new(t_rm.outputs["Result"], bb.inputs["Temperature"])
    nt.links.new(bb.outputs["Color"], pv.inputs["Emission Color"])
    nt.links.new(em_str.outputs["Value"], pv.inputs["Emission Strength"])
    # Slight deep-teal smoke absorption around outer wispy halo
    dn = nt.nodes.new("ShaderNodeMath"); dn.operation = "MULTIPLY"; dn.inputs[1].default_value = 0.35
    nt.links.new(pw.outputs["Value"], dn.inputs[0])
    nt.links.new(dn.outputs["Value"], pv.inputs["Density"])
    pv.inputs["Color"].default_value = (0.12, 0.34, 0.45, 1.0)
    nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])
    mats["plasma_vol"] = m

    # 20. Turbulent Cavitation Vapor Cavity (f=624 — ZERO glass marble / white donut!)
    m = bpy.data.materials.new("Mat_Cav_Vapor")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (0.58, 0.86, 0.94, 1.0)
    pv.inputs["Anisotropy"].default_value = 0.35
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
    nt.links.new(tc.outputs["Object"], ln.inputs[0])
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 3.2; ns.inputs["Detail"].default_value = 8.0; ns.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    no = nt.nodes.new("ShaderNodeMapRange"); no.inputs["To Min"].default_value = -0.35; no.inputs["To Max"].default_value = 0.35
    nt.links.new(ns.outputs["Fac"], no.inputs["Value"])
    da = nt.nodes.new("ShaderNodeMath"); da.operation = "ADD"
    nt.links.new(ln.outputs["Value"], da.inputs[0]); nt.links.new(no.outputs["Result"], da.inputs[1])
    rm = nt.nodes.new("ShaderNodeMapRange"); rm.clamp = True; rm.inputs["From Min"].default_value = 0.0; rm.inputs["From Max"].default_value = 1.35; rm.inputs["To Min"].default_value = 1.0; rm.inputs["To Max"].default_value = 0.0
    nt.links.new(da.outputs["Value"], rm.inputs["Value"])
    dn = nt.nodes.new("ShaderNodeMath"); dn.operation = "MULTIPLY"; dn.inputs[1].default_value = 2.8
    nt.links.new(rm.outputs["Result"], dn.inputs[0])
    nt.links.new(dn.outputs["Value"], pv.inputs["Density"])
    # Subtle cooling amber-pearl internal vapor glow (no stark white eyeball!)
    bb = nt.nodes.new("ShaderNodeBlackbody")
    t_rm = nt.nodes.new("ShaderNodeMapRange"); t_rm.inputs["To Min"].default_value = 4200.0; t_rm.inputs["To Max"].default_value = 2400.0
    nt.links.new(rm.outputs["Result"], t_rm.inputs["Value"])
    nt.links.new(t_rm.outputs["Result"], bb.inputs["Temperature"])
    nt.links.new(bb.outputs["Color"], pv.inputs["Emission Color"])
    em_p = nt.nodes.new("ShaderNodeMath"); em_p.operation = "POWER"; em_p.inputs[1].default_value = 3.2
    nt.links.new(rm.outputs["Result"], em_p.inputs[0])
    em_s = nt.nodes.new("ShaderNodeMath"); em_s.operation = "MULTIPLY"; em_s.inputs[1].default_value = 2.4
    nt.links.new(em_p.outputs["Value"], em_s.inputs[0])
    nt.links.new(em_s.outputs["Value"], pv.inputs["Emission Strength"])
    nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])
    mats["cav_vapor"] = m

    # 21. Feathered Volumetric Shockwave Pressure Shell (NO rigid Saturn torus rings!)
    m = bpy.data.materials.new("Mat_Shock_Shell")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (0.30, 0.78, 0.94, 1.0)
    pv.inputs["Emission Color"].default_value = (0.28, 0.76, 0.96, 1.0)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 1.0, 1.25)  # slightly flattened oblate shockwave!
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
    nt.links.new(mp.outputs["Vector"], ln.inputs[0])
    sub = nt.nodes.new("ShaderNodeMath"); sub.operation = "SUBTRACT"; sub.inputs[1].default_value = 2.45
    nt.links.new(ln.outputs["Value"], sub.inputs[0])
    ab = nt.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"
    nt.links.new(sub.outputs["Value"], ab.inputs[0])
    shell = nt.nodes.new("ShaderNodeMapRange"); shell.clamp = True; shell.inputs["From Min"].default_value = 0.0; shell.inputs["From Max"].default_value = 0.42; shell.inputs["To Min"].default_value = 1.0; shell.inputs["To Max"].default_value = 0.0
    nt.links.new(ab.outputs["Value"], shell.inputs["Value"])
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 2.4
    nt.links.new(shell.outputs["Result"], pw.inputs[0])
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 2.4; ns.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    nt.links.new(pw.outputs["Value"], mul.inputs[0]); nt.links.new(ns.outputs["Fac"], mul.inputs[1])
    dn = nt.nodes.new("ShaderNodeMath"); dn.operation = "MULTIPLY"; dn.inputs[1].default_value = 0.24
    nt.links.new(mul.outputs["Value"], dn.inputs[0])
    em_s = nt.nodes.new("ShaderNodeMath"); em_s.operation = "MULTIPLY"; em_s.inputs[1].default_value = 0.85
    nt.links.new(mul.outputs["Value"], em_s.inputs[0])
    nt.links.new(dn.outputs["Value"], pv.inputs["Density"])
    nt.links.new(em_s.outputs["Value"], pv.inputs["Emission Strength"])
    nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])
    mats["shock_shell"] = m

    # 22. Sleek Translucent Diegetic Overlays (chevrons, thin hairline clock arcs, labels)
    def make_trans_em(name, rgb, strength, alpha):
        mm = bpy.data.materials.new(name)
        mm.use_nodes = True
        nt = mm.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*rgb, 1.0)
        em.inputs["Strength"].default_value = strength
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs["Fac"].default_value = alpha
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        return mm

    mats["ring_green"] = make_trans_em("Mat_Ring_Green", (0.04, 0.94, 0.42), 3.6, 0.88)
    mats["ring_cyan"] = make_trans_em("Mat_Ring_Cyan", (0.14, 0.84, 1.0), 3.4, 0.85)
    mats["ring_red"] = make_trans_em("Mat_Ring_Red", (1.0, 0.16, 0.10), 3.6, 0.90)
    mats["arc_white_hair"] = make_trans_em("Mat_Arc_White_Hair", (0.86, 0.94, 1.0), 1.9, 0.65)
    mats["chev_blue"] = make_trans_em("Mat_Chev_Blue", (0.18, 0.82, 1.0), 2.8, 0.72)

    def make_label_mat(name, png_name, strength=2.2):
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
    mats["lbl_psi"] = make_label_mat("Mat_Lbl_PSI", "lbl_psi_380.png", 2.1)
    mats["lbl_40ms"] = make_label_mat("Mat_Lbl_40ms", "lbl_40ms.png", 2.4)
    mats["lbl_blink"] = make_label_mat("Mat_Lbl_Blink", "lbl_blink.png", 2.1)

    # 23. Fast Camera-Facing Feathered Diagonal Ocean Light Shaft (~0s Cycles overhead!)
    def make_godray_mat(name, strength=0.46, seed_off=0.0):
        mm = bpy.data.materials.new(name)
        mm.use_nodes = True
        nt = mm.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (0.14, 0.56, 0.72, 1.0)
        em.inputs["Strength"].default_value = strength
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
        # Horizontal bell curve: sin(u * pi)^2.6 (zero hard edges!)
        mu_u = nt.nodes.new("ShaderNodeMath"); mu_u.operation = "MULTIPLY"; mu_u.inputs[1].default_value = math.pi
        nt.links.new(sep.outputs["X"], mu_u.inputs[0])
        sn_u = nt.nodes.new("ShaderNodeMath"); sn_u.operation = "SINE"
        nt.links.new(mu_u.outputs["Value"], sn_u.inputs[0])
        pw_u = nt.nodes.new("ShaderNodeMath"); pw_u.operation = "POWER"; pw_u.inputs[1].default_value = 2.6
        nt.links.new(sn_u.outputs["Value"], pw_u.inputs[0])
        # Vertical fade: brighter top, dissolves smoothly into abyss nadir
        rm_vt = nt.nodes.new("ShaderNodeMapRange"); rm_vt.clamp = True
        rm_vt.inputs["From Min"].default_value = 0.08
        rm_vt.inputs["From Max"].default_value = 0.92
        rm_vt.inputs["To Min"].default_value = 0.0
        rm_vt.inputs["To Max"].default_value = 1.0
        nt.links.new(sep.outputs["Y"], rm_vt.inputs["Value"])
        pw_vt = nt.nodes.new("ShaderNodeMath"); pw_vt.operation = "POWER"; pw_vt.inputs[1].default_value = 1.55
        nt.links.new(rm_vt.outputs["Result"], pw_vt.inputs[0])
        # Soft top taper so upper edge never clips
        rm_tp = nt.nodes.new("ShaderNodeMapRange"); rm_tp.clamp = True
        rm_tp.inputs["From Min"].default_value = 0.85
        rm_tp.inputs["From Max"].default_value = 1.0
        rm_tp.inputs["To Min"].default_value = 1.0
        rm_tp.inputs["To Max"].default_value = 0.0
        nt.links.new(sep.outputs["Y"], rm_tp.inputs["Value"])
        # Streaky caustic ray noise stretched vertically
        mp_n = nt.nodes.new("ShaderNodeMapping")
        mp_n.inputs["Scale"].default_value = (4.8, 0.9, 1.0)
        mp_n.inputs["Location"].default_value = (seed_off, seed_off * 0.4, 0.0)
        nt.links.new(tc.outputs["UV"], mp_n.inputs["Vector"])
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = 2.4
        ns.inputs["Detail"].default_value = 4.0
        nt.links.new(mp_n.outputs["Vector"], ns.inputs["Vector"])
        rm_n = nt.nodes.new("ShaderNodeMapRange"); rm_n.clamp = True
        rm_n.inputs["From Min"].default_value = 0.25
        rm_n.inputs["From Max"].default_value = 0.78
        rm_n.inputs["To Min"].default_value = 0.35
        rm_n.inputs["To Max"].default_value = 1.0
        nt.links.new(ns.outputs["Fac"], rm_n.inputs["Value"])
        m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"
        nt.links.new(pw_u.outputs["Value"], m1.inputs[0]); nt.links.new(pw_vt.outputs["Value"], m1.inputs[1])
        m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"
        nt.links.new(m1.outputs["Value"], m2.inputs[0]); nt.links.new(rm_tp.outputs["Result"], m2.inputs[1])
        m3 = nt.nodes.new("ShaderNodeMath"); m3.operation = "MULTIPLY"
        nt.links.new(m2.outputs["Value"], m3.inputs[0]); nt.links.new(rm_n.outputs["Result"], m3.inputs[1])
        m4 = nt.nodes.new("ShaderNodeMath"); m4.operation = "MULTIPLY"; m4.inputs[1].default_value = 0.19
        nt.links.new(m3.outputs["Value"], m4.inputs[0])
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(m4.outputs["Value"], mix.inputs["Fac"])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        return mm

    mats["godray_0"] = make_godray_mat("Mat_GodRay_0", 0.58, 0.0)
    mats["godray_1"] = make_godray_mat("Mat_GodRay_1", 0.48, 3.7)
    mats["godray_2"] = make_godray_mat("Mat_GodRay_2", 0.38, 7.1)

    # 24. Ultra-Soft Foreground Bokeh Plankton/Dust Motes (Facing^2.8 delicate dust — NO polka dots!)
    m = bpy.data.materials.new("Mat_Bokeh_Mote")
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.20, 0.62, 0.78, 1.0)
    em.inputs["Strength"].default_value = 0.34
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.45
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 2.8
    nt.links.new(inv.outputs["Value"], pw.inputs[0])
    sc = nt.nodes.new("ShaderNodeMath"); sc.operation = "MULTIPLY"; sc.inputs[1].default_value = 0.036
    nt.links.new(pw.outputs["Value"], sc.inputs[0])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(sc.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1]); nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    mats["bokeh_mote"] = m

    # 25. Recessed Bow Viewport Internal Cockpit Instrument Glow
    m = bpy.data.materials.new("Mat_Cockpit_Glow")
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 1.65
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (-0.5, -0.5, 0.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
    nt.links.new(mp.outputs["Vector"], ln.inputs[0])
    rmp = nt.nodes.new("ShaderNodeValToRGB")
    rmp.color_ramp.elements[0].position = 0.05; rmp.color_ramp.elements[0].color = (0.18, 0.72, 0.96, 1.0)
    rmp.color_ramp.elements[1].position = 0.42; rmp.color_ramp.elements[1].color = (0.04, 0.16, 0.24, 1.0)
    el_a = rmp.color_ramp.elements.new(0.28); el_a.color = (0.88, 0.50, 0.18, 1.0)
    nt.links.new(ln.outputs["Value"], rmp.inputs["Fac"])
    nt.links.new(rmp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    mats["cockpit_glow"] = m

    # 26. Feather-Ended Flow Streamline Wisps (f=0135 hydro vectors!)
    m = bpy.data.materials.new("Mat_Flow_Wisp")
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.24, 0.80, 1.0, 1.0)
    em.inputs["Strength"].default_value = 1.45
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    mu_u = nt.nodes.new("ShaderNodeMath"); mu_u.operation = "MULTIPLY"; mu_u.inputs[1].default_value = math.pi
    nt.links.new(sep.outputs["X"], mu_u.inputs[0])
    sn_u = nt.nodes.new("ShaderNodeMath"); sn_u.operation = "SINE"
    nt.links.new(mu_u.outputs["Value"], sn_u.inputs[0])
    pw_u = nt.nodes.new("ShaderNodeMath"); pw_u.operation = "POWER"; pw_u.inputs[1].default_value = 1.7
    nt.links.new(sn_u.outputs["Value"], pw_u.inputs[0])
    mu_v = nt.nodes.new("ShaderNodeMath"); mu_v.operation = "MULTIPLY"; mu_v.inputs[1].default_value = math.pi
    nt.links.new(sep.outputs["Y"], mu_v.inputs[0])
    sn_v = nt.nodes.new("ShaderNodeMath"); sn_v.operation = "SINE"
    nt.links.new(mu_v.outputs["Value"], sn_v.inputs[0])
    m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"
    nt.links.new(pw_u.outputs["Value"], m1.inputs[0]); nt.links.new(sn_v.outputs["Value"], m1.inputs[1])
    m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; m2.inputs[1].default_value = 0.28
    nt.links.new(m1.outputs["Value"], m2.inputs[0])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(m2.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1]); nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    mats["flow_wisp"] = m

    # 27. Feathered Noise-Broken Concentric Pressure-Ripple Shockwave Wisps (f=0624 — NO torus!)
    def make_shock_ripple_mat(name, ring_r=0.31, ring_w=0.055, max_alpha=0.14, seed_off=0.0):
        mm = bpy.data.materials.new(name)
        mm.use_nodes = True
        nt = mm.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (0.30, 0.78, 0.96, 1.0)
        em.inputs["Strength"].default_value = 0.85
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (-0.5, -0.5, 0.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
        nt.links.new(mp.outputs["Vector"], ln.inputs[0])
        sub = nt.nodes.new("ShaderNodeMath"); sub.operation = "SUBTRACT"; sub.inputs[1].default_value = ring_r
        nt.links.new(ln.outputs["Value"], sub.inputs[0])
        ab = nt.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"
        nt.links.new(sub.outputs["Value"], ab.inputs[0])
        rm = nt.nodes.new("ShaderNodeMapRange"); rm.clamp = True
        rm.inputs["From Min"].default_value = 0.0; rm.inputs["From Max"].default_value = ring_w
        rm.inputs["To Min"].default_value = 1.0; rm.inputs["To Max"].default_value = 0.0
        nt.links.new(ab.outputs["Value"], rm.inputs["Value"])
        pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 2.6
        nt.links.new(rm.outputs["Result"], pw.inputs[0])
        mp_n = nt.nodes.new("ShaderNodeMapping"); mp_n.inputs["Location"].default_value = (seed_off, seed_off * 0.7, 0.0)
        nt.links.new(tc.outputs["UV"], mp_n.inputs["Vector"])
        ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 6.5; ns.inputs["Detail"].default_value = 5.0
        nt.links.new(mp_n.outputs["Vector"], ns.inputs["Vector"])
        rm_n = nt.nodes.new("ShaderNodeMapRange"); rm_n.clamp = True
        rm_n.inputs["From Min"].default_value = 0.30; rm_n.inputs["From Max"].default_value = 0.74
        rm_n.inputs["To Min"].default_value = 0.12; rm_n.inputs["To Max"].default_value = 1.0
        nt.links.new(ns.outputs["Fac"], rm_n.inputs["Value"])
        m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"
        nt.links.new(pw.outputs["Value"], m1.inputs[0]); nt.links.new(rm_n.outputs["Result"], m1.inputs[1])
        m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; m2.inputs[1].default_value = max_alpha
        nt.links.new(m1.outputs["Value"], m2.inputs[0])
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(m2.outputs["Value"], mix.inputs["Fac"])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1]); nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        return mm

    mats["shock_ripple_0"] = make_shock_ripple_mat("Mat_Shock_Ripple_0", 0.30, 0.055, 0.15, 0.0)
    mats["shock_ripple_1"] = make_shock_ripple_mat("Mat_Shock_Ripple_1", 0.41, 0.048, 0.10, 4.3)

    # 28. Tiny Localized Cyan-White Adiabatic Pinch Flash Core (f=0570 — NO whole-frame blowout!)
    m = bpy.data.materials.new("Mat_Flash_Core_Orb")
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.80, 0.95, 1.0, 1.0)
    em.inputs["Strength"].default_value = 30.0
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.50
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 3.8
    nt.links.new(inv.outputs["Value"], pw.inputs[0])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(pw.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1]); nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    mats["flash_core_orb"] = m

    return mats


# ---------------------------------------------------------------------------
# HIGH-SEG PARAMETRIC GEOMETRY (fixed UV mapping!)
# ---------------------------------------------------------------------------
def make_hull_shell(name, r, x_min, x_max, t_min, t_max, seg_x, seg_t, mat, col, inward=False):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    cols = seg_t + 1
    verts = []
    base_xt = []
    vert_xt = {}
    for ix in range(seg_x + 1):
        x = lerp(x_min, x_max, ix / seg_x)
        for it in range(cols):
            th = lerp(t_min, t_max, it / seg_t)
            v = bm.verts.new((x, -math.cos(th) * r, math.sin(th) * r))
            verts.append(v)
            base_xt.append((x, th))
            vert_xt[v] = (x, th)
    bm.verts.index_update()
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
                x0, th0 = vert_xt[loop.vert]
                loop[uv_layer].uv = ((x0 + HULL_HALF) / HULL_L, th0 / (2.0 * math.pi))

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
    bm = bmesh.new()
    rings = []
    for px, pr in profile_xr:
        rings.append([bm.verts.new((px, math.cos((s / segs) * 2 * math.pi) * pr, math.sin((s / segs) * 2 * math.pi) * pr)) for s in range(segs)])
    n_p = len(rings)
    for i in range(n_p if close_loop else n_p - 1):
        r0, r1 = rings[i], rings[(i + 1) % n_p]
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
    return link_obj(obj, col)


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
        (rx - 0.048, 0.904), (rx + 0.048, 0.904), (rx + 0.048, 0.874),
        (rx + 0.016, 0.874), (rx + 0.016, 0.798), (rx + 0.038, 0.798),
        (rx + 0.038, 0.770), (rx - 0.038, 0.770), (rx - 0.038, 0.798),
        (rx - 0.016, 0.798), (rx - 0.016, 0.874), (rx - 0.048, 0.874),
    ]
    obj = make_lathe_x(name, prof, 96, mat, col, close_loop=True)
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
    bm = bmesh.new()
    segs, tube = 160, 12
    rings = []
    for i in range(segs):
        a = (i / segs) * 2.0 * math.pi
        rip = 1.0 + 0.14 * math.sin(i * 2.3) + 0.08 * math.cos(i * 5.1)
        tr = 0.012 * rip
        rings.append([bm.verts.new((x_pos + math.cos((j / tube) * 2 * math.pi) * tr * 1.15, math.cos(a) * (radius + math.sin((j / tube) * 2 * math.pi) * tr), math.sin(a) * (radius + math.sin((j / tube) * 2 * math.pi) * tr))) for j in range(tube)])
    for i in range(segs):
        r0, r1 = rings[i], rings[(i + 1) % segs]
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
    segs = 28
    outer = [(-0.15, 0.0), (0.15, 0.0)] + [(math.cos((i / segs) * math.pi) * 0.135, 0.22 + math.sin((i / segs) * math.pi) * 0.135) for i in range(segs + 1)]
    inner = [(math.cos((i / segs) * 2 * math.pi) * 0.056, 0.22 + math.sin((i / segs) * 2 * math.pi) * 0.056) for i in range(segs)]
    curve = bpy.data.curves.new(name + "_c", "CURVE")
    curve.dimensions = "2D"
    curve.fill_mode = "BOTH"
    curve.extrude = 0.028
    curve.bevel_depth = 0.009
    curve.bevel_resolution = 3
    for pts in (outer, inner):
        sp = curve.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for i, (px, py) in enumerate(pts):
            sp.points[i].co = (px, py, 0.0, 1.0)
        sp.use_cyclic_u = True
    obj = bpy.data.objects.new(name, curve)
    obj.location = (x_pos, 0.0, 1.01)
    obj.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
    obj.data.materials.append(mat)
    return link_obj(obj, col)


def make_physical_fissure(name, pts_xtr, width, depth, mat_void, mat_ember, col):
    """Carved recessed jagged composite fissure (dark void channel + beveled lips + deep internal ember!)."""
    bm = bmesh.new()
    rows = []
    n = len(pts_xtr)
    for i, (x, th, r) in enumerate(pts_xtr):
        u = i / max(1, n - 1)
        w = width * (0.20 + 0.80 * math.sin(u * math.pi))
        d = depth * (0.25 + 0.75 * math.sin(u * math.pi))
        rad = Vector((0.0, -math.cos(th), math.sin(th)))
        c_top = Vector((x, rad.y * (r + 0.003), rad.z * (r + 0.003)))
        c_bot = Vector((x, rad.y * (r - d), rad.z * (r - d)))
        v0 = bm.verts.new(c_top + Vector((-w * 1.15, 0.0, 0.0)))
        v1 = bm.verts.new(c_top + Vector((-w * 0.52, 0.0, 0.0)))
        v2 = bm.verts.new(c_bot + Vector((-w * 0.16, 0.0, 0.0)))
        v3 = bm.verts.new(c_bot + Vector((w * 0.16, 0.0, 0.0)))
        v4 = bm.verts.new(c_top + Vector((w * 0.52, 0.0, 0.0)))
        v5 = bm.verts.new(c_top + Vector((w * 1.15, 0.0, 0.0)))
        rows.append((v0, v1, v2, v3, v4, v5))
    for i in range(n - 1):
        a, b = rows[i], rows[i + 1]
        for k in range(5):
            f = bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
            f.material_index = 1 if k == 2 else 0  # deep recessed inner slot glows faintly!
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh, False)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_void)
    obj.data.materials.append(mat_ember)
    return link_obj(obj, col)


def make_carbon_laminate_plate(name, seed, arc_len, width, thick, mat_cf, mat_edge, col):
    """Sleek thin curved matte carbon-fiber laminate plate/strip (NO crumpled foil rocks!)."""
    rng = random.Random(seed * 997)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    su, sv = 4, 6
    r_mid = 0.96
    top_v, bot_v = [], []
    # Long narrow aerodynamic strip vs curved laminate plate
    twist = rng.uniform(-0.18, 0.18)
    for side in (0, 1):
        rad = r_mid + (thick * 0.5 if side == 0 else -thick * 0.5)
        grid = []
        for iu in range(su + 1):
            u = iu / su - 0.5
            row = []
            for iv in range(sv + 1):
                v = iv / sv - 0.5
                # Jagged torn edges ONLY at the 2 short ends!
                jt = rng.uniform(-0.18, 0.18) * arc_len if iu in (0, su) else 0.0
                jx = rng.uniform(-0.16, 0.16) * width if iv in (0, sv) else 0.0
                x = u * width + jx
                th = v * arc_len + jt + u * twist
                # Subtle natural cylindrical bend (zero origami crumple!)
                bend = (u * u) * rng.uniform(-0.04, 0.08)
                co = (x, math.cos(th) * rad - r_mid + bend, math.sin(th) * rad)
                row.append(bm.verts.new(co))
            grid.append(row)
        if side == 0:
            top_v = grid
        else:
            bot_v = grid

    uv_map_top = {}
    uv_map_bot = {}
    for iu in range(su + 1):
        for iv in range(sv + 1):
            uv_map_top[top_v[iu][iv]] = (iu / su * 0.11, iv / sv * 0.11)
            uv_map_bot[bot_v[iu][iv]] = (iu / su * 0.11, iv / sv * 0.11)
    for iu in range(su):
        for iv in range(sv):
            f0 = bm.faces.new((top_v[iu][iv], top_v[iu + 1][iv], top_v[iu + 1][iv + 1], top_v[iu][iv + 1]))
            f0.material_index = 0
            for lp in f0.loops:
                lp[uv_layer].uv = uv_map_top[lp.vert]
            f1 = bm.faces.new((bot_v[iu][iv], bot_v[iu][iv + 1], bot_v[iu + 1][iv + 1], bot_v[iu + 1][iv]))
            f1.material_index = 0  # black matte woven carbon on BOTH sides!
            for lp in f1.loops:
                lp[uv_layer].uv = uv_map_bot[lp.vert]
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
    set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_cf)
    obj.data.materials.append(mat_edge)
    return link_obj(obj, col)


def make_chevron_vector(name, mat, col):
    """Sleek thin tapered translucent hydro-pressure chevron stack (replaces cartoon sticks!)."""
    bm = bmesh.new()
    for k in range(3):
        z0 = k * 0.165
        w = 0.088 - k * 0.012
        h = 0.095
        th = 0.008
        # Clean slender V-chevron blade pointing straight toward -Z (inward toward hull!)
        pts = [
            (-w, 0, z0 + h), (0, 0, z0), (w, 0, z0 + h),
            (w * 0.72, 0, z0 + h), (0, 0, z0 + h * 0.34), (-w * 0.72, 0, z0 + h),
        ]
        vs_f = [bm.verts.new((px, -th * 0.5, pz)) for px, _, pz in pts]
        vs_b = [bm.verts.new((px, th * 0.5, pz)) for px, _, pz in pts]
        bm.faces.new(vs_f)
        bm.faces.new(list(reversed(vs_b)))
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            bm.faces.new((vs_f[i], vs_f[j], vs_b[j], vs_b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh, False)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    return link_obj(obj, col)


def make_label_arc(name, tex_mat, width, height, radius, col, flat=False):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs = 20 if not flat else 1
    span = width / radius if not flat else 0.0
    pairs = []
    for i in range(segs + 1):
        u = i / segs
        x = (u - 0.5) * width if flat else math.sin((u - 0.5) * span) * radius
        y = 0.0 if flat else -(math.cos((u - 0.5) * span) * radius - radius)
        pairs.append((bm.verts.new((x, y, -height * 0.5)), bm.verts.new((x, y, height * 0.5)), u))
    for i in range(segs):
        b0, t0, u0 = pairs[i]
        b1, t1, u1 = pairs[i + 1]
        f = bm.faces.new((b0, b1, t1, t0))
        for lp, uv in zip(f.loops, ((u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0))):
            lp[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(tex_mat)
    return link_obj(obj, col)


def set_fx_only_vis(obj):
    """Camera-only FX plane/mote: zero shadow, diffuse, glossy, transmission, or volume bounce cost!"""
    obj.visible_shadow = False
    obj.visible_diffuse = False
    obj.visible_glossy = False
    obj.visible_transmission = False
    obj.visible_volume_scatter = False


def make_uv_plane(name, width, height, mat, col):
    """Vertical X-Z plane facing -Y with exact [0..1] UVs (used for god-ray shafts & shockwave ripples)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    v0 = bm.verts.new((-width * 0.5, 0.0, -height * 0.5))
    v1 = bm.verts.new((width * 0.5, 0.0, -height * 0.5))
    v2 = bm.verts.new((width * 0.5, 0.0, height * 0.5))
    v3 = bm.verts.new((-width * 0.5, 0.0, height * 0.5))
    f = bm.faces.new((v0, v1, v2, v3))
    for lp, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        lp[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh); bm.free()
    set_smooth(mesh, False)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    set_fx_only_vis(obj)
    return link_obj(obj, col)


def make_streamline_wisp(name, pts, width, mat, col):
    """Thin curved ribbon mesh with exact length/width [0..1] UVs so ends feather invisibly!"""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    pairs = []
    n = len(pts)
    for i, p in enumerate(pts):
        u = i / max(1, n - 1)
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(n - 1, i + 1)]
        tang = (Vector(p_next) - Vector(p_prev)).normalized()
        side = tang.cross(Vector((0.0, -1.0, 0.0)))
        if side.length < 1e-4:
            side = Vector((1.0, 0.0, 0.0))
        side.normalize()
        v_a = bm.verts.new(Vector(p) - side * (width * 0.5))
        v_b = bm.verts.new(Vector(p) + side * (width * 0.5))
        pairs.append((v_a, v_b, u))
    for i in range(n - 1):
        a0, a1, u0 = pairs[i]
        b0, b1, u1 = pairs[i + 1]
        f = bm.faces.new((a0, b0, b1, a1))
        for lp, uv in zip(f.loops, ((u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0))):
            lp[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh); bm.free()
    set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    set_fx_only_vis(obj)
    return link_obj(obj, col)


# ---------------------------------------------------------------------------
# REAL OPENVDB HELPERS (EmberGen CC0 GroundExplosionVDB — auto-calibrated!)
# ---------------------------------------------------------------------------
def parse_vdb_info(info_path):
    """Parse OpenVDB 8.x multi-line `vdb_print -l` blocks + `-m` fallback into grid stats."""
    stats = {}
    if not info_path or not os.path.exists(info_path):
        return stats
    txt = open(info_path, encoding="utf-8", errors="replace").read()
    cur = None
    for line in txt.splitlines():
        s = line.strip()
        if s.startswith("--- vdb_print -m"):
            cur = None
            continue
        m_hdr = re.match(r'^Name:\s*([A-Za-z_][A-Za-z0-9_.\-]*)$', s)
        if m_hdr:
            cur = m_hdr.group(1)
            stats.setdefault(cur, {"type": None, "min": None, "max": None, "avg": None})
            continue
        m_name = re.match(r'^([A-Za-z_][A-Za-z0-9_.\-]*)\s+(float|double|vec3[sfd]|int\d*|bool|half)\b', s)
        if m_name:
            cur = m_name.group(1)
            stats.setdefault(cur, {"type": m_name.group(2), "min": None, "max": None, "avg": None})
        if cur:
            m_t = re.match(r'^Type:\s*Tree_([A-Za-z0-9]+)_', s)
            if m_t and not stats[cur]["type"]:
                stats[cur]["type"] = m_t.group(1)
            m_min = re.match(r'^Min value:\s*([\-0-9.eE+]+)', s)
            if m_min:
                stats[cur]["min"] = float(m_min.group(1))
            m_max = re.match(r'^Max value:\s*([\-0-9.eE+]+)', s)
            if m_max:
                stats[cur]["max"] = float(m_max.group(1))
            m_avg = re.match(r'^(?:Average|Mean)(?: value)?:\s*([\-0-9.eE+]+)', s, re.I)
            if m_avg:
                stats[cur]["avg"] = float(m_avg.group(1))
            m_mm = re.search(r'min\s*[:=]\s*([\-0-9.eE+]+).*?max\s*[:=]\s*([\-0-9.eE+]+)', s, re.I)
            if m_mm:
                stats[cur]["min"] = float(m_mm.group(1))
                stats[cur]["max"] = float(m_mm.group(2))
    return stats


def make_fg_splinter(name, seed, length, width, thick, mat_cf, mat_edge, col):
    """Sharp torn curved carbon-fiber splinter for foreground silhouetted motion blur."""
    rng = random.Random(seed)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    su, sv = 3, 5
    top_v, bot_v = [], []
    twist = rng.uniform(-0.35, 0.35)
    arch = rng.uniform(0.02, 0.08)
    for side in (0, 1):
        dz = thick * 0.5 if side == 0 else -thick * 0.5
        grid = []
        for iu in range(su + 1):
            u = iu / su - 0.5
            row = []
            for iv in range(sv + 1):
                v = iv / sv - 0.5
                taper = 1.0 - 0.55 * abs(v * 2.0) ** 1.4
                jx = rng.uniform(-0.22, 0.22) * width if iv in (0, sv) or iu in (0, su) else 0.0
                jy = rng.uniform(-0.14, 0.14) * length if iv in (0, sv) else 0.0
                x = u * width * taper + jx
                y = v * length + jy
                z = dz + (u * u) * arch + u * v * twist * width
                row.append(bm.verts.new((x, y, z)))
            grid.append(row)
        (top_v if side == 0 else bot_v).extend(grid)
    uv_s_top = {}
    uv_s_bot = {}
    for iu in range(su + 1):
        for iv in range(sv + 1):
            uv_s_top[top_v[iu][iv]] = (iu / su * 0.10, iv / sv * 0.10)
            uv_s_bot[bot_v[iu][iv]] = (iu / su * 0.10, iv / sv * 0.10)
    for iu in range(su):
        for iv in range(sv):
            f0 = bm.faces.new((top_v[iu][iv], top_v[iu + 1][iv], top_v[iu + 1][iv + 1], top_v[iu][iv + 1]))
            f0.material_index = 0
            for lp in f0.loops:
                lp[uv_layer].uv = uv_s_top[lp.vert]
            f1 = bm.faces.new((bot_v[iu][iv], bot_v[iu][iv + 1], bot_v[iu + 1][iv + 1], bot_v[iu + 1][iv]))
            f1.material_index = 0
            for lp in f1.loops:
                lp[uv_layer].uv = uv_s_bot[lp.vert]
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
    set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_cf)
    obj.data.materials.append(mat_edge)
    return link_obj(obj, col)


def add_vdb_material(name, mode, density_grid, flame_grid, d_ref, f_ref, z_bounds=None, d_scale=1.0):
    """Build auto-calibrated Principled Volume w/ organic bottom-Z ground-plane fade (zero flat seam!)."""
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])
    pv.inputs["Blackbody Intensity"].default_value = 0.0

    # Per-material animated envelope multipliers (1.0 == exact Run #6 hero look; 0.0 == completely hidden/cooled!)
    v_dens = nt.nodes.new("ShaderNodeValue")
    v_dens.name = "Anim_Density_Mult"
    v_dens.outputs[0].default_value = 1.0
    v_em = nt.nodes.new("ShaderNodeValue")
    v_em.name = "Anim_Emission_Mult"
    v_em.outputs[0].default_value = 1.0

    # Organic bottom-Z fade removes the clipped ground-plane cut line across ALL EmberGen VDBs!
    tc = nt.nodes.new("ShaderNodeTexCoord")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    z_fade_out = None
    if z_bounds is not None:
        zmin, zmax = float(z_bounds[0]), float(z_bounds[1])
        zext = max(1.0, zmax - zmin)
        sep_z = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep_z.inputs["Vector"])
        # Perturb Z height organically with 3D noise so fade boundary is never ruler-straight!
        ns_z = nt.nodes.new("ShaderNodeTexNoise")
        ns_z.inputs["Scale"].default_value = 0.045
        ns_z.inputs["Detail"].default_value = 5.0
        ns_z.inputs["Roughness"].default_value = 0.65
        nt.links.new(tc.outputs["Object"], ns_z.inputs["Vector"])
        ns_off = nt.nodes.new("ShaderNodeMapRange")
        ns_off.inputs["From Min"].default_value = 0.0
        ns_off.inputs["From Max"].default_value = 1.0
        ns_off.inputs["To Min"].default_value = -0.07 * zext
        ns_off.inputs["To Max"].default_value = 0.07 * zext
        nt.links.new(ns_z.outputs["Fac"], ns_off.inputs["Value"])
        z_pert = nt.nodes.new("ShaderNodeMath"); z_pert.operation = "ADD"
        nt.links.new(sep_z.outputs["Z"], z_pert.inputs[0]); nt.links.new(ns_off.outputs["Result"], z_pert.inputs[1])
        mr_zf = nt.nodes.new("ShaderNodeMapRange")
        mr_zf.clamp = True
        mr_zf.inputs["From Min"].default_value = zmin + 0.04 * zext
        mr_zf.inputs["From Max"].default_value = zmin + 0.25 * zext
        mr_zf.inputs["To Min"].default_value = 0.0
        mr_zf.inputs["To Max"].default_value = 1.0
        nt.links.new(z_pert.outputs["Value"], mr_zf.inputs["Value"])
        pw_zf = nt.nodes.new("ShaderNodeMath"); pw_zf.operation = "POWER"; pw_zf.inputs[1].default_value = 1.85
        nt.links.new(mr_zf.outputs["Result"], pw_zf.inputs[0])
        z_fade_out = pw_zf.outputs["Value"]

    ad = nt.nodes.new("ShaderNodeAttribute")
    ad.attribute_name = density_grid
    mr_d = nt.nodes.new("ShaderNodeMapRange")
    mr_d.clamp = True
    mr_d.inputs["From Min"].default_value = max(0.005, d_ref * 0.025)
    mr_d.inputs["From Max"].default_value = max(0.25, d_ref)
    nt.links.new(ad.outputs["Fac"], mr_d.inputs["Value"])

    if z_fade_out is not None:
        df_m = nt.nodes.new("ShaderNodeMath"); df_m.operation = "MULTIPLY"
        nt.links.new(mr_d.outputs["Result"], df_m.inputs[0]); nt.links.new(z_fade_out, df_m.inputs[1])
        norm_d = df_m.outputs["Value"]
    else:
        norm_d = mr_d.outputs["Result"]

    if mode == "spray":
        # f=0456: Sharper sculptural deep slate-cyan crevices (break up flat bright white crown!)
        pv.inputs["Color"].default_value = (0.17, 0.44, 0.62, 1.0)
        pv.inputs["Absorption Color"].default_value = (0.015, 0.055, 0.11, 1.0)
        pv.inputs["Anisotropy"].default_value = 0.50
        pw_d = nt.nodes.new("ShaderNodeMath"); pw_d.operation = "POWER"; pw_d.inputs[1].default_value = 1.55
        nt.links.new(norm_d, pw_d.inputs[0])
        mul_d = nt.nodes.new("ShaderNodeMath"); mul_d.operation = "MULTIPLY"; mul_d.inputs[1].default_value = 3.45 * d_scale
        nt.links.new(pw_d.outputs["Value"], mul_d.inputs[0])
        nt.links.new(mul_d.outputs["Value"], pv.inputs["Density"])
        # Restrained top-down directional water-scatter sheen (deep slate shadow crevices!)
        sep_wp = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Position"], sep_wp.inputs["Vector"])
        top_rm = nt.nodes.new("ShaderNodeMapRange"); top_rm.clamp = True
        top_rm.inputs["From Min"].default_value = -1.8
        top_rm.inputs["From Max"].default_value = 2.8
        top_rm.inputs["To Min"].default_value = 0.008
        top_rm.inputs["To Max"].default_value = 0.085
        nt.links.new(sep_wp.outputs["Z"], top_rm.inputs["Value"])
        pv.inputs["Emission Color"].default_value = (0.24, 0.64, 0.84, 1.0)
        em_m = nt.nodes.new("ShaderNodeMath"); em_m.operation = "MULTIPLY"
        nt.links.new(pw_d.outputs["Value"], em_m.inputs[0]); nt.links.new(top_rm.outputs["Result"], em_m.inputs[1])
        nt.links.new(em_m.outputs["Value"], pv.inputs["Emission Strength"])

    elif mode in ("flash", "flash_lower"):
        # f=0570: Cooler dark slate-blue smoke + richer fiery amber-orange midtones (NO olive/peach wash!)
        pv.inputs["Color"].default_value = (0.045, 0.085, 0.135, 1.0)
        pv.inputs["Absorption Color"].default_value = (0.024, 0.048, 0.088, 1.0)
        pv.inputs["Anisotropy"].default_value = 0.38
        pw_d = nt.nodes.new("ShaderNodeMath"); pw_d.operation = "POWER"; pw_d.inputs[1].default_value = 1.28
        nt.links.new(norm_d, pw_d.inputs[0])
        mul_d = nt.nodes.new("ShaderNodeMath"); mul_d.operation = "MULTIPLY"; mul_d.inputs[1].default_value = 3.15 * d_scale
        nt.links.new(pw_d.outputs["Value"], mul_d.inputs[0])
        nt.links.new(mul_d.outputs["Value"], pv.inputs["Density"])
        if mode == "flash" and flame_grid:
            af = nt.nodes.new("ShaderNodeAttribute")
            af.attribute_name = flame_grid
            mr_f = nt.nodes.new("ShaderNodeMapRange")
            mr_f.clamp = True
            mr_f.inputs["From Min"].default_value = max(0.04, f_ref * 0.08)
            mr_f.inputs["From Max"].default_value = max(0.25, f_ref)
            nt.links.new(af.outputs["Fac"], mr_f.inputs["Value"])
            if z_fade_out is not None:
                ff_m = nt.nodes.new("ShaderNodeMath"); ff_m.operation = "MULTIPLY"
                nt.links.new(mr_f.outputs["Result"], ff_m.inputs[0]); nt.links.new(z_fade_out, ff_m.inputs[1])
                norm_f = ff_m.outputs["Value"]
            else:
                norm_f = mr_f.outputs["Result"]
            pw_f = nt.nodes.new("ShaderNodeMath"); pw_f.operation = "POWER"; pw_f.inputs[1].default_value = 1.65
            nt.links.new(norm_f, pw_f.inputs[0])
            mul_f = nt.nodes.new("ShaderNodeMath"); mul_f.operation = "MULTIPLY"; mul_f.inputs[1].default_value = 28.0
            nt.links.new(pw_f.outputs["Value"], mul_f.inputs[0])
            nt.links.new(mul_f.outputs["Value"], pv.inputs["Emission Strength"])
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            els = ramp.color_ramp.elements
            els[0].position = 0.00; els[0].color = (0.0, 0.0, 0.0, 1.0)
            els[1].position = 0.12; els[1].color = (0.46, 0.04, 0.005, 1.0)
            els.new(0.36).color = (1.0, 0.21, 0.015, 1.0)
            els.new(0.64).color = (1.0, 0.56, 0.10, 1.0)
            els.new(0.86).color = (1.0, 0.90, 0.72, 1.0)
            els.new(0.98).color = (0.84, 0.96, 1.0, 1.0)
            nt.links.new(norm_f, ramp.inputs["Fac"])
            nt.links.new(ramp.outputs["Color"], pv.inputs["Emission Color"])
        elif mode == "flash_lower":
            # R6 FIX: Kill R5 peach wash! Tight 1.35m breach prox * density^2.2 * 3D turbulence, em_l=1.3!
            sub_c = nt.nodes.new("ShaderNodeVectorMath"); sub_c.operation = "SUBTRACT"
            sub_c.inputs[1].default_value = (0.0, 0.0, -0.05)
            nt.links.new(geo.outputs["Position"], sub_c.inputs[0])
            dist_c = nt.nodes.new("ShaderNodeVectorMath"); dist_c.operation = "LENGTH"
            nt.links.new(sub_c.outputs["Vector"], dist_c.inputs[0])
            prox = nt.nodes.new("ShaderNodeMapRange"); prox.clamp = True
            prox.inputs["From Min"].default_value = 0.25
            prox.inputs["From Max"].default_value = 1.35
            prox.inputs["To Min"].default_value = 1.0
            prox.inputs["To Max"].default_value = 0.0
            nt.links.new(dist_c.outputs["Value"], prox.inputs["Value"])
            pw_p = nt.nodes.new("ShaderNodeMath"); pw_p.operation = "POWER"; pw_p.inputs[1].default_value = 2.0
            nt.links.new(prox.outputs["Result"], pw_p.inputs[0])
            pw_d2 = nt.nodes.new("ShaderNodeMath"); pw_d2.operation = "POWER"; pw_d2.inputs[1].default_value = 2.2
            nt.links.new(pw_d.outputs["Value"], pw_d2.inputs[0])
            ns_t = nt.nodes.new("ShaderNodeTexNoise")
            ns_t.inputs["Scale"].default_value = 2.2
            ns_t.inputs["Detail"].default_value = 7.0
            ns_t.inputs["Roughness"].default_value = 0.68
            nt.links.new(geo.outputs["Position"], ns_t.inputs["Vector"])
            rm_t = nt.nodes.new("ShaderNodeMapRange"); rm_t.clamp = True
            rm_t.inputs["From Min"].default_value = 0.30
            rm_t.inputs["From Max"].default_value = 0.76
            rm_t.inputs["To Min"].default_value = 0.0
            rm_t.inputs["To Max"].default_value = 1.45
            nt.links.new(ns_t.outputs["Fac"], rm_t.inputs["Value"])
            sc_l = nt.nodes.new("ShaderNodeMath"); sc_l.operation = "MULTIPLY"
            nt.links.new(pw_p.outputs["Value"], sc_l.inputs[0]); nt.links.new(pw_d2.outputs["Value"], sc_l.inputs[1])
            sc_lt = nt.nodes.new("ShaderNodeMath"); sc_lt.operation = "MULTIPLY"
            nt.links.new(sc_l.outputs["Value"], sc_lt.inputs[0]); nt.links.new(rm_t.outputs["Result"], sc_lt.inputs[1])
            em_l = nt.nodes.new("ShaderNodeMath"); em_l.operation = "MULTIPLY"; em_l.inputs[1].default_value = 1.3
            nt.links.new(sc_lt.outputs["Value"], em_l.inputs[0])
            nt.links.new(em_l.outputs["Value"], pv.inputs["Emission Strength"])
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            els = ramp.color_ramp.elements
            els[0].position = 0.00; els[0].color = (0.04, 0.09, 0.16, 1.0)
            els[1].position = 0.36; els[1].color = (0.64, 0.11, 0.012, 1.0)
            els.new(0.74).color = (1.0, 0.38, 0.04, 1.0)
            els.new(0.96).color = (1.0, 0.74, 0.30, 1.0)
            nt.links.new(prox.outputs["Result"], ramp.inputs["Fac"])
            nt.links.new(ramp.outputs["Color"], pv.inputs["Emission Color"])

    else:
        # f=0624: Seamless wispy milky-cyan cavitation vapor + subtle cooling amber core echo (NO seam, NO eyeball!)
        pv.inputs["Color"].default_value = (0.28, 0.68, 0.85, 1.0)
        pv.inputs["Absorption Color"].default_value = (0.025, 0.11, 0.19, 1.0)
        pv.inputs["Anisotropy"].default_value = 0.44
        pw_d = nt.nodes.new("ShaderNodeMath"); pw_d.operation = "POWER"; pw_d.inputs[1].default_value = 1.38
        nt.links.new(norm_d, pw_d.inputs[0])
        mul_d = nt.nodes.new("ShaderNodeMath"); mul_d.operation = "MULTIPLY"; mul_d.inputs[1].default_value = 1.92 * d_scale
        nt.links.new(pw_d.outputs["Value"], mul_d.inputs[0])
        nt.links.new(mul_d.outputs["Value"], pv.inputs["Density"])
        # Faint warm ember core echo via radial proximity (vdb_late flames grid is empty!)
        dist_c = nt.nodes.new("ShaderNodeVectorMath"); dist_c.operation = "LENGTH"
        nt.links.new(geo.outputs["Position"], dist_c.inputs[0])
        prox = nt.nodes.new("ShaderNodeMapRange"); prox.clamp = True
        prox.inputs["From Min"].default_value = 0.0
        prox.inputs["From Max"].default_value = 1.45
        prox.inputs["To Min"].default_value = 1.0
        prox.inputs["To Max"].default_value = 0.0
        nt.links.new(dist_c.outputs["Value"], prox.inputs["Value"])
        pw_p = nt.nodes.new("ShaderNodeMath"); pw_p.operation = "POWER"; pw_p.inputs[1].default_value = 2.0
        nt.links.new(prox.outputs["Result"], pw_p.inputs[0])
        em_core = nt.nodes.new("ShaderNodeMath"); em_core.operation = "MULTIPLY"; em_core.inputs[1].default_value = 0.50
        nt.links.new(pw_p.outputs["Value"], em_core.inputs[0])
        em_mist = nt.nodes.new("ShaderNodeMath"); em_mist.operation = "MULTIPLY"; em_mist.inputs[1].default_value = 0.16 * d_scale
        nt.links.new(pw_d.outputs["Value"], em_mist.inputs[0])
        em_add = nt.nodes.new("ShaderNodeMath"); em_add.operation = "ADD"
        nt.links.new(em_core.outputs["Value"], em_add.inputs[0]); nt.links.new(em_mist.outputs["Value"], em_add.inputs[1])
        em_fin = nt.nodes.new("ShaderNodeMath"); em_fin.operation = "MULTIPLY"
        nt.links.new(em_add.outputs["Value"], em_fin.inputs[0]); nt.links.new(pw_d.outputs["Value"], em_fin.inputs[1])
        nt.links.new(em_fin.outputs["Value"], pv.inputs["Emission Strength"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        els = ramp.color_ramp.elements
        els[0].position = 0.00; els[0].color = (0.28, 0.72, 0.90, 1.0)
        els[1].position = 0.45; els[1].color = (0.56, 0.85, 0.96, 1.0)
        els.new(0.88).color = (1.0, 0.68, 0.38, 1.0)
        nt.links.new(prox.outputs["Result"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], pv.inputs["Emission Color"])

    # Wrap Principled Volume Density & Emission Strength with animated Value envelopes (1.0 = exact R6 look!)
    d_in = pv.inputs["Density"]
    if d_in.is_linked:
        d_src = d_in.links[0].from_socket
        nt.links.remove(d_in.links[0])
        dm_node = nt.nodes.new("ShaderNodeMath"); dm_node.operation = "MULTIPLY"
        nt.links.new(d_src, dm_node.inputs[0])
        nt.links.new(v_dens.outputs[0], dm_node.inputs[1])
        nt.links.new(dm_node.outputs["Value"], d_in)
    e_in = pv.inputs["Emission Strength"]
    if e_in.is_linked:
        e_src = e_in.links[0].from_socket
        nt.links.remove(e_in.links[0])
        em_d_node = nt.nodes.new("ShaderNodeMath"); em_d_node.operation = "MULTIPLY"
        nt.links.new(e_src, em_d_node.inputs[0])
        nt.links.new(v_dens.outputs[0], em_d_node.inputs[1])
        em_e_node = nt.nodes.new("ShaderNodeMath"); em_e_node.operation = "MULTIPLY"
        nt.links.new(em_d_node.outputs["Value"], em_e_node.inputs[0])
        nt.links.new(v_em.outputs[0], em_e_node.inputs[1])
        nt.links.new(em_e_node.outputs["Value"], e_in)
    return m


def animate_vdb_envelope(vo, mat, ctx, kf_list):
    """Animate smooth pivot-locked expansion, swirl/buoyancy drift & density/emission envelope.

    Each tuple: (frame, scale_fac, (drx_deg, dry_deg, drz_deg), (dx, dy, dz), dens_mult, em_mult).
    At hero frame (scale_fac=1.0, drot=(0,0,0), drift=(0,0,0), dm=1.0, em=1.0) matches R6 bit-for-bit.
    """
    base_sx, base_sy, base_sz = ctx["base_scale"]
    base_rx, base_ry, base_rz = ctx["base_rot"]
    base_local = ctx["base_local"]
    pivot_w = ctx["pivot_w"]
    nt = mat.node_tree
    v_dens = nt.nodes["Anim_Density_Mult"].outputs[0]
    v_em = nt.nodes["Anim_Emission_Mult"].outputs[0]
    for fi, s_fac, d_rot_deg, drift, dm, em in kf_list:
        vo.scale = (base_sx * s_fac, base_sy * s_fac, base_sz * s_fac)
        vo.rotation_euler = (
            base_rx + math.radians(d_rot_deg[0]),
            base_ry + math.radians(d_rot_deg[1]),
            base_rz + math.radians(d_rot_deg[2]),
        )
        bpy.context.view_layer.update()
        off_w = vo.matrix_world.to_3x3() @ base_local
        vo.location = pivot_w + Vector(drift) - off_w
        vo.keyframe_insert("location", frame=fi)
        vo.keyframe_insert("rotation_euler", frame=fi)
        vo.keyframe_insert("scale", frame=fi)
        v_dens.default_value = float(dm)
        v_dens.keyframe_insert("default_value", frame=fi)
        v_em.default_value = float(em)
        v_em.keyframe_insert("default_value", frame=fi)
    set_interp(vo, "location", "LINEAR")
    set_interp(vo, "rotation_euler", "LINEAR")
    set_interp(vo, "scale", "LINEAR")
    set_interp(nt, "default_value", "LINEAR")


def load_vdb_object(name, vdb_path, mat_mode, dg, fg, d_ref, f_ref, col, target_w, rot_deg, stretch_x=1.0, z_anchor=0.0, loc_off=(0.0, 0.0, 0.0), scale_z_fac=1.0, base_tuck=0.14, d_scale=1.0):
    """Import external OpenVDB (never packed!), build per-object ground-faded material, normalize & overlap."""
    bpy.ops.object.volume_import(filepath=vdb_path, align="WORLD", location=(0.0, 0.0, 0.0))
    vo = bpy.context.active_object
    vo.name = name
    vo.data.filepath = vdb_path
    vo.data.grids.load()
    link_obj(vo, col)
    bpy.context.view_layer.update()

    bb = [Vector(c) for c in vo.bound_box]
    xs, ys, zs = [p.x for p in bb], [p.y for p in bb], [p.z for p in bb]
    bmin = Vector((min(xs), min(ys), min(zs)))
    bmax = Vector((max(xs), max(ys), max(zs)))
    ext = bmax - bmin
    ctr = (bmin + bmax) * 0.5
    horiz_ext = max(ext.x, ext.y, 1e-3)
    sc = target_w / horiz_ext
    is_y_up = (ext.y > ext.z * 1.25 and ext.y > ext.x * 1.15)
    rx, ry, rz = [math.radians(a) for a in rot_deg]
    if is_y_up:
        rx += math.pi * 0.5
        base_local = Vector((ctr.x, bmin.y + ext.y * base_tuck, ctr.z))
        z_bounds = (bmin.y, bmax.y)
    else:
        base_local = Vector((ctr.x, ctr.y, bmin.z + ext.z * base_tuck))
        z_bounds = (bmin.z, bmax.z)
    mat = add_vdb_material(f"Mat_{name}", mat_mode, dg, fg, d_ref, f_ref, z_bounds=z_bounds, d_scale=d_scale)
    vo.data.materials.clear()
    vo.data.materials.append(mat)
    base_rot = (rx, ry, rz)
    base_scale = (sc * stretch_x, sc, sc * scale_z_fac)
    pivot_w = Vector((loc_off[0], loc_off[1], z_anchor + loc_off[2]))
    vo.rotation_euler = base_rot
    vo.scale = base_scale
    bpy.context.view_layer.update()
    off_w = vo.matrix_world.to_3x3() @ base_local
    vo.location = pivot_w - off_w
    bpy.context.view_layer.update()
    wbb = [vo.matrix_world @ Vector(c) for c in vo.bound_box]
    print(
        f"  VDB_PLACED {name} file={os.path.basename(vdb_path)} mode={mat_mode} sc={sc:.4f} "
        f"stretch_x={stretch_x:.2f} z_fade=[{z_bounds[0]:.1f},{z_bounds[1]:.1f}] "
        f"world_z=[{min(p.z for p in wbb):.2f},{max(p.z for p in wbb):.2f}]",
        flush=True,
    )
    anim_ctx = {"base_scale": base_scale, "base_rot": base_rot, "base_local": base_local, "pivot_w": pivot_w}
    return vo, mat, anim_ctx


def vdb_calib_for(vdb_path):
    info_path = os.path.splitext(vdb_path)[0] + ".info.txt"
    stats = parse_vdb_info(info_path)
    def pick(cands, keys):
        lm = {k.lower(): k for k in keys}
        for c in cands:
            if c in lm:
                return lm[c]
            for lk, orig in lm.items():
                if c in lk:
                    return orig
        return None
    keys = list(stats.keys())
    dg = pick(("density", "smoke", "scatter", "fuel"), keys) or "density"
    fg = pick(("flames", "flame", "fire", "heat", "emission"), keys) or "flames"
    d_mx = (stats.get(dg) or {}).get("max")
    f_mx = (stats.get(fg) or {}).get("max")
    d_avg = (stats.get(dg) or {}).get("avg") or 0.0
    if d_mx and d_mx > 0:
        d_ref = max(0.35, min(d_mx * 0.85, d_avg * 3.8)) if d_avg > 0 else max(0.45, min(d_mx * 0.85, 6.0))
    else:
        d_ref = 1.35
    f_ref = max(0.5, min(f_mx * 0.68, 12.0)) if (f_mx and f_mx > 0) else 5.0
    print(f"VDB_CALIB {os.path.basename(vdb_path)}: {dg}(max={d_mx},ref={d_ref:.3f}) {fg}(max={f_mx},ref={f_ref:.3f})", flush=True)
    return dg, fg, d_ref, f_ref


# ---------------------------------------------------------------------------
# BUILD FULL ANIMATED SCENE (RUN #4 — REAL OPENVDB)
# ---------------------------------------------------------------------------
def build_scene(assets_dir, tex_dir, out_dir, do_pack=False, vdb_dir=""):
    os.makedirs(out_dir, exist_ok=True)
    clear_scene()
    scene = bpy.context.scene
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    scene.frame_start = 0
    scene.frame_end = 719

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Punchy"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

    # ---- DEEP-ABYSS TEAL GRADIENT WORLD (#03131C zenith -> #010408 nadir + soft overhead glow cone!) ----
    world = bpy.data.worlds.new("DeepAbyssWorld")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    bg = wnt.nodes.new("ShaderNodeBackground")
    tc = wnt.nodes.new("ShaderNodeTexCoord")
    sep = wnt.nodes.new("ShaderNodeSeparateXYZ")
    wnt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    mr_z = wnt.nodes.new("ShaderNodeMapRange")
    mr_z.clamp = True
    mr_z.inputs["From Min"].default_value = -0.60
    mr_z.inputs["From Max"].default_value = 0.65
    wnt.links.new(sep.outputs["Z"], mr_z.inputs["Value"])
    ramp = wnt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.0038, 0.0125, 0.020, 1.0)  # lifted deep teal nadir #020A10
    el_m = ramp.color_ramp.elements.new(0.50)
    el_m.color = (0.0070, 0.028, 0.045, 1.0)  # deep mid teal
    ramp.color_ramp.elements[2].position = 1.0
    ramp.color_ramp.elements[2].color = (0.016, 0.068, 0.105, 1.0)  # zenith #03131C
    wnt.links.new(mr_z.outputs["Result"], ramp.inputs["Fac"])

    # Soft subtle radial water scattering cone overhead (NO sharp rectangle!)
    dot = wnt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (0.18, 0.35, 0.92)
    wnt.links.new(tc.outputs["Generated"], dot.inputs[0])
    sc_rm = wnt.nodes.new("ShaderNodeMapRange")
    sc_rm.clamp = True
    sc_rm.inputs["From Min"].default_value = 0.35
    sc_rm.inputs["From Max"].default_value = 1.0
    wnt.links.new(dot.outputs["Value"], sc_rm.inputs["Value"])
    sc_pw = wnt.nodes.new("ShaderNodeMath"); sc_pw.operation = "POWER"; sc_pw.inputs[1].default_value = 3.2
    wnt.links.new(sc_rm.outputs["Result"], sc_pw.inputs[0])
    _, wg_a, wg_b, wg_out = mix_rgba_node(wnt, "ADD", 0.65)
    wnt.links.new(ramp.outputs["Color"], wg_a)
    sc_col = wnt.nodes.new("ShaderNodeMix"); sc_col.data_type = "RGBA"
    sc_col.inputs[6].default_value = (0.0, 0.0, 0.0, 1.0)
    sc_col.inputs[7].default_value = (0.015, 0.072, 0.115, 1.0)
    wnt.links.new(sc_pw.outputs["Value"], sc_col.inputs[0])
    wnt.links.new(sc_col.outputs[2], wg_b)
    wnt.links.new(wg_out, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.30
    wnt.links.new(bg.outputs["Background"], wout.inputs["Surface"])

    col_env = get_col("Env")
    mats = build_materials(tex_dir, assets_dir)

    tl = json.load(open(TIMELINE_PATH, encoding="utf-8"))
    frames = tl["frames"]

    # ---- SUBMERSIBLE ROOT ----
    col_sub = get_col("Submersible")
    sub_root = bpy.data.objects.new("Sub_Root", None)
    link_obj(sub_root, col_sub)

    # High-segment (>=160!) outer carbon hull & dark gunmetal riveted interior liner
    bow_band = make_hull_shell("Hull_Out_BowBand", R_OUT, CUT_X1, HULL_HALF, CUT_T0, CUT_T1, 32, 160, mats["carbon"], col_sub, False)
    # Carve a REAL recessed physical V-channel fracture groove into Hull_Out_BowBand so the glowing crack never sits on top!
    def crack_x_at_th(th):
        u = (th - (-0.06 * math.pi)) / (0.48 * math.pi)
        return 1.922 + math.sin(u * 58.0) * 0.011 + math.cos(u * 27.0) * 0.007
    for v in bow_band.data.vertices:
        th_v = math.atan2(v.co.z, -v.co.y)
        if -0.06 * math.pi <= th_v <= 0.42 * math.pi:
            dx_c = abs(v.co.x - crack_x_at_th(th_v))
            if dx_c < 0.022:
                carve = 0.020 * (1.0 - dx_c / 0.022) ** 1.3
                rad_v = Vector((0.0, -math.cos(th_v), math.sin(th_v)))
                v.co.y -= rad_v.y * carve
                v.co.z -= rad_v.z * carve
                if bow_band.data.shape_keys:
                    for sk in bow_band.data.shape_keys.key_blocks:
                        sk.data[v.index].co.y -= rad_v.y * carve
                        sk.data[v.index].co.z -= rad_v.z * carve
    bow_band.data.update()

    hull_objs = [
        make_hull_shell("Hull_Out_Main", R_OUT, -HULL_HALF, HULL_HALF, CUT_T1, CUT_T0 + 2 * math.pi, 72, 160, mats["carbon"], col_sub, False),
        make_hull_shell("Hull_Out_AftBand", R_OUT, -HULL_HALF, CUT_X0, CUT_T0, CUT_T1, 14, 64, mats["carbon"], col_sub, False),
        bow_band,
        make_hull_shell("Hull_In_Main", R_IN, -HULL_HALF, HULL_HALF, CUT_T1, CUT_T0 + 2 * math.pi, 72, 160, mats["liner"], col_sub, True),
        make_hull_shell("Hull_In_AftBand", R_IN, -HULL_HALF, CUT_X0, CUT_T0, CUT_T1, 14, 64, mats["liner"], col_sub, True),
        make_hull_shell("Hull_In_BowBand", R_IN, CUT_X1, HULL_HALF, CUT_T0, CUT_T1, 14, 64, mats["liner"], col_sub, True),
    ]
    slice_objs = [
        make_hull_shell("Cutaway_Slice_Out", R_OUT + 0.001, CUT_X0, CUT_X1, CUT_T0, CUT_T1, 48, 72, mats["carbon_slice"], col_sub, False),
        make_hull_shell("Cutaway_Slice_In", R_IN - 0.001, CUT_X0, CUT_X1, CUT_T0, CUT_T1, 48, 72, mats["liner"], col_sub, True),
    ]
    edge_objs = [
        make_cut_edge_ring("Cut_Edge_Aft", CUT_X0, CUT_T0, CUT_T1, 64, mats["cut_edge"], col_sub),
        make_cut_edge_ring("Cut_Edge_Bow", CUT_X1, CUT_T0, CUT_T1, 64, mats["cut_edge"], col_sub),
        make_cut_edge_long("Cut_Edge_Bot", CUT_T0, CUT_X0, CUT_X1, 48, mats["cut_edge"], col_sub),
        make_cut_edge_long("Cut_Edge_Top", CUT_T1, CUT_X0, CUT_X1, 48, mats["cut_edge"], col_sub),
    ]

    # Ultra-smooth 160-seg worn yellow safety bands (zero macro facets!)
    for tag, sx in (("Aft", -1.78), ("Bow", 1.78)):
        hull_objs.append(make_hull_shell(f"Safety_Band_{tag}", R_OUT + 0.004, sx - 0.028, sx + 0.028, 0.0, 2 * math.pi, 4, 160, mats["amber"], col_sub, False))

    # 6 Machined Titanium T-Ring Stiffener Ribs + crisp chamfered flange rivets
    rib_objs = []
    rivet_mesh = make_hex_bolt_mesh("Rivet_Stud_Mesh", radius=0.014, height=0.012, mat=mats["titanium"])
    for idx, rx in enumerate((-1.52, -0.92, -0.31, 0.31, 0.92, 1.52)):
        rib = make_t_rib(f"T_Rib_{idx}", rx, mats["titanium"], col_sub)
        rib_objs.append(rib)
        for r_i in range(20):
            ang = (r_i / 20) * 2 * math.pi
            rv = bpy.data.objects.new(f"Rib_{idx}_Rivet_{r_i}", rivet_mesh)
            rv.location = (rx, -math.cos(ang) * 0.771, math.sin(ang) * 0.771)
            rv.rotation_euler = (0.0, ang, math.pi * 0.5)
            link_obj(rv, col_sub)
            rv.parent = rib

    # Interior Bolted Axial Stringers & Sagging Braided Umbilical Cable Looms (pressure-chamber engineering feel!)
    for st_i, th in enumerate((0.85 * math.pi, 1.15 * math.pi, 1.42 * math.pi, 1.66 * math.pi)):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -math.cos(th) * 0.875, math.sin(th) * 0.875))
        sr = bpy.context.active_object
        sr.name = f"Liner_Stringer_{st_i}"
        sr.scale = (3.76, 0.036, 0.048)
        sr.rotation_euler = (th, 0.0, 0.0)
        bpy.ops.object.transform_apply(scale=True)
        sr.data.materials.append(mats["dark_ti"])
        link_obj(sr, col_sub)
        sr.parent = sub_root

    def make_umbilical_loom(name, pts, rad_c, mat_c):
        crv = bpy.data.curves.new(name + "_c", "CURVE")
        crv.dimensions = "3D"; crv.bevel_depth = rad_c; crv.bevel_resolution = 4; crv.resolution_u = 10
        sp = crv.splines.new("NURBS"); sp.points.add(len(pts) - 1)
        for k, (px, py, pz) in enumerate(pts):
            sp.points[k].co = (px, py, pz, 1.0)
        sp.use_endpoint_u = True
        co = bpy.data.objects.new(name, crv); co.data.materials.append(mat_c)
        link_obj(co, col_sub); co.parent = sub_root
        return co

    make_umbilical_loom(
        "Cable_Loom_DeckSlate",
        [(-1.92, 0.42, -0.34), (-1.45, 0.56, -0.42), (-0.82, 0.58, -0.39), (-0.20, 0.54, -0.44), (0.45, 0.56, -0.38), (1.06, 0.36, -0.28)],
        0.018, mats["cable_slate"],
    )
    make_umbilical_loom(
        "Cable_Loom_DeckAmber",
        [(-1.92, 0.36, -0.28), (-1.40, 0.62, -0.32), (-0.70, 0.66, -0.29), (-0.05, 0.60, -0.36), (0.55, 0.62, -0.30), (1.10, 0.32, -0.22)],
        0.013, mats["cable_amber"],
    )
    make_umbilical_loom(
        "Cable_Loom_AftWall",
        [(-1.95, 0.16, 0.24), (-1.82, 0.48, 0.14), (-1.35, 0.72, 0.08), (-0.86, 0.69, 0.18), (-0.62, 0.66, 0.26)],
        0.015, mats["cable_slate"],
    )
    for c_i, (th, mat_c, rad_c) in enumerate((
        (0.96 * math.pi, mats["cable_slate"], 0.022),
        (1.02 * math.pi, mats["cable_amber"], 0.016),
    )):
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=rad_c, depth=3.70, location=(0.0, -math.cos(th) * 0.852, math.sin(th) * 0.852), rotation=(0.0, math.pi * 0.5, 0.0))
        cb = bpy.context.active_object
        cb.name = f"Cable_Loom_{c_i}"
        cb.data.materials.append(mat_c)
        set_smooth(cb.data, True)
        link_obj(cb, col_sub)
        cb.parent = sub_root

    # Interior Diamond Deck + Subtle Cool Upper Strip + Restrained Warm Lower Bounce
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, -0.50))
    deck = bpy.context.active_object
    deck.name = "Interior_Deck"
    deck.scale = (3.88, 1.38, 0.055)
    bpy.ops.object.transform_apply(scale=True)
    deck.data.materials.append(mats["deck"])
    link_obj(deck, col_sub)
    deck.parent = sub_root

    for sgn in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, sgn * 0.64, -0.458))
        led = bpy.context.active_object
        led.name = f"Deck_LED_{'L' if sgn < 0 else 'R'}"
        led.scale = (3.36, 0.020, 0.014)
        bpy.ops.object.transform_apply(scale=True)
        led.data.materials.append(mats["led_cool"] if sgn > 0 else mats["led_amber"])
        link_obj(led, col_sub)
        led.parent = sub_root

    # Minimalist chamfered empty console + background instrument rack silhouette + gauges
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.22, 0.05, -0.20))
    con = bpy.context.active_object
    con.name = "Console_Base"
    con.scale = (0.46, 0.64, 0.56)
    bpy.ops.object.transform_apply(scale=True)
    mod = con.modifiers.new("Bev", "BEVEL"); mod.width = 0.02; mod.segments = 3
    con.data.materials.append(mats["dark_ti"])
    link_obj(con, col_sub); con.parent = sub_root

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.13, 0.05, 0.14), rotation=(0.0, -0.48, 0.0))
    con_top = bpy.context.active_object
    con_top.name = "Console_Head"
    con_top.scale = (0.36, 0.68, 0.08)
    bpy.ops.object.transform_apply(scale=True)
    con_top.data.materials.append(mats["titanium"])
    link_obj(con_top, col_sub); con_top.parent = sub_root

    scr = make_label_arc("Console_Screen", mats["console_screen"], 0.56, 0.28, 1.0, col_sub, flat=True)
    scr.location = (1.09, 0.05, 0.185)
    scr.rotation_euler = (0.98, 0.0, -math.pi * 0.5)
    scr.parent = sub_root

    # Electronics Rack Panel mounted on back wall between ribs — backlit LED clusters + glowing pressure dial!
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.62, 0.72, 0.05))
    rack = bpy.context.active_object
    rack.name = "Instrument_Rack"
    rack.scale = (0.48, 0.16, 0.72)
    bpy.ops.object.transform_apply(scale=True)
    mod_rk = rack.modifiers.new("Bev", "BEVEL"); mod_rk.width = 0.012; mod_rk.segments = 2
    rack.data.materials.append(mats["dark_ti"])
    link_obj(rack, col_sub); rack.parent = sub_root
    # Glowing circular pressure dial face + titanium bezel + red warning needle!
    bpy.ops.mesh.primitive_torus_add(major_segments=32, minor_segments=10, major_radius=0.072, minor_radius=0.010, location=(-0.62, 0.635, 0.20), rotation=(math.pi * 0.5, 0.0, 0.0))
    dbz = bpy.context.active_object; dbz.name = "Rack_Dial_Bezel"; dbz.data.materials.append(mats["titanium"]); set_smooth(dbz.data, True); link_obj(dbz, col_sub); dbz.parent = sub_root
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.066, depth=0.010, location=(-0.62, 0.640, 0.20), rotation=(math.pi * 0.5, 0.0, 0.0))
    df = bpy.context.active_object; df.name = "Rack_Dial_Face"; df.data.materials.append(mats["crack_void"]); link_obj(df, col_sub); df.parent = sub_root
    bpy.ops.mesh.primitive_torus_add(major_segments=28, minor_segments=8, major_radius=0.056, minor_radius=0.004, location=(-0.62, 0.632, 0.20), rotation=(math.pi * 0.5, 0.0, 0.0))
    dt = bpy.context.active_object; dt.name = "Rack_Dial_Glow"; dt.data.materials.append(mats["led_cool"]); link_obj(dt, col_sub); dt.parent = sub_root
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.60, 0.629, 0.215), rotation=(0.0, 0.55, 0.0))
    nd = bpy.context.active_object; nd.name = "Rack_Dial_Needle"; nd.scale = (0.048, 0.004, 0.006); bpy.ops.object.transform_apply(scale=True)
    nd.data.materials.append(mats["led_red"]); link_obj(nd, col_sub); nd.parent = sub_root
    # Lower secondary dark bezels
    for gi, gz in enumerate((-0.01, -0.18)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.042, depth=0.018, location=(-0.71, 0.635, gz), rotation=(math.pi * 0.5, 0.0, 0.0))
        gg = bpy.context.active_object; gg.name = f"Rack_Gauge_{gi}"; gg.data.materials.append(mats["titanium"]); link_obj(gg, col_sub); gg.parent = sub_root
        bpy.ops.mesh.primitive_torus_add(major_segments=20, minor_segments=6, major_radius=0.032, minor_radius=0.003, location=(-0.71, 0.624, gz), rotation=(math.pi * 0.5, 0.0, 0.0))
        gr = bpy.context.active_object; gr.name = f"Rack_Gauge_Ring_{gi}"; gr.data.materials.append(mats["led_amber"] if gi == 0 else mats["led_cool"]); link_obj(gr, col_sub); gr.parent = sub_root
    # 2x4 backlit status LED dot cluster (muted cyan / amber / red!)
    led_mats_row = [
        (mats["led_cool"], mats["led_cool"], mats["led_amber"], mats["led_red"]),
        (mats["led_cool"], mats["led_amber"], mats["led_amber"], mats["led_red"]),
    ]
    for r_i, gz in enumerate((-0.01, -0.10)):
        for c_i in range(4):
            lx = -0.58 + c_i * 0.044
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.009, location=(lx, 0.632, gz))
            ld_o = bpy.context.active_object; ld_o.name = f"Rack_LED_{r_i}_{c_i}"
            ld_o.data.materials.append(led_mats_row[r_i][c_i]); set_smooth(ld_o.data, True)
            link_obj(ld_o, col_sub); ld_o.parent = sub_root
    # Vertical recessed rack telemetry status strip
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.44, 0.634, 0.08))
    sb = bpy.context.active_object; sb.name = "Rack_Status_Bar"; sb.scale = (0.012, 0.008, 0.42); bpy.ops.object.transform_apply(scale=True)
    sb.data.materials.append(mats["led_cool"]); link_obj(sb, col_sub); sb.parent = sub_root

    # Aft bulkhead hatch + valve wheel
    bh = make_lathe_x("Aft_Bulkhead", [(-2.06, 0.01), (-2.06, 0.89), (-1.98, 0.89), (-1.98, 0.01)], 64, mats["dark_ti"], col_sub)
    bh.parent = sub_root
    bpy.ops.mesh.primitive_torus_add(major_radius=0.36, minor_radius=0.042, location=(-1.95, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    hr = bpy.context.active_object; hr.name = "Hatch_Ring"; hr.data.materials.append(mats["titanium"]); link_obj(hr, col_sub); hr.parent = sub_root
    bpy.ops.mesh.primitive_torus_add(major_radius=0.14, minor_radius=0.018, location=(-1.90, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    vw = bpy.context.active_object; vw.name = "Valve_Wheel"; vw.data.materials.append(mats["amber"]); link_obj(vw, col_sub); vw.parent = sub_root

    # ---- ENDCAPS (160-seg), WELD BEADS, 48 WEATHERED HEX BOLTS + TORQUE MARKS ----
    bolt_mesh = make_hex_bolt_mesh("Flange_Hex_Bolt_Mesh", radius=0.032, height=0.036, mat=mats["bolt"])
    wash_mesh = make_hex_bolt_mesh("Flange_Washer_Mesh", radius=0.048, height=0.014, mat=mats["dark_ti"])
    vbolt_mesh = make_hex_bolt_mesh("Viewport_Hex_Bolt_Mesh", radius=0.019, height=0.022, mat=mats["bolt"])

    bolt_count = 0
    prop_obj = None
    for sgn in (+1, -1):
        tag = "Bow" if sgn > 0 else "Aft"
        ex = sgn * HULL_HALF
        fl_prof = [
            (ex - sgn * 0.14, 0.86), (ex - sgn * 0.14, 1.045), (ex - sgn * 0.10, 1.078),
            (ex - sgn * 0.02, 1.098), (ex + sgn * 0.08, 1.098), (ex + sgn * 0.13, 1.06),
            (ex + sgn * 0.13, 0.945), (ex + sgn * 0.09, 0.92), (ex + sgn * 0.09, 0.86),
        ]
        fl = make_lathe_x(f"Flange_Collar_{tag}", fl_prof, 160, mats["titanium"], col_sub)
        fl.parent = sub_root

        bpy.ops.mesh.primitive_torus_add(major_segments=120, minor_segments=18, major_radius=1.005, minor_radius=0.022, location=(ex - sgn * 0.138, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
        og = bpy.context.active_object; og.name = f"ORing_{tag}"; og.data.materials.append(mats["oring"]); set_smooth(og.data, True); link_obj(og, col_sub); og.parent = sub_root

        wb = make_weld_bead(f"Weld_Bead_{tag}", ex + sgn * 0.118, 0.992, col_sub, mats["titanium"])
        wb.parent = sub_root

        for i in range(24):
            a = (i / 24) * 2.0 * math.pi
            br = 1.028
            wy, wz = -math.cos(a) * br, math.sin(a) * br
            w_obj = bpy.data.objects.new(f"Washer_{tag}_{i:02d}", wash_mesh)
            w_obj.location = (ex + sgn * 0.128, wy, wz)
            w_obj.rotation_euler = (a, 0.0, 0.0)
            link_obj(w_obj, col_sub); w_obj.parent = sub_root

            b_obj = bpy.data.objects.new(f"HexBolt_{tag}_{i:02d}", bolt_mesh)
            b_obj.location = (ex + sgn * 0.153, wy, wz)
            b_obj.rotation_euler = (a, 0.0, 0.0)
            link_obj(b_obj, col_sub); b_obj.parent = sub_root
            bolt_count += 1

            # Aerospace red torque-witness lacquer stripe across bolt/washer seam!
            if sgn > 0:
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ex + sgn * 0.152, -math.cos(a) * 1.052, math.sin(a) * 1.052))
                tm = bpy.context.active_object
                tm.name = f"TorqueMark_{i:02d}"
                tm.scale = (0.044, 0.008, 0.009)
                tm.rotation_euler = (a, 0.0, 0.0)
                bpy.ops.object.transform_apply(scale=True)
                tm.data.materials.append(mats["torque"])
                link_obj(tm, col_sub); tm.parent = sub_root

        lug = make_lug(f"Lifting_Lug_{tag}", ex, col_sub, mats["titanium"])
        lug.parent = sub_root

        if sgn > 0:
            dome_prof = [(ex + 0.06 + math.sin(lerp(0.0, math.pi * 0.5 - 0.44, k / 32.0)) * 0.99, math.cos(lerp(0.0, math.pi * 0.5 - 0.44, k / 32.0)) * 0.99) for k in range(33)]
            dome_prof += [(ex + 0.06 + math.sin(lerp(0.0, math.pi * 0.5 - 0.44, k / 32.0)) * 0.92, math.cos(lerp(0.0, math.pi * 0.5 - 0.44, k / 32.0)) * 0.92) for k in range(32, -1, -1)]
            bow_dome = make_lathe_x("Bow_Dome", dome_prof, 128, mats["titanium"], col_sub); bow_dome.parent = sub_root
            bpy.ops.mesh.primitive_torus_add(major_segments=80, minor_segments=18, major_radius=0.425, minor_radius=0.052, location=(ex + 0.94, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
            bz = bpy.context.active_object; bz.name = "Viewport_Bezel"; bz.data.materials.append(mats["dark_ti"]); set_smooth(bz.data, True); link_obj(bz, col_sub); bz.parent = sub_root
            for i in range(12):
                a = (i / 12) * 2.0 * math.pi
                vb = bpy.data.objects.new(f"VP_Bolt_{i:02d}", vbolt_mesh)
                vb.location = (ex + 0.992, -math.cos(a) * 0.435, math.sin(a) * 0.435)
                vb.rotation_euler = (a, 0.0, 0.0)
                link_obj(vb, col_sub); vb.parent = sub_root
            vp = make_lathe_x("Viewport_Acrylic", [(ex + 0.86, 0.0), (ex + 0.86, 0.415), (ex + 1.02, 0.30), (ex + 1.02, 0.0)], 64, mats["acrylic"], col_sub, close_loop=True)
            vp.parent = sub_root
            # Subtle cool cyan-amber cockpit glow recessed behind the acrylic lens (alive depth!)
            cg = make_uv_plane("Viewport_Cockpit_Glow", 0.62, 0.62, mats["cockpit_glow"], col_sub)
            cg.visible_transmission = True  # must be visible through refractive IOR 1.49 acrylic!
            cg.location = (ex + 0.70, 0.0, 0.0)
            cg.rotation_euler = (0.0, 0.0, math.pi * 0.5)
            cg.parent = sub_root
            bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=12, major_radius=0.39, minor_radius=0.018, location=(ex + 0.92, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
            vg = bpy.context.active_object; vg.name = "Viewport_ORing"; vg.data.materials.append(mats["oring"]); link_obj(vg, col_sub); vg.parent = sub_root
        else:
            dome_prof = [(ex - 0.06 - math.sin(lerp(0.0, math.pi * 0.5, k / 32.0)) * 0.99, math.cos(lerp(0.0, math.pi * 0.5, k / 32.0)) * 0.99) for k in range(33)]
            dome_prof += [(ex - 0.06 - math.sin(lerp(0.0, math.pi * 0.5, k / 32.0)) * 0.92, math.cos(lerp(0.0, math.pi * 0.5, k / 32.0)) * 0.92) for k in range(32, -1, -1)]
            aft_dome = make_lathe_x("Aft_Dome", dome_prof, 128, mats["titanium"], col_sub); aft_dome.parent = sub_root
            shroud = make_lathe_x("Aft_Thruster_Shroud", [(ex - 1.38, 0.36), (ex - 1.34, 0.415), (ex - 1.02, 0.415), (ex - 0.98, 0.36), (ex - 1.12, 0.34), (ex - 1.38, 0.36)], 72, mats["dark_ti"], col_sub)
            shroud.parent = sub_root
            prop_grp = bpy.data.objects.new("Propeller_Root", None)
            prop_grp.location = (ex - 1.14, 0.0, 0.0)
            link_obj(prop_grp, col_sub); prop_grp.parent = sub_root; prop_obj = prop_grp
            hub = make_lathe_x("Prop_Hub", [(-0.18, 0.075), (0.16, 0.115), (0.16, 0.001), (-0.18, 0.001)], 28, mats["titanium"], col_sub)
            hub.parent = prop_grp
            for i in range(5):
                a = (i / 5) * 2.0 * math.pi
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -math.cos(a) * 0.19, math.sin(a) * 0.19))
                bl = bpy.context.active_object; bl.name = f"Prop_Blade_{i}"; bl.scale = (0.024, 0.11, 0.27); bl.rotation_euler = (a + 0.35, 0.42, 0.22); bpy.ops.object.transform_apply(scale=True); bl.data.materials.append(mats["amber"]); link_obj(bl, col_sub); bl.parent = prop_grp
            for i in range(4):
                a = (i / 4) * 2.0 * math.pi + math.pi * 0.25
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ex - 0.92, -math.cos(a) * 0.56, math.sin(a) * 0.56))
                fn = bpy.context.active_object; fn.name = f"Aft_Fin_{i}"; fn.scale = (0.42, 0.032, 0.42); fn.rotation_euler = (a + math.pi * 0.5, 0.0, 0.0); bpy.ops.object.transform_apply(scale=True); fn.data.materials.append(mats["dark_ti"]); link_obj(fn, col_sub); fn.parent = sub_root

    # ---- BENDABLE LANDING SKIDS ----
    skid_objs = []
    for sgn in (-1, 1):
        bm = bmesh.new()
        sx_n, sr_n = 32, 18
        rings, orig_pts = [], []
        for ix in range(sx_n + 1):
            x = lerp(-1.825, 1.825, ix / sx_n)
            ring = []
            for ir in range(sr_n):
                a = (ir / sr_n) * 2.0 * math.pi
                co = Vector((x, sgn * 0.68 + math.cos(a) * 0.048, -1.04 + math.sin(a) * 0.048))
                ring.append(bm.verts.new(co)); orig_pts.append(co.copy())
            rings.append(ring)
        for ix in range(sx_n):
            for ir in range(sr_n):
                ir1 = (ir + 1) % sr_n
                bm.faces.new((rings[ix][ir], rings[ix + 1][ir], rings[ix + 1][ir1], rings[ix][ir1]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(f"Skid_Rail_{'L' if sgn < 0 else 'R'}")
        bm.to_mesh(mesh); bm.free(); set_smooth(mesh, True)
        rail = bpy.data.objects.new(mesh.name, mesh); rail.data.materials.append(mats["dark_ti"])
        link_obj(rail, col_sub); rail.parent = sub_root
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
            st = bpy.context.active_object; st.name = f"Skid_Strut_{'L' if sgn < 0 else 'R'}_{sx:.1f}"; st.scale = (0.10, 0.065, 0.34); st.rotation_euler = (-sgn * 0.42, 0.0, 0.0); bpy.ops.object.transform_apply(scale=True); st.data.materials.append(mats["titanium"]); link_obj(st, col_sub); st.parent = sub_root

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
                sk_m.value = bk / 0.41; sk_f.value = 0.0
            else:
                u = (bk - 0.41) / 0.59
                sk_m.value = 1.0 - u; sk_f.value = u
            sk_m.keyframe_insert("value", frame=fi); sk_f.keyframe_insert("value", frame=fi)

    bsdf_sl = mats["carbon_slice"].node_tree.nodes["Principled BSDF"]
    for fi in (0, 200, 204, 218, 232, 252, 598, 599, 719):
        bsdf_sl.inputs["Alpha"].default_value = 1.0 - float(frames[fi]["cutaway_alpha"])
        bsdf_sl.inputs["Alpha"].keyframe_insert("default_value", frame=fi)
    for o in slice_objs:
        key_hide(o, [(0, 231), (676, 719)])
    for o in edge_objs:
        key_hide(o, [(204, 598)])

    for fi in range(0, 720, 6):
        fr = frames[fi]
        sub_root.rotation_euler = (0.0, -float(fr["dive_pitch"]), 0.0)
        sub_root.location = (0.0, 0.0, float(fr["bob_y"]) * (1.0 - float(fr["buckle_amount"])))
        sub_root.keyframe_insert("rotation_euler", frame=fi); sub_root.keyframe_insert("location", frame=fi)
    fr_last = frames[719]
    sub_root.rotation_euler = (0.0, -float(fr_last["dive_pitch"]), 0.0)
    sub_root.location = (0.0, 0.0, float(fr_last["bob_y"]))
    sub_root.keyframe_insert("rotation_euler", frame=719); sub_root.keyframe_insert("location", frame=719)
    key_hide(sub_root, [(0, 598), (676, 719)])
    for ch in col_sub.objects:
        if ch in slice_objs or ch in edge_objs or ch is sub_root:
            continue
        key_hide(ch, [(0, 598), (676, 719)])

    if prop_obj:
        for fi in (0, 36, 135, 252, 378, 456, 570, 598, 719):
            prop_obj.rotation_euler = (fi * 0.28, 0.0, 0.0)
            prop_obj.keyframe_insert("rotation_euler", frame=fi)

    # ---- DIEGETIC OVERLAYS (Sleek minimalist!) ----
    col_fx = get_col("Diegetic_FX")

    bpy.ops.mesh.primitive_torus_add(major_segments=120, minor_segments=16, major_radius=1.028, minor_radius=0.011, location=(0.0, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    ring_g = bpy.context.active_object; ring_g.name = "Hull_Ring_Green"; ring_g.data.materials.append(mats["ring_green"]); link_obj(ring_g, col_fx); ring_g.parent = sub_root
    key_hide(ring_g, [(0, 74), (678, 719)])

    bpy.ops.mesh.primitive_torus_add(major_segments=120, minor_segments=16, major_radius=1.028, minor_radius=0.011, location=(0.0, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    ring_c = bpy.context.active_object; ring_c.name = "Hull_Ring_Cyan"; ring_c.data.materials.append(mats["ring_cyan"]); link_obj(ring_c, col_fx); ring_c.parent = sub_root
    key_hide(ring_c, [(75, 202)])

    lbl_d = make_label_arc("Label_Depth_3400m", mats["lbl_depth"], 2.35, 0.50, 2.0, col_fx)
    lbl_d.location = (0.18, -0.35, -1.58); lbl_d.rotation_euler = (0.0, 0.0, 0.42); lbl_d.parent = sub_root
    key_hide(lbl_d, [(10, 74)])

    # 12 Sleek Translucent Hydro-Pressure Chevron Vectors (NO thick stick arrows / thumbtack blobs!)
    for ax in (-0.92, 0.92):
        for i in range(6):
            th = (i / 6.0) * 2.0 * math.pi + (math.pi / 6.0 if ax > 0 else 0.0)
            cv = make_chevron_vector(f"Chev_{ax:.1f}_{i}", mats["chev_blue"], col_fx)
            cv.parent = sub_root
            dvec = Vector((0.0, -math.cos(th), math.sin(th))).normalized()
            cv.rotation_mode = "QUATERNION"
            cv.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(dvec)
            # Keep strictly clear of hull (r>=1.24) AND below PSI ribbon!
            rad = 1.24 if dvec.z > 0.45 else 1.32
            cv.location = Vector((ax, 0.0, 0.0)) + dvec * rad
            key_hide(cv, [(75, 202)])

    # 10 whisper-thin curved translucent hydro flow streamline wisps curling into the chevrons (f=0135)
    for wi in range(10):
        ax_w = -0.92 + (wi % 5) * 0.46 + (0.08 if wi >= 5 else -0.08)
        top_side = (wi < 5)
        th_end = (0.48 + (wi % 5 - 2) * 0.10) * math.pi if top_side else (-0.48 + (wi % 5 - 2) * 0.10) * math.pi
        pts_w = []
        for k in range(18):
            u = k / 17.0
            rr = lerp(2.05, 1.24, u ** 0.85)
            th_k = th_end + (1.0 - u) * (0.22 if top_side else -0.22) * math.sin(u * math.pi * 0.8 + wi * 0.5)
            xk = ax_w + (1.0 - u) * (0.28 if ax_w >= 0 else -0.28)
            pts_w.append((xk, -math.cos(th_k) * rr, math.sin(th_k) * rr))
        ws = make_streamline_wisp(f"Flow_Wisp_{wi:02d}", pts_w, 0.014, mats["flow_wisp"], col_fx)
        ws.parent = sub_root
        key_hide(ws, [(75, 202)])

    lbl_p = make_label_arc("Label_PSI_380", mats["lbl_psi"], 3.15, 0.56, 2.5, col_fx)
    lbl_p.location = (0.0, -0.35, 2.34); lbl_p.rotation_euler = (0.0, 0.0, 0.24); lbl_p.parent = sub_root
    key_hide(lbl_p, [(75, 202)])

    # ---- PHYSICAL RECESSED FRACTURED FISSURE + FRAYED CARBON SPLINTERS (f=248..520) ----
    rng_c = random.Random(2026)
    main_pts = []
    for i in range(48):
        u = i / 47.0
        th = -0.06 * math.pi + u * 0.48 * math.pi
        zig = math.sin(u * 58.0) * 0.011 + math.cos(u * 27.0) * 0.007
        main_pts.append((1.922 + zig, th, R_OUT + 0.001))
    fis = make_physical_fissure("Crack_Fissure_Main", main_pts, 0.016, 0.016, mats["crack_void"], mats["crack_core"], col_fx)
    fis.parent = sub_root; key_hide(fis, [(248, 520)])

    for fi_idx, (u_start, d_x, d_th) in enumerate(((0.28, -0.09, 0.06), (0.52, -0.12, -0.04), (0.72, -0.08, 0.08))):
        bp = main_pts[int(u_start * (len(main_pts) - 1))]
        f_pts = [(bp[0] + d_x * (k / 7.0) + rng_c.uniform(-0.004, 0.004), bp[1] + d_th * (k / 7.0), R_OUT + 0.003) for k in range(8)]
        fb = make_physical_fissure(f"Crack_Fissure_Fork_{fi_idx}", f_pts, 0.0055, 0.004, mats["crack_void"], mats["crack_rim"], col_fx)
        fb.parent = sub_root; key_hide(fb, [(248, 520)])

    # 36 dark frayed carbon-fiber splinter needles protruding from torn crack edges!
    for si in range(36):
        bp = main_pts[rng_c.randint(4, len(main_pts) - 5)]
        bpy.ops.mesh.primitive_cone_add(vertices=5, radius1=0.0035, radius2=0.0004, depth=rng_c.uniform(0.025, 0.065))
        sp_o = bpy.context.active_object
        sp_o.name = f"Crack_Splinter_{si:02d}"
        rad = Vector((0.0, -math.cos(bp[1]), math.sin(bp[1])))
        side = -1.0 if si % 2 == 0 else 1.0
        sp_o.location = Vector((bp[0] + side * 0.008, rad.y * (bp[2] + 0.006), rad.z * (bp[2] + 0.006)))
        sp_o.rotation_euler = (rng_c.uniform(-0.8, 0.8), side * rng_c.uniform(0.5, 1.25), rng_c.uniform(-0.5, 0.5))
        sp_o.data.materials.append(mats["cut_edge"])
        link_obj(sp_o, col_fx); sp_o.parent = sub_root
        key_hide(sp_o, [(248, 520)])

    # Tiny escaping micro-bubbles from fissure
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(0, 0, -50))
    drop_proto = bpy.context.active_object
    drop_mesh = drop_proto.data; drop_mesh.materials.append(mats["bubble"]); set_smooth(drop_mesh, True)
    bpy.data.objects.remove(drop_proto, do_unlink=True)
    mj_rng = random.Random(314)
    for i in range(42):
        u = mj_rng.random()
        d_obj = bpy.data.objects.new(f"Crack_Bubble_{i:02d}", drop_mesh)
        d_obj.location = (
            lerp(1.92, 1.62, u) + mj_rng.uniform(-0.04, 0.04) * u,
            lerp(-0.92, -0.72, u) + mj_rng.uniform(-0.06, 0.06) * u,
            lerp(0.36, 0.44, u) + mj_rng.uniform(-0.14, 0.14) * u,
        )
        sc = mj_rng.uniform(0.003, 0.011)
        d_obj.scale = (sc, sc, sc)
        link_obj(d_obj, col_fx); d_obj.parent = sub_root
        key_hide(d_obj, [(249, 440)])

    # 16 crisp motion-blurred micro-bubbles escaping upward right off the visible fissure lip (f=0252 macro!)
    mb_rng = random.Random(2520)
    for i in range(16):
        bp = main_pts[mb_rng.randint(8, 36)]
        th_b = bp[1]
        r_lip = R_OUT + mb_rng.uniform(0.014, 0.072)
        b_x = bp[0] + mb_rng.uniform(-0.025, 0.015)
        b_y = -math.cos(th_b) * r_lip
        b_z = math.sin(th_b) * r_lip
        mb = bpy.data.objects.new(f"Macro_Bubble_{i:02d}", drop_mesh)
        br = mb_rng.uniform(0.0014, 0.0034)
        mb.scale = (br, br, br)
        vz_b = mb_rng.uniform(0.018, 0.044)
        vx_b = mb_rng.uniform(-0.010, 0.008)
        vy_b = mb_rng.uniform(-0.014, -0.002)
        for df in (-1, 0, 1):
            mb.location = (b_x + vx_b * df, b_y + vy_b * df, b_z + vz_b * df)
            mb.keyframe_insert("location", frame=252 + df)
        link_obj(mb, col_fx); mb.parent = sub_root
        key_hide(mb, [(248, 260)])

    # ---- SLEEK HAIRLINE 40 ms vs 150 ms CLOCK ARCS + TICK MARKS (f=292..412) ----
    clock_root = bpy.data.objects.new("Clock_40ms_Root", None)
    clock_root.location = (0.0, -1.42, 0.0)
    clock_root.rotation_euler = (0.0, 0.0, 0.24)
    link_obj(clock_root, col_fx); clock_root.parent = sub_root

    def make_arc(name, rad, thick, span_rad, z_ang_start, mat):
        crv = bpy.data.curves.new(name + "_c", "CURVE")
        crv.dimensions = "3D"; crv.bevel_depth = thick; crv.bevel_resolution = 4
        sp = crv.splines.new("POLY"); segs = 72; sp.points.add(segs)
        for i in range(segs + 1):
            a = z_ang_start - (i / segs) * span_rad
            sp.points[i].co = (math.cos(a) * rad, 0.0, math.sin(a) * rad, 1.0)
        obj = bpy.data.objects.new(name, crv); obj.data.materials.append(mat)
        link_obj(obj, col_fx); obj.parent = clock_root
        return obj

    g_span = math.pi * 1.45
    arc_40 = make_arc("Arc_40ms_Red", 1.68, 0.015, g_span * (40.0 / 150.0), math.pi * 0.69, mats["ring_red"])
    arc_bl = make_arc("Arc_150ms_White", 1.82, 0.0075, g_span, math.pi * 1.225, mats["arc_white_hair"])
    tick_objs = []
    for tk in range(11):
        a = math.pi * 1.225 - (tk / 10.0) * g_span
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(math.cos(a) * 1.82, 0.0, math.sin(a) * 1.82), rotation=(0.0, -a, 0.0))
        tko = bpy.context.active_object; tko.name = f"Clock_Tick_{tk:02d}"; tko.scale = (0.06, 0.008, 0.008); bpy.ops.object.transform_apply(scale=True)
        tko.data.materials.append(mats["arc_white_hair"]); link_obj(tko, col_fx); tko.parent = clock_root; tick_objs.append(tko)

    lbl_40 = make_label_arc("Label_40ms", mats["lbl_40ms"], 1.95, 0.52, 2.0, col_fx, flat=True)
    lbl_40.location = (0.0, -0.04, 2.15); lbl_40.parent = clock_root
    lbl_bl = make_label_arc("Label_Blink", mats["lbl_blink"], 2.55, 0.54, 2.0, col_fx, flat=True)
    lbl_bl.location = (0.0, -0.04, -2.08); lbl_bl.parent = clock_root
    for o in [arc_40, arc_bl, lbl_40, lbl_bl] + tick_objs:
        key_hide(o, [(292, 412)])

    # ---- 64 THIN CURVED DARK MATTE CARBON-FIBER LAMINATE PLATES & SNAPPED RIBS ----
    col_deb = get_col("Debris_Implosion")
    s_rng = random.Random(9001)
    for i in range(64):
        is_ti = (i % 5 == 0)
        sz = 0.44 + ((i * 7) % 6) * 0.14
        if is_ti:
            crv = bpy.data.curves.new(f"RibShard_{i:02d}_c", "CURVE")
            crv.dimensions = "3D"; crv.bevel_depth = 0.016; crv.bevel_resolution = 2
            sp = crv.splines.new("POLY"); sp.points.add(10)
            rad_s = (0.34 + (i % 3) * 0.10) * sz
            ang_s = 0.65 + (i % 4) * 0.22
            for k in range(11):
                a = (k / 10.0 - 0.5) * ang_s
                sp.points[k].co = (0.0, math.cos(a) * rad_s - rad_s, math.sin(a) * rad_s, 1.0)
            sh = bpy.data.objects.new(f"RibShard_{i:02d}", crv)
            sh.data.materials.append(mats["dark_ti"])
            link_obj(sh, col_deb)
        else:
            # Thin curved strip / laminate plate (0.014m thick!)
            is_strip = (i % 2 == 0)
            sh = make_carbon_laminate_plate(
                f"CfPlate_{i:02d}", i + 1,
                (0.42 if is_strip else 0.26) * sz,
                (0.14 if is_strip else 0.30) * sz,
                0.014, mats["carbon"], mats["cut_edge"], col_deb,
            )
        th = (i / 64.0) * 2.0 * math.pi * 3.0 + i * 0.43
        x0 = ((i % 9) - 4) * 0.34
        r0 = R_OUT + 0.02 + (i % 3) * 0.06
        vr_out = 2.0 + ((i * 19) % 10) * 0.36
        vx_out = (((i * 13) % 11) - 5) * 0.32
        vy_sink = -0.14 - ((i * 7) % 5) * 0.07
        spin = Vector((s_rng.uniform(0.3, 0.9), s_rng.uniform(0.3, 0.9), s_rng.uniform(0.3, 0.9)))
        for fi in (418, 435, 456, 485, 520, 550, 570, 599, 624, 665, 700):
            fr = frames[fi]
            p_in, p_out = float(fr["debris_inward"]), float(fr["debris_outward"])
            rad_in = lerp(r0, 0.28 + abs(x0) * 0.14, p_in * p_in)
            rad = rad_in + p_out * vr_out * 2.15
            px = x0 * (1.0 - p_in * 0.30) + p_out * vx_out * 2.10
            py = -math.cos(th) * rad
            pz = math.sin(th) * rad + p_out * p_out * vy_sink * 3.2
            sh.location = (px, py, pz)
            sp_amt = p_in * 2.8 + p_out * 5.2
            sh.rotation_euler = (spin.x * sp_amt, spin.y * sp_amt, spin.z * sp_amt)
            sh.keyframe_insert("location", frame=fi); sh.keyframe_insert("rotation_euler", frame=fi)
        key_hide(sh, [(418, 695)])

    # ---- PACK TEXTURES FIRST (BEFORE external OpenVDB files!) ----
    if do_pack:
        bpy.ops.file.pack_all()

    # ---- REAL OPENVDB VFX + MICRO-BUBBLES + MOTION-BLURRED FG SPLINTERS ----
    col_cav = get_col("Cavitation")
    wj_rng = random.Random(555)
    for i in range(600):
        th = wj_rng.uniform(0, 2 * math.pi)
        rr = max(0.32, min(2.45, wj_rng.gauss(1.32, 0.42)))
        xx = wj_rng.gauss(0.0, 0.72)
        dr = bpy.data.objects.new(f"Spray_Bubble_{i:03d}", drop_mesh)
        dvec = Vector((0.0, -math.cos(th), math.sin(th))).normalized()
        dr.location = Vector((xx, 0.0, 0.0)) + dvec * rr
        sc = wj_rng.uniform(0.003, 0.012)
        dr.scale = (sc, sc, sc * wj_rng.uniform(1.0, 1.7))
        dr.rotation_mode = "QUATERNION"
        dr.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(dvec)
        link_obj(dr, col_fx)
        key_hide(dr, [(435, 564)])

    # 100 high-velocity motion-blurred radial water-spray streaks along breach edge (f=0456 — NOT Tic-Tacs!)
    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.0042, radius2=0.0007, depth=0.068, location=(0, 0, -50))
    st_proto = bpy.context.active_object
    st_mesh = st_proto.data; st_mesh.materials.append(mats["spray_streak"]); set_smooth(st_mesh, True)
    bpy.data.objects.remove(st_proto, do_unlink=True)
    ss_rng = random.Random(4560)
    for i in range(100):
        th = ss_rng.uniform(0.0, 2.0 * math.pi)
        xx = ss_rng.uniform(-1.55, 1.55)
        rr = ss_rng.uniform(0.88, 2.35)
        dvec = Vector((ss_rng.uniform(-0.22, 0.22), -math.cos(th), math.sin(th))).normalized()
        so = bpy.data.objects.new(f"Spray_Streak_{i:03d}", st_mesh)
        sc_xy = ss_rng.uniform(0.45, 1.05)
        sc_z = ss_rng.uniform(0.65, 1.55)
        so.scale = (sc_xy, sc_xy, sc_z)
        so.rotation_mode = "QUATERNION"
        so.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(dvec)
        vel = ss_rng.uniform(0.14, 0.30)
        p0 = Vector((xx, -math.cos(th) * rr, math.sin(th) * rr))
        for df in (-1, 0, 1):
            so.location = p0 + dvec * (vel * df)
            so.keyframe_insert("location", frame=456 + df)
        link_obj(so, col_fx)
        key_hide(so, [(435, 562)])

    # 45 incandescent white-orange ember/spark flecks streaking radially w/ motion blur (f=0570)
    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.0065, radius2=0.0012, depth=0.082, location=(0, 0, -50))
    spk_p = bpy.context.active_object
    spk_mesh_w = spk_p.data; spk_mesh_w.materials.append(mats["spark_white"]); set_smooth(spk_mesh_w, True)
    spk_mesh_a = spk_mesh_w.copy(); spk_mesh_a.materials.clear(); spk_mesh_a.materials.append(mats["spark_amber"])
    bpy.data.objects.remove(spk_p, do_unlink=True)
    sk_rng = random.Random(5700)
    for i in range(45):
        u_sp = sk_rng.uniform(0.0, 2.0 * math.pi)
        el = sk_rng.uniform(-0.75, 1.15)
        dvec = Vector((math.cos(el) * math.cos(u_sp), math.cos(el) * math.sin(u_sp) * 0.65, math.sin(el))).normalized()
        rr = sk_rng.uniform(0.55, 2.85)
        spk = bpy.data.objects.new(f"Flash_Spark_{i:02d}", spk_mesh_w if i % 2 == 0 else spk_mesh_a)
        sc_xy = sk_rng.uniform(0.50, 1.15)
        sc_z = sk_rng.uniform(0.55, 1.45)
        spk.scale = (sc_xy, sc_xy, sc_z)
        spk.rotation_mode = "QUATERNION"
        spk.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(dvec)
        vel = sk_rng.uniform(0.18, 0.38)
        p0 = Vector((0.0, 0.0, 0.05)) + dvec * rr
        for df in (-1, 0, 1):
            spk.location = p0 + dvec * (vel * df)
            spk.keyframe_insert("location", frame=570 + df)
        link_obj(spk, col_fx)
        key_hide(spk, [(558, 598)])

    # Tiny localized cyan-white adiabatic pinch flash core inside buckled center (f=0570 — NO blowout!)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.22, location=(0.0, -0.05, 0.06))
    fc_o = bpy.context.active_object; fc_o.name = "Flash_Core_Orb"
    fc_o.data.materials.append(mats["flash_core_orb"]); set_smooth(fc_o.data, True)
    set_fx_only_vis(fc_o); link_obj(fc_o, col_fx)
    key_hide(fc_o, [(562, 578)])

    b_rng = random.Random(777)
    for i in range(480):
        u = b_rng.uniform(0, 2 * math.pi)
        v_ang = math.acos(2 * b_rng.random() - 1)
        rr = max(0.50, b_rng.gauss(1.85, 0.88))
        mb = bpy.data.objects.new(f"Cav_Micro_{i:03d}", drop_mesh)
        sc = b_rng.uniform(0.004, 0.022)
        mb.scale = (sc, sc, sc)
        mb.location = (rr * math.sin(v_ang) * math.cos(u) * 1.32, rr * math.sin(v_ang) * math.sin(u), rr * math.cos(v_ang) * 0.82)
        link_obj(mb, col_cav)
        key_hide(mb, [(599, 690)])
    # 35 larger foreground DOF bokeh bubbles in front of vapor cloud (layered optical depth!)
    for i in range(35):
        fb = bpy.data.objects.new(f"Cav_FG_Bubble_{i:02d}", drop_mesh)
        sc = b_rng.uniform(0.018, 0.040)
        fb.scale = (sc, sc, sc)
        fb.location = (b_rng.uniform(-2.6, 2.6), b_rng.uniform(-4.4, -2.3), b_rng.uniform(-2.8, 2.8))
        link_obj(fb, col_cav)
        key_hide(fb, [(599, 690)])

    # 2 ultra-subtle feathered concentric pressure-ripple shockwave wisps (f=0624 — ZERO rigid torus!)
    for ri, (sz_r, r_mat, rot_r) in enumerate((
        (6.4, mats["shock_ripple_0"], (0.14, 0.08, -0.06)),
        (7.8, mats["shock_ripple_1"], (-0.10, -0.06, 0.08)),
    )):
        sr = make_uv_plane(f"Shock_Ripple_{ri}", sz_r, sz_r, r_mat, col_cav)
        sr.location = (0.0, 0.35 + ri * 0.35, -0.02)
        sr.rotation_euler = rot_r
        key_hide(sr, [(599, 690)])

    # 14 bespoke foreground motion-blurred dark carbon splinters per dynamic beat (456, 570, 624)
    fg_specs = [
        (-0.85, -2.55, 0.65, 0.44, 0.14, 0.014, -0.05, -0.10, 0.05, (0.4, 0.8, 0.2)),
        (1.10, -2.35, -0.58, 0.38, 0.19, 0.014, 0.06, -0.08, -0.05, (-0.6, 0.3, 1.1)),
        (0.18, -3.15, 0.92, 0.34, 0.11, 0.012, 0.02, -0.11, 0.07, (1.1, -0.4, 0.5)),
        (-1.42, -1.95, -0.82, 0.48, 0.16, 0.014, -0.07, -0.06, -0.06, (0.2, 1.2, -0.7)),
        (0.55, -2.05, 1.28, 0.36, 0.15, 0.013, 0.04, -0.07, 0.08, (-0.9, -0.3, 0.9)),
        (-0.42, -3.65, -0.72, 0.28, 0.09, 0.012, -0.03, -0.12, -0.06, (0.7, 0.5, -1.2)),
        (1.58, -1.85, 0.72, 0.32, 0.12, 0.013, 0.08, -0.06, 0.05, (-0.3, -1.0, 0.4)),
        (-0.12, -2.20, -1.35, 0.42, 0.14, 0.014, -0.01, -0.08, -0.09, (1.3, 0.2, 0.6)),
        (0.95, -2.90, 0.12, 0.24, 0.08, 0.011, 0.06, -0.09, 0.01, (0.5, -0.9, -0.3)),
        (-1.18, -2.75, 0.18, 0.30, 0.10, 0.012, -0.06, -0.09, 0.02, (-0.8, 0.6, 0.8)),
        (0.32, -1.75, -1.78, 0.34, 0.13, 0.013, 0.03, -0.06, -0.10, (0.9, -0.6, -0.5)),
        (-0.68, -1.85, 1.72, 0.36, 0.12, 0.013, -0.04, -0.06, 0.09, (-0.4, 0.9, 1.2)),
        (1.85, -1.60, -0.25, 0.28, 0.10, 0.012, 0.09, -0.05, -0.02, (0.6, -0.4, 0.7)),
        (-1.72, -1.55, 1.15, 0.30, 0.11, 0.012, -0.08, -0.05, 0.07, (-1.0, 0.3, -0.8)),
    ]
    for beat_tag, f_mid, vis_range, sign_v, seed_off, spread_s in (
        ("Spray", 456, [(435, 562)], -0.65, 3100, 0.92),
        ("Flash", 570, [(558, 598)], 1.00, 4200, 1.00),
        ("Cav", 624, [(599, 690)], 0.55, 5300, 1.28),
    ):
        for i, (x, y, z, ln, wd, th, vx, vy, vz, rot) in enumerate(fg_specs):
            sp = make_fg_splinter(f"FG_Splinter_{beat_tag}_{i:02d}", seed_off + i * 37, ln, wd, th, mats["carbon"], mats["cut_edge"], col_deb)
            for df in (-1, 0, 1):
                sp.location = (x * spread_s + vx * sign_v * df, y * spread_s + vy * sign_v * df, z * spread_s + vz * sign_v * df)
                sp.rotation_euler = (rot[0] + df * 0.14, rot[1] + df * 0.10, rot[2] - df * 0.12)
                sp.keyframe_insert("location", frame=f_mid + df)
                sp.keyframe_insert("rotation_euler", frame=f_mid + df)
            key_hide(sp, vis_range)

    # Import 4 distinct EmberGen OpenVDB frames if provided (NEVER packed into .blend!)
    if vdb_dir and os.path.isdir(vdb_dir):
        v_early = os.path.join(vdb_dir, "vdb_early.vdb")
        v_peak = os.path.join(vdb_dir, "vdb_peak.vdb")
        v_mid = os.path.join(vdb_dir, "vdb_mid.vdb")
        v_late = os.path.join(vdb_dir, "vdb_late.vdb")
        for vp in (v_early, v_peak, v_mid, v_late):
            assert os.path.exists(vp), f"Missing required VDB: {vp}"

        dg_e, fg_e, dr_e, fr_e = vdb_calib_for(v_early)
        dg_p, fg_p, dr_p, fr_p = vdb_calib_for(v_peak)
        dg_m, fg_m, dr_m, fr_m = vdb_calib_for(v_mid)
        dg_l, fg_l, dr_l, fr_l = vdb_calib_for(v_late)

        # f=0456 Water Slam / Implosion: vdb_early (upper) + vdb_mid (135 deg, 1.28x X, lower) — animated expansion/drift/fade!
        sp_u, sp_u_mat, sp_u_ctx = load_vdb_object("VDB_Spray_Upper", v_early, "spray", dg_e, None, dr_e, 1.0, col_fx, 4.4, (-6.0, 4.0, 12.0), stretch_x=1.18, z_anchor=-0.05, base_tuck=0.14)
        sp_l, sp_l_mat, sp_l_ctx = load_vdb_object("VDB_Spray_Lower", v_mid, "spray", dg_m, None, dr_m, 1.0, col_fx, 4.2, (186.0, -8.0, 135.0), stretch_x=1.28, z_anchor=0.10, loc_off=(0.10, 0.08, 0.0), scale_z_fac=0.82, base_tuck=0.14)
        animate_vdb_envelope(sp_u, sp_u_mat, sp_u_ctx, [
            (435, 0.28, (-4.0, -3.0, -8.0), (0.00, 0.00, -0.05), 0.00, 0.00),
            (442, 0.62, (-2.0, -1.5, -4.0), (0.00, 0.00, -0.02), 0.68, 0.78),
            (456, 1.00, (0.0, 0.0, 0.0), (0.00, 0.00, 0.00), 1.00, 1.00),
            (492, 1.12, (2.0, 2.0, 7.0), (-0.08, 0.04, 0.14), 0.92, 0.90),
            (532, 1.20, (4.0, 3.0, 14.0), (-0.14, 0.08, 0.28), 0.78, 0.72),
            (554, 1.24, (5.0, 4.0, 19.0), (-0.18, 0.10, 0.36), 0.65, 0.55),
            (564, 1.26, (6.0, 5.0, 22.0), (-0.20, 0.12, 0.42), 0.00, 0.00),
        ])
        animate_vdb_envelope(sp_l, sp_l_mat, sp_l_ctx, [
            (435, 0.28, (4.0, 3.0, 9.0), (0.00, 0.00, 0.05), 0.00, 0.00),
            (442, 0.62, (2.0, 1.5, 4.5), (0.00, 0.00, 0.02), 0.68, 0.78),
            (456, 1.00, (0.0, 0.0, 0.0), (0.00, 0.00, 0.00), 1.00, 1.00),
            (492, 1.12, (-2.0, -2.0, -8.0), (0.09, 0.05, -0.10), 0.92, 0.90),
            (532, 1.20, (-4.0, -3.0, -15.0), (0.15, 0.08, -0.18), 0.78, 0.72),
            (554, 1.24, (-5.0, -4.0, -20.0), (0.19, 0.11, -0.22), 0.65, 0.55),
            (564, 1.26, (-6.0, -5.0, -24.0), (0.22, 0.12, -0.26), 0.00, 0.00),
        ])
        key_hide(sp_u, [(435, 564)])
        key_hide(sp_l, [(435, 564)])

        # f=0570 Adiabatic Flash: vdb_peak (upper fire) + vdb_mid (140 deg, 1.28x X, lower) — animated ignition/cooling!
        fl_u, fl_u_mat, fl_u_ctx = load_vdb_object("VDB_Flash_Upper", v_peak, "flash", dg_p, fg_p, dr_p, fr_p, col_fx, 4.5, (-8.0, 5.0, 18.0), stretch_x=1.10, z_anchor=-0.12, base_tuck=0.12)
        fl_l, fl_l_mat, fl_l_ctx = load_vdb_object("VDB_Flash_Lower", v_mid, "flash_lower", dg_m, fg_m, dr_m, fr_m, col_fx, 4.1, (190.0, -8.0, 140.0), stretch_x=1.28, z_anchor=0.18, loc_off=(0.14, 0.10, 0.0), scale_z_fac=0.76, base_tuck=0.14)
        animate_vdb_envelope(fl_u, fl_u_mat, fl_u_ctx, [
            (556, 0.32, (0.0, 0.0, -10.0), (0.00, 0.00, 0.00), 0.00, 0.00),
            (562, 0.66, (0.0, 0.0, -5.0), (0.00, 0.00, 0.00), 0.62, 0.48),
            (564, 0.78, (0.0, 0.0, -3.5), (0.00, 0.00, 0.00), 0.78, 0.72),
            (570, 1.00, (0.0, 0.0, 0.0), (0.00, 0.00, 0.00), 1.00, 1.00),
            (578, 1.14, (2.0, -2.0, 6.0), (-0.06, 0.04, 0.12), 0.95, 0.52),
            (586, 1.25, (4.0, -3.0, 12.0), (-0.12, 0.08, 0.24), 0.78, 0.15),
            (590, 1.30, (5.0, -4.0, 15.0), (-0.15, 0.10, 0.30), 0.60, 0.00),
            (598, 1.38, (6.0, -5.0, 20.0), (-0.20, 0.14, 0.42), 0.00, 0.00),
        ])
        animate_vdb_envelope(fl_l, fl_l_mat, fl_l_ctx, [
            (556, 0.32, (0.0, 0.0, 10.0), (0.00, 0.00, 0.00), 0.00, 0.00),
            (562, 0.66, (0.0, 0.0, 5.0), (0.00, 0.00, 0.00), 0.62, 0.48),
            (564, 0.78, (0.0, 0.0, 3.5), (0.00, 0.00, 0.00), 0.78, 0.72),
            (570, 1.00, (0.0, 0.0, 0.0), (0.00, 0.00, 0.00), 1.00, 1.00),
            (578, 1.14, (-2.0, 2.0, -7.0), (0.06, 0.04, -0.06), 0.95, 0.52),
            (586, 1.25, (-4.0, 3.0, -13.0), (0.12, 0.08, -0.10), 0.78, 0.15),
            (590, 1.30, (-5.0, 4.0, -16.0), (0.15, 0.10, -0.12), 0.60, 0.00),
            (598, 1.38, (-6.0, 5.0, -21.0), (0.20, 0.14, -0.16), 0.00, 0.00),
        ])
        key_hide(fl_u, [(556, 598)])
        key_hide(fl_l, [(556, 598)])

        # f=0624 Cavitation Rebound: seamless Z-fade + wider lobes + mid-bridge — animated expansion/rise/fade!
        cv_u, cv_u_mat, cv_u_ctx = load_vdb_object("VDB_Cav_Upper", v_late, "cav", dg_l, fg_l, dr_l, fr_l, col_cav, 5.6, (-10.0, 6.0, 22.0), stretch_x=1.46, z_anchor=0.20, scale_z_fac=0.84, base_tuck=0.20)
        cv_l, cv_l_mat, cv_l_ctx = load_vdb_object("VDB_Cav_Lower", v_late, "cav", dg_l, fg_l, dr_l, fr_l, col_cav, 5.1, (192.0, -10.0, 128.0), stretch_x=1.58, z_anchor=-0.26, loc_off=(-0.18, 0.12, 0.0), scale_z_fac=0.72, base_tuck=0.20)
        cv_m, cv_m_mat, cv_m_ctx = load_vdb_object("VDB_Cav_Mid", v_late, "cav", dg_l, fg_l, dr_l, fr_l, col_cav, 5.4, (12.0, -8.0, 82.0), stretch_x=1.68, z_anchor=-0.04, loc_off=(0.06, 0.14, 0.0), scale_z_fac=0.50, base_tuck=0.24, d_scale=0.65)
        for cv_o, cv_mat, cv_ctx, rz_s, dx_s, dz_s in (
            (cv_u, cv_u_mat, cv_u_ctx, 1.0, -1.0, 1.0),
            (cv_l, cv_l_mat, cv_l_ctx, -1.1, 1.0, 0.50),
            (cv_m, cv_m_mat, cv_m_ctx, 1.35, 0.4, 0.78),
        ):
            animate_vdb_envelope(cv_o, cv_mat, cv_ctx, [
                (592, 0.42, (0.0, 0.0, -10.0 * rz_s), (0.00, 0.00, -0.04), 0.00, 0.00),
                (604, 0.74, (0.0, 0.0, -5.0 * rz_s), (0.00, 0.00, -0.02), 0.68, 0.72),
                (624, 1.00, (0.0, 0.0, 0.0), (0.00, 0.00, 0.00), 1.00, 1.00),
                (652, 1.16, (3.0, -2.0, 10.0 * rz_s), (0.10 * dx_s, 0.08, 0.24 * dz_s), 0.76, 0.68),
                (674, 1.28, (5.0, -4.0, 18.0 * rz_s), (0.18 * dx_s, 0.14, 0.44 * dz_s), 0.36, 0.28),
                (688, 1.35, (6.0, -5.0, 22.0 * rz_s), (0.22 * dx_s, 0.18, 0.56 * dz_s), 0.00, 0.00),
                (690, 1.36, (6.5, -5.5, 23.0 * rz_s), (0.24 * dx_s, 0.20, 0.60 * dz_s), 0.00, 0.00),
            ])
        key_hide(cv_u, [(592, 690)])
        key_hide(cv_l, [(592, 690)])
        key_hide(cv_m, [(592, 690)])
    else:
        print("WARN: --vdb-dir omitted; volumetric VFX beats will render empty!", flush=True)

    # ---- 3 FAST FEATHERED DIAGONAL OCEAN LIGHT SHAFTS (~0s Cycles overhead, ZERO world fog!) ----
    # Positive +Y rotation tilts top (+Z) toward upper-right (+X) -> shafts slant upper-right to lower-left!
    for gi, (gx, gy, gz, gw, gh, r_y, gmat) in enumerate((
        (0.55, 4.40, 2.25, 3.10, 14.5, 0.50, mats["godray_0"]),
        (-1.10, 5.10, 1.85, 2.45, 13.8, 0.44, mats["godray_1"]),
        (2.15, 3.60, 2.95, 2.15, 12.8, 0.56, mats["godray_2"]),
    )):
        gr = make_uv_plane(f"GodRay_Shaft_{gi}", gw, gh, gmat, col_env)
        gr.location = (gx, gy, gz)
        gr.rotation_euler = (0.0, r_y, -0.06 + gi * 0.05)
        key_hide(gr, [(0, 231), (292, 719)])

    # ---- 10:1 DhP0sJ3Bmkz LIGHTING RIG ----
    col_l = get_col("Lighting")

    def add_area(name, loc, target, energy, color, sx, sy, spread_deg=60.0):
        ld = bpy.data.lights.new(name, "AREA")
        ld.shape = "RECTANGLE"; ld.size = sx; ld.size_y = sy; ld.energy = energy; ld.color = color
        ld.spread = math.radians(spread_deg)
        lo = bpy.data.objects.new(name, ld); lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        link_obj(lo, col_l)
        return lo, ld

    key_o, key_d = add_area("Key_Overhead_Softbox", (3.2, -5.2, 7.2), (0.3, 0.0, 0.0), 1050.0, (0.76, 0.92, 1.0), 5.8, 2.4, 68.0)
    rim_o, rim_d = add_area("Rim_SilverBlue_Edge", (-4.8, 5.4, 4.2), (0.2, 0.0, 0.2), 2550.0, (0.58, 0.88, 1.0), 6.8, 0.9, 44.0)
    fill_o, fill_d = add_area("Fill_Abyss_Subtle", (5.0, -5.8, -3.5), (0.0, 0.0, 0.0), 140.0, (0.30, 0.64, 0.90), 5.0, 3.0, 95.0)
    # Cool blue recessed chamber light + faint amber lower practical (crisp depth layer separation!)
    int_c_o, int_c_d = add_area("Interior_Cool_Strip", (0.1, -0.35, 0.55), (0.0, 0.5, -0.3), 62.0, (0.26, 0.78, 1.0), 3.4, 0.30, 105.0)
    int_w_o, int_w_d = add_area("Interior_Amber_Low", (0.2, -0.25, -0.38), (0.0, 0.3, 0.1), 20.0, (1.0, 0.56, 0.16), 3.0, 0.22, 110.0)

    crack_ld = bpy.data.lights.new("Crack_Point", "POINT")
    crack_ld.energy = 0.0; crack_ld.color = (1.0, 0.28, 0.06); crack_ld.shadow_soft_size = 0.02
    crack_o = bpy.data.objects.new("Crack_Point", crack_ld); crack_o.location = (1.92, -0.90, 0.40)
    link_obj(crack_o, col_l); crack_o.parent = sub_root

    flash_ld = bpy.data.lights.new("Flash_Point", "POINT")
    flash_ld.energy = 0.0; flash_ld.color = (1.0, 0.62, 0.24); flash_ld.shadow_soft_size = 0.45
    flash_o = bpy.data.objects.new("Flash_Point", flash_ld); flash_o.location = (0.0, 0.0, 0.0)
    link_obj(flash_o, col_l)

    # Tight localized cyan-white pinch hotspot inside buckled center (f=0570 — NO blowout!)
    fc_ld = bpy.data.lights.new("Flash_Core_Point", "POINT")
    fc_ld.energy = 0.0; fc_ld.color = (0.76, 0.94, 1.0); fc_ld.shadow_soft_size = 0.10
    fc_lo = bpy.data.objects.new("Flash_Core_Point", fc_ld); fc_lo.location = (0.0, -0.08, 0.06)
    link_obj(fc_lo, col_l)

    # Asymmetric directional underwater caustic/god-ray beam kissing upper spray plume (f=0456)
    ray_ld = bpy.data.lights.new("Spray_GodRay", "SPOT")
    ray_ld.energy = 0.0; ray_ld.color = (0.34, 0.80, 1.0)
    ray_ld.spot_size = math.radians(36.0); ray_ld.spot_blend = 0.98; ray_ld.shadow_soft_size = 0.50
    ray_o = bpy.data.objects.new("Spray_GodRay", ray_ld); ray_o.location = (1.6, -1.8, 7.6)
    ray_o.rotation_euler = (Vector((-0.2, 0.0, -0.4)) - ray_o.location).to_track_quat("-Z", "Y").to_euler()
    link_obj(ray_o, col_l)

    for fi in (0, 36, 135, 252, 378, 434, 435, 456, 528, 554, 558, 563, 564, 566, 570, 574, 588, 602, 624, 719):
        dim = 1.0 - float(frames[fi]["flash_darken"]) * 0.90
        mac_dim = 0.65 if fi == 252 else 1.0
        bkl_dim = 0.30 if fi == 456 else 1.0
        if 558 <= fi <= 592:
            # Match POC #2 dramatic 10:1 cool titanium rim vs molten VDB core!
            key_d.energy = 420.0
            rim_d.energy = 1350.0
            fill_d.energy = 80.0
        elif 435 <= fi <= 562:
            # Slightly deeper ambient contrast on f=0456 so Spray_GodRay sculpts cloud roll-off!
            key_d.energy = 740.0 * dim
            rim_d.energy = 2300.0 * dim
            fill_d.energy = 85.0 * dim
        else:
            key_d.energy = 1050.0 * dim * mac_dim
            rim_d.energy = 2550.0 * dim
            fill_d.energy = 140.0 * dim * mac_dim
        if 435 <= fi <= 554:
            ray_ld.energy = 2100.0
        elif fi == 558:
            ray_ld.energy = 1050.0
        else:
            ray_ld.energy = 0.0
        fc_ld.energy = 420.0 if 566 <= fi <= 574 else 0.0
        int_c_d.energy = 62.0 * dim * bkl_dim if 204 <= fi <= 598 else 0.0
        int_w_d.energy = 20.0 * dim * bkl_dim if 204 <= fi <= 598 else 0.0
        fl_i = float(frames[fi]["flash_intensity"])
        if 558 <= fi <= 592:
            flash_ld.color = (1.0, 0.44, 0.12)
            flash_ld.shadow_soft_size = 0.70
            flash_ld.energy = fl_i * 2700.0  # Restrained — real VDB emission carries fire!
        elif 599 <= fi <= 690:
            flash_ld.color = (0.40, 0.80, 1.0)
            flash_ld.shadow_soft_size = 0.90
            flash_ld.energy = 180.0
        else:
            flash_ld.energy = fl_i * 2700.0
        flash_ld.keyframe_insert("color", frame=fi)
        cr_i = float(frames[fi]["crack_progress"]) if fi < 520 else 0.0
        if fi == 252:
            cr_i = 0.85
        crack_ld.energy = cr_i * 38.0
        for ld in (key_d, rim_d, fill_d, int_c_d, int_w_d, flash_ld, crack_ld, ray_ld, fc_ld):
            ld.keyframe_insert("energy", frame=fi)

    # ---- CAMERA (Locked to camera_timeline.json + documented tight pull-in for 4-6% side margins!) ----
    # Recorded in preflight.json so Stage 4 applies identically across all 720 frames.
    CAM_PULL_DIST = 0.97
    CAM_TGT_X_OFFSET = -0.05

    cam_d = bpy.data.cameras.new("MainCam")
    cam_d.sensor_fit = "VERTICAL"; cam_d.sensor_height = 36.0
    cam_d.clip_start = 0.05; cam_d.clip_end = 150.0
    cam_d.dof.use_dof = True
    cam_o = bpy.data.objects.new("MainCam", cam_d)
    link_obj(cam_o, get_col("Camera"))
    scene.camera = cam_o

    macro_pos = Vector((2.78, -2.55, 0.86))
    macro_tgt = Vector((1.88, -0.78, 0.30))
    macro_fov = 38.0
    crack_focus_world = Vector((1.92, -0.84, 0.42))

    for fi in sorted(set(list(range(0, 720, 6)) + [0, 36, 135, 228, 252, 276, 378, 456, 570, 598, 599, 624, 719])):
        fr = frames[fi]
        p_b, t_b, fov = t2b(fr["cam_pos"]), t2b(fr["cam_target"]), float(fr["fov"])
        w_mac = smoothstep(226, 248, fi) * (1.0 - smoothstep(262, 290, fi))
        # Uniform subtle pull-in on non-macro beats (smoothly disabled during f=252 macro!)
        t_adj = t_b + Vector((CAM_TGT_X_OFFSET * (1.0 - w_mac), 0.0, 0.0))
        p_adj = t_adj + (p_b - t_b) * lerp(CAM_PULL_DIST, 1.0, w_mac)
        if w_mac > 0.001:
            p_adj = p_adj.lerp(macro_pos, w_mac)
            t_adj = t_adj.lerp(macro_tgt, w_mac)
            fov = lerp(fov, macro_fov, w_mac)
        cam_o.location = p_adj
        cam_o.rotation_euler = (t_adj - p_adj).normalized().to_track_quat("-Z", "Y").to_euler()
        cam_d.lens = 18.0 / math.tan(math.radians(fov) * 0.5)
        cam_d.dof.focus_distance = (crack_focus_world - p_adj).length if w_mac > 0.4 else (t_adj - p_adj).length
        cam_d.dof.aperture_fstop = lerp(4.2, 2.0, w_mac)
        cam_o.keyframe_insert("location", frame=fi); cam_o.keyframe_insert("rotation_euler", frame=fi)
        cam_d.keyframe_insert("lens", frame=fi)
        cam_d.dof.keyframe_insert("focus_distance", frame=fi); cam_d.dof.keyframe_insert("aperture_fstop", frame=fi)
    set_interp(cam_o, "location", "LINEAR"); set_interp(cam_o, "rotation_euler", "LINEAR")

    # ---- 10 ULTRA-SOFT CAMERA-RELATIVE FOREGROUND DOF BOKEH MOTES (varied sizes + periodic drift!) ----
    # Delicate low-opacity dust (NO polka dots!) with sin/cos loop-periodic drift across f=0..719.
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(0, 0, -50))
    bk_p = bpy.context.active_object
    bk_mesh = bk_p.data; bk_mesh.materials.append(mats["bokeh_mote"]); set_smooth(bk_mesh, True)
    bpy.data.objects.remove(bk_p, do_unlink=True)
    bokeh_specs = [
        (-0.17, 0.38, 1.52, 0.024, 0.038, 0.026, 0.0, 1),
        (0.19, 0.46, 1.84, 0.068, -0.032, 0.042, 0.8, 1),
        (-0.04, 0.51, 2.08, 0.088, 0.048, -0.022, 1.7, 1),
        (0.10, 0.27, 1.44, 0.034, -0.028, 0.030, 2.6, -1),
        (-0.21, 0.31, 1.73, 0.052, 0.035, 0.018, 3.5, 1),
        (0.15, -0.34, 1.58, 0.076, -0.040, 0.034, 4.3, -1),
        (-0.13, -0.45, 1.91, 0.041, 0.030, -0.028, 5.1, 1),
        (0.06, -0.48, 2.02, 0.082, -0.034, 0.024, 0.4, -1),
        (-0.09, -0.26, 1.46, 0.022, 0.024, 0.020, 1.9, 1),
        (0.22, -0.29, 1.77, 0.060, -0.036, -0.024, 2.9, -1),
    ]
    bokeh_objs = []
    bokeh_kfs = sorted(set(list(range(0, 720, 12)) + [0, 180, 360, 540, 719]))
    for bi, (ux, vy, dist_b, sc_b, ax_d, ay_d, ph_b, dir_s) in enumerate(bokeh_specs):
        bm_o = bpy.data.objects.new(f"Bokeh_Mote_{bi:02d}", bk_mesh)
        bm_o.scale = (sc_b, sc_b, sc_b)
        bx0, by0, bz0 = ux * dist_b, vy * dist_b, -dist_b
        for fi in bokeh_kfs:
            ang = dir_s * (2.0 * math.pi * fi / 720.0) + ph_b
            bm_o.location = (
                bx0 + math.sin(ang) * ax_d,
                by0 + (math.cos(ang) - math.cos(ph_b)) * ay_d + math.sin(ang * 2.0) * ay_d * 0.25,
                bz0 + math.cos(ang) * 0.05,
            )
            bm_o.keyframe_insert("location", frame=fi)
        set_interp(bm_o, "location", "LINEAR")
        set_fx_only_vis(bm_o)
        link_obj(bm_o, col_env)
        bm_o.parent = cam_o
        key_hide(bm_o, [(0, 231), (292, 719)])
        bokeh_objs.append(bm_o)

    # ---- STAGE 1 PREFLIGHT MATH ASSERTS (true shroud -3.48 .. bow +3.12 extremes!) ----
    print("=== STAGE 1 PREFLIGHT MATH ===")
    corners = [
        Vector((-3.48, 0.0, 0.0)), Vector((-3.48, 0.0, 0.42)), Vector((-3.48, 0.0, -0.42)),
        Vector((3.12, 0.0, 0.0)), Vector((3.12, 0.0, 0.42)), Vector((3.12, 0.0, -0.42)),
        Vector((0.0, -1.05, 1.1)), Vector((0.0, 1.05, -1.1)),
    ]
    report = {
        "bolts": bolt_count,
        "cam_pull_dist": CAM_PULL_DIST,
        "cam_tgt_x_offset": CAM_TGT_X_OFFSET,
        "carbon_uv_scale": [8.5, 13.0, 1.0],
        "checks": {},
    }
    deps = bpy.context.evaluated_depsgraph_get()
    for fi in (0, 36, 135, 252, 378, 456, 570, 624, 719):
        scene.frame_set(fi); bpy.context.view_layer.update()
        cam_ev = cam_o.evaluated_get(deps)
        us, vs = [], []
        for c in corners:
            ndc = world_to_camera_view(scene, cam_ev, sub_root.matrix_world @ c)
            us.append(ndc.x); vs.append(1.0 - ndc.y)
        mu, xu, mv, xv = min(us), max(us), min(vs), max(vs)
        print(f"PREFLIGHT f={fi:03d} (t={fi/30.0:5.2f}s) u=[{mu:.3f},{xu:.3f}] w={xu-mu:.3f} v=[{mv:.3f},{xv:.3f}] lens={cam_d.lens:.1f}mm f/{cam_d.dof.aperture_fstop:.1f}")
        report["checks"][str(fi)] = {"minU": round(mu, 3), "maxU": round(xu, 3), "minV": round(mv, 3), "maxV": round(xv, 3)}
        if fi != 252:
            assert 0.04 <= mu < 0.96 and 0.04 < xu <= 0.96, f"Frame {fi} X clipped/tight: u=[{mu:.3f},{xu:.3f}]"
            assert 0.15 < mv < 0.85 and 0.15 < xv < 0.85, f"Frame {fi} Y clipped: v=[{mv:.3f},{xv:.3f}]"
    scene.frame_set(0); bpy.context.view_layer.update(); p0 = cam_o.location.copy()
    scene.frame_set(719); bpy.context.view_layer.update(); p1 = cam_o.location.copy()
    loop_delta = (p0 - p1).length
    print(f"LOOP_PARITY |cam(0)-cam(719)| = {loop_delta:.4f}m BOLTS={bolt_count}")
    assert loop_delta < 0.03, f"Loop mismatch: {loop_delta:.4f}m"
    assert bolt_count == 48

    # Verify bokeh mote drift & loop parity
    scene.frame_set(0); bpy.context.view_layer.update(); b0 = bokeh_objs[0].location.copy()
    scene.frame_set(180); bpy.context.view_layer.update(); b180 = bokeh_objs[0].location.copy()
    scene.frame_set(719); bpy.context.view_layer.update(); b719 = bokeh_objs[0].location.copy()
    b_drift = (b180 - b0).length
    b_loop = (b719 - b0).length
    print(f"BOKEH_CHECK drift(0->180)={b_drift:.4f}m loop(0->719)={b_loop:.5f}m")
    assert b_drift > 0.03, f"Bokeh mote did not drift: {b_drift:.4f}m"
    assert b_loop < 0.005, f"Bokeh mote loop mismatch: {b_loop:.5f}m"

    # Verify VDB animated envelopes hit exact 1.00 on hero frames and 0.00 at endpoints/cool-down!
    if vdb_dir and os.path.isdir(vdb_dir):
        vdb_checks = [
            ("VDB_Spray_Upper", [(435, 0.0, 0.0), (456, 1.0, 1.0), (564, 0.0, 0.0)]),
            ("VDB_Spray_Lower", [(435, 0.0, 0.0), (456, 1.0, 1.0), (564, 0.0, 0.0)]),
            ("VDB_Flash_Upper", [(556, 0.0, 0.0), (570, 1.0, 1.0), (590, 0.60, 0.0), (598, 0.0, 0.0)]),
            ("VDB_Flash_Lower", [(556, 0.0, 0.0), (570, 1.0, 1.0), (590, 0.60, 0.0), (598, 0.0, 0.0)]),
            ("VDB_Cav_Upper", [(592, 0.0, 0.0), (624, 1.0, 1.0), (688, 0.0, 0.0), (690, 0.0, 0.0)]),
            ("VDB_Cav_Lower", [(592, 0.0, 0.0), (624, 1.0, 1.0), (688, 0.0, 0.0), (690, 0.0, 0.0)]),
            ("VDB_Cav_Mid", [(592, 0.0, 0.0), (624, 1.0, 1.0), (688, 0.0, 0.0), (690, 0.0, 0.0)]),
        ]
        for vname, pts in vdb_checks:
            vo = bpy.data.objects[vname]
            nt_v = vo.data.materials[0].node_tree
            for fi, want_d, want_e in pts:
                scene.frame_set(fi); bpy.context.view_layer.update()
                got_d = nt_v.nodes["Anim_Density_Mult"].outputs[0].default_value
                got_e = nt_v.nodes["Anim_Emission_Mult"].outputs[0].default_value
                assert abs(got_d - want_d) < 1e-3 and abs(got_e - want_e) < 1e-3, (
                    f"VDB envelope fail {vname} f={fi}: got ({got_d:.3f},{got_e:.3f}) want ({want_d:.3f},{want_e:.3f})"
                )
        print("VDB_ENVELOPE_CHECK OK (7/7 VDBs animated smoothly; hero=1.00, ends=0.00, flash_cool@590=0.00)")
        report["vdb_animated"] = True

    report["bokeh_drift_m"] = round(b_drift, 4)
    report["bokeh_loop_m"] = round(b_loop, 5)
    report["loop_delta_m"] = round(loop_delta, 4)
    with open(os.path.join(out_dir, "preflight.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    if do_pack:
        blend_path = os.path.join(out_dir, "scene.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        print(f"SAVED_PACKED_BLEND {blend_path} bytes={os.path.getsize(blend_path)}")


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", default="")
    ap.add_argument("--tex", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--vdb-dir", default="")
    ap.add_argument("--pack", action="store_true")
    return ap.parse_args(argv)


if __name__ == "__main__":
    a = parse_args()
    build_scene(a.assets, a.tex, a.out, do_pack=a.pack, vdb_dir=a.vdb_dir)
