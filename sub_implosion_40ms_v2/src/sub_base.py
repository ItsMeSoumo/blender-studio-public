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

    mats["lbl_depth"] = make_label_mat("Mat_Lbl_Depth", "lbl_depth_3800.png", 2.2)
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
        # V2 Bright Ocean Spray: crisp luminous cyan-white aerated vapor w/ sculpted slate shadow crevices!
        pv.inputs["Color"].default_value = (0.48, 0.78, 0.90, 1.0)
        pv.inputs["Absorption Color"].default_value = (0.04, 0.14, 0.24, 1.0)
        pv.inputs["Anisotropy"].default_value = 0.52
        pw_d = nt.nodes.new("ShaderNodeMath"); pw_d.operation = "POWER"; pw_d.inputs[1].default_value = 1.45
        nt.links.new(norm_d, pw_d.inputs[0])
        mul_d = nt.nodes.new("ShaderNodeMath"); mul_d.operation = "MULTIPLY"; mul_d.inputs[1].default_value = 3.25 * d_scale
        nt.links.new(pw_d.outputs["Value"], mul_d.inputs[0])
        nt.links.new(mul_d.outputs["Value"], pv.inputs["Density"])
        sep_wp = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Position"], sep_wp.inputs["Vector"])
        top_rm = nt.nodes.new("ShaderNodeMapRange"); top_rm.clamp = True
        top_rm.inputs["From Min"].default_value = -1.8
        top_rm.inputs["From Max"].default_value = 2.8
        top_rm.inputs["To Min"].default_value = 0.04
        top_rm.inputs["To Max"].default_value = 0.22
        nt.links.new(sep_wp.outputs["Z"], top_rm.inputs["Value"])
        pv.inputs["Emission Color"].default_value = (0.42, 0.84, 0.98, 1.0)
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
        # V2 Bright Ocean Cavitation: luminous milky-cyan billowing vapor + subtle warm core echo!
        pv.inputs["Color"].default_value = (0.56, 0.86, 0.96, 1.0)
        pv.inputs["Absorption Color"].default_value = (0.04, 0.16, 0.26, 1.0)
        pv.inputs["Anisotropy"].default_value = 0.46
        pw_d = nt.nodes.new("ShaderNodeMath"); pw_d.operation = "POWER"; pw_d.inputs[1].default_value = 1.32
        nt.links.new(norm_d, pw_d.inputs[0])
        mul_d = nt.nodes.new("ShaderNodeMath"); mul_d.operation = "MULTIPLY"; mul_d.inputs[1].default_value = 2.15 * d_scale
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


