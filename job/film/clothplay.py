import numpy as np, os, bpy
D = os.path.dirname(os.path.abspath(__file__))
DIR = None
_c = {}

def use(d):
    global DIR
    DIR = d
    _c.clear()

def load(st, g):
    k = (st, g)
    if k not in _c:
        p = f'{DIR}/{st}_{g}.npz'
        if not os.path.exists(p):
            _c[k] = None
        else:
            for q in list(_c):
                if q[1] == g:
                    del _c[q]
            d = np.load(p)
            _c[k] = (d['q'], d['lo'], d['hi'], {int(f): i for i, f in enumerate(d['frames'])})
    return _c[k]

def get(f, st, g):
    d = load(st, g)
    if d is None:
        return None
    q, lo, hi, ix = d
    f = int(f)
    f = min(max(f, min(ix)), max(ix))
    return q[ix[f]].astype(np.float32) / 65535 * (hi - lo) + lo

def put(f, st):
    for g in ('Shirt', 'Shorts'):
        P = get(f, st, g)
        o = bpy.data.objects[g]
        if P is None or len(P) != len(o.data.vertices):
            continue
        for m in o.modifiers:
            if m.type == 'ARMATURE' and m.show_render:
                m.show_render = m.show_viewport = False
        if o.parent:
            o.parent = None
        o.matrix_world.identity()
        o.data.vertices.foreach_set('co', P.astype(np.float32).ravel())
        o.data.update()
