"""grade_v2.py — V2 Playblast & Final assembler (bt709 3-tag uniform, 24-tile 1fps grid, VDB evolution strip, metrics)."""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

# Crisp vibrant cyan studio grade (preserves luminous #1D8EA8 water + fiery highlights + readable lower edge!)
VIDEO_GRADE_V2 = (
    "[0:v]format=gbrp12le,split[a][b];"
    "[b]colorlevels=rimin=0.72:gimin=0.72:bimin=0.70,gblur=sigma=14[bl];"
    "[a][bl]blend=all_mode=screen:all_opacity=0.14,"
    "curves=all='0/0.008 0.18/0.195 0.50/0.515 0.85/0.875 1/0.996',"
    "vignette=PI/14,format=rgb24"
)


def _ff_escape(path):
    return os.path.abspath(path).replace("\\", "/").replace(":", "\\:")


def make_sheet(img_paths, out_jpg, labels=None, cols=6, tw=270, th=480):
    if not img_paths:
        sys.exit("No images for contact sheet")
    rows = (len(img_paths) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * th), (6, 30, 44))
    draw = ImageDraw.Draw(sheet)
    for i, path in enumerate(img_paths):
        im = Image.open(path).convert("RGB").resize((tw, th), Image.LANCZOS)
        r, c = divmod(i, cols)
        x, y = c * tw, r * th
        sheet.paste(im, (x, y))
        lbl = labels[i] if labels and i < len(labels) else os.path.basename(path)
        draw.rectangle([x + 4, y + 4, x + min(tw - 4, 152), y + 26], fill=(0, 0, 0))
        draw.text((x + 8, y + 9), lbl, fill=(210, 248, 255))
    sheet.save(out_jpg, quality=92)
    print(f"SHEET_OK -> {out_jpg} ({len(img_paths)} tiles, {cols}x{rows})", flush=True)


def aggregate_stats(raw_dir, out_json):
    frame_times = {}
    part_walls = {}
    vdb_count = non_vdb_count = 0
    for lp in sorted(glob.glob(os.path.join(raw_dir, "log_part_*.txt"))):
        m_p = re.search(r"log_part_(\d+)\.txt", os.path.basename(lp))
        pid = int(m_p.group(1)) if m_p else -1
        txt = open(lp, encoding="utf-8", errors="replace").read()
        for m in re.finditer(r"FRAME_DONE \[\d+/\d+\] f=(\d+) t=([\d.]+)s wall=([\d.]+)s bytes=(\d+) vdb=(True|False)", txt):
            fi, wt, is_vdb = int(m.group(1)), float(m.group(3)), (m.group(5) == "True")
            frame_times[fi] = {"wall_s": wt, "bytes": int(m.group(4)), "vdb": is_vdb, "part": pid}
            if is_vdb:
                vdb_count += 1
            else:
                non_vdb_count += 1
        m_tot = re.search(r"RENDER_ALL_DONE total_wall=([\d.]+)s", txt)
        if m_tot:
            part_walls[str(pid)] = round(float(m_tot.group(1)), 1)
    walls = [v["wall_s"] for v in frame_times.values()]
    vw = [v["wall_s"] for v in frame_times.values() if v["vdb"]]
    nw = [v["wall_s"] for v in frame_times.values() if not v["vdb"]]
    pw = list(part_walls.values())
    stats = {
        "total_frames_logged": len(frame_times),
        "vdb_frames": vdb_count,
        "non_vdb_frames": non_vdb_count,
        "sum_frame_wall_s": round(sum(walls), 1),
        "avg_frame_wall_s": round(sum(walls) / max(1, len(walls)), 2),
        "avg_vdb_wall_s": round(sum(vw) / max(1, len(vw)), 2),
        "avg_non_vdb_wall_s": round(sum(nw) / max(1, len(nw)), 2),
        "max_frame_wall_s": round(max(walls), 1) if walls else 0.0,
        "part_count": len(part_walls),
        "min_part_wall_s": min(pw) if pw else 0.0,
        "max_part_wall_s": max(pw) if pw else 0.0,
        "avg_part_wall_s": round(sum(pw) / max(1, len(pw)), 1) if pw else 0.0,
        "part_walls_s": part_walls,
    }
    with open(out_json, "w", encoding="utf-8") as fp:
        json.dump(stats, fp, indent=2)
    print(f"STATS_OK frames={len(frame_times)} vdb={vdb_count}(avg={stats['avg_vdb_wall_s']}s) non_vdb={non_vdb_count}(avg={stats['avg_non_vdb_wall_s']}s) part_wall=[{stats['min_part_wall_s']}..{stats['max_part_wall_s']}]s", flush=True)


def _extract_sheet(video_path, frame_indices, out_jpg, cols=6, tw=270, th=480):
    with tempfile.TemporaryDirectory() as td:
        paths, labels = [], []
        for fi in frame_indices:
            op = os.path.join(td, f"f_{fi:04d}.png")
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", video_path, "-vf", f"select=eq(n\\,{fi})", "-vsync", "0", "-frames:v", "1", op],
                check=True,
            )
            paths.append(op)
            labels.append(f"f={fi:04d} t={fi/30.0:04.1f}s")
        make_sheet(paths, out_jpg, labels=labels, cols=cols, tw=tw, th=th)


def assemble(raw_dir, out_dir, font_path, captions_json):
    os.makedirs(out_dir, exist_ok=True)
    missing, tiny = [], []
    for fi in range(720):
        p = os.path.join(raw_dir, f"frame_{fi:04d}.png")
        if not os.path.exists(p):
            missing.append(fi)
        elif os.path.getsize(p) < 8_000:
            tiny.append((fi, os.path.getsize(p)))
    if missing or tiny:
        sys.exit(f"FRAME_CHECK_FAIL missing={len(missing)}({missing[:20]}) tiny={len(tiny)}({tiny[:10]})")
    print("FRAME_CHECK_OK 720/720 PNGs present and valid", flush=True)

    # Detect actual input frame width for scaled captions
    w_in, h_in = Image.open(os.path.join(raw_dir, "frame_0000.png")).size
    sc_f = w_in / 1080.0
    print(f"PLAYBLAST_RES {w_in}x{h_in} caption_scale={sc_f:.3f}", flush=True)

    aggregate_stats(raw_dir, os.path.join(out_dir, "render_stats.json"))

    in_pat = os.path.join(raw_dir, "frame_%04d.png")
    bt709_tail = ",scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv[v]"
    enc = [
        "-map", "[v]", "-c:v", "libx264", "-crf", "18" if w_in <= 480 else "14", "-preset", "medium" if w_in <= 480 else "slow",
        "-profile:v", "high", "-level:v", "4.0", "-pix_fmt", "yuv420p",
        "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
        "-frames:v", "720", "-r", "30", "-movflags", "+faststart", "-an",
    ]

    clean_mp4 = os.path.join(out_dir, "sub_v2_playblast_clean_bt709.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "30", "-start_number", "0", "-i", in_pat, "-filter_complex", VIDEO_GRADE_V2 + bt709_tail] + enc + [clean_mp4], check=True)
    print(f"CLEAN_OK {clean_mp4} bytes={os.path.getsize(clean_mp4)}", flush=True)

    cap_doc = json.load(open(captions_json, encoding="utf-8"))
    f_size = max(16, int(round(cap_doc["font_size"] * sc_f)))
    y_px = int(round(cap_doc["y_px"] * (h_in / 1920.0)))
    sh_y = max(1, int(round(4 * sc_f)))
    font_esc = _ff_escape(font_path)
    cap_mp4 = os.path.join(out_dir, "sub_v2_playblast_captioned_bt709.mp4")
    with tempfile.TemporaryDirectory() as td:
        dts = []
        for idx, ch in enumerate(cap_doc["chunks"]):
            tf = os.path.join(td, f"cap_{idx:02d}.txt")
            with open(tf, "w", encoding="utf-8", newline="") as fp:
                fp.write(ch["text"])
            dts.append(
                f"drawtext=fontfile='{font_esc}':textfile='{_ff_escape(tf)}':expansion=none:"
                f"fontsize={f_size}:fontcolor=white:borderw=0:box=0:"
                f"shadowcolor=black@0.78:shadowx=0:shadowy={sh_y}:"
                f"x=(w-text_w)/2:y={y_px}:enable='gte(t\\,{float(ch['start']):.3f})*lt(t\\,{float(ch['end']):.3f})'"
            )
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "30", "-start_number", "0", "-i", in_pat, "-filter_complex", VIDEO_GRADE_V2 + "," + ",".join(dts) + bt709_tail] + enc + [cap_mp4], check=True)
    print(f"CAPTIONED_OK {cap_mp4} bytes={os.path.getsize(cap_mp4)}", flush=True)

    # 24-tile 1fps grid (t=0.5s .. 23.5s) from captioned playblast!
    _extract_sheet(cap_mp4, [15 + i * 30 for i in range(24)], os.path.join(out_dir, "playblast_24s_1fps.jpg"), cols=6, tw=270, th=480)
    # 12-tile VDB evolution & wipe strip from clean playblast!
    _extract_sheet(clean_mp4, [422, 444, 466, 496, 558, 566, 574, 588, 610, 640, 672, 680], os.path.join(out_dir, "vdb_anim_check.jpg"), cols=4, tw=320, th=568)


def main():
    cmd = sys.argv[1]
    if cmd == "assemble":
        assemble(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    else:
        sys.exit(f"Unknown cmd: {cmd}")


if __name__ == "__main__":
    main()
