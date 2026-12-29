"""hidden muscle body: round cones fixed to the bones, joined softly. The suit is laid on it, so that no joint loses volume.
lay(o, R, po) -> new points (rig space). measure(o, R, po) -> widths in cm along every limb."""
import numpy as np
from mathutils import Vector
V = lambda *a: np.array(a, 'd')


def unit(v):
    return v / np.linalg.norm(v)


def bones(po):
    """rest frames: a = along, f = flexor side (biceps / front of the leg), s = outer side"""
    H = {k: np.array(v) for k, v in po.H.items()}; F = {}
    for q, sg in (('.L', 1), ('.R', -1)):
        S, E, W = H['upperarm' + q], H['forearm' + q], H['hand' + q]; a = unit(E - S); b = unit(W - E); f = b - a * (a @ b)
        f = unit(f) if np.linalg.norm(f) > .02 else V(0, -1, 0); f = unit(f + 0 * a); f2 = unit(f - b * (f @ b)); F['ua' + q] = (S, a, f, unit(np.cross(a, f)) * 1., np.linalg.norm(E - S)); F['fa' + q] = (E, b, f2, unit(np.cross(b, f2)), np.linalg.norm(W - E))
        T, K, A = H['thigh' + q], H['shin' + q], H['foot' + q]; a = unit(K - T); b = unit(A - K); f = V(0, -1, 0); F['th' + q] = (T, a, unit(f - a * (f @ a)), V(sg, 0, 0), np.linalg.norm(K - T)); F['sh' + q] = (K, b, unit(f - b * (f @ b)), V(sg, 0, 0), np.linalg.norm(A - K))
    return F


# bone, [(t along, flexor offset, outer offset, radius)] in metres; neighbours in a list form a round cone
ARM = [('ua', [(0.04, 0.0016, -0.0051, 0.0452), (0.24, 0.0016, -0.0034, 0.0452), (0.46, 0.0000, -0.0051, 0.0331)]),          # shoulder muscle
       ('ua', [(0.3, 0.0094, -0.0136, 0.0302), (0.56, 0.0179, -0.0127, 0.0347), (0.84, 0.0094, -0.0068, 0.0272)]),          # biceps
       ('ua', [(0.15, -0.0141, -0.0187, 0.0331), (0.42, -0.0188, -0.0136, 0.0331), (0.8, -0.0094, -0.0051, 0.0256)]),       # triceps
       ('ua', [(0.93, 0.0000, -0.0017, 0.0279), (1, -0.0188, -0.0017, 0.0196)]),                                   # elbow and its bone point
       ('fa', [(0.02, 0.0034, -0.0017, 0.0333), (0.24, 0.0059, 0.0008, 0.0385), (0.5, 0.0026, 0.0000, 0.0335), (0.93, 0.0000, -0.0017, 0.0265)]),
       ('fa', [(0.06, -0.0068, 0.0085, 0.0283), (0.28, -0.0051, 0.0102, 0.0318), (0.55, -0.0017, 0.0034, 0.0265)])]
LEG = [('th', [(.02, .004, .010, .086), (.30, .012, .008, .088), (.62, .010, .006, .074), (.92, .002, .002, .055)]),   # front of the thigh
       ('th', [(.06, -.026, .000, .086), (.45, -.022, .000, .070), (.88, -.012, .000, .050)]),                         # back of the thigh
       ('sh', [(-.03, .018, .000, .040), (.05, .020, .000, .036)]), ('th', [(.97, .002, .000, .053), (1.0, .002, 0., .053)]),   # kneecap, knee
       ('sh', [(.04, -.010, .000, .050), (.27, -.026, .002, .056), (.55, -.014, .000, .046), (.95, -.002, .000, .040)]),        # calf
       ('sh', [(.05, .012, .000, .044), (.50, .008, .000, .038), (.95, .004, .000, .036)])]
HIP = [[(.085, .050, .905, .098), (.092, .050, .850, .088)], [(.100, .000, .925, .092), (.105, .004, .860, .094)]]    # seat, hip side (rest space, his left)
GR = {'ARM': ('clav', 'upperarm', 'forearm', 'hand'), 'LEG': ('thigh', 'shin')}
BN = dict(ua='upperarm', fa='forearm', th='thigh', sh='shin')


def cones(po, q):
    """arm and leg of side q in the present pose: arrays p0, p1, r0, r1"""
    F = bones(po); H = {k: np.array(v) for k, v in po.H.items()}; C = {k: np.array(v) for k, v in po.C.items()}; Q = {k: np.array(v) for k, v in po.Q.items()}; sg = 1 if q == '.L' else -1; out = []
    pos = lambda b, p: C[b] + Q[b] @ (p - H[b])
    for T in (ARM, LEG):
        L, B = [], []
        for k, pts in T:
            O, a, f, s, ln = F[k + q]; s = s * (-sg if T is ARM else 1); b = BN[k] + q; P = [(pos(b, O + a * t * ln + f * u + s * v), r) for t, u, v, r in pts]; L += [(p[0], n[0], p[1], n[1]) for p, n in zip(P, P[1:])]; B += [b] * (len(P) - 1)
        if T is LEG:
            for pts in HIP:
                P = [(pos('hips', V(x * sg, y, z)), r) for x, y, z, r in pts]; L += [(p[0], n[0], p[1], n[1]) for p, n in zip(P, P[1:])]; B += ['hips'] * (len(P) - 1)
        out.append(tuple(np.array(c) for c in zip(*L)) + (B,))
    return out


def field(x, cn, k=.012, pen=0.):
    """soft distance of points x to the muscles, and its direction"""
    p0, p1, r0, r1 = cn[:4]; d = p1 - p0; h = np.einsum('nmk,mk->nm', x[:, None] - p0, d) / np.maximum((d * d).sum(1), 1e-9); h = np.clip(h, 0, 1); c = p0 + h[..., None] * d; v = x[:, None] - c; l = np.linalg.norm(v, axis=2) + 1e-9
    D = l - (r0 + (r1 - r0) * h) + pen; m = D.min(1, keepdims=True); w = np.exp(-(D - m) / k); s = w.sum(1, keepdims=True); g = ((w / s)[..., None] * v / l[..., None]).sum(1); return (m - k * np.log(s))[:, 0], g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-9)


class Suit:
    """weights and neighbours of the fine suit mesh, once"""
    def __init__(s, o):
        me = o.data; n = s.n = len(me.vertices); e = np.zeros(len(me.edges) * 2, 'i'); me.edges.foreach_get('vertices', e); s.a, s.b = e.reshape(-1, 2).T; s.cnt = np.maximum(np.bincount(s.a, minlength=n) + np.bincount(s.b, minlength=n), 1)[:, None]
        nm = {g.index: g.name for g in o.vertex_groups}; W = {}
        for v in me.vertices:
            for g in v.groups:
                W.setdefault(nm[g.group], np.zeros(n))[v.index] = g.weight
        s.W = W; z = np.zeros(n); r = np.zeros(n * 3); me.attributes['rest'].data.foreach_get('vector', r); s.rest = r.reshape(-1, 3); s.M = {}
        for q in ('.L', '.R'):
            sg = 1 if q == '.L' else -1; g = lambda k: W.get(k + q, z); arm = np.clip(1.15 * (g('upperarm') + g('forearm')) + .8 * g('clav') + .2 * g('hand'), 0, 1); hz = s.rest[:, 2]; leg = np.clip(1.15 * (g('thigh') + g('shin')) + W.get('hips', z) * (s.rest[:, 0] * sg > -.01) * np.clip((.985 - hz) / .05, 0, 1), 0, 1); s.M[q] = (arm, leg * np.clip((hz - .13) / .06, 0, 1), np.clip((hz - .30) / .20, 0, 1))
        s.dirs = None
        s.hand = sum(W.get('hand' + q, z) for q in ('.L', '.R'))

    def pen(s, B, i):
        """a point belongs to the muscles of its own bones; the others count less, so that an inner fold stays inside"""
        z = np.zeros(s.n); return np.stack([.07 * (1 - np.clip(3. * (s.W.get(b, z) + (.0 if b[:3] != 'upp' else .8 * s.W.get('clav' + b[-2:], z)) + (0 if b != 'hips' else 0))[i], 0, 1)) for b in B], 1)

    def out(s, po):
        """outward direction of every point: its rest direction from the bone, turned with the bones"""
        F = bones(po)
        if s.dirs is None:
            s.dirs = []
            for q in ('.L', '.R'):
                for k, off in (('ua', (.0, -.012)), ('fa', (.004, .0)), ('th', (.004, .004)), ('sh', (-.008, .0))):
                    O, a, f, sd, L = F[k + q]; sg = 1 if q == '.L' else -1; sd = sd * (-sg if k in ('ua', 'fa') else 1); x = s.rest - O - f * off[0] - sd * off[1]; t = np.clip(x @ a, 0, L); v = x - np.outer(t, a); v = v - .8 * np.outer(v @ a, a); v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-9
                    s.dirs.append((BN[k] + q, v, s.W[BN[k] + q][:, None]))
        G = sum(w * (v @ np.array(po.Q[b]).T) for b, v, w in s.dirs); z = np.zeros(s.n)
        for b, like in (('hips', 'thigh'), ('clav.L', 'upperarm.L'), ('clav.R', 'upperarm.R'), ('hand.L', 'forearm.L'), ('hand.R', 'forearm.R')):
            for bb, v, w in s.dirs:
                if bb.startswith(like): G = G + .5 * s.W.get(b, z)[:, None] * ((s.rest[:, 0] * (1 if bb.endswith('L') else -1) > 0)[:, None]) * (v @ np.array(po.Q[b]).T)
        return G / (np.linalg.norm(G, axis=1, keepdims=True) + 1e-9)

    def smooth(s, D, it, k=.6):
        for _ in range(it):
            D = D + k * (np.stack([np.bincount(s.a, D[s.b, i], s.n) + np.bincount(s.b, D[s.a, i], s.n) for i in range(3)], 1) / s.cnt - D)
        return D


def folds(S, X, po, G, amp=.0165, lam=.052):
    """loose overall: the cloth hangs a little below the limb, and rings of folds grow at elbow, knee and hip when they bend. Fixed to the cloth (rest space), so nothing swims."""
    F = bones(po); X = X.copy()
    for q in ('.L', '.R'):
        arm, leg, _t = S.M[q]
        for w, u, l, reach, A in ((arm, 'ua', 'fa', .135, 1.7), (leg, 'th', 'sh', .125, 1.15), (leg, None, 'th', .115, 1.1)):
            O, a2, f, sd, L = F[l + q]; d2 = np.array(po.Q[BN[l] + q]) @ a2
            if u: a1 = F[u + q][1]; d1 = np.array(po.Q[BN[u] + q]) @ a1; own = np.clip(S.W[BN[u] + q] + S.W[BN[l] + q], 0, 1)
            else: a1 = a2; d1 = np.array(po.Q['hips']) @ a2; own = np.clip(S.W['thigh' + q] + S.W['hips'] * (np.abs(S.rest[:, 0]) > .03), 0, 1)
            inn = d2 - d1; bend = np.clip(np.linalg.norm(inn) / 1.25, 0, 1); gi = G @ (inn / (np.linalg.norm(inn) + 1e-6)); side = np.clip(.45 + .8 * gi, .12, 1) * (1 - .75 * np.clip((gi - .55) / .4, 0, 1)); x = S.rest - O; along = x @ unit(a1 + a2); ph = np.arctan2(x @ sd, x @ f)
            wave = 2 * np.pi * (along / lam + .30 * np.sin(2 * ph + 1.3) + .22 * np.sin(3 * ph + 31 * along) + .15 * np.sin(5 * ph - 47 * along)); c = (.5 + .5 * np.sin(wave)) ** 1.6 - .36; size = .72 + .45 * np.sin(23 * along + 2 * ph)
            X += G * (A * amp * (.25 + .75 * bend) * side * size * c * np.exp(-(along / reach) ** 2) * w * own)[:, None]
        sag = np.clip(-G[:, 2], 0, 1) ** 1.5; X[:, 2] -= .009 * sag * arm * np.clip(1 - S.hand * 8, 0, 1); X[:, 2] -= .007 * sag * leg * np.clip(S.W['thigh' + q] * 1.4, 0, 1)
    return X


def lay(S, R, po, margin=.005, loose=(.010, .030), pull=.6):
    R = np.array(R, 'd'); X = R.copy(); G = S.out(po); CN = {q: cones(po, q) for q in ('.L', '.R')}
    for ps, it in ((1., 8), (1., 5), (.7, 2)):
        D = np.zeros_like(X)
        for q in ('.L', '.R'):
            arm, leg, tight = S.M[q]
            for (w, cn, lo, ls) in ((arm, CN[q][0], np.ones(S.n) * .8, loose[0]), (leg, CN[q][1], tight * .4, loose[1])):
                i = np.nonzero(w > .03)[0]; x = X[i].copy(); pn = S.pen(cn[4], i); d, g = field(x, cn, pen=pn); far = (d > ls) & (d < .07) & (w[i] > .6); pl = -g * ((d - ls) * pull * lo[i] * far)[:, None]
                j = np.nonzero(d < margin)[0]; dj = d[j]
                for _ in range(5):
                    if not len(j): break
                    x[j] += G[i[j]] * np.clip(margin - dj, 0, .05)[:, None]; dj, _g = field(x[j], cn, pen=pn[j]); k = dj < margin - .0004; j, dj = j[k], dj[k]
                D[i] += (x - X[i] + pl) * (w[i] * ps)[:, None]
        X = X + S.smooth(D, it) * (1 - np.clip(S.hand, 0, 1))[:, None]
    c = np.zeros(S.n)                    # inside of a sharp bend: smooth the crease itself
    for q in ('.L', '.R'):
        for up, jt, lo, w in (('upperarm', 'forearm', 'hand', S.M[q][0]), ('thigh', 'shin', 'foot', S.M[q][1])):
            A, E, B = (np.array(po.C[k + q]) for k in (up, jt, lo)); inn = unit(A - E) + unit(B - E); b = np.clip(np.linalg.norm(inn) - .5, 0, 1); c = np.maximum(c, w * b * np.exp(-(np.linalg.norm(X - E - unit(inn) * .05, axis=1) / .085) ** 2) * np.clip(G @ unit(inn) * 1.5 + .3, 0, 1))
    c = np.clip(c * 1.6, 0, 1)[:, None]
    for _ in range(4):
        X = X + .5 * c * (np.stack([np.bincount(S.a, X[S.b, i], S.n) + np.bincount(S.b, X[S.a, i], S.n) for i in range(3)], 1) / S.cnt - X)
    X = folds(S, X, po, G)
    for _ in range(9):                   # no knots in the innermost crease
        X = X + .6 * c * (np.stack([np.bincount(S.a, X[S.b, i], S.n) + np.bincount(S.b, X[S.a, i], S.n) for i in range(3)], 1) / S.cnt - X)
    return X.astype('f')


def widths(S, R, po):
    """mean width (cm) of the suit across the bone, at places along the limb"""
    out = {}
    for b, e, pl in (('thigh', 'shin', (.25, .5, .85)), ('shin', 'foot', (.10, .30, .6)), ('upperarm', 'forearm', (.25, .55, .88)), ('forearm', 'hand', (.12, .3, .8))):
        for q in ('.L', '.R'):
            A, B = np.array(po.C[b + q]), np.array(po.C[e + q]); L = np.linalg.norm(B - A); u = (B - A) / L; m = (S.W[b + q] + (S.W[e + q] if b in ('thigh', 'upperarm') else S.W[{'shin': 'thigh', 'forearm': 'upperarm'}[b] + q])) > .7; P = R[m] - A; t = P @ u / L; r = []
            for c in pl:
                x = P[np.abs(t - c) < .05]
                if len(x) < 6: r.append(None); continue
                x = x - np.outer(x @ u, u); r1 = unit(np.cross(u, V(.3, .5, .8))); r2 = np.cross(u, r1); r.append(round(float(np.mean([np.ptp(x @ (r1 * np.cos(h) + r2 * np.sin(h))) for h in np.linspace(0, np.pi, 12, False)]) * 100), 1))
            out[b + q] = r
    return out


def belt_out(o, po, gap=.007):
    """the raised thighs push belt and pouches outwards. Small parts move as a whole, the strap bends. Written once into the rest shape."""
    import cloth as CL
    me = o.data; n = len(me.vertices); X = CL.points(o).astype('d'); par = np.arange(n); e = np.zeros(len(me.edges) * 2, 'i'); me.edges.foreach_get('vertices', e); e = e.reshape(-1, 2)
    key = {}; r = np.round(X, 4)
    for i in range(n): e = e if key.setdefault(tuple(r[i]), i) == i else np.vstack((e, (i, key[tuple(r[i])])))
    while True:
        p2 = par.copy(); np.minimum.at(p2, e[:, 0], par[e[:, 1]]); np.minimum.at(p2, e[:, 1], par[e[:, 0]]); p2 = p2[p2]
        if (p2 == par).all(): break
        par = p2
    D = np.zeros((n, 3)); cnt = np.maximum(np.bincount(e.ravel(), minlength=n), 1)[:, None]; info = []
    for q in ('.L', '.R'):
        cn = cones(po, q)[1]; k = [i for i, b in enumerate(cn[4]) if b.startswith('thigh')]; cn = tuple(c[k] for c in cn[:4]); d, g = field(X, cn); push = np.clip(gap - d, 0, .08)
        g = g - np.outer(g @ np.array(po.Q['hips'])[:, 2], np.array(po.Q['hips'])[:, 2]) * .7; g /= np.linalg.norm(g, axis=1, keepdims=True) + 1e-9
        for c in np.unique(par):
            m = par == c; size = float(np.linalg.norm(np.ptp(X[m], axis=0)))
            if push[m].max() <= 0: continue
            if size < .34:
                w = push[m] ** 2; v = (g[m] * w[:, None]).sum(0); D[m] += unit(v) * push[m].max()
            else: D[m] += g[m] * push[m][:, None]
            info.append((q, int(m.sum()), round(size, 2), round(float(push[m].max()), 3)))
    big = np.array([np.linalg.norm(np.ptp(X[par == c], axis=0)) >= .34 for c in par])[:, None]
    for _ in range(25):
        S_ = np.stack([np.bincount(e[:, 0], D[e[:, 1], i], n) + np.bincount(e[:, 1], D[e[:, 0], i], n) for i in range(3)], 1) / cnt; D = np.where(big, np.maximum(np.linalg.norm(S_, axis=1), 1e-9)[:, None] * S_ / (np.linalg.norm(S_, axis=1, keepdims=True) + 1e-9), D)
    nm = {g.index: g.name for g in o.vertex_groups}; co = np.zeros(n * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    for v in me.vertices:
        A = sum((g.weight * np.array(po.Q[nm[g.group]]) for g in v.groups if nm[g.group] in po.Q), np.zeros((3, 3))); co[v.index] += np.linalg.solve(A, D[v.index]) if abs(np.linalg.det(A)) > .05 else 0
    me.vertices.foreach_set('co', co.ravel()); me.update(); print('belt', info)
