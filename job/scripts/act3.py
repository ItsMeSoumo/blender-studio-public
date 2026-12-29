"""Acting for the whole film. Every channel is a damped spring that follows its targets (soft start, small overshoot, settle).
Feet are planted in the world and only move in steps. Hands that hold something are solved from the thing they hold."""
import math
import numpy as np
from mathutils import Vector as V, Matrix
import pose as PO
TICK0 = .25                                                                    # the clock: one beat a second, from here to the end of the film's first part
FPS, END = 30, 38.7; NF = int(round(END * FPS)); rad = math.radians
def lin(t, a, b): return min(max((t - a) / (b - a), 0), 1)
def ss(t, a, b): u = lin(t, a, b); return u * u * u * (u * (u * 6 - 15) + 10)
def pchip(K, t):
    n = len(K); t = min(max(t, K[0][0]), K[-1][0]); i = max(j for j in range(n - 1) if K[j][0] <= t); h = K[i + 1][0] - K[i][0]; u = (t - K[i][0]) / h; out = []
    for c in range(1, len(K[0])):
        d = lambda j: (K[j + 1][c] - K[j][c]) / (K[j + 1][0] - K[j][0])
        def m(j):
            if j == 0: return d(0)
            if j == n - 1: return d(n - 2) * .4
            a, b = d(j - 1), d(j)
            if a * b <= 0: return 0.
            w1, w2 = 2 * (K[j + 1][0] - K[j][0]) + K[j][0] - K[j - 1][0], K[j + 1][0] - K[j][0] + 2 * (K[j][0] - K[j - 1][0]); return (w1 + w2) / (w1 / a + w2 / b)
        a, b, ma, mb = K[i][c], K[i + 1][c], m(i) * h, m(i + 1) * h
        out.append((2*u**3 - 3*u*u + 1) * a + (u**3 - 2*u*u + u) * ma + (3*u*u - 2*u**3) * b + (u**3 - u*u) * mb)
    return out
# ------------------------------------------------------------------ places (world, metres)
BOMB, BYAW, CTOP = V((.36, -.68, .0)), 42, .4078                        # crate centre; clock turned to the camera side
SOCK, SDIR = V((.575, .285, .60)), V((.75, .66, 0)).normalized(); BOXS, BOXD, BOXH = .72, .152, .800; POST = V((SOCK.x, SOCK.y, 0)) + SDIR * (BOXD + .008)      # socket on the post, SDIR = way into it
REST = V((.405, -.395, CTOP + .028)); RDIR = V((.30, -.95, 0)).normalized(); PDIR = V((.30, -.66, -.69)).normalized(); GDIR = V((.40, -.79, -.46)).normalized()                 # where the bomb's plug lies on the crate
S0, RP, S2 = (.02, -.03, 62), (-.145, .224, -80), (.02, -.03, 62)      # kneeling; risen over the front foot; proud in front; kneeling again, turned more to the bomb
EDGE = V((.318, -.452, CTOP + .035))                                       # where his right hand leans on the crate on the way down
def rot2(a): a = rad(a); return Matrix(((math.cos(a), -math.sin(a), 0), (math.sin(a), math.cos(a), 0), (0, 0, 1)))
def w2r(r, p): return rot2(r[2]).transposed() @ (V(p) - V((r[0], r[1], 0)))
def r2w(r, p): return rot2(r[2]) @ V(p) + V((r[0], r[1], 0))
T_A, T_C = 24.40, 30.60                                                         # here the hand-made pose changes its place, while only the recording is seen
def root(t): return S0 if t < T_A else RP if t < T_C else S2
# ------------------------------------------------------------------ a hand round a plug: wrist, fingers, palm in robot space
AX, UP = .088, .030
def tool(p, d, palm, r=S0, back=0.):
    """p = middle of the plug, d = way of its pins, palm = side the palm looks to (world)"""
    d = V(d).normalized(); n = V(palm); n = (n - d * n.dot(d)).normalized(); w = V(p) - d * (AX + back) - n * UP; R = rot2(r[2]).transposed(); return tuple(w2r(r, w)), tuple(R @ d), tuple(R @ n)
def H_(q, tl, e, c): return {'h_' + q: tl[0], 'f_' + q: tl[1], 'p_' + q: tl[2], 'e_' + q: e, 'c_' + q: c}
H, ST = PO.HAND, PO.STAND
# the crouch of the recording (its last frame): right foot flat in front, left foot on its toes under him
KN = dict(PO.KNEEL); KN.update(hips=(0, .10, .418), hips_r=(12, 0, 3), a_L=(.178, .079, .160), ft_L=(30.7, 0, 7.4), toe_L=28.4, k_L=(.06, -.99, .10), a_R=(-.182, -.200, .102), ft_R=(0, 0, -11.2), toe_R=0., k_R=(-.35, -.64, .69))
# thumb and index finger round a plug: finger curls, then centre, plug axis and press direction in hand space (finger way, palm way, their cross)
PINCH = ((5, 27, 2), (2, 38, 14), (26, 46, 26), (36, 50, 30), (9.2, -4.9, -3.6)); PINCHW = ((32, 10, -8), (26, 34, 14), (38, 48, 28), (44, 52, 30), (18, -9.6, -5)); PINCHO = ((-10, 28, 4), (-8, 30, 12), (14, 34, 20), (24, 38, 24), (-2.6, -11.7, -3.3)); OPP = -19.1
PC, PA, PU, PHI = V((.1168, .0524, .0251)), V((.699, .715, -.028)).normalized(), V((-.68, .676, .285)).normalized(), -24
PLF, PLC, PLB = V((.42, .06, .90)).normalized(), V((.080, .0465, -.008)), .125          # pliers in the fist: way of the jaws and middle of the handles in hand space, from there to the tip
def pinch(q, T=None):
    if T and T.get('pl'):
        a = PLF; u = V((0, 1, 0)); u = (u - a * u.dot(a)).normalized(); return [PLC.copy(), a.copy(), u]
    a, c = PA, PC; u = (PU - a * PU.dot(a)).normalized(); w = u.cross(a); w = w if w.z > 0 else -w; a = a * math.cos(rad(PHI)) + w * math.sin(rad(PHI)); L = [c.copy(), a, u]
    if q == 'L':
        for v in L: v.z = -v.z
    return L
def pin(p, d, r=S0, back=0., g=None, up=None): return dict(p=tuple(p), d=tuple(d), r=r, back=back, g=g or PINCH, up=up)
PLG = ((8, 64, 60), (53, 73, 60), (35, 80, 51), (41, 77, 39), (12, 30, 3)); PLO = ((24, 61, 57), (43, 85, 43), (55, 75, 53), (46, 73, 61), (30, 14, -2)); PLT = {PLO: -34., PLG: -42.}      # found by gfit.py / gscore.py: every finger touches, none goes in
def plr(p, d, g=None): return dict(p=tuple(p), d=tuple(V(d).normalized()), r=S0, back=PLB, g=g or PLO, up=None, pl=1)
def G_(q, tl, e): return {'tl_' + q: tl, 'e_' + q: e, 'c_' + q: tl['g'], 'o_' + q: PLT[tl['g']] if tl.get('pl') else OPP}
def mk(base, **kw):
    d = dict(base)
    for q in 'LR':
        if 'h_' + q in kw and 'tl_' + q not in kw: d.pop('tl_' + q, None); d['o_' + q] = 0.
    d.update(kw); return d
def grip(po, P, q, last):
    """turn the hand round the plug until the wrist is straight; stay near the way the hand had before"""
    T = P['tl_' + q]; c, a, u = pinch(q, T); A_ = Matrix((a, u, a.cross(u))).transposed(); R0 = rot2(T['r'][2]).transposed(); d = (R0 @ V(T['d'])).normalized(); p = w2r(T['r'], T['p']); x = d.orthogonal().normalized(); y = d.cross(x); best = None; P['hs_' + q] = 'w'
    for i in range(48):
        an = i * math.pi / 24; w = x * math.cos(an) + y * math.sin(an); R = Matrix((d, w, d.cross(w))).transposed() @ A_.transposed(); f, n = R @ V((1, 0, 0)), R @ V((0, 1, 0)); h = p - R @ c - d * T['back']; P['h_' + q], P['f_' + q], P['p_' + q] = tuple(h), tuple(f), tuple(n); Q, C = po.solve(P); tw = po.twist[q]; far = (C['hand.' + q] - h).length
        k = po.wrist[q] + .5 * max(0, abs(tw) - 50) + 900 * far + (0 if last is None else .22 * (math.degrees(f.angle(last[0])) + math.degrees(n.angle(last[1])))) + 60 * max(0, .10 - h.z) + 32 * max(0, n.z - .1)
        if best is None or k < best[0]: best = (k, tuple(h), tuple(f), tuple(n), po.wrist[q], tw, far)
    P['h_' + q], P['f_' + q], P['p_' + q] = best[1:4]; return best
LOOSE = ((12, 18, 10), (14, 22, 12), (18, 26, 14), (22, 30, 16), (4, 10, 8))
IN = SOCK - SDIR * .045                                                       # plug middle when it is fully in
UPD = V((.36, -.42, .83)).normalized()                                       # his own plug shown to the camera, pins up
kn = dict(sp_L=3., sp_R=3.)
KH = (-.232, -.185, .602); KR = dict(hs_R='w', h_R=KH, f_R=(.10, -.86, -.50), p_R=(.05, .45, -.90), e_R=(-1, .5, .2))          # right hand on the right knee
J_RED, J_BLU, J_YEL = V((.280, -.792, .668)), V((.374, -.728, .652)), V((.452, -.676, .645)); JD = V((.40, -.78, -.48)).normalized()      # where the pliers bite
KNEE = mk(KN, spine=(15, 0, 0), chest=(16, 0, -2), head=(38, 4, -10), shrug_L=(0, 6), shrug_R=(0, 6), **KR, c_R=LOOSE, **G_('L', pin((.40, .14, .66), UPD), (.6, .9, -.6)), **kn)
YW = V((.452, -.660, .668)); WD = V((.62, -.66, -.42)).normalized()                      # the bomb's yellow wire, between thumb and finger
PIN = ((40, 44, 20), (44, 48, 24), (52, 56, 30), (58, 60, 34), (24, 30, 26))
LOW = G_('L', pin((.452, -.225, .515), UPD), (.8, .8, -.5)); PLK = dict(h_R=(-.215, -.215, .625), f_R=(.45, -.80, -.30), p_R=(.55, .30, -.75), e_R=(-1, .5, .2), c_R=PLG, o_R=PLT[PLG], pl_R=1)       # pliers in the fist on the knee
def wk(p, **k): return mk(KNEE, **{**dict(hips_r=(20, 0, -8), spine=(25, 0, -6), chest=(23, 1, -4), shrug_L=(0, 10), shrug_R=(4, 18), look=(tuple(p), -4)), **k, **LOW, **G_('R', plr(p, JD), (-1, .35, -.45))})
W1 = wk(J_RED - JD * .020, chest=(23, 3, -8)); W2 = wk(J_BLU - JD * .045 + V((0, 0, .02)), look=(tuple(J_BLU), 9)); W3 = wk(J_BLU + JD * .004, spine=(27, 0, -4), look=(tuple(J_BLU), 5)); W4 = wk(J_BLU + JD * .004, spine=(26, 0, -4), chest=(20, 1, -2), look=(tuple(J_BLU), -3)); W4['c_R'] = PLG; W4['o_R'] = PLT[PLG]
SAG = mk(KNEE, spine=(16, 0, -4), chest=(16, 0, -2), look=((.44, -.16, .70), 6), shrug_L=(-6, 10), shrug_R=(-6, 10), **PLK, **G_('L', pin((.440, -.09, .665), UPD), (.7, .9, -.6)))
OWN = mk(KNEE, spine=(12, 0, 4), chest=(10, 2, 8), look=((.47, .10, .90), 6), **PLK, **G_('L', pin((.47, .12, .90), (.22, -.28, .93)), (.6, .9, -.8)))
DOOR = mk(OWN, spine=(6, 0, -14), chest=(4, 0, -22), head=(4, -4, -72), shrug_L=(8, 6), shrug_R=(10, 4), **G_('L', pin((.46, .06, .90), (.22, -.28, .93)), (.6, .9, -.8)))
SEEK = mk(KNEE, **KR, spine=(10, 2, 14), chest=(8, 4, 20), head=(16, 8, 52), **G_('L', pin(SOCK - SDIR * .21 + V((-.03, .05, .10)), SDIR + V((0, 0, -.25))), (.6, .8, -.8)))
TAKEN = mk(SEEK, spine=(12, 0, 2), chest=(14, -2, 0), head=(34, -10, -40), shrug_L=(-6, 8), shrug_R=(-6, 8), **G_('L', pin((.46, .15, .70), (.55, .0, .75)), (.6, .9, -.7)))
ASK = mk(KNEE, hips_r=(18, 0, -12), spine=(24, -3, -14), chest=(20, -5, -16), head=(30, -20, -44), shrug_L=(0, 4), shrug_R=(4, 14), **G_('L', pin((.42, .15, .66), UPD), (.15, 1., -1.1)), hs_R='c', h_R=(.03, -.235, .10), f_R=(1, -.12, .22), p_R=(-.1, 1, .1), e_R=(-1, -.2, -.6), c_R=H['flat'])
def fr(v, a=-44): return tuple(rot2(a) @ V(v))                                 # written for the chest that is turned to the bomb
PLEASE = mk(ASK, hips_r=(22, 0, -14), spine=(22, -2, -16), chest=(18, -3, -16), head=(36, -12, -46), hs_R='w', h_R=fr((-.004, -.46, .74)), f_R=fr((.02, -.38, .92)), p_R=fr((1, .02, 0)), e_R=(-1, .2, -.5), c_R=H['flat'], sp_R=1.)
TAP = mk(ASK, hs_R='w', hips_r=(20, 0, -14), spine=(26, 0, -12), chest=(24, 0, -8), head=(36, -20, -42), shrug_R=(4, 20), **H_('R', tool(YW + V((-.02, .04, .085)), V((.58, -.62, -.53)), (-.35, .30, -.90), back=.055), (-1, .25, -.55), ((8, 10, 6), (60, 66, 34), (68, 74, 40), (72, 76, 40), (14, 30, 24)))); TAPD = mk(TAP, **H_('R', tool(YW + V((-.02, .04, .036)), V((.58, -.62, -.53)), (-.35, .30, -.90), back=.055), (-1, .25, -.55), ((14, 14, 8), (60, 66, 34), (68, 74, 40), (72, 76, 40), (14, 30, 24))))
LEAN = mk(ASK, hips_r=(22, 0, -14), spine=(26, 0, -14), chest=(22, -2, -14), head=(36, 14, -42), **KR, c_R=LOOSE)
OH2 = mk(LEAN, spine=(14, 0, -10), chest=(8, 0, -10), head=(20, 0, -42), shrug_L=(12, 4), shrug_R=(12, 4))
OH = mk(KNEE, spine=(4, 0, -10), chest=(2, 0, -10), head=(14, 0, -40), shrug_L=(12, 4), shrug_R=(12, 4), h_R=(-.29, -.36, .66), f_R=(-.1, -.9, .3), p_R=(.2, .3, .9), c_R=H['open'])
TH = mk(KNEE, spine=(9, 0, 0), chest=(8, 0, 0), head=(24, 12, -10), **G_('L', pin((.44, .15, .66), UPD), (.6, .9, -.6)), sp_R=4.); TH2 = mk(TH, head=(2, -10, 18), chest=(4, 0, 4)); TH3 = mk(TH, head=(18, 16, -36), chest=(12, -2, -6)); TH4 = mk(TH, head=(16, -8, 24), chest=(8, 2, 14), shrug_L=(8, 6))
turnL = dict(hips_r=(12, 0, 14), spine=(16, 4, 22), chest=(14, 4, 24), head=(28, 6, 54))
REACH = mk(KNEE, **turnL, **G_('L', pin((.34, .24, .66), (.45, .2, .85)), (1, .5, -.5)), **G_('R', pin(IN, SDIR, back=.05, g=PINCHO), (-1, -.2, -.5)))
HOLD = mk(REACH, **G_('R', pin(IN, SDIR), (-1, -.2, -.5)))
WIG1 = mk(HOLD, chest=(12, 2, 19), **G_('R', pin(IN - SDIR * .006 + V((0, 0, .008)), SDIR + V((0, 0, .10))), (-1, -.2, -.5)))
OUT = mk(HOLD, hips_r=(8, 0, 4), spine=(8, 0, 4), chest=(4, 0, 2), head=(26, 0, 34), **G_('R', pin(IN - SDIR * .24 + V((.02, -.04, .06)), SDIR + V((-.2, -.3, .15))), (-1, .1, -.5)))
PUT = mk(KNEE, hips=(.01, .07, .425), hips_r=(20, 0, -8), spine=(27, 0, -6), chest=(26, 0, -4), head=(46, 0, -22), shrug_R=(-6, 22), **G_('L', pin((.46, .20, .72), (.6, .3, .6)), (.7, .8, -.6)), **G_('R', pin(REST + V((0, 0, .020)), PDIR), (-1, .3, .1)))
AIMP = mk(KNEE, **{**turnL, 'spine': (18, 2, 14), 'chest': (16, 2, 12), 'head': (32, 8, 46)}, **G_('L', pin(IN - SDIR * .085, SDIR), (.6, .9, -.7)))
PUSH = mk(AIMP, hips_r=(16, 0, 10), spine=(21, 2, 16), chest=(19, 2, 15), **G_('L', pin(IN, SDIR), (.6, .9, -.7)))
LET = mk(PUSH, spine=(14, 0, 8), chest=(8, 0, 6), head=(14, 0, 30), **G_('L', pin(IN, SDIR, back=.05, g=PINCHO), (.6, .9, -.7)))
CHG = mk(KNEE, hips=(0, .10, .435), spine=(-2, 0, 2), chest=(-10, 0, 0), head=(-14, 4, 0), shrug_L=(16, -6), shrug_R=(16, -6), h_L=(.27, -.20, .62), f_L=(.1, -.6, -.8), p_L=(-.9, 0, .1), c_L=H['open'], h_R=(-.24, -.24, .62), f_R=(-.1, -.6, -.8), p_R=(.9, 0, .1), c_R=H['open'])
RADIO = mk(KNEE, spine=(6, 0, 12), chest=(4, -2, 14), head=(6, -14, 46), h_L=(.16, -.32, .60), f_L=(-.2, -1, -.2), p_L=(0, .3, -1), c_L=LOOSE)
BLAME = mk(RADIO, spine=(8, 0, -8), chest=(6, 0, -10), head=(26, 0, -44))
SHRG = mk(KNEE, spine=(4, 0, 0), chest=(2, 3, 0), head=(6, 22, 8), shrug_L=(26, 8), shrug_R=(26, 8), h_L=(.38, -.34, .82), f_L=(.60, -.78, .20), p_L=(-.1, .15, 1), e_L=(.6, .5, -1), h_R=(-.38, -.34, .82), f_R=(-.60, -.78, .20), p_R=(.1, .15, 1), e_R=(-.6, .5, -1), c_L=H['open'], c_R=H['open'], sp_L=7., sp_R=7.)
RISE = mk(ST, hips=(0, .03, .74), hips_r=(24, 0, 0), spine=(18, 0, 0), chest=(12, 0, 0), head=(16, 0, 0), h_L=(.24, -.30, .66), h_R=(-.16, -.36, .70), f_R=(.12, -1, -.42), p_R=(0, .40, -1))
UPR = mk(ST, spine=(2, 0, 0), chest=(-2, 0, 0), head=(-2, 0, 6), h_L=(.27, -.05, .84), h_R=(-.27, -.05, .84))
PROUD = mk(ST, hips=(0, -.02, .892), hips_r=(-6, 0, 0), spine=(-7, 0, 0), chest=(-12, 0, 0), head=(-10, -4, 0), shrug_L=(3, -12), shrug_R=(3, -12), h_L=(.205, -.075, 1.045), f_L=(-.55, -.45, -.65), p_L=(-.75, .45, .35), e_L=(1, .45, 0), h_R=(-.205, -.075, 1.045), f_R=(.55, -.45, -.65), p_R=(.75, .45, .35), e_R=(-1, .45, 0), c_L=H['fist'], c_R=H['fist'])
FRZ = mk(PROUD, head=(4, 0, -4), chest=(-3, 0, 0), spine=(-2, 0, 0), shrug_L=(16, 0), shrug_R=(16, 0)); OVER = mk(FRZ, head=(16, 0, -92), chest=(2, 0, -32), spine=(2, 0, -22), hips_r=(0, 0, -10), shrug_L=(6, 0), shrug_R=(4, 0), h_R=(-.29, -.02, .86), f_R=ST['f_R'], p_R=ST['p_R'], e_R=ST['e_R'], c_R=LOOSE)
BACK = mk(ST, spine=(8, 0, -10), chest=(6, 0, -10), head=(20, 0, -52), h_L=(.30, -.14, .90), h_R=(-.30, -.16, .92), c_L=H['open'], c_R=H['open'])
KNOW = mk(KNEE, hips_r=(16, 0, -10), spine=(20, -2, -12), chest=(16, -4, -14), head=(30, -16, -40), h_R=(-.42, -.56, .74), f_R=(-.35, -.80, -.45), p_R=(.2, .3, -.95), c_R=H['flat'], h_L=(.05, -.33, .70), f_L=(-.8, -.5, .1), p_L=(0, .3, -1), c_L=LOOSE)
w2 = lambda x, y, z: tuple(r2w(S2, (x, y, 0)) + V((0, 0, z)))                    # places in front of the second kneel
turn2 = dict(hips_r=(12, 0, 18), spine=(17, 4, 27), chest=(15, 4, 28), head=(28, 6, 56)); KN_L = dict(h_L=(.185, -.150, .485), f_L=(-.12, -.95, -.28), p_L=(-.10, .25, -.95), e_L=(.8, .7, -.1), c_L=LOOSE)
SIT = mk(KNEE, hips_r=(16, 0, -6), spine=(20, 0, -8), chest=(16, 0, -8), head=(32, -4, -22), **KR, c_R=LOOSE, **KN_L)
SHOW = dict(G_('R', pin(w2(-.085, -.43, .80), (.45, -.35, .82), S2), (-1, .6, -.7)))
TAKE = mk(KNEE, hips=(.01, .07, .425), hips_r=(20, 0, -8), spine=(26, 0, -8), chest=(22, 0, -6), head=(44, 0, -14), shrug_R=(-6, 22), **G_('R', pin(REST + V((0, 0, .002)), GDIR, S2), (-1, .3, .1)), **KN_L)
LOOKP = mk(KNEE, hips_r=(10, 0, -4), spine=(12, 0, -4), chest=(12, 2, -4), head=(38, 8, -8), shrug_R=(-2, 10), **KN_L, **SHOW); LOOKB = mk(LOOKP, head=(32, -12, -28), chest=(14, 0, -8), spine=(14, 0, -6))
L_AT = mk(LOOKB, hips_r=(14, 0, 14), spine=(20, 2, 24), chest=(18, 2, 22), head=(30, 6, 50), **G_('L', pin(IN, SDIR, S2), (.6, .9, -.7)), **G_('R', pin(w2(-.04, -.44, .74), (.55, .05, .75), S2), (-1, .5, -.7)))
L_PRE = mk(L_AT, **G_('L', pin(IN, SDIR, S2, back=.012, g=PINCHO), (.6, .9, -.7)))
L_OFF = mk(L_AT, hips_r=(10, 0, 8), spine=(12, 0, 8), chest=(8, 0, 6), head=(30, 0, 40), **G_('L', pin(IN - SDIR * .20 + V((-.06, .08, .0)), SDIR + V((-.1, .3, -.3)), S2), (.7, .9, -.6))); L_DROP = mk(L_OFF, head=(32, 4, 50), h_L=(.40, -.06, .60), f_L=(.45, -.85, -.35), p_L=(-.35, .1, -.9), e_L=(.8, .8, -.3), c_L=H['open'])
R_AIM = mk(L_DROP, **{**turn2, 'chest': (13, 2, 20)}, **KN_L, **G_('R', pin(IN - SDIR * .085, SDIR, S2), (-1, -.2, -.5))); R_IN = mk(R_AIM, spine=(21, 4, 31), chest=(18, 4, 30), **G_('R', pin(IN, SDIR, S2), (-1, -.2, -.5)))
R_LET = mk(R_IN, spine=(10, 0, 12), chest=(8, 0, 10), **G_('R', pin(IN, SDIR, S2, back=.05, g=PINCHO), (-1, -.2, -.5)))
# "take your time": the left hand pats the crate beside the bomb twice, like a friend, and stays there; the right hand rests on the knee
PT = lambda z, tip: dict(h_L=tuple(w2r(S2, (.468, -.352, CTOP + z))), f_L=tuple(rot2(S2[2]).transposed() @ V((.18, -.95, tip))), p_L=(0, -.05, -1), e_L=(.9, .5, .1), c_L=((2, 6, 4), (2, 6, 4), (3, 7, 5), (5, 8, 6), (0, 6, 5)))
EASY = mk(KNEE, hips_r=(18, 0, 0), spine=(22, 0, 0), chest=(18, 0, -2), look=((.40, -.70, .55), 9), shrug_L=(2, 10), **KR, c_R=LOOSE, **PT(.063, -.08)); EASYU = mk(EASY, chest=(16, 0, -2), look=((.40, -.70, .55), 11), **PT(.105, .10)); RESTR = mk(EASY, look=((.40, -.70, .50), 6))
PROUD2 = mk(PROUD, head=(-6, -4, 8)); FRZ2 = mk(PROUD2, head=(6, 0, 4), chest=(-3, 0, 0), spine=(-2, 0, 0), shrug_L=(16, 0), shrug_R=(16, 0)); OVER2 = mk(FRZ2, head=(14, 0, 84), chest=(2, 0, 28), spine=(2, 0, 20), hips_r=(0, 0, 8), shrug_L=(4, 0), shrug_R=(4, 0))
def E_(P):
    """written for the old place (0, 0, yaw 80): the same thing in the world from the new one"""
    P = dict(P); R = rot2(18)
    for k, a in (('hips_r', 4), ('spine', 6), ('chest', 8), ('head', 18)): v = P[k]; P[k] = (v[0], v[1], v[2] + a)
    for q in 'LR':
        if 'h_' + q in P and P['h_' + q] == KH or P.get('pl_' + q): continue
        P['e_' + q] = tuple(R @ V(P['e_' + q]))
        if 'tl_' + q not in P and P['hs_' + q] == 'w': P['h_' + q] = tuple(w2r(S0, r2w((0, 0, 80), P['h_' + q]))); P['f_' + q], P['p_' + q] = tuple(R @ V(P['f_' + q])), tuple(R @ V(P['p_' + q]))
    return P
#        start, ramp, pose
POSES = [(-1, .1, W1), (.42, .42, W2), (1.00, .30, W3), (1.62, .25, W4), (2.12, .42, SAG), (2.62, .50, OWN), (4.10, .30, DOOR), (5.45, .45, SEEK), (7.35, .35, TAKEN), (8.45, .50, ASK), (9.42, .38, PLEASE), (10.30, .40, ASK), (11.30, .30, LEAN), (12.35, .24, OH2), (13.35, .55, TH), (14.20, .35, TH2), (14.85, .35, TH3), (15.45, .28, TH4),
         (16.05, .42, REACH), (16.50, .20, HOLD), (16.78, .12, WIG1), (16.92, .12, HOLD), (17.04, .16, OUT), (17.26, .58, PUT), (18.06, .32, AIMP), (18.50, .24, PUSH), (19.05, .22, LET), (19.22, .45, CHG), (20.05, .38, RADIO), (21.65, .30, BLAME), (22.62, .26, SHRG), (23.22, .30, mk(KNEE, **KR, h_L=(.24, -.20, .62), f_L=(-.1, -.8, -.6), p_L=(-.6, .1, -.7), e_L=(.8, .7, -.3), c_L=LOOSE)), (24.42, .30, PROUD2),
         (29.62, .16, FRZ2), (29.80, .30, OVER2), (30.55, .20, SIT), (31.92, .40, TAKE), (32.72, .24, LOOKP), (32.80, .32, L_PRE), (33.14, .14, L_AT), (33.36, .14, L_OFF), (33.52, .22, L_DROP), (33.58, .34, R_AIM), (34.10, .20, R_IN), (34.66, .20, R_LET), (34.84, .40, EASYU), (35.20, .16, EASY), (35.42, .20, EASYU), (35.66, .16, EASY), (36.10, .50, RESTR)]
NEWP = [id(p) for p in (W1, W2, W3, W4, SAG)]; POSES = [(t, d, E_(p) if t < 23.3 and id(p) not in NEWP else p) for t, d, p in POSES]
SPR = dict(hips=(1.9, .92), hips_r=(1.7, .85), spine=(1.9, .78), chest=(2.1, .72), head=(2.6, .66), shrug=(2.3, .7), h=(2.7, .90), f=(2.7, .92), p=(2.7, .92), e=(1.8, 1.), c=(3.4, .9), sp=(3., 1.))
SPR['o'] = (3., 1.)
LEAD = dict(head=-.15, chest=.0, spine=.03, hips=.02, hips_r=.0, h=.05, f=.05, p=.05, c=.06)
FOOTK = ('a_L', 'a_R', 'k_L', 'k_R', 'ft_L', 'ft_R', 'toe_L', 'toe_R')
# ------------------------------------------------------------------ feet: (start, end, x, y, ankle z, yaw, pitch, toe) in the world
def kfoot(q, r=S0): return (*r2w(r, KN['a_' + q])[:2], KN['a_' + q][2], r[2] + KN['ft_' + q][2], KN['ft_' + q][0], KN['toe_' + q])
def stand(r, q, w=.112, out=9, fwd=0.): s = 1 if q == 'L' else -1; p = r2w(r, (w * s, .015 - fwd, 0)); return (p.x, p.y, .102, r[2] + out * s, 0, 0)
FEET = {q: [(0, 0, *kfoot(q)), (T_A, T_A, *stand(RP, q, .165, 13)), (T_C, T_C, *kfoot(q, S2))] for q in 'LR'}
def foot(q, t):
    K = FEET[q]; i = max(j for j in range(len(K)) if K[j][0] <= t); B = K[i][2:]
    if i and t < K[i][1]:
        A = K[i - 1][2:]; u = lin(t, K[i][0], K[i][1]); e = u * u * (3 - 2 * u); d = math.hypot(B[0] - A[0], B[1] - A[1]); v = [a + (b - a) * e for a, b in zip(A, B)]; v[2] += (.045 + .11 * min(d, .8)) * math.sin(math.pi * u ** .85); fwd = (B[0] - A[0]) * math.sin(rad(B[3])) - (B[1] - A[1]) * math.cos(rad(B[3])); s = 1 if fwd > 0 else -.45
        if A[4] < 5 and B[4] < 5: v[4] += s * (34 * math.sin(math.pi * min(u / .55, 1)) * (1 - u) - 20 * math.sin(math.pi * max(u - .5, 0) / .5) * .8)
        return v
    v = list(B)
    if i + 1 < len(K) and v[4] < 5:                                            # the heel comes up before the foot leaves the floor
        h = ss(t, K[i + 1][0] - .20, K[i + 1][0]) * 20; v[4] += h; v[2] += .125 * math.sin(rad(h)); v[5] += h
    return v
def moving(t):
    for q in 'LR':
        for k in FEET[q][1:]:
            if k[0] <= t <= k[1]: return q, lin(t, k[0], k[1])
    return None, 0
# ------------------------------------------------------------------ springs
def flat(v): return np.array(v, float).ravel()
def shape(v, like):
    i = 0
    def take(l):
        nonlocal i
        if isinstance(l, tuple): return tuple(take(q) for q in l)
        i += 1; return float(v[i - 1])
    return take(like)
R_ = {}
def play(po):
    """all channels for all frames; hands written in chest or head space are turned into places in robot space first"""
    L = []
    lastg = dict(L=None, R=None)
    for t, d, P in POSES:
        P = dict(P); po.last = {}; lk = P.pop('look', None)
        if lk:
            for _ in range(3): Q, C = po.solve(P); r_ = root(max(t, 0)); v = w2r(r_, lk[0]) - (C['head'] + Q['head'] @ V((0, -.06, .09))); P['head'] = (min(math.degrees(math.atan2(-v.z, math.hypot(v.x, v.y))) * .86, 58), lk[1], max(-80, min(80, math.degrees(math.atan2(v.x, -v.y)))))
        for q in 'LR':
            if 'tl_' + q in P:
                b = grip(po, P, q, lastg[q]); lastg[q] = (V(b[2]), V(b[3]))
                if b[4] > 62 or b[6] > .004: print('grip', q, t, 'wrist %.0f twist %.0f misses by %.0f mm' % (b[4], b[5], b[6] * 1000))
            else: lastg[q] = None
        for q in 'LR': P.pop('tl_' + q, None)
        Q, C = po.solve(P)
        for q in 'LR':
            sp = P['hs_' + q]
            if sp != 'w': F, O = {'h': (Q['head'], po.hc), 'c': (Q['chest'], C['chest'])}[sp]; P['h_' + q] = tuple(O + F @ V(P['h_' + q])); P['f_' + q] = tuple(F @ V(P['f_' + q])); P['p_' + q] = tuple(F @ V(P['p_' + q])); P['hs_' + q] = 'w'
            P['f_' + q] = tuple(V(P['f_' + q]).normalized()); P['p_' + q] = tuple(V(P['p_' + q]).normalized()); P['e_' + q] = tuple(V(P['e_' + q]).normalized())
        L.append((t, d, P))
    sub = 12; dt = 1 / FPS / sub; B = L[0][2]; R_.clear(); R_['base'] = B
    for k, v0 in B.items():
        if isinstance(v0, str) or k in FOOTK or k not in ST: continue
        g = k.split('_')[0] if k != 'hips_r' else k; fr, z = SPR[g]; ev = []; last = flat(v0)
        for t, d, P in L[1:]:
            a = flat(P[k])
            if np.abs(a - last).max() > 1e-6: ev.append((t + LEAD.get(g, 0), a, d, last)); last = a
        x = flat(v0); v = np.zeros_like(x); w = 2 * math.pi * fr; out = []
        for i in range((NF + 2) * sub):
            t = i * dt
            if i % sub == 0: out.append(x.copy())
            tg = flat(v0).copy()
            for t1, a, d, p in ev:
                if t < t1: break
                u = min(1, (t - t1) / d); u = u * u * (3 - 2 * u); tg = tg + (a - p) * u
                if g == 'h' and u < 1: tg[2] += min(np.linalg.norm(a - p), .5) * .16 * math.sin(math.pi * u)      # hands travel on arcs
            v += (w * w * (tg - x) - 2 * z * w * v) * dt; x = x + v * dt
        R_[k] = (out, v0)
LIFE = {}
def life(t):
    """the small restless movements of a real man at rest (recording), added to back and head"""
    if not LIFE:
        import crew4; m = crew4.Mocap(); R, _ = m.clip('m_crouch_idle')
        def vec(k):
            Q = R[:, m.ix[k]]; M = Q.mean(0); u, _s, vt = np.linalg.svd(M); D = np.einsum('nij,kj->nik', Q, u @ vt); return np.degrees(np.stack((D[:, 2, 1] - D[:, 1, 2], D[:, 0, 2] - D[:, 2, 0], D[:, 1, 0] - D[:, 0, 1]), 1) / 2)
        c, s, h = vec('chest'), vec('spine2'), vec('head'); LIFE.update(spine=s * 1.15, chest=(c - s) * 1.8, head=h * 1.4)
    n = len(LIFE['head']) - 1; x = (t * 30) % (2 * n); x = 2 * n - x if x > n else x; i = min(int(x), n - 1); u = x - i; return {k: v[i] * (1 - u) + v[i + 1] * u for k, v in LIFE.items()}
def P(t):
    i = min(max(t * FPS, 0), NF); j = int(i); u = i - j; o = dict(R_['base'])
    for k, r in R_.items():
        if k != 'base': o[k] = shape(r[0][j] * (1 - u) + r[0][min(j + 1, NF + 1)] * u, r[1])
    r = root(t); st = ss(o['hips'][2], .60, .84)
    for k_, v_ in life(t).items(): o[k_] = tuple(a + float(b) for a, b in zip(o[k_], v_))
    b = math.sin(t * 2.4); c = o['chest']; o['chest'] = (c[0] + 1.1 * b, c[1] + .7 * math.sin(t * 1.3), c[2]); h = o['head']; o['head'] = (h[0] + .9 * math.sin(t * 2.1 + 1), h[1] + 1.2 * math.sin(t * 1.7), h[2] + 1.2 * math.sin(t * 1.1))
    sh = math.exp(-5 * max(t - 19.05, 0)) * (19.05 < t < 20.4)                 # the first current runs through him
    if sh: k = 3.2 * sh * math.sin(t * 95); o['head'] = tuple(a + k * m for a, m in zip(o['head'], (1, .8, .6))); o['chest'] = tuple(a + .7 * k * m for a, m in zip(o['chest'], (1, -.6, .5)))
    for q, s in (('L', 1), ('R', -1)):
        x, y, z, yaw, pi_, toe = foot(q, t); a = w2r(r, (x, y, z)); o['a_' + q] = tuple(a); o['ft_' + q] = (pi_, 0, yaw - r[2]); o['toe_' + q] = toe; dn = ss(pi_, 25, 60)
        n = KN['k_' + q] if t < T_A or t > T_C else ST['k_' + q]; m = ST['k_' + q]; k = 1 - st; o['k_' + q] = tuple(a_ * k + b_ * (1 - k) for a_, b_ in zip(KN['k_' + q], m))
    return o
