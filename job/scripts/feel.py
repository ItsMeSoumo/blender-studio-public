"""six feelings without a face. Used by render.py feel; live: color(range(6), folder, 0, print) makes grey pictures"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
import rb, cloth as CL, limbs as LB, body as BD, pose as PO, room as RM, scene as SC
mk, S0, H, K = PO.mk, PO.STAND, PO.HAND, PO.KNEEL
F = dict(
 tired=(mk(PO.TIRED, head=(38, -12, -5), chest=(20, 3, -2), shrug_L=(-12, 13), shrug_R=(-13, 13)), .01, 0),
 kind=(mk(S0, hips_r=(9, 0, -4), hips=(0, .035, .888), spine=(7, 0, -2), chest=(9, 0, -2), head=(24, 14, -8), shrug_L=(0, 10), shrug_R=(0, 10), a_L=(.075, .015, .102), a_R=(-.075, .015, .102), h_L=(.085, -.255, 1.03), f_L=(-1, -.25, -.30), p_L=(-.2, 1, .1), e_L=(1, .35, -.3), h_R=(-.085, -.285, 1.04), f_R=(1, -.20, -.30), p_R=(.2, 1, .1), e_R=(-1, .35, -.3), c_L=H['flat'], c_R=H['relaxed']), .4, 0),
 thinking=(mk(S0, hips=(-.03, .01, .890), hips_r=(-2, 4, 0), spine=(4, -3, 0), chest=(8, -3, 0), head=(20, 16, -10), shrug_R=(5, 12), a_L=(.15, -.06, .102), ft_L=(0, 0, 22), hs_R='h', h_R=K['h_R'], f_R=K['f_R'], p_R=K['p_R'], e_R=(-.45, -.5, -1), c_R=K['c_R'], h_L=(-.075, -.255, 1.095), f_L=(-1, -.10, .15), p_L=(.05, .5, 1), e_L=(1, .1, -.5), c_L=H['relaxed']), 1., 1),
 embarrassed=(mk(S0, hips=(.02, .01, .888), hips_r=(0, -3, 8), spine=(8, -4, 6), chest=(12, -5, 6), head=(32, -16, 24), shrug_L=(10, 14), shrug_R=(12, 4), a_L=(.06, .01, .102), a_R=(-.075, .015, .102), ft_L=(0, 0, -10), ft_R=(0, 0, 10), k_L=(-.15, -1, 0), k_R=(.15, -1, 0), hs_R='h', h_R=(-.165, .050, -.115), f_R=(.55, .80, .15), p_R=(.80, -.55, 0), e_R=(-1, -.25, .15), c_R=H['relaxed'], h_L=(.215, -.13, .82), f_L=(-.35, -.35, -1), p_L=(-.9, .4, .1)), .2, 0),
 proud=(mk(S0, hips=(0, -.02, .892), hips_r=(-6, 0, 0), spine=(-7, 0, 0), chest=(-12, 0, 0), head=(-12, -4, -8), shrug_L=(3, -12), shrug_R=(3, -12), a_L=(.20, .0, .102), a_R=(-.20, .0, .102), ft_L=(0, 0, 22), ft_R=(0, 0, -22), h_L=(.205, -.075, 1.045), f_L=(-.55, -.45, -.65), p_L=(-.75, .45, .35), e_L=(1, .45, 0), h_R=(-.205, -.075, 1.045), f_R=(.55, -.45, -.65), p_R=(.75, .45, .35), e_R=(-1, .45, 0), c_L=H['fist'], c_R=H['fist']), 1., 0),
 scared=(mk(S0, hips=(.02, .10, .800), hips_r=(12, 0, -10), spine=(10, 3, -8), chest=(6, 4, -10), head=(4, -9, 12), shrug_L=(20, 14), shrug_R=(20, 14), a_L=(.14, -.10, .102), a_R=(-.13, .20, .102), ft_R=(0, 0, -25), h_L=(.190, -.330, 1.345), f_L=(.12, -.10, 1), p_L=(-.10, -1, -.05), e_L=(.6, .2, -1), h_R=(-.215, -.300, 1.300), f_R=(-.12, -.10, 1), p_R=(.10, -1, -.05), e_R=(-.6, .2, -1), c_L=H['open'], c_R=H['open'], sp_L=9., sp_R=9.), .01, 0))


def color(L, out, sp, done):
    import time
    rb.clear(); X = BD.build(sub=2); RM.stage('teal'); SC.dim_head(X, 1.); po = PO.Poser(X['rig']); S = bpy.context.scene; h = X['head']; o = CL.fine(X['cloth']); T = LB.Suit(o); m = o.modifiers[0]; me = o.data
    import numpy as np
    rest = np.zeros(T.n * 3); me.vertices.foreach_get('co', rest); rb.camera((-.9, -4.3, 1.25), (0, 0, .915), 84)
    if sp: SC.cycles(S, 600, 920, sp)
    else: SC.clay(S, 300, 460)
    for f in L:
        t = time.time(); P, l, d = list(F.values())[f]; m.show_viewport = m.show_render = True; me.vertices.foreach_set('co', rest); me.update(); po.put(P); r = LB.lay(T, CL.points(o), po); m.show_viewport = m.show_render = False; me.vertices.foreach_set('co', r.ravel()); me.update()
        h['level'], h['dots'], h['dotp'] = float(l), float(d), 1.; h.update_tag(); rb.shot('%s/%04d.png' % (out, f)); done(f, t)
