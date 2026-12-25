"""grade.py — Restrained 12-bit gbrp12le cinema grade, bt709 H.264 masters, captions & QC sheets."""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

# Preserves deep-abyss teal (#03131C zenith -> #020A10 nadir) without crushing blacks or blowing highlights!
VIDEO_GRADE_CORE = (
    "[0:v]format=gbrp12le,split[a][b];"
    "[b]colorlevels=rimin=0.68:gimin=0.68:bimin=0.66,gblur=sigma=18[bl];"
    "[a][bl]blend=all_mode=screen:all_opacity=0.18,"
    "curves=all='0/0.006 0.16/0.175 0.50/0.515 0.84/0.865 1/0.996',"
    "colorbalance=rs=-0.012:gs=0.002:bs=0.020:rh=0.008:gh=0.006:bh=-0.006,"
    "vignette=PI/13,noise=alls=2:allf=t,format=rgb24"
)

STILL_GRADE_DEFAULT = VIDEO_GRADE_CORE + "[v]"

STILL_GRADE_FLASH = (
    "[0:v]format=gbrp12le,split[a][b];"
    "[b]colorlevels=rimin=0.72:gimin=0.68:bimin=0.62,gblur=sigma=24[bl];"
    "[a][bl]blend=all_mode=screen:all_opacity=0.18,"
    "curves=all='0/0.006 0.16/0.175 0.50/0.515 0.84/0.865 1/0.996',"
    "colorbalance=rs=-0.012:gs=0.000:bs=0.018:rh=0.022:gh=0.008:bh=-0.014,"
    "vignette=PI/13,noise=alls=2:allf=t,format=rgb24[v]"
)


def _ff_escape(path):
    return os.path.abspath(path).replace("\\", "/").replace(":", "\\:")


def grade_still(src, dst, is_flash=False):
    chain = STILL_GRADE_FLASH if is_flash else STILL_GRADE_DEFAULT
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex", chain, "-map", "[v]", "-frames:v", "1", dst],
        check=True,
    )
    print(f"GRADED_STILL flash={is_flash} -> {dst}", flush=True)


def make_sheet(img_paths, out_jpg, labels=None, cols=4):
    if not img_paths:
        sys.exit("No images for contact sheet")
    tw, th = 540, 960
    rows = (len(img_paths) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * th), (2, 10, 16))
    draw = ImageDraw.Draw(sheet)
    for i, path in enumerate(img_paths):
        im = Image.open(path).convert("RGB").resize((tw, th), Image.LANCZOS)
        r, c = divmod(i, cols)
        x, y = c * tw, r * th
        sheet.paste(im, (x, y))
        lbl = labels[i] if labels and i < len(labels) else os.path.basename(path)
        draw.rectangle([x + 8, y + 8, x + 280, y + 40], fill=(0, 0, 0))
        draw.text((x + 16, y + 16), lbl, fill=(210, 245, 255))
    sheet.save(out_jpg, quality=92)
    print(f"SHEET_OK -> {out_jpg} ({len(img_paths)} tiles)", flush=True)


def aggregate_stats(raw_dir, out_json):
    frame_times = {}
    part_walls = {}
    vdb_count = 0
    non_vdb_count = 0
    for lp in sorted(glob.glob(os.path.join(raw_dir, "log_part_*.txt"))):
        base = os.path.basename(lp)
        m_p = re.search(r"log_part_(\d+)\.txt", base)
        part_id = int(m_p.group(1)) if m_p else -1
        txt = open(lp, encoding="utf-8", errors="replace").read()
        for m in re.finditer(r"FRAME_DONE \[\d+/\d+\] f=(\d+) t=([\d.]+)s wall=([\d.]+)s bytes=(\d+) vdb=(True|False)", txt):
            fi = int(m.group(1))
            wt = float(m.group(3))
            is_vdb = (m.group(5) == "True")
            frame_times[fi] = {"wall_s": wt, "bytes": int(m.group(4)), "vdb": is_vdb, "part": part_id}
            if is_vdb:
                vdb_count += 1
            else:
                non_vdb_count += 1
        m_tot = re.search(r"RENDER_ALL_DONE total_wall=([\d.]+)s", txt)
        if m_tot:
            part_walls[str(part_id)] = round(float(m_tot.group(1)), 1)
    walls = [v["wall_s"] for v in frame_times.values()]
    vdb_w = [v["wall_s"] for v in frame_times.values() if v["vdb"]]
    non_w = [v["wall_s"] for v in frame_times.values() if not v["vdb"]]
    pw_vals = list(part_walls.values())
    stats = {
        "total_frames_logged": len(frame_times),
        "vdb_frames": vdb_count,
        "non_vdb_frames": non_vdb_count,
        "sum_frame_wall_s": round(sum(walls), 1),
        "avg_frame_wall_s": round(sum(walls) / max(1, len(walls)), 2),
        "avg_vdb_wall_s": round(sum(vdb_w) / max(1, len(vdb_w)), 2),
        "avg_non_vdb_wall_s": round(sum(non_w) / max(1, len(non_w)), 2),
        "max_frame_wall_s": round(max(walls), 1) if walls else 0.0,
        "part_count": len(part_walls),
        "min_part_wall_s": min(pw_vals) if pw_vals else 0.0,
        "max_part_wall_s": max(pw_vals) if pw_vals else 0.0,
        "avg_part_wall_s": round(sum(pw_vals) / max(1, len(pw_vals)), 1) if pw_vals else 0.0,
        "part_walls_s": part_walls,
    }
    with open(out_json, "w", encoding="utf-8") as fp:
        json.dump(stats, fp, indent=2)
    print(
        f"STATS_OK frames={stats['total_frames_logged']} vdb={vdb_count}(avg={stats['avg_vdb_wall_s']}s) "
        f"non_vdb={non_vdb_count}(avg={stats['avg_non_vdb_wall_s']}s) "
        f"part_wall=[{stats['min_part_wall_s']}..{stats['max_part_wall_s']}]s",
        flush=True,
    )
    return stats


def _extract_sheet_from_video(video_path, frame_indices, out_jpg, cols=4):
    with tempfile.TemporaryDirectory() as td:
        paths, labels = [], []
        for fi in frame_indices:
            out_p = os.path.join(td, f"f_{fi:04d}.png")
            subprocess.run(
                [
                    "ffmpeg", "-v", "error", "-y", "-i", video_path,
                    "-vf", f"select=eq(n\\,{fi})", "-vsync", "0", "-frames:v", "1", out_p,
                ],
                check=True,
            )
            assert os.path.exists(out_p) and os.path.getsize(out_p) > 5000, f"Failed extracting frame {fi} from {video_path}"
            paths.append(out_p)
            labels.append(f"f={fi:04d}  t={fi / 30.0:05.2f}s")
        make_sheet(paths, out_jpg, labels=labels, cols=cols)


def assemble_masters(raw_dir, out_dir, font_path, captions_json):
    os.makedirs(out_dir, exist_ok=True)
    # 1. Strict 720/720 frame completeness check (>50 KB each)
    missing, tiny = [], []
    for fi in range(720):
        p = os.path.join(raw_dir, f"frame_{fi:04d}.png")
        if not os.path.exists(p):
            missing.append(fi)
        elif os.path.getsize(p) < 50_000:
            tiny.append((fi, os.path.getsize(p)))
    if missing or tiny:
        sys.exit(f"FRAME_CHECK_FAIL missing={len(missing)}({missing[:20]}) tiny={len(tiny)}({tiny[:10]})")
    print("FRAME_CHECK_OK 720/720 PNGs present and >50KB", flush=True)

    aggregate_stats(raw_dir, os.path.join(out_dir, "render_stats.json"))

    in_pat = os.path.join(raw_dir, "frame_%04d.png")
    bt709_tail = ",scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv[v]"
    enc_flags = [
        "-map", "[v]",
        "-c:v", "libx264", "-crf", "14", "-preset", "slow",
        "-profile:v", "high", "-level:v", "4.1",
        "-pix_fmt", "yuv420p",
        "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
        "-frames:v", "720", "-r", "30",
        "-movflags", "+faststart", "-an",
    ]

    # 2. Clean silent master
    clean_mp4 = os.path.join(out_dir, "sub_implosion_clean_bt709.mp4")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-framerate", "30", "-start_number", "0", "-i", in_pat,
         "-filter_complex", VIDEO_GRADE_CORE + bt709_tail] + enc_flags + [clean_mp4],
        check=True,
    )
    print(f"MASTER_CLEAN_OK {clean_mp4} bytes={os.path.getsize(clean_mp4)}", flush=True)

    # 3. Captioned silent master (Montserrat-ExtraBold white + soft shadow, zero box/outline, rgb24 before yuv420p!)
    cap_doc = json.load(open(captions_json, encoding="utf-8"))
    f_size = int(cap_doc.get("font_size", 58))
    y_px = int(cap_doc.get("y_px", 1596))
    sh_col = cap_doc.get("shadow_color", "black@0.72")
    sh_x = int(cap_doc.get("shadow_x", 0))
    sh_y = int(cap_doc.get("shadow_y", 4))
    font_esc = _ff_escape(font_path)

    cap_mp4 = os.path.join(out_dir, "sub_implosion_captioned_bt709.mp4")
    with tempfile.TemporaryDirectory() as td:
        dt_filters = []
        for idx, ch in enumerate(cap_doc["chunks"]):
            tf = os.path.join(td, f"cap_{idx:02d}.txt")
            with open(tf, "w", encoding="utf-8", newline="") as fp:
                fp.write(ch["text"])
            tf_esc = _ff_escape(tf)
            t0 = float(ch["start"])
            t1 = float(ch["end"])
            dt_filters.append(
                f"drawtext=fontfile='{font_esc}':textfile='{tf_esc}':expansion=none:"
                f"fontsize={f_size}:fontcolor=white:borderw=0:box=0:"
                f"shadowcolor={sh_col}:shadowx={sh_x}:shadowy={sh_y}:"
                f"x=(w-text_w)/2:y={y_px}:enable='gte(t\\,{t0:.3f})*lt(t\\,{t1:.3f})'"
            )
        fc_cap = VIDEO_GRADE_CORE + "," + ",".join(dt_filters) + bt709_tail
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-framerate", "30", "-start_number", "0", "-i", in_pat,
             "-filter_complex", fc_cap] + enc_flags + [cap_mp4],
            check=True,
        )
    print(f"MASTER_CAPTIONED_OK {cap_mp4} bytes={os.path.getsize(cap_mp4)}", flush=True)

    # 4. QC contact sheet (12-up from captioned master) + VDB transition strip (12-up from clean master)
    _extract_sheet_from_video(
        cap_mp4,
        [3, 36, 90, 135, 210, 252, 340, 378, 456, 570, 624, 717],
        os.path.join(out_dir, "contact_sheet_12up.jpg"),
        cols=4,
    )
    _extract_sheet_from_video(
        clean_mp4,
        [438, 446, 456, 554, 560, 570, 586, 596, 610, 624, 660, 686],
        os.path.join(out_dir, "vdb_transition_strip.jpg"),
        cols=4,
    )


def main():
    cmd = sys.argv[1]
    if cmd == "grade":
        src, dst = sys.argv[2], sys.argv[3]
        is_flash = "0570" in os.path.basename(src) or (len(sys.argv) > 4 and sys.argv[4] == "flash")
        grade_still(src, dst, is_flash=is_flash)
    elif cmd == "sheet":
        out_jpg = sys.argv[2]
        paths = sorted(sys.argv[3:])
        if len(paths) == 1 and os.path.isdir(paths[0]):
            paths = sorted(glob.glob(os.path.join(paths[0], "*.png")))
        labels = [f"{os.path.basename(p)}" for p in paths]
        make_sheet(paths, out_jpg, labels=labels, cols=4)
    elif cmd == "assemble":
        assemble_masters(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    else:
        sys.exit(f"Unknown cmd: {cmd}")


if __name__ == "__main__":
    main()
