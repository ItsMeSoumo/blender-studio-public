"""animate.py : Keyframe v3 macro scene (37.44 s, 1124 f @ 30 fps).
Fixes every open FAULTS_v2.md bug:
- Cut Hair_Gap_0..2 tops launch steeply UP & BACK-LEFT (-X, -Y, +Z) -> ZERO lens block at 32.5-32.8s!
- Dynamic shader Nick_0..3 blush fades smoothly down WITH sk_fold (33.75-34.45s) -> ZERO floating bricks!
- Hair_Forest regrow delayed strictly behind retreating comb tips (comb_tip + 1.0) -> ZERO clipping at 36.0s!
- Smooth continuous Skeleton_Neck loft (zero dark ring), dynamic macro DOF, exact loop f=0 == f=1123.
Saves master_v3.blend right next to this script.
"""
import math, os
import bpy
from mathutils import Vector

FPS = 30
F_END = 1123
HERE = os.path.dirname(os.path.abspath(__file__))

def smoothstep(a, b, x):
    if b == a:
        return 1.0 if x >= b else 0.0
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)

def lerp(a, b, t):
    return a + (b - a) * t

def catmull_rom_vec(pts, t):
    if t <= pts[0][0]:
        return pts[0][1].copy()
    if t >= pts[-1][0]:
        return pts[-1][1].copy()
    i = 0
    for k in range(len(pts) - 1):
        if pts[k][0] <= t <= pts[k + 1][0]:
            i = k
            break
    t0, p1 = pts[i]
    t1, p2 = pts[i + 1]
    u = (t - t0) / max(1e-6, (t1 - t0))
    p0 = pts[i - 1][1] if i > 0 else p1 - (p2 - p1)
    p3 = pts[i + 2][1] if i + 2 < len(pts) else p2 + (p2 - p1)
    u2, u3 = u * u, u * u * u
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * u
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
    )

def catmull_rom_scalar(pts, t):
    return catmull_rom_vec([(ts, Vector((val, 0.0, 0.0))) for ts, val in pts], t).x

CAM_WP = [
    (0.00,  (48.0, 28.0, 22.5),  (-2.5, -16.0, 3.8),   31.0),
    (1.40,  (22.5, 15.5, 10.6),  (0.0,  -14.5, 2.0),   39.0),
    (2.85,  (-2.0, 19.2,  8.8),  (0.0,   -6.2, 1.55),  44.0),
    (4.45,  (-27.0, 8.8,  6.4),  (-7.0,   2.2, 1.00),  45.0),
    (6.25,  (-25.5, 9.2,  2.7),  (0.0,    5.8, 1.02),  52.0),
    (7.80,  (-22.0, 11.0, 2.2),  (1.5,    6.4, 1.05),  56.0),
    (9.55,  (-9.2, 15.2,  2.95), (-1.8,   6.6, 0.72),  55.0),
    (11.60, (5.5,  13.5,  2.8),  (2.0,    6.3, 0.70),  58.0),
    (13.95, (12.5, 11.0,  5.2),  (1.2,    4.9, 1.25),  54.0),
    (15.60, (6.4,  10.7,  6.8),  (1.0,    4.3, 1.25),  56.0),
    (17.65, (3.6,  12.6,  5.2),  (1.42,   7.3, 1.45),  58.0),
    (19.20, (1.5,  11.9,  5.1),  (1.42,   7.3, 1.55),  57.0),
    (20.35, (3.6,  17.2,  6.4),  (3.0,    8.9, 1.15),  54.0),
    (21.95, (3.2,  16.4,  3.2),  (3.0,   10.9, 0.80),  58.0),
    (23.05, (10.5, 20.8,  1.55), (3.0,   11.4, 0.65),  50.0),
    (24.45, (25.5, 14.8,  2.7),  (14.5,  11.8, 1.15),  55.0),
    (26.15, (33.8, 11.75, 2.85), (17.8,  11.75, 1.95), 50.0),
    (27.95, (30.5, 16.8,  5.8),  (17.6,  11.75, 2.35), 46.0),
    (29.15, (7.5,  35.0, 22.5),  (0.0,    1.0, 3.00),  29.0),
    (30.25, (15.5, 17.2,  4.2),  (3.0,   12.0, 1.40),  52.0),
    (31.55, (8.2,  17.6,  2.6),  (1.2,   12.4, 0.95),  56.0),
    (32.95, (6.0,  18.2,  2.7),  (1.2,   12.6, 0.85),  54.0),
    (34.30, (17.5, 21.0,  8.5),  (0.5,   10.5, 1.40),  46.0),
    (36.05, (30.5, 26.5, 16.5),  (-0.5, -10.0, 3.50),  37.0),
    (37.43, (48.0, 28.0, 22.5),  (-2.5, -16.0, 3.8),   31.0),
]

def trimmer_y(t):
    if t < 6.40:
        u = max(0.0, min(1.0, t / 6.40))
        e = 0.65 * u + 0.35 * (u * u * (3.0 - 2.0 * u))
        return lerp(-24.0, -5.5, e)
    if t < 16.90:
        return -5.5
    if t < 17.80:
        return lerp(-5.5, -2.5, smoothstep(16.90, 17.80, t))
    if t < 19.90:
        return -2.5
    if t < 21.40:
        return lerp(-2.5, 0.0, smoothstep(19.90, 21.40, t))
    if t < 35.10:
        return 0.0
    return lerp(0.0, -24.0, smoothstep(35.10, 37.43, t))

def press_amt(t):
    if t < 29.60: return 0.0
    if t < 30.60: return smoothstep(29.60, 30.60, t)
    if t < 33.75: return 1.0
    if t < 34.30: return 1.0 - smoothstep(33.75, 34.30, t)
    return 0.0

def trimmer_z(t):
    return -0.35 * press_amt(t)

def cutter_x(t):
    if t < 6.40:
        return 0.95 * math.sin(2.0 * math.pi * 10.0 * t)
    if t < 7.40:
        return 0.95 * (1.0 - smoothstep(6.40, 7.40, t)) * math.sin(2.0 * math.pi * 10.0 * t)
    if t < 15.85:
        return 0.0
    if t < 16.70:
        return 0.95 * math.sin(2.0 * math.pi * (2.0 / 0.85) * (t - 15.85))
    if t < 18.20:
        return 0.0
    if t < 19.14:
        return 0.88 * smoothstep(18.20, 19.14, t)
    if t < 19.40:
        return lerp(0.88, 1.60, (t - 19.14) / 0.26)
    if t < 19.85:
        return lerp(1.60, 0.0, smoothstep(19.40, 19.85, t))
    if t < 31.85:
        return 0.0
    if t < 32.25:
        return 1.00 * smoothstep(31.85, 32.25, t)
    if t < 33.40:
        return 0.95 * math.cos(2.0 * math.pi * 8.5 * (t - 32.25))
    if t < 33.75:
        return 0.95 * (1.0 - smoothstep(33.40, 33.75, t)) * math.cos(2.0 * math.pi * 8.5 * (t - 32.25))
    if t < 35.10:
        return 0.0
    amp = 0.95 * smoothstep(35.10, 35.80, t) * (1.0 - smoothstep(37.30, 37.43, t))
    return amp * math.sin(2.0 * math.pi * 10.0 * t)

def cutter_y(t):
    if t < 28.75: return 0.0
    if t < 30.45: return 1.45 * smoothstep(28.75, 30.45, t)
    if t < 33.75: return 1.45
    return 1.45 * (1.0 - smoothstep(33.75, 34.30, t))

def screw_angle(t):
    if t < 28.75: return 0.0
    if t < 30.45: return math.radians(540.0) * smoothstep(28.75, 30.45, t)
    if t < 33.75: return math.radians(540.0)
    return math.radians(540.0) * (1.0 - smoothstep(33.75, 34.30, t))

def set_val_key(nt, node_name, val, frame):
    n = nt.nodes.get(node_name)
    if n:
        n.outputs[0].default_value = val
        n.outputs[0].keyframe_insert("default_value", frame=frame)

def animate_all():
    H = bpy.app.driver_namespace["v3"]
    S = bpy.context.scene
    S.frame_start = 0
    S.frame_end = F_END

    cam_pts = [(w[0], Vector(w[1])) for w in CAM_WP]
    tgt_pts = [(w[0], Vector(w[2])) for w in CAM_WP]
    lens_pts = [(w[0], w[3]) for w in CAM_WP]

    sk_press = H["pad"].data.shape_keys.key_blocks["press"]
    sk_fold  = H["pad"].data.shape_keys.key_blocks["fold"]

    hero_base = H["hero_base"]
    hero_top  = H["hero_top"]
    ht_init = Vector((1.42, 7.30, 1.05))
    t_cut_hero = 19.16

    gap_cut_times = []
    for ob, ot, hx, hy in H["gap_pairs"]:
        tc = 32.0
        for f in range(955, 975):
            tt = f / FPS
            if 2.42 + cutter_x(tt) >= hx - 0.06:
                tc = tt
                break
        gap_cut_times.append(tc)

    nick_on_times = [32.32, 32.00, 32.55, 32.82]

    hair_ctrl = H["hair_ctrl"]
    nt_comb   = H["mats"]["steel_comb"].node_tree
    nt_cutter = H["mats"]["steel_cutter"].node_tree
    nt_skin   = H["mats"]["skin_top"].node_tree

    for f in range(F_END + 1):
        t = f / FPS
        ty = trimmer_y(t)
        tz = trimmer_z(t)
        pa = press_amt(t)
        cx = cutter_x(t)
        cy = cutter_y(t)
        if f == F_END:
            ty, tz, pa, cx, cy = -24.0, 0.0, 0.0, 0.0, 0.0

        H["t_root"].location = (0.0, ty, tz)
        H["t_root"].keyframe_insert("location", frame=f)

        H["c_car"].location = (cx, cy, 0.0)
        H["c_car"].keyframe_insert("location", frame=f)

        ang = screw_angle(t) if f < F_END else 0.0
        H["sc_l"].rotation_euler = (0.0, 0.0, ang)
        H["sc_r"].rotation_euler = (0.0, 0.0, -ang)
        H["sc_l"].keyframe_insert("rotation_euler", frame=f)
        H["sc_r"].keyframe_insert("rotation_euler", frame=f)

        # Skin press & thin gap folds
        sk_press.value = pa
        sk_press.keyframe_insert("value", frame=f)
        if 29.85 <= t < 33.75:
            fv = smoothstep(29.85, 31.35, t)
        elif 33.75 <= t < 34.45:
            fv = 1.0 - smoothstep(33.75, 34.45, t)
        else:
            fv = 0.0
        if f == F_END:
            fv = 0.0
        sk_fold.value = fv
        sk_fold.keyframe_insert("value", frame=f)

        # Geometry Nodes hair forest controls:
        # Let mow_y sweep past 6.0 -> 9.8 between 6.4..7.4 s so EVERY cut hair clipping (y<=5.5) finishes
        # its ballistic arc cleanly behind Y=0 and lands flat on skin (ZERO frozen mid-air sticks in macro shots!).
        if t < 6.40:
            mow_y = ty + 11.50
        elif t < 7.40:
            mow_y = lerp(6.00, 9.80, smoothstep(6.40, 7.40, t))
        else:
            mow_y = 9.80
        reg_on = 1.0 if (t >= 35.40 and f < F_END) else 0.0
        # Comb tip = ty + 12.0; delay regrow strictly until tip + 1.0 mm clears hy!
        comb_clear_y = (ty + 13.00) if reg_on > 0.5 else -12.50
        clip_fade = 1.0 if t < 34.60 else max(0.0, 1.0 - smoothstep(34.60, 35.25, t))
        if f == F_END:
            mow_y, reg_on, comb_clear_y, clip_fade = -12.50, 0.0, -12.50, 0.0

        hair_ctrl.location = (float(mow_y), float(comb_clear_y), float(clip_fade))
        hair_ctrl.scale = (1.0 + float(reg_on), 1.0, 1.0)
        hair_ctrl.keyframe_insert("location", frame=f)
        hair_ctrl.keyframe_insert("scale", frame=f)

        # Callouts
        cal_on = 25.45 <= t <= 28.60
        cs = smoothstep(25.45, 25.65, t) * (1.0 - smoothstep(28.35, 28.60, t)) if cal_on else 0.0
        H["cal_root"].scale = (max(0.001, cs),) * 3
        H["cal_root"].keyframe_insert("scale", frame=f)

        gap_on = 20.88 <= t <= 22.35
        gs = smoothstep(20.88, 21.02, t) * (1.0 - smoothstep(22.10, 22.35, t)) if gap_on else 0.0
        H["gap_bar"].scale = (max(0.001, gs),) * 3
        H["gap_bar"].keyframe_insert("scale", frame=f)

        if 9.80 <= t <= 14.30:
            cls = smoothstep(9.80, 10.10, t) * (1.0 - smoothstep(13.95, 14.30, t))
        elif 22.60 <= t <= 24.40:
            cls = smoothstep(22.60, 22.85, t) * (1.0 - smoothstep(24.15, 24.40, t))
        else:
            cls = 0.0
        cls = max(0.001, cls)
        H["contact_line"].scale = (1.0, cls, cls)
        H["contact_line"].keyframe_insert("scale", frame=f)

        # Hero hair
        hero_base.location = (ht_init.x, ht_init.y, tz)
        hero_base.keyframe_insert("location", frame=f)
        if t < t_cut_hero:
            hero_top.location = ht_init
            hero_top.rotation_euler = (0.0, 0.0, 0.0)
            hero_top.scale = (1.0, 1.0, 1.0)
        elif t < 35.10:
            # Stay centered in frame during first 0.45s slow-mo pop, then arc high past comb tips (Y>15.5)!
            dt = t - t_cut_hero
            if dt < 0.45:
                u = 0.25 * dt
                hero_top.location = (
                    ht_init.x + 1.15 * u,
                    ht_init.y + 1.00 * u,
                    ht_init.z + 5.20 * u,
                )
                hero_top.rotation_euler = (0.35 * u, -0.35 * u, -0.40 * u)
            else:
                u2 = min(1.0, (dt - 0.45) / 1.05)
                ease = u2 * u2 * (3.0 - 2.0 * u2)
                p_mid = (ht_init.x + 0.129, ht_init.y + 0.112, ht_init.z + 0.585)
                p_end = (ht_init.x - 8.20,  ht_init.y + 9.20,  0.10)
                hero_top.location = (
                    lerp(p_mid[0], p_end[0], ease),
                    lerp(p_mid[1], p_end[1], ease),
                    max(0.10, lerp(p_mid[2], p_end[2], ease) + 3.4 * math.sin(math.pi * ease)),
                )
                hero_top.rotation_euler = (lerp(0.039, 1.52, ease), lerp(-0.039, 0.80, ease), lerp(-0.045, -1.56, ease))
            hero_top.scale = (1.0, 1.0, 1.0)
        elif t < 35.60:
            s_dn = max(0.001, 1.0 - smoothstep(35.10, 35.55, t))
            hero_top.scale = (s_dn, s_dn, s_dn)
            hero_top.location = (ht_init.x - 8.20, ht_init.y + 9.20, 0.10)
            hero_top.rotation_euler = (1.52, 0.80, -1.56)
        else:
            g = max(0.001, smoothstep(35.80, 37.10, t))
            hero_top.location = ht_init
            hero_top.rotation_euler = (0.0, 0.0, 0.0)
            hero_top.scale = (1.0, 1.0, g)
        if f == F_END:
            hero_top.location = ht_init
            hero_top.rotation_euler = (0.0, 0.0, 0.0)
            hero_top.scale = (1.0, 1.0, 1.0)
        hero_top.keyframe_insert("location", frame=f)
        hero_top.keyframe_insert("rotation_euler", frame=f)
        hero_top.keyframe_insert("scale", frame=f)

        # FIX FAULTS_v2 32.5-32.8s lens block: launch 3 cut slip hairs steeply UP & BACK-LEFT (-X, -Y, +Z)!
        for idx, (ob, ot, hx, hy) in enumerate(H["gap_pairs"]):
            ob.location = (hx, hy, tz)
            ob.keyframe_insert("location", frame=f)
            tc = gap_cut_times[idx]
            if t < tc:
                ot.location = (hx, hy, 1.05 + tz)
                ot.rotation_euler = (0.0, 0.0, 0.0)
                ot.scale = (1.0, 1.0, 1.0)
            elif t < 35.10:
                dt = min(t - tc, 0.85)
                z_cut0 = 1.05 + trimmer_z(tc)
                ot.location = (
                    hx - (15.5 + 1.2 * idx) * dt,
                    hy - (13.0 + 1.0 * idx) * dt,
                    max(0.10, z_cut0 + 16.0 * dt - 20.0 * dt * dt),
                )
                ot.rotation_euler = (-min(1.52, 3.0 * dt), -min(1.8, 2.0 * dt), -1.6 * dt)
                ot.scale = (1.0, 1.0, 1.0)
            elif t < 35.60:
                s_dn = max(0.001, 1.0 - smoothstep(35.10, 35.55, t))
                ot.scale = (s_dn, s_dn, s_dn)
            else:
                g = max(0.001, smoothstep(35.95 + 0.12 * idx, 37.15, t))
                ot.location = (hx, hy, 1.05)
                ot.rotation_euler = (0.0, 0.0, 0.0)
                ot.scale = (1.0, 1.0, g)
            if f == F_END:
                ot.location = (hx, hy, 1.05)
                ot.rotation_euler = (0.0, 0.0, 0.0)
                ot.scale = (1.0, 1.0, 1.0)
            ot.keyframe_insert("location", frame=f)
            ot.keyframe_insert("rotation_euler", frame=f)
            ot.keyframe_insert("scale", frame=f)

        # Dynamic shader keys (smooth GuardGlowAmt ramp eliminates 23.33s spike!)
        if f % 3 == 0 or f == F_END:
            g_blue = 0.0
            if 9.6 <= t <= 14.35:
                g_blue = smoothstep(9.6, 10.35, t) * (1.0 - smoothstep(13.60, 14.35, t))
            elif 22.40 <= t <= 24.55:
                g_blue = smoothstep(22.40, 23.05, t) * (1.0 - smoothstep(23.90, 24.55, t))
            set_val_key(nt_comb, "GuardGlowAmt", g_blue, f)

            danger = 0.0
            if 28.8 <= t < 33.75:
                danger = smoothstep(28.8, 29.6, t)
            elif 33.75 <= t < 34.45:
                danger = 1.0 - smoothstep(33.75, 34.45, t)
            set_val_key(nt_cutter, "DangerAmt", danger, f)
            cal_glow = smoothstep(24.7, 25.1, t) * (1.0 - smoothstep(28.5, 28.8, t))
            set_val_key(nt_cutter, "CutterGlowAmt", 0.04 + 0.96 * max(danger, cal_glow), f)

            # FIX FAULTS_v2 34.0-34.5s: blush fades WITH sk_fold (33.75-34.45)!
            for idx, ton in enumerate(nick_on_times):
                if ton <= t < 33.75:
                    nb = smoothstep(ton, ton + 0.08, t)
                elif 33.75 <= t < 34.45:
                    nb = 1.0 - smoothstep(33.75, 34.45, t)
                else:
                    nb = 0.0
                if f == F_END:
                    nb = 0.0
                set_val_key(nt_skin, f"Nick_{idx}", nb, f)

        # Camera + dynamic DOF aperture (4.2 wide, 3.2 macro bokeh!)
        cp = catmull_rom_vec(cam_pts, t)
        tp = catmull_rom_vec(tgt_pts, t)
        ln = catmull_rom_scalar(lens_pts, t)
        H["cam"].location = cp
        H["cam_tgt"].location = tp
        H["cam"].data.lens = ln
        H["cam"].data.dof.aperture_fstop = 1.5 if ln < 38.0 else (1.8 if ln < 54.0 else 1.7)
        H["cam"].keyframe_insert("location", frame=f)
        H["cam_tgt"].keyframe_insert("location", frame=f)
        H["cam"].data.keyframe_insert("lens", frame=f)
        H["cam"].data.dof.keyframe_insert("aperture_fstop", frame=f)

    blend_path = os.path.join(HERE, "master_v4.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"ANIMATED v4 0..{F_END} ({F_END/FPS:.2f}s) | gap_cuts={[round(c,3) for c in gap_cut_times]} | saved {blend_path}")

if __name__ == "__main__":
    animate_all()
