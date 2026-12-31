import numpy as np, math, os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import layout as Lay
F = np.float32
_T = np.random.RandomState(7).rand(257, 257)
_T[256] = _T[0]
_T[:, 256] = _T[:, 0]

def vn(x, y, s, seed=0):
    x = np.asarray(x, float) / s + seed * 17.31
    y = np.asarray(y, float) / s + seed * 9.77
    i = np.floor(x).astype(int)
    j = np.floor(y).astype(int)
    u = x - i
    v = y - j
    u = u * u * u * (u * (6 * u - 15) + 10)
    v = v * v * v * (v * (6 * v - 15) + 10)
    i &= 255
    j &= 255
    return (_T[i, j] * (1 - u) + _T[i + 1, j] * u) * (1 - v) + (_T[i, j + 1] * (1 - u) + _T[i + 1, j + 1] * u) * v

def fbm(x, y, s, o=4, seed=0, ridge=False):
    r = 0
    a = 0.5
    n = 0
    for k in range(o):
        v = vn(x, y, s, seed + k * 3)
        v = (1 - abs(2 * v - 1)) ** 1.4 if ridge else v
        r = r + a * v
        n += a
        a *= 0.5
        s *= 0.5
    return r / n

def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)
SY = Lay.SHORE_Y
C_ = [(95, SY), (60, SY), (0, SY), (-60, SY), (-95, SY), (-150, -24), (-215, -52), (-270, -96), (-312, -150), (-345, -205), (-392, -238), (-442, -222), (-478, -150), (-500, -20), (-480, 150), (-410, 310), (-270, 440), (-60, 500), (150, 500), (330, 440), (450, 320), (505, 180), (500, 60), (462, -30), (410, -78), (355, -84), (300, -58), (240, -30), (165, -17)]

def chaikin(P, n=3):
    P = np.array(P, float)
    for _ in range(n):
        Q = np.roll(P, -1, 0)
        P = np.stack([0.75 * P + 0.25 * Q, 0.25 * P + 0.75 * Q], 1).reshape(-1, 2)
    return P
COAST = chaikin(C_)
FAR = chaikin([(-760, -60), (-830, -170), (-930, -210), (-1080, -190), (-1250, -60), (-1300, 150), (-1200, 400), (-950, 480), (-800, 330), (-740, 120)])

def sd(x, y, P=COAST):
    x = np.asarray(x, float)
    sh = x.shape
    x = x.ravel()
    y = np.asarray(y, float).ravel()
    A = P
    B = np.roll(P, -1, 0)
    D = B - A
    L2 = (D ** 2).sum(1)
    out = np.empty(len(x))
    for k in range(0, len(x), 20000):
        px = x[k:k + 20000, None]
        py = y[k:k + 20000, None]
        t = np.clip(((px - A[:, 0]) * D[:, 0] + (py - A[:, 1]) * D[:, 1]) / L2, 0, 1)
        m = np.sqrt(((px - A[:, 0] - t * D[:, 0]) ** 2 + (py - A[:, 1] - t * D[:, 1]) ** 2).min(1))
        c = ((A[:, 1] > py) != (B[:, 1] > py)) & (px < D[:, 0] * (py - A[:, 1]) / np.where(D[:, 1] == 0, 1e-09, D[:, 1]) + A[:, 0])
        out[k:k + 20000] = np.where(c.sum(1) % 2, m, -m)
    return out.reshape(sh)
HILLS = [(-150, 285, 175, 115, 125), (-320, 190, 105, 90, 85), (70, 320, 125, 110, 95), (-395, -95, 64, 55, 75), (-400, 110, 92, 85, 110), (330, 250, 98, 110, 95), (415, 60, 48, 55, 60), (30, 190, 46, 70, 45)]

def height(x, y, d, small=True):
    p = np.maximum(d, 0)
    z = 1.55 * (1 - np.exp(-p / 9.0)) + np.maximum(np.where(d < 0, 0.1 * d, 0), -9.0)
    if small:
        z = z + 0.02 * np.sin(x * 0.35) * np.cos(y * 0.3) * ss(1.6, 3.4, d)
    r = np.clip(d - 31, 0, 150)
    k = ss(31, 75, d)
    z = z + 0.055 * r * k + 0.8 * ss(30, 40, d) * vn(x, y, 14, 3) + 3.0 * k * (vn(x, y, 38, 5) - 0.3)
    h = 0
    for a, b, H, sx, sy in HILLS:
        h = np.maximum(h, H * np.exp(-((x - a) / sx) ** 2 * 0.5 - ((y - b) / sy) ** 2 * 0.5)) + 0.12 * np.minimum(h, H * np.exp(-((x - a) / sx) ** 2 * 0.5 - ((y - b) / sy) ** 2 * 0.5))
    rid = fbm(x, y, 130, 3, 11, True)
    h = h * (0.62 + 0.62 * rid)
    t = (h - 70) / 75
    c = 70 + 75 * ss(0.24, 0.72, t)
    m = ss(0.42, 0.62, vn(x, y, 120, 21)) * (t > 0) * (t < 1)
    h = h * (1 - m) + c * m
    return z + h * ss(38, 170, d)

def foot(x, y, z):
    P = [(-13, -8.6), (-8, -7.4), (-4.2, -5.6), Lay.MAN_BEACH, (-1.1, -2.4), (-0.55, -0.75)]
    pts = []
    for a, b in zip(P[:-1], P[1:]):
        n = max(1, int(round(math.dist(a, b) / 0.62)))
        for i in range(n):
            pts.append((a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n, math.atan2(b[1] - a[1], b[0] - a[0])))
    pts += [(Lay.MAN_BEACH[0] + 0.35, Lay.MAN_BEACH[1] - 0.25, 1.2), (Lay.MAN_BEACH[0] - 0.3, Lay.MAN_BEACH[1] + 0.3, 0.4), (-0.4, -1.2, 1.3), (0.3, -1.0, 1.8)]
    for i, (px, py, a) in enumerate(pts):
        s = 1 if i % 2 else -1
        px -= math.sin(a) * 0.11 * s
        py += math.cos(a) * 0.11 * s
        q = (abs(x - px) < 0.4) & (abs(y - py) < 0.4)
        u = (x[q] - px) * math.cos(a) + (y[q] - py) * math.sin(a)
        v = -(x[q] - px) * math.sin(a) + (y[q] - py) * math.cos(a)
        w = 0.047 + 0.01 * np.tanh(u / 0.06)
        e = np.sqrt((u / 0.145) ** 2 + (v / w) ** 2)
        z[q] += -0.042 * (1 - ss(0.62, 1.05, e)) + 0.017 * np.exp(-((e - 1.28) / 0.24) ** 2)
    return z

def sandrel(x, y, d):
    k = ss(3.4, 6, d) * (1 - ss(30, 60, abs(x))) * (1 - ss(24, 34, d))
    w = x * 0.35 + y + 0.55 * vn(x, y, 1.7, 31) + 0.2 * vn(x, y, 0.6, 33)
    return k * (0.034 * (vn(x, y, 0.42, 41) - 0.5) + 0.07 * (vn(x, y, 1.3, 43) - 0.5) + 0.0045 * np.sin(w * 2 * np.pi / 0.13) * ss(0.35, 0.65, vn(x, y, 2.3, 47))) + (1 - k) * 0.012 * (vn(x, y, 2.6, 49) - 0.5) * ss(-1, 2, d)

def axis(lo, hi, a, b, st, ratio, mx):
    c = list(np.arange(a, b + st / 2, st))
    for sgn in (1, -1):
        s = st
        p = c[-1] if sgn > 0 else c[0]
        e = []
        while p < hi if sgn > 0 else p > lo:
            s = min(s * ratio, mx(abs(p)) if callable(mx) else mx)
            p += sgn * s
            e.append(p)
        c = c + e if sgn > 0 else e[::-1] + c
    return np.array(c)

def grid(X, Y):
    x, y = np.meshgrid(X, Y)
    n, m = (len(Y), len(X))
    i = np.arange(n * m).reshape(n, m)
    return (x.ravel(), y.ravel(), np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4))

def ground(x, y, relief=True):
    x = np.atleast_1d(np.asarray(x, float))
    y = np.atleast_1d(np.asarray(y, float))
    d = sd(x, y)
    z = height(x, y, d)
    if relief:
        z = foot(x, y, z + sandrel(x, y, d))
    k = np.hypot(x - Lay.P0[0], y - Lay.P0[1])
    return z + 0.1 * np.exp(-(k / 0.55) ** 2)
T_UP, UP = (38.35, 0.38)
T_W, E_LO, E_HI = (5.0, -0.8, 2.35)

def wave_phase(t):
    return (t - T_UP) / T_W % 1.0

def edge_d(p):
    up = 1 - (1 - np.clip(p / UP, 0, 1)) ** 2
    return E_LO + (E_HI - E_LO) * up * (1 - ss(UP + 0.02, UP + 0.36, p))

def bore_d(p):
    return -12 + 11.5 * np.clip((p - 0.5) / 0.5, 0, 1)

def en(x):
    return 0.55 * (vn(x, x * 0, 2.3, 51) - 0.5) + 0.28 * (vn(x, x * 0, 0.7, 52) - 0.5) + 0.5 * (vn(x, x * 0, 11, 53) - 0.5)

def wave_edge(t, x=Lay.MORNING[0]):
    p = wave_phase(t)
    a = float(edge_d(p))
    return SY + a + float(en(np.array([x]))[0]) * (a - E_LO) / (E_HI - E_LO)

def bag_path(t, x=Lay.MORNING[0]):
    y1 = Lay.MORNING[1]
    u = min(1.0, max(0.0, (t - 38.4) / 1.5))
    d0 = -1.35 + 0.1 * min(max(t - 38.0, 0.0), 0.4)
    y = SY + d0 + (y1 - SY - d0) * (1 - (1 - u ** 1.25) ** 2.2)
    s = float(ss(SY - 1.3, y1 - 0.12, y))
    xx = x - 0.45 * (1 - s)
    d = y - SY
    z = max(float(height(np.array([xx]), np.array([y]), np.array([d]))[0]), 0.0)
    live = 1 - s
    return (xx, y, z + 0.035 * live * (1 + math.sin(t * 7)), 0.9 * live + 0.12 * math.sin(t * 3) * live, 0.35 * live * math.sin(t * 6.3))

def nrm(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-09)

def tube(P, R, n, cap=False):
    P = np.array(P, float)
    T = nrm(np.gradient(P, axis=0))
    a = np.array([0, 0, 1.0]) if abs(T[0, 2]) < 0.9 else np.array([1.0, 0, 0])
    U = nrm(np.cross(T, a))
    V = np.cross(T, U)
    q = np.arange(n) * 2 * np.pi / n
    R = np.asarray(R, float)
    R = R.reshape(-1, 1, 1) if R.ndim == 1 else R[..., None]
    X = P[:, None] + R * (np.cos(q)[None, :, None] * U[:, None] + np.sin(q)[None, :, None] * V[:, None])
    m = len(P)
    i = np.arange(m * n).reshape(m, n)
    j = np.roll(i, -1, 1)
    return (X.reshape(-1, 3), np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4))

def frond(rng, L=4.8, e0=50, droop=80, az=0, N=100, ns=5, lf=0.95, old=0, rib=14, wind=0, nr=6, bare=0.24, axisP=None, hang=1.0, w=0.024, base=0.045):
    m = 40
    s = np.linspace(0, 1, m)
    e = np.radians(e0 - droop * s ** 1.35)
    a = az + np.radians(wind) * s ** 2
    if axisP is None:
        dr = np.stack([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)], 1)
        P = np.concatenate([np.zeros((1, 3)), np.cumsum((dr[1:] + dr[:-1]) / 2 * L / (m - 1), 0)])
    else:
        P = np.array(axisP(s))
        L = np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
    T = nrm(np.gradient(P, axis=0))
    Sd = nrm(np.cross(T, np.array([0, 0, 1.0]) + 0.001 * T))
    tw = np.radians(rng.uniform(-28, 28)) * s ** 1.5
    U = np.cross(Sd, T)
    S2 = Sd * np.cos(tw)[:, None] + U * np.sin(tw)[:, None]
    U = np.cross(S2, T)
    Sd = S2
    k = np.linspace(0, m - 1, rib).round().astype(int)
    r = base * (1 - s[k]) ** 0.8 * (0.42 + 0.58 * np.exp(-s[k] * 9)) + 0.003
    V0, F0 = tube(P[k], r, nr)
    Vs = [V0]
    Fs = [F0]
    At = [np.stack([np.full(len(V0), old), np.full(len(V0), -1.0)], 1)]
    off = len(V0)
    q = np.linspace(bare, 0.995, N)
    for sg in (1, -1):
        qq = np.clip(q + rng.uniform(-0.3, 0.3, N) * (1 - bare) / N, 0, 1)
        f = qq * (m - 1)
        i = np.minimum(f.astype(int), m - 2)
        g = (f - i)[:, None]
        ip = lambda A: A[i] * (1 - g) + A[i + 1] * g
        p, t, sd_, u = (ip(P), nrm(ip(T)), nrm(ip(Sd)), nrm(ip(U)))
        v = np.clip((qq - bare) / (1 - bare), 0, 1)
        ln = lf * (0.45 + 0.55 * ss(0, 0.16, v)) * (1 - 0.68 * ss(0.55, 1.02, v)) * rng.uniform(0.86, 1.08, N)
        ph = np.radians(76 - 50 * v ** 1.3 + rng.uniform(-7, 7, N))
        el = np.radians(26 * (1 - v) + rng.uniform(-9, 9, N) - old * 50)
        a0 = np.cos(ph)[:, None] * t + np.sin(ph)[:, None] * (np.cos(el)[:, None] * sg * sd_ + np.sin(el)[:, None] * u)
        g0 = (rng.uniform(0.55, 1.25, N) * hang * (1 + old * 2.2))[:, None] * np.array([0, 0, -1.0])
        C = [p]
        D = [a0]
        dl = (ln / ns)[:, None]
        for j in range(1, ns + 1):
            z = nrm(a0 + g0 * ((j - 0.4) / ns) ** 1.2 + rng.normal(0, 0.05 + 0.12 * old, (N, 3)) * (j / ns))
            C.append(C[-1] + z * dl)
            D.append(z)
        C = np.stack(C, 1)
        D = np.stack(D, 1)
        W = nrm(t[:, None] - (t[:, None] * D).sum(-1, keepdims=True) * D + 1e-06)
        Nn = np.cross(D, W)
        h = np.linspace(0, 1, ns + 1)
        wd = (w * (1 - 0.35 * old) * np.clip(np.minimum(0.35 + h * 6, 1) * (1 - h ** 2.6), 0.04, 1))[None, :, None] * (ln / lf * 0.5 + 0.5)[:, None, None]
        fo = 0.42 if old < 0.5 else 1.0
        X = np.stack([C - W * wd + Nn * wd * fo, C, C + W * wd + Nn * wd * fo], 2)
        I = np.arange(N * (ns + 1) * 3).reshape(N, ns + 1, 3) + off
        Fs.append(np.stack([I[:, :-1, :-1], I[:, :-1, 1:], I[:, 1:, 1:], I[:, 1:, :-1]], -1).reshape(-1, 4))
        Vs.append(X.reshape(-1, 3))
        ag = np.clip(old + rng.normal(0, 0.05, N) + (rng.rand(N) < 0.05) * 0.35, 0, 1)
        At.append(np.stack([np.repeat(ag, (ns + 1) * 3), np.tile(np.repeat(h, 3), N)], 1))
        off += N * (ns + 1) * 3
    return (np.concatenate(Vs), np.concatenate(Fs), np.concatenate(At), P)

def join(L):
    V = []
    F_ = []
    A = []
    o = 0
    for x in L:
        V.append(x[0])
        F_.append(x[1] + o)
        A.append(x[2])
        o += len(x[0])
    return (np.concatenate(V), np.concatenate(F_), np.concatenate(A))
CR = np.array(Lay.CROWN, float)
BOX = ((-2.0, 2.6), (-3.4, 1.4), (13.2, 16.9))

def stalk(t):
    t = np.asarray(t, float)
    x = 0.1 + 1.36 * t
    y = -0.03 - 0.3 * t
    z = -0.06 + 0.2 * np.sin(np.clip(t, 0, 1.4) * 1.35) - 0.3 * np.maximum(t - 1.35, 0) ** 1.7
    return np.stack([CR[0] + x, CR[1] + y, CR[2] + z], -1)

def inbox(V, m=0.0):
    return np.all([(V[:, i] > BOX[i][0] - m) & (V[:, i] < BOX[i][1] + m) for i in range(3)], 0)

def hero_fronds(full=True):
    rng = np.random.RandomState(5)
    out = []
    n = 26
    N, ns = (104, 6) if full else (34, 1)
    for i in range(n):
        az = i * 2.39996 + 0.35
        f = i / (n - 1)
        up = np.degrees(0) + 78 - 62 * f
        back = math.sin(az) > 0.45
        old = 0.0
        up = max(up, 26 if back else 34)
        if abs((az - math.atan2(-0.3, 1.36) + math.pi) % (2 * math.pi) - math.pi) < 0.33 and f > 0.4:
            up = max(up, 56)
        L = rng.uniform(4.6, 5.5) * (1 - 0.3 * (1 - f) ** 3)
        dr = rng.uniform(58, 75) + 48 * f
        st = rng.randint(1 << 30)
        r0 = 0.06 + 0.07 * f
        zb = 0.42 * (1 - f) - 0.02
        for tr in range(14):
            V, Fc, A, P = frond(np.random.RandomState(st), L, up, dr, az, N, ns, old=old, rib=22 if full else 7, nr=8 if full else 4, wind=rng.uniform(-10, 10) if tr == 0 else 0, w=0.026 if full else 0.05)
            V = V + CR + [r0 * math.cos(az), r0 * math.sin(az), zb]
            bad = inbox(V, 0.05) | (V[:, 2] < 15.6) & (np.abs(V[:, 0]) < 7)
            if bad.sum() < len(V) * 0.012:
                break
            up = min(up + 3, 84)
            dr *= 0.97
        out.append((V, Fc, A, 'F%02d' % i, bad))
    for j, (az, e) in enumerate(((1.25, 16), (2.05, 12), (-2.75, 20))):
        V, Fc, A, P = frond(np.random.RandomState(90 + j), 4.3, e, 108, az, int(N * 0.7), ns, lf=0.72, old=0.95, rib=18 if full else 6, nr=8 if full else 4, hang=0.9, w=0.026 if full else 0.05, bare=0.38)
        V = V + CR + [0.12 * math.cos(az), 0.12 * math.sin(az), 0.02]
        out.append((V, Fc, A, 'D%02d' % j, inbox(V, 0.02)))
    V, Fc, A, P = frond(np.random.RandomState(77), az=0, N=int(N * 0.75), ns=ns, axisP=lambda s: stalk(s * 3.4), bare=0.47, rib=34 if full else 10, nr=12 if full else 5, w=0.026 if full else 0.05, base=0.05)
    out.append((V, Fc, A, 'STALK', inbox(V)))
    res = []
    for V, Fc, A, nm, bad in out:
        k = ~bad[Fc].any(1)
        res.append((V, Fc[k], A, nm))
    return res

def hero_trunk(full=True):
    s = np.concatenate([np.linspace(0, 0.78, 1500), np.linspace(0.78, 1, 900)[1:]]) if full else np.linspace(0, 1, 40)
    n = 72 if full else 12
    P = np.array([Lay.trunk(a) for a in s])
    le = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    r = np.array([Lay.trunk_r(a) for a in s])[:, None] * np.ones(n)
    th = np.arange(n) * 2 * np.pi / n
    if full:
        ph = (le[:, None] + 0.012 * np.sin(th * 2 + le[:, None] * 0.9) + 0.02 * (vn(th * 1.5 + 0 * le[:, None], le[:, None], 0.8, 61) - 0.5)) / (0.085 + 0.02 * np.sin(le[:, None] * 0.7))
        f = ph % 1
        k = np.floor(ph)
        rel = 0.0075 * (np.exp(-(f / 0.1) ** 2) + np.exp(-((1 - f) / 0.05) ** 2)) - 0.004 * np.exp(-((f - 0.2) / 0.09) ** 2) + 0.003 * (vn(k * 3.1, th * 4, 1, 63) - 0.5) + 0.004 * (vn(th * 5, le[:, None], 0.5, 64) - 0.5)
        rel = rel * 0.55 * (0.6 + 0.8 * vn(th * 2, le[:, None], 0.6, 68))
        cr = vn(th * 9 + 0.4 * vn(le[:, None], th * 0, 0.12, 67), le[:, None], 0.7, 66)
        rel -= 0.007 * ss(0.72, 0.8, cr)
        r = r + rel * ss(0.0, 0.02, s)[:, None] + 0.05 * ss(0.985, 1, s)[:, None] * 0
        r = r + 0.05 * np.exp(-s * 140)[:, None] * vn(th * 4, le[:, None], 0.3, 69)
    V, Fc = tube(P, r, n)
    uv = np.stack([np.tile(th / (2 * np.pi), len(s)), np.repeat(le, n)], 1)
    return (V, Fc, uv)

def tree(seed, R=3.6, H=8.5, clumps=15, leaves=230, size=0.42, flat=0.62, trunk=True):
    rng = np.random.RandomState(seed)
    V = []
    Fc = []
    A = []
    o = 0

    def add(v, f, a):
        nonlocal o
        V.append(v)
        Fc.append(f + o)
        A.append(np.tile(a, (len(v), 1)) if np.ndim(a) == 1 else a)
        o += len(v)
    if trunk:
        v, f = tube([(0, 0, -1), (0.1, 0.05, H * 0.35), (0, 0.1, H * 0.75)], [0.2, 0.15, 0.08], 6)
        add(v, f, [1.0, -1.0])
    for c in range(clumps):
        a = c * 2.4
        rr = R * 0.72 * math.sqrt((c + 0.3) / clumps)
        rr = R * 0.84 * math.sqrt((c + 0.3) / clumps)
        q = np.array([rr * math.cos(a), rr * math.sin(a), H * (0.4 + 0.5 * (1 - (rr / R) ** 2.4)) * rng.uniform(0.9, 1.08)])
        r = R * rng.uniform(0.32, 0.48)
        u = np.arange(8) * 2 * np.pi / 8
        w = np.linspace(-1.2, 1.35, 5)
        b = np.stack([np.cos(w)[:, None] * np.cos(u), np.cos(w)[:, None] * np.sin(u), np.repeat(np.sin(w)[:, None], 8, 1)], -1).reshape(-1, 3) * r * [0.74, 0.74, 0.55] + q
        i = np.arange(40).reshape(5, 8)
        j = np.roll(i, -1, 1)
        add(b, np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4), [0.0, -2.0])
        n = nrm(rng.normal(size=(leaves, 3)) + [0, 0, 0.45])
        p = q + n * r * rng.uniform(0.72, 1.05, (leaves, 1)) * [1, 1, 0.78]
        t = nrm(np.cross(n, rng.normal(size=(leaves, 3))) + [0, 0, -0.35])
        s = np.cross(n, t)
        l = size * rng.uniform(0.6, 1.15, (leaves, 1))
        nn = n * l * 0.12
        X = np.stack([p - t * l * 0.5, p + s * l * 0.27 + nn, p + t * l * 0.5 - nn, p - s * l * 0.27 + nn], 1).reshape(-1, 3)
        add(X, np.arange(leaves * 4).reshape(-1, 4), np.stack([np.repeat(rng.rand(leaves), 4) * 0.9, np.repeat(np.clip((p[:, 2] - H * 0.35) / (H * 0.68), 0, 1), 4)], 1))
    return (np.concatenate(V), np.concatenate(Fc), np.concatenate(A))

def palm(seed, H=12, lean=2.5, full=True):
    rng = np.random.RandomState(seed)
    N, ns = (46, 3) if full else (5, 1)
    L = []
    c = lambda s: np.stack([lean * s ** 1.7, 0.25 * np.sin(s * 3) * lean * 0.3, H * s - 0.6 * (1 - s)], -1)
    s = np.linspace(0, 1, 16 if full else 5)
    v, f = tube(c(s), 0.13 * (1 - s) + 0.085 + 0.09 * np.exp(-s * 14), 9 if full else 5)
    L.append((v, f, np.tile([1.0, -3.0], (len(v), 1))))
    nf = 23 if full else 11
    for i in range(nf):
        az = i * 2.39996
        q = i / (nf - 1)
        old = 0.9 if q > 0.93 else 0
        v, f, a, P = frond(np.random.RandomState(seed * 50 + i), rng.uniform(3.6, 4.7), 80 - 88 * q - (25 if old else 0), rng.uniform(55, 95), az, N, ns, old=old, rib=8 if full else 3, nr=4 if full else 3, w=0.045 if full else 0.3, lf=0.9)
        L.append((v + c(np.array(1.0)) + [0, 0, 0.1], f, a))
    if full:
        for i in range(7):
            u = np.arange(8) * 2 * np.pi / 8
            w = np.linspace(-1.57, 1.57, 6)
            b = np.stack([np.cos(w)[:, None] * np.cos(u), np.cos(w)[:, None] * np.sin(u), np.repeat(np.sin(w)[:, None], 8, 1)], -1).reshape(-1, 3) * [0.12, 0.12, 0.15]
            k = np.arange(48).reshape(6, 8)
            j = np.roll(k, -1, 1)
            L.append((b + c(np.array(1.0)) + [0.28 * math.cos(i * 0.9), 0.28 * math.sin(i * 0.9), -0.2 - 0.12 * (i % 3)], np.stack([k[:-1], j[:-1], j[1:], k[1:]], -1).reshape(-1, 4), np.tile([0.3, -3.0], (48, 1))))
    return join(L)
