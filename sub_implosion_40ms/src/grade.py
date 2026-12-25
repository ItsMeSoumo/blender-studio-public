"""grade.py — 12-bit gbrp12le cinema film grade preserving deep-abyss teal gradient (uniform bt709)."""
import glob
import os
import subprocess
import sys

from PIL import Image, ImageDraw

# Preserves deep-abyss teal (#03131C zenith -> #010408 nadir) without crushing blacks into outer space!
STILL_GRADE_DEFAULT = (
    "[0:v]format=gbrp12le,split[a][b];"
    "[b]colorlevels=rimin=0.62:gimin=0.62:bimin=0.60,gblur=sigma=18[bl];"
    "[a][bl]blend=all_mode=screen:all_opacity=0.22,"
    "curves=all='0/0.004 0.16/0.165 0.50/0.515 0.82/0.85 1/0.995',"
    "colorbalance=rs=-0.015:gs=0.004:bs=0.020:rh=0.010:gh=0.008:bh=-0.006,"
    "vignette=PI/11,noise=alls=2:allf=t,format=rgb24[v]"
)

STILL_GRADE_FLASH = (
    "[0:v]format=gbrp12le,split[a][b];"
    "[b]colorlevels=rimin=0.48:gimin=0.44:bimin=0.38,gblur=sigma=30[bl];"
    "[a][bl]blend=all_mode=screen:all_opacity=0.38,"
    "curves=all='0/0.004 0.18/0.175 0.50/0.525 0.82/0.875 1/0.998',"
    "colorbalance=rs=-0.014:gs=0.0:bs=0.018:rh=0.030:gh=0.014:bh=-0.018,"
    "vignette=PI/10,noise=alls=2:allf=t,format=rgb24[v]"
)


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
    sheet = Image.new("RGB", (cols * tw, rows * th), (3, 7, 12))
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
    else:
        sys.exit(f"Unknown cmd: {cmd}")


if __name__ == "__main__":
    main()
