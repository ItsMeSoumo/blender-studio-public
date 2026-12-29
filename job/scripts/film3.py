"""The film: go(t) sets robot, things, cords, lamps and camera for second t. sim() lays both cords with weight and contact (once, result in cords.npz)."""
import sys, os, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); LIB = os.path.normpath(os.path.join(HERE, '..', '..', 'robot2', 'scripts'))
for p in (LIB, HERE):
    if os.path.isdir(p) and p not in sys.path: sys.path.insert(0, p)
import bpy
import numpy as np
from mathutils import Vector as V, Matrix, Quaternion
import act3 as A, world3 as W, crew4 as CR, cloth as CL, limbs as LB, room as RM, scene as SC
from act3 import ss, lin, pchip, FPS, NF
G = W.G; show = W.show; rad = math.radians
# ------------------------------------------------------------------ plugs: who holds them
def hand(po, q, roll=False):
    """middle, axis (and press direction) of a plug between thumb and index finger"""
    m = G['rig'].matrix_world; k = '.' + q; Q = po.Q['hand' + k]; c, a, u = A.pinch(q); w_ = (A.FI if q == 'L' else A.FR)(G.get('now', 0))
    if w_ > 0: c2, a2, u2 = A.pinch(q, dict(fi=1) if q == 'L' else dict(dg=1)); u2 = u2 if u2.dot(u) > 0 else -u2; c, a, u = c.lerp(c2, w_), a.lerp(a2, w_).normalized(), u.lerp(u2, w_).normalized(); c = c + V((0, .020 * 4 * w_ * (1 - w_), 0))      # while the grip changes the plug keeps clear of the palm
    f, n = po.f0[q], po.p0[q]; w = f.cross(n); go_ = lambda v: Q @ (f * v.x + n * v.y + w * v.z); p, d = m @ (po.C['hand' + k] + go_(c)), (m.to_3x3() @ go_(a)).normalized()
    return (p, d, (m.to_3x3() @ go_(u)).normalized()) if roll else (p, d)
def mixp(a, b, u): return a[0].lerp(b[0], u), a[1].lerp(b[1], u).normalized()
GRAB = {}
def held(po, q, t0, P0, D0, t):
    """a plug that was taken at second t0 stays exactly as the hand met it, then settles into the grip"""
    k = (q, t0)
    if k not in GRAB:
        now = G['rig'].location.copy(), G['rig'].rotation_euler.copy(); p1 = pose(t0); h, d = hand(p1, q); n = palm(p1, q); B = Matrix((d, n, d.cross(n))).transposed(); GRAB[k] = B.transposed() @ (P0 - h), B.transposed() @ D0; pose(t)
    h, d = hand(po, q); n = palm(po, q); B = Matrix((d, n, d.cross(n))).transposed(); a, b = GRAB[k]; u = ss(t, t0 + .05, t0 + .42); return h + B @ (a * (1 - u)), ((B @ b) * (1 - u) + d * u).normalized()
def palm(po, q): _, d, u = hand(po, q, True); return (u - d * u.dot(d)).normalized()
def plugs(po, t):
    IN = (A.IN, A.SDIR); RE = (A.REST, A.RDIR)
    if t < 17.04: b = (A.IN + V((0, 0, .004 * math.sin((t - 16.78) * 40))) * (16.78 < t < 16.98), A.SDIR)
    elif t < T_PUT: b = held(po, 'R', 17.04, *IN, t)
    elif t < T_TAKE:
        u = lin(t, T_PUT, T_PUT + .12); a = held(po, 'R', 17.04, *IN, T_PUT) if u < 1 else RE; b = REL.setdefault('b', None) or a
        if u < 1 and REL['b'] is None: REL['b'] = a
        b = mixp(REL['b'], RE, u * u) if u < 1 and REL['b'] else RE
    elif t < 34.60: b = mixp(held(po, 'R', T_TAKE, *RE, t), IN, ss(t, 34.36, 34.48))
    else: b = IN
    if t < 19.05: r = mixp(hand(po, 'L'), IN, ss(t, 18.80, 18.94))
    elif t < 33.36: r = IN
    else: r = held(po, 'L', 33.36, *IN, t)
    return b, r
def flatside(po, k, t):
    """thumb and finger press on the flat sides of the plug; in the socket and on the crate it lies level"""
    Zz = V((0, 0, 1))
    if k == 'pb': q, w = 'R', ss(t, 17.06, 17.3) * (1 - ss(t, 17.84, T_PUT + .06)) + ss(t, T_TAKE, T_TAKE + .25) * (1 - ss(t, 34.20, 34.44))
    else: q, w = 'L', (1 - ss(t, 18.66, 18.90)) + ss(t, 33.38, 33.5) * (1 - ss(t, 33.7, 33.8))
    if w <= 0: return Zz
    u = hand(po, q, True)[2]; u = u if u.z > -.02 else -u; return Zz.lerp(u, w)
REL = {}; T_TAKE, T_PUT = 32.66, 18.06
FREE_R = 33.66                                                                  # from here his own plug falls
# ------------------------------------------------------------------ cords
NB, NR, TAIL = 44, 44, .058
TRK = [('m_crouch_out', 38, 84, True, 23.16, 24.58, 35), ('m_turn_right_120', 0, 65, False, 24.50, 26.40, 37), ('m_idle_neutral_01', 0, 110, False, 26.32, 29.98, -80), ('m_turn_left_120', 0, 49, False, 29.90, 31.36, -80), ('m_crouch_in', 38, 84, True, 31.24, 32.50, 42)]
BASEYAW = {'m_idle_neutral_01': 0}
def tracks():
    """the recordings, end to end, sampled 60 times a second in the world. A foot on the floor stays where it is: turn and place that are added on the way go into a foot only while it is in the air"""
    import mo; po = G['po']; L = []; h0 = A.r2w(A.S0, (0, .10, 0)); h2 = A.r2w(A.S2, (0, .10, 0)); Zr = A.rot2; p = V((h0.x, h0.y, 0)); hd = 0.;
    rows = []
    for c, f0, f1, mi, t0, t1, yaw in TRK:
        n = max(2, int(round((t1 - t0) * 60))); F_ = [f0 + (f1 - f0) * k / n for k in range(n + 1)]; S_ = [mo.qc(po, c, x, mi) for x in F_]; rows.append([S_, yaw, t0, t1, c])
    def net(r): S_, yaw = r[0], r[1]; return Zr(yaw) @ (V((*S_[-1][2], 0)) - V((*S_[0][2], 0)))
    tw = {'m_turn_right_120': 3., 'm_turn_left_120': 9.}; st = p + net(rows[0]) + net(rows[1]); back = h2 - net(rows[4]) - net(rows[3]) - net(rows[2]) - st; back.z = 0; print('proud place', [round(v, 3) for v in st], 'added on the way back', [round(v, 3) for v in back])
    for r in rows:
        S_, yaw, t0, t1, c = r; x0 = V((*S_[0][2], 0)); T_ = tw.get(c, 0.); ad = back if c == 'm_turn_left_120' else V((0, 0, 0)); n = len(S_) - 1; k = [A.ss(i, n * .1, n * .9) for i in range(n + 1)]
        loc = {q: [S_[i][1]['foot.' + q] + V((*S_[i][2], 0)) - x0 for i in range(n + 1)] for q in 'LR'}; eq = {}
        for q in 'LR':
            sp = np.array([0] + [(loc[q][i] - loc[q][i - 1]).length * 60 for i in range(1, n + 1)]); sp = np.convolve(sp, np.ones(5) / 5, 'same'); w = np.clip(sp - .22, 0, None); e = np.cumsum(w); eq[q] = e / e[-1] if e[-1] > 0 else np.array(k)
        H_ = []
        for i in range(n + 1):
            Q, C, xy = S_[i]; R = Zr(yaw + T_ * k[i]); hp = p + Zr(yaw) @ (V((*xy, 0)) - x0) + ad * k[i]; fo = {}
            for q in 'LR': e = float(eq[q][i]); fo[q] = p + Zr(yaw + T_ * e) @ loc[q][i] + ad * e, Zr(yaw + T_ * e)
            H_.append(({b: R @ m for b, m in Q.items()}, V((hp.x, hp.y, C['hips'].z)), fo, Q))
        L.append((t0, t1, H_)); p = p + Zr(yaw) @ (V((*S_[-1][2], 0)) - x0) + ad
    return L
def stitched():
    """one track out of the recordings: at every join the new one starts exactly where the old one is; the difference fades out over JOIN seconds, in a foot only while that foot is in the air"""
    W = tracks(); S = A.PO.slerp; I3 = Matrix.Identity(3); JOIN = .62; out = []; T0, T1 = W[0][0], W[-1][1]; n = int(round((T1 - T0) * 60)); off = None; cur = 0
    def raw(i, t):
        t0, t1, H_ = W[i]; x = min(max((t - t0) * (len(H_) - 1) / (t1 - t0), 0), len(H_) - 1); j = min(int(x), len(H_) - 2); u = x - j; a, b = H_[j], H_[j + 1]
        return {k: S(a[0][k], b[0][k], u) for k in a[0]}, a[1].lerp(b[1], u), {q: (a[2][q][0].lerp(b[2][q][0], u), *(S(a[2][q][1] @ a[3][z + q], b[2][q][1] @ b[3][z + q], u) for z in ('foot.', 'toe.'))) for q in 'LR'}
    def air(i):                                                                 # share of its way that a foot has made, 0..1; the last join is over when both feet had their step
        t0, t1, H_ = W[i]; r = {}
        for q in 'LR': P = [h[2][q][0] for h in H_]; sp = np.array([0] + [(P[k] - P[k - 1]).length * 60 for k in range(1, len(P))]); sp = np.convolve(sp, np.ones(7) / 7, 'same'); w = np.clip(sp - .15, 0, None); e = np.cumsum(w); r[q] = e / e[-1] if e[-1] > .5 else np.array([ss(k / 60, 0, min(1.1, t1 - t0)) for k in range(len(P))])
        return r
    for f in range(n + 1):
        t = T0 + f / 60; i = max(k for k in range(len(W)) if k == 0 or t >= W[k][0]); Q, h, fo = raw(i, t)
        if i != cur: pQ, ph, pf = out[-1]; off = {k: pQ[k] @ Q[k].transposed() for k in Q}, ph - h, {q: (pf[q][0] - fo[q][0], pf[q][1] @ fo[q][1].transposed(), pf[q][2] @ fo[q][2].transposed()) for q in 'LR'}, t, air(i); cur = i; print('join %.2f s: pelvis %.0f mm, feet %.0f / %.0f mm' % (t, off[1].length * 1000, off[2]['L'][0].length * 1000, off[2]['R'][0].length * 1000))
        if off:
            w = 1 - ss(t, off[3], off[3] + JOIN); Q = {k: S(I3, off[0][k], w) @ Q[k] for k in Q}; h = h + off[1] * w; g = {}
            for q in 'LR': e = off[4][q]; v = 1 - float(e[min(int(round((t - W[i][0]) * 60)), len(e) - 1)]); d = off[2][q]; g[q] = fo[q][0] + d[0] * v, S(I3, d[1], v) @ fo[q][1], S(I3, d[2], v) @ fo[q][2]
            fo = g
        out.append((Q, h, fo))
    J = [w[0] for w in W[1:]]; res = list(out)                                  # the speed also changes softly: back, arms and pelvis averaged over a tenth of a second near a join
    for f in range(4, n - 3):
        t = T0 + f / 60; m = max(1 - ss(abs(t - x), .12, .30) for x in J)
        if m > 0: L = out[f - 4:f + 5]; Q = {k: S(out[f][0][k], avg([l[0][k] for l in L]), m) for k in out[f][0]}; res[f] = Q, out[f][1].lerp(sum((l[1] for l in L), V()) / 9, m), out[f][2]
    return T0, res
def recorded(t):
    """bones and pelvis in the world, ankles in the world with their turn"""
    if 'way1' not in G: G['way1'] = stitched()
    T0, R_ = G['way1']; S = A.PO.slerp; x = min(max((t - T0) * 60, 0), len(R_) - 1.001); j = int(x); u = x - j; a, b = R_[j], R_[j + 1]
    return {k: S(a[0][k], b[0][k], u) for k in a[0]}, a[1].lerp(b[1], u), {q: (a[2][q][0].lerp(b[2][q][0], u), S(a[2][q][1], b[2][q][1], u), S(a[2][q][2], b[2][q][2], u)) for q in 'LR'}
UPB = ('spine1', 'spine2', 'chest', 'neck', 'head'); LEGB = ('hips', 'thigh', 'shin', 'foot', 'toe')
def mw(t):
    """how much of the recording is used: legs and pelvis, back and head, arms"""
    lg = ss(t, 23.06, 23.42) * (1 - ss(t, 32.30, 32.62)); return lg, ss(t, 23.12, 23.55) * (1 - ss(t, 25.75, 26.45)) + ss(t, 29.86, 30.20) * (1 - ss(t, 31.70, 32.25)), ss(t, 23.16, 24.02) * (1 - ss(t, 25.60, 26.35)) + ss(t, 30.00, 30.45) * (1 - ss(t, 31.45, 32.02))
FNG = ('index', 'middle', 'ring', 'little', 'thumb')
def fingers(Q, Qa):
    """the recordings have no fingers (they would be straight and stiff): keep the bend that the hand-made pose gives them"""
    for k in Q:
        if k[:-3] in FNG: h = 'hand' + k[-2:]; Q[k] = Q[h] @ Qa[h].transposed() @ Qa[k]
def fk(po, Q, h):
    C = {}
    for k in po.order: b = po.B[k].parent; C[k] = V(h) if not b else C[b.name] + Q[b.name] @ (po.H[k] - po.H[b.name])
    return C
# recorded talking hands over the crouch: from, to, clip, first frame, speed, mirrored, parts (T back and head, L, R arm), strength, fade in, fade out
OVL = [(13.35,16.2,'m_gestic_thoughtful_01',14,1.15,False,'T',.5,.5,.55),(22.35,23.80,'m_gestic_shrug_02',26,1.1,False,'T',.8,.50,.50),(34.95,38.7,'m_gestic_talk_excited_01',318,.8,False,'T',.6,.5,.5),(8.4,10.9,'m_crouch_gestic',20,1.1,False,'T',.8,.4,.4),(10.45,12.55,'m_crouch_gestic',72,1.0,False,'T',.8,.45,.4)]
def overlay(po, Q, C, ov, t):
    import mo; Q = dict(Q); feet = {k: C[k].copy() for k in C if k.split('.')[0] in LEGB}
    for t0, t1, c, f0, sp, mi, parts, gain, fi, fo in ov:
        w = ss(t, t0, t0 + fi) * (1 - ss(t, t1 - fo, t1)); Qm, _, _ = mo.qc(po, c, f0 + (t - t0) * 30 * sp, mi); Qr = OREF.get((c, mi))
        if Qr is None: N = len(mo.moc().clip(c)[0]) - 1; Qr = OREF[(c, mi)] = {k: sum((mo.qc(po, c, N * i / 12, mi)[0][k].to_quaternion() * (1 if i else 1) for i in ()), Quaternion()) for k in ()} or {k: avg([mo.qc(po, c, N * i / 12, mi)[0][k] for i in range(13)]) for k in ('chest', 'spine2', 'head', 'hips')}
        ch0 = Q['chest'].copy()
        if 'T' in parts:                                                        # the sway of back and head, on top of what he does
            dl = lambda k: A.PO.slerp(Matrix.Identity(3), Qm[k] @ Qr[k].transposed(), gain * w)
            for k, r in (('spine1', .4), ('spine2', .7), ('chest', 1.), ('neck', 1.), ('head', 1.)): d = A.PO.slerp(Matrix.Identity(3), dl('chest' if k not in ('neck', 'head') else 'head'), r); Q[k] = d @ Q[k]
        dc = Q['chest'] @ ch0.transposed()
        for q in 'LR':
            for b in po.order:
                if not b.endswith('.' + q) or b.split('.')[0] in LEGB: continue
                if q in parts: Q[b] = A.PO.slerp(dc @ Q[b], Q['chest'] @ Qm['chest'].transposed() @ Qm[b], w)
    C2 = fk(po, Q, C['hips']); C2.update(feet); po.hc = C2['head'] + Q['head'] @ (V((0, -.030, 1.692)) - po.H['head']); return Q, C2
STICK = [('head', 13.62, 14.02, 15.28, 15.46, 'CHIN'), ('chest', 8.72, 9.10, 9.86, 10.10, 'HEART')]
def stick(po, Q, C, t):
    """a hand that lies on chin or chest stays on it while head and back move: its place is taken from the part it lies on"""
    for sp, a, b, c, d, nm in STICK:
        w = ss(t, a, b) * (1 - ss(t, c, d))
        if w <= 0: continue
        P = getattr(A, nm); F, O = Q[sp], po.hc if sp == 'head' else C[sp]; f, p, tg = F @ V(P['f_R']), F @ V(P['p_R']), O + F @ V(P['h_R']); H = po.H; k = '.R'; q0 = Q['hand' + k]
        qh = A.PO.slerp(q0, A.PO.frame(f, p) @ A.PO.frame(po.f0['R'], po.p0['R']).transposed(), w); tg = C['hand' + k].lerp(tg, w); pole = C['forearm' + k] - (C['upperarm' + k] + C['hand' + k]) / 2
        Q['upperarm' + k], qf, C['forearm' + k], C['hand' + k] = po.limb('upperarm' + k, 'forearm' + k, 'hand' + k, C['upperarm' + k], tg, pole)
        ax = (H['hand' + k] - H['forearm' + k]).normalized(); r = (qf.transposed() @ qh).to_quaternion(); tw = 2 * math.atan2(V((r.x, r.y, r.z)).dot(ax), r.w); tw = (tw + math.pi) % (2 * math.pi) - math.pi; Q['forearm' + k] = qf @ Matrix.Rotation(tw * .55, 3, ax); Q['hand' + k] = qh
        for n in po.order:
            if n.endswith(k) and n[:-3] in FNG: Q[n] = qh @ q0.transposed() @ Q[n]; b_ = po.B[n].parent.name; C[n] = C[b_] + Q[b_] @ (H[n] - H[b_])
    return Q, C
OREF = {}
def avg(L):
    M = np.mean([np.array(m) for m in L], 0); u, _s, vt = np.linalg.svd(M); return Matrix((u @ vt).tolist())
WR = (('R', 11.36, 11.52, 11.72, 11.95), ('R', 18.32, 18.46, 18.76, 18.98), ('R', 22.42, 22.56, 22.70, 22.86), ('R', 31.98, 32.14, 32.34, 32.50), ('R', 32.98, 33.08, 33.14, 33.28, 42), ('L', 33.62, 33.76, 33.92, 34.12), ('R', 34.90, 35.00, 35.32, 35.50))      # an empty hand on its way: the wrist never bends further to the side than a person's
def wrists(D, po, t):
    for q, a, b, c, d, *hi in WR:
        if a < t < d:
            w = ss(t, a, b) * (1 - ss(t, c, d)); _, C = po.solve(D); k = '.' + q; f, n = V(D['f_' + q]).normalized(), V(D['p_' + q]); n = (n - f * n.dot(f)).normalized(); (_, dv, _, _), _ = A.human(po, q, C['upperarm' + k], C['forearm' + k], C['hand' + k], f, n); x = max(0, dv - (hi[0] if hi else 26)) + min(0, dv + 18); x = rad(x * w)
            D['f_' + q] = tuple(f * math.cos(x) + f.cross(n) * (1 if q == 'R' else -1) * math.sin(x)); D['p_' + q] = tuple(n)
def pose(t):
    G['now'] = t; x, y, a = A.root(t); rig = G['rig']; rig.location = (x, y, 0); rig.rotation_euler[2] = rad(a); po = G['po']; wl_, wt, wa = mw(t); D = A.P(t); wrists(D, po, t); wl = ss(t, 29.92, 30.35) * (1 - ss(t, 32.15, 32.60)); ov = [o for o in OVL if o[0] < t < o[1]]
    if wl_ <= 0 and wl <= 0 and not ov: po.put(D); return po
    if wl_ > 0:
        Qm, hm, fo = recorded(t); R = A.rot2(a).transposed(); loc = lambda p: R @ (p - V((x, y, 0))); Qm = {k: R @ q for k, q in Qm.items()}; hm = loc(hm); up = A.ss(D['hips'][2], .7, .85)
        if up > 0:                                                              # hands on the hips go where the pelvis goes
            d = (hm - V(D['hips'])) * wl_ * up
            for q in 'LR': D['h_' + q] = tuple(V(D['h_' + q]) + d)
            D['hips'] = tuple(V(D['hips']) + d)
    Q, C = po.solve(D)
    if wl_ > 0:
        W_ = lambda k: wl_ if k.split('.')[0] in LEGB else wt if k in UPB else wa; Qb = {k: A.PO.slerp(Q[k], Qm[k], W_(k)) for k in po.order}; h = C['hips'].lerp(hm, wl_); h.z -= .022 * ss(t, 30.75, 31.30) * (1 - ss(t, 31.45, 31.95)); lo = []
        for q in 'LR':
            k = '.' + q; p, qf, qt = fo[q]; p = loc(p); Qb['foot' + k] = A.PO.slerp(Q['foot' + k], R @ qf, wl_); Qb['toe' + k] = A.PO.slerp(Q['toe' + k], R @ qt, wl_); f = C['foot' + k].lerp(p, wl_); f.z += min((p - C['foot' + k]).length, .3) * .2 * math.sin(math.pi * wl_); tz = f.z + (Qb['foot' + k] @ (po.H['toe' + k] - po.H['foot' + k])).z; f.z += max(0, .075 - f.z, .020 - tz) * wl_; lo.append((k, f))
        fingers(Qb, Q); Cb = fk(po, Qb, h)
        for k, f in lo: pole = Cb['shin' + k] - (Cb['thigh' + k] + Cb['foot' + k]) / 2; pole = pole / max(pole.length, .07 * wl_ + 1e-6) + Qb['hips'] @ V((0, -.25 * wl_ - 1.6 * ss(t, 30.95, 31.35) * (1 - ss(t, 31.55, 32.10)), 0)); Qb['thigh' + k], Qb['shin' + k], Cb['shin' + k], Cb['foot' + k] = po.limb('thigh' + k, 'shin' + k, 'foot' + k, Cb['thigh' + k], f, pole); Cb['toe' + k] = Cb['foot' + k] + Qb['foot' + k] @ (po.H['toe' + k] - po.H['foot' + k])
        Q, C = Qb, Cb; po.hc = C['head'] + Q['head'] @ (V((0, -.030, 1.692)) - po.H['head'])
    if ov: Q, C = stick(po, *overlay(po, Q, C, ov, t), t)
    if wl > 0:                                                                  # he keeps his eyes on the bomb while the body turns and walks
        v = A.rot2(a).transposed() @ (V((.39, -.73, .60)) - V((x, y, 0))) - C['head'] - V((0, 0, .08)); cy = Q['chest'] @ V((0, -1, 0)); c0 = math.atan2(cy.x, -cy.y); yw = math.atan2(v.x, -v.y); dy = (yw - c0 + math.pi) % (2 * math.pi) - math.pi; dy = dy if t > 30.4 or dy > -.5 else dy + 2 * math.pi; dy = max(-rad(82), min(rad(82), dy)); pt = min(math.degrees(math.atan2(-v.z, math.hypot(v.x, v.y))), 48)
        Qh = A.PO.eul((pt * .85, 0, math.degrees(c0 + dy))); Q['head'] = A.PO.slerp(Q['head'], Qh, wl); Q['neck'] = A.PO.slerp(Q['neck'], A.PO.slerp(Q['chest'], Q['head'], .5), wl); h = C['head']; C['head'] = C['neck'] + Q['neck'] @ (po.H['head'] - po.H['neck']); po.hc = C['head'] + Q['head'] @ (V((0, -.030, 1.692)) - po.H['head'])
    po.put(None, QC=(Q, C)); return po
def bodies(po):
    m = G['rig'].matrix_world; C = lambda k: np.array(m @ po.C[k]); h = lambda k, v: np.array(m @ (po.C[k] + po.Q[k] @ V(v))); L = []
    for q in ('.L', '.R'): L += [(C('thigh' + q), C('shin' + q), .092), (C('shin' + q), C('foot' + q), .078), (h('foot' + q, (0, .05, -.045)), h('foot' + q, (0, -.12, -.05)), .062), (C('toe' + q) + (0, 0, .012), h('toe' + q, (0, -.075, .005)), .052), (C('upperarm' + q), C('forearm' + q), .065), (C('forearm' + q), C('hand' + q), .050)]
    L += [(C('hips'), C('chest'), .155), (C('chest'), C('head'), .10)]; G['ncap'] = len(L)
    for q in ('.L', '.R'): L += [(C('hand' + q), C('middle1' + q), .024), (C('index1' + q), C('little1' + q), .016)] + [(C(a_ + '1' + q), C(a_ + '3' + q), .010) for a_ in ('index', 'middle', 'ring', 'little')]
    return L
def belt(po): m = G['rig'].matrix_world; return m @ (po.C['hips'] + po.Q['hips'] @ V((.13, .115, .045))), (m.to_3x3() @ (po.Q['hips'] @ V((.5, .8, -.35)))).normalized()
def obb(c, half, yaw): a = rad(yaw); return np.array(c, float), np.array(half, float), np.array(((math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0), (0, 0, 1)))
def chair_up(a):
    """the falling chair lies on the floor, not in it"""
    if 'chairp' not in G: i = G['chair'].matrix_world.inverted(); G['chairp'] = np.array([(i @ o.matrix_world @ v.co)[:] for o in G['chair'].children_recursive if o.type == 'MESH' for v in o.data.vertices])
    P = G['chairp']; return max(0., -float((P[:, 2] * math.cos(a) - P[:, 1] * math.sin(a)).min()))
def aimcam():
    def head(t): po = pose(t); return G['rig'].matrix_world @ po.hc
    cam3.resolve(head)
D_ = os.path.dirname(os.path.abspath(__file__))
SKIP = ((17.35, 18.50), (32.62, 33.25))                                                       # the yellow cord drops past the right sleeve here, it must not hang over the arm
def sim(sub=8, it=12, T0=None, T1_=None):
    bpy.context.view_layer.update(); B = A.BOMB; W_ = lambda x, y, z, yaw, o: np.array((o[0], o[1], 0)) + np.array((x * math.cos(rad(yaw)) - y * math.sin(rad(yaw)), x * math.sin(rad(yaw)) + y * math.cos(rad(yaw)), z)); C0, C1 = (B.x, B.y), (B.x + .03, B.y - .05)
    boxes = [obb(W_(0, -.008, A.CTOP / 2 - .3, A.BYAW - 6, C0), (.442, .254, A.CTOP / 2 + .3), A.BYAW - 6), obb(W_(0, 0, .155, A.BYAW - 6, C0), (.514, .105, .085), A.BYAW - 6), obb(W_(-.02, .045, A.CTOP + .11, A.BYAW, C1), (.158, .125, .12), A.BYAW), obb((A.POST.x, A.POST.y, .1), (.190, .155, .705), math.degrees(math.atan2(-A.SDIR.x, A.SDIR.y)))]
    g0, gd = np.array(G['gland']), np.array(G['gdir']); r = .0085; t0 = time.time()
    def start(a, b, n, L):
        u = np.linspace(0, 1, n)[:, None]; X = a * (1 - u) + b * u; X[:, 2] = np.minimum(X[:, 2], .02 + np.abs(np.linspace(-1, 1, n)) ** 6 * .6); s = max(0, L - np.linalg.norm(b - a)); X[:, 0] += (.42 if n == NB and L < 2 else .22) * s * np.sin(u[:, 0] * math.pi * (1 if L < 2 else 2)); X[:, 1] -= (-.10 if L < 2 else .25) * s * np.sin(u[:, 0] * math.pi); return X
    ends = lambda p, d: (np.array(p - d * TAIL), np.array(p - d * (TAIL + .035)))
    po = pose(0.); b, pr = plugs(po, 0.); LB_, LR = 1.97, 2.15; XB = start(g0, ends(*b)[0], NB, LB_); q0, qd = belt(po); XR = start(np.array(q0), ends(*pr)[0], NR, LR); X = np.vstack((XB, XR)); Pv = X.copy(); n = len(X); link = np.array([i for i in range(n - 1) if i != NB - 1]); d0 = np.where(link < NB, LB_ / (NB - 1), LR / (NR - 1)); ev, od = link % 2 == 0, link % 2 == 1; tri = np.array([i for i in range(n - 2) if i not in (NB - 2, NB - 1)]); dt = 1 / FPS / sub
    OUT = np.zeros((NF + 1, n, 3), 'f'); FREE = np.zeros((NF + 1, 2, 3), 'f'); wt = np.ones(n)
    skip = False; SK_ = (); SW = np.array((0, 0, -1.))
    def collide():
        nonlocal X
        for c, h, R in boxes:
            q = (X - c) @ R.T; o = h + r - np.abs(q); k = np.nonzero((o > 0).all(1))[0]
            if len(k): a = o[k].argmin(1); s = np.sign(q[k, a]); s[s == 0] = 1; q[k, a] += s * o[k, a]; X[k] = q[k] @ R + c; Pv[k] = X[k] + (Pv[k] - X[k]) * .35
        for ci, (a, b_, rr) in enumerate(caps):
            ab = b_ - a; u = np.clip(((X - a) @ ab) / (ab @ ab), 0, 1); v = X - a - u[:, None] * ab; d = np.linalg.norm(v, axis=1) + 1e-9; k = np.nonzero(d < rr + r)[0]; 
            if skip and ci in SK_ and len(k):                                    # it slides off the arm on the camera's side, down
                y = k[(k < NB - 2) & (k > 3)]; k = k[k >= NB]
                if len(y): n_ = ab / np.linalg.norm(ab); w = SW - n_ * (SW @ n_); w /= np.linalg.norm(w); e = v[y] @ w; X[y] += np.minimum(-e + np.sqrt(np.maximum(e * e + (rr + r) ** 2 - d[y] ** 2, 0)), .012)[:, None] * w
            k = k[(k % NB > 3) & ((k < (n if free else n - 6)) if ci < G['ncap'] else ((k % NB < NB - 3) | (free & (k > NB))))] if len(k) else k
            if len(k): X[k] += v[k] / d[k, None] * (rr + r - d[k])[:, None]
        k = X[:, 2] < r; X[k, 2] = r; Pv[k] = X[k] + (Pv[k] - X[k]) * np.array((.25, .25, 0))
    if os.path.exists(D_ + '/cords_start.npy'): X = np.load(D_ + '/cords_start.npy').astype(float); Pv = X.copy()      # both cords as they lay before the fist
    pre = 150; ST_ = {}
    def state(t):                                                                # hands, plugs and belt of a second; every second is needed twice
        if t not in ST_:
            if len(ST_) > 1: ST_.pop(next(iter(ST_)))
            po = pose(t); ST_[t] = bodies(po), plugs(po, t), belt(po)
        return ST_[t]
    F0 = -pre
    if T0 is not None: F0 = round(T0 * FPS); OUT = np.array(G['cords'], 'f'); X = OUT[F0].astype(float); Pv = X - (X - OUT[F0 - 1]) / sub; FREE[F0:] = 0       # only from this second on
    for f in range(F0, (NF if T1_ is None else round(T1_ * FPS)) + 1):
        t = max(f, 0) / FPS; T1 = max(f + 1, 0) / FPS; caps, (b0, r0), (q0, qd) = state(t); _, (b1, r1), (q1, qe) = state(T1); free = t >= FREE_R; skip = any(a <= t <= b for a, b in SKIP); nc = G['ncap']; SK_ = {10, 11} | set(range(nc + 6, nc + 12))
        if skip: SW = np.array(cam_at(t)[0]) - (caps[11][0] + caps[11][1]) / 2; SW = SW / np.linalg.norm(SW) + np.array((0, 0, -.55))
        for s in range(sub):
            u = (s + 1) / sub; vel = (X - Pv) * (.996 if f > -20 else .97); Pv = X.copy(); X = X + vel; X[:, 2] -= 9.81 * dt * dt; b = mixp(b0, b1, u); pr = mixp(r0, r1, u); q = q0.lerp(q1, u); d = qd.lerp(qe, u); e1, e2 = ends(*b); f1, f2 = ends(*pr)
            def pins():
                X[0], X[1] = g0, g0 + gd * .036; X[NB - 1], X[NB - 2] = e1, e2; X[NB], X[NB + 1] = q, q + d * .045
                if not free: X[-1], X[-2] = f1, f2
            for i in range(it):
                for m in (ev, od):
                    a = link[m]; v = X[a + 1] - X[a]; l = np.linalg.norm(v, axis=1) + 1e-9; c = (v * ((l - d0[m]) / l * .5)[:, None]); X[a] += c; X[a + 1] -= c
                v = X[tri + 2] - X[tri]; l = np.linalg.norm(v, axis=1) + 1e-9; mn = .955 * 2 * np.where(tri < NB, LB_ / (NB - 1), LR / (NR - 1)); c = v * (np.minimum(l - mn, 0) / l * .22)[:, None]; np.add.at(X, tri, c); np.add.at(X, tri + 2, -c); pins()
                if i % 5 == 4: collide(); pins()
        if f >= 0: OUT[f] = X; FREE[f] = X[-1], X[-2]
    G['cords'] = OUT; ln = np.linalg.norm(np.diff(OUT[:, :NB], axis=1), axis=2).sum(1); l2 = np.linalg.norm(np.diff(OUT[:, NB:], axis=1), axis=2).sum(1); print('cords', round(time.time() - t0, 1), 's; length yellow %.2f to %.2f (%.2f), blue %.2f to %.2f (%.2f)' % (ln.min(), ln.max(), LB_, l2.min(), l2.max(), LR)); return OUT
APER = .0072                       # how soft the background gets
# ------------------------------------------------------------------ camera: t, target, azimuth (0 = south, 90 = east), height angle, distance, lens, roll, focus point
import cam3
def cam_at(t):
    x, y, z, az, el, d, ln, ro = pchip(cam3.CAM, t); k = sum(a * math.exp(-8 * (t - h)) for h, a in cam3.HITS if t >= h); az += .7 * math.sin(t * 1.9); el += .6 * math.sin(t * 2.3 + 1)
    tg = V((x, y, z)) + V((math.sin(t * 61), math.sin(t * 47 + 1), math.sin(t * 53 + 2))) * d * k; a, e = rad(az), rad(el); dr = V((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))); X = V((0, 0, 1)).cross(dr).normalized()
    return tg + dr * d, Matrix((X, dr.cross(X), dr)).transposed().to_quaternion() @ Quaternion((0, 0, 1), rad(ro) + k * .5 * math.sin(t * 70)), ln, d
SEG = {'0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc', '5': 'afgcd', '6': 'afgedc', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg', '-': 'g', ' ': ''}
def clock(t):
    """one beat a second. While the camera is on his thought (14.4-16.4) nobody sees the clock; when it comes back his nine seconds are gone"""
    n = 22 - math.floor(t - A.TICK0)
    if t < 17.06: return '%2d' % (n if t < 14.6 else n - 5)
    if t < 17.80: return ' 1' if t < 17.50 or 17.57 < t < 17.64 or 17.72 < t < 17.75 else '  '      # the power is gone: it stops on 1, flickers, dies
    if t < 34.46: return '  '
    return '--' if t < 37.45 else ' 1'
def low(t): return 29.30 <= t < 34.2
def blink(t): return ((t - 29.30) * 1.55) % 1 < .80


def go(t, live=True, cam=True):
    S = bpy.context.scene; po = pose(t); o = G['cloth']; T = G['suit']; m = o.modifiers[0]; me = o.data
    m.show_viewport = m.show_render = True; me.vertices.foreach_set('co', G['rest']); me.update(); bpy.context.view_layer.update(); r = LB.lay(T, CL.points(o), po); m.show_viewport = m.show_render = False; r[:, 2] = np.maximum(r[:, 2], .003); me.vertices.foreach_set('co', r.ravel()); me.update()
    (bp, bd), (rp, rd) = plugs(po, t)
    if 'cords' in G:                       # row f of the simulation is the state at the END of frame f, so second t is row t * FPS - 1
        i = min(max(t * FPS - 1, 0), NF); j = int(i); u = i - j; Q = G['cords'][j] * (1 - u) + G['cords'][min(j + 1, NF)] * u
        if t >= FREE_R: e = V(Q[-1]); rd = (e - V(Q[-2])).normalized(); rp = e + rd * TAIL
        qb, db = belt(po); G['port'].location = qb - db * .006; G['port'].rotation_quaternion = db.to_track_quat('Z', 'Y')
        for k, a, b, p, d in (('cb', 0, NB, bp, bd), ('cr', NB, NB + NR, rp, rd)):
            P = np.vstack((Q[a:b], np.array(p - d * .046), np.array(p - d * .026))); s = G[k].data.splines[0].points; P[-3] = P[-3] if t < FREE_R or k == 'cb' else P[-3]; s.foreach_set('co', np.hstack((P, np.ones((len(P), 1)))).astype('f').ravel()); G[k].data.update_tag()
    for k, p, d in (('pb', bp, bd), ('pr', rp, rd)): G[k].location = p; y_ = flatside(po, k, t); y_ = (y_ - d * y_.dot(d)).normalized(); G[k].rotation_quaternion = Matrix((y_.cross(d), y_, d)).transposed().to_quaternion()
    # ---- pliers: in his right hand, later back on the crate (while the camera is at the door)
    w = 1 - ss(t, 4.50, 4.85); O = G['pliers']; O.rotation_mode = 'QUATERNION'
    if w > 0:
        M_ = G['rig'].matrix_world; q_ = po.Q['hand.R']; c_, a_, u_ = A.pinch('R', dict(pl=1)); f_, n_ = po.f0['R'], po.p0['R']; s_ = f_.cross(n_); g_ = lambda v: q_ @ (f_ * v.x + n_ * v.y + s_ * v.z); z_ = (M_.to_3x3() @ g_(a_)).normalized(); x_ = (M_.to_3x3() @ g_(u_)); x_ = (x_ - z_ * x_.dot(z_)).normalized(); pl = M_ @ (po.C['hand.R'] + g_(c_)) + z_ * (A.PLB - .055); O.location = G['plrest'][0].lerp(pl, w); O.rotation_quaternion = G['plrest'][1].slerp(Matrix((x_, z_.cross(x_), z_)).transposed().to_quaternion(), w)
    else: O.location, O.rotation_quaternion = G['plrest']
    O.scale = (1.05 - .37 * w, 1.05 - .09 * w, 1.05); ja = 7 * (1 - .75 * ss(t, 1.66, 2.02)) * w
    for c_ in O.children:
        n_ = c_.name.split('.')[0][-2:]
        if n_ in ('_a', '_b'): c_.rotation_mode = 'XYZ'; c_.rotation_euler = (0, rad(ja / 2) * (1 if n_ == '_a' else -1), 0)
    # ---- clock
    c = clock(t); lw = low(t)
    for q in G['glass']: show(q, not live)
    for ch, D in zip(c, G['B']['digits']):
        for k, q in D.items():
            on = k in SEG[ch]; q['on'] = 1. if on else 0.; q.update_tag(); show(q, not lw and (on or not live))
    for q in G['lowbat']: show(q, lw and (blink(t) or t > 31.0))
    show(G['bled'], (t < 17.06 or t > 34.48) and (t * 2.2) % 1 < .55)
    # ---- his face
    dots = 13.62 <= t < 16.02; red1 = t < 19.05; fill = 5 * lin(t, 19.12, 19.86); n = 1 if red1 else (max(1, math.ceil(fill - 1e-6)) if t < 19.9 else 5); pulse = not (1.98 < t < 2.06 or 2.14 < t < 2.36)
    mt = G['red'] if n == 1 else G['amb'] if n < 4 else G['grn']; bolt = 19.05 <= t < 19.95 and (t * 9) % 1 < .62; full = 19.98 <= t < 21.0
    for i, q in enumerate(G['cells']): q.data.materials[0] = mt; show(q, not dots and not full and i < n and not red1)
    show(G['c1'], red1 and not dots and pulse); show(G['one'], red1 and not dots and pulse); show(G['full'], full); show(G['bolt'], bolt)
    for i, q in enumerate(G['dots']): show(q, dots and i <= int((t - 13.62) / .24) % 4)
    # ---- thought
    b = G['bub']; on = 13.72 < t < 16.12; show(G['cloud'], on)
    for i, q in enumerate(G['puffs']): show(q, 13.60 + .09 * (2 - i) < t < 16.12 + .03 * i)
    pop = lambda a: (1 + .16 * math.sin(min((t - a) / .30, 1) * math.pi)) * ss(t, a, a + .20)
    if 13.4 < t < 16.3:
        hc = G['rig'].matrix_world @ po.hc; cp, cq, _, _ = cam_at(t); X_, Y_ = cq @ V((1, 0, 0)), V((0, 0, 1)); k = .54 * pop(13.74) * (1 - ss(t, 15.98, 16.12)) + 1e-4; b.location = hc + (cq @ V((.262, 0, 0))) + V((0, 0, .365 + .008 * math.sin(t * 3))); b.rotation_quaternion = cq @ Quaternion((0, 0, 1), -cam_roll(t) * .8); b.scale = (k, k, k)
    s1, s2 = 14.60 < t < 15.42, 15.42 <= t < 16.12
    for i, q in enumerate(G['bdots']): show(q, on and 13.95 + .16 * i < t <= 14.60)
    for q in G['pic1'].children_recursive: show(q, on and s1)
    for q in G['pic2'].children_recursive: show(q, on and s2)
    G['picplug'].location = (-.16 + .035 * ss(t, 14.9, 15.25), .02, 0); k = pop(15.42) if s2 else 1; G['pic2'].scale = (k, k, k)
    # ---- post, radio
    G['pilot']['on'] = 1. if (t < 17.03 or 18.88 < t < 33.38 or t > 34.47) else 0.; G['pilot'].update_tag(); talk = 19.75 < t < 21.7; G['rlamp']['on'] = 1. if talk and (t * 6.3) % 1 < .62 else 0.; G['rlamp'].update_tag(); G['radio'].rotation_euler[1] = .022 * math.sin(t * 62) if 20.9 < t < 21.55 else 0
    # ---- what the others left behind
    o_ = ss(t, 3.98, 4.14) * (1 - ss(t, 5.17, 5.33)) + ss(t, 23.42, 23.86); ang = 6 + 96 * o_ + (3.5 * math.exp(-7 * (t - 5.33)) * abs(math.cos((t - 5.33) * 16)) if 5.33 < t < 7 else 0); G['door'].rotation_euler[2] = rad(-ang + (6 * (1 - o_) if t > 5.33 else 0)); G['doorlight'].energy = 85 * min(1., max(o_, .06)); CR.go(t); q = math.exp(-.30 * max(t - 3.6, 0)); G['helmet'].rotation_euler = (math.pi - .16 * math.cos(t * 9) * q, .16 * math.sin(t * 9) * q, 26 * (1 - math.exp(-.22 * t))); G['helmet'].location[2] = .171; u = max(t - 4.42, 0); ang_ = 90 * min(1, (u / .46) ** 2) - (7 * abs(math.sin((u - .46) * 13)) * math.exp(-6 * (u - .46)) if u > .46 else 0); G['chair'].rotation_euler[0] = -rad(ang_); G['chair'].location[2] = chair_up(rad(ang_))
    s = .9 * (1 - math.exp(-.35 * max(t - 2.5, 0))); G['mug'].location = (-2.35 + s, .10, .043); G['mug'].rotation_euler = (rad(90), s / .043, .35)
    for q, tr in zip(G['paper'], G['ptrack']): i = min(max((t - 3.0) * 60, 0), len(tr) - 1); j = int(i); q.location = tr[j][:3]; q.rotation_euler = tr[j][3:]
    # ---- work starts again
    li = 0
    for i, (e, bu, l) in enumerate(G['lamps']): v = ss(t, 23.92 + i * .30, 24.02 + i * .30); li += v / 6; bu['on'] = v; bu.update_tag(); l.energy = 100 * v; e.rotation_euler = (.03 * math.sin(t * 2.2 + i), .03 * math.sin(t * 1.7 + i), 0)
    G['fill'].energy = 62 * li; G['lampsum'] = li
    for i, e in enumerate(G['boxes']): e.location[1] = -13.0 + ((i * .80 + max(t - 24.3, 0) * .95) % 9.2)
    k = .06 + .94 * li ** 1.2
    if live:
        for mm, c_ in G.setdefault('hid', [(x, tuple(x.diffuse_color)) for x in bpy.data.materials if x.name.startswith('rk_') or x.name in ('plank', 'hall', 'orangesteel', 'bluesteel')]): mm.diffuse_color = (*(v * k for v in c_[:3]), 1)
    if cam: p, q, ln, dist = cam_at(t); c = G['cam']; c.location = p; c.rotation_quaternion = q; c.data.lens = ln; fd = pchip(cam3.FOCUS, t)[0]; c.data.dof.focus_distance = dist + fd; c.data.dof.aperture_fstop = ln / 1000 / (APER * max(dist, .4)); c.data.dof.use_dof = not live
def cam_roll(t): return rad(pchip(cam3.CAM, t)[7])
