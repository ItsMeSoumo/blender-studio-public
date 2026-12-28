"""The acting: every channel has target steps in time; a damped spring follows them (soft start, small overshoot, settle).
P(f) = pose of frame f, face(f) = battery values, cam(f) = camera. 30 fps, N frames."""
import math
import numpy as np
import pose as PO
FPS, N = 30, 141
H = PO.HAND
# ---------------------------------------------------------------- channel: start value, [(time, value, ramp)], frequency, damping
K = PO.KNEEL
tap = lambda c, d=15: tuple(tuple(v - (d if i == 0 and j == 0 else 0) for j, v in enumerate(f)) for i, f in enumerate(c))
CH = dict(
    hips=((0, .085, .468), [(1.02, (.0, .078, .482), .25), (1.62, (.002, .098, .452), .3), (2.2, K['hips'], .4)], 1.5, .9),
    hips_r=((10, 0, 0), [(1.0, (6, 0, 2), .3), (1.62, (13, 0, 1), .35), (2.3, K['hips_r'], .4)], 1.4, .85),
    spine=((17, 0, 2), [(.88, (9, 0, 4), .25), (1.60, (18, 0, 4), .3), (2.2, K['spine'], .4)], 1.7, .75),
    chest=((18, 2, 3), [(.82, (8, 0, 6), .25), (1.22, (4, 0, 6), .2), (1.56, (21, 0, 5), .3), (2.15, K['chest'], .4), (2.68, (13, 3, 5), .3), (3.28, (8, -6, 1), .3), (3.94, K['chest'], .3)], 1.9, .70),
    head=((46, 9, 14), [(.62, (51, 9, 14), .10), (.74, (30, -8, 14), .16), (1.28, (25, -8, 14), .2), (1.62, (41, -2, 8), .25), (2.12, (27, 3, 6), .3), (2.66, (25, 25, 3), .22), (3.24, (17, 7, -14), .28), (3.90, K['head'], .3)], 2.3, .66),
    shrug_L=((0, 6), [(1.20, (11, 2), .2), (1.55, (-12, 12), .22), (2.5, K['shrug_L'], .4)], 2.0, .7), shrug_R=((0, 6), [(1.22, (11, 2), .2), (1.57, (-12, 12), .22), (2.0, K['shrug_R'], .4)], 2.0, .7),
    h_L=((.150, -.500, .860), [(.28, (.155, -.508, .878), .2), (1.02, (.165, -.470, .800), .3), (1.60, K['h_L'], .38)], 1.7, .8), f_L=((-.80, -.55, .22), [(.30, (-.62, -.72, .34), .22), (.62, (-.80, -.55, .22), .25), (1.62, K['f_L'], .35)], 1.8, .8), p_L=((-.45, .45, .85), [(1.62, K['p_L'], .35)], 1.8, .8), e_L=((1., .45, -.7), [(1.6, K['e_L'], .4)], 1.6, 1.),
    c_L=(H['hold'], [(.30, tuple(tuple(v + 6 for v in f) for f in H['hold']), .15), (.75, H['hold'], .3), (1.6, tuple(tuple(v - 6 for v in f) for f in H['hold']), .3), (2.6, K['c_L'], .3)], 2.5, .8),
    t_R=(0., [(1.80, 1., .42)], 2.1, 1.), c_R=(((14, 16, 8), (16, 18, 8), (18, 20, 10), (20, 22, 10), (2, 8, 6)), [(1.82, H['open'], .15), (2.12, K['c_R'], .25), (2.92, tap(K['c_R']), .07), (3.06, K['c_R'], .07), (3.34, tap(K['c_R']), .07), (3.48, K['c_R'], .07)], 3.2, .8))
FIX = dict(hs_R='w', h_R=(-.140, -.270, .592), f_R=(.12, -1, -.42), p_R=(0, .40, -1), e_R=(-1, .5, .2), hs2_R='h', h2_R=K['h_R'], f2_R=K['f_R'], p2_R=K['p_R'], e2_R=K['e_R'], arc_R=(-.05, -.10, .03))


def flat(v):
    return np.array(v, float).ravel()


def shape(v, like):
    if isinstance(like, tuple):
        out, i = [], 0
        def take(l):
            nonlocal i
            if isinstance(l, tuple):
                return tuple(take(q) for q in l)
            i += 1; return float(v[i - 1])
        return take(like)
    return float(v[0])


def play():
    """all channels for all frames"""
    sub = 16; dt = 1 / FPS / sub; R = {}
    for k, (v0, ev, fr, z) in CH.items():
        x = flat(v0); v = np.zeros_like(x); w = 2 * math.pi * fr; out = []; keys = [(None, x.copy(), 0)] + [(t, flat(a), r) for t, a, r in ev]
        for i in range((N + 1) * sub):
            t = i * dt
            if i % sub == 0:
                out.append(x.copy())
            tg = keys[0][1].copy()
            for (t1, a, r), prev in zip(keys[1:], keys):
                u = min(1, max(0, (t - t1) / r)); u = u * u * (3 - 2 * u); tg = tg + (a - prev[1]) * u
            v += (w * w * (tg - x) - 2 * z * w * v) * dt; x = x + v * dt
        R[k] = [shape(a, v0) for a in out]
    return R


T = play()


def P(f):
    """f = 1..N"""
    i = max(0, min(N, f - 1)); t = i / FPS; d = dict(K); d.update(FIX); d.update({k: v[i] for k, v in T.items()}); d['t_R'] = min(1., max(0., d['t_R']))
    n = lambda a, s, p: a * math.sin(2 * math.pi * s * t + p); a, b, c = d['head']; d['head'] = (a + n(.45, .41, .3), b + n(.5, .29, 1.), c + n(.6, .23, 2.)); a, b, c = d['chest']; d['chest'] = (a + n(.5, .33, 0), b + n(.3, .27, 1), c)
    return d


def face(f):
    t = (f - 1) / FPS; on, off = 2.52, 3.86; s = lambda x: min(1, max(0, x)); dots = s((t - on) / .10) * s((off - t) / .10); u = (t - on - .05) / .30
    ph = t if t < on else t - off + .35; b = .5 + .5 * math.cos(2 * math.pi * ph / 1.15); blink = s(b * 1.7 - .25)
    return dict(level=.01, dots=dots, dotp=(u % 4) if 0 <= u else 0., blink=blink)


def cam(f):
    """one flowing move: from the side of the bomb, lower and further away, to the end picture (= the still)"""
    u = (f - 1) / (N - 1); e = u - .045 * math.sin(2 * math.pi * u); m = lambda a, b: tuple(p + (q - p) * e for p, q in zip(a, b))
    return m((1.80, -2.95, .84), (1.06, -2.95, .98)), m((.27, -.24, .69), (.262, -.24, .705)), 57 + 3 * e
