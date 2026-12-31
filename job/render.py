"""render.py : Cloud farm Cycles renderer (Blender 5.2.6, 4 vCPU / 15 GiB, $0.00).
Reads FRAMES (comma list) and OUT env vars; writes OUT/%04d.png and prints `frame N SECONDS s`.
Neutral naming, relative paths only (public repo safe).
"""
import os, sys, time
import bpy

def configure_cycles(samples=20, res_x=360, res_y=640, adapt=0.035):
    S = bpy.context.scene
    S.render.engine = 'CYCLES'
    S.cycles.device = 'CPU'
    S.cycles.samples = samples
    S.cycles.use_adaptive_sampling = True
    S.cycles.adaptive_threshold = adapt
    S.cycles.use_denoising = True
    try:
        S.cycles.denoiser = 'OPENIMAGEDENOISE'
        S.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    except Exception:
        pass
    S.cycles.max_bounces = 4
    S.cycles.diffuse_bounces = 2
    S.cycles.glossy_bounces = 2
    S.cycles.transmission_bounces = 2
    S.cycles.transparent_max_bounces = 6
    S.cycles.volume_bounces = 0
    S.cycles.sample_clamp_indirect = 8.0
    S.render.use_persistent_data = True
    S.render.use_motion_blur = True
    S.render.motion_blur_shutter = 0.22
    S.render.resolution_x = res_x
    S.render.resolution_y = res_y
    S.render.resolution_percentage = 100
    S.render.image_settings.file_format = 'PNG'
    S.render.image_settings.color_mode = 'RGB'
    S.render.image_settings.color_depth = '8'
    S.render.use_border = False
    S.render.use_file_extension = True
    if hasattr(S.render, "compositor_device"):
        S.render.compositor_device = 'CPU'

def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    samples = 20
    res_x, res_y = 360, 640
    adapt = 0.035
    if args and args[0] == "preview360":
        samples, res_x, res_y, adapt = 20, 360, 640, 0.035
    elif args and args[0] == "draft":
        samples, res_x, res_y, adapt = 24, 540, 960, 0.032
    elif args and args[0] == "look720":
        samples, res_x, res_y, adapt = 24, 720, 1280, 0.032
    elif args and args[0] == "look":
        samples, res_x, res_y, adapt = 28, 1080, 1920, 0.032
    elif args and args[0] == "final":
        samples, res_x, res_y, adapt = 32, 1080, 1920, 0.030

    # Relink relative ./assets/ images cleanly on Linux runners if needed
    here = os.path.dirname(os.path.abspath(__file__))
    assets_dir = os.path.join(here, "assets")
    for img in bpy.data.images:
        if img.packed_file is None and img.filepath:
            bn = os.path.basename(img.filepath.replace("\\", "/"))
            cand = os.path.join(assets_dir, bn)
            if os.path.exists(cand):
                img.filepath = cand

    configure_cycles(samples=samples, res_x=res_x, res_y=res_y, adapt=adapt)
    S = bpy.context.scene
    out_dir = os.environ["OUT"]
    os.makedirs(out_dir, exist_ok=True)
    frames = [int(x) for x in os.environ["FRAMES"].split(",") if x.strip()]
    for f in frames:
        t0 = time.time()
        S.frame_set(f)
        S.render.filepath = os.path.join(out_dir, f"{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} {time.time() - t0:.1f} s", flush=True)

if __name__ == "__main__":
    main()
