"""Compute LUMA / VOID / RGB stats and build a 3x2 labelled proof contact sheet."""
import os
import sys
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def frame_stats(path):
    im = Image.open(path).convert("RGB")
    arr = np.asarray(im, dtype=np.float32)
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
    in_dir = sys.argv[1]
    out_sheet = sys.argv[2]
    out_json = sys.argv[3]
    frames = [int(x) for x in sys.argv[4].split(",")]
    labels = {
        36: "Set A f=0036 Plunge 3,800m",
        165: "Set B f=0165 Gauge 5,500 PSI",
        252: "Set C f=0252 Macro Crack/Bolt",
        370: "Set D f=0370 Cabin Blink 40vs150ms",
        456: "Set E f=0456 3-Lobe Collapse",
        515: "Set E f=0515 FLIP Water Slam",
        569: "Set E f=0569 Water + Flash",
    }
    tw, th = 540, 960
    cols = 4 if len(frames) > 6 else 3
    rows = (len(frames) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tw, rows * th), (8, 16, 24))
    draw = ImageDraw.Draw(canvas)
    font = None
    for fp in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",):
        if os.path.exists(fp):
            font = ImageFont.truetype(fp, 24)
            break
    stats = []
    for i, f in enumerate(frames):
        p = os.path.join(in_dir, f"frame_{f:04d}.png")
        if not os.path.exists(p):
            continue
        st = frame_stats(p)
        stats.append(st)
        im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        x = (i % cols) * tw
        y = (i // cols) * th
        canvas.paste(im, (x, y))
        tag = f"{labels.get(f, f'f={f:04d}')} | L={st['luma_med']} V={st['void_lt25_pct']}%"
        draw.rectangle([x + 10, y + 10, x + tw - 10, y + 48], fill=(0, 0, 0))
        draw.text((x + 18, y + 16), tag, fill=(255, 255, 255), font=font)
    canvas.save(out_sheet, quality=92)
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(stats, fh, indent=2)
    print(f"QC_DONE frames={len(stats)} sheet={out_sheet}")


if __name__ == "__main__":
    main()
