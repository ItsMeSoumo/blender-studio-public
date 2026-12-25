"""textures_gen.py — Rich 2K PBR & crisp diegetic callout textures for sub_implosion_40ms (Run #3)."""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def make_carbon_fiber_2k(out_dir, size=1024):
    """Deep matte-satin 2x2 twill woven carbon fiber (#10141A base, high-contrast weave + handling wear)."""
    cell = 32  # Bigger crisp twill tow cells so weave reads unmistakably wide AND macro!
    xs = np.arange(size)[None, :]
    ys = np.arange(size)[:, None]
    ix = xs // cell
    iy = ys // cell
    u = (xs % cell) / float(cell)
    v = (ys % cell) / float(cell)
    is_warp = ((ix + iy) % 4) < 2

    crown_warp = np.sin(np.pi * u) ** 0.75
    crown_weft = np.sin(np.pi * v) ** 0.75
    fil_warp = 0.80 + 0.20 * np.sin(v * math.pi * 12.0)
    fil_weft = 0.80 + 0.20 * np.sin(u * math.pi * 12.0)

    h = np.where(is_warp, 0.22 + 0.78 * crown_warp * fil_warp, 0.08 + 0.62 * crown_weft * fil_weft)
    rng = np.random.default_rng(1337)
    # Subtle mottled salt-streak / handling smudge variation
    coarse = Image.fromarray(rng.uniform(0, 255, (64, 64)).astype(np.uint8)).resize((size, size), Image.BICUBIC)
    smudge = (np.asarray(coarse, dtype=np.float32) / 255.0 - 0.5) * 0.22
    noise = rng.normal(0.0, 0.015, (size, size)).astype(np.float32)
    h = np.clip(h + noise, 0.0, 1.0)

    # Rich matte-dark charcoal aerospace carbon (#10141A average, subtle diagonal contrast!)
    base_warp = np.stack([h * 34 + 6, h * 39 + 8, h * 46 + 11], axis=-1)
    base_weft = np.stack([h * 15 + 4, h * 18 + 5, h * 23 + 7], axis=-1)
    alb = np.where(is_warp[..., None], base_warp, base_weft)
    alb = np.clip(alb * (1.0 + smudge[..., None] * 0.55), 0, 255).astype(np.uint8)
    Image.fromarray(alb, "RGB").save(os.path.join(out_dir, "cf_albedo.png"))

    # Roughness 0.28-0.52 (matte-satin resin twill — kills giant silver thermos reflection!)
    rgh = np.where(is_warp, 0.44 - 0.16 * crown_warp, 0.52 - 0.14 * crown_weft)
    rgh = np.clip(rgh + smudge * 0.35 + noise, 0.26, 0.60)
    Image.fromarray((rgh * 255).astype(np.uint8), "L").save(os.path.join(out_dir, "cf_rough.png"))

    # Strong OpenGL normal map for crisp diagonal twill light break-up
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 5.2
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 5.2
    nx, ny, nz = -dx, dy, np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([(nx * inv * 0.5 + 0.5), (ny * inv * 0.5 + 0.5), (nz * inv * 0.5 + 0.5)], axis=-1)
    n_img = Image.fromarray(np.clip(nrm * 255, 0, 255).astype(np.uint8), "RGB")
    r_img = Image.fromarray((rgh * 255).astype(np.uint8), "L")
    dr = ImageDraw.Draw(r_img)
    da = ImageDraw.Draw(Image.fromarray(alb, "RGB"))
    # Subtle micro-scratches on carbon resin
    py_rng = random.Random(202)
    alb_im = Image.fromarray(alb, "RGB")
    da = ImageDraw.Draw(alb_im)
    for _ in range(90):
        x0, y0 = py_rng.randint(0, size - 1), py_rng.randint(0, size - 1)
        ln = py_rng.randint(18, 120)
        ang = py_rng.uniform(-0.6, 0.6)
        x1, y1 = x0 + int(math.cos(ang) * ln), y0 + int(math.sin(ang) * ln)
        da.line([(x0, y0), (x1, y1)], fill=(48, 56, 66), width=1)
        dr.line([(x0, y0), (x1, y1)], fill=py_rng.randint(135, 170), width=1)
    alb_im.save(os.path.join(out_dir, "cf_albedo.png"))
    r_img.save(os.path.join(out_dir, "cf_rough.png"))
    n_img.save(os.path.join(out_dir, "cf_normal.png"))


def make_brushed_titanium(out_dir, size=1024):
    """Directional machined Grade-5 brushed titanium grain + micro-scratches + oil grime."""
    rng = np.random.default_rng(4242)
    row_base = rng.uniform(-0.16, 0.16, (size, 1)).astype(np.float32)
    fine = rng.normal(0.0, 0.04, (size, size)).astype(np.float32)
    streak = row_base + fine * 0.55
    ys = np.linspace(0, math.pi * 12, size, dtype=np.float32)[:, None]
    band = 0.035 * np.sin(ys) + 0.02 * np.cos(ys * 2.7)
    val = np.clip(0.66 + streak + band, 0.32, 0.90)

    img_a = Image.fromarray((np.stack([val * 0.94, val * 0.98, val * 1.03], axis=-1) * 255).clip(0, 255).astype(np.uint8), "RGB")
    img_r = Image.fromarray((np.clip(0.30 + (0.68 - val) * 0.65, 0.18, 0.62) * 255).astype(np.uint8), "L")
    img_b = Image.fromarray((np.clip(0.50 + streak * 2.2 + band * 1.5, 0.0, 1.0) * 255).astype(np.uint8), "L")

    da, dr, db = ImageDraw.Draw(img_a), ImageDraw.Draw(img_r), ImageDraw.Draw(img_b)
    py_rng = random.Random(77)
    for _ in range(210):
        x0, y0 = py_rng.randint(0, size - 1), py_rng.randint(0, size - 1)
        ln = py_rng.randint(25, 190)
        ang = py_rng.uniform(-0.35, 0.35) + (math.pi * 0.5 if py_rng.random() < 0.12 else 0.0)
        x1, y1 = x0 + int(math.cos(ang) * ln), y0 + int(math.sin(ang) * ln)
        da.line([(x0, y0), (x1, y1)], fill=(208, 218, 228), width=1)
        dr.line([(x0, y0), (x1, y1)], fill=py_rng.randint(48, 82), width=1)
        db.line([(x0, y0), (x1, y1)], fill=py_rng.randint(72, 112), width=1)

    img_a.save(os.path.join(out_dir, "ti_albedo.png"))
    img_r.save(os.path.join(out_dir, "ti_rough.png"))
    img_b.save(os.path.join(out_dir, "ti_bump.png"))


def make_liner_panels(out_dir, size=1024):
    """Dark gunmetal/anodized-slate machined aluminum pressure-hull liner with seams & rivets."""
    col = Image.new("RGB", (size, size), (22, 28, 35))
    rgh = Image.new("L", (size, size), 108)
    bmp = Image.new("L", (size, size), 128)
    dc, dr, db = ImageDraw.Draw(col), ImageDraw.Draw(rgh), ImageDraw.Draw(bmp)

    rng = random.Random(808)
    # Subtle brushed aluminum grain
    for _ in range(1800):
        y = rng.randint(0, size - 1)
        v = rng.randint(18, 34)
        dc.line([(0, y), (size, y)], fill=(v, v + 5, v + 11), width=1)
        rv = rng.randint(90, 128)
        dr.line([(0, y), (size, y)], fill=rv, width=1)

    # Panel grid seams + corner rivets
    step = 256
    for py in range(0, size, step):
        for px in range(0, size, step):
            # Subtle per-panel shade variation
            delta = rng.randint(-5, 6)
            patch = Image.new("RGB", (step - 6, step - 6), (22 + delta, 28 + delta, 36 + delta))
            col.paste(patch, (px + 3, py + 3))
            dc.rectangle([px, py, px + step - 1, py + step - 1], outline=(8, 10, 13), width=4)
            db.rectangle([px, py, px + step - 1, py + step - 1], outline=42, width=4)
            dr.rectangle([px, py, px + step - 1, py + step - 1], outline=185, width=4)
            # Rivets along panel perimeter
            for off in range(28, step - 12, 40):
                for rx, ry in ((px + off, py + 14), (px + off, py + step - 14), (px + 14, py + off), (px + step - 14, py + off)):
                    dc.ellipse([rx - 4, ry - 4, rx + 4, ry + 4], fill=(48, 56, 66), outline=(10, 12, 16))
                    db.ellipse([rx - 4, ry - 4, rx + 4, ry + 4], fill=215)

    col.save(os.path.join(out_dir, "liner_albedo.png"))
    rgh.save(os.path.join(out_dir, "liner_rough.png"))
    bmp.filter(ImageFilter.GaussianBlur(0.7)).save(os.path.join(out_dir, "liner_bump.png"))


def make_diamond_deck(out_dir, size=512):
    col = Image.new("RGB", (size, size), (24, 30, 38))
    bmp = Image.new("L", (size, size), 96)
    step = 32
    for y in range(0, size, step):
        for x in range(0, size, step):
            flip = ((x // step) + (y // step)) % 2 == 0
            for is_col, im in ((True, col), (False, bmp)):
                patch = Image.new("RGBA", (step, step), (0, 0, 0, 0))
                pd = ImageDraw.Draw(patch)
                fill = (74, 84, 96, 255) if is_col else (232, 232, 232, 255)
                pd.rounded_rectangle([12, 5, 20, 27], radius=3, fill=fill)
                patch = patch.rotate(45 if flip else -45, resample=Image.BICUBIC)
                if is_col:
                    im.paste(patch.convert("RGB"), (x, y), patch)
                else:
                    im.paste(patch.convert("L"), (x, y), patch)
    col.save(os.path.join(out_dir, "deck_albedo.png"))
    bmp.filter(ImageFilter.GaussianBlur(0.6)).save(os.path.join(out_dir, "deck_bump.png"))


def make_console_screen(out_dir):
    w, h = 1024, 512
    im = Image.new("RGB", (w, h), (3, 12, 20))
    d = ImageDraw.Draw(im)
    for x in range(64, w, 96):
        d.line([(x, 40), (x, h - 40)], fill=(16, 62, 86), width=2)
    for y in range(64, h, 80):
        d.line([(40, y), (w - 40, y)], fill=(16, 62, 86), width=2)
    pts = [(x, 110 + ((x - 56) / float(w - 112)) ** 2 * 270 + math.sin((x - 56) / 60.0) * 10) for x in range(56, w - 56, 12)]
    d.line(pts, fill=(44, 218, 255), width=6)
    im.save(os.path.join(out_dir, "console_screen.png"))


def make_diegetic_label(out_path, text, sub, color_rgb, sub_rgb, font_path, w=1400, h=300):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f_main = ImageFont.truetype(font_path, 120)
    f_sub = ImageFont.truetype(font_path, 52)
    ly = h - 34
    col_line = (*color_rgb, 195)
    d.line([(90, ly), (w - 90, ly)], fill=col_line, width=4)
    d.line([(90, ly - 16), (90, ly + 16)], fill=col_line, width=4)
    d.line([(w - 90, ly - 16), (w - 90, ly + 16)], fill=col_line, width=4)

    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    bb = d.textbbox((0, 0), text, font=f_main)
    tx, ty = (w - (bb[2] - bb[0])) // 2, 26
    sd.text((tx, ty + 6), text, font=f_main, fill=(0, 8, 16, 250))
    bbs = d.textbbox((0, 0), sub, font=f_sub)
    sx, sy = (w - (bbs[2] - bbs[0])) // 2, 170
    sd.text((sx, sy + 4), sub, font=f_sub, fill=(0, 8, 16, 245))
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    im = Image.alpha_composite(im, sh)
    im = Image.alpha_composite(im, sh)  # double soft shadow for crisp readability over luminous cyan!

    d = ImageDraw.Draw(im)
    d.text((tx, ty), text, font=f_main, fill=(*color_rgb, 255))
    d.text((sx, sy), sub, font=f_sub, fill=(*sub_rgb, 238))
    im.save(out_path)


def generate_all(out_dir, font_path):
    os.makedirs(out_dir, exist_ok=True)
    make_carbon_fiber_2k(out_dir, 1024)
    make_brushed_titanium(out_dir, 1024)
    make_liner_panels(out_dir, 1024)
    make_diamond_deck(out_dir, 512)
    make_console_screen(out_dir)
    make_diegetic_label(os.path.join(out_dir, "lbl_depth_3800.png"), "3,800 m", "DIVE DEPTH", (255, 212, 72), (242, 252, 255), font_path)
    make_diegetic_label(os.path.join(out_dir, "lbl_psi_380.png"), "380 ATM  ·  5,500 PSI", "HYDROSTATIC LOAD", (240, 252, 255), (140, 238, 255), font_path, w=1680, h=300)
    make_diegetic_label(os.path.join(out_dir, "lbl_40ms.png"), "40 ms", "IMPLOSION TIME", (255, 68, 52), (255, 244, 240), font_path, w=1100, h=300)
    make_diegetic_label(os.path.join(out_dir, "lbl_blink.png"), "150 ms BLINK", "3.75× SLOWER", (250, 253, 255), (186, 238, 255), font_path, w=1380, h=300)
    print("TEXTURES_GEN_OK", out_dir)


if __name__ == "__main__":
    import sys
    generate_all(sys.argv[1], sys.argv[2])
