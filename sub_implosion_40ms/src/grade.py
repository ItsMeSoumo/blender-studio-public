"""grade.py — 12-bit gbrp12le cinema film grade & proof contact sheet builder (uniform bt709)."""
import glob
import os
import subprocess
import sys

from PIL import Image, ImageDraw

# Tuned for 10:1 pitch-dark abyssal metal + fiery adiabatic flash bloom (DhP0sJ3Bmkz look!)
STILL_GRADE_DEFAULT = (
    "[0:v]format=gbrp12le,split[a][b];"
    "[b]colorlevels=rimin=0.58:gimin=0.58:bimin=0.56,gblur=sigma=20[bl];"
    "[a][bl]blend=all_mode=screen:all_opacity=0.28,"
    "curves=all='0/0.0 0.18/0.145 0.50/0.51 0.80/0.83 1/0.995',"
    "colorbalance=rs=-0.018:gs=0.0:bs=0.024:rh=0.012:gh=0.008:bh=-0.008,"
    "vignette=PI/10,noise=alls=2:allf=t,format=rgb24[v]"
)

# Stronger selective fiery bloom on adiabatic flash frame (f=570)
STILL_GRADE_FLASH = (
    "[0:v]format=gbrp12le,split[a][b];"
    "[b]colorlevels=rimin=0.45:gimin=0.40:bimin=0.35,gblur=sigma=28[bl];"
    "[a][bl]blend=all_mode=screen:all_opacity=0.42,"
    "curves=all='0/0.0 0.18/0.14 0.50/0.52 0.82/0.87 1/0.998',"
    "colorbalance=rs=-0.015:gs=-0.004:bs=0.018:rh=0.035:gh=0.014:bh=-0.022,"
    "vignette=PI/9,noise=alls=2:allf=t,format=rgb24[v]"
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
