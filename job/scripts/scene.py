"""The still and the clip share this scene. build(pose) -> dict. Command line: scene.py -- clay|still [--pose=KNEEL] [--q=.5] [--sp=32] [--out=name] [--crop=x0,x1,y0,y1]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, math
from mathutils import Vector, Matrix
import numpy as np
import rb, body as BD, pose as PO, room as RM, cable as CB, cloth as CL, limbs as LB
arg = lambda k, d: next((a[len(k) + 3:] for a in sys.argv if a.startswith('--' + k + '=')), d)
YAW = 50.
SHIFT = (-.02, 0, 0)
CAM = dict(loc=(1.06, -2.95, .98), tgt=(.262, -.24, .705), lens=60)


CORD = lambda h: [(h.x + .035, h.y + .03, h.z * .45), (.350, -.03, .006), (.372, .16, .006), (.345, .36, .006), (.27, .52, .006), (.10, .58, .012)]


def build(pose, sub=2, bomb=8., light=1., suit=None):
    rb.clear(); X = BD.build(sub=2 if suit else sub); rig = X['rig']; rig.rotation_euler[2] = math.radians(YAW); rig.location = SHIFT; bpy.context.view_layer.update()
    cx, cy, cr = .624, -.27, 84.; top = .340 * 1.0; RM.crate((cx, cy, 0), cr); RM.BOMB_S = 1.42; RM.BOMB = Vector((cx - .02, cy - .165, top)); RM.BOMB_ROT = math.radians(bomb)
    RM.PATH = [(cx + .02, cy - .08, top + .05), (cx + .05, cy + .02, top + .012), (cx + .02, cy + .12, top + .009), (cx + .06, cy + .24, top + .009), (cx + .06, cy + .36, top + .02), (cx + .07, cy + .44, top - .10), (cx + .06, cy + .47, .08), (cx + .09, cy + .55, .0075), (cx - .02, cy + .75, .0075)]
    X['B'] = RM.build('teal', light); X['po'] = po = PO.Poser(rig); po.put(pose); hw = rig.matrix_world @ po.C['hand.L']; X['plug'], X['cord'] = CB.add(X, po, CORD(hw))
    if suit:
        sm = BD.P + '/work/suitmesh.npz'; CL.exact(X['cloth'], sm) if os.path.exists(sm) else CL.fine(X['cloth']); CL.freeze(X, np.load(suit)); LB.belt_out(X['belt'], po)
    dim_head(X, light); X['cam'] = rb.camera(CAM['loc'], CAM['tgt'], CAM['lens']); return X


def dim_head(X, light, k=.40):
    """the head gets its own, weaker sun (light linking), so that roundness and scratches show"""
    s = bpy.data.objects['sun']; L = [X['head'], X['neck']] + [c for c in X['head'].children]; A = bpy.data.collections.new('no_sun'); C = bpy.data.collections.new('head_sun')
    for o in L:
        A.objects.link(o); C.objects.link(o)
    for c in A.collection_objects:
        c.light_linking.link_state = 'EXCLUDE'
    s2 = s.copy(); s2.data = s.data.copy(); s2.name = 'sun_head'; rb.link(s2); s2.data.energy *= k; s.light_linking.receiver_collection = A; s2.light_linking.receiver_collection = C


def look(S):
    S.view_settings.view_transform = 'Filmic'; S.view_settings.look = 'High Contrast'; S.view_settings.exposure = 0.


def clay(S, w, h):
    S.render.engine = 'BLENDER_WORKBENCH'; d = S.display.shading; d.light = 'STUDIO'; d.color_type = 'MATERIAL'; d.show_cavity = True; d.show_shadows = True; S.view_settings.view_transform = 'Standard'; S.render.resolution_x, S.render.resolution_y = w, h


def cycles(S, w, h, sp):
    S.render.engine = 'CYCLES'; c = S.cycles; c.samples = sp; c.use_denoising = True; c.max_bounces = 5; c.use_adaptive_sampling = True; c.adaptive_threshold = .02; look(S); S.render.resolution_x, S.render.resolution_y = w, h


if __name__ == '__main__':
    mode = sys.argv[sys.argv.index('--') + 1]; S = bpy.context.scene; P = getattr(PO, arg('pose', 'KNEEL')); q = float(arg('q', '.5')); out = arg('out', mode)
    f = BD.P + '/work/suit_%s.npy' % arg('pose', 'KNEEL'); X = build(P, sub=1 if mode == 'clay' else 2, suit=f if os.path.exists(f) and '--nosuit' not in sys.argv else None); po = X['po']; print('twist', po.twist, 'wrist', po.wrist, 'hc', po.hc, 'hands', po.C['hand.L'], po.C['hand.R'])
    if mode == 'clay':
        for m in bpy.data.materials:
            if m.name.startswith('digit') or m.name.startswith('case'): pass
        clay(S, int(1080 * q), int(1920 * q)); rb.shot(BD.P + '/work/%s_cam.png' % out); cam = X['cam']; hw = X['rig'].matrix_world @ po.hc
        cam.location = (-2.2, -2.4, 1.1); cam.data.lens = 42; rb.aim(cam, (.1, 0, .6)); rb.shot(BD.P + '/work/%s_s1.png' % out); cam.location = (3.4, -.9, 1.1); rb.aim(cam, (.1, 0, .6)); rb.shot(BD.P + '/work/%s_s2.png' % out)
        cam.location = hw + Vector((.35, -1.1, -.10)); cam.data.lens = 60; rb.aim(cam, hw + Vector((0, 0, -.12))); rb.shot(BD.P + '/work/%s_chin.png' % out)
    else:
        cycles(S, int(1080 * q), int(1920 * q), int(arg('sp', '32'))); cr = arg('crop', '')
        if cr:
            r = S.render; r.use_border = True; r.use_crop_to_border = True; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = map(float, cr.split(','))
        rb.shot(BD.P + '/work/%s.png' % out)
