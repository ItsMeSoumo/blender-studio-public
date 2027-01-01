import bpy, math, random
import layout as Y
SRC = ('boulder_02', 'namaqualand_boulder_05')
X0, Y0, W, H, GAP = (1.28, -12.7, 0.36, 0.72, 0.14)
S_ = [(1, 0.86), (0.78, 1), (0.3, 1), (0.02, 0.84), (0.06, 0.62), (0.38, 0.52), (0.72, 0.44), (0.98, 0.26), (0.86, 0.04), (0.4, 0), (0.02, 0.12)]

def path(P, step):
    out = [P[0]]
    r = step
    for a, b in zip(P, P[1:]):
        d = math.dist(a, b)
        x = r
        while x <= d:
            out.append((a[0] + (b[0] - a[0]) * x / d, a[1] + (b[1] - a[1]) * x / d))
            x += step
        r = x - d
    return out

def build(faces=1500):
    import geo
    c = bpy.data.collections.get('SOS')
    if c:
        for o in list(c.objects):
            bpy.data.objects.remove(o)
    else:
        c = bpy.data.collections.new('SOS')
        bpy.context.scene.collection.children.link(c)
    me = []
    for n in SRC:
        m = bpy.data.meshes.get('SOS_' + n)
        if m:
            bpy.data.meshes.remove(m)
        s = bpy.data.objects[n]
        t = bpy.data.objects.new('_t', s.data)
        c.objects.link(t)
        q = t.modifiers.new('D', 'DECIMATE')
        q.ratio = min(1, faces / len(s.data.polygons))
        bpy.context.view_layer.update()
        m = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        m.name = 'SOS_' + n
        m.shade_smooth()
        bpy.data.objects.remove(t)
        me.append((m, max((max((abs(v.co[i]) for v in m.vertices)) for i in range(3))), min((v.co.z for v in m.vertices))))
    R = random.Random(7)
    k = 0
    for i, L in enumerate('SOS'):
        x0 = X0 + i * (W + GAP)
        P = [(x * W, y * H) for x, y in S_] if L == 'S' else [(W / 2 + W * 0.52 * math.sin(a), H / 2 + H * 0.5 * math.cos(a)) for a in [6.283 * j / 24 for j in range(24)]]
        for x, y in path(P, 0.108):
            m, r, z = me[R.random() < 0.5]
            o = bpy.data.objects.new('SOS_%02d' % k, m)
            k += 1
            c.objects.link(o)
            s = R.uniform(0.05, 0.066) / r
            o.scale = (s * R.uniform(0.9, 1.15), s * R.uniform(1.1, 1.5), s * R.uniform(0.9, 1.2))
            o.rotation_euler = (R.uniform(-0.2, 0.2), R.uniform(-0.2, 0.2), R.uniform(0, 6.28))
            px, py = (x0 + x + R.uniform(-0.012, 0.012), Y0 + y + R.uniform(-0.012, 0.012))
            o.location = (px, py, float(geo.ground(px, py)[0]) - z * o.scale[2] * 0.72)
    return k
_on = None

def show(on):
    global _on
    if on != _on and bpy.data.collections.get('SOS'):
        for o in bpy.data.collections['SOS'].objects:
            o.hide_render = not on
        _on = on
