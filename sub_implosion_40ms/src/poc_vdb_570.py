"""poc_vdb_570.py — Stage 0 1-frame REAL OpenVDB POC for f=0570 (adiabatic implosion flash).

Reuses the Run #3 breached hull, titanium endcaps, hex bolts w/ torque marks,
and dark carbon laminate debris from scene.blend, deletes all procedural fuzzy
volumes and sharp white snow specks, imports a CC0 JangaFX EmberGen OpenVDB
explosion plume (2 opposing lobes to bury the flat ground-plane cutoff inside
the incandescent core), auto-calibrates Principled Volume density/emission
from vdb_print stats, pulls the camera tight (70-85% subject width fill),
and renders 1 single frame: 1080x1920 @ 64 spp (AgX - Punchy).
"""
import argparse
import math
import os
import random
import re
import sys
import time

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def parse_vdb_info(info_path):
    """Parse `vdb_print -l` (multi-line OpenVDB 8.x blocks) and `-m` fallback into grid stats."""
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
        # OpenVDB 8.x `vdb_print -l` block header: "Name: density"
        m_hdr = re.match(r'^Name:\s*([A-Za-z_][A-Za-z0-9_.\-]*)$', s)
        if m_hdr:
            cur = m_hdr.group(1)
            stats.setdefault(cur, {"type": None, "min": None, "max": None, "avg": None, "raw": s})
            continue
        # Fallback `vdb_print -m` compact line: "density float (...)"
        m_name = re.match(r'^([A-Za-z_][A-Za-z0-9_.\-]*)\s+(float|double|vec3[sfd]|int\d*|bool|half)\b', s)
        if m_name:
            cur = m_name.group(1)
            ent = stats.setdefault(cur, {"type": m_name.group(2), "min": None, "max": None, "avg": None, "raw": s})
            if not ent["type"]:
                ent["type"] = m_name.group(2)
            continue
        if not cur:
            continue
        ent = stats[cur]
        m_type = re.match(r'^Type:\s*Tree_([A-Za-z0-9]+)_', s)
        if m_type and not ent["type"]:
            ent["type"] = m_type.group(1)
        m_min = re.match(r'^Min(?:\s+value)?\s*[:=]\s*([\-0-9.eE+]+)', s, re.I)
        if m_min:
            ent["min"] = float(m_min.group(1))
        m_max = re.match(r'^Max(?:\s+value)?\s*[:=]\s*([\-0-9.eE+]+)', s, re.I)
        if m_max:
            ent["max"] = float(m_max.group(1))
        m_avg = re.search(r'(?:avg|mean)(?:\s+value)?\s*[:=]\s*([\-0-9.eE+]+)', s, re.I)
        if m_avg:
            ent["avg"] = float(m_avg.group(1))
        m_mm = re.search(r'min\s*[:=]\s*([\-0-9.eE+]+).*?max\s*[:=]\s*([\-0-9.eE+]+)', s, re.I)
        if m_mm:
            ent["min"] = float(m_mm.group(1))
            ent["max"] = float(m_mm.group(2))
        m_tri = re.search(r'([\-0-9.eE+]+)\s*/\s*([\-0-9.eE+]+)\s*/\s*([\-0-9.eE+]+)', s)
        if m_tri and ent["max"] is None and ("stat" in s.lower() or "value" in s.lower() or cur in s):
            ent["min"] = float(m_tri.group(1))
            ent["avg"] = float(m_tri.group(2))
            ent["max"] = float(m_tri.group(3))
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
    for iu in range(su):
        for iv in range(sv):
            f0 = bm.faces.new((top_v[iu][iv], top_v[iu + 1][iv], top_v[iu + 1][iv + 1], top_v[iu][iv + 1]))
            f0.material_index = 0
            for lp in f0.loops:
                lp[uv_layer].uv = (iu / su * 0.5, iv / sv * 0.5)
            f1 = bm.faces.new((bot_v[iu][iv], bot_v[iu][iv + 1], bot_v[iu + 1][iv + 1], bot_v[iu + 1][iv]))
            f1.material_index = 0
            for lp in f1.loops:
                lp[uv_layer].uv = (iu / su * 0.5, iv / sv * 0.5)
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
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_cf)
    obj.data.materials.append(mat_edge)
    col.objects.link(obj)
    return obj


def build_vdb_material(density_grid, flame_grid, temp_grid, d_ref, f_ref, t_ref):
    """High-detail underwater adiabatic Principled Volume driven by real EmberGen VDB attributes."""
    m = bpy.data.materials.new("Mat_VDB_Implosion")
    if not m.node_tree:
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])

    # Dark charcoal-teal underwater vapor/smoke (NEVER cotton-candy white!)
    pv.inputs["Color"].default_value = (0.055, 0.135, 0.165, 1.0)
    pv.inputs["Anisotropy"].default_value = 0.36
    pv.inputs["Absorption Color"].default_value = (0.03, 0.08, 0.11, 1.0)
    pv.inputs["Blackbody Intensity"].default_value = 0.0

    # Density driven by real VDB smoke/density grid
    ad = nt.nodes.new("ShaderNodeAttribute")
    ad.attribute_name = density_grid
    mr_d = nt.nodes.new("ShaderNodeMapRange")
    mr_d.clamp = True
    mr_d.inputs["From Min"].default_value = max(0.005, d_ref * 0.025)
    mr_d.inputs["From Max"].default_value = max(0.25, d_ref)
    mr_d.inputs["To Min"].default_value = 0.0
    mr_d.inputs["To Max"].default_value = 1.0
    nt.links.new(ad.outputs["Fac"], mr_d.inputs["Value"])

    # Slightly nonlinear contrast so outer curls stay wispy while inner billows self-shadow richly
    pw_d = nt.nodes.new("ShaderNodeMath")
    pw_d.operation = "POWER"
    pw_d.inputs[1].default_value = 1.25
    nt.links.new(mr_d.outputs["Result"], pw_d.inputs[0])

    mul_d = nt.nodes.new("ShaderNodeMath")
    mul_d.operation = "MULTIPLY"
    mul_d.inputs[1].default_value = 3.0
    nt.links.new(pw_d.outputs["Value"], mul_d.inputs[0])
    nt.links.new(mul_d.outputs["Value"], pv.inputs["Density"])

    # Emission intensity driven by real flames (preferred) or temperature
    em_grid = flame_grid or temp_grid
    if em_grid:
        em_ref = f_ref if flame_grid else t_ref
        af = nt.nodes.new("ShaderNodeAttribute")
        af.attribute_name = em_grid
        mr_f = nt.nodes.new("ShaderNodeMapRange")
        mr_f.clamp = True
        mr_f.inputs["From Min"].default_value = max(0.04, em_ref * 0.08)
        mr_f.inputs["From Max"].default_value = max(0.25, em_ref)
        mr_f.inputs["To Min"].default_value = 0.0
        mr_f.inputs["To Max"].default_value = 1.0
        nt.links.new(af.outputs["Fac"], mr_f.inputs["Value"])

        # Sharpen filament contrast so fire curls inside dark smoke instead of yellow blowout!
        pw_f = nt.nodes.new("ShaderNodeMath")
        pw_f.operation = "POWER"
        pw_f.inputs[1].default_value = 1.65
        nt.links.new(mr_f.outputs["Result"], pw_f.inputs[0])

        mul_f = nt.nodes.new("ShaderNodeMath")
        mul_f.operation = "MULTIPLY"
        mul_f.inputs[1].default_value = 26.0
        nt.links.new(pw_f.outputs["Value"], mul_f.inputs[0])
        nt.links.new(mul_f.outputs["Value"], pv.inputs["Emission Strength"])

        # Color driven by temperature if separate grid exists, else flames
        if temp_grid and temp_grid != em_grid:
            at = nt.nodes.new("ShaderNodeAttribute")
            at.attribute_name = temp_grid
            mr_t = nt.nodes.new("ShaderNodeMapRange")
            mr_t.clamp = True
            mr_t.inputs["From Min"].default_value = max(0.02, t_ref * 0.08)
            mr_t.inputs["From Max"].default_value = max(0.30, t_ref)
            nt.links.new(at.outputs["Fac"], mr_t.inputs["Value"])
            ramp_src = mr_t.outputs["Result"]
        else:
            ramp_src = mr_f.outputs["Result"]

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        els = ramp.color_ramp.elements
        # Rich molten ember -> amber-orange filaments -> hot cream -> faint cyan-white core peak
        els[0].position = 0.00
        els[0].color = (0.0, 0.0, 0.0, 1.0)
        els[1].position = 0.14
        els[1].color = (0.48, 0.055, 0.008, 1.0)
        e2 = els.new(0.36)
        e2.color = (1.0, 0.25, 0.02, 1.0)
        e3 = els.new(0.62)
        e3.color = (1.0, 0.64, 0.14, 1.0)
        e4 = els.new(0.86)
        e4.color = (1.0, 0.92, 0.76, 1.0)
        e5 = els.new(0.98)
        e5.color = (0.76, 0.95, 1.0, 1.0)
        nt.links.new(ramp_src, ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], pv.inputs["Emission Color"])
    else:
        print("POC_WARN no flame/temperature grid found; smoke-only shader", flush=True)
        pv.inputs["Emission Strength"].default_value = 0.0

    return m


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", required=True)
    ap.add_argument("--vdb", required=True)
    ap.add_argument("--vdb-info", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--step-rate", type=float, default=2.0)
    ap.add_argument("--max-steps", type=int, default=64)
    ap.add_argument("--volume-bounces", type=int, default=1)
    a = ap.parse_args(argv)

    os.makedirs(a.out, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=a.blend)
    scene = bpy.context.scene
    scene.frame_set(570)
    bpy.context.view_layer.update()

    # 1. Remove ALL old procedural volumes & sharp white snow pinpricks
    kill_prefixes = (
        "Adiabatic_Plasma_Domain",
        "Implosion_Spray_Domain",
        "Cav_Vapor_Domain",
        "Cav_Shock_Shell_Domain",
        "Cav_Micro_",
        "Spray_Bubble_",
        "Snow_",
    )
    removed = 0
    for obj in list(bpy.data.objects):
        if obj.name.startswith(kill_prefixes):
            bpy.data.objects.remove(obj, do_unlink=True)
            removed += 1
    print(f"POC_CLEANED_OLD_FX count={removed}", flush=True)

    # 2. Shrink carbon fiber weave 2.5x finer (Director Run #3 note)
    for mat_name in ("Mat_Carbon", "Mat_Carbon_Slice"):
        mat = bpy.data.materials.get(mat_name)
        if mat and mat.node_tree:
            for nd in mat.node_tree.nodes:
                if nd.type == "MAPPING":
                    sx, sy, sz = nd.inputs["Scale"].default_value
                    if abs(sx - 3.4) < 0.2:
                        nd.inputs["Scale"].default_value = (8.5, 13.0, 1.0)
                        print(f"POC_CARBON_SCALE {mat_name} -> (8.5, 13.0, 1.0)", flush=True)

    # 3. Parse vdb_print stats & import REAL EmberGen OpenVDB
    stats = parse_vdb_info(a.vdb_info)
    print(f"POC_VDB_INFO_PARSED count={len(stats)} keys={list(stats.keys())}", flush=True)
    for k, v in stats.items():
        print(f"  VDB_STAT {k}: type={v['type']} min={v['min']} avg={v['avg']} max={v['max']}", flush=True)

    bpy.ops.object.volume_import(filepath=a.vdb, align="WORLD", location=(0.0, 0.0, 0.0))
    vol_a = bpy.context.active_object
    vol_a.name = "VDB_Plume_Upper"
    vol_a.data.grids.load()
    bpy.context.view_layer.update()

    grid_names = [g.name for g in vol_a.data.grids]
    print(f"POC_VDB_GRIDS count={len(grid_names)} names={grid_names}", flush=True)
    for g in vol_a.data.grids:
        print(f"  GRID name={g.name} data_type={g.data_type} channels={g.channels}", flush=True)

    # Pick exact grids dynamically (case-insensitive matching)
    low_map = {gn.lower(): gn for gn in grid_names}
    def pick(candidates):
        for c in candidates:
            if c in low_map:
                return low_map[c]
            for lk, orig in low_map.items():
                if c in lk:
                    return orig
        return None

    density_grid = pick(("density", "smoke", "scatter", "fuel")) or grid_names[0]
    flame_grid = pick(("flames", "flame", "fire", "heat", "emission"))
    temp_grid = pick(("temperature", "temp"))

    def ref_for(gname, default_val):
        if not gname:
            return default_val
        st = stats.get(gname, {})
        mx = st.get("max")
        if mx is None or mx <= 0.0:
            return default_val
        # Keep fiery peak sharp: clamp absurd single-voxel spikes gracefully
        if gname == density_grid:
            avg = st.get("avg") or 0.0
            if avg > 0.0:
                return max(0.35, min(mx * 0.85, avg * 3.8))
            return max(0.5, min(mx * 0.85, 6.0))
        else:
            return max(0.5, min(mx * 0.68, 12.0))

    d_ref = ref_for(density_grid, 1.5)
    f_ref = ref_for(flame_grid, 1.2)
    t_ref = ref_for(temp_grid, 1.2)
    print(f"POC_SHADER_CALIB density={density_grid}(ref={d_ref:.3f}) flame={flame_grid}(ref={f_ref:.3f}) temp={temp_grid}(ref={t_ref:.3f})", flush=True)

    mat_vdb = build_vdb_material(density_grid, flame_grid, temp_grid, d_ref, f_ref, t_ref)
    vol_a.data.materials.clear()
    vol_a.data.materials.append(mat_vdb)

    # Measure native local bounding box to normalize scale & bury flat ground plane cutoff!
    bb = [Vector(c) for c in vol_a.bound_box]
    xs, ys, zs = [p.x for p in bb], [p.y for p in bb], [p.z for p in bb]
    bmin = Vector((min(xs), min(ys), min(zs)))
    bmax = Vector((max(xs), max(ys), max(zs)))
    ext = bmax - bmin
    ctr = (bmin + bmax) * 0.5
    print(f"POC_VDB_NATIVE_BBOX min=({bmin.x:.2f},{bmin.y:.2f},{bmin.z:.2f}) max=({bmax.x:.2f},{bmax.y:.2f},{bmax.z:.2f}) ext=({ext.x:.2f},{ext.y:.2f},{ext.z:.2f})", flush=True)

    # Scale so horizontal footprint fits dramatically across the breached bay (~4.4m wide)
    horiz_ext = max(ext.x, ext.y, 1e-3)
    target_w = 4.6
    sc_a = target_w / horiz_ext
    # Detect if EmberGen exported Y-up instead of Z-up
    is_y_up = (ext.y > ext.z * 1.25 and ext.y > ext.x * 1.15)
    print(f"POC_VDB_ORIENT is_y_up={is_y_up} scale_main={sc_a:.4f}", flush=True)

    if is_y_up:
        # Rotate +90 deg around X so Y-up plume points along +Z
        vol_a.rotation_euler = (math.pi * 0.5 + math.radians(-8.0), math.radians(6.0), math.radians(18.0))
        local_base_offset = Vector((ctr.x, bmin.y + ext.y * 0.08, ctr.z))
    else:
        vol_a.rotation_euler = (math.radians(-8.0), math.radians(5.0), math.radians(18.0))
        local_base_offset = Vector((ctr.x, ctr.y, bmin.z + ext.z * 0.08))

    vol_a.scale = (sc_a, sc_a, sc_a)
    bpy.context.view_layer.update()
    # Position so base sits slightly past z=0 inside the glowing core (buried by inverted lower lobe!)
    off_w_a = (vol_a.matrix_world.to_3x3() @ local_base_offset)
    vol_a.location = Vector((0.0, 0.0, -0.18)) - off_w_a

    # Second inverted rotated lobe erupts downward (-Z) so ZERO flat ground plane cutoff shows!
    vol_b = bpy.data.objects.new("VDB_Plume_Lower", vol_a.data)
    bpy.context.scene.collection.objects.link(vol_b)
    sc_b = sc_a * 0.84
    vol_b.scale = (sc_b, sc_b, sc_b)
    if is_y_up:
        vol_b.rotation_euler = (-math.pi * 0.5 + math.radians(10.0), math.radians(-8.0), math.radians(142.0))
    else:
        vol_b.rotation_euler = (math.pi + math.radians(10.0), math.radians(-8.0), math.radians(142.0))
    bpy.context.view_layer.update()
    off_w_b = (vol_b.matrix_world.to_3x3() @ local_base_offset)
    vol_b.location = Vector((0.12, 0.10, 0.22)) - off_w_b

    # Also cap vertical height smoothly if plume is super tall
    bpy.context.view_layer.update()
    for vo in (vol_a, vol_b):
        wbb = [vo.matrix_world @ Vector(c) for c in vo.bound_box]
        print(
            f"  WORLD_BBOX {vo.name}: x=[{min(p.x for p in wbb):.2f},{max(p.x for p in wbb):.2f}] "
            f"y=[{min(p.y for p in wbb):.2f},{max(p.y for p in wbb):.2f}] "
            f"z=[{min(p.z for p in wbb):.2f},{max(p.z for p in wbb):.2f}]",
            flush=True,
        )

    # 4. Add 14 bespoke foreground dark carbon splinters w/ velocity motion blur!
    col_deb = bpy.data.collections.get("Debris_Implosion") or bpy.context.scene.collection
    mat_cf = bpy.data.materials.get("Mat_Carbon")
    mat_edge = bpy.data.materials.get("Mat_Cut_Edge")
    fg_specs = [
        # (x, y, z, length, width, thick, vx, vy, vz, rot)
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
    for i, (x, y, z, ln, wd, th, vx, vy, vz, rot) in enumerate(fg_specs):
        sp = make_fg_splinter(f"POC_FG_Splinter_{i:02d}", 4200 + i * 37, ln, wd, th, mat_cf, mat_edge, col_deb)
        for df in (-1, 0, 1):
            sp.location = (x + vx * df, y + vy * df, z + vz * df)
            sp.rotation_euler = (rot[0] + df * 0.14, rot[1] + df * 0.10, rot[2] - df * 0.12)
            sp.keyframe_insert("location", frame=570 + df)
            sp.keyframe_insert("rotation_euler", frame=570 + df)

    # 5. Deep moody teal ocean world scatter + dramatic 10:1 rim/core lighting
    if scene.world and scene.world.node_tree:
        for nd in scene.world.node_tree.nodes:
            if nd.type == "BACKGROUND":
                nd.inputs["Strength"].default_value = 0.85

    def set_light(name, energy, color=None, loc=None):
        o = bpy.data.objects.get(name)
        if not o or not o.data:
            return
        if o.data.animation_data:
            o.data.animation_data_clear()
        o.data.energy = energy
        if color:
            o.data.color = color
        if loc:
            o.location = loc

    set_light("Key_Overhead_Softbox", 360.0, (0.68, 0.90, 1.0))
    set_light("Rim_SilverBlue_Edge", 1100.0, (0.50, 0.86, 1.0))
    set_light("Fill_Abyss_Subtle", 60.0, (0.24, 0.60, 0.88))
    set_light("Interior_Cool_Strip", 0.0)
    set_light("Interior_Amber_Low", 0.0)
    set_light("Crack_Point", 0.0)
    # Restrained molten core bounce light (real VDB emission does the heavy lifting; ZERO flat whiteout!)
    set_light("Flash_Point", 2400.0, (1.0, 0.44, 0.12), (0.0, -0.35, 0.0))
    fl = bpy.data.objects.get("Flash_Point")
    if fl:
        fl.data.shadow_soft_size = 0.70

    # 6. Tight Macro Camera Framing (breached titanium endcaps fill ~80-86% frame width!)
    cam_o = scene.camera
    cam_d = cam_o.data
    cam_o.animation_data_clear()
    cam_d.animation_data_clear()
    cam_pos = Vector((3.45, -11.9, 1.88))
    cam_tgt = Vector((0.0, 0.0, 0.06))
    fov_v = 48.5
    cam_o.location = cam_pos
    cam_o.rotation_euler = (cam_tgt - cam_pos).normalized().to_track_quat("-Z", "Y").to_euler()
    cam_d.sensor_fit = "VERTICAL"
    cam_d.sensor_height = 36.0
    cam_d.lens = 18.0 / math.tan(math.radians(fov_v) * 0.5)
    cam_d.dof.use_dof = True
    cam_d.dof.focus_distance = (Vector((0.25, -0.60, 0.0)) - cam_pos).length
    cam_d.dof.aperture_fstop = 3.2

    scene.frame_set(570)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    cam_ev = cam_o.evaluated_get(deps)
    # Verify exact projected width of titanium dome collars & full domes
    for lbl, pts in (
        ("FLANGE_COLLARS", [Vector((-2.15, 0, 0)), Vector((2.15, 0, 0))]),
        ("DOMES_SPAN", [Vector((-3.05, 0, 0)), Vector((3.05, 0, 0)), Vector((0, 0, 1.2)), Vector((0, 0, -1.1))]),
    ):
        uvs = [world_to_camera_view(scene, cam_ev, p) for p in pts]
        print(
            f"POC_FRAME_{lbl} u=[{min(p.x for p in uvs):.3f},{max(p.x for p in uvs):.3f}] "
            f"v=[{min(1.0-p.y for p in uvs):.3f},{max(1.0-p.y for p in uvs):.3f}] "
            f"lens={cam_d.lens:.1f}mm f/{cam_d.dof.aperture_fstop:.1f}",
            flush=True,
        )

    # 7. High-detail Cycles Volumetric Render Settings
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "AUTO"
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = a.percent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"

    scene.cycles.samples = a.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.030
    scene.cycles.adaptive_min_samples = min(16, a.samples)
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    try:
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception:
        pass
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 3
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.volume_bounces = a.volume_bounces
    scene.cycles.volume_step_rate = a.step_rate
    scene.cycles.volume_preview_step_rate = a.step_rate
    scene.cycles.volume_max_steps = a.max_steps
    scene.cycles.sample_clamp_direct = 16.0
    scene.cycles.sample_clamp_indirect = 5.0
    scene.render.use_persistent_data = True
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.45

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Punchy"
    except Exception:
        pass
    scene.view_settings.exposure = 0.0

    raw_path = os.path.join(a.out, "poc_0570_raw.png")
    scene.render.filepath = raw_path
    print(
        f"POC_RENDER_START res={1080*a.percent//100}x{1920*a.percent//100} spp={a.samples} "
        f"step_rate={a.step_rate} max_steps={a.max_steps} vol_bounces={a.volume_bounces} "
        f"adaptive={scene.cycles.adaptive_threshold} d_ref={d_ref:.3f} f_ref={f_ref:.3f} "
        f"vdb={os.path.basename(a.vdb)}",
        flush=True,
    )
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t0
    sz = os.path.getsize(raw_path)
    print(f"FRAME_DONE f=0570 wall={dt:.1f}s bytes={sz} out={raw_path}", flush=True)


if __name__ == "__main__":
    main()
