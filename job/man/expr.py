import bpy, math, numpy as np
from mathutils import Matrix, Vector
SHOCK = dict(browInnerUp=1.0, browOuterUpLeft=0.85, browOuterUpRight=0.45, eyeWideLeft=2.3, eyeWideRight=2.0, jawOpen=0.52, mouthStretchLeft=0.35, mouthStretchRight=0.18, mouthLowerDownLeft=0.45, mouthLowerDownRight=0.25, mouthFrownLeft=0.22, mouthFrownRight=0.32, mouthUpperUpLeft=0.3, mouthUpperUpRight=0.12, noseSneerLeft=0.12, cheekSquintLeft=0.1)

def setk(o, d):
    K = o.data.shape_keys.key_blocks
    for k, v in d.items():
        b = K[k]
        b.slider_max = max(1, v)
        b.slider_min = min(0, v)
        b.value = v

def look_shapes(yaw, pitch):
    d = {}
    a = min(abs(yaw) / 30, 1)
    b = min(abs(pitch) / 25, 1)
    d['eyeLookOutLeft' if yaw > 0 else 'eyeLookInLeft'] = a
    d['eyeLookInRight' if yaw > 0 else 'eyeLookOutRight'] = a
    for s in ('Left', 'Right'):
        d[('eyeLookUp' if pitch > 0 else 'eyeLookDown') + s] = b
    return d

def turn_eyes(o, yaw, pitch, toe=1.5):
    n = len(o.data.vertices)
    for sd, sg in (('L', 1), ('R', -1)):
        gi = o.vertex_groups['eye.' + sd].index
        ix = [v.index for v in o.data.vertices if any((g.group == gi for g in v.groups))]
        c = np.array(o['eye' + sd])
        R = np.array(Matrix.Rotation(math.radians(yaw - sg * toe), 3, 'Z') @ Matrix.Rotation(math.radians(-pitch), 3, 'X'))
        for k in o.data.shape_keys.key_blocks:
            a = np.empty(n * 3)
            k.data.foreach_get('co', a)
            a = a.reshape(-1, 3)
            a[ix] = (a[ix] - c) @ R.T + c
            k.data.foreach_set('co', a.ravel())
