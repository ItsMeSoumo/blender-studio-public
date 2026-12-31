"""overlap_check.py : Full collision, clearance, climax contact, lens obstruction & loop check for v3."""
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

S = bpy.context.scene
O = bpy.data.objects

def bvh(name, dg):
    o = O[name].evaluated_get(dg)
    m = o.to_mesh()
    M = o.matrix_world
    v = [M @ x.co for x in m.vertices]
    p = [tuple(q.vertices) for q in m.polygons]
    r = (BVHTree.FromPolygons(v, p), v)
    o.to_mesh_clear()
    return r

for label, fr in (("PARKED f=600", 600), ("PRESSED f=930", 930)):
    S.frame_set(fr)
    dg = bpy.context.evaluated_depsgraph_get()
    print(f"--- CLEARANCE {label} ---")
    for n in ("Trimmer_Body", "Body_Gold_Rings", "Skeleton_Neck", "Blade_Bracket",
              "Screw_L", "Screw_R", "Power_Switch", "Body_End_Cap", "Comb_Blade", "Cutter_Blade"):
        v = bvh(n, dg)[1]
        print(f"  MINZ {n:16s} {min(q.z for q in v):+.3f}")

pairs = [
    ("Cutter_Blade", "Hair_Hero_Top"),
    ("Cutter_Blade", "Hair_Hero_Base"),
    ("Cutter_Blade", "Hair_Gap_0"),
    ("Cutter_Blade", "Hair_Gap_1"),
    ("Cutter_Blade", "Hair_Gap_2"),
    ("Comb_Blade", "Hair_Hero_Top"),
    ("Comb_Blade", "Skin_Block"),
    ("Cutter_Blade", "Skin_Block"),
    ("Cutter_Blade", "Gap_Span_Bar"),
    ("Comb_Blade", "Gap_Span_Bar"),
]
frames_scan = sorted(set(list(range(0, 1124, 4)) + list(range(570, 582)) + list(range(956, 995))))
hit = {p: [] for p in pairs}
for f in frames_scan:
    S.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    cache = {}
    for p in pairs:
        for n in p:
            if n not in cache:
                cache[n] = bvh(n, dg)[0]
        if cache[p[0]].overlap(cache[p[1]]):
            hit[p].append(f)

print("--- OVERLAPS ---")
for p, fs in hit.items():
    r = []
    for f in fs:
        if r and f - r[-1][1] <= 6:
            r[-1][1] = f
        else:
            r.append([f, f])
    if r:
        print(f"  HIT {p[0]} x {p[1]}: {[(round(a/30,2), round(b/30,2)) for a,b in r]}")
    else:
        print(f"  OK  {p[0]} x {p[1]}: NONE")

print("--- CLIMAX CONTACT & CUT HAIR CLEARANCE ---")
for f in (954, 960, 975, 984, 990, 1002):
    S.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    pv = bvh("Skin_Block", dg)[1]
    cv = bvh("Cutter_Blade", dg)[1]
    g0 = bvh("Hair_Gap_0", dg)[1]
    g1 = bvh("Hair_Gap_1", dg)[1]
    g2 = bvh("Hair_Gap_2", dg)[1]
    max_gy = max(max(q.y for q in g0), max(q.y for q in g1), max(q.y for q in g2))
    print(f"  t={f/30:.2f}s skin_top={max(q.z for q in pv):.3f} cutter_bot={min(q.z for q in cv):.3f} max_gap_hair_y={max_gy:.2f}")

S.frame_set(0); t0 = (O["Trimmer_Root"].location.copy(), O["Cutter_Carrier"].location.copy(), O["MainCam"].location.copy(), O["Cam_Target"].location.copy())
S.frame_set(1123); t1 = (O["Trimmer_Root"].location.copy(), O["Cutter_Carrier"].location.copy(), O["MainCam"].location.copy(), O["Cam_Target"].location.copy())
print("--- LOOP DIFF ---")
for lbl, a, b in zip(("Trimmer_Root", "Cutter_Carrier", "MainCam", "Cam_Target"), t0, t1):
    print(f"  {lbl:15s} diff={(a-b).length:.5f}")
