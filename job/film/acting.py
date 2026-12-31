import math, sys, os
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [p for p in (P, P + '/man') if p not in sys.path]
import layout as Y
T_E, T_B, T_C, T_D = (6.95, 8.72, 27.93, Y.CUT)

def K(t, *pts):
    if t <= pts[0][0]:
        return pts[0][1]
    if t >= pts[-1][0]:
        return pts[-1][1]
    for (a, u), (b, v) in zip(pts, pts[1:]):
        if t <= b:
            k = (t - a) / (b - a) if b > a else 1
            k = k * k * (3 - 2 * k)
            return tuple((x + (y - x) * k for x, y in zip(u, v))) if isinstance(u, (tuple, list)) else u + (v - u) * k

def K1(t, *pts):
    return pts[0][1] if t <= pts[0][0] else pts[-1][1] if t >= pts[-1][0] else next((u + (v - u) * (t - a) / (b - a) for (a, u), (b, v) in zip(pts, pts[1:]) if t <= b))

def wob(t, f, s=0):
    return 0.6 * math.sin(6.283 * f * t + s) + 0.4 * math.sin(6.283 * f * 1.73 * t + 2.1 * s + 1)
LR = lambda n, v: {n + 'Left': v, n + 'Right': v}

def mk(**k):
    d = {}
    for n, v in k.items():
        if n in ('jawOpen', 'browInnerUp', 'mouthPucker', 'mouthFunnel', 'cheekPuff', 'mouthClose', 'mouthRollLower', 'mouthRollUpper', 'mouthShrugLower', 'mouthShrugUpper', 'jawForward', 'jawLeft', 'jawRight', 'mouthLeft', 'mouthRight') or n[-4:] == 'Left' or n[-5:] == 'Right':
            d[n] = v
        else:
            d.update(LR(n, v))
    return d
EX = dict(worry=mk(browInnerUp=0.95, browOuterUp=0.1, browDown=0.12, eyeWide=0.35, mouthFrown=0.45, mouthPress=0.25, mouthShrugLower=0.25, jawOpen=0.03, mouthStretch=0.15), plead=mk(browInnerUp=1.0, browOuterUp=0.25, eyeWide=0.55, mouthFrown=0.3, jawOpen=0.16, mouthLowerDown=0.2, mouthStretch=0.18), effort=mk(browDown=0.55, eyeSquint=0.55, noseSneer=0.3, mouthStretch=0.45, mouthLowerDown=0.35, jawOpen=0.1, mouthPress=0.1), hope=mk(browInnerUp=0.7, browOuterUp=0.45, eyeWide=0.75, mouthSmile=0.55, cheekSquint=0.25, jawOpen=0.14, mouthUpperUp=0.1), startle=mk(browInnerUp=0.75, browOuterUp=1.0, eyeWide=1.9, jawOpen=0.34, mouthFunnel=0.15, mouthStretch=0.15), hello=mk(browInnerUp=0.85, browOuterUp=0.65, eyeWide=0.8, mouthSmile=0.38, jawOpen=0.1, cheekSquint=0.15), flat=mk(eyeBlink=0.36, browDown=0.1, browInnerUp=0.12, mouthFrown=0.1, mouthPress=0.1, mouthStretch=0.22, mouthDimple=0.12), annoyed=mk(eyeBlink=0.28, browDown=0.55, eyeSquint=0.32, mouthFrown=0.14, mouthPress=0.15, mouthStretch=0.15, noseSneer=0.24, mouthLeft=0.22), relief=mk(browInnerUp=0.75, browOuterUp=0.3, eyeWide=0.3, mouthSmile=0.5, mouthPucker=0.12, jawOpen=0.08, cheekSquint=0.3), listen=mk(browInnerUp=0.6, browOuterUp=0.35, eyeWide=0.45, mouthSmile=0.14, jawOpen=0.05), sink=mk(browInnerUp=0.9, browDown=0.1, eyeWide=0.1, mouthFrown=0.5, mouthPress=0.15, mouthShrugLower=0.45, eyeBlink=0.1), bored=mk(eyeBlink=0.5, browInnerUp=0.25, browDown=0.1, mouthFrown=0.32, mouthShrugLower=0.35, cheekPuff=0.18, mouthLeft=0.2), joy=mk(browInnerUp=0.6, browOuterUp=0.8, eyeWide=1.05, mouthSmile=1.0, cheekSquint=0.65, jawOpen=0.34, mouthUpperUp=0.4, mouthLowerDown=0.22, mouthDimple=0.25), frozen=mk(browInnerUp=0.55, browOuterUp=0.6, eyeWide=1.1, mouthSmile=0.42, cheekSquint=0.12, jawOpen=0.1), dead=mk(eyeBlink=0.26, browInnerUp=0.35, mouthFrown=0.22, mouthPress=0.1, jawOpen=0.02), neutral={})
import emotions as _EM
EX['bite'] = dict(_EM.EMO['pain']['shapes'], jawOpen=0.42)
for _a, _b in dict(dpan='deadpan', irrit='annoyed', joyN='joy', confus='confused').items():
    EX[_a] = dict(_EM.EMO[_b]['shapes'])
EX['sleep'] = mk(eyeBlink=1.04, jawOpen=0.13, browInnerUp=0.18, mouthFrown=0.12, mouthLowerDown=0.08)
EX['irrit'] = dict(LR('browDown', 1.4) | LR('browKnit', 1.5) | LR('eyeSquint', 0.35) | LR('mouthPress', 0.6) | LR('mouthFrown', 0.6), browOuterUpLeft=0.6, browOuterUpRight=1.4, mouthShrugLower=0.4, mouthLeft=0.35)
EX['dpan'] = dict(LR('browDown', 0.8) | LR('browKnit', 0.7) | LR('browOuterUp', 0.35) | LR('eyeSquint', 0.25) | LR('eyeBlink', 0.1) | LR('mouthPress', 0.5) | LR('mouthFrown', 0.35) | LR('mouthStretch', 0.2), mouthShrugLower=0.2)
BIG = {'worry': 1.18, 'plead': 1.25, 'startle': 1.22, 'hope': 1.2, 'hello': 1.15, 'sink': 1.22, 'bored': 1.1, 'joy': 1.22, 'relief': 1.15, 'annoyed': 1.12, 'listen': 1.1}
for _n, _k in BIG.items():
    EX[_n] = {a: v * _k if a not in ('eyeBlinkLeft', 'eyeBlinkRight') else v for a, v in EX[_n].items()}

def mixface(t, keys):
    for a, b in zip(keys, keys[1:]):
        if t <= b[0]:
            k = 0 if t <= a[0] else (t - a[0]) / (b[0] - a[0])
            k = k * k * (3 - 2 * k)
            A, B = (EX[a[1]], EX[b[1]])
            return {n: A.get(n, 0) * a[2] * (1 - k) + B.get(n, 0) * b[2] * k for n in set(A) | set(B)}
    a = keys[-1]
    return {n: v * a[2] for n, v in EX[a[1]].items()}
FACE = [(0, 'worry', 0.8), (2.6, 'worry', 0.9), (3.6, 'plead', 0.8), (4.5, 'worry', 1.1), (5.2, 'effort', 0.5), (5.8, 'effort', 0.9), (6.5, 'plead', 0.9), (6.94, 'worry', 1.0), (6.96, 'effort', 0.6), (7.12, 'effort', 0.6), (7.3, 'bite', 1.0), (8.7, 'bite', 1.05), (9.2, 'effort', 0.9), (9.9, 'effort', 0.8), (10.35, 'worry', 0.6), (10.62, 'hope', 1.0), (12.4, 'hope', 0.9), (13.7, 'hope', 1.05), (13.86, 'startle', 1.1), (14.7, 'startle', 0.8), (15.25, 'hello', 1.0), (16.35, 'hello', 1.0), (16.55, 'hello', 0.8), (16.95, 'confus', 0.75), (17.25, 'dpan', 1.0), (17.6, 'dpan', 1.1), (17.9, 'irrit', 1.0), (18.95, 'irrit', 1.12), (19.8, 'irrit', 0.9), (20.8, 'worry', 0.7), (21.9, 'relief', 1.0), (23.2, 'hope', 0.9), (24.6, 'listen', 1.1), (25.3, 'listen', 1.0), (26.05, 'sink', 1.0), (27.9, 'sink', 1.1), (27.93, 'bored', 0.9), (30.0, 'bored', 1.1), (33.0, 'bored', 1.0), (34.05, 'bored', 0.8), (34.3, 'startle', 0.8), (34.72, 'joyN', 0.95), (35.3, 'joyN', 1.12), (36.0, 'joyN', 1.0), (36.52, 'joyN', 0.95), (36.85, 'frozen', 1.0), (37.5, 'frozen', 0.7), (38.04, 'dead', 1.0), (38.05, 'sleep', 1.0), (39.62, 'sleep', 1.0), (39.86, 'startle', 1.0), (40.2, 'startle', 0.8), (40.42, 'confus', 0.8), (40.85, 'worry', 0.5), (41.2, 'startle', 0.6), (41.5, 'hope', 1.25), (42.9, 'hope', 1.2), (44.5, 'joy', 0.75), (44.85, 'frozen', 0.8), (45.35, 'flat', 1.0), (46.7, 'flat', 1.25)]
PYAW = -82
UPT = 40
BLINK = [2.75, 4.35, 6.75, 9.2, 11.9, 15.05, 16.75, 18.32, 20.55, 22.6, 24.95, 26.0, 28.9, 30.35, 33.6, 37.25, 40.14, 40.36, 41.75, 43.4, 46.12]

def blink(t):
    b = 0
    for c in BLINK:
        x = (t - c) / (0.25 if c > 46 else 0.16)
        b = max(b, (1 - abs(x)) ** 0.6 if abs(x) < 1 else 0) if abs(x) < 1 else b
    return min(1, b * 1.15)

def face(t):
    e = dict(mixface(t, FACE))
    b = blink(t)
    for s in ('Left', 'Right'):
        e['eyeBlink' + s] = max(e.get('eyeBlink' + s, 0), b)
        e['eyeWide' + s] = e.get('eyeWide' + s, 0) * (1 - b)
    e['jawOpen'] = max(0, e.get('jawOpen', 0) + 0.012 * wob(t, 0.37, 1))
    e['browInnerUp'] = max(0, e.get('browInnerUp', 0) + 0.03 * wob(t, 0.5, 2))
    e['mouthFrownLeft'] = e.get('mouthFrownLeft', 0) + 0.04 * max(0, wob(t, 0.31, 4))
    if 28 < t < 33.4:
        e['mouthPucker'] = 0.32 * max(0, math.sin((t - 29.9) * 3.2)) if 29.9 < t < 30.9 else 0
    return {k: v for k, v in e.items() if abs(v) > 0.004}
SCREEN = [(0, 'home_nosignal'), (10.36, 'bars'), (11.55, 'dial911'), (13.75, 'incoming'), (15.45, 'robot'), (19.58, 'ended'), (22.75, 'dial911b'), (23.46, 'calling'), (26.1, 'hold'), (34.75, 'connected'), (36.5, 'dead')]

def screen(t):
    s = [x for x in SCREEN if x[0] <= t][-1]
    return (s[1], t - s[0] + (1.3 if s[1] == 'hold' and t > T_C else 0))

def thumb(t):
    if 12.86 <= t < 13.42:
        return ('hover', 'rest', K(t, (12.9, 0), (13.12, 0.62), (13.36, 0.55), (13.42, 0.55)))
    if 13.42 <= t < 13.6:
        return ('rest', 'hover', K(t, (13.42, 0.45), (13.6, 1.0)))
    if 13.6 <= t < 13.745:
        return ('hover', 'call', K(t, (13.6, 0), (13.72, 0.8), (13.745, 0.8)))
    if 13.745 <= t < 13.93:
        return ('call', 'rest', K(t, (13.745, 0.05), (13.8, 0.1), (13.93, 1.0)))
    L = [(0, 'rest'), (12.56, 'rest'), (12.8, 'hover'), (13.93, 'rest'), (15.15, 'rest'), (15.42, 'call'), (15.62, 'wait'), (18.9, 'wait'), (19.35, 'hover'), (19.56, 'red'), (19.72, 'wait'), (20.0, 'rest'), (22.7, 'rest'), (23.15, 'hover'), (23.42, 'call'), (23.62, 'wait'), (42.45, 'rest'), (43.0, 'hover'), (43.42, 'hover'), (43.55, 'press'), (43.68, 'press'), (43.86, 'hover'), (44.35, 'rest')]
    for a, b in zip(L, L[1:]):
        if t <= b[0]:
            k = max(0, (t - a[0]) / (b[0] - a[0]))
            return (a[1], b[1], k * k * (3 - 2 * k))
    return (L[-1][1], None, 0)
LH_A = ((0, 'grab', 'relaxed_L'), (2.62, 'grab', 'relaxed_L'), (3.42, 'hair', 'shock_open_L'), (4.35, 'hair', 'relaxed_L'), (4.72, 'nape', 'relaxed_L'), (5.12, 'nape', 'relaxed_L'), (5.85, 'out', 'relaxed_L'), (6.7, 'out', 'relaxed_L'), (7.3, 'down', 'loose_fist_L'), (8.1, 'down', 'loose_fist_L'))

def tapping(t):
    if 20.2 < t < 22.3:
        x = (t - 20.2) * 3.1 % 1.0
        return 9 * math.sin(math.pi * min(1, x / 0.45)) if x < 0.45 else 0
    if 28.2 < t < 33.2:
        x = (t - Y.MUSIC0) * Y.BPM / 60 % 1.0
        return 9 * math.sin(math.pi * (1 - (1 - x) / 0.4)) if x > 0.6 else 0
    return 0

def at(t):
    st, p = at_(t)
    p['t'] = t
    p['tap'] = tapping(t)
    if st in 'AB':
        q = lambda x: at_(min(max(x, T_B + 0.001 if st == 'B' else 0), T_C - 0.001 if st == 'B' else T_E - 0.001))[1]
        a_, b_ = (q(t - 0.1), q(t + 0.02))
        v = [(j - i) / 0.12 for i, j in zip(a_['phone'], b_['phone'])]
        r = (b_.get('raise_', 0) - a_.get('raise_', 0)) / 0.12
        c = lambda x, m: max(-m, min(m, x))
        p['ptilt'] = p.get('ptilt', 0) + c(-v[2] * 28, 7) - c(r * 6, 9)
        p['proll'] = p.get('proll', 0) + c(-v[1] * 30, 6)
    return (st, p)

def at_(t):
    br = math.sin(6.283 * t / 3.4)
    sh = (0.0014 * wob(t, 1.9, 1), 0.0014 * wob(t, 2.3, 2), 0.0012 * wob(t, 1.7, 3))
    th = dict(zip(('spot', 'to', 'k'), thumb(t)))
    add = lambda v: tuple((x + y for x, y in zip(v, sh)))
    if t < T_B and t >= T_E:
        p = dict(seq=('c2p', K1(t, (T_E, 3.88), (7.3, 4.3), (7.42, 5.0), (7.8, 6.2), (8.05, 6.42))), seq2=('c1u', K1(t, (7.8, 4.12), (8.72, 6.4))), mix=(t - 7.8) / 0.25, off=K(t, (7.3, (0, 0, 0)), (7.55, (0.032, -0.022, -0.012)), (7.85, (0.032, -0.024, -0.013)), (8.02, (0.02, -0.032, -0.012)), (8.35, (0.024, -0.022, -0.012)), (8.6, (0.036, -0.026, -0.014))))
        p['_lk'] = K(t, (7.45, 0), (7.7, 1))
        return ('E', p)
    if t < T_E:
        p = dict(lh=LH_A, at=Y.MAN_BEACH, face=(-0.8, -0.52), raise_=K(t, (5.15, 0), (5.95, 1.0)), phone=add((K(t, (0, 0.34), (3.2, 0.34), (4.2, 0.36)), 0.045, K(t, (0, -0.15), (3.1, -0.15), (4.0, -0.22)))), bend=-6 - 1.2 * br, twist=K(t, (0, 0), (5.2, 0), (5.9, -10), (6.5, 8), (7.3, -22)), sink=0.018, **th)
        e = K(t, (0, 0), (3.35, 0), (3.75, 1), (4.75, 1), (5.1, 0))
        r_ = p['raise_']
        p['headk'] = 0.85 - 0.37 * r_
        p['pyaw'] = PYAW * r_
        p['up_tilt'] = UPT
        p['_away'] = e
        p['_tree'] = K(t, (0, 0), (6.7, 0), (7.25, 1))
        return ('A', p)
    if t < T_C:
        buzz = 1.0 if 13.75 < t < 15.42 and (t - 13.75) % 1.0 < 0.62 else 0
        bz = math.sin(t * 157) * 0.0011 * buzz
        out = K(t, (8.72, (0.135, 0.1, -0.1)), (9.4, (0.27, 0.36, -0.1)), (10.2, (0.29, 0.37, -0.07)), (11.2, (0.27, 0.355, -0.11)), (12.2, (0.235, 0.3, -0.16)), (15.9, (0.245, 0.3, -0.17)), (18.8, (0.24, 0.29, -0.19)), (23.4, (0.235, 0.29, -0.17)))
        p = dict(phone=(out[0] + sh[0] + bz, out[1] + sh[1], out[2] + sh[2] + bz * 0.6), twist=24 + 1.0 * br, curl=-10 + 1.4 * br, lean=8, side=9 + 0.8 * wob(t, 0.23, 5) + K(t, (8, 0), (9.6, 3), (11.4, 0)), proll=1.1 * math.sin(t * 157 + 1) * buzz, ear_k=K(t, (23.66, 0), (24.62, 1), (25.66, 1), (26.4, 0)), roll=K(t, (8, 0), (16.6, 0), (17.3, 5), (18.8, 4), (19.6, 0), (24.0, 0), (24.6, -5), (25.9, -4), (26.4, 2)), z=14.75 - K(t, (8.05, 0.1), (9.5, 0)) - 0.004 * br, headk=0.85, **th)
        p['_eyes'] = (0, K(t, (17.62, 0), (17.78, -0.5), (17.95, 0), (18.12, 0.5), (18.26, 0)), K(t, (17.62, 0), (17.8, 0.8), (17.95, 1.1), (18.1, 0.8), (18.26, 0)))
        p['_cam'] = K(t, (16.75, 0), (17.25, 0.92), (18.55, 0.92), (18.95, 0))
        p['_wander'] = (K(t, (24.3, 0), (24.6, 1), (26.0, 1), (26.3, 0)), K(t, (24.4, (0.4, 0.55, 0.1)), (25.0, (0.5, -0.1, 0.35)), (25.5, (0.3, 0.5, -0.25)), (26.0, (0.2, 0.4, -0.3))))
        return ('B', p)
    if t < T_D:
        p = dict(swing=3.4 * math.sin(6.283 * (t - 28) / 3.1) * K(t, (28, 1.0), (33, 0.8), (34.3, 1.5), (36.4, 0.5), (38, 0.2)), sway=1.6 * math.sin(6.283 * (t - 28) / 2.6 + 1), kick=K(t, (28, 0), (29, 0)) + 3.5 * math.sin(6.283 * (t - 28) / 1.55) * K(t, (28, 1), (33.9, 1), (34.6, 1), (34.9, 4.2), (35.9, 3.6), (36.5, 1.6), (36.9, 0.15)), straight=K(t, (34.62, 0.985), (34.92, 0.905), (35.1, 0.955), (35.38, 0.9), (35.62, 0.96), (36.4, 0.97), (37.0, 0.985)), ear_k=K(t, (27.9, 1.0), (35.42, 1.0), (36.08, 0)), phone=add(K(t, (35.4, (0.32, 0.08, -0.1)), (36.3, (0.31, 0.07, -0.1)), (38.0, (0.29, 0.06, -0.09)))), roll=K(t, (28, -7), (33.8, -9), (34.4, 0), (36, 0)), **th)
        p['_look'] = K(t, (28, (1.0, -0.05, -0.1)), (29.7, (1.0, -0.2, -0.12)), (30.6, (1.0, 0.15, 0.1)), (31.4, (1.0, 0.0, -0.15)), (34.0, (1, 0.05, 0.0)), (34.35, (1, -0.05, 0.12)), (35.5, (1, -0.05, 0.1)))
        p['_phone'] = K(t, (35.4, 0), (35.95, 1))
        return ('C', p)
    slp = K(t, (39.56, 1.0), (39.98, 0))
    br2 = math.sin(6.283 * (t - 38) / 3.0) * slp
    p = dict(rh=RH_D, lh=LH_D, bank=add(K(t, (41.3, (0.27, 0.06, -0.3)), (42.05, (0.235, 0.05, -0.255)), (44.6, (0.235, 0.05, -0.25)), (45.2, (0.24, 0.05, -0.255)))), up=max(0, min(1, (t - 41.36) / 0.5)), headk=K(t, (41.3, 0.9), (41.62, 0.55), (42.1, 0.55), (42.7, 0.9)), fwd=K(t, (39.56, 16), (40.02, 2), (40.24, 8), (40.44, 30), (40.8, 13), (41.3, 13), (41.95, 14)), hunch=K(t, (39.56, 50), (40.02, 10), (40.24, 18), (40.44, 38), (40.78, 20), (41.3, 20), (41.95, 26)) + 2.2 * br2 + 1.2 * br * (1 - slp), side=K(t, (39.56, 6), (40.02, 0)), roll=K(t, (39.56, 11), (40.02, 0)), hlim=K(t, (39.56, 62), (40.02, 60), (40.44, 56), (40.76, 34), (41.3, 34), (41.6, 60)), shr=K(t, (40.24, 0), (40.64, 5), (41.4, 4), (41.95, 0)), **th)
    p['_sea'] = K(t, (39.6, 0), (40.0, 1), (40.1, 1), (40.42, 0))
    p['_bag'] = (K(t, (40.04, 0), (40.05, 1)), K(t, (41.42, 0), (41.72, 1)))
    p['_tree'] = K(t, (46.1, 0), (46.7, 0))
    p['_cam'] = K(t, (45.0, 0), (45.55, 0.95))
    return ('D', p)
RH_D = ((38.0, 'ph'), (40.2, 'ph'), (40.74, 'roll'), (40.89, 'roll'), (41.02, 'catch'), (41.52, 'catch'), (41.78, 'hold'), (99, 'hold'))
LH_D = ((38.0, 'sand', 'relaxed_L'), (39.6, 'sand', 'relaxed_L'), (40.02, 'shock', 'shock_open_L'), (40.18, 'shock', 'shock_open_L'), (40.46, 'bagend', 'relaxed_L'), (41.48, 'bagend', 'relaxed_L'), (41.9, 'palm', 'relaxed_L'), (43.2, 'palm', 'relaxed_L'), (44.6, 'palm', 'shock_open_L'), (44.95, 'palm', 'shock_open_L'), (45.42, 'hair', 'relaxed_L'), (46.12, 'hair', 'relaxed_L'), (46.55, 'down', 'relaxed_L'), (99, 'down', 'relaxed_L'))
