"""crab_cut.py : cuts the CC0 crab scan (src/crab_scan.blend, mm, front = -Y, up = +Z) into stiff parts: src/crab_parts.blend
Run: BLEND=src/crab_scan.blend bash ../../_shared/bl.sh crab_cut.py"""
import bpy, bmesh, os, sys
from mathutils import Vector, Matrix
D = os.path.dirname(os.path.abspath(__file__)); src = [o for o in bpy.data.objects if o.type == 'MESH'][0]; V = Vector
bm = bmesh.new(); bm.from_mesh(src.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < -14], context='VERTS')
B = bm.edges.layers.int.new('cut')
def cut(p, n, lo, hi):
    """plane p,n inside the box lo..hi becomes a wall"""
    n = V(n).normalized(); p = V(p); ins = lambda c: all(lo[i] <= c[i] <= hi[i] for i in range(3)); F = [f for f in bm.faces if any(ins(v.co) for v in f.verts)]; G = list({e for f in F for e in f.edges}) + list({v for f in F for v in f.verts}) + F
    r = bmesh.ops.bisect_plane(bm, geom=G, plane_co=p, plane_no=n, dist=1e-5); k = 0
    for e in r['geom_cut']:
        if isinstance(e, bmesh.types.BMEdge) and ins((e.verts[0].co + e.verts[1].co) / 2): e[B] = 1; k += 1
    print('cut', tuple(round(x, 1) for x in p), k, 'edges')
cut((37.6, -21, -8), (.986, .164, 0), (30, -34, -30), (46, -8, 8))          # claw arm
cut((39.8, 8, 0), (1, 0, 0), (38, -9.5, -30), (41, 12.5, 6)); cut((39.8, 20, 0), (1, 0, 0), (38, 12.5, -30), (41, 25.5, 8.7)); cut((66, 0, 0), (1, 0, 0), (64, -20, 3), (68, 9, 20)); cut((35.5, 27.5, 0), (.85, .5, 0), (30, 22, -30), (41, 36, 20))   # legs 1 2 3, paddle
cut((75.2, -37.2, -4), (.72, -.69, 0), (64, -50, -30), (90, -25, 12)); cut((71.3, -51, -5), (-.96, -.27, 0), (62, -66, -30), (80, -42, 12)); cut((42.8, -70, -4), (-1, 0, 0), (41, -80, -9.6), (45, -61.5, 8)); cut((42.8, -58, -4), (-1, 0, 0), (41, -61.5, -14), (45, -55, 8))   # wrist, palm, moving finger
cut((72.6, 16.5, 0), (.98, -.17, 0), (70, 8, -30), (76, 24, 20)); cut((87.4, 13.4, 0), (.98, -.2, 0), (84, 7, -30), (91, 20, 20)); cut((103.6, 13.5, -7.5), (-2.5, 12.5, -17), (98, 4, -30), (112, 24, 20))   # leg 3
bm.verts.ensure_lookup_table()
def flood(seed, name):
    s = min(bm.faces, key=lambda f: (f.calc_center_median() - V(seed)).length_squared); seen = {s}; st = [s]
    while st:
        f = st.pop()
        for e in f.edges:
            if e[B]: continue
            for g in e.link_faces:
                if g not in seen: seen.add(g); st.append(g)
    c = [v.co for f in seen for v in f.verts]; print(name, len(seen), 'faces', [round(min(x[i] for x in c), 1) for i in range(3)], [round(max(x[i] for x in c), 1) for i in range(3)]); return seen
P = dict(body=(20, 0, 22), arm=(55, -25, -5), wrist=(80, -45, -4), palm=(58, -62, 0), finger=(30, -72, -5), leg0=(58, 20, 0), leg1=(80, 15, 0), leg2=(96, 11, 0), leg3=(103, 20, -15), xleg1=(60, -1, 0), xleg2=(60, 8, 0), xpad=(50, 32, 0))
def seg(p, L):                                                          # distance to a line of points
    d = 1e9
    for a, b in zip(L, L[1:]): a, b = V(a), V(b); t = max(0, min(1, (p - a).dot(b - a) / (b - a).length_squared)); d = min(d, (p - a - (b - a) * t).length)
    return d
from mathutils.bvhtree import BVHTree
bvh = BVHTree.FromBMesh(bm); mid = {f: f.calc_center_median() for f in bm.faces}
R = {k: flood(P[k], k) for k in ('body', 'arm', 'wrist', 'palm', 'leg1', 'leg2', 'leg3')}
big = R['body']; ax = [(39.8, 20.5, -2), (56, 20, -.5), (73, 16.5, 0)]; R['leg0'] = {f for f in big if 39.75 < mid[f].x < 73 and seg(mid[f], ax) < (6.2 if mid[f].x < 46 else 5.6) and mid[f].y > 13 and not (mid[f].x < 46 and mid[f].z > 5.5)}
FA, PA = [(43, -70, -3), (30, -72.5, -4.5), (18, -73, -7.5), (6, -72, -10.8)], [(43, -65, -13), (30, -67.5, -13.2), (18, -69.5, -13.2), (8, -71, -13), (4, -71.5, -11.5)]
R['finger'] = {f for f in R['palm'] if mid[f].x < 42.75 and seg(mid[f], FA) < seg(mid[f], PA)}; R['palm'] -= R['finger']
def keep(f):
    c = mid[f]
    if c.x < 39.8: return not (c.y < -43 and c.z < -30)
    if c.x > 66 or c.y > 15 - (c.x - 39.8) * .325 + .4: return False
    h = bvh.ray_cast(V((c.x, c.y, 60)), V((0, 0, -1)))[0]; return h is not None and c.z > h.z - 2.8 and c.z > 3.2
R['body'] = {f for f in big if keep(f)}
print({k: len(v) for k, v in R.items()})
S = bpy.context.scene
for k in ('body', 'arm', 'wrist', 'palm', 'finger', 'leg0', 'leg1', 'leg2', 'leg3'):
    bm.faces.ensure_lookup_table(); idx = {}; vs = []; fs = []
    for f in R[k]:
        q = []
        for v in f.verts:
            if v not in idx: idx[v] = len(vs); vs.append(v.co.copy())
            q.append(idx[v])
        fs.append(q)
    b = bmesh.new(); W = [b.verts.new(c) for c in vs]; [b.faces.new([W[i] for i in q]) for q in fs]
    left, best = set(b.faces), []
    while left:
        s0 = left.pop(); st, g = [s0], [s0]
        while st:
            for e in st.pop().edges:
                for q in e.link_faces:
                    if q in left: left.discard(q); st.append(q); g.append(q)
        if len(g) > len(best): best = g
    best = set(best); bmesh.ops.delete(b, geom=[f for f in b.faces if f not in best], context='FACES'); print(k, len(b.faces), 'kept')
    if k == 'body':                                                          # half shell, mirrored: clean and even
        X0 = 2.2; bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=(X0, 0, 0), plane_no=(1, 0, 0), clear_inner=True, dist=1e-5)
        g = [e for e in b.edges if e.is_boundary and not all(abs(v.co.x - X0) < 1e-3 for v in e.verts)]; bmesh.ops.holes_fill(b, edges=g, sides=0)
        for v in b.verts: v.co.x -= X0
        bmesh.ops.mirror(b, geom=b.verts[:] + b.edges[:] + b.faces[:], axis='X', merge_dist=1e-3)
    else: bmesh.ops.holes_fill(b, edges=[e for e in b.edges if e.is_boundary], sides=0)
    bmesh.ops.triangulate(b, faces=[f for f in b.faces if len(f.verts) > 4]); bmesh.ops.recalc_face_normals(b, faces=b.faces[:]); m = bpy.data.meshes.new('CP_' + k); b.to_mesh(m); b.free(); m.shade_smooth(); o = bpy.data.objects.new('CP_' + k, m); S.collection.objects.link(o)
for o in list(bpy.data.objects):
    if not o.name.startswith('CP_'): bpy.data.objects.remove(o)
bpy.ops.outliner.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=D + '/src/crab_parts.blend', compress=True)
# exploded picture
cam = bpy.data.objects.new('C', bpy.data.cameras.new('C')); S.collection.objects.link(cam); S.camera = cam; cam.data.type = 'ORTHO'; cam.data.ortho_scale = 230; cam.data.clip_end = 1000; S.render.engine = 'BLENDER_WORKBENCH'; S.display.shading.show_cavity = True; S.display.shading.color_type = 'RANDOM'; S.render.resolution_x, S.render.resolution_y = 1000, 900; S.view_settings.view_transform = 'Standard'
for i, (k, d) in enumerate(dict(arm=(8, -8, 0), wrist=(22, -14, 0), palm=(10, -26, 0), finger=(0, -36, 6), leg0=(10, 8, 0), leg1=(17, 9, 0), leg2=(24, 10, 0), leg3=(30, 15, 0)).items()): bpy.data.objects['CP_' + k].location = d
for n, r in (('a', (.5, 0, .2)), ('b', (2.7, 0, 0)), ('c', (1.2, 0, .7))):
    from mathutils import Euler
    M = Euler(r).to_matrix(); cam.matrix_world = Matrix.Translation(V((30, -10, 0)) + M.col[2] * 400) @ M.to_4x4(); S.render.filepath = D + '/test/si/cut_%s.png' % n; bpy.ops.render.render(write_still=True)
