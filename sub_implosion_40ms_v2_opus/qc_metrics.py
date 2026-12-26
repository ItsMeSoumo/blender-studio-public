"""Compute LUMA / VOID / RGB stats + wall_s + 20-way 720f ETA + labelled contact sheet."""
import glob
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

LABELS = {
    36: "A f=0036 Plunge 3,800m",
    150: "B f=0150 380 ATM / 5,500 PSI",
    252: "C f=0252 Macro Crack + Bolt",
    315: "D f=0315 Cabin Cutaway + Leaks",
    395: "D f=0395 40ms vs 150ms Blink",
    480: "E f=0480 3/4-Lobe Collapse",
    525: "E f=0525 Whitewater Slam",
    565: "E f=0565 Peak Plasma Flash",
    675: "A f=0675 Bubble Curtain Loop",
    710: "A f=0710 Loop Return Intact",
}


def frame_stats(path):
    arr = np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)
    luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
    h = arr.shape[0]
    return {
        "file": os.path.basename(path),
        "size": [int(arr.shape[1]), int(arr.shape[0])],
        "luma_med": round(float(np.median(luma)), 2),
        "luma_mean": round(float(np.mean(luma)), 2),
        "p95_luma": round(float(np.percentile(luma, 95)), 2),
        "void_lt25_pct": round(float((luma < 25).mean() * 100), 2),
        "void_lt40_pct": round(float((luma < 40).mean() * 100), 2),
        "top_rgb": [round(float(x), 1) for x in arr[: h // 3].mean(axis=(0, 1))],
        "mid_rgb": [round(float(x), 1) for x in arr[h // 3 : 2 * h // 3].mean(axis=(0, 1))],
        "bot_rgb": [round(float(x), 1) for x in arr[2 * h // 3 :].mean(axis=(0, 1))],
    }


def main():
    in_dir, out_sheet, out_json = sys.argv[1], sys.argv[2], sys.argv[3]
    frames = [int(x) for x in sys.argv[4].split(",") if x.strip()]
    tw = int(sys.argv[5]) if len(sys.argv) > 5 else 432
    th = int(tw * 16 / 9)

    wall_map = {}
    for sp in glob.glob(os.path.join(in_dir, "stats_*.json")):
        try:
            d = json.load(open(sp, encoding="utf-8"))
            for row in d.get("frames", []):
                wall_map[int(row["frame"])] = row["wall_s"]
        except Exception:
            pass

    cols = 5 if len(frames) >= 8 else 4
    rows = (len(frames) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tw, rows * th), (8, 14, 22))
    draw = ImageDraw.Draw(canvas)
    font = None
    for fp in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        if os.path.exists(fp):
            font = ImageFont.truetype(fp, max(14, tw // 24))
            break

    per_frame = []
    for i, f in enumerate(frames):
        p = os.path.join(in_dir, f"frame_{f:04d}.png")
        if not os.path.exists(p):
            continue
        st = frame_stats(p)
        st["frame"] = f
        st["wall_s"] = wall_map.get(f)
        per_frame.append(st)
        im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        x = (i % cols) * tw
        y = (i // cols) * th
        canvas.paste(im, (x, y))
        w_txt = f" {st['wall_s']:.0f}s" if st["wall_s"] is not None else ""
        tag = f"{LABELS.get(f, f'f={f:04d}')} | L={st['luma_med']:.0f} V={st['void_lt25_pct']:.1f}%{w_txt}"
        bar_h = max(28, th // 22)
        draw.rectangle([x + 6, y + 6, x + tw - 6, y + 6 + bar_h], fill=(0, 0, 0))
        draw.text((x + 12, y + 10), tag, fill=(255, 255, 255), font=font)

    canvas.save(out_sheet, quality=92)
    walls = [r["wall_s"] for r in per_frame if r["wall_s"] is not None]
    mean_wall = round(sum(walls) / len(walls), 1) if walls else None
    max_wall = round(max(walls), 1) if walls else None
    # Projected 20-way round-robin 720f wall-clock (36 frames per runner)
    per_runner_f = math.ceil(720 / 20)
    proj_mean_h = round((mean_wall * per_runner_f) / 3600.0, 2) if mean_wall else None
    proj_max_h = round((max_wall * per_runner_f) / 3600.0, 2) if max_wall else None
    summary = {
        "frames_count": len(per_frame),
        "mean_wall_s": mean_wall,
        "max_wall_s": max_wall,
        "projected_20way_720f_mean_h": proj_mean_h,
        "projected_20way_720f_worst_h": proj_max_h,
        "frames": per_frame,
    }
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    print(f"QC_DONE frames={len(per_frame)} mean_wall={mean_wall}s max_wall={max_wall}s proj_20way_mean={proj_mean_h}h sheet={out_sheet}")


if __name__ == "__main__":
    main()
