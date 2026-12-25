"""render.py — Optimized Cycles CPU renderer for sub_implosion_40ms Run #4 (OpenVDB-aware + OIDN)."""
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
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--adaptive", type=float, default=0.030)
    ap.add_argument("--step-rate", type=float, default=2.5)
    ap.add_argument("--max-steps", type=int, default=64)
    ap.add_argument("--volume-bounces", type=int, default=1)
    ap.add_argument("--color-depth", default="8")
    ap.add_argument("--no-mblur", action="store_true")
    return ap.parse_args(argv)


def has_visible_volume(scene):
    for obj in scene.objects:
        if obj.type == "VOLUME" and not obj.hide_render:
            return True
    return False


def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)
    scene = bpy.context.scene

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "AUTO"
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = args.adaptive if args.samples >= 32 else 0.05
    scene.cycles.adaptive_min_samples = min(16, args.samples) if args.samples >= 32 else 4
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    try:
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except Exception:
        pass

    scene.cycles.max_bounces = 5 if args.samples >= 32 else 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3 if args.samples >= 32 else 2
    scene.cycles.transmission_bounces = 3
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.sample_clamp_direct = 16.0
    scene.cycles.sample_clamp_indirect = 5.0

    scene.render.use_persistent_data = True
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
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
        f"RENDER_START count={len(frame_list)} frames={frame_list[:10]}{'...' if len(frame_list)>10 else ''} "
        f"res={1080*args.percent//100}x{1920*args.percent//100} spp={args.samples} "
        f"min_spp={scene.cycles.adaptive_min_samples} adaptive={scene.cycles.adaptive_threshold} mblur={scene.render.use_motion_blur}",
        flush=True,
    )
    t_all = time.time()
    for idx, f in enumerate(frame_list, 1):
        out_png = os.path.join(args.out, f"frame_{f:04d}.png")
        scene.frame_set(f)
        bpy.context.view_layer.update()
        is_vdb = has_visible_volume(scene)
        # Prevent Blender 5.2.6 persistent_data from caching stale VOLUME bounds/transforms or Value keyframes!
        scene.render.use_persistent_data = (not is_vdb)
        if is_vdb:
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
        print(
            f"FRAME_CFG f={f:04d} is_vdb={is_vdb} persist={scene.render.use_persistent_data} "
            f"vol_bounces={scene.cycles.volume_bounces} step_rate={scene.cycles.volume_step_rate} "
            f"max_steps={scene.cycles.volume_max_steps}",
            flush=True,
        )
        if is_vdb:
            for vo in sorted((o for o in scene.objects if o.type == "VOLUME" and not o.hide_render), key=lambda x: x.name):
                nt_v = vo.data.materials[0].node_tree if vo.data.materials else None
                dm_v = nt_v.nodes["Anim_Density_Mult"].outputs[0].default_value if (nt_v and "Anim_Density_Mult" in nt_v.nodes) else -1.0
                em_v = nt_v.nodes["Anim_Emission_Mult"].outputs[0].default_value if (nt_v and "Anim_Emission_Mult" in nt_v.nodes) else -1.0
                print(
                    f"  VDB_STATE f={f:04d} {vo.name} sc=({vo.scale.x:.4f},{vo.scale.y:.4f},{vo.scale.z:.4f}) "
                    f"loc=({vo.location.x:.2f},{vo.location.y:.2f},{vo.location.z:.2f}) "
                    f"dm={dm_v:.3f} em={em_v:.3f}",
                    flush=True,
                )
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t0
        sz = os.path.getsize(out_png) if os.path.exists(out_png) else 0
        print(f"FRAME_DONE [{idx}/{len(frame_list)}] f={f:04d} t={f/30.0:.2f}s wall={dt:.1f}s bytes={sz} vdb={is_vdb}", flush=True)
    print(f"RENDER_ALL_DONE total_wall={time.time()-t_all:.1f}s", flush=True)


if __name__ == "__main__":
    main()
