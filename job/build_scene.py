"""build_scene.py : Ultra-realistic macro trimmer v4 scene (1 BU = 1 mm, Z up, +Y forward).
Fixes v3b visual faults: obsidian-teal/amber dark studio + feathered bokeh orbs, real organic skin PBR
(zero diamond grid), plump rounded cosine-bell climax folds + glistening surgical bite fissure,
glossy jet-espresso curved hair, left-flank camera sightline corridor, sleek sapphire Fresnel comb rim,
non-blown honed DLC cutter bevel, exposed vivid anatomical cutaway strata & recessed bulbs.
"""
import math, os, random
import bpy, bmesh
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")

# -------------------- EXACT PHYSICAL ENVELOPE (1 BU = 1 mm) --------------------
PITCH          = 2.00     # mm center-to-center tooth spacing
N_COMB         = 19       # stationary bottom comb (-18..+18)
N_CUT          = 17       # moving top cutter (-16..+16)
COMB_TW        = 0.88     # comb tooth width (gap = 1.12 mm)
CUT_TW         = 0.84     # cutter tooth width
COMB_Z0        = 0.02     # skims flush above flat skin Z=0
COMB_Z1        = 1.05     # comb thickness
CUT_Z0         = 1.07     # razor face 0.02 mm above comb top
CUT_Z1         = 1.85     # cutter tooth thickness
COMB_TIP_Y     = 12.00    # blunt comb outer tips (local to Trimmer_Root)
COMB_GUL_Y     = 4.40     # comb gullet
CUT_TIP_SAFE_Y = 11.50    # 0.50 mm safe factory setback
CUT_GUL_Y      = 4.80     # cutter gullet
CUT_BACK_Y     = -5.50    # cutter spine back

HERO_FOLD_GAPS = (-1, 1, 3, 5)
SIDE_FOLD_GAPS = (-7, -5, -3, 7, 9)
ALL_FOLD_GAPS  = SIDE_FOLD_GAPS[:3] + HERO_FOLD_GAPS + SIDE_FOLD_GAPS[3:]

# -------------------- NODE DSL HELPERS --------------------
def _rgba(v):
    if isinstance(v, (tuple, list)) and len(v) == 3:
        return (v[0], v[1], v[2], 1.0)
    return v

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def get_col(name, parent=None):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c

def link_obj(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj

def load_img(filename, colorspace="Non-Color"):
    path = os.path.join(ASSETS, filename)
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = colorspace
    try:
        img.pack()
    except Exception:
        pass
    return img

def set_smooth(obj, angle_deg=36):
    me = obj.data
    for p in me.polygons:
        p.use_smooth = True
    mod = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT")
    mod.split_angle = math.radians(angle_deg)
    mod.use_edge_angle = True

def new_mesh_obj(name, bm, col, mat=None, smooth_deg=None):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    link_obj(obj, col)
    if mat:
        obj.data.materials.append(mat)
    if smooth_deg is not None:
        set_smooth(obj, smooth_deg)
    return obj

def _smoothstep(a, b, x):
    if b == a:
        return 1.0 if x >= b else 0.0
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)

# -------------------- PROCEDURAL + CC0 PBR MATERIALS --------------------
def build_materials():
    mats = {}

    img_brush   = load_img("steel_brush.png", "Non-Color")
    img_knurl   = load_img("knurl_bump.png", "Non-Color")
    img_oil     = load_img("oil_mask.png", "Non-Color")
    img_sk_col  = load_img("skin_col_v4.png", "sRGB")
    img_sk_rgh  = load_img("skin_rough_v4.png", "Non-Color")
    img_sk_nor  = load_img("skin_nor_v4.png", "Non-Color")
    img_wd_d    = load_img("walnut_diff.jpg", "sRGB")
    img_wd_r    = load_img("walnut_rough.jpg", "Non-Color")
    img_wd_n    = load_img("walnut_nor.jpg", "Non-Color")

    def make_mat(name, view_rgba):
        m = bpy.data.materials.new(name)
        m.diffuse_color = view_rgba
        m.metallic = 0.0
        m.roughness = 0.60
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (900, 0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (550, 0)
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return m, nt, bsdf, out

    def tex_box(nt, img, scale=(1, 1, 1), loc=(-650, 0)):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.location = (loc[0] - 420, loc[1])
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.location = (loc[0] - 220, loc[1])
        mp.inputs["Scale"].default_value = scale
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.location = loc
        tx.image = img
        tx.projection = 'BOX'
        tx.projection_blend = 0.15
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
        return tc, tx

    # 1. Brushed Chrome/Titanium Comb Blade + sleek integrated cyan Fresnel tip glow
    m, nt, bsdf, _ = make_mat("Mat_CombChrome", (0.84, 0.87, 0.90, 1.0))
    tc, tx_b = tex_box(nt, img_brush, (0.14, 0.14, 0.14), (-450, 220))
    _, tx_o = tex_box(nt, img_oil, (0.09, 0.09, 0.09), (-450, -80))
    bsdf.inputs["Base Color"].default_value = (0.84, 0.86, 0.89, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    if "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = 0.55
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.0; mr_r.inputs["From Max"].default_value = 1.0
    mr_r.inputs["To Min"].default_value = 0.14; mr_r.inputs["To Max"].default_value = 0.30
    nt.links.new(tx_b.outputs["Color"], mr_r.inputs["Value"])
    # Clipper oil patch makes small areas slightly silkier & clearer
    mix_r = nt.nodes.new("ShaderNodeMix"); mix_r.data_type = 'FLOAT'
    mix_r.inputs["B"].default_value = 0.11
    nt.links.new(tx_o.outputs["Color"], mix_r.inputs["Factor"])
    nt.links.new(mr_r.outputs["Result"], mix_r.inputs["A"])
    nt.links.new(mix_r.outputs["Result"], bsdf.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.045; bump.inputs["Distance"].default_value = 0.03
    nt.links.new(tx_b.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if "Coat Weight" in bsdf.inputs:
        nt.links.new(tx_o.outputs["Color"], bsdf.inputs["Coat Weight"])
        bsdf.inputs["Coat Roughness"].default_value = 0.12
    # Sleek razor-thin sapphire Fresnel guard rim glow (NO baby-blue toothpaste cap!)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    mr_tip = nt.nodes.new("ShaderNodeMapRange"); mr_tip.clamp = True
    mr_tip.inputs["From Min"].default_value = 11.55; mr_tip.inputs["From Max"].default_value = 11.99
    mr_tip.inputs["To Min"].default_value = 0.0; mr_tip.inputs["To Max"].default_value = 1.0
    nt.links.new(sep.outputs["Y"], mr_tip.inputs["Value"])
    v_guard = nt.nodes.new("ShaderNodeValue"); v_guard.name = "GuardGlowAmt"; v_guard.outputs[0].default_value = 0.0
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    m_fres = nt.nodes.new("ShaderNodeMath"); m_fres.operation = 'POWER'
    nt.links.new(lw.outputs["Facing"], m_fres.inputs[0]); m_fres.inputs[1].default_value = 2.6
    m_g1 = nt.nodes.new("ShaderNodeMath"); m_g1.operation = 'MULTIPLY'
    nt.links.new(mr_tip.outputs["Result"], m_g1.inputs[0]); nt.links.new(m_fres.outputs["Value"], m_g1.inputs[1])
    m_g2 = nt.nodes.new("ShaderNodeMath"); m_g2.operation = 'MULTIPLY'
    nt.links.new(m_g1.outputs["Value"], m_g2.inputs[0]); nt.links.new(v_guard.outputs[0], m_g2.inputs[1])
    m_g3 = nt.nodes.new("ShaderNodeMath"); m_g3.operation = 'MULTIPLY'
    nt.links.new(m_g2.outputs["Value"], m_g3.inputs[0]); m_g3.inputs[1].default_value = 1.65
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (0.0, 0.42, 1.0, 1.0)
        nt.links.new(m_g3.outputs["Value"], bsdf.inputs["Emission Strength"])
    mats["steel_comb"] = m

    # 2. Dark Black-DLC Ground Steel Cutter Blade + controlled honed bevel (NO blinding white triangle!)
    m, nt, bsdf, _ = make_mat("Mat_CutterDLC", (0.12, 0.14, 0.18, 1.0))
    tc, tx_b = tex_box(nt, img_brush, (0.18, 0.18, 0.18), (-450, 220))
    _, tx_o = tex_box(nt, img_oil, (0.10, 0.10, 0.10), (-450, -80))
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    mr_bev = nt.nodes.new("ShaderNodeMapRange"); mr_bev.clamp = True
    mr_bev.inputs["From Min"].default_value = 11.05; mr_bev.inputs["From Max"].default_value = 11.46
    mr_bev.inputs["To Min"].default_value = 0.0; mr_bev.inputs["To Max"].default_value = 1.0
    nt.links.new(sep.outputs["Y"], mr_bev.inputs["Value"])
    mix_col = nt.nodes.new("ShaderNodeMix"); mix_col.data_type = 'RGBA'
    mix_col.inputs["A"].default_value = (0.072, 0.082, 0.104, 1.0)
    mix_col.inputs["B"].default_value = (0.24, 0.27, 0.32, 1.0)
    nt.links.new(mr_bev.outputs["Result"], mix_col.inputs["Factor"])
    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.96
    if "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = 0.56
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["To Min"].default_value = 0.21; mr_r.inputs["To Max"].default_value = 0.34
    nt.links.new(tx_b.outputs["Color"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.055; bump.inputs["Distance"].default_value = 0.025
    nt.links.new(tx_b.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if "Coat Weight" in bsdf.inputs:
        nt.links.new(tx_o.outputs["Color"], bsdf.inputs["Coat Weight"])
        bsdf.inputs["Coat Roughness"].default_value = 0.14
    v_red = nt.nodes.new("ShaderNodeValue"); v_red.name = "DangerAmt"; v_red.outputs[0].default_value = 0.0
    v_emit = nt.nodes.new("ShaderNodeValue"); v_emit.name = "CutterGlowAmt"; v_emit.outputs[0].default_value = 0.0
    mix_ec = nt.nodes.new("ShaderNodeMix"); mix_ec.data_type = 'RGBA'
    mix_ec.inputs["A"].default_value = (0.012, 0.72, 0.16, 1.0)
    mix_ec.inputs["B"].default_value = (1.0, 0.010, 0.006, 1.0)
    nt.links.new(v_red.outputs[0], mix_ec.inputs["Factor"])
    mr_ey = nt.nodes.new("ShaderNodeMapRange"); mr_ey.clamp = True
    mr_ey.inputs["From Min"].default_value = 11.34; mr_ey.inputs["From Max"].default_value = 11.49
    mr_ey.inputs["To Min"].default_value = 0.0; mr_ey.inputs["To Max"].default_value = 1.0
    nt.links.new(sep.outputs["Y"], mr_ey.inputs["Value"])
    m_es1 = nt.nodes.new("ShaderNodeMath"); m_es1.operation = 'MULTIPLY'
    nt.links.new(mr_ey.outputs["Result"], m_es1.inputs[0]); nt.links.new(v_emit.outputs[0], m_es1.inputs[1])
    m_es2 = nt.nodes.new("ShaderNodeMath"); m_es2.operation = 'MULTIPLY'
    nt.links.new(m_es1.outputs["Value"], m_es2.inputs[0]); m_es2.inputs[1].default_value = 2.1
    if "Emission Color" in bsdf.inputs:
        nt.links.new(mix_ec.outputs["Result"], bsdf.inputs["Emission Color"])
        nt.links.new(m_es2.outputs["Value"], bsdf.inputs["Emission Strength"])
    mats["steel_cutter"] = m

    # 3. Champagne Brushed Gold/Brass Skeleton Collar & Accent Rings
    m, nt, bsdf, _ = make_mat("Mat_BrushedGold", (0.76, 0.56, 0.26, 1.0))
    _, tx_b = tex_box(nt, img_brush, (0.12, 0.12, 0.12), (-450, 100))
    bsdf.inputs["Base Color"].default_value = (0.78, 0.57, 0.25, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    mr_r = nt.nodes.new("ShaderNodeMapRange"); mr_r.inputs["To Min"].default_value = 0.20; mr_r.inputs["To Max"].default_value = 0.36
    nt.links.new(tx_b.outputs["Color"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.04; bump.inputs["Distance"].default_value = 0.03
    nt.links.new(tx_b.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["gold"] = m

    # 4. Dark Gunmetal Skeleton Bracket / Yoke
    m, nt, bsdf, _ = make_mat("Mat_Gunmetal", (0.20, 0.22, 0.26, 1.0))
    _, tx_b = tex_box(nt, img_brush, (0.12, 0.12, 0.12), (-450, 100))
    bsdf.inputs["Base Color"].default_value = (0.16, 0.18, 0.21, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.92
    mr_r = nt.nodes.new("ShaderNodeMapRange"); mr_r.inputs["To Min"].default_value = 0.24; mr_r.inputs["To Max"].default_value = 0.42
    nt.links.new(tx_b.outputs["Color"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.05; bump.inputs["Distance"].default_value = 0.03
    nt.links.new(tx_b.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["steel_dark"] = m

    # 5. Machined Stainless Mounting Screws
    m, nt, bsdf, _ = make_mat("Mat_Screw", (0.80, 0.82, 0.86, 1.0))
    _, tx_b = tex_box(nt, img_brush, (0.25, 0.25, 0.25), (-450, 100))
    bsdf.inputs["Base Color"].default_value = (0.82, 0.84, 0.87, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    mr_r = nt.nodes.new("ShaderNodeMapRange"); mr_r.inputs["To Min"].default_value = 0.14; mr_r.inputs["To Max"].default_value = 0.28
    nt.links.new(tx_b.outputs["Color"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    mats["screw"] = m

    # 6. Knurled Matte-Black Anodized Aluminum Handle
    m, nt, bsdf, _ = make_mat("Mat_BodyKnurl", (0.14, 0.15, 0.17, 1.0))
    _, tx_k = tex_box(nt, img_knurl, (0.055, 0.055, 0.055), (-450, 100))
    bsdf.inputs["Base Color"].default_value = (0.065, 0.070, 0.080, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.82
    mr_r = nt.nodes.new("ShaderNodeMapRange"); mr_r.inputs["To Min"].default_value = 0.28; mr_r.inputs["To Max"].default_value = 0.56
    nt.links.new(tx_k.outputs["Color"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.38; bump.inputs["Distance"].default_value = 0.12
    nt.links.new(tx_k.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["body"] = m

    # 7. Real Organic Anatomical Epidermis Skin (irregular dermatoglyphics + pores + surgical bite fissure!)
    m, nt, bsdf, _ = make_mat("Mat_SkinTop", (0.72, 0.45, 0.34, 1.0))
    _, tx_sc = tex_box(nt, img_sk_col, (0.22, 0.22, 0.22), (-760, 320))
    _, tx_sr = tex_box(nt, img_sk_rgh, (0.22, 0.22, 0.22), (-760,  60))
    _, tx_sn = tex_box(nt, img_sk_nor, (0.22, 0.22, 0.22), (-760, -200))
    hsv_sk = nt.nodes.new("ShaderNodeHueSaturation")
    hsv_sk.inputs["Saturation"].default_value = 1.12
    hsv_sk.inputs["Value"].default_value = 0.84
    nt.links.new(tx_sc.outputs["Color"], hsv_sk.inputs["Color"])

    geom = nt.nodes.new("ShaderNodeNewGeometry"); geom.location = (-1350, -420)
    halo_sum = None
    cut_sum = None
    for idx, gx in enumerate(HERO_FOLD_GAPS):
        vn = nt.nodes.new("ShaderNodeValue"); vn.name = f"Nick_{idx}"; vn.outputs[0].default_value = 0.0
        dist = nt.nodes.new("ShaderNodeVectorMath"); dist.operation = 'DISTANCE'
        dist.inputs[1].default_value = (float(gx), 12.56, 0.78)
        nt.links.new(geom.outputs["Position"], dist.inputs[0])
        mr_d = nt.nodes.new("ShaderNodeMapRange"); mr_d.clamp = True
        mr_d.inputs["From Min"].default_value = 0.0; mr_d.inputs["From Max"].default_value = 0.50
        mr_d.inputs["To Min"].default_value = 1.0; mr_d.inputs["To Max"].default_value = 0.0
        nt.links.new(dist.outputs["Value"], mr_d.inputs["Value"])
        mul_h = nt.nodes.new("ShaderNodeMath"); mul_h.operation = 'MULTIPLY'
        nt.links.new(mr_d.outputs["Result"], mul_h.inputs[0]); nt.links.new(vn.outputs[0], mul_h.inputs[1])
        if halo_sum is None:
            halo_sum = mul_h.outputs["Value"]
        else:
            mx_h = nt.nodes.new("ShaderNodeMath"); mx_h.operation = 'MAXIMUM'
            nt.links.new(halo_sum, mx_h.inputs[0]); nt.links.new(mul_h.outputs["Value"], mx_h.inputs[1])
            halo_sum = mx_h.outputs["Value"]

        sub_c = nt.nodes.new("ShaderNodeVectorMath"); sub_c.operation = 'SUBTRACT'
        nt.links.new(geom.outputs["Position"], sub_c.inputs[0])
        sub_c.inputs[1].default_value = (float(gx), 12.52, 0.76)
        scl_c = nt.nodes.new("ShaderNodeVectorMath"); scl_c.operation = 'MULTIPLY'
        scl_c.inputs[1].default_value = (0.62, 2.30, 2.60)
        nt.links.new(sub_c.outputs["Vector"], scl_c.inputs[0])
        len_c = nt.nodes.new("ShaderNodeVectorMath"); len_c.operation = 'LENGTH'
        nt.links.new(scl_c.outputs["Vector"], len_c.inputs[0])
        mr_c = nt.nodes.new("ShaderNodeMapRange"); mr_c.clamp = True
        mr_c.inputs["From Min"].default_value = 0.08; mr_c.inputs["From Max"].default_value = 0.28
        mr_c.inputs["To Min"].default_value = 1.0; mr_c.inputs["To Max"].default_value = 0.0
        nt.links.new(len_c.outputs["Value"], mr_c.inputs["Value"])
        mul_c = nt.nodes.new("ShaderNodeMath"); mul_c.operation = 'MULTIPLY'
        nt.links.new(mr_c.outputs["Result"], mul_c.inputs[0]); nt.links.new(vn.outputs[0], mul_c.inputs[1])
        if cut_sum is None:
            cut_sum = mul_c.outputs["Value"]
        else:
            mx_c = nt.nodes.new("ShaderNodeMath"); mx_c.operation = 'MAXIMUM'
            nt.links.new(cut_sum, mx_c.inputs[0]); nt.links.new(mul_c.outputs["Value"], mx_c.inputs[1])
            cut_sum = mx_c.outputs["Value"]

    mix_bl = nt.nodes.new("ShaderNodeMix"); mix_bl.data_type = 'RGBA'
    mix_bl.inputs["B"].default_value = (0.46, 0.024, 0.018, 1.0)
    nt.links.new(halo_sum, mix_bl.inputs["Factor"])
    nt.links.new(hsv_sk.outputs["Color"], mix_bl.inputs["A"])

    mix_cut = nt.nodes.new("ShaderNodeMix"); mix_cut.data_type = 'RGBA'
    mix_cut.inputs["B"].default_value = (0.14, 0.003, 0.003, 1.0)
    nt.links.new(cut_sum, mix_cut.inputs["Factor"])
    nt.links.new(mix_bl.outputs["Result"], mix_cut.inputs["A"])
    nt.links.new(mix_cut.outputs["Result"], bsdf.inputs["Base Color"])

    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.40
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.30, 0.14)
        bsdf.inputs["Subsurface Scale"].default_value = 0.55
    mix_sr = nt.nodes.new("ShaderNodeMix"); mix_sr.data_type = 'FLOAT'
    mix_sr.inputs["B"].default_value = 0.06
    nt.links.new(cut_sum, mix_sr.inputs["Factor"])
    nt.links.new(tx_sr.outputs["Color"], mix_sr.inputs["A"])
    nt.links.new(mix_sr.outputs["Result"], bsdf.inputs["Roughness"])
    if "Coat Weight" in bsdf.inputs:
        mr_cw = nt.nodes.new("ShaderNodeMapRange"); mr_cw.clamp = True
        mr_cw.inputs["From Min"].default_value = 0.0; mr_cw.inputs["From Max"].default_value = 1.0
        mr_cw.inputs["To Min"].default_value = 0.22; mr_cw.inputs["To Max"].default_value = 1.0
        nt.links.new(cut_sum, mr_cw.inputs["Value"])
        nt.links.new(mr_cw.outputs["Result"], bsdf.inputs["Coat Weight"])
        bsdf.inputs["Coat Roughness"].default_value = 0.24
    if "Emission Color" in bsdf.inputs:
        mix_ec_sk = nt.nodes.new("ShaderNodeMix"); mix_ec_sk.data_type = 'RGBA'
        mix_ec_sk.inputs["A"].default_value = (0.78, 0.018, 0.012, 1.0)
        mix_ec_sk.inputs["B"].default_value = (0.95, 0.012, 0.008, 1.0)
        nt.links.new(cut_sum, mix_ec_sk.inputs["Factor"])
        nt.links.new(mix_ec_sk.outputs["Result"], bsdf.inputs["Emission Color"])
        m_he = nt.nodes.new("ShaderNodeMath"); m_he.operation = 'MULTIPLY'
        nt.links.new(halo_sum, m_he.inputs[0]); m_he.inputs[1].default_value = 0.42
        m_ce = nt.nodes.new("ShaderNodeMath"); m_ce.operation = 'MULTIPLY'
        nt.links.new(cut_sum, m_ce.inputs[0]); m_ce.inputs[1].default_value = 0.65
        m_tot = nt.nodes.new("ShaderNodeMath"); m_tot.operation = 'ADD'
        nt.links.new(m_he.outputs["Value"], m_tot.inputs[0]); nt.links.new(m_ce.outputs["Value"], m_tot.inputs[1])
        nt.links.new(m_tot.outputs["Value"], bsdf.inputs["Emission Strength"])
    nmap_sk = nt.nodes.new("ShaderNodeNormalMap"); nmap_sk.inputs["Strength"].default_value = 0.42
    nt.links.new(tx_sn.outputs["Color"], nmap_sk.inputs["Color"])
    nt.links.new(nmap_sk.outputs["Normal"], bsdf.inputs["Normal"])
    mats["skin_top"] = m

    # 8. Dermis Cutaway Layer (vivid anatomical rose-pink collagen fibers + subtle SSS)
    m, nt, bsdf, _ = make_mat("Mat_SkinDermis", (0.64, 0.20, 0.20, 1.0))
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.72; nz.inputs["Detail"].default_value = 7.0; nz.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    mix_d = nt.nodes.new("ShaderNodeMix"); mix_d.data_type = 'RGBA'
    mix_d.inputs["A"].default_value = (0.34, 0.08, 0.10, 1.0)
    mix_d.inputs["B"].default_value = (0.68, 0.22, 0.22, 1.0)
    nt.links.new(nz.outputs["Fac"], mix_d.inputs["Factor"])
    nt.links.new(mix_d.outputs["Result"], bsdf.inputs["Base Color"])
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.42
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.26, 0.16)
        bsdf.inputs["Subsurface Scale"].default_value = 0.85
    bsdf.inputs["Roughness"].default_value = 0.42
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.34; bump.inputs["Distance"].default_value = 0.14
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["skin_dermis"] = m

    # 9. Subcutis / Hypodermis Fat Lobules (vivid golden-amber Voronoi cells!)
    m, nt, bsdf, _ = make_mat("Mat_SkinFat", (0.84, 0.58, 0.20, 1.0))
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.feature = 'F1'; vor.inputs["Scale"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0.88, 0.64, 0.20, 1.0)
    ramp.color_ramp.elements[1].position = 0.85; ramp.color_ramp.elements[1].color = (0.46, 0.22, 0.09, 1.0)
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.42
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.62, 0.18)
        bsdf.inputs["Subsurface Scale"].default_value = 0.90
    bsdf.inputs["Roughness"].default_value = 0.32
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.48; bump.inputs["Distance"].default_value = 0.20
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["skin_fat"] = m

    # 10. Glossy Jet-Espresso Hair Shader (high sheen anisotropic highlights + fine cuticle scales!)
    m, nt, bsdf, out = make_mat("Mat_Hair", (0.025, 0.016, 0.012, 1.0))
    tc = nt.nodes.new("ShaderNodeTexCoord")
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    mix_h = nt.nodes.new("ShaderNodeMix"); mix_h.data_type = 'RGBA'
    mix_h.inputs["A"].default_value = (0.008, 0.004, 0.003, 1.0)
    mix_h.inputs["B"].default_value = (0.022, 0.011, 0.006, 1.0)
    nt.links.new(oi.outputs["Random"], mix_h.inputs["Factor"])
    nt.links.new(mix_h.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.17
    if "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = 0.78
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.72
        bsdf.inputs["Coat Roughness"].default_value = 0.10
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.0
    wav = nt.nodes.new("ShaderNodeTexWave"); wav.wave_type = 'BANDS'; wav.bands_direction = 'Z'
    wav.inputs["Scale"].default_value = 52.0; wav.inputs["Distortion"].default_value = 1.9
    nt.links.new(tc.outputs["Object"], wav.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.18; bump.inputs["Distance"].default_value = 0.012
    nt.links.new(wav.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (0.16, 0.065, 0.022, 1.0)
    ms = nt.nodes.new("ShaderNodeMixShader"); ms.inputs["Fac"].default_value = 0.04
    nt.links.new(bsdf.outputs["BSDF"], ms.inputs[1])
    nt.links.new(tr.outputs["BSDF"], ms.inputs[2])
    nt.links.new(ms.outputs["Shader"], out.inputs["Surface"])
    mats["hair"] = m

    # 11. Hair Follicle Bulb (bright pearly amber-cream root capsule)
    m, nt, bsdf, _ = make_mat("Mat_Follicle", (0.86, 0.70, 0.48, 1.0))
    bsdf.inputs["Base Color"].default_value = (0.88, 0.70, 0.46, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.28
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.45
    mats["follicle"] = m

    # 12. Rich Oiled Dark Espresso Walnut Counter (Poly Haven CC0 PBR!)
    m, nt, bsdf, _ = make_mat("Mat_WalnutCounter", (0.06, 0.035, 0.024, 1.0))
    tc, tx_d = tex_box(nt, img_wd_d, (0.020, 0.020, 0.020), (-480, 260))
    _, tx_r = tex_box(nt, img_wd_r, (0.020, 0.020, 0.020), (-480, 0))
    _, tx_n = tex_box(nt, img_wd_n, (0.020, 0.020, 0.020), (-480, -260))
    hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.inputs["Value"].default_value = 0.26; hsv.inputs["Saturation"].default_value = 1.25
    nt.links.new(tx_d.outputs["Color"], hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
    mr_wr = nt.nodes.new("ShaderNodeMapRange"); mr_wr.inputs["To Min"].default_value = 0.16; mr_wr.inputs["To Max"].default_value = 0.40
    nt.links.new(tx_r.outputs["Color"], mr_wr.inputs["Value"])
    nt.links.new(mr_wr.outputs["Result"], bsdf.inputs["Roughness"])
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.48
        bsdf.inputs["Coat Roughness"].default_value = 0.18
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 0.55
    nt.links.new(tx_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    mats["walnut"] = m

    # 13. Deep Obsidian-Midnight-Teal / Warm-Espresso Vignette Backdrop (crisp high-contrast studio!)
    m, nt, bsdf, _ = make_mat("Mat_DarkBackdrop", (0.012, 0.016, 0.026, 1.0))
    tc_b = nt.nodes.new("ShaderNodeTexCoord")
    sep_b = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc_b.outputs["Object"], sep_b.inputs["Vector"])
    mr_b = nt.nodes.new("ShaderNodeMapRange"); mr_b.clamp = True
    mr_b.inputs["From Min"].default_value = -50.0; mr_b.inputs["From Max"].default_value = 130.0
    mr_b.inputs["To Min"].default_value = 0.0; mr_b.inputs["To Max"].default_value = 1.0
    nt.links.new(sep_b.outputs["Z"], mr_b.inputs["Value"])
    ramp_b = nt.nodes.new("ShaderNodeValToRGB")
    ramp_b.color_ramp.elements[0].position = 0.0; ramp_b.color_ramp.elements[0].color = (0.005, 0.008, 0.015, 1.0)
    el_mid = ramp_b.color_ramp.elements.new(0.40); el_mid.color = (0.024, 0.020, 0.028, 1.0)
    ramp_b.color_ramp.elements[2].position = 1.0; ramp_b.color_ramp.elements[2].color = (0.004, 0.010, 0.026, 1.0)
    nt.links.new(mr_b.outputs["Result"], ramp_b.inputs["Fac"])
    nz_b = nt.nodes.new("ShaderNodeTexNoise"); nz_b.inputs["Scale"].default_value = 0.016; nz_b.inputs["Detail"].default_value = 3.0
    nt.links.new(tc_b.outputs["Object"], nz_b.inputs["Vector"])
    mix_bg = nt.nodes.new("ShaderNodeMix"); mix_bg.data_type = 'RGBA'
    mix_bg.inputs["Factor"].default_value = 0.30
    nt.links.new(ramp_b.outputs["Color"], mix_bg.inputs["A"])
    ramp_n = nt.nodes.new("ShaderNodeValToRGB")
    ramp_n.color_ramp.elements[0].color = (0.003, 0.007, 0.018, 1.0)
    ramp_n.color_ramp.elements[1].color = (0.048, 0.026, 0.018, 1.0)
    nt.links.new(nz_b.outputs["Fac"], ramp_n.inputs["Fac"])
    nt.links.new(ramp_n.outputs["Color"], mix_bg.inputs["B"])
    nt.links.new(mix_bg.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.96
    if "Emission Color" in bsdf.inputs:
        nt.links.new(mix_bg.outputs["Result"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.42
    mats["backdrop"] = m

    # 14. Feathered Creamy Radial Bokeh Orbs (Transparent edge falloff -> ZERO hard cream sticker discs!)
    for key, col, st in (
        ("bokeh_warm", (1.0, 0.56, 0.14, 1.0), 2.3),
        ("bokeh_gold", (1.0, 0.72, 0.28, 1.0), 1.9),
        ("bokeh_cool", (0.06, 0.58, 1.0, 1.0), 2.6),
    ):
        m = bpy.data.materials.new(f"Mat_{key}")
        m.diffuse_color = col
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        trn = nt.nodes.new("ShaderNodeBsdfTransparent")
        emi = nt.nodes.new("ShaderNodeEmission")
        emi.inputs["Color"].default_value = col
        emi.inputs["Strength"].default_value = st
        lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
        inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
        nt.links.new(lw.outputs["Facing"], inv.inputs[1])
        pw = nt.nodes.new("ShaderNodeMath"); pw.operation = 'POWER'; pw.inputs[1].default_value = 3.2
        nt.links.new(inv.outputs["Value"], pw.inputs[0])
        ms = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(pw.outputs["Value"], ms.inputs["Fac"])
        nt.links.new(trn.outputs["BSDF"], ms.inputs[1])
        nt.links.new(emi.outputs["Emission"], ms.inputs[2])
        nt.links.new(ms.outputs["Shader"], out.inputs["Surface"])
        mats[key] = m

    # 15. Jewel-Saturated Razor-Thin Diegetic Callouts (NO blown pale mint!)
    for key, col, st in (
        ("gap_blue",     (0.02, 0.56, 1.0, 1.0), 2.8),
        ("contact_blue", (0.01, 0.54, 1.0, 1.0), 2.6),
        ("safe_green",   (0.02, 0.78, 0.20, 1.0), 2.6),
    ):
        m, nt, bsdf, _ = make_mat(f"Mat_{key}", col)
        bsdf.inputs["Base Color"].default_value = col
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = col
            bsdf.inputs["Emission Strength"].default_value = st
        mats[key] = m

    m, nt, bsdf, _ = make_mat("Mat_CaliperSteel", (0.28, 0.32, 0.38, 1.0))
    bsdf.inputs["Base Color"].default_value = (0.36, 0.40, 0.45, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.95
    bsdf.inputs["Roughness"].default_value = 0.22
    mats["caliper_metal"] = m

    m, nt, bsdf, _ = make_mat("Mat_SwitchLED", (1.0, 0.72, 0.22, 1.0))
    bsdf.inputs["Base Color"].default_value = (1.0, 0.72, 0.22, 1.0)
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.70, 0.20, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 4.0
    mats["led"] = m

    return mats

# -------------------- ANATOMICAL SKIN CROSS-SECTION --------------------
def _pad_x_grid():
    pts = {-24.0, -22.0, -20.5, -19.2, -18.5, -16.0, -14.0, -12.0, -10.0, -8.56, -8.0,
           10.0, 10.56, 12.0, 14.0, 16.0, 18.5, 19.2, 20.5, 22.0, 24.0}
    for g in ALL_FOLD_GAPS:
        for k in range(-12, 13):
            pts.add(round(g + k * 0.046, 4))
    return sorted(pts)

def _pad_y_grid():
    pts = {-38.0, -32.0, -26.0, -20.0, -16.0, -13.2, -12.0, -8.0, -4.0, 0.0, 4.0, 8.0, 9.8, 10.6,
           15.0, 16.8, 19.0, 21.5, 24.0}
    for i in range(44):
        pts.add(round(11.1 + i * 0.075, 4))
    return sorted(pts)

def build_skin_block(col, mats):
    bm = bmesh.new()
    xs = _pad_x_grid()
    ys = _pad_y_grid()
    nx, ny = len(xs), len(ys)
    top_v = [[bm.verts.new((x, y, 0.0)) for x in xs] for y in ys]
    for iy in range(ny - 1):
        for ix in range(nx - 1):
            f = bm.faces.new((top_v[iy][ix], top_v[iy][ix+1], top_v[iy+1][ix+1], top_v[iy+1][ix]))
            f.material_index = 0

    perim_top = (
        [top_v[0][ix] for ix in range(nx)] +
        [top_v[iy][nx-1] for iy in range(1, ny)] +
        [top_v[ny-1][ix] for ix in range(nx-2, -1, -1)] +
        [top_v[iy][0] for iy in range(ny-2, 0, -1)]
    )
    # High-visibility organic anatomical strata lines (epidermis -> vivid rose dermis -> golden fat!)
    ring_l1 = []
    ring_l2 = []
    ring_bot = []
    for v in perim_top:
        s = v.co.x * 0.17 + v.co.y * 0.14
        w1 = -0.82 + 0.18 * math.sin(s * 2.1) + 0.10 * math.cos(s * 4.5)
        w2 = -3.35 + 0.44 * math.sin(s * 1.4 + 1.1) + 0.22 * math.cos(s * 3.3)
        ring_l1.append(bm.verts.new((v.co.x, v.co.y, w1)))
        ring_l2.append(bm.verts.new((v.co.x, v.co.y, w2)))
        ring_bot.append(bm.verts.new((v.co.x, v.co.y, -15.0)))
    m = len(perim_top)
    for i in range(m):
        j = (i + 1) % m
        bm.faces.new((perim_top[i], ring_l1[i], ring_l1[j], perim_top[j])).material_index = 0
        bm.faces.new((ring_l1[i], ring_l2[i], ring_l2[j], ring_l1[j])).material_index = 1
        bm.faces.new((ring_l2[i], ring_bot[i], ring_bot[j], ring_l2[j])).material_index = 2
    bm.faces.new(list(reversed(ring_bot))).material_index = 2

    pad = new_mesh_obj("Skin_Block", bm, col, mats["skin_top"], smooth_deg=48)
    pad.data.materials.append(mats["skin_dermis"])
    pad.data.materials.append(mats["skin_fat"])

    pad.shape_key_add(name="Basis", from_mix=False)
    sk_press = pad.shape_key_add(name="press", from_mix=False)
    sk_fold  = pad.shape_key_add(name="fold", from_mix=False)
    for i, v in enumerate(pad.data.vertices):
        x, y, z = v.co
        if z > -0.5:
            px = _smoothstep(22.0, 19.2, abs(x))
            py_b = _smoothstep(-16.0, -13.2, y)
            py_f = _smoothstep(15.2, 13.0, y)
            sk_press.data[i].co.z = z - 0.40 * px * py_b * py_f

            # Organic plump rounded cosine-bell pinched flesh pillows (ZERO rigid gumdrops/traffic cones!)
            dz_f = 0.0
            dy_f = 0.0
            if 11.15 <= y <= 14.30:
                u_y = abs(y - 12.64) / 1.42
                if u_y < 1.0:
                    fy = (math.cos(0.5 * math.pi * u_y) ** 1.85)
                    for g in ALL_FOLD_GAPS:
                        asym = 0.03 * math.sin(g * 1.7)
                        dx = abs((x - asym) - g)
                        w_x = 0.48
                        if dx < w_x:
                            fx = math.cos(0.5 * math.pi * (dx / w_x)) ** 1.95
                            amp = (1.32 + 0.05 * math.cos(g * 2.3)) if g in HERO_FOLD_GAPS else 1.02
                            ripple = 0.045 * math.sin((y - 12.0) * 8.5 + g) * fx * fy
                            pinch = -0.10 * math.exp(-(((y - 12.46) / 0.18) ** 2)) * (fx ** 1.5)
                            dz_cand = amp * fx * fy + ripple + pinch
                            if dz_cand > dz_f:
                                dz_f = dz_cand
                                dy_f = 0.08 * fx * fy * math.sin(0.5 * math.pi * max(-1.0, min(1.0, (y - 12.45) / 0.8)))
            sk_fold.data[i].co.y = y + dy_f
            sk_fold.data[i].co.z = z + dz_f

    # Embedded cutaway hair follicle bulbs recessed flush cleanly along cutaway faces (NO poking black sticks!)
    rng = random.Random(77)
    bm_roots = bmesh.new()
    bm_bulbs = bmesh.new()
    def add_cut_follicle(px, py, nx_dir, ny_dir, depth, tilt_s):
        segs = 6
        ns = 6
        r0 = 0.028
        rings = []
        tx, ty = -ny_dir, nx_dir
        for s in range(segs + 1):
            u = s / segs
            cx = px + nx_dir * 0.006 + tx * tilt_s * (u ** 1.3)
            cy = py + ny_dir * 0.006 + ty * tilt_s * (u ** 1.3)
            cz = -0.02 - (depth - 0.02) * u
            r = r0 * (1.0 + 0.25 * u)
            rings.append([bm_roots.verts.new((cx + r * math.cos(2 * math.pi * k / ns), cy + r * math.sin(2 * math.pi * k / ns), cz)) for k in range(ns)])
        for s in range(segs):
            for k in range(ns):
                kn = (k + 1) % ns
                bm_roots.faces.new((rings[s][k], rings[s][kn], rings[s+1][kn], rings[s+1][k]))
        bx = px + nx_dir * 0.010 + tx * tilt_s
        by = py + ny_dir * 0.010 + ty * tilt_s
        bmesh.ops.create_uvsphere(
            bm_bulbs, u_segments=10, v_segments=7, radius=0.22,
            matrix=Matrix.Translation((bx, by, -depth)) @ Matrix.Diagonal((0.88, 0.88, 1.50, 1.0))
        )

    for fx in [(-21.5 + i * 2.15 + rng.uniform(-0.35, 0.35)) for i in range(21)]:
        add_cut_follicle(fx, 23.98, 0.0, 1.0, rng.uniform(1.6, 3.2), rng.uniform(-0.48, 0.48))
    for fy in [(-32.0 + i * 2.8 + rng.uniform(-0.4, 0.4)) for i in range(20)]:
        add_cut_follicle(23.98, fy, 1.0, 0.0, rng.uniform(1.35, 2.75), rng.uniform(-0.48, 0.48))
        add_cut_follicle(-23.98, fy, -1.0, 0.0, rng.uniform(1.35, 2.75), rng.uniform(-0.48, 0.48))
    new_mesh_obj("Cutaway_Hair_Roots", bm_roots, col, mats["hair"], smooth_deg=60)
    new_mesh_obj("Cutaway_Follicle_Bulbs", bm_bulbs, col, mats["follicle"], smooth_deg=60)
    return pad

# -------------------- BARBER COUNTER & WARM BOKEH WORLD --------------------
def build_barber_world(col, mats):
    # Luxury dark walnut barber counter directly underneath skin block (no sterile Lab_Pedestal!)
    bm_c = bmesh.new()
    bmesh.ops.create_cube(bm_c, size=1.0, matrix=Matrix.Translation((0.0, 0.0, -21.0)) @ Matrix.Diagonal((260.0, 260.0, 12.0, 1.0)))
    bmesh.ops.bevel(bm_c, geom=list(bm_c.edges), offset=1.2, segments=2, affect='EDGES')
    new_mesh_obj("Barber_Counter", bm_c, col, mats["walnut"], smooth_deg=35)

    # Dark curved espresso-charcoal cyclorama far behind on ALL horizons
    bm_b = bmesh.new()
    bmesh.ops.create_uvsphere(bm_b, u_segments=48, v_segments=24, radius=240.0)
    for f in bm_b.faces:
        f.normal_flip()
    bg_dome = new_mesh_obj("Dark_Backdrop", bm_b, col, mats["backdrop"], smooth_deg=60)
    bg_dome.visible_shadow = False

    # Distant feathered glowing bokeh orbs pushed deep into obsidian background (zero sticker edges!)
    bulb_specs = [
        (-96, -182, 46, 16.0, "bokeh_warm"),
        (-36, -196, 58, 22.0, "bokeh_gold"),
        ( 22, -188, 34, 15.0, "bokeh_cool"),
        ( 78, -180, 44, 18.0, "bokeh_warm"),
        ( -4, -176, 18, 13.0, "bokeh_cool"),
        (-86,  176, 40, 18.0, "bokeh_cool"),
        (-32,  190, 50, 22.0, "bokeh_warm"),
        ( 24,  184, 28, 15.0, "bokeh_gold"),
        ( 78,  170, 44, 17.0, "bokeh_cool"),
        (114,  112, 34, 16.0, "bokeh_warm"),
        (-120, -76, 38, 18.0, "bokeh_cool"),
        (-112,  82, 42, 16.0, "bokeh_gold"),
    ]
    for idx, (bx, by, bz, br, mk) in enumerate(bulb_specs):
        bm_l = bmesh.new()
        bmesh.ops.create_uvsphere(bm_l, u_segments=20, v_segments=12, radius=br, matrix=Matrix.Translation((bx, by, bz)))
        bo = new_mesh_obj(f"Bokeh_Bulb_{idx}", bm_l, col, mats[mk], smooth_deg=60)
        bo.visible_shadow = False

# -------------------- PRO SKELETON T-BLADE COMB & CUTTER --------------------
def build_comb_blade(col, parent, mats):
    bm = bmesh.new()
    half_total = (N_COMB - 1) * PITCH / 2.0 + COMB_TW / 2.0
    plate_pts = [
        (-11.8, -12.5), (11.8, -12.5),
        (13.4, -4.0), (half_total, -0.5),
        (half_total, COMB_GUL_Y), (-half_total, COMB_GUL_Y),
        (-half_total, -0.5), (-13.4, -4.0),
    ]
    vb = [bm.verts.new((x, y, COMB_Z0)) for x, y in plate_pts]
    vt = [bm.verts.new((x, y, COMB_Z1)) for x, y in plate_pts]
    bm.faces.new(list(reversed(vb)))
    bm.faces.new(vt)
    for i in range(len(plate_pts)):
        j = (i + 1) % len(plate_pts)
        bm.faces.new((vb[i], vb[j], vt[j], vt[i]))

    for k in range(N_COMB):
        cx = (k - (N_COMB - 1) / 2.0) * PITCH
        hw = COMB_TW / 2.0
        y_straight = COMB_TIP_Y - hw
        tip_pts = [(cx - hw, COMB_GUL_Y - 0.1)]
        for s in range(9):
            ang = math.pi - s * (math.pi / 8.0)
            tip_pts.append((cx + hw * math.cos(ang), y_straight + hw * math.sin(ang)))
        tip_pts.append((cx + hw, COMB_GUL_Y - 0.1))

        zb, zt = COMB_Z0, COMB_Z1
        r_b  = [bm.verts.new((x, y, zb + 0.06)) for x, y in tip_pts]
        r_m1 = [bm.verts.new((x, y, zb + 0.24)) for x, y in tip_pts]
        r_m2 = [bm.verts.new((x, y, zb + 0.56)) for x, y in tip_pts]
        r_m3 = [bm.verts.new((x, y, zt - 0.18)) for x, y in tip_pts]
        r_t  = [bm.verts.new((x, y, zt)) for x, y in tip_pts]
        for ring, dy_in, dx_in in (
            (r_b, -0.25, 0.09), (r_m1, -0.06, 0.02), (r_m2, 0.0, 0.0), (r_m3, -0.04, 0.01), (r_t, -0.14, 0.02)
        ):
            for idx_p, v in enumerate(ring):
                if 1 <= idx_p <= 9:
                    ang = math.pi - (idx_p - 1) * (math.pi / 8.0)
                    v.co.x -= dx_in * math.cos(ang)
                    v.co.y += dy_in * math.sin(ang)
        rings = [r_b, r_m1, r_m2, r_m3, r_t]
        bm.faces.new(list(reversed(r_b)))
        bm.faces.new(r_t)
        for ri in range(len(rings) - 1):
            a, b = rings[ri], rings[ri + 1]
            for i in range(len(tip_pts)):
                j = (i + 1) % len(tip_pts)
                bm.faces.new((a[i], a[j], b[j], b[i]))

    comb = new_mesh_obj("Comb_Blade", bm, col, mats["steel_comb"], smooth_deg=34)
    comb.parent = parent

    # Razor-thin glowing cyan skin-plane trace (replaces thick hook bar)
    bm_c = bmesh.new()
    bmesh.ops.create_cube(
        bm_c, size=1.0,
        matrix=Matrix.Translation((0.0, COMB_TIP_Y + 0.16, 0.045)) @ Matrix.Diagonal((37.5, 0.08, 0.045, 1.0))
    )
    contact_line = new_mesh_obj("Contact_Line_Blue", bm_c, col, mats["contact_blue"], smooth_deg=40)
    contact_line.parent = parent
    return comb, contact_line

def build_cutter_blade(col, carrier, mats):
    bm = bmesh.new()
    half_total = (N_CUT - 1) * PITCH / 2.0 + CUT_TW / 2.0
    plate_pts = [
        (-half_total, CUT_BACK_Y), (half_total, CUT_BACK_Y),
        (half_total, CUT_GUL_Y), (-half_total, CUT_GUL_Y),
    ]
    vb = [bm.verts.new((x, y, CUT_Z0)) for x, y in plate_pts]
    vt = [bm.verts.new((x, y, CUT_Z1 + 0.35)) for x, y in plate_pts]
    bm.faces.new(list(reversed(vb)))
    bm.faces.new(vt)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((vb[i], vb[j], vt[j], vt[i]))

    for k in range(N_CUT):
        cx = (k - (N_CUT - 1) / 2.0) * PITCH
        hw_bot = CUT_TW / 2.0
        hw_top = CUT_TW * 0.22
        yb = CUT_GUL_Y - 0.15
        yt_bot = CUT_TIP_SAFE_Y
        yt_mid = CUT_TIP_SAFE_Y - 0.22
        yt_top = CUT_TIP_SAFE_Y - 0.48
        r_b = [bm.verts.new((x, y, CUT_Z0)) for x, y in (
            (cx - hw_bot, yb), (cx + hw_bot, yb),
            (cx + hw_bot * 0.92, yt_bot), (cx - hw_bot * 0.92, yt_bot),
        )]
        r_m = [bm.verts.new((x, y, CUT_Z0 + 0.26)) for x, y in (
            (cx - hw_bot * 0.88, yb), (cx + hw_bot * 0.88, yb),
            (cx + hw_bot * 0.72, yt_mid), (cx - hw_bot * 0.72, yt_mid),
        )]
        r_t = [bm.verts.new((x, y, CUT_Z1)) for x, y in (
            (cx - hw_top, yb), (cx + hw_top, yb),
            (cx + hw_top * 0.85, yt_top), (cx - hw_top * 0.85, yt_top),
        )]
        bm.faces.new(list(reversed(r_b)))
        bm.faces.new(r_t)
        for a, b in ((r_b, r_m), (r_m, r_t)):
            for i in range(4):
                j = (i + 1) % 4
                bm.faces.new((a[i], a[j], b[j], b[i]))

    cutter = new_mesh_obj("Cutter_Blade", bm, col, mats["steel_cutter"], smooth_deg=24)
    cutter.parent = carrier

    # Drive yoke with gold anodized clamp accent bar
    bm_y = bmesh.new()
    bmesh.ops.create_cube(bm_y, size=1.0, matrix=Matrix.Translation((0.0, -2.5, 2.75)) @ Matrix.Diagonal((19.0, 5.2, 1.15, 1.0)))
    bmesh.ops.bevel(bm_y, geom=list(bm_y.edges), offset=0.22, segments=2, affect='EDGES')
    yoke = new_mesh_obj("Cutter_Yoke", bm_y, col, mats["gold"], smooth_deg=36)
    yoke.parent = cutter
    return cutter

# -------------------- SCREWS, BRACKET & SEAMLESS SKELETON HANDLE --------------------
def build_screw(name, loc, col, parent, mats):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=32, radius1=2.48, radius2=2.48, depth=0.30, matrix=Matrix.Translation((0, 0, 0.15)))
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=32, radius1=2.14, radius2=2.04, depth=0.70, matrix=Matrix.Translation((0, 0, 0.62)))
    slot_hw, r_head, z0, z1 = 0.42, 1.98, 0.92, 1.58
    for side in (-1, 1):
        a0 = math.asin(slot_hw / r_head)
        angs = [a0 + i * (math.pi - 2 * a0) / 12 for i in range(13)]
        pts = [(r_head * math.cos(a), side * r_head * math.sin(a)) for a in angs]
        if side < 0:
            pts.reverse()
        vb = [bm.verts.new((x, y, z0)) for x, y in pts]
        vt = [bm.verts.new((x * 0.90, y * 0.94, z1)) for x, y in pts]
        bm.faces.new(list(reversed(vb)))
        bm.faces.new(vt)
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            bm.faces.new((vb[i], vb[j], vt[j], vt[i]))
    sc = new_mesh_obj(name, bm, col, mats["screw"], smooth_deg=38)
    sc.parent = parent
    sc.location = loc
    return sc

def build_trimmer_body(col, parent, mats):
    # Stepped gunmetal skeleton mounting bracket (>= 1.50 mm local Z!)
    bm_br = bmesh.new()
    bmesh.ops.create_cube(bm_br, size=1.0, matrix=Matrix.Translation((0.0, -8.5, 2.45)) @ Matrix.Diagonal((23.6, 9.2, 1.90, 1.0)))
    bmesh.ops.bevel(bm_br, geom=list(bm_br.edges), offset=0.45, segments=2, affect='EDGES')
    br = new_mesh_obj("Blade_Bracket", bm_br, col, mats["steel_dark"], smooth_deg=36)
    br.parent = parent

    sc_l = build_screw("Screw_L", (-7.5, -8.5, 3.40), col, parent, mats)
    sc_r = build_screw("Screw_R", (7.5, -8.5, 3.40), col, parent, mats)

    # Gold skeleton stem / pylon connecting bracket cleanly up into continuous lofted handle (NO seam ring!)
    bm_py = bmesh.new()
    bmesh.ops.create_cube(bm_py, size=1.0, matrix=Matrix.Translation((0.0, -11.8, 5.2)) @ Matrix.Diagonal((8.4, 3.0, 4.8, 1.0)))
    bmesh.ops.bevel(bm_py, geom=list(bm_py.edges), offset=0.55, segments=3, affect='EDGES')
    for sx in (-5.8, 5.8):
        bmesh.ops.create_cube(bm_py, size=1.0, matrix=Matrix.Translation((sx, -11.4, 4.2)) @ Matrix.Diagonal((1.4, 2.4, 3.6, 1.0)))
    py = new_mesh_obj("Skeleton_Neck", bm_py, col, mats["gold"], smooth_deg=44)
    py.parent = parent

    # Continuous smooth lofted handle body (zero disjoint cone cap seam!)
    bm = bmesh.new()
    spine = [
        (-11.8,  6.2, 2.8),
        (-13.2,  7.4, 4.4),
        (-16.0,  9.2, 6.2),
        (-20.0, 11.2, 7.8),
        (-27.0, 14.5, 9.2),
        (-38.0, 19.6, 10.6),
        (-50.0, 25.0, 11.0),
        (-62.0, 30.2, 10.5),
        (-72.0, 34.6, 9.0),
        (-76.0, 36.2, 6.6),
    ]
    n_seg = 36
    rings = []
    for idx, (cy, cz, r) in enumerate(spine):
        if idx == 0:
            dy, dz = spine[1][0] - cy, spine[1][1] - cz
        elif idx == len(spine) - 1:
            dy, dz = cy - spine[idx-1][0], cz - spine[idx-1][1]
        else:
            dy, dz = spine[idx+1][0] - spine[idx-1][0], spine[idx+1][1] - spine[idx-1][1]
        ln = math.hypot(dy, dz)
        ny_v, nz_v = -dz / ln, dy / ln
        ring = []
        for s in range(n_seg):
            a = 2 * math.pi * s / n_seg
            rx = r * 1.08 * math.cos(a)
            rr = r * 0.90 * math.sin(a)
            ring.append(bm.verts.new((rx, cy + ny_v * rr, cz + nz_v * rr)))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        a, b = rings[ri], rings[ri + 1]
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            bm.faces.new((a[s], a[sn], b[sn], b[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    body = new_mesh_obj("Trimmer_Body", bm, col, mats["body"], smooth_deg=48)
    body.parent = parent

    # Champagne gold chamfer accent rings along the knurled black handle
    bm_rg = bmesh.new()
    for t in (0.18, 0.34, 0.56, 0.78):
        cy = -20.0 + (-46.0) * t
        cz = 11.2 + (20.8) * t
        mat_r = Matrix.Translation((0.0, cy, cz)) @ Matrix.Rotation(math.radians(66), 4, 'X')
        bmesh.ops.create_cone(bm_rg, cap_ends=True, cap_tris=False, segments=32, radius1=11.15, radius2=11.15, depth=0.72, matrix=mat_r)
    rings_obj = new_mesh_obj("Body_Gold_Rings", bm_rg, col, mats["gold"], smooth_deg=40)
    rings_obj.parent = parent

    # Power slider switch + tiny glowing amber LED pin
    bm_sw = bmesh.new()
    mat_sw = Matrix.Translation((0.0, -32.0, 26.2)) @ Matrix.Rotation(math.radians(-24), 4, 'X') @ Matrix.Diagonal((6.5, 10.5, 2.8, 1.0))
    bmesh.ops.create_cube(bm_sw, size=1.0, matrix=mat_sw)
    bmesh.ops.bevel(bm_sw, geom=list(bm_sw.edges), offset=0.45, segments=2, affect='EDGES')
    sw = new_mesh_obj("Power_Switch", bm_sw, col, mats["steel_dark"], smooth_deg=35)
    sw.parent = parent

    bm_led = bmesh.new()
    bmesh.ops.create_uvsphere(bm_led, u_segments=10, v_segments=6, radius=0.65, matrix=Matrix.Translation((0.0, -25.0, 23.6)))
    led = new_mesh_obj("Power_LED", bm_led, col, mats["led"], smooth_deg=60)
    led.parent = parent

    bm_cap = bmesh.new()
    mat_c = Matrix.Translation((0.0, -74.0, 35.4)) @ Matrix.Rotation(math.radians(66), 4, 'X')
    bmesh.ops.create_cone(bm_cap, cap_ends=True, cap_tris=False, segments=32, radius1=9.0, radius2=7.2, depth=3.0, matrix=mat_c)
    cap = new_mesh_obj("Body_End_Cap", bm_cap, col, mats["gold"], smooth_deg=40)
    cap.parent = parent
    return body, sc_l, sc_r

# -------------------- DENSE REAL HAIR FOREST (GEOMETRY NODES!) --------------------
def make_hair_mesh(name, length, diam, curve_x, curve_y, z0=0.0, taper=0.55, segs=8, ns=6, wave=0.0):
    bm = bmesh.new()
    rings = []
    for i in range(segs + 1):
        t = i / segs
        r = max(0.008, (diam / 2.0) * (1.0 - taper * (t ** 1.15)))
        cx = curve_x * (t ** 1.65) + wave * math.sin(math.pi * 1.45 * t)
        cy = curve_y * (t ** 1.65) + wave * 0.65 * math.sin(math.pi * 1.9 * t + 0.5)
        cz = z0 + length * t
        rings.append([bm.verts.new((cx + r * 1.12 * math.cos(2 * math.pi * s / ns), cy + r * 0.88 * math.sin(2 * math.pi * s / ns), cz)) for s in range(ns)])
    for i in range(segs):
        for s in range(ns):
            sn = (s + 1) % ns
            bm.faces.new((rings[i][s], rings[i][sn], rings[i+1][sn], rings[i+1][s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    me = bpy.data.meshes.new(name)
    bm.normal_update(); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me

def build_gn_hair_forest(col, mats):
    """~3,400 dense curved tapered hair strands + ~1,600 micro-fuzz stubble hairs
    packed into 2 ultra-fast Geometry Nodes objects (only ~2 Objects instead of 10,000!).
    - Mowable region (|X|<=18, Y<=5.9): switches cleanly from full curved strand -> 1.05 mm stub
      as MowY sweeps forward (0..6.4 s), with cut upper clipping flying cleanly UP & BACKWARD!
    - Flanks (|X|>4.8, Y in 6..22.8 & |X|<-0.4): lush un-mowed beard/scalp carpet!
    - Sightline gap window X[-0.2..4.6], Y[6.2..23.2] stays pristine for macro beats.
    - Regrow strictly delayed until RegrowClearY (comb tip + 1.0 mm) passes behind hy!
    """
    rng = random.Random(2026)

    # Shared instanced meshes (hidden collection) — silky organic taper & gentle natural curve!
    me_full = make_hair_mesh("GN_HairFull_Mesh", 4.5, 0.094, 0.62, 1.12, z0=0.0, taper=0.82, segs=9, ns=6, wave=0.14)
    me_stub = make_hair_mesh("GN_HairStub_Mesh", 1.05, 0.090, 0.04, 0.06, z0=-0.10, taper=0.05, segs=2, ns=5)
    me_clip = make_hair_mesh("GN_HairClip_Mesh", 3.3, 0.086, 0.42, 0.78, z0=0.0, taper=0.76, segs=6, ns=5, wave=0.10)
    me_fuzz = make_hair_mesh("GN_Fuzz_Mesh", 0.40, 0.042, 0.07, 0.12, z0=0.0, taper=0.80, segs=3, ns=4)

    for me in (me_full, me_stub, me_clip, me_fuzz):
        me.materials.append(mats["hair"])

    pts_pos = []
    pts_rot = []
    pts_sc  = []
    pts_mow = []
    pts_side = []
    pts_seed = []

    # 1. Lush mowable carpet across full blade width X[-19.2..19.2], Y[-27.5..5.50] (zero tooth piercing!)
    for _ in range(4400):
        hx = rng.uniform(-19.2, 19.2)
        hy = rng.uniform(-27.5, 5.50)
        # Keep clean sightline behind hero shear & tooth-gap macro cameras (no clutter crossing comb tips!)
        if -1.8 <= hx <= 5.4 and 3.4 <= hy <= 5.6:
            continue
        ne = round(hx / 2.0) * 2.0
        if abs(hx - ne) < 0.52:
            hx = ne + (0.52 if hx >= ne else -0.52)
        hx = max(-19.2, min(19.2, hx))
        pts_pos.append((hx, hy, 0.0))
        pts_rot.append((rng.uniform(0.10, 0.34), rng.uniform(-0.22, 0.22), rng.uniform(0.0, 2.0 * math.pi)))
        sc_xy = rng.uniform(0.76, 1.24)
        sc_z  = rng.uniform(0.55, 1.38)
        pts_sc.append((sc_xy, sc_xy, sc_z))
        pts_mow.append(1.0)
        pts_side.append(1.0 if rng.random() > 0.5 else -1.0)
        pts_seed.append(rng.random())

    # Outer flanks & front sides (strictly clear of full blade width +-19.4 mm, left sightline & macro corridors!)
    for _ in range(1600):
        hx = rng.uniform(-22.6, 22.6)
        hy = rng.uniform(-31.0, 22.4)
        if -19.4 <= hx <= 19.4 and -27.5 <= hy <= 5.65:
            continue
        # Clean LEFT-FLANK sightline corridor for 5.5-9.5 s ("Two blades sit flat together"!)
        if -23.5 <= hx <= -3.5 and -2.0 <= hy <= 16.5:
            continue
        # Clean sightline window for hero shear (19.2s), gap (21.2s), climax & pullout (32.5-34.5s)
        if -4.0 <= hx <= 10.2 and 5.4 <= hy <= 23.4:
            continue
        # Clean side-profile corridor for 0.5 mm caliper (25.4-28.6s)
        if 7.5 <= hx <= 24.0 and 7.8 <= hy <= 16.8:
            continue
        pts_pos.append((hx, hy, 0.0))
        pts_rot.append((rng.uniform(0.12, 0.38), rng.uniform(-0.24, 0.24), rng.uniform(0.0, 2.0 * math.pi)))
        sc_xy = rng.uniform(0.75, 1.22)
        sc_z  = rng.uniform(0.50, 1.42)
        pts_sc.append((sc_xy, sc_xy, sc_z))
        pts_mow.append(0.0)
        pts_side.append(1.0 if hx >= 0 else -1.0)
        pts_seed.append(rng.random())

    me_pts = bpy.data.meshes.new("HairForest_Points_Mesh")
    me_pts.from_pydata(pts_pos, [], [])
    for name_a, data_a, typ in (
        ("h_rot", pts_rot, 'FLOAT_VECTOR'),
        ("h_sc",  pts_sc,  'FLOAT_VECTOR'),
        ("h_mow", pts_mow, 'FLOAT'),
        ("h_side", pts_side, 'FLOAT'),
        ("h_seed", pts_seed, 'FLOAT'),
    ):
        attr = me_pts.attributes.new(name_a, typ, 'POINT')
        if typ == 'FLOAT_VECTOR':
            flat = [c for v in data_a for c in v]
            attr.data.foreach_set("vector", flat)
        else:
            attr.data.foreach_set("value", data_a)

    forest_obj = bpy.data.objects.new("Hair_Forest", me_pts)
    link_obj(forest_obj, col)

    # Control Empty driving GN via Object Info (100% compatible with Blender 5.2+!)
    ctrl = bpy.data.objects.new("Hair_Ctrl", None)
    ctrl.location = (-12.5, -12.5, 1.0)  # (MowY, CombClearY, ClipFade)
    ctrl.scale = (1.0, 1.0, 1.0)         # Scale.X = 1.0 + RegrowOn
    link_obj(ctrl, col)

    # Geometry Nodes Modifier: reads Hair_Ctrl via Object Info!
    mod = forest_obj.modifiers.new("HairForestGN", 'NODES')
    ng = bpy.data.node_groups.new("HairForest_GN", 'GeometryNodeTree')
    mod.node_group = ng
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')

    N = ng.nodes; L = ng.links
    gi = N.new("NodeGroupInput"); go = N.new("NodeGroupOutput")
    pos = N.new("GeometryNodeInputPosition")
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(pos.outputs["Position"], sep.inputs["Vector"])

    oi_ctrl = N.new("GeometryNodeObjectInfo")
    oi_ctrl.transform_space = 'ORIGINAL'
    oi_ctrl.inputs["Object"].default_value = ctrl
    sep_cl = N.new("ShaderNodeSeparateXYZ"); L.new(oi_ctrl.outputs["Location"], sep_cl.inputs["Vector"])
    sep_cs = N.new("ShaderNodeSeparateXYZ"); L.new(oi_ctrl.outputs["Scale"], sep_cs.inputs["Vector"])
    sock_mow_y = sep_cl.outputs["X"]
    sock_clr_y = sep_cl.outputs["Y"]
    sock_clip_fade = sep_cl.outputs["Z"]
    sub_reg = N.new("ShaderNodeMath"); sub_reg.operation = 'SUBTRACT'
    L.new(sep_cs.outputs["X"], sub_reg.inputs[0]); sub_reg.inputs[1].default_value = 1.0
    sock_reg_on = sub_reg.outputs["Value"]

    a_rot  = N.new("GeometryNodeInputNamedAttribute"); a_rot.data_type = 'FLOAT_VECTOR'; a_rot.inputs["Name"].default_value = "h_rot"
    a_sc   = N.new("GeometryNodeInputNamedAttribute"); a_sc.data_type  = 'FLOAT_VECTOR'; a_sc.inputs["Name"].default_value = "h_sc"
    a_mow  = N.new("GeometryNodeInputNamedAttribute"); a_mow.data_type = 'FLOAT'; a_mow.inputs["Name"].default_value = "h_mow"
    a_side = N.new("GeometryNodeInputNamedAttribute"); a_side.data_type = 'FLOAT'; a_side.inputs["Name"].default_value = "h_side"
    a_seed = N.new("GeometryNodeInputNamedAttribute"); a_seed.data_type = 'FLOAT'; a_seed.inputs["Name"].default_value = "h_seed"

    mix_cy = N.new("ShaderNodeMix"); mix_cy.data_type = 'FLOAT'
    L.new(sock_reg_on, mix_cy.inputs["Factor"])
    L.new(sock_mow_y, mix_cy.inputs["A"])
    L.new(sock_clr_y, mix_cy.inputs["B"])

    cmp_le = N.new("FunctionNodeCompare"); cmp_le.data_type = 'FLOAT'; cmp_le.operation = 'LESS_EQUAL'
    L.new(sep.outputs["Y"], cmp_le.inputs["A"])
    L.new(mix_cy.outputs["Result"], cmp_le.inputs["B"])
    cmp_m = N.new("FunctionNodeCompare"); cmp_m.data_type = 'FLOAT'; cmp_m.operation = 'GREATER_THAN'
    L.new(a_mow.outputs["Attribute"], cmp_m.inputs["A"]); cmp_m.inputs["B"].default_value = 0.5
    b_cut = N.new("FunctionNodeBooleanMath"); b_cut.operation = 'AND'
    L.new(cmp_le.outputs["Result"], b_cut.inputs[0])
    L.new(cmp_m.outputs["Result"], b_cut.inputs[1])
    b_tall = N.new("FunctionNodeBooleanMath"); b_tall.operation = 'NOT'
    L.new(b_cut.outputs["Boolean"], b_tall.inputs[0])

    o_full = bpy.data.objects.new("_GN_HairFull", me_full); o_full.hide_render = True; o_full.hide_viewport = True; link_obj(o_full, col)
    o_stub = bpy.data.objects.new("_GN_HairStub", me_stub); o_stub.hide_render = True; o_stub.hide_viewport = True; link_obj(o_stub, col)
    o_clip = bpy.data.objects.new("_GN_HairClip", me_clip); o_clip.hide_render = True; o_clip.hide_viewport = True; link_obj(o_clip, col)

    oi_full = N.new("GeometryNodeObjectInfo"); oi_full.inputs["Object"].default_value = o_full
    oi_stub = N.new("GeometryNodeObjectInfo"); oi_stub.inputs["Object"].default_value = o_stub
    oi_clip = N.new("GeometryNodeObjectInfo"); oi_clip.inputs["Object"].default_value = o_clip

    sub_rg = N.new("ShaderNodeMath"); sub_rg.operation = 'SUBTRACT'
    L.new(sep.outputs["Y"], sub_rg.inputs[0]); L.new(sock_clr_y, sub_rg.inputs[1])
    mr_rg = N.new("ShaderNodeMapRange"); mr_rg.clamp = True
    mr_rg.inputs["From Min"].default_value = 0.0; mr_rg.inputs["From Max"].default_value = 2.4
    mr_rg.inputs["To Min"].default_value = 0.20; mr_rg.inputs["To Max"].default_value = 1.0
    L.new(sub_rg.outputs["Value"], mr_rg.inputs["Value"])
    mix_rg = N.new("ShaderNodeMix"); mix_rg.data_type = 'FLOAT'; mix_rg.inputs["A"].default_value = 1.0
    L.new(sock_reg_on, mix_rg.inputs["Factor"])
    L.new(mr_rg.outputs["Result"], mix_rg.inputs["B"])
    sep_sc = N.new("ShaderNodeSeparateXYZ"); L.new(a_sc.outputs["Attribute"], sep_sc.inputs["Vector"])
    mul_sz = N.new("ShaderNodeMath"); mul_sz.operation = 'MULTIPLY'
    L.new(sep_sc.outputs["Z"], mul_sz.inputs[0]); L.new(mix_rg.outputs["Result"], mul_sz.inputs[1])
    comb_sc = N.new("ShaderNodeCombineXYZ")
    L.new(sep_sc.outputs["X"], comb_sc.inputs["X"])
    L.new(sep_sc.outputs["Y"], comb_sc.inputs["Y"])
    L.new(mul_sz.outputs["Value"], comb_sc.inputs["Z"])

    iop_full = N.new("GeometryNodeInstanceOnPoints")
    L.new(gi.outputs["Geometry"], iop_full.inputs["Points"])
    L.new(b_tall.outputs["Boolean"], iop_full.inputs["Selection"])
    L.new(oi_full.outputs["Geometry"], iop_full.inputs["Instance"])
    L.new(a_rot.outputs["Attribute"], iop_full.inputs["Rotation"])
    L.new(comb_sc.outputs["Vector"], iop_full.inputs["Scale"])

    iop_stub = N.new("GeometryNodeInstanceOnPoints")
    L.new(gi.outputs["Geometry"], iop_stub.inputs["Points"])
    L.new(b_cut.outputs["Boolean"], iop_stub.inputs["Selection"])
    L.new(oi_stub.outputs["Geometry"], iop_stub.inputs["Instance"])
    L.new(a_rot.outputs["Attribute"], iop_stub.inputs["Rotation"])
    comb_ss = N.new("ShaderNodeCombineXYZ")
    L.new(sep_sc.outputs["X"], comb_ss.inputs["X"]); L.new(sep_sc.outputs["Y"], comb_ss.inputs["Y"]); comb_ss.inputs["Z"].default_value = 1.0
    L.new(comb_ss.outputs["Vector"], iop_stub.inputs["Scale"])

    # Keep clippings clean: exclude RegrowOn > 0.5 and keep resting clippings strictly settled!
    sub_d = N.new("ShaderNodeMath"); sub_d.operation = 'SUBTRACT'
    L.new(sock_mow_y, sub_d.inputs[0]); L.new(sep.outputs["Y"], sub_d.inputs[1])
    mr_t = N.new("ShaderNodeMapRange"); mr_t.clamp = True
    mr_t.inputs["From Min"].default_value = 0.0; mr_t.inputs["From Max"].default_value = 3.2
    mr_t.inputs["To Min"].default_value = 0.0; mr_t.inputs["To Max"].default_value = 1.0
    L.new(sub_d.outputs["Value"], mr_t.inputs["Value"])

    m_1mu = N.new("ShaderNodeMath"); m_1mu.operation = 'SUBTRACT'; m_1mu.inputs[0].default_value = 1.0
    L.new(mr_t.outputs["Result"], m_1mu.inputs[1])
    m_arc = N.new("ShaderNodeMath"); m_arc.operation = 'MULTIPLY'
    L.new(mr_t.outputs["Result"], m_arc.inputs[0]); L.new(m_1mu.outputs["Value"], m_arc.inputs[1])
    m_arc2 = N.new("ShaderNodeMath"); m_arc2.operation = 'MULTIPLY'
    L.new(m_arc.outputs["Value"], m_arc2.inputs[0]); m_arc2.inputs[1].default_value = 5.2
    m_z = N.new("ShaderNodeMath"); m_z.operation = 'ADD'
    L.new(m_arc2.outputs["Value"], m_z.inputs[0]); m_z.inputs[1].default_value = 0.06

    m_dx = N.new("ShaderNodeMath"); m_dx.operation = 'MULTIPLY'
    L.new(mr_t.outputs["Result"], m_dx.inputs[0]); L.new(a_side.outputs["Attribute"], m_dx.inputs[1])
    m_dx2 = N.new("ShaderNodeMath"); m_dx2.operation = 'MULTIPLY'
    L.new(m_dx.outputs["Value"], m_dx2.inputs[0]); m_dx2.inputs[1].default_value = 1.6
    m_dy = N.new("ShaderNodeMath"); m_dy.operation = 'MULTIPLY'
    L.new(mr_t.outputs["Result"], m_dy.inputs[0]); m_dy.inputs[1].default_value = -6.8
    comb_off = N.new("ShaderNodeCombineXYZ")
    L.new(m_dx2.outputs["Value"], comb_off.inputs["X"])
    L.new(m_dy.outputs["Value"], comb_off.inputs["Y"])
    L.new(m_z.outputs["Value"], comb_off.inputs["Z"])

    m_rx = N.new("ShaderNodeMath"); m_rx.operation = 'MULTIPLY'
    L.new(mr_t.outputs["Result"], m_rx.inputs[0]); m_rx.inputs[1].default_value = 1.56
    m_rz = N.new("ShaderNodeMath"); m_rz.operation = 'MULTIPLY'
    L.new(a_seed.outputs["Attribute"], m_rz.inputs[0]); m_rz.inputs[1].default_value = 6.283
    comb_cr = N.new("ShaderNodeCombineXYZ")
    L.new(m_rx.outputs["Value"], comb_cr.inputs["X"])
    L.new(m_dx2.outputs["Value"], comb_cr.inputs["Y"])
    L.new(m_rz.outputs["Value"], comb_cr.inputs["Z"])

    cmp_sp = N.new("FunctionNodeCompare"); cmp_sp.data_type = 'FLOAT'; cmp_sp.operation = 'LESS_THAN'
    L.new(a_seed.outputs["Attribute"], cmp_sp.inputs["A"]); cmp_sp.inputs["B"].default_value = 0.28
    cmp_fd = N.new("FunctionNodeCompare"); cmp_fd.data_type = 'FLOAT'; cmp_fd.operation = 'GREATER_THAN'
    L.new(sock_clip_fade, cmp_fd.inputs["A"]); cmp_fd.inputs["B"].default_value = 0.05
    b_c1 = N.new("FunctionNodeBooleanMath"); b_c1.operation = 'AND'
    L.new(b_cut.outputs["Boolean"], b_c1.inputs[0]); L.new(cmp_sp.outputs["Result"], b_c1.inputs[1])
    b_c2 = N.new("FunctionNodeBooleanMath"); b_c2.operation = 'AND'
    L.new(b_c1.outputs["Boolean"], b_c2.inputs[0]); L.new(cmp_fd.outputs["Result"], b_c2.inputs[1])

    mul_cf = N.new("ShaderNodeMath"); mul_cf.operation = 'MULTIPLY'
    L.new(sock_clip_fade, mul_cf.inputs[0]); L.new(sep_sc.outputs["X"], mul_cf.inputs[1])
    comb_cs = N.new("ShaderNodeCombineXYZ")
    L.new(mul_cf.outputs["Value"], comb_cs.inputs["X"])
    L.new(mul_cf.outputs["Value"], comb_cs.inputs["Y"])
    L.new(mul_cf.outputs["Value"], comb_cs.inputs["Z"])

    iop_clip = N.new("GeometryNodeInstanceOnPoints")
    L.new(gi.outputs["Geometry"], iop_clip.inputs["Points"])
    L.new(b_c2.outputs["Boolean"], iop_clip.inputs["Selection"])
    L.new(oi_clip.outputs["Geometry"], iop_clip.inputs["Instance"])
    L.new(comb_cr.outputs["Vector"], iop_clip.inputs["Rotation"])
    L.new(comb_cs.outputs["Vector"], iop_clip.inputs["Scale"])
    trn_clip = N.new("GeometryNodeTranslateInstances")
    L.new(iop_clip.outputs["Instances"], trn_clip.inputs["Instances"])
    L.new(comb_off.outputs["Vector"], trn_clip.inputs["Translation"])

    jg = N.new("GeometryNodeJoinGeometry")
    L.new(iop_full.outputs["Instances"], jg.inputs["Geometry"])
    L.new(iop_stub.outputs["Instances"], jg.inputs["Geometry"])
    L.new(trn_clip.outputs["Instances"], jg.inputs["Geometry"])
    L.new(jg.outputs["Geometry"], go.inputs["Geometry"])

    # 2. Micro-fuzz / short stubble texture across visible skin (cleanly clear fold strip & hero tooth gap!)
    fz_pos = []
    fz_rot = []
    fz_sc  = []
    for _ in range(2200):
        fx = rng.uniform(-22.8, 22.8)
        fy = rng.uniform(-20.0, 22.6)
        if -10.5 <= fx <= 12.5 and 10.6 <= fy <= 15.2:
            continue
        if -1.5 <= fx <= 5.5 and 5.6 <= fy <= 12.5:
            continue
        if 16.5 <= fx <= 23.0 and 10.5 <= fy <= 13.0:
            continue
        fz_pos.append((fx, fy, 0.0))
        fz_rot.append((rng.uniform(0.35, 0.85), rng.uniform(-0.3, 0.3), rng.uniform(0.0, 6.283)))
        sc = rng.uniform(0.55, 1.15)
        fz_sc.append((sc, sc, sc))
    me_fz = bpy.data.meshes.new("MicroFuzz_Points_Mesh")
    me_fz.from_pydata(fz_pos, [], [])
    for nm, da in (("f_rot", fz_rot), ("f_sc", fz_sc)):
        a = me_fz.attributes.new(nm, 'FLOAT_VECTOR', 'POINT')
        a.data.foreach_set("vector", [c for v in da for c in v])
    fz_obj = bpy.data.objects.new("Skin_Micro_Fuzz", me_fz)
    link_obj(fz_obj, col)
    fz_mod = fz_obj.modifiers.new("MicroFuzzGN", 'NODES')
    fg = bpy.data.node_groups.new("MicroFuzz_GN", 'GeometryNodeTree')
    fz_mod.node_group = fg
    fg.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    fg.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    FN = fg.nodes; FL = fg.links
    fgi = FN.new("NodeGroupInput"); fgo = FN.new("NodeGroupOutput")
    o_fz = bpy.data.objects.new("_GN_Fuzz", me_fuzz); o_fz.hide_render = True; o_fz.hide_viewport = True; link_obj(o_fz, col)
    oi_fz = FN.new("GeometryNodeObjectInfo"); oi_fz.inputs["Object"].default_value = o_fz
    ar = FN.new("GeometryNodeInputNamedAttribute"); ar.data_type = 'FLOAT_VECTOR'; ar.inputs["Name"].default_value = "f_rot"
    asc = FN.new("GeometryNodeInputNamedAttribute"); asc.data_type = 'FLOAT_VECTOR'; asc.inputs["Name"].default_value = "f_sc"
    fiop = FN.new("GeometryNodeInstanceOnPoints")
    FL.new(fgi.outputs["Geometry"], fiop.inputs["Points"])
    FL.new(oi_fz.outputs["Geometry"], fiop.inputs["Instance"])
    FL.new(ar.outputs["Attribute"], fiop.inputs["Rotation"])
    FL.new(asc.outputs["Attribute"], fiop.inputs["Scale"])
    FL.new(fiop.outputs["Instances"], fgo.inputs["Geometry"])

    return forest_obj, fz_obj, ctrl

def build_hero_hairs(col, mats):
    rng = random.Random(42)
    me_hb = make_hair_mesh("Hair_Hero_Base_Mesh", 1.85, 0.132, 0.0, 0.0, z0=-0.8, taper=0.0, segs=6, ns=10)
    me_ht = make_hair_mesh("Hair_Hero_Top_Mesh", 5.6, 0.132, 0.42, 0.68, z0=0.0, taper=0.62, segs=22, ns=12, wave=0.14)
    hb = bpy.data.objects.new("Hair_Hero_Base", me_hb); hb.location = (1.42, 7.30, 0.0); hb.data.materials.append(mats["hair"]); link_obj(hb, col)
    ht = bpy.data.objects.new("Hair_Hero_Top", me_ht);  ht.location = (1.42, 7.30, 1.05); ht.data.materials.append(mats["hair"]); link_obj(ht, col)

    gap_specs = [(2.72, 10.0, 5.4, 0.095), (2.98, 10.4, 5.1, 0.095), (3.24, 10.9, 5.0, 0.095)]
    gap_pairs = []
    for idx, (hx, hy, hl, d) in enumerate(gap_specs):
        me_gb = make_hair_mesh(f"Hair_Gap_{idx}_Base_Mesh", 1.85, d, 0.0, 0.0, z0=-0.8, taper=0.0, segs=5, ns=8)
        me_gt = make_hair_mesh(f"Hair_Gap_{idx}_Top_Mesh", hl, d, rng.uniform(-0.34, 0.34), rng.uniform(-0.22, 0.45), z0=0.0, taper=0.62, segs=16, ns=10, wave=rng.uniform(0.08, 0.16))
        ob = bpy.data.objects.new(f"Hair_Gap_{idx}_Base", me_gb)
        ot = bpy.data.objects.new(f"Hair_Gap_{idx}", me_gt)
        ob.location = (hx, hy, 0.0); ob.data.materials.append(mats["hair"]); link_obj(ob, col)
        ot.location = (hx, hy, 1.05); ot.data.materials.append(mats["hair"]); link_obj(ot, col)
        gap_pairs.append((ob, ot, hx, hy))
    return (hb, ht), gap_pairs

# -------------------- RAZOR-THIN DIEGETIC CALLOUTS --------------------
def build_diegetic(col, parent, mats):
    cal_root = bpy.data.objects.new("Caliper_Root", None)
    link_obj(cal_root, col)
    cal_root.parent = parent
    cal_root.location = (18.0, 0.0, 0.0)

    bm_j1 = bmesh.new()
    bmesh.ops.create_cube(bm_j1, size=1.0, matrix=Matrix.Translation((0.45, COMB_TIP_Y + 0.05, 1.90)) @ Matrix.Diagonal((1.4, 0.09, 2.75, 1.0)))
    bmesh.ops.create_cube(bm_j1, size=1.0, matrix=Matrix.Translation((0.45, COMB_TIP_Y + 0.24, 3.30)) @ Matrix.Diagonal((1.4, 0.48, 0.18, 1.0)))
    j1 = new_mesh_obj("Caliper_Jaw_Comb", bm_j1, col, mats["caliper_metal"], smooth_deg=35)
    j1.parent = cal_root

    bm_j2 = bmesh.new()
    bmesh.ops.create_cube(bm_j2, size=1.0, matrix=Matrix.Translation((-0.65, CUT_TIP_SAFE_Y - 0.05, 2.40)) @ Matrix.Diagonal((1.2, 0.09, 1.75, 1.0)))
    bmesh.ops.create_cube(bm_j2, size=1.0, matrix=Matrix.Translation((-0.65, CUT_TIP_SAFE_Y - 0.24, 3.30)) @ Matrix.Diagonal((1.2, 0.48, 0.18, 1.0)))
    j2 = new_mesh_obj("Caliper_Jaw_Cutter", bm_j2, col, mats["caliper_metal"], smooth_deg=35)
    j2.parent = cal_root

    bm_sb = bmesh.new()
    bmesh.ops.create_cube(bm_sb, size=1.0, matrix=Matrix.Translation((0.0, (COMB_TIP_Y + CUT_TIP_SAFE_Y) / 2.0, 2.45)) @ Matrix.Diagonal((2.2, 0.48, 0.18, 1.0)))
    sb = new_mesh_obj("Caliper_Spacer_Bar", bm_sb, col, mats["safe_green"], smooth_deg=35)
    sb.parent = cal_root

    ft = bpy.data.curves.new("Caliper_Text_Curve", "FONT")
    ft.body = "0.5 mm"
    ft.size = 0.72
    ft.extrude = 0.04
    ft.bevel_depth = 0.012
    ft.align_x = 'CENTER'
    ft.align_y = 'BOTTOM'
    txt_obj = bpy.data.objects.new("Caliper_Text", ft)
    txt_obj.data.materials.append(mats["safe_green"])
    txt_obj.location = (0.2, 11.75, 3.85)
    txt_obj.rotation_euler = (math.radians(90), 0, math.radians(90))
    link_obj(txt_obj, col)
    txt_obj.parent = cal_root

    # Sleek ultra-thin sapphire gap span hairline bridge at (3.0, 12.15, 1.30)
    bm_gb = bmesh.new()
    bmesh.ops.create_cube(bm_gb, size=1.0, matrix=Matrix.Diagonal((1.12, 0.055, 0.055, 1.0)))
    for sx in (-0.56, 0.56):
        bmesh.ops.create_cube(bm_gb, size=1.0, matrix=Matrix.Translation((sx, 0.0, -0.14)) @ Matrix.Diagonal((0.048, 0.055, 0.34, 1.0)))
    gap_bar = new_mesh_obj("Gap_Span_Bar", bm_gb, col, mats["gap_blue"], smooth_deg=35)
    gap_bar.parent = parent
    gap_bar.location = (3.0, 12.15, 1.30)

    cal_root.scale = (0.001, 0.001, 0.001)
    gap_bar.scale = (0.001, 0.001, 0.001)
    return cal_root, gap_bar

# -------------------- CINEMATIC WARM-BARBERSHOP + STEEL RIM LIGHTING --------------------
def build_lights(col):
    def area(name, loc, target, power, color, size_x, size_y=None):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = power
        ld.color = color
        ld.shape = 'RECTANGLE' if size_y else 'DISK'
        ld.size = size_x
        if size_y:
            ld.size_y = size_y
        obj = bpy.data.objects.new(name, ld)
        link_obj(obj, col)
        obj.location = loc
        direction = Vector(target) - Vector(loc)
        obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        return obj

    # 1. Rich Warm Amber Hero Key (3400K) — sculptural raking contrast against cool steel rim
    area("Key_Warm",   (36.0, 28.0, 26.0),  (0.0, 4.0, 1.0),  14500.0, (1.0, 0.78, 0.52), 22.0, 16.0)
    # 2. Vivid Cool Daylight-Blue Back-Rim (8500K) — makes dark hairs sparkle & brushed chrome POP!
    area("Rim_Cool",   (-28.0, -32.0, 20.0), (0.0, 9.0, 1.2), 21000.0, (0.48, 0.78, 1.0), 34.0, 14.0)
    # 3. Controlled Overhead Strip (NO blowout on 19.2s Cutter_Blade tip bevel!)
    area("Strip_Spec", (4.0, 26.0, 19.0),   (0.0, 10.5, 1.0),  3400.0, (0.90, 0.95, 1.0), 38.0, 7.0)
    # 4. Warm Cutaway Front Fill (reveals dermis, golden fat lobules & hair follicle bulbs vividly!)
    area("Fill_Cut",   (-8.0, 48.0, -2.0),  (0.0, 23.0, -3.5), 6800.0, (1.0, 0.86, 0.74), 34.0, 14.0)
    # 5. Soft Side Skin-Glow Backlight (gentle climax fold translucency, preserves surgical crimson nick!)
    area("Rim_SSS",    (-18.0, 12.0, 5.2),  (2.0, 12.5, 0.8),  1100.0, (1.0, 0.64, 0.42), 14.0, 8.0)

def setup_world_and_render():
    S = bpy.context.scene
    S.render.resolution_x = 1080
    S.render.resolution_y = 1920
    S.render.fps = 30
    S.frame_start = 0
    S.frame_end = 1123

    W = bpy.data.worlds.new("BarberWorld")
    S.world = W
    W.use_nodes = True
    nt = W.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.24
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = load_img("studio_small_09.hdr", "Linear Rec.709")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(115.0))
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # AgX Punchy film look (deep obsidian blacks + vivid jewel-toned contrast!)
    S.view_settings.view_transform = 'AgX'
    for lk in ('AgX - Punchy', 'AgX - High Contrast', 'AgX - Medium High Contrast', 'None'):
        try:
            S.view_settings.look = lk
            break
        except Exception:
            continue
    S.view_settings.exposure = -0.15

    # Compositor subtle Fog Glow bloom (Blender 5.x CPU safe!)
    try:
        S.use_nodes = True
        S.render.compositor_device = 'CPU'
        if hasattr(S, "compositing_node_group"):
            cg = bpy.data.node_groups.new("Comp_V4", 'CompositorNodeTree')
            S.compositing_node_group = cg
            cg.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
            rl = cg.nodes.new("CompositorNodeRLayers")
            gl = cg.nodes.new("CompositorNodeGlare")
            gl.inputs["Type"].default_value = 'Fog Glow'
            gl.inputs["Quality"].default_value = 'Medium'
            gl.inputs["Threshold"].default_value = 1.6
            gl.inputs["Strength"].default_value = 0.18
            gl.inputs["Size"].default_value = 0.65
            go = cg.nodes.new("NodeGroupOutput")
            cg.links.new(rl.outputs["Image"], gl.inputs["Image"])
            cg.links.new(gl.outputs["Image"], go.inputs["Image"])
    except Exception as ex:
        print("Compositor skipped:", ex)

# -------------------- BUILD ALL --------------------
def build_scene():
    clear_scene()
    setup_world_and_render()
    mats = build_materials()

    col_w = get_col("World")
    col_t = get_col("Trimmer")
    col_h = get_col("Hairs")
    col_d = get_col("Diegetic")
    col_l = get_col("Lights")

    build_barber_world(col_w, mats)
    pad = build_skin_block(col_w, mats)

    t_root = bpy.data.objects.new("Trimmer_Root", None)
    link_obj(t_root, col_t)
    c_car = bpy.data.objects.new("Cutter_Carrier", None)
    link_obj(c_car, col_t)
    c_car.parent = t_root

    comb, contact_line = build_comb_blade(col_t, t_root, mats)
    cutter = build_cutter_blade(col_t, c_car, mats)
    body, sc_l, sc_r = build_trimmer_body(col_t, t_root, mats)
    forest_obj, fz_obj, hair_ctrl = build_gn_hair_forest(col_h, mats)
    hero_hair, gap_pairs = build_hero_hairs(col_h, mats)
    cal_root, gap_bar = build_diegetic(col_d, t_root, mats)
    build_lights(col_l)

    cam_tgt = bpy.data.objects.new("Cam_Target", None)
    link_obj(cam_tgt, col_t)
    cam_tgt.location = (-4.0, -24.5, 6.2)

    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.lens = 31.0
    cam_data.clip_start = 0.2
    cam_data.clip_end = 800.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = cam_tgt
    cam_data.dof.aperture_fstop = 1.6
    cam = bpy.data.objects.new("MainCam", cam_data)
    link_obj(cam, col_t)
    cam.location = (48.0, 28.0, 22.5)
    tr = cam.constraints.new("TRACK_TO")
    tr.target = cam_tgt
    tr.track_axis = 'TRACK_NEGATIVE_Z'
    tr.up_axis = 'UP_Y'
    bpy.context.scene.camera = cam

    ns = bpy.app.driver_namespace
    ns["v3"] = {
        "t_root": t_root, "c_car": c_car, "comb": comb, "cutter": cutter,
        "contact_line": contact_line, "sc_l": sc_l, "sc_r": sc_r,
        "pad": pad, "hero_base": hero_hair[0], "hero_top": hero_hair[1],
        "gap_pairs": gap_pairs, "forest_obj": forest_obj, "hair_ctrl": hair_ctrl,
        "cal_root": cal_root, "gap_bar": gap_bar,
        "cam": cam, "cam_tgt": cam_tgt, "mats": mats,
    }
    print(f"BUILT v4 scene: {len(bpy.data.objects)} objs, {len(forest_obj.data.vertices)} forest hairs, {len(fz_obj.data.vertices)} micro-fuzz hairs")
    return ns["v3"]

if __name__ == "__main__":
    build_scene()
