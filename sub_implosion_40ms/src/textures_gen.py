"""textures_gen.py — Procedural 2K PBR & crisp diegetic callout textures for sub_implosion_40ms."""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def make_carbon_fiber_2k(out_dir, size=1024):
    """2x2 twill woven carbon fiber: albedo, roughness, normal (OpenGL)."""
    cell = 16
    xs = np.arange(size)[None, :]
    ys = np.arange(size)[:, None]
    ix = xs // cell
    iy = ys // cell
    u = (xs % cell) / float(cell)
    v = (ys % cell) / float(cell)
    is_warp = ((ix + iy) % 4) < 2

    # Smooth crowned tow profile
    crown_warp = np.sin(np.pi * u)
    crown_weft = np.sin(np.pi * v)
    # Fine filament micro-striations along tow axis
    fil_warp = 0.88 + 0.12 * np.sin(v * math.pi * 10.0)
    fil_weft = 0.88 + 0.12 * np.sin(u * math.pi * 10.0)

    h = np.where(is_warp, 0.30 + 0.70 * crown_warp * fil_warp, 0.18 + 0.62 * crown_weft * fil_weft)
    # Faint composite resin micro-variation
    rng = np.random.default_rng(1337)
    noise = rng.normal(0.0, 0.018, (size, size)).astype(np.float32)
    h = np.clip(h + noise, 0.0, 1.0)

    # Albedo (deep graphite-charcoal aerospace weave — cool metallic tint on crowns)
    base_warp = np.stack([h * 46 + 8, h * 53 + 10, h * 62 + 12], axis=-1)
    base_weft = np.stack([h * 28 + 6, h * 33 + 7, h * 40 + 9], axis=-1)
    alb = np.where(is_warp[..., None], base_warp, base_weft)
    Image.fromarray(np.clip(alb, 0, 255).astype(np.uint8), "RGB").save(os.path.join(out_dir, "cf_albedo.png"))

    # Roughness (darker on raised resin-rich tow crowns, rougher inside weave valleys)
    rgh = np.where(is_warp, 0.56 - 0.34 * crown_warp, 0.64 - 0.30 * crown_weft)
    rgh = np.clip(rgh + noise * 1.4, 0.16, 0.82)
    Image.fromarray((rgh * 255).astype(np.uint8), "L").save(os.path.join(out_dir, "cf_rough.png"))

    # Tangent-space OpenGL normal map
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 3.8
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 3.8
    nx = -dx
    ny = dy  # OpenGL +Y up
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([(nx * inv * 0.5 + 0.5), (ny * inv * 0.5 + 0.5), (nz * inv * 0.5 + 0.5)], axis=-1)
    Image.fromarray(np.clip(nrm * 255, 0, 255).astype(np.uint8), "RGB").save(os.path.join(out_dir, "cf_normal.png"))


def make_brushed_titanium(out_dir, size=1024):
    """Directional machined Grade-5 brushed titanium grain + micro-scratches."""
    rng = np.random.default_rng(4242)
    # Strong horizontal lathe-turned brushed streaks
    row_base = rng.uniform(-0.16, 0.16, (size, 1)).astype(np.float32)
    fine = rng.normal(0.0, 0.04, (size, size)).astype(np.float32)
    streak = row_base + fine * 0.55
    # Slight smooth vertical tonal variation (machining bands)
    ys = np.linspace(0, math.pi * 12, size, dtype=np.float32)[:, None]
    band = 0.035 * np.sin(ys) + 0.02 * np.cos(ys * 2.7)
    val = np.clip(0.68 + streak + band, 0.35, 0.92)

    img_a = Image.fromarray((np.stack([val * 0.95, val * 0.98, val * 1.03], axis=-1) * 255).clip(0, 255).astype(np.uint8), "RGB")
    img_r = Image.fromarray((np.clip(0.30 + (0.68 - val) * 0.65, 0.18, 0.62) * 255).astype(np.uint8), "L")
    img_b = Image.fromarray((np.clip(0.50 + streak * 2.2 + band * 1.5, 0.0, 1.0) * 255).astype(np.uint8), "L")

    # Add realistic fine diagonal handling micro-scratches
    da = ImageDraw.Draw(img_a)
    dr = ImageDraw.Draw(img_r)
    db = ImageDraw.Draw(img_b)
    py_rng = random.Random(77)
    for _ in range(180):
        x0 = py_rng.randint(0, size - 1)
        y0 = py_rng.randint(0, size - 1)
        ln = py_rng.randint(25, 190)
        ang = py_rng.uniform(-0.35, 0.35) + (math.pi * 0.5 if py_rng.random() < 0.12 else 0.0)
        x1 = x0 + int(math.cos(ang) * ln)
        y1 = y0 + int(math.sin(ang) * ln)
        da.line([(x0, y0), (x1, y1)], fill=(210, 218, 226), width=1)
        dr.line([(x0, y0), (x1, y1)], fill=py_rng.randint(45, 78), width=1)
        db.line([(x0, y0), (x1, y1)], fill=py_rng.randint(70, 110), width=1)

    img_a.save(os.path.join(out_dir, "ti_albedo.png"))
    img_r.save(os.path.join(out_dir, "ti_rough.png"))
    img_b.save(os.path.join(out_dir, "ti_bump.png"))


def make_diamond_deck(out_dir, size=512):
    """Interior machined diamond-plate deck floor."""
    col = Image.new("RGB", (size, size), (38, 44, 52))
    bmp = Image.new("L", (size, size), 96)
    step = 32
    for y in range(0, size, step):
        for x in range(0, size, step):
            flip = ((x // step) + (y // step)) % 2 == 0
            for is_col, im in ((True, col), (False, bmp)):
                patch = Image.new("RGBA", (step, step), (0, 0, 0, 0))
                pd = ImageDraw.Draw(patch)
                fill = (94, 106, 120, 255) if is_col else (232, 232, 232, 255)
                pd.rounded_rectangle([12, 5, 20, 27], radius=3, fill=fill)
                patch = patch.rotate(45 if flip else -45, resample=Image.BICUBIC)
                if is_col:
                    im.paste(patch.convert("RGB"), (x, y), patch)
                else:
                    im.paste(patch.convert("L"), (x, y), patch)
    col.save(os.path.join(out_dir, "deck_albedo.png"))
    bmp.filter(ImageFilter.GaussianBlur(0.6)).save(os.path.join(out_dir, "deck_bump.png"))


def make_console_screen(out_dir):
    """Minimal clean internal pressure telemetry display."""
    w, h = 1024, 512
    im = Image.new("RGB", (w, h), (4, 14, 24))
    d = ImageDraw.Draw(im)
    for x in range(64, w, 96):
        d.line([(x, 40), (x, h - 40)], fill=(18, 66, 92), width=2)
    for y in range(64, h, 80):
        d.line([(40, y), (w - 40, y)], fill=(18, 66, 92), width=2)
    pts = []
    for x in range(56, w - 56, 12):
        u = (x - 56) / float(w - 112)
        y = 110 + u * u * 270 + math.sin(u * 14.0) * 10
        pts.append((x, y))
    d.line(pts, fill=(40, 224, 255), width=6)
    im.save(os.path.join(out_dir, "console_screen.png"))


def make_diegetic_label(out_path, text, sub, color_rgb, sub_rgb, font_path, w=1400, h=300):
    """Transparent crisp typography arc texture with sleek hairline tick bar (NO box!)."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f_main = ImageFont.truetype(font_path, 120)
    f_sub = ImageFont.truetype(font_path, 52)

    # Hairline tick underline
    ly = h - 34
    col_line = (*color_rgb, 210)
    d.line([(90, ly), (w - 90, ly)], fill=col_line, width=5)
    d.line([(90, ly - 18), (90, ly + 18)], fill=col_line, width=5)
    d.line([(w - 90, ly - 18), (w - 90, ly + 18)], fill=col_line, width=5)

    # Soft shadow layer for ultra-clean contrast over dark abyss
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    bb = d.textbbox((0, 0), text, font=f_main)
    tx = (w - (bb[2] - bb[0])) // 2
    ty = 26
    sd.text((tx, ty + 6), text, font=f_main, fill=(0, 0, 0, 220))
    bbs = d.textbbox((0, 0), sub, font=f_sub)
    sx = (w - (bbs[2] - bbs[0])) // 2
    sy = 170
    sd.text((sx, sy + 4), sub, font=f_sub, fill=(0, 0, 0, 210))
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    im = Image.alpha_composite(im, sh)

    d = ImageDraw.Draw(im)
    d.text((tx, ty), text, font=f_main, fill=(*color_rgb, 255))
    d.text((sx, sy), sub, font=f_sub, fill=(*sub_rgb, 240))
    im.save(out_path)


def generate_all(out_dir, font_path):
    os.makedirs(out_dir, exist_ok=True)
    make_carbon_fiber_2k(out_dir, 1024)
    make_brushed_titanium(out_dir, 1024)
    make_diamond_deck(out_dir, 512)
    make_console_screen(out_dir)
    make_diegetic_label(
        os.path.join(out_dir, "lbl_depth_3400.png"),
        "3,400 m", "DIVE DEPTH",
        (255, 190, 62), (218, 240, 252), font_path,
    )
    make_diegetic_label(
        os.path.join(out_dir, "lbl_psi_380.png"),
        "380 ATM  ·  5,500 PSI", "HYDROSTATIC LOAD",
        (78, 224, 255), (225, 244, 255), font_path, w=1680, h=300,
    )
    make_diegetic_label(
        os.path.join(out_dir, "lbl_40ms.png"),
        "40 ms", "IMPLOSION TIME",
        (255, 58, 46), (255, 238, 235), font_path, w=1100, h=300,
    )
    make_diegetic_label(
        os.path.join(out_dir, "lbl_blink.png"),
        "150 ms BLINK", "3.75× SLOWER",
        (255, 255, 255), (168, 228, 255), font_path, w=1380, h=300,
    )
    print("TEXTURES_GEN_OK", out_dir)


if __name__ == "__main__":
    import sys
    out_d = sys.argv[1]
    font_p = sys.argv[2]
    generate_all(out_d, font_p)
