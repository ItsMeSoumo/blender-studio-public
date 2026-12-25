"""grade.py — Restrained 12-bit gbrp12le cinema grade preserving VDB smoke curls & teal nadir (#020A10)."""
import glob
import os
import subprocess
import sys

from PIL import Image, ImageDraw

# Preserves deep-abyss teal (#03131C zenith -> #020A10 nadir) without crushing blacks or blowing highlights!
STILL_GRADE_DEFAULT = (
    "[0:v]format=gbrp12le,split[a][b];"
    "[b]colorlevels=rimin=0.68:gimin=0.68:bimin=0.66,gblur=sigma=18[bl];"
    "[a][bl]blend=all_mode=screen:all_opacity=0.18,"
    "curves=all='0/0.006 0.16/0.175 0.50/0.515 0.84/0.865 1/0.996',"
    "colorbalance=rs=-0.012:gs=0.002:bs=0.020:rh=0.008:gh=0.006:bh=-0.006,"
    "vignette=PI/13,noise=alls=2:allf=t,format=rgb24[v]"
)

STILL_GRADE_FLASH = (
    "[0:v]format=gbrp12le,split[a][b];"
    "[b]colorlevels=rimin=0.72:gimin=0.68:bimin=0.62,gblur=sigma=24[bl];"
    "[a][bl]blend=all_mode=screen:all_opacity=0.18,"
    "curves=all='0/0.006 0.16/0.175 0.50/0.515 0.84/0.865 1/0.996',"
    "colorbalance=rs=-0.012:gs=0.000:bs=0.018:rh=0.022:gh=0.008:bh=-0.014,"
    "vignette=PI/13,noise=alls=2:allf=t,format=rgb24[v]"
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
