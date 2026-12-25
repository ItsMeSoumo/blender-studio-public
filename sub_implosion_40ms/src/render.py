"""render.py — Optimized Cycles CPU renderer for sub_implosion_40ms (Blender 5.2.6, adaptive + OIDN)."""
import argparse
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
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--no-mblur", action="store_true")
    return ap.parse_args(argv)


def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)
    scene = bpy.context.scene

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "AUTO"
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025 if args.samples >= 48 else 0.05
    scene.cycles.adaptive_min_samples = 16 if args.samples >= 48 else 4
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"

    scene.cycles.max_bounces = 6 if args.samples >= 48 else 4
    scene.cycles.diffuse_bounces = 3 if args.samples >= 48 else 2
    scene.cycles.glossy_bounces = 3 if args.samples >= 48 else 2
    scene.cycles.transmission_bounces = 6 if args.samples >= 48 else 3
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.volume_bounces = 2 if args.samples >= 48 else 0
    scene.cycles.volume_step_rate = 3.5 if args.samples >= 48 else 5.0
    scene.cycles.volume_max_steps = 24 if args.samples >= 48 else 12
    scene.cycles.sample_clamp_indirect = 5.0

    scene.render.use_persistent_data = True
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = args.percent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "16" if args.samples >= 48 else "8"

    scene.render.use_motion_blur = (not args.no_mblur) and args.samples >= 32
    scene.render.motion_blur_shutter = 0.35

    if args.frames.strip():
        frame_list = [int(x.strip()) for x in args.frames.split(",") if x.strip()]
    else:
        frame_list = list(range(args.start, args.end + 1, args.step))

    print(
        f"RENDER_START count={len(frame_list)} frames={frame_list[:10]}{'...' if len(frame_list)>10 else ''} "
        f"res={1080*args.percent//100}x{1920*args.percent//100} spp={args.samples} min_spp={scene.cycles.adaptive_min_samples} mblur={scene.render.use_motion_blur}",
        flush=True,
    )
    t_all = time.time()
    for idx, f in enumerate(frame_list, 1):
        out_png = os.path.join(args.out, f"frame_{f:04d}.png")
        scene.frame_set(f)
        scene.render.filepath = out_png
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t0
        sz = os.path.getsize(out_png) if os.path.exists(out_png) else 0
        print(f"FRAME_DONE [{idx}/{len(frame_list)}] f={f:04d} t={f/30.0:.2f}s wall={dt:.1f}s bytes={sz}", flush=True)
    print(f"RENDER_ALL_DONE total_wall={time.time()-t_all:.1f}s", flush=True)


if __name__ == "__main__":
    main()
