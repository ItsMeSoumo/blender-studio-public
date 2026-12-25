"""render_v2.py — Fast Cycles CPU renderer with real advancing multi-frame OpenVDB sequence swaps."""
import argparse
import json
import os
import sys
import time

import bpy


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", default="")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=719)
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--res-x", type=int, default=360)
    ap.add_argument("--res-y", type=int, default=640)
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--adaptive", type=float, default=0.055)
    ap.add_argument("--step-rate", type=float, default=3.0)
    ap.add_argument("--max-steps", type=int, default=48)
    ap.add_argument("--volume-bounces", type=int, default=0)
    ap.add_argument("--color-depth", default="8")
    ap.add_argument("--vdb-seq-dir", default="")
    ap.add_argument("--vdb-schedule", default="")
    ap.add_argument("--no-mblur", action="store_true")
    return ap.parse_args(argv)


def has_visible_volume(scene):
    for obj in scene.objects:
        if obj.type == "VOLUME" and not obj.hide_render:
            return True
    return False


def apply_vdb_sequence_frame(scene, f, sched, vdb_seq_dir):
    if not sched or not vdb_seq_dir:
        return
    swaps = []
    for name, cfg in sched.items():
        vo = bpy.data.objects.get(name)
        if vo is None or vo.hide_render:
            continue
        f0, f1 = int(cfg["f_start"]), int(cfg["f_end"])
        if not (f0 <= f <= f1):
            continue
        s0, s1 = int(cfg["seq_start"]), int(cfg["seq_end"])
        u = (f - f0) / max(1.0, float(f1 - f0))
        idx = int(round(s0 + u * (s1 - s0)))
        idx = max(s0, min(s1, idx))
        target_path = os.path.join(vdb_seq_dir, f"vdb_seq_{idx:04d}.vdb")
        if os.path.exists(target_path):
            if os.path.abspath(vo.data.filepath) != os.path.abspath(target_path):
                vo.data.filepath = target_path
                vo.data.grids.load()
                vo.data.update_tag()
            swaps.append(f"{name}=#{idx:04d}")
    if swaps:
        bpy.context.view_layer.update()
        print(f"  VDB_SEQ f={f:04d} " + " ".join(swaps), flush=True)


def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)
    scene = bpy.context.scene

    sched = {}
    if args.vdb_schedule and os.path.exists(args.vdb_schedule):
        sched = json.load(open(args.vdb_schedule, encoding="utf-8"))

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "AUTO"
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = args.adaptive
    scene.cycles.adaptive_min_samples = min(4 if args.samples < 16 else 16, args.samples)
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    try:
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception:
        pass

    scene.cycles.max_bounces = 5 if args.samples >= 32 else 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3 if args.samples >= 32 else 2
    scene.cycles.transmission_bounces = 3 if args.samples >= 32 else 2
    scene.cycles.transparent_max_bounces = 8 if args.samples >= 32 else 6
    scene.cycles.sample_clamp_direct = 16.0
    scene.cycles.sample_clamp_indirect = 5.0

    scene.render.resolution_x = args.res_x
    scene.render.resolution_y = args.res_y
    scene.render.resolution_percentage = args.percent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = str(args.color_depth)

    scene.render.use_motion_blur = (not args.no_mblur) and args.samples >= 32
    scene.render.motion_blur_shutter = 0.45

    if args.frames.strip():
        frame_list = [int(x.strip()) for x in args.frames.split(",") if x.strip()]
    else:
        frame_list = list(range(args.start, args.end + 1, args.step))

    print(
        f"V2_RENDER_START count={len(frame_list)} res={args.res_x*args.percent//100}x{args.res_y*args.percent//100} "
        f"spp={args.samples} adaptive={args.adaptive} vol_bounces={args.volume_bounces} "
        f"step_rate={args.step_rate} max_steps={args.max_steps} mblur={scene.render.use_motion_blur} "
        f"vdb_sched_objs={len(sched)}",
        flush=True,
    )
    t_all = time.time()
    for idx, f in enumerate(frame_list, 1):
        out_png = os.path.join(args.out, f"frame_{f:04d}.png")
        scene.frame_set(f)
        bpy.context.view_layer.update()
        is_vdb = has_visible_volume(scene)
        # Always disable persistent_data on VDB frames so Blender 5.2.6 refreshes advancing sequence grids cleanly!
        scene.render.use_persistent_data = (not is_vdb)
        if is_vdb:
            apply_vdb_sequence_frame(scene, f, sched, args.vdb_seq_dir)
            scene.cycles.volume_bounces = args.volume_bounces
            scene.cycles.volume_step_rate = args.step_rate
            scene.cycles.volume_preview_step_rate = args.step_rate
            scene.cycles.volume_max_steps = args.max_steps
        else:
            scene.cycles.volume_bounces = 0
            scene.cycles.volume_step_rate = 5.0
            scene.cycles.volume_preview_step_rate = 5.0
            scene.cycles.volume_max_steps = 16
        scene.render.filepath = out_png
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t0
        sz = os.path.getsize(out_png) if os.path.exists(out_png) else 0
        print(f"FRAME_DONE [{idx}/{len(frame_list)}] f={f:04d} t={f/30.0:.2f}s wall={dt:.1f}s bytes={sz} vdb={is_vdb}", flush=True)
    print(f"RENDER_ALL_DONE total_wall={time.time()-t_all:.1f}s", flush=True)


if __name__ == "__main__":
    main()
