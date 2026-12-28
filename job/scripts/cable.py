"""his own power cable: plug in the left hand (or hanging from the belt), cord to the belt at his back. All in rig space at rest, then parented."""
import bpy, math
from mathutils import Vector, Matrix
import rb, mats as M
from tools import turn


def to_bone(o, rig, bone):
    bpy.context.view_layer.update(); mw = o.matrix_world.copy(); o.parent = rig; o.parent_type = 'BONE'; o.parent_bone = bone; bpy.context.view_layer.update(); o.matrix_world = mw


def rest(o):
    me = o.data; n = len(me.vertices)
    for k, v in (('up', 0.), ('edge', 0.), ('ao', 1.)):
        me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', [v] * n)
    a = me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', [c for v in me.vertices for c in v.co])


def plug(name='plug', col=(.95, .55, .01)):
    """axis +Z = pins; origin = middle of the grip"""
    blk, st = M.rubber('plug_rubber', (.016, .016, .018), 5., .8, .5), M.metal('plug_pin', (.62, .60, .56), .24, 6.)
    a = turn('pl', [(0, -.030), (.0085, -.030), (.0100, -.022), (.0150, -.010), (.0180, .004), (.0185, .018), (.0205, .022), (.0205, .030), (0, .030)], blk, r=.002, seg=40); a.scale = (1, .80, 1)
    P = [a]
    for x in (-.0095, .0095):
        p = turn('pin', [(0, .028), (.0024, .028), (.0024, .047), (.0010, .0495), (0, .0495)], st, r=.0008, seg=20); p.location.x = x; P.append(p)
    for i in range(4):
        P.append(turn('relief', [(.0, -.033 - i * .0065), (.0078 - i * .0007, -.033 - i * .0065), (.0078 - i * .0007, -.0290 - i * .0065), (0, -.0290 - i * .0065)], blk, r=.0008, seg=24))
    o = rb.join(name, P); o.data.shade_smooth(); o.data.set_sharp_from_angle(angle=.6); rest(o); return o


def add(X, po, mid, hand='L', col=(.92, .50, .012)):
    """call in the finished start pose. mid = world points of the cord between the hand and the belt (on the floor)"""
    rig = X['rig']; k = '.' + hand; H = po.H; f, p = po.f0[hand], po.p0[hand]; side = (H['index1' + k] - H['little1' + k]).normalized()
    c = H['hand' + k].lerp(H['middle1' + k], .86) + p * .034 + f * .012; o = plug(); pose = po.C['hand' + k] + po.Q['hand' + k] @ (c - H['hand' + k]); ax = po.Q['hand' + k] @ side
    q = ax.to_track_quat('Z', 'Y').to_matrix(); o.matrix_world = rig.matrix_world @ Matrix.Translation(pose) @ q.to_4x4(); to_bone(o, rig, 'hand' + k)
    e = o.matrix_world @ Vector((0, 0, -.050)); d = (o.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized(); hip = rig.matrix_world @ (po.C['hips'] + po.Q['hips'] @ (Vector((.10, .155, .985)) - H['hips']))
    pts = [e, e + d * .04, e + d * .09 + Vector((0, 0, -.03))] + [Vector(m) for m in mid] + [hip + Vector((0, .10, -.16)), hip + Vector((0, .05, -.02)), hip]
    m = M.simple('cord_robot', col, .42, coat=.15); cu = rb.tube('robot_cord', [tuple(v) for v in pts], .0042, m, res=5); n = len(pts)
    for name, bone, idx in (('h', 'hand' + k, (0, 1, 2)), ('m', 'hand' + k, (3,)), ('b', 'hips', (n - 3, n - 2, n - 1))):
        hk = cu.modifiers.new(name, 'HOOK'); hk.object = rig; hk.subtarget = bone; hk.vertex_indices_set(list(idx)); hk.strength = .45 if name == 'm' else 1.
        hk.matrix_inverse = (rig.matrix_world @ rig.pose.bones[bone].matrix).inverted() @ cu.matrix_world
    return o, cu
