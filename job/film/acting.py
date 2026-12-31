import math, sys, os
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [p for p in (P, P + '/man') if p not in sys.path]
import layout as Y
T_B, T_C, T_D = (8.05, 27.93, Y.CUT)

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
FACE = [(0, 'worry', 0.8), (2.6, 'worry', 0.9), (3.6, 'plead', 0.8), (4.5, 'worry', 1.1), (5.2, 'effort', 0.5), (5.8, 'effort', 0.9), (6.5, 'plead', 0.9), (7.2, 'worry', 1.0), (8.0, 'effort', 0.9), (9.9, 'effort', 0.8), (10.35, 'worry', 0.6), (10.62, 'hope', 1.0), (12.4, 'hope', 0.9), (13.7, 'hope', 1.05), (13.86, 'startle', 1.1), (14.7, 'startle', 0.8), (15.25, 'hello', 1.0), (16.35, 'hello', 1.0), (16.95, 'startle', 0.28), (17.45, 'flat', 0.9), (18.55, 'flat', 1.15), (19.0, 'annoyed', 1.0), (19.8, 'annoyed', 0.9), (20.8, 'worry', 0.7), (21.9, 'relief', 1.0), (23.2, 'hope', 0.9), (24.6, 'listen', 1.1), (25.3, 'listen', 1.0), (26.05, 'sink', 1.0), (27.9, 'sink', 1.1), (27.93, 'bored', 0.9), (30.0, 'bored', 1.1), (33.0, 'bored', 1.0), (34.05, 'bored', 0.8), (34.3, 'startle', 0.8), (34.7, 'joy', 0.95), (35.9, 'joy', 1.1), (36.52, 'joy', 1.0), (36.85, 'frozen', 1.0), (37.5, 'frozen', 0.7), (38.04, 'dead', 1.0), (38.05, 'plead', 0.6), (40.4, 'startle', 0.6), (41.3, 'hope', 1.15), (42.9, 'hope', 1.2), (44.5, 'joy', 0.75), (44.85, 'frozen', 0.8), (45.35, 'flat', 1.0), (46.7, 'flat', 1.25)]
PYAW = -82
UPT = 40
BLINK = [2.75, 4.35, 6.75, 9.2, 11.9, 15.05, 16.75, 18.05, 20.55, 22.6, 24.95, 26.0, 28.9, 30.35, 33.6, 37.25, 39.6, 41.75, 43.4, 46.12]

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
    L = [(0, 'rest'), (11.7, 'rest'), (12.35, 'hover'), (13.45, 'hover'), (13.7, 'call'), (13.78, 'hover'), (13.98, 'rest'), (15.15, 'rest'), (15.42, 'call'), (15.62, 'wait'), (18.9, 'wait'), (19.35, 'hover'), (19.56, 'red'), (19.72, 'wait'), (20.0, 'rest'), (22.7, 'rest'), (23.15, 'hover'), (23.42, 'call'), (23.62, 'wait'), (42.45, 'rest'), (43.0, 'hover'), (43.42, 'hover'), (43.55, 'press'), (43.68, 'press'), (43.86, 'hover'), (44.35, 'rest')]
    for a, b in zip(L, L[1:]):
        if t <= b[0]:
            k = max(0, (t - a[0]) / (b[0] - a[0]))
            return (a[1], b[1], k * k * (3 - 2 * k))
    return (L[-1][1], None, 0)

def at(t):
    br = math.sin(6.283 * t / 3.4)
    sh = (0.0014 * wob(t, 1.9, 1), 0.0014 * wob(t, 2.3, 2), 0.0012 * wob(t, 1.7, 3))
    th = dict(zip(('spot', 'to', 'k'), thumb(t)))
    add = lambda v: tuple((x + y for x, y in zip(v, sh)))
    if t < T_B:
        p = dict(at=Y.MAN_BEACH, face=(-0.8, -0.52), raise_=K(t, (5.15, 0), (5.95, 1.0), (6.75, 1.0), (7.5, 0.35)), phone=add((K(t, (0, 0.34), (3.2, 0.34), (4.2, 0.36)), 0.045, K(t, (0, -0.15), (3.1, -0.15), (4.0, -0.22)))), bend=-6 - 1.2 * br, twist=K(t, (0, 0), (5.2, 0), (5.9, -10), (6.5, 8), (7.3, -22)), sink=0.018, **th)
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
        out = K(t, (8, (0.2, 0.33, -0.16)), (9.4, (0.27, 0.36, -0.1)), (10.2, (0.29, 0.37, -0.07)), (11.2, (0.27, 0.355, -0.11)), (12.2, (0.235, 0.3, -0.16)), (15.9, (0.245, 0.3, -0.17)), (18.8, (0.24, 0.29, -0.19)), (23.4, (0.235, 0.29, -0.17)))
        p = dict(phone=(out[0] + sh[0] + bz, out[1] + sh[1], out[2] + sh[2] + bz * 0.6), twist=24 + 1.0 * br, curl=-10 + 1.4 * br, lean=8, side=9 + 0.8 * wob(t, 0.23, 5) + K(t, (8, 0), (9.6, 3), (11.4, 0)), proll=1.1 * math.sin(t * 157 + 1) * buzz, ear_k=K(t, (23.66, 0), (24.62, 1), (25.66, 1), (26.4, 0)), roll=K(t, (8, 0), (16.6, 0), (17.3, 5), (18.8, 4), (19.6, 0), (24.0, 0), (24.6, -5), (25.9, -4), (26.4, 2)), z=14.75 - K(t, (8.05, 0.1), (9.5, 0)) - 0.004 * br, headk=0.85, **th)
        p['_eyes'] = (0, 0, 0)
        p['_cam'] = K(t, (16.75, 0), (17.25, 0.92), (18.55, 0.92), (18.95, 0))
        p['_wander'] = (K(t, (24.3, 0), (24.6, 1), (26.0, 1), (26.3, 0)), K(t, (24.4, (0.4, 0.55, 0.1)), (25.0, (0.5, -0.1, 0.35)), (25.5, (0.3, 0.5, -0.25)), (26.0, (0.2, 0.4, -0.3))))
        return ('B', p)
    if t < T_D:
        p = dict(swing=3.4 * math.sin(6.283 * (t - 28) / 3.1) * K(t, (28, 1.0), (33, 0.8), (34.3, 1.5), (36.4, 0.5), (38, 0.2)), sway=1.6 * math.sin(6.283 * (t - 28) / 2.6 + 1), kick=K(t, (28, 0), (29, 0)) + 3.5 * math.sin(6.283 * (t - 28) / 1.55) * K(t, (28, 1), (33.9, 1), (34.6, 2.2), (36.3, 1.4), (36.9, 0.15)), ear_k=K(t, (27.9, 1.0), (35.42, 1.0), (36.08, 0)), phone=add(K(t, (35.4, (0.32, 0.08, -0.1)), (36.3, (0.31, 0.07, -0.1)), (38.0, (0.29, 0.06, -0.09)))), roll=K(t, (28, -7), (33.8, -9), (34.4, 0), (36, 0)), **th)
        p['_look'] = K(t, (28, (1.0, -0.05, -0.1)), (29.7, (1.0, -0.2, -0.12)), (30.6, (1.0, 0.15, 0.1)), (31.4, (1.0, 0.0, -0.15)), (34.0, (1, 0.05, 0.0)), (34.35, (1, -0.05, 0.12)), (35.5, (1, -0.05, 0.1)))
        p['_phone'] = K(t, (35.4, 0), (35.95, 1))
        return ('C', p)
    has = t > 41.62
    p = dict(bank=add(K(t, (38, (0.25, 0.12, -0.44)), (41.55, (0.25, 0.12, -0.44)), (42.05, (0.235, 0.05, -0.255)), (44.6, (0.235, 0.05, -0.25)), (45.2, (0.24, 0.05, -0.255)))), fwd=14 + K(t, (38, 8), (41.2, 8), (41.7, 10), (42.2, 0)), hunch=26 + K(t, (38, 6), (41.6, 8), (42.2, 0)) + 1.2 * br, **th)
    p['_bag'] = K(t, (38, 1), (41.5, 1), (42.0, 0))
    p['_tree'] = K(t, (46.1, 0), (46.7, 0))
    p['_has'] = has
    p['_cam'] = K(t, (45.0, 0), (45.55, 0.95))
    return ('D', p)
