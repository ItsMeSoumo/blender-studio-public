"""Render frame list or range from a built Set_X.blend, swapping baked FLIP WATER .npz meshes on Set E.
Usage:
  blender -b Set_E.blend --python render_pipeline.py -- --frames 456,515,569 --out-dir out --water-dir water_npz --samples 48 --res-x 1080 --res-y 1920 [--no-mblur]
"""
import bpy
import sys
import os
import json
import time
import argparse
import numpy as np


def parse_frames(spec):
    out = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return sorted(set(out))


def swap_water_mesh(obj, npz_path):
    old_me = obj.data
    mat = old_me.materials[0] if len(old_me.materials) > 0 else bpy.data.materials.get("WaterWall")
    d = np.load(npz_path)
    V = d["v"]
    T = d["t"]
    me = bpy.data.meshes.new(f"Water_{os.path.basename(npz_path)}")
    me.from_pydata(V.tolist(), [], T.tolist())
    me.update()
    if len(me.polygons) > 0:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if mat is not None:
        me.materials.append(mat)
    obj.data = me
    if old_me and old_me.users == 0:
        bpy.data.meshes.remove(old_me)
    return len(V), len(T)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--water-dir", default="")
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--res-x", type=int, default=1080)
    ap.add_argument("--res-y", type=int, default=1920)
    ap.add_argument("--no-mblur", action="store_true")
    ap.add_argument("--stats", default="")
    args = ap.parse_args(argv)

    os.makedirs(args.out_dir, exist_ok=True)
    sc = bpy.context.scene
    sc.render.resolution_x = args.res_x
    sc.render.resolution_y = args.res_y
    sc.render.resolution_percentage = 100
    sc.cycles.samples = args.samples
    sc.cycles.device = "CPU"
    if hasattr(sc.render, "compositor_device"):
        sc.render.compositor_device = "CPU"
    sc.render.threads_mode = "AUTO"
    sc.render.use_persistent_data = False
    sc.render.image_settings.file_format = "PNG"
    if args.no_mblur:
        sc.render.use_motion_blur = False

    water_obj = bpy.data.objects.get("WATER")
    frames = parse_frames(args.frames)
    rows = []

    for f in frames:
        t0 = time.time()
        sc.frame_set(f)
        wv, wt = 0, 0
        if water_obj is not None and args.water_dir:
            npz = os.path.join(args.water_dir, f"water_{f:04d}.npz")
            if os.path.exists(npz):
                wv, wt = swap_water_mesh(water_obj, npz)
        out_png = os.path.join(args.out_dir, f"frame_{f:04d}.png")
        sc.render.filepath = out_png
        bpy.ops.render.render(write_still=True)
        dt = round(time.time() - t0, 2)
        rows.append({"frame": f, "wall_s": dt, "water_v": wv, "water_t": wt, "bytes": os.path.getsize(out_png)})
        print(f"RENDERED f={f:04d} wall={dt:.2f}s water=({wv},{wt}) bytes={rows[-1]['bytes']}", flush=True)

    if args.stats:
        os.makedirs(os.path.dirname(os.path.abspath(args.stats)), exist_ok=True)
        with open(args.stats, "w", encoding="utf-8") as fh:
            json.dump({"scene": sc.name, "res": [args.res_x, args.res_y], "samples": args.samples, "frames": rows}, fh, indent=2)


if __name__ == "__main__":
    main()
