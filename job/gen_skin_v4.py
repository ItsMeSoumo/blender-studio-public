"""gen_skin_v4.py : Generate seamless tileable organic human skin micro-relief PBR maps (1024x1024).
Zero diamond/grid artifacts! Uses domain-warped irregular Poisson-jittered Voronoi dermatoglyphic
micro-polygons, multi-scale follicular pores, fine Langer tension lines, and warm natural melanin/vascular tint.
Writes assets/skin_col_v4.png (sRGB), assets/skin_rough_v4.png (Non-Color), assets/skin_nor_v4.png (Non-Color).
"""
import os
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
os.makedirs(ASSETS, exist_ok=True)

N = 1024

def tile_fbm(rng, octaves=(4, 8, 16, 32, 64), weights=(0.35, 0.25, 0.18, 0.13, 0.09)):
    acc = np.zeros((N, N), dtype=np.float32)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
    for freq, w in zip(octaves, weights):
        grid = rng.random((freq, freq)).astype(np.float32)
        # Periodic cubic interpolation via tiling 3x3
        gpad = np.tile(grid, (3, 3))
        coords = np.stack([(yy + 1.0) * freq, (xx + 1.0) * freq])
        acc += w * map_coordinates(gpad, coords, order=3, mode='wrap')
    mn, mx = acc.min(), acc.max()
    return (acc - mn) / max(1e-6, mx - mn)

def periodic_voronoi_edge(rng, n_pts, warp_x, warp_y):
    pts = rng.random((n_pts, 2)).astype(np.float32)
    # Periodic 3x3 replication for exact seamless edges
    offs = np.array([(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)], dtype=np.float32)
    all_pts = (pts[:, None, :] + offs[None, :, :]).reshape(-1, 2)
    tree = cKDTree(all_pts)

    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
    qx = np.mod(xx + warp_x, 1.0)
    qy = np.mod(yy + warp_y, 1.0)
    q = np.stack([qx.ravel(), qy.ravel()], axis=1)
    dists, _ = tree.query(q, k=2, workers=-1)
    edge = (dists[:, 1] - dists[:, 0]).reshape(N, N).astype(np.float32)
    return edge

def main():
    rng = np.random.default_rng(202604)

    # Strong smooth organic domain warp so cells NEVER look like a regular grid or diamond tiles
    wx1 = (tile_fbm(rng, (3, 6, 12, 24), (0.45, 0.28, 0.17, 0.10)) - 0.5) * 0.048
    wy1 = (tile_fbm(rng, (3, 6, 12, 24), (0.45, 0.28, 0.17, 0.10)) - 0.5) * 0.048

    # Primary fine organic dermatoglyphic micro-furrows (~900 cells, soft gentle skin creases)
    e1 = periodic_voronoi_edge(rng, 900, wx1, wy1)
    furrow1 = np.exp(-((e1 / 0.0046) ** 1.35))

    # Secondary micro-reticulation (~2200 cells, very delicate)
    wx2 = wx1 * 0.6 + (tile_fbm(rng, (8, 16, 32), (0.5, 0.3, 0.2)) - 0.5) * 0.018
    wy2 = wy1 * 0.6 + (tile_fbm(rng, (8, 16, 32), (0.5, 0.3, 0.2)) - 0.5) * 0.018
    e2 = periodic_voronoi_edge(rng, 2200, wx2, wy2)
    furrow2 = np.exp(-((e2 / 0.0028) ** 1.35))

    # Subtle directional Langer tension lines along X (realistic cheek/neck micro-grain)
    langer_raw = tile_fbm(rng, (4, 8, 16, 32), (0.25, 0.30, 0.25, 0.20))
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
    band = 0.5 + 0.5 * np.sin(2.0 * np.pi * (yy * 18.0 + (langer_raw - 0.5) * 1.55))
    langer = np.power(band, 3.0) * 0.16

    # Soft multi-scale follicular & sweat pores (gentle dimples, NO harsh black pepper dots!)
    pores = np.zeros((N, N), dtype=np.float32)
    pore_rim = np.zeros((N, N), dtype=np.float32)
    for count, r_min, r_max, amp in (
        (220, 3.2, 6.0, 0.58),   # soft follicular dimples
        (680, 1.5, 3.0, 0.28),   # delicate sweat pores
    ):
        px = rng.uniform(0, N, count)
        py = rng.uniform(0, N, count)
        pr = rng.uniform(r_min, r_max, count)
        for x0, y0, r in zip(px, py, pr):
            rad = int(np.ceil(r * 3.0))
            ix = np.arange(int(x0) - rad, int(x0) + rad + 1) % N
            iy = np.arange(int(y0) - rad, int(y0) + rad + 1) % N
            dx = (ix[None, :] - x0 + N / 2) % N - N / 2
            dy = (iy[:, None] - y0 + N / 2) % N - N / 2
            d2 = (dx * dx + dy * dy) / (r * r)
            dip = amp * np.exp(-d2 * 1.4)
            rim = amp * 0.14 * np.exp(-((np.sqrt(d2) - 1.35) ** 2) / 0.55)
            sub_p = pores[np.ix_(iy, ix)]
            pores[np.ix_(iy, ix)] = np.maximum(sub_p, dip)
            sub_r = pore_rim[np.ix_(iy, ix)]
            pore_rim[np.ix_(iy, ix)] = np.maximum(sub_r, rim)

    # Fine cellular micro-grain
    micro = tile_fbm(rng, (16, 32, 64, 128), (0.35, 0.30, 0.22, 0.13))
    macro = tile_fbm(rng, (2, 4, 8, 16), (0.40, 0.30, 0.20, 0.10))

    # Height field [0..1] (soft organic pillows & gentle dimples — human skin, NOT lizard scales!)
    height = (
        0.65
        - 0.15 * furrow1
        - 0.06 * furrow2
        - 0.07 * langer
        - 0.26 * pores
        + 0.05 * pore_rim
        + 0.09 * (micro - 0.5)
        + 0.08 * (macro - 0.5)
    )
    height = gaussian_filter(height, sigma=1.15, mode='wrap')
    h_min, h_max = height.min(), height.max()
    height_n = np.clip((height - h_min) / max(1e-6, h_max - h_min), 0.0, 1.0)

    # Tangent-space Normal map (gentle smooth shading, periodic central differences)
    dhdx = (np.roll(height_n, -1, axis=1) - np.roll(height_n, 1, axis=1)) * 3.4
    dhdy = (np.roll(height_n, -1, axis=0) - np.roll(height_n, 1, axis=0)) * 3.4
    nx = -dhdx
    ny = dhdy
    nz = np.ones_like(height_n)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nor = np.stack([
        (nx * inv_l * 0.5 + 0.5),
        (ny * inv_l * 0.5 + 0.5),
        (nz * inv_l * 0.5 + 0.5),
    ], axis=-1)
    Image.fromarray((np.clip(nor, 0.0, 1.0) * 255).astype(np.uint8)).save(os.path.join(ASSETS, "skin_nor_v4.png"))

    # Roughness map: natural sebum sheen variation (0.34-0.58)
    rough = 0.34 + 0.22 * (1.0 - height_n) + 0.10 * (micro - 0.5) + 0.07 * (macro - 0.5)
    rough = np.clip(rough, 0.26, 0.72)
    Image.fromarray((rough * 255).astype(np.uint8), mode='L').save(os.path.join(ASSETS, "skin_rough_v4.png"))

    # Natural warm-tan healthy skin albedo with gentle rosy vascular mottling & soft micro-AO
    vasc = tile_fbm(rng, (3, 6, 12, 24), (0.38, 0.28, 0.20, 0.14))
    mel = tile_fbm(rng, (4, 8, 16), (0.45, 0.35, 0.20))
    r = 0.76 + 0.07 * (macro - 0.5) + 0.06 * (vasc - 0.5) - 0.07 * (mel - 0.5)
    g = 0.51 + 0.05 * (macro - 0.5) - 0.03 * (vasc - 0.5) - 0.06 * (mel - 0.5)
    b = 0.39 + 0.04 * (macro - 0.5) - 0.02 * (vasc - 0.5) - 0.05 * (mel - 0.5)
    # Very gentle warm AO only (zero brown leather cracks or black pepper dots!)
    ao = 1.0 - 0.045 * furrow1 - 0.020 * furrow2 - 0.11 * pores
    col = np.stack([
        r * ao,
        g * (ao - 0.015 * furrow1 - 0.04 * pores),
        b * (ao - 0.020 * furrow1 - 0.04 * pores),
    ], axis=-1)
    # Subtle warm micro-freckle variation (soft, brown-amber, rare)
    freck = np.clip((tile_fbm(rng, (12, 24), (0.6, 0.4)) - 0.78) * 3.5, 0.0, 1.0)[..., None]
    col -= freck * np.array([0.035, 0.042, 0.038], dtype=np.float32)
    Image.fromarray((np.clip(col, 0.0, 1.0) * 255).astype(np.uint8)).save(os.path.join(ASSETS, "skin_col_v4.png"))
    print("GENERATED skin_col_v4.png, skin_rough_v4.png, skin_nor_v4.png (1024x1024 seamless organic!)")

if __name__ == "__main__":
    main()
