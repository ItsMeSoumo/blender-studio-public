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
S0, S1, RP, S2 = (0, 0, 80), (.42, -.07, 80), (.44, -.05, 106), (.02, -.03, 62)      # kneeling; risen over the front foot; proud in front; kneeling again, turned more to the bomb
EDGE = V((.318, -.452, CTOP + .035))                                       # where his right hand leans on the crate on the way down
def rot2(a): a = rad(a); return Matrix(((math.cos(a), -math.sin(a), 0), (math.sin(a), math.cos(a), 0), (0, 0, 1)))
def w2r(r, p): return rot2(r[2]).transposed() @ (V(p) - V((r[0], r[1], 0)))
def r2w(r, p): return rot2(r[2]) @ V(p) + V((r[0], r[1], 0))
ROOT = [(0, *S0), (23.45, *S0), (24.15, *S1), (24.45, *S1), (25.05, *RP), (30.26, *RP), (30.66, .41, -.11, 76), (31.36, *S2), (60, *S2)]
def root(t): return pchip(ROOT, t)
# ------------------------------------------------------------------ a hand round a plug: wrist, fingers, palm in robot space
AX, UP = .088, .030
def tool(p, d, palm, r=S0, back=0.):
    """p = middle of the plug, d = way of its pins, palm = side the palm looks to (world)"""
    d = V(d).normalized(); n = V(palm); n = (n - d * n.dot(d)).normalized(); w = V(p) - d * (AX + back) - n * UP; R = rot2(r[2]).transposed(); return tuple(w2r(r, w)), tuple(R @ d), tuple(R @ n)
def H_(q, tl, e, c): return {'h_' + q: tl[0], 'f_' + q: tl[1], 'p_' + q: tl[2], 'e_' + q: e, 'c_' + q: c}
mk, H, KN, ST = PO.mk, PO.HAND, PO.KNEEL, PO.STAND
GRIP = ((30, 42, 24), (32, 46, 26), (36, 50, 28), (40, 52, 30), (20, 30, 24)); LOOSE = ((12, 18, 10), (14, 22, 12), (18, 26, 14), (22, 30, 16), (4, 10, 8))
IN = SOCK - SDIR * .052                                                       # plug middle when it is fully in
RT = V((-.50, .57, -.65)); LT = V((.50, -.57, -.65))                          # palm sides
kn = dict(sp_L=3., sp_R=3.)
KNEE = mk(KN, spine=(15, 0, 0), chest=(16, 0, -2), head=(38, 4, -10), shrug_L=(0, 6), shrug_R=(0, 6), hs_R='w', h_R=(-.140, -.290, .592), f_R=(.12, -1, -.42), p_R=(0, .40, -1), e_R=(-1, .5, .2), c_R=LOOSE, h_L=(.255, -.215, .585), f_L=(-.12, -.66, -.74), p_L=(-.95, .10, .05), e_L=(.45, 1., -.2), c_L=GRIP, **kn)
YW = V((.452, -.660, .668)); WD = V((.62, -.66, -.42)).normalized()                      # the bomb's yellow wire, between thumb and finger
PIN = ((40, 44, 20), (44, 48, 24), (52, 56, 30), (58, 60, 34), (24, 30, 26))
WORK = mk(KNEE, hips_r=(22, 0, -14), spine=(28, 0, -12), chest=(24, 2, -8), head=(44, 4, -40), shrug_R=(4, 22), h_L=(.16, -.40, .60), f_L=(-.3, -.9, -.2), p_L=(-.5, .2, -.8), **H_('R', tool(YW, WD, (-.30, .25, -.92), back=.045), (-1, .25, -.55), PIN)); WORK2 = mk(WORK, chest=(26, 0, -6), head=(43, 0, -48), **H_('R', tool(YW + V((.012, .02, .03)), WD, (-.30, .25, -.92), back=.045), (-1, .25, -.55), PIN))
SAG = mk(WORK, spine=(27, 0, -10), chest=(27, 0, -10), head=(62, 6, -16), shrug_L=(-10, 10), shrug_R=(-10, 10), h_R=(-.34, -.50, .66), f_R=(-.2, -.75, -.62), p_R=(.2, .2, -.9), c_R=LOOSE)
OWN = mk(KNEE, spine=(12, 0, 4), chest=(10, 2, 8), head=(34, 6, 20), h_L=(.27, -.44, .86), f_L=(-.30, -.62, .72), p_L=(-.75, .5, .1))
DOOR = mk(OWN, spine=(6, 0, -14), chest=(4, 0, -22), head=(4, -4, -72), shrug_L=(8, 6), shrug_R=(10, 4), h_L=(.12, -.42, .90))
SEEK = mk(KNEE, spine=(10, 2, 14), chest=(8, 4, 20), head=(16, 8, 52), h_R=(-.120, -.310, .590), **H_('L', tool(SOCK - SDIR * .21 + V((-.03, .05, .10)), SDIR + V((0, 0, -.25)), LT), (.6, .8, -.8), GRIP))
TAKEN = mk(SEEK, spine=(12, 0, 2), chest=(14, -2, 0), head=(34, -10, -40), shrug_L=(-6, 8), shrug_R=(-6, 8), h_L=(.24, -.40, .66), f_L=(.1, -.9, -.2), p_L=(-.8, .1, -.4))
ASK = mk(KNEE, hips_r=(18, 0, -12), spine=(24, -3, -14), chest=(20, -5, -16), head=(30, -20, -44), shrug_L=(2, 10), shrug_R=(4, 14), h_L=(.235, -.285, .580), hs_R='c', h_R=(.03, -.235, .10), f_R=(1, -.12, .22), p_R=(-.1, 1, .1), e_R=(-1, -.2, -.6), c_R=H['flat'])
def fr(v, a=-44): return tuple(rot2(a) @ V(v))                                 # written for the chest that is turned to the bomb
PLEASE = mk(ASK, hips_r=(22, 0, -14), spine=(22, -2, -16), chest=(18, -3, -16), head=(36, -12, -46), hs_R='w', h_R=fr((-.036, -.46, .74)), f_R=fr((.02, -.38, .92)), p_R=fr((1, .02, 0)), e_R=(-1, .2, -.5), c_R=H['flat'], hs_L='w', h_L=fr((.036, -.46, .74)), f_L=fr((-.02, -.38, .92)), p_L=fr((-1, .02, 0)), e_L=(.8, -.4, -.6), c_L=H['flat'], sp_L=1., sp_R=1.)
TAP = mk(ASK, hs_R='w', hips_r=(20, 0, -14), spine=(26, 0, -12), chest=(24, 0, -8), head=(36, -20, -42), shrug_R=(4, 20), **H_('R', tool(YW + V((-.02, .04, .085)), V((.58, -.62, -.53)), (-.35, .30, -.90), back=.055), (-1, .25, -.55), ((8, 10, 6), (60, 66, 34), (68, 74, 40), (72, 76, 40), (14, 30, 24)))); TAPD = mk(TAP, **H_('R', tool(YW + V((-.02, .04, .036)), V((.58, -.62, -.53)), (-.35, .30, -.90), back=.055), (-1, .25, -.55), ((14, 14, 8), (60, 66, 34), (68, 74, 40), (72, 76, 40), (14, 30, 24))))
OH = mk(KNEE, spine=(4, 0, -10), chest=(2, 0, -10), head=(14, 0, -40), shrug_L=(12, 4), shrug_R=(12, 4), h_R=(-.29, -.36, .66), f_R=(-.1, -.9, .3), p_R=(.2, .3, .9), c_R=H['open'])
TH = mk(KN, head=(24, 12, -10), h_L=(.20, -.36, .62), e_L=(1., .4, -.15), sp_R=4.); TH2 = mk(TH, head=(2, -10, 18), chest=(4, 0, 4)); TH3 = mk(TH, head=(18, 16, -36), chest=(12, -2, -6)); TH4 = mk(TH, head=(16, -8, 24), chest=(8, 2, 14), shrug_L=(8, 6))
turnL = dict(hips_r=(12, 0, 14), spine=(16, 4, 22), chest=(14, 4, 24), head=(28, 6, 54))
REACH = mk(KNEE, **turnL, h_L=(.30, -.22, .60), f_L=(.2, -1, -.1), p_L=(-1, 0, 0), e_L=(1, .5, -.3), **{k: v for k, v in H_('R', tool(SOCK - SDIR * .05, SDIR, RT, back=.05), (-1, -.2, -.7), LOOSE).items()})
HOLD = mk(REACH, **H_('R', tool(IN, SDIR, RT), (-1, -.2, -.7), GRIP))
WIG1 = mk(HOLD, chest=(12, 2, 19), **H_('R', tool(IN - SDIR * .006 + V((0, 0, .008)), SDIR + V((0, 0, .10)), RT), (-1, -.2, -.7), GRIP))
OUT = mk(HOLD, hips_r=(8, 0, 4), spine=(8, 0, 4), chest=(4, 0, 2), head=(26, 0, 34), **H_('R', tool(IN - SDIR * .24 + V((.02, -.04, .06)), SDIR + V((-.2, -.3, .15)), RT), (-1, .1, -.5), GRIP))
PUT = mk(KNEE, hips=(.01, .06, .44), hips_r=(20, 0, -8), spine=(27, 0, -6), chest=(26, 0, -4), head=(46, 0, -22), shrug_R=(-6, 22), h_L=(.30, -.40, .70), f_L=(.4, -.85, .1), p_L=(-.8, -.3, -.4), **H_('R', tool(REST + V((0, 0, .022)), PDIR, (.3, -.6, -1)), (-1, .3, -.2), GRIP))
AIMP = mk(KNEE, **{**turnL, 'spine': (18, 2, 14), 'chest': (16, 2, 12), 'head': (32, 8, 46)}, h_R=(-.16, -.34, .62), **H_('L', tool(IN - SDIR * .085, SDIR, LT), (.45, .9, -1.), GRIP))
PUSH = mk(AIMP, hips_r=(16, 0, 10), spine=(21, 2, 16), chest=(19, 2, 15), **H_('L', tool(IN, SDIR, LT), (.45, .9, -1.), GRIP))
LET = mk(PUSH, spine=(14, 0, 8), chest=(8, 0, 6), head=(14, 0, 30), **H_('L', tool(IN - SDIR * .05 + V((0, 0, .02)), SDIR, LT, back=.05), (.45, .9, -1.), LOOSE))
CHG = mk(KNEE, hips=(0, .10, .47), spine=(-2, 0, 2), chest=(-10, 0, 0), head=(-14, 4, 0), shrug_L=(16, -6), shrug_R=(16, -6), h_L=(.27, -.20, .62), f_L=(.1, -.6, -.8), p_L=(-.9, 0, .1), c_L=H['open'], h_R=(-.24, -.24, .62), f_R=(-.1, -.6, -.8), p_R=(.9, 0, .1), c_R=H['open'])
RADIO = mk(KNEE, spine=(6, 0, 12), chest=(4, -2, 14), head=(6, -14, 46), h_L=(.16, -.32, .60), f_L=(-.2, -1, -.2), p_L=(0, .3, -1), c_L=LOOSE)
BLAME = mk(RADIO, spine=(8, 0, -8), chest=(6, 0, -10), head=(26, 0, -44))
SHRG = mk(KNEE, spine=(4, 0, 0), chest=(2, 3, 0), head=(6, 22, 8), shrug_L=(26, 8), shrug_R=(26, 8), h_L=(.38, -.34, .82), f_L=(.60, -.78, .20), p_L=(-.1, .15, 1), e_L=(.6, .5, -1), h_R=(-.38, -.34, .82), f_R=(-.60, -.78, .20), p_R=(.1, .15, 1), e_R=(-.6, .5, -1), c_L=H['open'], c_R=H['open'], sp_L=7., sp_R=7.)
RISE = mk(ST, hips=(0, .03, .74), hips_r=(24, 0, 0), spine=(18, 0, 0), chest=(12, 0, 0), head=(16, 0, 0), h_L=(.24, -.30, .66), h_R=(-.16, -.36, .70), f_R=(.12, -1, -.42), p_R=(0, .40, -1))
UPR = mk(ST, spine=(2, 0, 0), chest=(-2, 0, 0), head=(-2, 0, 6), h_L=(.27, -.05, .84), h_R=(-.27, -.05, .84))
PROUD = mk(ST, hips=(0, -.02, .892), hips_r=(-6, 0, 0), spine=(-7, 0, 0), chest=(-12, 0, 0), head=(-10, -4, 0), shrug_L=(3, -12), shrug_R=(3, -12), h_L=(.205, -.075, 1.045), f_L=(-.55, -.45, -.65), p_L=(-.75, .45, .35), e_L=(1, .45, 0), h_R=(-.205, -.075, 1.045), f_R=(.55, -.45, -.65), p_R=(.75, .45, .35), e_R=(-1, .45, 0), c_L=H['fist'], c_R=H['fist'])
FRZ = mk(PROUD, head=(4, 0, -4), chest=(-3, 0, 0), spine=(-2, 0, 0), shrug_L=(16, 0), shrug_R=(16, 0)); OVER = mk(FRZ, head=(16, 0, -92), chest=(2, 0, -32), spine=(2, 0, -22), hips_r=(0, 0, -10), shrug_L=(6, 0), shrug_R=(4, 0), h_R=(-.29, -.02, .86), f_R=ST['f_R'], p_R=ST['p_R'], e_R=ST['e_R'], c_R=LOOSE)
BACK = mk(ST, spine=(8, 0, -10), chest=(6, 0, -10), head=(20, 0, -52), h_L=(.30, -.14, .90), h_R=(-.30, -.16, .92), c_L=H['open'], c_R=H['open'])
KNOW = mk(KNEE, hips_r=(16, 0, -10), spine=(20, -2, -12), chest=(16, -4, -14), head=(30, -16, -40), h_R=(-.42, -.56, .74), f_R=(-.35, -.80, -.45), p_R=(.2, .3, -.95), c_R=H['flat'], h_L=(.05, -.33, .70), f_L=(-.8, -.5, .1), p_L=(0, .3, -1), c_L=LOOSE)
CUP = dict(hs_R='w', h_R=(-.145, -.365, .665), f_R=(.62, -.76, .10), p_R=(.20, .02, .98), e_R=(-1, .55, -.75), c_R=((26, 34, 20), (28, 38, 22), (32, 42, 24), (36, 44, 26), (10, 22, 16)))
T2 = lambda p, d, palm, back=0.: tool(p, d, palm, S2, back)
turn2 = dict(hips_r=(12, 0, 18), spine=(17, 4, 27), chest=(15, 4, 28), head=(28, 6, 56))
TURN = mk(ST, hips=(0, .01, .868), hips_r=(6, 0, -8), spine=(7, 0, -10), chest=(8, 0, -14), head=(24, -4, -34), shrug_L=(4, 4), shrug_R=(2, 6), h_L=(.30, -.16, .88), h_R=(-.29, -.22, .90), c_L=LOOSE, c_R=LOOSE)
SINK = mk(ST, hips=(0, .02, .69), hips_r=(26, 0, -6), spine=(20, 0, -8), chest=(14, 0, -8), head=(16, -4, -20), shrug_R=(8, 12), h_L=(.25, -.27, .66), f_L=(-.1, -.8, -.6), p_L=(-.5, .1, -.8), c_L=LOOSE, h_R=tuple(w2r(S2, EDGE)), f_R=(.25, -.95, -.10), p_R=(0, .10, -1), e_R=(-1, .5, .1), c_R=((14, 18, 12), (10, 14, 10), (12, 16, 10), (16, 20, 12), (4, 8, 6)))
DOWN = mk(KNEE, hips=(0, .05, .435), hips_r=(24, 0, -4), spine=(25, 0, -4), chest=(20, 0, -4), head=(34, -2, -14), shrug_R=(10, 12), h_L=(.235, -.255, .60), f_L=(-.12, -.75, -.6), p_L=(-.6, .1, -.7), c_L=LOOSE, **{k: SINK[k] for k in ('h_R', 'f_R', 'p_R', 'e_R', 'c_R')})
LOOKP = mk(KNEE, hips_r=(12, 0, -4), spine=(16, 0, -4), chest=(17, 2, -4), head=(44, 6, -10), shrug_L=(-4, 8), shrug_R=(-4, 10), h_L=(.130, -.345, .605), f_L=(-.55, -.82, .05), p_L=(-.15, .15, .97), e_L=(1, .5, -.8), c_L=LOOSE, **CUP); LOOKB = mk(LOOKP, head=(32, -14, -26), chest=(18, 0, -8), spine=(18, 0, -6))
L_AT = mk(PUSH, hips_r=(14, 0, 14), spine=(20, 2, 24), chest=(18, 2, 22), head=(30, 6, 50), **{**CUP, 'h_R': (-.02, -.40, .64)}, **H_('L', T2(IN, SDIR, LT), (.45, .9, -1.), GRIP))
L_OFF = mk(L_AT, hips_r=(10, 0, 8), spine=(12, 0, 8), chest=(8, 0, 6), head=(30, 0, 40), **H_('L', T2(IN - SDIR * .20 + V((-.10, .10, -.02)), SDIR + V((-.2, .5, -.3)), LT), (.6, .9, -.6), GRIP)); L_DROP = mk(L_OFF, head=(32, 4, 50), h_L=(.46, -.10, .56), f_L=(.4, -.8, -.4), p_L=(-.7, .2, -.6), c_L=H['open'])
TAKE = mk(PUT, h_L=(.235, -.255, .60), f_L=(-.12, -.75, -.6), p_L=(-.6, .1, -.7), c_L=LOOSE, head=(46, 0, -12), **H_('R', T2(REST + V((0, 0, .004)), GDIR, (.15, -.3, -1)), (-1, .3, -.1), GRIP))
R_AIM = mk(HOLD, **{**turn2, 'chest': (13, 2, 20)}, h_L=(.42, -.12, .54), f_L=(.4, -.8, -.4), p_L=(-.7, .2, -.6), c_L=LOOSE, **H_('R', T2(IN - SDIR * .085, SDIR, RT), (-1, -.2, -.7), GRIP)); R_IN = mk(R_AIM, spine=(21, 4, 31), chest=(18, 4, 30), h_L=(.36, -.20, .54), **H_('R', T2(IN, SDIR, RT), (-1, -.2, -.7), GRIP))
R_LET = mk(R_IN, spine=(10, 0, 12), chest=(8, 0, 10), **H_('R', T2(IN - SDIR * .06, SDIR, RT, back=.05), (-1, -.2, -.7), LOOSE))
TIME = mk(ASK, hips_r=(20, 0, -6), spine=(20, -2, -8), chest=(16, -4, -8), head=(26, -16, -30), hs_R='w', h_R=(-.50, -.50, .66), f_R=(-.45, -.88, .02), p_R=(.1, .05, 1), e_R=(-1, .3, -.5), c_R=H['open'], hs_L='c', h_L=(-.02, -.235, .08), f_L=(-1, -.12, .22), p_L=(.1, 1, .1), e_L=(1, -.2, -.6), c_L=H['flat'])
#        start, ramp, pose
POSES = [(-1, .1, WORK), (.55, .30, WORK2), (1.00, .30, WORK), (1.45, .55, SAG), (2.45, .22, KNEE), (2.75, .45, OWN), (4.10, .26, DOOR), (5.45, .42, SEEK), (7.35, .35, TAKEN), (8.45, .50, ASK), (9.42, .38, PLEASE), (10.30, .40, ASK), (10.78, .22, TAP), (11.02, .10, TAPD), (11.14, .12, TAP), (11.30, .10, TAPD), (11.42, .14, TAP), (12.35, .20, OH), (13.35, .55, TH), (14.20, .35, TH2), (14.85, .35, TH3), (15.45, .28, TH4),
         (16.05, .42, REACH), (16.50, .20, HOLD), (16.78, .12, WIG1), (16.92, .12, HOLD), (17.04, .16, OUT), (17.26, .58, PUT), (18.06, .32, AIMP), (18.50, .24, PUSH), (19.05, .22, LET), (19.22, .45, CHG), (20.05, .38, RADIO), (21.65, .30, BLAME), (22.62, .26, SHRG), (23.25, .30, KNEE), (23.50, .35, RISE), (23.85, .45, UPR), (25.05, .55, PROUD),
         (29.62, .14, FRZ), (30.08, .34, OVER), (30.34, .34, TURN), (30.66, .40, SINK), (31.10, .40, DOWN), (31.62, .30, TAKE), (32.14, .44, LOOKP), (32.52, .26, LOOKB), (32.80, .32, L_AT), (33.36, .14, L_OFF), (33.52, .22, L_DROP), (33.58, .34, R_AIM), (34.10, .20, R_IN), (34.66, .20, R_LET), (34.88, .45, TIME), (35.50, .25, mk(TIME, head=(38, -16, -30))), (35.85, .30, TIME)]
SPR = dict(hips=(1.9, .92), hips_r=(1.7, .85), spine=(1.9, .78), chest=(2.1, .72), head=(2.6, .66), shrug=(2.3, .7), h=(2.7, .90), f=(2.7, .92), p=(2.7, .92), e=(1.8, 1.), c=(3.4, .9), sp=(3., 1.))
LEAD = dict(head=-.15, chest=.0, spine=.03, hips=.02, hips_r=.0, h=.05, f=.05, p=.05, c=.06)
FOOTK = ('a_L', 'a_R', 'k_L', 'k_R', 'ft_L', 'ft_R', 'toe_L', 'toe_R')
# ------------------------------------------------------------------ feet: (start, end, x, y, ankle z, yaw, pitch, toe) in the world
def kfoot(q, r=S0): return (*r2w(r, KN['a_' + q])[:2], KN['a_' + q][2], r[2] + KN['ft_' + q][2], KN['ft_' + q][0], KN['toe_' + q])
def stand(r, q, w=.112, out=9, fwd=0.): s = 1 if q == 'L' else -1; p = r2w(r, (w * s, .015 - fwd, 0)); return (p.x, p.y, .102, r[2] + out * s, 0, 0)
RK = kfoot('R'); FEET = dict(
    R=[(0, 0, *RK), (24.48, 24.80, *stand(RP, 'R', .165, 15)), (30.34, 30.66, *kfoot('R', S2))],
    L=[(0, 0, *kfoot('L')), (23.68, 24.16, *stand(S1, 'L')), (24.80, 25.10, *stand(RP, 'L', .165, 15)), (30.68, 31.12, *kfoot('L', S2))])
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
    for t, d, P in POSES:
        P = dict(P); po.last = {}; Q, C = po.solve(P)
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
    q, u = moving(t); walk = 24.4 < t < 25.1 or 30.34 < t < 31.12
    if q and walk:                                                             # weight goes over the standing foot, hips and chest turn against each other
        s = 1 if q == 'L' else -1; k = math.sin(math.pi * u); f = 1 if t < 28 else .4; o['hips'] = (o['hips'][0] - s * .026 * k, o['hips'][1], o['hips'][2] + .018 * k - .022); a = o['hips_r']; o['hips_r'] = (a[0] + 3 * f, a[1] + s * 3.5 * k, a[2] - s * f * 6 * math.cos(math.pi * u)); c = o['chest']; o['chest'] = (c[0], c[1] - s * 2 * k, c[2] + s * f * 9 * math.cos(math.pi * u))
        w = math.cos(math.pi * u) * s * f * .15
        for z, y in (('L', 1), ('R', -1)): hh = o['h_' + z]; o['h_' + z] = (hh[0], hh[1] - w * y, hh[2] + .10 * abs(w)) if o['hips'][2] > .8 else hh
    w = ss(t, 30.98, 31.16) * (1 - ss(t, 31.58, 31.74))                       # the right hand keeps its place on the crate while the body goes down
    if w: h = V(o['h_R']); o['h_R'] = tuple(h.lerp(w2r(r, EDGE), w))
    for q, s in (('L', 1), ('R', -1)):
        x, y, z, yaw, pi_, toe = foot(q, t); a = w2r(r, (x, y, z)); o['a_' + q] = tuple(a); o['ft_' + q] = (pi_, 0, yaw - r[2]); o['toe_' + q] = toe; dn = ss(pi_, 25, 60)
        n = KN['k_' + q] if t < 23.6 or t > 30.68 else ST['k_' + q]; m = ST['k_' + q]; k = 1 - st; o['k_' + q] = tuple(a_ * k + b_ * (1 - k) for a_, b_ in zip(KN['k_' + q], m))
    return o
