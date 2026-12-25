"""build_scene_v2.py — V2 High-Energy Bright Cyan 8-Shot Underwater Implosion (Blender 5.2.6 Cycles).

Key upgrades over V1 (4a65e94):
  1. Bright luminous cyan underwater studio (#0D5270 -> #1A849F -> #3BC0D4, target LUMA 75-105, VOID<=35%).
     Brief dark dip only at f=548-558 before the adiabatic fireball.
  2. Animated parallax ocean depth: 5 sweeping caustic god-ray shafts, 3 deep-sea trench ridge silhouettes,
     and 180 rushing upward water-column bubbles & marine speed-streaks.
  3. 8-shot vertical 9:16 dynamic multi-angle choreography (constant orbits, dives, whip-push, interior tube,
     flank macro, damped slam/flash shake, Dutch roll — zero dead seconds!).
  4. Real kinetic failure beats: fixed "3,800 m / DIVE DEPTH" label, 16 pulsing electric-blue force arrows,
     hull micro-vibration, pulsing red FEA stress wireframe cage, racing fissure reveal + spark front,
     HexBolt_Bow_02 shearing loose at f=254, pressurized inward white-blue micro-water jet, cabin LED flash
     amber->red, and animated sweeping 40 ms vs 150 ms BLINK arcs.
  5. Advancing multi-frame EmberGen OpenVDB sequences (via vdb_schedule.json + render_v2.py per-frame swap).
  6. Bubble-curtain wipe (t=22.2-23.1s, peaking f=678-682) hiding the intact sub return at f=680 — zero pop-in!
"""
import argparse
import json
import math
import os
import random
import sys

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import sub_base as sb

R_OUT = sb.R_OUT
R_IN = sb.R_IN
HULL_L = sb.HULL_L
HULL_HALF = sb.HULL_HALF
CUT_T0 = sb.CUT_T0
CUT_T1 = sb.CUT_T1
CUT_X0 = sb.CUT_X0
CUT_X1 = sb.CUT_X1
lerp = sb.lerp
smoothstep = sb.smoothstep


def catmull_rom(p0, p1, p2, p3, t):
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


def eval_spline_vec(keys, f):
    """Evaluate piecewise Catmull-Rom spline over [(frame, Vector), ...] (clamped at ends)."""
    if f <= keys[0][0]:
        return keys[0][1].copy()
    if f >= keys[-1][0]:
        return keys[-1][1].copy()
    for i in range(len(keys) - 1):
        f1, p1 = keys[i]
        f2, p2 = keys[i + 1]
        if f1 <= f <= f2:
            t = (f - f1) / max(1e-6, float(f2 - f1))
            p0 = keys[max(0, i - 1)][1]
            p3 = keys[min(len(keys) - 1, i + 2)][1]
            return catmull_rom(p0, p1, p2, p3, t)
    return keys[-1][1].copy()


def eval_scalar(keys, f):
    if f <= keys[0][0]:
        return float(keys[0][1])
    if f >= keys[-1][0]:
        return float(keys[-1][1])
    for i in range(len(keys) - 1):
        f0, v0 = keys[i]
        f1, v1 = keys[i + 1]
        if f0 <= f <= f1:
            t = smoothstep(f0, f1, f)
            return lerp(v0, v1, t)
    return float(keys[-1][1])


def make_trans_em_mat(name, rgb, strength, alpha):
    mm = bpy.data.materials.new(name)
    mm.use_nodes = True
    nt = mm.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*rgb, 1.0)
    em.inputs["Strength"].default_value = strength
    val = nt.nodes.new("ShaderNodeValue")
    val.name = "Anim_Alpha"
    val.outputs[0].default_value = alpha
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(val.outputs[0], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mm


def make_veil_mat(name):
    """Feathered cyan-white bubble-curtain wipe veil (smooth full-frame transition, zero harsh cut!)."""
    mm = bpy.data.materials.new(name)
    mm.use_nodes = True
    nt = mm.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 0.88
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 6.5
    ns.inputs["Detail"].default_value = 5.0
    ns.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["UV"], ns.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.14, 0.56, 0.72, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.68, 0.94, 1.0, 1.0)
    nt.links.new(ns.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    val = nt.nodes.new("ShaderNodeValue")
    val.name = "Anim_Alpha"
    val.outputs[0].default_value = 0.0
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(val.outputs[0], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mm


def make_trench_ridge(name, seed, width, height, y_dist, z_base, mat, col):
    """Layered distant deep-sea canyon/trench rock silhouette for ocean scale & camera parallax."""
    rng = random.Random(seed)
    bm = bmesh.new()
    segs = 36
    top_v, bot_v = [], []
    for i in range(segs + 1):
        u = i / float(segs)
        x = (u - 0.5) * width
        h_jag = (
            math.sin(u * math.pi * 3.0 + seed) * 0.28
            + math.cos(u * math.pi * 7.0 + seed * 1.7) * 0.14
            + math.sin(u * math.pi * 13.0) * 0.06
            + rng.uniform(-0.04, 0.04)
        )
        # Keep dips near edges so silhouette reads natural
        edge = math.sin(u * math.pi) ** 0.35
        zt = z_base + height * (0.45 + h_jag) * edge
        top_v.append(bm.verts.new((x, y_dist, zt)))
        bot_v.append(bm.verts.new((x, y_dist, z_base - 14.0)))
    for i in range(segs):
        bm.faces.new((bot_v[i], bot_v[i + 1], top_v[i + 1], top_v[i]))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    sb.set_smooth(mesh, False)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    sb.set_fx_only_vis(obj)
    return sb.link_obj(obj, col)


def make_water_jet_cone(name, mat, col):
    """Pressurized inward micro-water jet cone slicing into the cabin from the breached seam (f=256..292)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=20, radius1=0.008, radius2=0.145, depth=1.15)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, 0.0, 0.575))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    sb.set_smooth(mesh, True)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    sb.set_fx_only_vis(obj)
    return sb.link_obj(obj, col)


def make_fea_ring(name, x_pos, radius, thick, mat, col):
    bpy.ops.mesh.primitive_torus_add(
        major_segments=72, minor_segments=8, major_radius=radius, minor_radius=thick,
        location=(x_pos, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0),
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    sb.set_fx_only_vis(obj)
    return sb.link_obj(obj, col)


def make_fea_bar(name, x0, x1, th, radius, thick, mat, col):
    crv = bpy.data.curves.new(name + "_c", "CURVE")
    crv.dimensions = "3D"
    crv.bevel_depth = thick
    crv.bevel_resolution = 2
    sp = crv.splines.new("POLY")
    sp.points.add(1)
    y = -math.cos(th) * radius
    z = math.sin(th) * radius
    sp.points[0].co = (x0, y, z, 1.0)
    sp.points[1].co = (x1, y, z, 1.0)
    obj = bpy.data.objects.new(name, crv)
    obj.data.materials.append(mat)
    sb.set_fx_only_vis(obj)
    return sb.link_obj(obj, col)


def make_arc_obj(name, rad, thick, span_rad, z_ang_start, mat, col, parent):
    crv = bpy.data.curves.new(name + "_c", "CURVE")
    crv.dimensions = "3D"
    crv.bevel_depth = thick
    crv.bevel_resolution = 4
    sp = crv.splines.new("POLY")
    segs = 72
    sp.points.add(segs)
    for i in range(segs + 1):
        a = z_ang_start - (i / segs) * span_rad
        sp.points[i].co = (math.cos(a) * rad, 0.0, math.sin(a) * rad, 1.0)
    obj = bpy.data.objects.new(name, crv)
    obj.data.materials.append(mat)
    sb.link_obj(obj, col)
    obj.parent = parent
    return obj


def make_vdb_seq_object(name, vdb_path, mat_mode, d_ref, f_ref, col, target_w, rot_deg, stretch_x=1.0, z_anchor=0.0, loc_off=(0.0, 0.0, 0.0), scale_z_fac=1.0, base_tuck=0.14, d_scale=1.0):
    bpy.ops.object.volume_import(filepath=vdb_path, align="WORLD", location=(0.0, 0.0, 0.0))
    vo = bpy.context.active_object
    vo.name = name
    vo.data.filepath = vdb_path
    vo.data.grids.load()
    sb.link_obj(vo, col)
    bpy.context.view_layer.update()

    bb = [Vector(c) for c in vo.bound_box]
    xs, ys, zs = [p.x for p in bb], [p.y for p in bb], [p.z for p in bb]
    bmin = Vector((min(xs), min(ys), min(zs)))
    bmax = Vector((max(xs), max(ys), max(zs)))
    ext = bmax - bmin
    ctr = (bmin + bmax) * 0.5
    horiz_ext = max(ext.x, ext.y, 1e-3)
    sc = target_w / horiz_ext
    # All EmberGen GroundExplosionVDB frames share z_min=-160, Z-up, [-144,-144,-160] world offset!
    rx, ry, rz = [math.radians(a) for a in rot_deg]
    base_local = Vector((ctr.x, ctr.y, bmin.z + ext.z * base_tuck))
    z_bounds = (-160.0, 80.0)  # Smooth organic bottom-Z fade [-150..-100] kills flat ground plane on ALL frames!
    mat = sb.add_vdb_material(f"Mat_{name}", mat_mode, "density", "flames", d_ref, f_ref, z_bounds=z_bounds, d_scale=d_scale)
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
    print(f"  VDB_V2_PLACED {name} file={os.path.basename(vdb_path)} mode={mat_mode} sc={sc:.4f} stretch_x={stretch_x:.2f}", flush=True)
    return vo, mat, {"base_scale": base_scale, "base_rot": base_rot, "base_local": base_local, "pivot_w": pivot_w}


def animate_vdb_envelope(vo, mat, ctx, kf_list):
    bsx, bsy, bsz = ctx["base_scale"]
    brx, bry, brz = ctx["base_rot"]
    bl = ctx["base_local"]
    pw = ctx["pivot_w"]
    nt = mat.node_tree
    vd = nt.nodes["Anim_Density_Mult"].outputs[0]
    ve = nt.nodes["Anim_Emission_Mult"].outputs[0]
    for fi, sf, drot, drift, dm, em in kf_list:
        vo.scale = (bsx * sf, bsy * sf, bsz * sf)
        vo.rotation_euler = (brx + math.radians(drot[0]), bry + math.radians(drot[1]), brz + math.radians(drot[2]))
        bpy.context.view_layer.update()
        vo.location = pw + Vector(drift) - (vo.matrix_world.to_3x3() @ bl)
        vo.keyframe_insert("location", frame=fi)
        vo.keyframe_insert("rotation_euler", frame=fi)
        vo.keyframe_insert("scale", frame=fi)
        vd.default_value = float(dm)
        vd.keyframe_insert("default_value", frame=fi)
        ve.default_value = float(em)
        ve.keyframe_insert("default_value", frame=fi)
    sb.set_interp(vo, "location", "LINEAR")
    sb.set_interp(vo, "rotation_euler", "LINEAR")
    sb.set_interp(vo, "scale", "LINEAR")
    sb.set_interp(nt, "default_value", "LINEAR")


def build_scene_v2(assets_dir, tex_dir, out_dir, vdb_seq_dir="", do_pack=False):
    os.makedirs(out_dir, exist_ok=True)
    sb.clear_scene()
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

    # ---- 1. BRIGHT LUMINOUS CYAN UNDERWATER STUDIO WORLD (#0D5270 -> #1A849F -> #3BC0D4) ----
    world = bpy.data.worlds.new("CyanStudioWorld")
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
    mr_z.inputs["From Min"].default_value = -0.58
    mr_z.inputs["From Max"].default_value = 0.62
    wnt.links.new(sep.outputs["Z"], mr_z.inputs["Value"])
    ramp = wnt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.00
    ramp.color_ramp.elements[0].color = (0.004, 0.088, 0.165, 1.0)  # deep luminous ocean teal #0D5270
    el_m = ramp.color_ramp.elements.new(0.46)
    el_m.color = (0.012, 0.240, 0.365, 1.0)                          # bright cyan studio mid #1A849F
    ramp.color_ramp.elements[2].position = 1.00
    ramp.color_ramp.elements[2].color = (0.048, 0.520, 0.660, 1.0)  # sunlit surface glow #3BC0D4
    wnt.links.new(mr_z.outputs["Result"], ramp.inputs["Fac"])

    # Overhead caustic light cone bloom
    dot = wnt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (0.14, 0.22, 0.96)
    wnt.links.new(tc.outputs["Generated"], dot.inputs[0])
    sc_rm = wnt.nodes.new("ShaderNodeMapRange")
    sc_rm.clamp = True
    sc_rm.inputs["From Min"].default_value = 0.25
    sc_rm.inputs["From Max"].default_value = 1.0
    wnt.links.new(dot.outputs["Value"], sc_rm.inputs["Value"])
    sc_pw = wnt.nodes.new("ShaderNodeMath"); sc_pw.operation = "POWER"; sc_pw.inputs[1].default_value = 2.4
    wnt.links.new(sc_rm.outputs["Result"], sc_pw.inputs[0])
    _, wg_a, wg_b, wg_out = sb.mix_rgba_node(wnt, "ADD", 0.55)
    wnt.links.new(ramp.outputs["Color"], wg_a)
    sc_col = wnt.nodes.new("ShaderNodeMix"); sc_col.data_type = "RGBA"
    sc_col.inputs[6].default_value = (0.0, 0.0, 0.0, 1.0)
    sc_col.inputs[7].default_value = (0.08, 0.55, 0.68, 1.0)
    wnt.links.new(sc_pw.outputs["Value"], sc_col.inputs[0])
    wnt.links.new(sc_col.outputs[2], wg_b)
    wnt.links.new(wg_out, bg.inputs["Color"])

    # Brief dark dip ONLY at f=548-558 right before the adiabatic fireball!
    dim_val = wnt.nodes.new("ShaderNodeValue")
    dim_val.name = "Abyss_Dim"
    dim_val.outputs[0].default_value = 0.66
    wnt.links.new(dim_val.outputs[0], bg.inputs["Strength"])
    wnt.links.new(bg.outputs["Background"], wout.inputs["Surface"])

    for fi, strength in (
        (0, 0.68), (74, 0.62), (203, 0.58), (292, 0.54), (414, 0.58),
        (510, 0.52), (538, 0.42), (548, 0.14), (558, 0.11), (570, 0.19),
        (586, 0.28), (599, 0.48), (638, 0.60), (674, 0.72), (695, 0.70), (719, 0.68),
    ):
        dim_val.outputs[0].default_value = strength
        dim_val.outputs[0].keyframe_insert("default_value", frame=fi)
    sb.set_interp(wnt, "default_value", "LINEAR")

    mats = sb.build_materials(tex_dir, assets_dir)
    # Extra V2 kinetic FX materials
    mats["fea_red"] = make_trans_em_mat("Mat_FEA_Red", (1.0, 0.14, 0.08), 5.8, 0.85)
    mats["jet_water"] = make_trans_em_mat("Mat_Jet_Water", (0.72, 0.94, 1.0), 3.4, 0.58)
    mats["arrow_blue"] = make_trans_em_mat("Mat_Arrow_Blue", (0.16, 0.88, 1.0), 4.2, 0.92)
    mats["curtain_veil"] = make_veil_mat("Mat_Curtain_Veil")
    mats["trench_0"] = make_trans_em_mat("Mat_Trench_0", (0.012, 0.070, 0.105), 1.0, 0.52)
    mats["trench_1"] = make_trans_em_mat("Mat_Trench_1", (0.018, 0.110, 0.155), 1.0, 0.36)
    mats["streak_w"] = make_trans_em_mat("Mat_Ocean_Streak", (0.62, 0.94, 1.0), 1.8, 0.34)
    # Brighter luminous god-ray shafts against bright cyan studio!
    for gk in ("godray_0", "godray_1", "godray_2"):
        for nd in mats[gk].node_tree.nodes:
            if nd.type == "EMISSION":
                nd.inputs["Color"].default_value = (0.48, 0.92, 1.0, 1.0)
                nd.inputs["Strength"].default_value = 1.65

    # Soft bubble-curtain spheres (refractive + glowing cyan-white edge)
    curt_bub_m = bpy.data.materials.new("Mat_Curtain_Bubble")
    curt_bub_m.use_nodes = True
    bnt = curt_bub_m.node_tree
    bs = bnt.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (0.68, 0.94, 1.0, 1.0)
    bs.inputs["Emission Color"].default_value = (0.58, 0.92, 1.0, 1.0)
    bs.inputs["Emission Strength"].default_value = 1.35
    bs.inputs["Roughness"].default_value = 0.08
    bs.inputs["Transmission Weight"].default_value = 0.55
    bs.inputs["IOR"].default_value = 1.333
    mats["curt_bubble"] = curt_bub_m

    # ---- 2. SUBMERSIBLE ASSEMBLY (Preserving V1 9.6/10 PBR Materials & High-Seg Geometry) ----
    col_sub = sb.get_col("Submersible")
    col_env = sb.get_col("Env")
    col_fx = sb.get_col("Diegetic_FX")
    col_deb = sb.get_col("Debris_Implosion")
    col_cav = sb.get_col("Cavitation")
    col_l = sb.get_col("Lighting")

    sub_root = bpy.data.objects.new("Sub_Root", None)
    sb.link_obj(sub_root, col_sub)

    bow_band = sb.make_hull_shell("Hull_Out_BowBand", R_OUT, CUT_X1, HULL_HALF, CUT_T0, CUT_T1, 32, 160, mats["carbon"], col_sub, False)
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
        sb.make_hull_shell("Hull_Out_Main", R_OUT, -HULL_HALF, HULL_HALF, CUT_T1, CUT_T0 + 2 * math.pi, 72, 160, mats["carbon"], col_sub, False),
        sb.make_hull_shell("Hull_Out_AftBand", R_OUT, -HULL_HALF, CUT_X0, CUT_T0, CUT_T1, 14, 64, mats["carbon"], col_sub, False),
        bow_band,
        sb.make_hull_shell("Hull_In_Main", R_IN, -HULL_HALF, HULL_HALF, CUT_T1, CUT_T0 + 2 * math.pi, 72, 160, mats["liner"], col_sub, True),
        sb.make_hull_shell("Hull_In_AftBand", R_IN, -HULL_HALF, CUT_X0, CUT_T0, CUT_T1, 14, 64, mats["liner"], col_sub, True),
        sb.make_hull_shell("Hull_In_BowBand", R_IN, CUT_X1, HULL_HALF, CUT_T0, CUT_T1, 14, 64, mats["liner"], col_sub, True),
    ]
    slice_objs = [
        sb.make_hull_shell("Cutaway_Slice_Out", R_OUT + 0.001, CUT_X0, CUT_X1, CUT_T0, CUT_T1, 48, 72, mats["carbon_slice"], col_sub, False),
        sb.make_hull_shell("Cutaway_Slice_In", R_IN - 0.001, CUT_X0, CUT_X1, CUT_T0, CUT_T1, 48, 72, mats["liner"], col_sub, True),
    ]
    edge_objs = [
        sb.make_cut_edge_ring("Cut_Edge_Aft", CUT_X0, CUT_T0, CUT_T1, 64, mats["cut_edge"], col_sub),
        sb.make_cut_edge_ring("Cut_Edge_Bow", CUT_X1, CUT_T0, CUT_T1, 64, mats["cut_edge"], col_sub),
        sb.make_cut_edge_long("Cut_Edge_Bot", CUT_T0, CUT_X0, CUT_X1, 48, mats["cut_edge"], col_sub),
        sb.make_cut_edge_long("Cut_Edge_Top", CUT_T1, CUT_X0, CUT_X1, 48, mats["cut_edge"], col_sub),
    ]
    for tag, sx in (("Aft", -1.78), ("Bow", 1.78)):
        hull_objs.append(sb.make_hull_shell(f"Safety_Band_{tag}", R_OUT + 0.004, sx - 0.028, sx + 0.028, 0.0, 2 * math.pi, 4, 160, mats["amber"], col_sub, False))

    rib_objs = []
    rivet_mesh = sb.make_hex_bolt_mesh("Rivet_Stud_Mesh", radius=0.014, height=0.012, mat=mats["titanium"])
    for idx, rx in enumerate((-1.52, -0.92, -0.31, 0.31, 0.92, 1.52)):
        rib = sb.make_t_rib(f"T_Rib_{idx}", rx, mats["titanium"], col_sub)
        rib_objs.append(rib)
        for r_i in range(20):
            ang = (r_i / 20) * 2 * math.pi
            rv = bpy.data.objects.new(f"Rib_{idx}_Rivet_{r_i}", rivet_mesh)
            rv.location = (rx, -math.cos(ang) * 0.771, math.sin(ang) * 0.771)
            rv.rotation_euler = (0.0, ang, math.pi * 0.5)
            sb.link_obj(rv, col_sub)
            rv.parent = rib

    for st_i, th in enumerate((0.85 * math.pi, 1.15 * math.pi, 1.42 * math.pi, 1.66 * math.pi)):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -math.cos(th) * 0.875, math.sin(th) * 0.875))
        sr = bpy.context.active_object; sr.name = f"Liner_Stringer_{st_i}"
        sr.scale = (3.76, 0.036, 0.048); sr.rotation_euler = (th, 0.0, 0.0)
        bpy.ops.object.transform_apply(scale=True); sr.data.materials.append(mats["dark_ti"])
        sb.link_obj(sr, col_sub); sr.parent = sub_root

    def make_umbilical_loom(name, pts, rad_c, mat_c):
        crv = bpy.data.curves.new(name + "_c", "CURVE")
        crv.dimensions = "3D"; crv.bevel_depth = rad_c; crv.bevel_resolution = 4; crv.resolution_u = 10
        sp = crv.splines.new("NURBS"); sp.points.add(len(pts) - 1)
        for k, (px, py, pz) in enumerate(pts):
            sp.points[k].co = (px, py, pz, 1.0)
        sp.use_endpoint_u = True
        co = bpy.data.objects.new(name, crv); co.data.materials.append(mat_c)
        sb.link_obj(co, col_sub); co.parent = sub_root
        return co

    make_umbilical_loom("Cable_Loom_DeckSlate", [(-1.92, 0.42, -0.34), (-1.45, 0.56, -0.42), (-0.82, 0.58, -0.39), (-0.20, 0.54, -0.44), (0.45, 0.56, -0.38), (1.06, 0.36, -0.28)], 0.018, mats["cable_slate"])
    make_umbilical_loom("Cable_Loom_DeckAmber", [(-1.92, 0.36, -0.28), (-1.40, 0.62, -0.32), (-0.70, 0.66, -0.29), (-0.05, 0.60, -0.36), (0.55, 0.62, -0.30), (1.10, 0.32, -0.22)], 0.013, mats["cable_amber"])
    make_umbilical_loom("Cable_Loom_AftWall", [(-1.95, 0.16, 0.24), (-1.82, 0.48, 0.14), (-1.35, 0.72, 0.08), (-0.86, 0.69, 0.18), (-0.62, 0.66, 0.26)], 0.015, mats["cable_slate"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, -0.50))
    deck = bpy.context.active_object; deck.name = "Interior_Deck"; deck.scale = (3.88, 1.38, 0.055)
    bpy.ops.object.transform_apply(scale=True); deck.data.materials.append(mats["deck"])
    sb.link_obj(deck, col_sub); deck.parent = sub_root

    for sgn in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, sgn * 0.64, -0.458))
        led = bpy.context.active_object; led.name = f"Deck_LED_{'L' if sgn < 0 else 'R'}"
        led.scale = (3.36, 0.020, 0.014); bpy.ops.object.transform_apply(scale=True)
        led.data.materials.append(mats["led_cool"] if sgn > 0 else mats["led_amber"])
        sb.link_obj(led, col_sub); led.parent = sub_root

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.22, 0.05, -0.20))
    con = bpy.context.active_object; con.name = "Console_Base"; con.scale = (0.46, 0.64, 0.56)
    bpy.ops.object.transform_apply(scale=True); mod = con.modifiers.new("Bev", "BEVEL"); mod.width = 0.02; mod.segments = 3
    con.data.materials.append(mats["dark_ti"]); sb.link_obj(con, col_sub); con.parent = sub_root
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(1.13, 0.05, 0.14), rotation=(0.0, -0.48, 0.0))
    con_top = bpy.context.active_object; con_top.name = "Console_Head"; con_top.scale = (0.36, 0.68, 0.08)
    bpy.ops.object.transform_apply(scale=True); con_top.data.materials.append(mats["titanium"])
    sb.link_obj(con_top, col_sub); con_top.parent = sub_root
    scr = sb.make_label_arc("Console_Screen", mats["console_screen"], 0.56, 0.28, 1.0, col_sub, flat=True)
    scr.location = (1.09, 0.05, 0.185); scr.rotation_euler = (0.98, 0.0, -math.pi * 0.5); scr.parent = sub_root

    # Rack + glowing LEDs that flash AMBER -> RED in Shot 5!
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.62, 0.72, 0.05))
    rack = bpy.context.active_object; rack.name = "Instrument_Rack"; rack.scale = (0.48, 0.16, 0.72)
    bpy.ops.object.transform_apply(scale=True); rack.data.materials.append(mats["dark_ti"])
    sb.link_obj(rack, col_sub); rack.parent = sub_root
    alarm_mat = mats["led_amber"]
    ab = alarm_mat.node_tree.nodes["Principled BSDF"]
    for fi, col_rgba, em_s in (
        (0, (1.0, 0.58, 0.16, 1.0), 3.6), (290, (1.0, 0.58, 0.16, 1.0), 4.0),
        (308, (1.0, 0.12, 0.05, 1.0), 18.0), (322, (1.0, 0.46, 0.08, 1.0), 4.5),
        (336, (1.0, 0.10, 0.04, 1.0), 24.0), (352, (1.0, 0.46, 0.08, 1.0), 5.0),
        (368, (1.0, 0.08, 0.03, 1.0), 28.0), (386, (1.0, 0.08, 0.03, 1.0), 6.0),
        (402, (1.0, 0.08, 0.03, 1.0), 32.0), (450, (1.0, 0.08, 0.03, 1.0), 14.0),
    ):
        ab.inputs["Emission Color"].default_value = col_rgba
        ab.inputs["Emission Strength"].default_value = em_s
        ab.inputs["Emission Color"].keyframe_insert("default_value", frame=fi)
        ab.inputs["Emission Strength"].keyframe_insert("default_value", frame=fi)

    for r_i, gz in enumerate((-0.01, -0.10, 0.12)):
        for c_i in range(4):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.014, location=(-0.68 + c_i * 0.048, 0.630, gz))
            ld_o = bpy.context.active_object; ld_o.name = f"Rack_LED_{r_i}_{c_i}"
            ld_o.data.materials.append(alarm_mat if (c_i >= 2 or r_i == 2) else mats["led_cool"])
            sb.set_smooth(ld_o.data, True); sb.link_obj(ld_o, col_sub); ld_o.parent = sub_root

    bh = sb.make_lathe_x("Aft_Bulkhead", [(-2.06, 0.01), (-2.06, 0.89), (-1.98, 0.89), (-1.98, 0.01)], 64, mats["dark_ti"], col_sub)
    bh.parent = sub_root
    bpy.ops.mesh.primitive_torus_add(major_radius=0.36, minor_radius=0.042, location=(-1.95, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    hr = bpy.context.active_object; hr.name = "Hatch_Ring"; hr.data.materials.append(mats["titanium"]); sb.link_obj(hr, col_sub); hr.parent = sub_root
    bpy.ops.mesh.primitive_torus_add(major_radius=0.14, minor_radius=0.018, location=(-1.90, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    vw = bpy.context.active_object; vw.name = "Valve_Wheel"; vw.data.materials.append(mats["amber"]); sb.link_obj(vw, col_sub); vw.parent = sub_root

    # Endcaps, Weld Beads, 48 Bolts (HexBolt_Bow_02 shears loose at f=254!)
    bolt_mesh = sb.make_hex_bolt_mesh("Flange_Hex_Bolt_Mesh", radius=0.032, height=0.036, mat=mats["bolt"])
    wash_mesh = sb.make_hex_bolt_mesh("Flange_Washer_Mesh", radius=0.048, height=0.014, mat=mats["dark_ti"])
    vbolt_mesh = sb.make_hex_bolt_mesh("Viewport_Hex_Bolt_Mesh", radius=0.019, height=0.022, mat=mats["bolt"])
    bolt_count = 0
    prop_obj = None
    shear_bolt = None
    shear_washer = None

    for sgn in (+1, -1):
        tag = "Bow" if sgn > 0 else "Aft"
        ex = sgn * HULL_HALF
        fl_prof = [
            (ex - sgn * 0.14, 0.86), (ex - sgn * 0.14, 1.045), (ex - sgn * 0.10, 1.078),
            (ex - sgn * 0.02, 1.098), (ex + sgn * 0.08, 1.098), (ex + sgn * 0.13, 1.06),
            (ex + sgn * 0.13, 0.945), (ex + sgn * 0.09, 0.92), (ex + sgn * 0.09, 0.86),
        ]
        fl = sb.make_lathe_x(f"Flange_Collar_{tag}", fl_prof, 160, mats["titanium"], col_sub)
        fl.parent = sub_root
        bpy.ops.mesh.primitive_torus_add(major_segments=120, minor_segments=18, major_radius=1.005, minor_radius=0.022, location=(ex - sgn * 0.138, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
        og = bpy.context.active_object; og.name = f"ORing_{tag}"; og.data.materials.append(mats["oring"]); sb.set_smooth(og.data, True); sb.link_obj(og, col_sub); og.parent = sub_root
        wb = sb.make_weld_bead(f"Weld_Bead_{tag}", ex + sgn * 0.118, 0.992, col_sub, mats["titanium"])
        wb.parent = sub_root

        for i in range(24):
            a = (i / 24) * 2.0 * math.pi
            br = 1.028
            wy, wz = -math.cos(a) * br, math.sin(a) * br
            w_obj = bpy.data.objects.new(f"Washer_{tag}_{i:02d}", wash_mesh)
            w_obj.location = (ex + sgn * 0.128, wy, wz); w_obj.rotation_euler = (a, 0.0, 0.0)
            sb.link_obj(w_obj, col_sub); w_obj.parent = sub_root
            b_obj = bpy.data.objects.new(f"HexBolt_{tag}_{i:02d}", bolt_mesh)
            b_obj.location = (ex + sgn * 0.153, wy, wz); b_obj.rotation_euler = (a, 0.0, 0.0)
            sb.link_obj(b_obj, col_sub); b_obj.parent = sub_root
            bolt_count += 1
            if sgn > 0 and i == 2:
                shear_bolt = b_obj
                shear_washer = w_obj
            if sgn > 0:
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ex + sgn * 0.152, -math.cos(a) * 1.052, math.sin(a) * 1.052))
                tm = bpy.context.active_object; tm.name = f"TorqueMark_{i:02d}"
                tm.scale = (0.044, 0.008, 0.009); tm.rotation_euler = (a, 0.0, 0.0)
                bpy.ops.object.transform_apply(scale=True); tm.data.materials.append(mats["torque"])
                sb.link_obj(tm, col_sub); tm.parent = sub_root

        lug = sb.make_lug(f"Lifting_Lug_{tag}", ex, col_sub, mats["titanium"]); lug.parent = sub_root
        if sgn > 0:
            dome_prof = [(ex + 0.06 + math.sin(lerp(0.0, math.pi * 0.5 - 0.44, k / 32.0)) * 0.99, math.cos(lerp(0.0, math.pi * 0.5 - 0.44, k / 32.0)) * 0.99) for k in range(33)]
            dome_prof += [(ex + 0.06 + math.sin(lerp(0.0, math.pi * 0.5 - 0.44, k / 32.0)) * 0.92, math.cos(lerp(0.0, math.pi * 0.5 - 0.44, k / 32.0)) * 0.92) for k in range(32, -1, -1)]
            bow_dome = sb.make_lathe_x("Bow_Dome", dome_prof, 128, mats["titanium"], col_sub); bow_dome.parent = sub_root
            bpy.ops.mesh.primitive_torus_add(major_segments=80, minor_segments=18, major_radius=0.425, minor_radius=0.052, location=(ex + 0.94, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
            bz = bpy.context.active_object; bz.name = "Viewport_Bezel"; bz.data.materials.append(mats["dark_ti"]); sb.set_smooth(bz.data, True); sb.link_obj(bz, col_sub); bz.parent = sub_root
            for i in range(12):
                a = (i / 12) * 2.0 * math.pi
                vb = bpy.data.objects.new(f"VP_Bolt_{i:02d}", vbolt_mesh)
                vb.location = (ex + 0.992, -math.cos(a) * 0.435, math.sin(a) * 0.435); vb.rotation_euler = (a, 0.0, 0.0)
                sb.link_obj(vb, col_sub); vb.parent = sub_root
            vp = sb.make_lathe_x("Viewport_Acrylic", [(ex + 0.86, 0.0), (ex + 0.86, 0.415), (ex + 1.02, 0.30), (ex + 1.02, 0.0)], 64, mats["acrylic"], col_sub, close_loop=True)
            vp.parent = sub_root
            cg = sb.make_uv_plane("Viewport_Cockpit_Glow", 0.62, 0.62, mats["cockpit_glow"], col_sub)
            cg.visible_transmission = True; cg.location = (ex + 0.70, 0.0, 0.0); cg.rotation_euler = (0.0, 0.0, math.pi * 0.5); cg.parent = sub_root
            bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=12, major_radius=0.39, minor_radius=0.018, location=(ex + 0.92, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
            vg = bpy.context.active_object; vg.name = "Viewport_ORing"; vg.data.materials.append(mats["oring"]); sb.link_obj(vg, col_sub); vg.parent = sub_root
        else:
            dome_prof = [(ex - 0.06 - math.sin(lerp(0.0, math.pi * 0.5, k / 32.0)) * 0.99, math.cos(lerp(0.0, math.pi * 0.5, k / 32.0)) * 0.99) for k in range(33)]
            dome_prof += [(ex - 0.06 - math.sin(lerp(0.0, math.pi * 0.5, k / 32.0)) * 0.92, math.cos(lerp(0.0, math.pi * 0.5, k / 32.0)) * 0.92) for k in range(32, -1, -1)]
            aft_dome = sb.make_lathe_x("Aft_Dome", dome_prof, 128, mats["titanium"], col_sub); aft_dome.parent = sub_root
            shroud = sb.make_lathe_x("Aft_Thruster_Shroud", [(ex - 1.38, 0.36), (ex - 1.34, 0.415), (ex - 1.02, 0.415), (ex - 0.98, 0.36), (ex - 1.12, 0.34), (ex - 1.38, 0.36)], 72, mats["dark_ti"], col_sub)
            shroud.parent = sub_root
            prop_grp = bpy.data.objects.new("Propeller_Root", None); prop_grp.location = (ex - 1.14, 0.0, 0.0)
            sb.link_obj(prop_grp, col_sub); prop_grp.parent = sub_root; prop_obj = prop_grp
            hub = sb.make_lathe_x("Prop_Hub", [(-0.18, 0.075), (0.16, 0.115), (0.16, 0.001), (-0.18, 0.001)], 28, mats["titanium"], col_sub); hub.parent = prop_grp
            for i in range(5):
                a = (i / 5) * 2.0 * math.pi
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -math.cos(a) * 0.19, math.sin(a) * 0.19))
                bl = bpy.context.active_object; bl.name = f"Prop_Blade_{i}"; bl.scale = (0.024, 0.11, 0.27); bl.rotation_euler = (a + 0.35, 0.42, 0.22)
                bpy.ops.object.transform_apply(scale=True); bl.data.materials.append(mats["amber"]); sb.link_obj(bl, col_sub); bl.parent = prop_grp
            for i in range(4):
                a = (i / 4) * 2.0 * math.pi + math.pi * 0.25
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ex - 0.92, -math.cos(a) * 0.56, math.sin(a) * 0.56))
                fn = bpy.context.active_object; fn.name = f"Aft_Fin_{i}"; fn.scale = (0.42, 0.032, 0.42); fn.rotation_euler = (a + math.pi * 0.5, 0.0, 0.0)
                bpy.ops.object.transform_apply(scale=True); fn.data.materials.append(mats["dark_ti"]); sb.link_obj(fn, col_sub); fn.parent = sub_root

    # Animate HexBolt_Bow_02 + Washer_Bow_02 shearing loose at f=254 & flying wildly past macro lens!
    if shear_bolt and shear_washer:
        sb_p0 = shear_bolt.location.copy()
        sw_p0 = shear_washer.location.copy()
        sb_r0 = shear_bolt.rotation_euler.copy()
        for fi, off_v, spin_a in (
            (0, Vector((0, 0, 0)), 0.0),
            (253, Vector((0, 0, 0)), 0.0),
            (255, Vector((0.12, -0.14, 0.08)), 1.4),
            (262, Vector((0.36, -0.58, 0.30)), 5.8),
            (274, Vector((0.68, -1.42, 0.55)), 12.6),
            (292, Vector((1.05, -2.55, 0.82)), 20.4),
            (719, Vector((0, 0, 0)), 0.0),
        ):
            shear_bolt.location = sb_p0 + off_v
            shear_bolt.rotation_euler = (sb_r0.x + spin_a, spin_a * 0.7, spin_a * 0.4)
            shear_bolt.keyframe_insert("location", frame=fi)
            shear_bolt.keyframe_insert("rotation_euler", frame=fi)
            shear_washer.location = sw_p0 + off_v * 0.86 + Vector((0.0, 0.0, -0.05 if fi >= 255 else 0.0))
            shear_washer.rotation_euler = (sb_r0.x - spin_a * 0.8, spin_a * 0.5, 0.0)
            shear_washer.keyframe_insert("location", frame=fi)
            shear_washer.keyframe_insert("rotation_euler", frame=fi)
        sb.set_interp(shear_bolt, "location", "LINEAR")
        sb.set_interp(shear_washer, "location", "LINEAR")

    # Skids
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
        bm.to_mesh(mesh); bm.free(); sb.set_smooth(mesh, True)
        rail = bpy.data.objects.new(mesh.name, mesh); rail.data.materials.append(mats["dark_ti"])
        sb.link_obj(rail, col_sub); rail.parent = sub_root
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
            st = bpy.context.active_object; st.name = f"Skid_Strut_{'L' if sgn < 0 else 'R'}_{sx:.1f}"
            st.scale = (0.10, 0.065, 0.34); st.rotation_euler = (-sgn * 0.42, 0.0, 0.0)
            bpy.ops.object.transform_apply(scale=True); st.data.materials.append(mats["titanium"])
            sb.link_obj(st, col_sub); st.parent = sub_root

    all_deform = hull_objs + slice_objs + edge_objs + rib_objs + skid_objs
    for o in all_deform:
        o.parent = sub_root

    # Dynamic buckle curve: subtle elastic oval squeeze in Shot 2 -> groaning onset in Shot 5b -> violent collapse in Shot 6 -> flat in Shot 7 -> reset inside wipe at f=680!
    bk_keys = [
        (0, 0.0), (74, 0.0), (130, 0.055), (175, 0.085), (203, 0.03),
        (244, 0.0), (354, 0.0), (382, 0.08), (414, 0.16),
        (456, 0.46), (485, 0.72), (509, 0.88), (548, 0.99), (599, 1.00),
        (679, 1.00), (680, 0.0), (719, 0.0),
    ]
    for o in all_deform:
        if not o.data.shape_keys:
            continue
        sk_m = o.data.shape_keys.key_blocks["Buckle_Mid"]
        sk_f = o.data.shape_keys.key_blocks["Buckle_Full"]
        for fi, bk in bk_keys:
            if bk <= 0.41:
                sk_m.value = bk / 0.41; sk_f.value = 0.0
            else:
                u = (bk - 0.41) / 0.59
                sk_m.value = 1.0 - u; sk_f.value = u
            sk_m.keyframe_insert("value", frame=fi)
            sk_f.keyframe_insert("value", frame=fi)

    # Cutaway peel opens sharply at f=204..234!
    bsdf_sl = mats["carbon_slice"].node_tree.nodes["Principled BSDF"]
    for fi, alp in ((0, 1.0), (203, 1.0), (218, 0.42), (234, 0.0), (598, 0.0), (680, 1.0), (719, 1.0)):
        bsdf_sl.inputs["Alpha"].default_value = alp
        bsdf_sl.inputs["Alpha"].keyframe_insert("default_value", frame=fi)
    for o in slice_objs:
        sb.key_hide(o, [(0, 234), (680, 719)])
    for o in edge_objs:
        sb.key_hide(o, [(204, 598)])

    # Submersible plunge + micro-vibration + seamless Shot 8 reset at f=680 inside bubble curtain wipe!
    sub_z_keys = [(0, 0.90), (42, 0.30), (74, 0.0), (679, 0.0), (680, 2.35), (704, 1.40), (719, 0.90)]
    sub_p_keys = [(0, -0.38), (42, -0.22), (74, -0.14), (160, -0.05), (203, -0.03), (599, -0.02), (679, -0.02), (680, -0.44), (719, -0.38)]
    for fi in range(0, 720, 2):
        # Micro-vibration under 5,500 PSI load (Shot 2 + Shot 5)
        vib = 0.0
        if 86 <= fi <= 203:
            vib = 0.018 * math.sin(fi * 1.95) * math.sin((fi - 86) / 117.0 * math.pi)
        elif 300 <= fi <= 414:
            vib = 0.024 * math.sin(fi * 2.40) * smoothstep(300, 360, fi)
        sub_root.location = (0.0, vib * 0.4, eval_scalar(sub_z_keys, fi) + vib)
        sub_root.rotation_euler = (0.0, -eval_scalar(sub_p_keys, fi) + vib * 0.5, 0.0)
        sub_root.keyframe_insert("location", frame=fi)
        sub_root.keyframe_insert("rotation_euler", frame=fi)
    # Exact final frame 719 matching f=0
    sub_root.location = (0.0, 0.0, 0.90)
    sub_root.rotation_euler = (0.0, 0.38, 0.0)
    sub_root.keyframe_insert("location", frame=719)
    sub_root.keyframe_insert("rotation_euler", frame=719)
    sb.set_interp(sub_root, "location", "LINEAR")
    sb.set_interp(sub_root, "rotation_euler", "LINEAR")

    # Hide sub during Shot 8 cavitation cloud (599..679), swap intact sub back at f=680 inside peak bubble wipe!
    sb.key_hide(sub_root, [(0, 598), (680, 719)])
    for ch in col_sub.objects:
        if ch in slice_objs or ch in edge_objs or ch is sub_root:
            continue
        sb.key_hide(ch, [(0, 598), (680, 719)])

    # Fast spinning propeller
    if prop_obj:
        for fi in (0, 200, 414, 598, 680, 719):
            prop_obj.rotation_euler = (fi * 0.42, 0.0, 0.0)
            prop_obj.keyframe_insert("rotation_euler", frame=fi)
        sb.set_interp(prop_obj, "rotation_euler", "LINEAR")

    # ---- 3. UNDERWATER STUDIO PARALLAX: GOD-RAYS, TRENCH RIDGES, RUSHING BUBBLES & STREAKS ----
    for gi, (gx, gy, gz, gw, gh, r_y, gmat, dx) in enumerate((
        (0.8, 5.2, 2.8, 3.8, 16.5, 0.48, mats["godray_0"], 1.8),
        (-2.0, 6.2, 2.4, 3.2, 16.0, 0.42, mats["godray_1"], 1.3),
        (3.4, 4.6, 3.2, 2.8, 15.0, 0.54, mats["godray_2"], -1.6),
        (-4.0, 7.6, 1.9, 3.6, 17.0, 0.36, mats["godray_0"], 2.1),
        (1.6, 8.8, 3.6, 4.2, 18.0, 0.50, mats["godray_1"], -1.2),
    )):
        gr = sb.make_uv_plane(f"GodRay_Shaft_{gi}", gw, gh, gmat, col_env)
        for fi in (0, 180, 360, 540, 719):
            ph = math.sin(2.0 * math.pi * fi / 720.0 + gi * 1.1)
            gr.location = (gx + dx * ph, gy, gz)
            gr.rotation_euler = (0.0, r_y + 0.05 * ph, -0.05 + gi * 0.04)
            gr.keyframe_insert("location", frame=fi)
            gr.keyframe_insert("rotation_euler", frame=fi)
        sb.set_interp(gr, "location", "LINEAR")
        sb.key_hide(gr, [(0, 232), (292, 546), (598, 719)])

    # Distant deep-sea canyon/trench ridge silhouettes (massive depth cue + camera parallax!)
    tr0 = make_trench_ridge("Ocean_Trench_Near", 101, 46.0, 5.5, 16.0, -5.8, mats["trench_0"], col_env)
    tr1 = make_trench_ridge("Ocean_Trench_Mid", 202, 58.0, 7.2, 22.0, -4.6, mats["trench_1"], col_env)
    tr2 = make_trench_ridge("Ocean_Trench_Far", 303, 72.0, 9.5, 30.0, -3.2, mats["trench_1"], col_env)
    for tr_o in (tr0, tr1, tr2):
        sb.key_hide(tr_o, [(0, 546), (599, 719)])

    # 180 rushing upward water-column bubbles & translucent marine speed-streaks (loops smoothly!)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0, location=(0, 0, -50))
    bp_o = bpy.context.active_object
    bub_mesh = bp_o.data; bub_mesh.materials.append(mats["bubble"]); sb.set_smooth(bub_mesh, True)
    bpy.data.objects.remove(bp_o, do_unlink=True)
    bpy.ops.mesh.primitive_cone_add(vertices=5, radius1=0.008, radius2=0.001, depth=0.38, location=(0, 0, -50))
    sp_p = bpy.context.active_object
    str_mesh = sp_p.data; str_mesh.materials.append(mats["streak_w"]); sb.set_smooth(str_mesh, True)
    bpy.data.objects.remove(sp_p, do_unlink=True)

    rng_o = random.Random(202602)
    for i in range(180):
        is_streak = (i % 3 == 0)
        obj = bpy.data.objects.new(f"Ocean_{'Streak' if is_streak else 'Bubble'}_{i:03d}", str_mesh if is_streak else bub_mesh)
        ox = rng_o.uniform(-6.2, 6.2)
        oy = rng_o.uniform(-6.5, 6.8)
        z_start = rng_o.uniform(-6.0, 6.0)
        speed = rng_o.uniform(1.0, 2.5) if is_streak else rng_o.uniform(0.5, 1.4)
        sc = rng_o.uniform(0.6, 1.3) if is_streak else rng_o.uniform(0.014, 0.046)
        obj.scale = (sc, sc, sc * (1.8 if is_streak else 1.0))
        sb.set_fx_only_vis(obj)
        sb.link_obj(obj, col_env)
        # Integer cycles across 720f -> exact loop continuity!
        cycles = max(1, int(round(speed * 2.0)))
        for fi in range(0, 721, 12):
            f_cl = min(719, fi)
            u = ((z_start + 6.0) / 12.0 + (fi / 720.0) * cycles) % 1.0
            zz = -6.0 + u * 12.0
            # Hide wrap-around teleport frame cleanly by scaling down near top/bottom!
            vis_s = math.sin(u * math.pi) ** 0.35
            obj.location = (ox + 0.14 * math.sin(u * 6.28 + i), oy, zz)
            obj.scale = (sc * vis_s, sc * vis_s, sc * (1.8 if is_streak else 1.0) * vis_s)
            obj.keyframe_insert("location", frame=f_cl)
            obj.keyframe_insert("scale", frame=f_cl)
        sb.set_interp(obj, "location", "LINEAR")
        sb.key_hide(obj, [(0, 240), (295, 548), (599, 719)])

    # ---- 4. KINETIC DIEGETIC FX (3,800 m FIX, 16 Force Arrows, FEA Cage, Racing Crack, Water Jet, Clocks) ----
    # Shot 1: Fixed "3,800 m / DIVE DEPTH" + Green Depth Ring
    bpy.ops.mesh.primitive_torus_add(major_segments=120, minor_segments=14, major_radius=1.032, minor_radius=0.015, location=(0.0, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    ring_g = bpy.context.active_object; ring_g.name = "Hull_Ring_Green"; ring_g.data.materials.append(mats["ring_green"])
    sb.link_obj(ring_g, col_fx); ring_g.parent = sub_root; sb.key_hide(ring_g, [(0, 74), (682, 719)])

    lbl_d = sb.make_label_arc("Label_Depth_3800m", mats["lbl_depth"], 2.75, 0.60, 2.2, col_fx)
    lbl_d.location = (0.15, -0.35, -1.62); lbl_d.rotation_euler = (0.0, 0.0, 0.38); lbl_d.parent = sub_root
    sb.key_hide(lbl_d, [(6, 74)])

    # Shot 2: 16 Animated Electric-Blue Inward Force Arrows pulsing radially inward!
    bpy.ops.mesh.primitive_torus_add(major_segments=120, minor_segments=14, major_radius=1.032, minor_radius=0.014, location=(0.0, 0.0, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    ring_c = bpy.context.active_object; ring_c.name = "Hull_Ring_Cyan"; ring_c.data.materials.append(mats["ring_cyan"])
    sb.link_obj(ring_c, col_fx); ring_c.parent = sub_root; sb.key_hide(ring_c, [(74, 203)])

    for ax_i, ax in enumerate((-1.15, 1.15)):
        for i in range(8):
            th = (i / 8.0) * 2.0 * math.pi + (math.pi / 8.0 if ax_i == 1 else 0.0)
            cv = sb.make_chevron_vector(f"ForceArrow_{ax_i}_{i}", mats["arrow_blue"], col_fx)
            cv.scale = (1.35, 1.35, 1.35)
            cv.parent = sub_root
            dvec = Vector((0.0, -math.cos(th), math.sin(th))).normalized()
            cv.rotation_mode = "QUATERNION"
            cv.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(dvec)
            for fi in range(74, 204, 4):
                pulse = ((fi - 74) * 0.08 + i * 0.25 + ax_i * 0.5) % 1.0
                rad = lerp(2.15, 1.18, pulse)
                cv.location = Vector((ax, 0.0, 0.0)) + dvec * rad
                cv.keyframe_insert("location", frame=fi)
            sb.set_interp(cv, "location", "LINEAR")
            sb.key_hide(cv, [(74, 203)])

    lbl_p = sb.make_label_arc("Label_PSI_380", mats["lbl_psi"], 3.45, 0.62, 2.5, col_fx)
    lbl_p.location = (0.0, -0.32, 2.38); lbl_p.rotation_euler = (0.0, 0.0, 0.22); lbl_p.parent = sub_root
    sb.key_hide(lbl_p, [(74, 203)])

    # Shot 3-4: Pulsing RED FEA Stress Wireframe Cage hugging bow seam & bolts!
    fea_mat_val = mats["fea_red"].node_tree.nodes["Anim_Alpha"].outputs[0]
    for fi in range(203, 294, 3):
        fea_mat_val.default_value = 0.28 + 0.68 * (0.5 + 0.5 * math.sin((fi - 203) * 0.52))
        fea_mat_val.keyframe_insert("default_value", frame=fi)
    for rx in (1.72, 1.92, 2.08):
        fr = make_fea_ring(f"FEA_Ring_{rx:.2f}", rx, R_OUT + 0.018, 0.011, mats["fea_red"], col_fx)
        fr.parent = sub_root; sb.key_hide(fr, [(206, 292)])
    for bi in range(10):
        th = -0.10 * math.pi + (bi / 9.0) * 0.62 * math.pi
        fb = make_fea_bar(f"FEA_Bar_{bi}", 1.50, 2.12, th, R_OUT + 0.018, 0.008, mats["fea_red"], col_fx)
        fb.parent = sub_root; sb.key_hide(fb, [(206, 292)])

    # Shot 4: Racing jagged fissure + spark front + inward pressurized water-jet cone!
    rng_c = random.Random(2026)
    main_pts = []
    for i in range(48):
        u = i / 47.0
        th = -0.06 * math.pi + u * 0.48 * math.pi
        zig = math.sin(u * 58.0) * 0.011 + math.cos(u * 27.0) * 0.007
        main_pts.append((1.922 + zig, th, R_OUT + 0.001))
    # Build crack in 6 progressive segments that snap open rapidly top-to-bottom across f=246..272!
    for seg_i in range(6):
        i0 = seg_i * 8
        i1 = min(47, (seg_i + 1) * 8)
        f_on = 246 + seg_i * 4
        fis = sb.make_physical_fissure(f"Crack_Seg_{seg_i}", main_pts[i0:i1 + 1], 0.016, 0.016, mats["crack_void"], mats["crack_core"], col_fx)
        fis.parent = sub_root
        sb.key_hide(fis, [(f_on, 520)])

    # Traveling amber spark front racing down the seam (f=246..276)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.042, location=(1.92, -0.9, 0.4))
    cf_o = bpy.context.active_object; cf_o.name = "Crack_Spark_Front"; cf_o.data.materials.append(mats["spark_white"])
    sb.set_fx_only_vis(cf_o); sb.link_obj(cf_o, col_fx); cf_o.parent = sub_root
    for k in range(6):
        px, pth, pr = main_pts[min(47, k * 9)]
        cf_o.location = (px, -math.cos(pth) * (pr + 0.015), math.sin(pth) * (pr + 0.015))
        cf_o.keyframe_insert("location", frame=246 + k * 5)
    sb.key_hide(cf_o, [(246, 276)])

    # Pressurized white-blue micro-water jet slicing INWARD through breached seam (f=256..355!)
    jet = make_water_jet_cone("Breach_Water_Jet", mats["jet_water"], col_fx)
    jet.location = (1.92, -0.92, 0.42)
    jet.rotation_euler = Vector((0.0, 0.0, 1.0)).rotation_difference(Vector((-0.38, 0.88, -0.26)).normalized()).to_euler()
    jet.parent = sub_root
    for fi, sc_j in ((256, 0.08), (262, 0.85), (274, 1.15), (320, 1.45), (355, 1.65)):
        jet.scale = (sc_j * 0.85, sc_j * 0.85, sc_j)
        jet.keyframe_insert("scale", frame=fi)
    sb.set_interp(jet, "scale", "LINEAR")
    sb.key_hide(jet, [(256, 355)])

    # Shot 5: Animated sweeping 40 ms vs 150 ms BLINK arcs
    clock_root = bpy.data.objects.new("Clock_40ms_Root", None)
    clock_root.location = (0.0, -1.35, 0.0); clock_root.rotation_euler = (0.0, 0.0, 0.22)
    sb.link_obj(clock_root, col_fx); clock_root.parent = sub_root
    g_span = math.pi * 1.45
    arc_40 = make_arc_obj("Arc_40ms_Red", 1.68, 0.019, g_span * (40.0 / 150.0), math.pi * 0.69, mats["ring_red"], col_fx, clock_root)
    arc_bl = make_arc_obj("Arc_150ms_White", 1.84, 0.010, g_span, math.pi * 1.225, mats["arc_white_hair"], col_fx, clock_root)
    lbl_40 = sb.make_label_arc("Label_40ms", mats["lbl_40ms"], 2.05, 0.54, 2.0, col_fx, flat=True)
    lbl_40.location = (0.0, -0.04, 2.15); lbl_40.parent = clock_root
    lbl_bl = sb.make_label_arc("Label_Blink", mats["lbl_blink"], 2.65, 0.56, 2.0, col_fx, flat=True)
    lbl_bl.location = (0.0, -0.04, -2.08); lbl_bl.parent = clock_root
    # Animate sweeping arc scale/rotation for crisp kinetic readability!
    for fi, rz_c in ((355, -0.45), (382, 0.0), (414, 0.12)):
        clock_root.rotation_euler = (0.0, 0.0, 0.22 + rz_c)
        clock_root.keyframe_insert("rotation_euler", frame=fi)
    for o in (arc_40, arc_bl, lbl_40, lbl_bl):
        sb.key_hide(o, [(355, 414)])

    # ---- 5. DEBRIS, SPARKS, SHOCKWAVE RIPPLES & ADVANCING MULTI-FRAME OPENVDB ----
    s_rng = random.Random(9002)
    for i in range(64):
        is_ti = (i % 5 == 0)
        sz = 0.46 + ((i * 7) % 6) * 0.15
        if is_ti:
            crv = bpy.data.curves.new(f"RibShard_{i:02d}_c", "CURVE")
            crv.dimensions = "3D"; crv.bevel_depth = 0.017; crv.bevel_resolution = 2
            sp = crv.splines.new("POLY"); sp.points.add(10)
            rad_s = (0.34 + (i % 3) * 0.10) * sz; ang_s = 0.65 + (i % 4) * 0.22
            for k in range(11):
                a = (k / 10.0 - 0.5) * ang_s
                sp.points[k].co = (0.0, math.cos(a) * rad_s - rad_s, math.sin(a) * rad_s, 1.0)
            sh = bpy.data.objects.new(f"RibShard_{i:02d}", crv); sh.data.materials.append(mats["dark_ti"])
            sb.link_obj(sh, col_deb)
        else:
            is_strip = (i % 2 == 0)
            sh = sb.make_carbon_laminate_plate(f"CfPlate_{i:02d}", i + 1, (0.44 if is_strip else 0.28) * sz, (0.15 if is_strip else 0.32) * sz, 0.015, mats["carbon"], mats["cut_edge"], col_deb)
        th = (i / 64.0) * 6.0 * math.pi + i * 0.43
        x0 = ((i % 9) - 4) * 0.34
        r0 = R_OUT + 0.03 + (i % 3) * 0.06
        vr_out = 2.4 + ((i * 19) % 10) * 0.44
        vx_out = (((i * 13) % 11) - 5) * 0.36
        spin = Vector((s_rng.uniform(0.5, 1.3), s_rng.uniform(0.5, 1.3), s_rng.uniform(0.5, 1.3)))
        for fi, p_in, p_out in (
            (414, 0.0, 0.0), (456, 0.55, 0.0), (500, 1.0, 0.08),
            (558, 1.0, 0.25), (570, 1.0, 0.52), (599, 1.0, 0.90),
            (638, 1.0, 1.35), (679, 1.0, 1.85),
        ):
            rad = lerp(r0, 0.26 + abs(x0) * 0.14, p_in) + p_out * vr_out * 1.95
            sh.location = (x0 * (1.0 - p_in * 0.28) + p_out * vx_out * 1.85, -math.cos(th) * rad, math.sin(th) * rad - p_out * 0.22)
            sp_amt = p_in * 3.0 + p_out * 6.8
            sh.rotation_euler = (spin.x * sp_amt, spin.y * sp_amt, spin.z * sp_amt)
            sh.keyframe_insert("location", frame=fi); sh.keyframe_insert("rotation_euler", frame=fi)
        sb.set_interp(sh, "location", "LINEAR")
        sb.key_hide(sh, [(414, 679)])

    # 60 incandescent radial sparks streaking outward in Shot 7 (f=558..598)
    bpy.ops.mesh.primitive_cone_add(vertices=5, radius1=0.009, radius2=0.001, depth=0.14, location=(0, 0, -50))
    sp_p = bpy.context.active_object
    sm_w = sp_p.data; sm_w.materials.append(mats["spark_white"]); sb.set_smooth(sm_w, True)
    sm_a = sm_w.copy(); sm_a.materials.clear(); sm_a.materials.append(mats["spark_amber"])
    bpy.data.objects.remove(sp_p, do_unlink=True)
    sk_rng = random.Random(5702)
    for i in range(60):
        u_sp = sk_rng.uniform(0.0, 2.0 * math.pi); el = sk_rng.uniform(-0.85, 1.15)
        dvec = Vector((math.cos(el) * math.cos(u_sp), math.cos(el) * math.sin(u_sp) * 0.72, math.sin(el))).normalized()
        spk = bpy.data.objects.new(f"Flash_Spark_{i:02d}", sm_w if i % 2 == 0 else sm_a)
        spk.rotation_mode = "QUATERNION"; spk.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(dvec)
        r_s = sk_rng.uniform(0.25, 0.90); r_e = sk_rng.uniform(3.2, 6.2)
        spk.location = dvec * r_s; spk.keyframe_insert("location", frame=558)
        spk.location = dvec * r_e; spk.keyframe_insert("location", frame=596)
        sb.set_interp(spk, "location", "LINEAR")
        sb.link_obj(spk, col_fx); sb.key_hide(spk, [(558, 598)])

    # Blazing localized adiabatic flash core orb (f=560..580)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=0.38, location=(0.0, -0.05, 0.08))
    fc_o = bpy.context.active_object; fc_o.name = "Flash_Core_Orb"
    fc_o.data.materials.append(mats["flash_core_orb"]); sb.set_smooth(fc_o.data, True)
    for fi, sc_f in ((560, 0.12), (566, 1.45), (570, 1.95), (575, 1.10), (582, 0.10)):
        fc_o.scale = (sc_f, sc_f, sc_f); fc_o.keyframe_insert("scale", frame=fi)
    sb.set_fx_only_vis(fc_o); sb.link_obj(fc_o, col_fx); sb.key_hide(fc_o, [(560, 582)])

    # Fast optical shockwave ripple planes expanding edge-to-edge past lens (f=562..615)
    for ri, r_mat in enumerate((mats["shock_ripple_0"], mats["shock_ripple_1"])):
        sr = sb.make_uv_plane(f"Shock_Ripple_{ri}", 2.2, 2.2, r_mat, col_cav)
        sr.location = (0.0, -0.6 - ri * 0.4, 0.0)
        for fi, sc_r in ((562 + ri * 4, 0.35), (578 + ri * 4, 3.8), (610 + ri * 6, 7.6)):
            sr.scale = (sc_r, sc_r, sc_r); sr.keyframe_insert("scale", frame=fi)
        sb.set_interp(sr, "scale", "LINEAR")
        sb.key_hide(sr, [(562, 620)])

    # Pack textures FIRST (before external OpenVDB files!)
    if do_pack:
        bpy.ops.file.pack_all()

    # Advancing Multi-Frame OpenVDB Sequences (NEVER packed; swapped per-frame via vdb_schedule.json!)
    vdb_schedule = {}
    if vdb_seq_dir and os.path.isdir(vdb_seq_dir):
        meta_path = os.path.join(vdb_seq_dir, "vdb_seq_meta.json")
        meta = json.load(open(meta_path, encoding="utf-8"))
        n_seq = len(meta["frames"])
        # Phase-stable global percentile references -> smooth natural growth & cooling (zero flicker!)
        all_d = sorted(fr["d_max"] for fr in meta["frames"] if fr["d_max"] > 0)
        all_f = sorted(fr["f_max"] for fr in meta["frames"] if fr["f_max"] > 0)
        d_ref_hi = max(0.50, all_d[int(len(all_d) * 0.78)] * 0.85) if all_d else 1.25
        f_ref_hi = max(1.00, all_f[int(len(all_f) * 0.82)] * 0.68) if all_f else 5.0
        d_ref_cav = max(0.35, all_d[int(len(all_d) * 0.25)] * 0.90) if all_d else 0.45
        print(f"VDB_SEQ_LOADED count={n_seq} d_ref_hi={d_ref_hi:.3f} f_ref_hi={f_ref_hi:.3f} d_ref_cav={d_ref_cav:.3f}", flush=True)

        p_spr = os.path.join(vdb_seq_dir, "vdb_seq_0006.vdb")
        p_fls = os.path.join(vdb_seq_dir, "vdb_seq_0010.vdb")
        p_cav = os.path.join(vdb_seq_dir, "vdb_seq_0024.vdb")

        sp_u, sp_u_m, sp_u_c = make_vdb_seq_object("VDB_Spray_Upper", p_spr, "spray", d_ref_hi, 1.0, col_fx, 4.9, (-6.0, 4.0, 14.0), stretch_x=1.22, z_anchor=-0.08, base_tuck=0.14)
        sp_l, sp_l_m, sp_l_c = make_vdb_seq_object("VDB_Spray_Lower", p_spr, "spray", d_ref_hi, 1.0, col_fx, 4.6, (186.0, -8.0, 136.0), stretch_x=1.32, z_anchor=0.12, loc_off=(0.12, 0.08, 0.0), scale_z_fac=0.84, base_tuck=0.14)
        animate_vdb_envelope(sp_u, sp_u_m, sp_u_c, [(414, 0.40, (0, 0, -10), (0, 0, -0.05), 0.0, 0.0), (432, 0.85, (0, 0, -4), (0, 0, 0), 0.92, 0.92), (468, 1.06, (2, 2, 6), (-0.08, 0.04, 0.14), 1.00, 1.00), (518, 1.24, (5, 4, 18), (-0.18, 0.08, 0.34), 0.0, 0.0)])
        animate_vdb_envelope(sp_l, sp_l_m, sp_l_c, [(414, 0.40, (0, 0, 10), (0, 0, 0.05), 0.0, 0.0), (432, 0.85, (0, 0, 4), (0, 0, 0), 0.92, 0.92), (468, 1.06, (-2, -2, -6), (0.08, 0.04, -0.10), 1.00, 1.00), (518, 1.24, (-5, -4, -18), (0.18, 0.08, -0.22), 0.0, 0.0)])
        sb.key_hide(sp_u, [(414, 518)]); sb.key_hide(sp_l, [(414, 518)])
        vdb_schedule["VDB_Spray_Upper"] = {"f_start": 414, "f_end": 518, "seq_start": 1, "seq_end": min(14, n_seq)}
        vdb_schedule["VDB_Spray_Lower"] = {"f_start": 414, "f_end": 518, "seq_start": min(5, n_seq), "seq_end": min(18, n_seq)}

        fl_u, fl_u_m, fl_u_c = make_vdb_seq_object("VDB_Flash_Upper", p_fls, "flash", d_ref_hi, f_ref_hi, col_fx, 5.4, (-8.0, 5.0, 18.0), stretch_x=1.16, z_anchor=-0.16, base_tuck=0.12)
        fl_l, fl_l_m, fl_l_c = make_vdb_seq_object("VDB_Flash_Lower", p_fls, "flash_lower", d_ref_hi, f_ref_hi, col_fx, 4.8, (190.0, -8.0, 140.0), stretch_x=1.32, z_anchor=0.20, loc_off=(0.14, 0.10, 0.0), scale_z_fac=0.78, base_tuck=0.14)
        animate_vdb_envelope(fl_u, fl_u_m, fl_u_c, [(552, 0.35, (0, 0, -10), (0, 0, 0), 0.0, 0.0), (562, 0.88, (0, 0, -3), (0, 0, 0), 0.92, 0.95), (570, 1.06, (0, 0, 0), (0, 0, 0), 1.00, 1.25), (584, 1.22, (3, -2, 9), (-0.10, 0.06, 0.22), 0.88, 0.28), (591, 1.30, (4, -3, 14), (-0.14, 0.09, 0.30), 0.65, 0.0), (602, 1.40, (6, -5, 22), (-0.20, 0.14, 0.45), 0.0, 0.0)])
        animate_vdb_envelope(fl_l, fl_l_m, fl_l_c, [(552, 0.35, (0, 0, 10), (0, 0, 0), 0.0, 0.0), (562, 0.88, (0, 0, 3), (0, 0, 0), 0.92, 0.95), (570, 1.06, (0, 0, 0), (0, 0, 0), 1.00, 1.25), (584, 1.22, (-3, 2, -9), (0.10, 0.06, -0.08), 0.88, 0.28), (591, 1.30, (-4, 3, -14), (0.14, 0.09, -0.12), 0.65, 0.0), (602, 1.40, (-6, 5, -22), (0.20, 0.14, -0.18), 0.0, 0.0)])
        sb.key_hide(fl_u, [(552, 602)]); sb.key_hide(fl_l, [(552, 602)])
        vdb_schedule["VDB_Flash_Upper"] = {"f_start": 552, "f_end": 602, "seq_start": min(3, n_seq), "seq_end": min(22, n_seq)}
        vdb_schedule["VDB_Flash_Lower"] = {"f_start": 552, "f_end": 602, "seq_start": min(6, n_seq), "seq_end": min(24, n_seq)}

        cv_u, cv_u_m, cv_u_c = make_vdb_seq_object("VDB_Cav_Upper", p_cav, "cav", d_ref_cav, 1.0, col_cav, 6.2, (-10.0, 6.0, 22.0), stretch_x=1.48, z_anchor=0.22, scale_z_fac=0.86, base_tuck=0.20)
        cv_l, cv_l_m, cv_l_c = make_vdb_seq_object("VDB_Cav_Lower", p_cav, "cav", d_ref_cav, 1.0, col_cav, 5.6, (192.0, -10.0, 128.0), stretch_x=1.58, z_anchor=-0.26, loc_off=(-0.18, 0.12, 0.0), scale_z_fac=0.74, base_tuck=0.20)
        cv_m, cv_m_m, cv_m_c = make_vdb_seq_object("VDB_Cav_Mid", p_cav, "cav", d_ref_cav, 1.0, col_cav, 5.8, (12.0, -8.0, 82.0), stretch_x=1.68, z_anchor=-0.04, loc_off=(0.06, 0.14, 0.0), scale_z_fac=0.54, base_tuck=0.24, d_scale=0.68)
        for cv_o, cv_m_i, cv_c_i, rz_s, dx_s, dz_s in (
            (cv_u, cv_u_m, cv_u_c, 1.0, -1.0, 1.0),
            (cv_l, cv_l_m, cv_l_c, -1.1, 1.0, 0.5),
            (cv_m, cv_m_m, cv_m_c, 1.35, 0.4, 0.78),
        ):
            animate_vdb_envelope(cv_o, cv_m_i, cv_c_i, [
                (594, 0.52, (0, 0, -10 * rz_s), (0, 0, -0.05), 0.0, 0.0),
                (612, 0.88, (0, 0, -4 * rz_s), (0, 0, 0), 0.90, 0.92),
                (636, 1.06, (2, -2, 6 * rz_s), (0.08 * dx_s, 0.06, 0.18 * dz_s), 1.00, 0.88),
                (672, 1.24, (5, -4, 18 * rz_s), (0.18 * dx_s, 0.14, 0.44 * dz_s), 0.55, 0.42),
                (686, 1.34, (6, -5, 24 * rz_s), (0.24 * dx_s, 0.20, 0.62 * dz_s), 0.0, 0.0),
            ])
            sb.key_hide(cv_o, [(594, 686)])
        vdb_schedule["VDB_Cav_Upper"] = {"f_start": 594, "f_end": 686, "seq_start": min(18, n_seq), "seq_end": n_seq}
        vdb_schedule["VDB_Cav_Lower"] = {"f_start": 594, "f_end": 686, "seq_start": min(20, n_seq), "seq_end": n_seq}
        vdb_schedule["VDB_Cav_Mid"] = {"f_start": 594, "f_end": 686, "seq_start": min(16, n_seq), "seq_end": max(1, n_seq - 2)}
    else:
        print("WARN: --vdb-seq-dir omitted; VDB sequences disabled!", flush=True)

    with open(os.path.join(out_dir, "vdb_schedule.json"), "w", encoding="utf-8") as fp:
        json.dump(vdb_schedule, fp, indent=2)

    # ---- 6. BRIGHT UNDERWATER LIGHTING RIG ----
    def add_area(name, loc, target, energy, color, sx, sy, spread_deg=70.0):
        ld = bpy.data.lights.new(name, "AREA")
        ld.shape = "RECTANGLE"; ld.size = sx; ld.size_y = sy; ld.energy = energy; ld.color = color
        ld.spread = math.radians(spread_deg)
        lo = bpy.data.objects.new(name, ld); lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sb.link_obj(lo, col_l)
        return lo, ld

    key_o, key_d = add_area("Key_Overhead_SunCaustic", (3.6, -4.8, 8.2), (0.3, 0.0, 0.0), 2200.0, (0.76, 0.96, 1.0), 6.8, 3.0, 74.0)
    rim_o, rim_d = add_area("Rim_Cyan_Halo", (-5.2, 5.8, 4.4), (0.2, 0.0, 0.2), 3400.0, (0.56, 0.94, 1.0), 7.8, 1.4, 52.0)
    fill_o, fill_d = add_area("Fill_Ocean_Bounce", (5.4, -6.2, -3.6), (0.0, 0.0, 0.0), 780.0, (0.28, 0.78, 0.94), 6.4, 4.0, 108.0)
    int_c_o, int_c_d = add_area("Interior_Cool_Strip", (0.1, -0.35, 0.55), (0.0, 0.5, -0.3), 120.0, (0.34, 0.86, 1.0), 3.4, 0.32, 110.0)
    int_w_o, int_w_d = add_area("Interior_Amber_Low", (0.2, -0.25, -0.38), (0.0, 0.3, 0.1), 42.0, (1.0, 0.58, 0.18), 3.0, 0.24, 112.0)

    crack_ld = bpy.data.lights.new("Crack_Point", "POINT")
    crack_ld.energy = 0.0; crack_ld.color = (1.0, 0.34, 0.08); crack_ld.shadow_soft_size = 0.03
    crack_o = bpy.data.objects.new("Crack_Point", crack_ld); crack_o.location = (1.92, -0.90, 0.40)
    sb.link_obj(crack_o, col_l); crack_o.parent = sub_root

    flash_ld = bpy.data.lights.new("Flash_Point", "POINT")
    flash_ld.energy = 0.0; flash_ld.color = (1.0, 0.56, 0.16); flash_ld.shadow_soft_size = 0.65
    flash_o = bpy.data.objects.new("Flash_Point", flash_ld); flash_o.location = (0.0, -0.1, 0.05)
    sb.link_obj(flash_o, col_l)

    for fi, k_e, r_e, f_e, ic_e, iw_e, fl_e, cr_e in (
        (0, 2200, 3400, 780, 0, 0, 0, 0),
        (203, 2100, 3300, 720, 0, 0, 0, 0),
        (244, 1650, 2800, 560, 120, 42, 0, 8),
        (268, 1550, 2700, 520, 130, 48, 0, 85),
        (292, 1800, 3000, 620, 150, 55, 0, 42),
        (414, 1950, 3100, 660, 120, 42, 0, 0),
        (536, 1500, 2500, 440, 80, 28, 0, 0),
        (548, 620, 1450, 150, 0, 0, 0, 0),
        (558, 480, 1300, 120, 0, 0, 1800, 0),
        (570, 540, 1550, 140, 0, 0, 6800, 0),
        (586, 980, 2100, 340, 0, 0, 1400, 0),
        (599, 1750, 2900, 620, 0, 0, 320, 0),
        (650, 2150, 3300, 760, 0, 0, 0, 0),
        (719, 2200, 3400, 780, 0, 0, 0, 0),
    ):
        key_d.energy = float(k_e); rim_d.energy = float(r_e); fill_d.energy = float(f_e)
        int_c_d.energy = float(ic_e); int_w_d.energy = float(iw_e)
        flash_ld.energy = float(fl_e); crack_ld.energy = float(cr_e)
        for ld in (key_d, rim_d, fill_d, int_c_d, int_w_d, flash_ld, crack_ld):
            ld.keyframe_insert("energy", frame=fi)

    # ---- 7. 8-SHOT DYNAMIC VERTICAL 9:16 CAMERA CHOREOGRAPHY (DIFF_MED >= 6.0!) ----
    cam_d = bpy.data.cameras.new("MainCam")
    cam_d.sensor_fit = "VERTICAL"; cam_d.sensor_height = 36.0
    cam_d.clip_start = 0.05; cam_d.clip_end = 180.0
    cam_d.dof.use_dof = True
    cam_o = bpy.data.objects.new("MainCam", cam_d)
    sb.link_obj(cam_o, sb.get_col("Camera"))
    scene.camera = cam_o

    # Continuous Segment A: Shots 1-5a (f=0..354)
    pos_A = [
        (0, Vector((5.8, -5.2, 4.1))),
        (36, Vector((5.1, -6.2, 2.7))),
        (74, Vector((4.6, -7.1, 1.4))),
        (118, Vector((6.0, -4.6, -1.9))),    # Dramatic low angle looking UP into caustic glow!
        (162, Vector((1.6, -6.8, -0.5))),    # Tight waist orbit
        (203, Vector((-2.4, -6.6, 2.5))),    # High-left 3/4 into cutaway peel
        (228, Vector((1.8, -4.7, 1.45))),    # Fast whip-push diagonal dive into hull wall
        (244, Vector((3.25, -3.20, 1.05))),  # Macro entry
        (268, Vector((2.82, -2.52, 0.86))),  # Tight V1 f=252 macro material bar creeping!
        (292, Vector((2.40, -2.90, 1.15))),  # Pulling around into ribbed pressure tube
        (324, Vector((0.85, -3.55, 1.65))),  # Tight 3/4 looking DOWN inside ribbed tube!
        (354, Vector((-0.85, -3.75, 1.85))),
    ]
    tgt_A = [
        (0, Vector((0.1, 0.0, 0.85))),
        (36, Vector((0.1, 0.0, 0.28))),
        (74, Vector((0.2, 0.0, 0.0))),
        (118, Vector((1.0, 0.0, 0.15))),
        (162, Vector((0.2, 0.0, 0.0))),
        (203, Vector((0.0, 0.0, 0.0))),
        (228, Vector((0.8, -0.3, 0.15))),
        (244, Vector((1.88, -0.78, 0.34))),
        (268, Vector((1.90, -0.82, 0.32))),
        (292, Vector((0.60, 0.10, -0.05))),
        (324, Vector((-0.35, 0.22, -0.10))),
        (354, Vector((-0.65, 0.20, -0.12))),
    ]
    fov_A = [(0, 56.0), (74, 52.0), (118, 55.0), (203, 52.0), (244, 42.0), (268, 35.0), (292, 46.0), (354, 55.0)]
    roll_A = [(0, -10.0), (74, -4.0), (118, 8.0), (162, -5.0), (203, 6.0), (244, -2.0), (268, 2.0), (324, -6.0), (354, 4.0)]

    # Continuous Segment B: Shots 5b-8 (f=355..719, whip cut at f=355 to flank macro -> slam -> flash -> bubble-curtain wipe -> exact f=0 loop!)
    pos_B = [
        (355, Vector((2.2, -5.2, -0.95))),   # Tight flank macro whip!
        (386, Vector((1.3, -5.5, 0.45))),
        (414, Vector((2.6, -6.8, 1.35))),    # Orbit into violent collapse!
        (456, Vector((-0.4, -7.2, 0.85))),
        (509, Vector((-2.6, -7.3, 2.45))),
        (548, Vector((0.9, -6.3, 0.25))),    # Tense compression push-in
        (558, Vector((1.1, -6.1, 0.18))),
        (570, Vector((-0.9, -8.4, 0.95))),   # Explosive pullback!
        (599, Vector((-1.9, -8.8, 1.45))),
        (638, Vector((1.8, -8.0, 2.65))),    # Rising parallax orbit through cooling VDB
        (666, Vector((3.2, -7.0, 3.85))),    # Start upward whip-pan into caustic rays!
        (680, Vector((4.8, -5.6, 5.10))),    # Peak curtain wipe (sub swaps cleanly underneath!)
        (700, Vector((5.5, -5.3, 4.55))),    # Exiting bubble curtain onto plunging intact sub!
        (719, Vector((5.8, -5.2, 4.10))),    # EXACT match to f=0!
    ]
    tgt_B = [
        (355, Vector((0.2, 0.0, 0.0))),
        (414, Vector((0.0, 0.0, 0.0))),
        (509, Vector((0.0, 0.0, 0.0))),
        (548, Vector((0.0, 0.0, 0.05))),
        (570, Vector((0.0, 0.0, 0.25))),
        (599, Vector((0.0, 0.0, 0.15))),
        (638, Vector((0.0, 0.0, 0.35))),
        (666, Vector((0.1, 0.0, 1.45))),
        (680, Vector((0.1, 0.0, 2.45))),
        (700, Vector((0.1, 0.0, 1.35))),
        (719, Vector((0.1, 0.0, 0.85))),
    ]
    fov_B = [(355, 49.0), (414, 52.0), (509, 55.0), (558, 48.0), (570, 58.0), (638, 56.0), (680, 62.0), (719, 56.0)]
    roll_B = [(355, 7.0), (414, -6.0), (456, 8.0), (509, -7.0), (558, 3.0), (570, -8.0), (638, 6.0), (680, -12.0), (719, -10.0)]

    for fi in range(720):
        if fi < 355:
            p = eval_spline_vec(pos_A, fi)
            t = eval_spline_vec(tgt_A, fi)
            fov = eval_scalar(fov_A, fi)
            roll = eval_scalar(roll_A, fi)
        else:
            p = eval_spline_vec(pos_B, fi)
            t = eval_spline_vec(tgt_B, fi)
            fov = eval_scalar(fov_B, fi)
            roll = eval_scalar(roll_B, fi)
        # Violent damped camera shake on Shot 6 slam (450..509) & Shot 7 fireball (558..599)!
        sh_amp = 0.0
        if 450 <= fi <= 509:
            sh_amp = 0.24 * math.exp(-(fi - 450) / 36.0) * smoothstep(450, 456, fi)
        elif 558 <= fi <= 599:
            sh_amp = 0.42 * math.exp(-(fi - 558) / 22.0) * smoothstep(558, 563, fi)
        if sh_amp > 0.0:
            p += Vector((math.sin(fi * 3.1) * sh_amp, math.cos(fi * 2.7) * sh_amp * 0.5, math.sin(fi * 4.3 + 1.2) * sh_amp))
            t += Vector((math.cos(fi * 3.7) * sh_amp * 0.35, 0.0, math.sin(fi * 4.9) * sh_amp * 0.35))
        q = (t - p).normalized().to_track_quat("-Z", "Y")
        q_roll = Euler((0.0, 0.0, math.radians(roll)), "XYZ").to_quaternion()
        cam_o.location = p
        cam_o.rotation_euler = (q @ q_roll).to_euler()
        cam_d.lens = 18.0 / math.tan(math.radians(fov) * 0.5)
        cam_d.dof.focus_distance = (t - p).length
        cam_d.dof.aperture_fstop = 2.8 if (244 <= fi <= 292) else 5.6
        cam_o.keyframe_insert("location", frame=fi)
        cam_o.keyframe_insert("rotation_euler", frame=fi)
        cam_d.keyframe_insert("lens", frame=fi)
        cam_d.dof.keyframe_insert("focus_distance", frame=fi)
        cam_d.dof.keyframe_insert("aperture_fstop", frame=fi)
    sb.set_interp(cam_o, "location", "LINEAR")
    sb.set_interp(cam_o, "rotation_euler", "LINEAR")

    # ---- 8. BUBBLE-CURTAIN WIPE (t=22.2-23.1s, f=666..694, peak opaque coverage at f=678..682!) ----
    veil = sb.make_uv_plane("Bubble_Curtain_Veil", 3.6, 5.8, mats["curtain_veil"], col_fx)
    veil.location = (0.0, 0.0, -1.65)
    veil.parent = cam_o
    va = mats["curtain_veil"].node_tree.nodes["Anim_Alpha"].outputs[0]
    for fi, alp in ((664, 0.0), (672, 0.42), (678, 0.94), (682, 0.94), (688, 0.38), (696, 0.0)):
        va.default_value = alp
        va.keyframe_insert("default_value", frame=fi)
    sb.set_interp(mats["curtain_veil"].node_tree, "default_value", "LINEAR")
    sb.key_hide(veil, [(664, 696)])

    cb_rng = random.Random(6800)
    cb_mesh = bub_mesh.copy(); cb_mesh.materials.clear(); cb_mesh.materials.append(mats["curt_bubble"])
    for i in range(160):
        cb = bpy.data.objects.new(f"Wipe_Bubble_{i:03d}", cb_mesh)
        ux = cb_rng.uniform(-0.62, 0.62)
        vy_off = cb_rng.uniform(-1.95, 1.95)
        dist_c = cb_rng.uniform(0.95, 2.35)
        sc_c = cb_rng.uniform(0.032, 0.135)
        cb.scale = (sc_c, sc_c, sc_c * cb_rng.uniform(0.85, 1.25))
        sb.set_fx_only_vis(cb); sb.link_obj(cb, col_fx); cb.parent = cam_o
        # Dense wall sweeps upward across camera lens from f=666 -> 694!
        cb.location = (ux * dist_c, (vy_off - 1.55) * dist_c, -dist_c); cb.keyframe_insert("location", frame=666)
        cb.location = (ux * dist_c, vy_off * 0.42 * dist_c, -dist_c); cb.keyframe_insert("location", frame=680)
        cb.location = (ux * dist_c, (vy_off + 1.65) * dist_c, -dist_c); cb.keyframe_insert("location", frame=694)
        sb.set_interp(cb, "location", "LINEAR")
        sb.key_hide(cb, [(665, 695)])

    # ---- 9. PREFLIGHT MATH CHECKS & LOOP PARITY ----
    print("=== V2 STAGE 1 PREFLIGHT MATH ===")
    corners = [
        Vector((-3.48, 0.0, 0.0)), Vector((3.12, 0.0, 0.0)),
        Vector((0.0, -1.0, 1.0)), Vector((0.0, 1.0, -1.0)),
    ]
    deps = bpy.context.evaluated_depsgraph_get()
    report = {"bolts": bolt_count, "vdb_schedule": vdb_schedule, "checks": {}}
    for fi in (0, 36, 74, 118, 162, 203, 244, 268, 324, 355, 414, 456, 548, 570, 624, 680, 719):
        scene.frame_set(fi); bpy.context.view_layer.update()
        cam_ev = cam_o.evaluated_get(deps)
        us, vs = [], []
        for c in corners:
            ndc = world_to_camera_view(scene, cam_ev, sub_root.matrix_world @ c)
            us.append(ndc.x); vs.append(1.0 - ndc.y)
        print(f"V2_PREFLIGHT f={fi:03d} ({fi/30.0:5.2f}s) u=[{min(us):.2f},{max(us):.2f}] v=[{min(vs):.2f},{max(vs):.2f}] lens={cam_d.lens:.1f}mm")
        report["checks"][str(fi)] = {"minU": round(min(us), 3), "maxU": round(max(us), 3), "minV": round(min(vs), 3), "maxV": round(max(vs), 3)}
    scene.frame_set(0); bpy.context.view_layer.update(); cp0 = cam_o.location.copy(); sp0 = sub_root.location.copy()
    scene.frame_set(719); bpy.context.view_layer.update(); cp1 = cam_o.location.copy(); sp1 = sub_root.location.copy()
    c_delta = (cp0 - cp1).length; s_delta = (sp0 - sp1).length
    print(f"V2_LOOP_PARITY cam={c_delta:.5f}m sub={s_delta:.5f}m bolts={bolt_count}")
    assert c_delta < 0.05 and s_delta < 0.05, f"Loop mismatch cam={c_delta} sub={s_delta}"
    assert bolt_count == 48
    report["loop_cam_m"] = round(c_delta, 5)
    report["loop_sub_m"] = round(s_delta, 5)
    with open(os.path.join(out_dir, "preflight_v2.json"), "w", encoding="utf-8") as fp:
        json.dump(report, fp, indent=2)

    if do_pack:
        blend_path = os.path.join(out_dir, "scene_v2.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        print(f"SAVED_V2_BLEND {blend_path} bytes={os.path.getsize(blend_path)}", flush=True)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", default="")
    ap.add_argument("--tex", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--vdb-seq-dir", default="")
    ap.add_argument("--pack", action="store_true")
    return ap.parse_args(argv)


if __name__ == "__main__":
    a = parse_args()
    build_scene_v2(a.assets, a.tex, a.out, vdb_seq_dir=a.vdb_seq_dir, do_pack=a.pack)
