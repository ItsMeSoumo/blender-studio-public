import bpy, numpy as np
JY = [-0.2, -0.15, -0.12, -0.095, -0.06, -0.02, 0.01, 0.06, 0.12]
JZ = [1.562, 1.562, 1.559, 1.556, 1.575, 1.598, 1.612, 1.625, 1.632]

def fix(m):
    me = m.data
    n = len(me.vertices)
    co = np.empty(n * 3)
    (me.shape_keys.key_blocks['Basis'].data if me.shape_keys else me.vertices).foreach_get('co', co)
    co = co.reshape(-1, 3)
    nm = [g.name for g in m.vertex_groups]
    hd = m.vertex_groups['head']
    ch = 0
    arm = m.parent or next((x.object for x in m.modifiers if x.type == 'ARMATURE' and x.object), None) or next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    names = {b.name for b in arm.data.bones}
    for v in me.vertices:
        g0 = {nm[g.group]: g.weight for g in v.groups}
        bones = {k: w for k, w in g0.items() if k in names}
        if any((k.startswith('eye') and w > 0.5 for k, w in bones.items())):
            continue
        x, y, z = co[v.index]
        s = z - np.interp(y, JY, JZ)
        h = min(1, max(0, (s + 0.045) / 0.045))
        h = h * h * (3 - 2 * h)
        if h <= 0:
            continue
        rest = {k: w for k, w in bones.items() if k != 'head'}
        T = sum(rest.values())
        if T <= 1e-06:
            continue
        for k, w in rest.items():
            q = w / T * (1 - h)
            if q > 0.0001:
                m.vertex_groups[k].add([v.index], q, 'REPLACE')
            else:
                m.vertex_groups[k].remove([v.index])
        hd.add([v.index], float(h), 'REPLACE')
        ch += 1
    m['headweights'] = 1
    me.update()
    return ch
if __name__ != 'headweights':
    print('vertices changed', fix(bpy.data.objects['Man']))
