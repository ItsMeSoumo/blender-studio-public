"""cloth.py : real cloth for shirt and shorts. args: BAKE.npz OUTFOLDER STATE(0-3) GARMENT(Shirt|Shorts) [t0 t1]
World places of every vertex for every film frame -> OUT/STATE_GARMENT.npz (int16). Runs in the background (open man_rest.blend first)."""
import bpy,bmesh,sys,os,time,math,numpy as np
from mathutils import Matrix,Vector,Quaternion
from mathutils.bvhtree import BVHTree
A=sys.argv[sys.argv.index('--')+1:]
if os.environ.get('FRAMES'): _k=int(os.environ['FRAMES'].split(',')[0]); A=['bake.npz',os.environ['OUT'],_k//2,('Shirt','Shorts')[_k%2]]
npz,out,st,g=A[0],A[1],int(A[2]),A[3]; H=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[H,os.path.dirname(H)]
import layout as Y
F=Y.FPS; SP=[(0,8.05),(8.05,27.93),(27.93,Y.CUT),(Y.CUT,Y.END)][st]; O=bpy.data.objects; S=bpy.context.scene; S.render.fps=30; T0=time.time()
d=np.load(npz); fr=d['frames']; rng=[i for i,f in enumerate(fr) if SP[0]-1e-6<=f/F<SP[1]-1e-6]; 
if len(A)>5: rng=[i for i in rng if float(A[4])<=fr[i]/F<=float(A[5])]
names=[str(n) for n in d['bones']]; pose=d['pose'][rng]; rigm=d['rig'][rng]; NF=len(rng); PRE,HOLD=40,24
if 'Rig' not in O or 'Rig' not in S.collection.all_objects:
    for o in list(O): O.remove(o)
    with bpy.data.libraries.load(H+'/cloth_src.blend') as (a_,b_): b_.objects=['Rig','Body','Shirt','Shorts']
    for o in b_.objects: S.collection.objects.link(o)
rig=O['Rig']; keep=('Rig','Body','Shirt','Shorts')
for o in list(O):
    if o.name not in keep: O.remove(o)
for n in keep[1:]: o=O[n]; o.parent=rig; o.matrix_parent_inverse=Matrix(); o.matrix_basis=Matrix(); o.hide_viewport=False; o.hide_render=False
for o in O: o.hide_set(False)
for b in rig.pose.bones: b.rotation_mode='QUATERNION'
def co(m): a=np.empty(len(m.vertices)*3,np.float32); m.vertices.foreach_get('co',a); return a.reshape(-1,3)
# ---- body: only what the cloth can touch, a little thicker under the shorts for the shirt
B=O['Body']; bm=bmesh.new(); bm.from_mesh(B.data); bm.verts.ensure_lookup_table(); dl=bm.verts.layers.deform.active; vg={v.index:v.name for v in B.vertex_groups}
def main_bone(v): q=v[dl]; k=[(w,vg[i]) for i,w in q.items() if vg.get(i) in names]; return max(k)[1] if k else ''
bad=('finger','wrist','metacarpal','toe','foot','head','jaw','eye','tongue','oris','levator','orbicularis','risorius','special','oculi','temporalis')
bmesh.ops.delete(bm,geom=[v for v in bm.verts if main_bone(v).startswith(bad)],context='VERTS'); bm.normal_update()
if g=='Shirt':
    z0=O['Shorts']; sh=co(z0.data); lo,hi=sh[:,2].min(),sh[:,2].max()
    for v in bm.verts:
        if lo+.10<v.co.z<hi+.01: v.co+=v.normal*.007
bm.to_mesh(B.data); bm.free(); c=B.modifiers.new('col','COLLISION'); B.collision.thickness_outer=.0035; B.collision.thickness_inner=.02; B.collision.cloth_friction=14; B.collision.damping=.4
O.remove(O['Shorts' if g=='Shirt' else 'Shirt'])
# ---- garment: the biggest piece is simulated, small pieces ride on it
G=O[g]; full=co(G.data); bm=bmesh.new(); bm.from_mesh(G.data); bm.verts.ensure_lookup_table(); lab=-np.ones(len(bm.verts),int); n=0
for v in bm.verts:
    if lab[v.index]>=0: continue
    q=[v]; lab[v.index]=n
    while q:
        a=q.pop()
        for e in a.link_edges:
            w=e.other_vert(a)
            if lab[w.index]<0: lab[w.index]=n; q.append(w)
    n+=1
big=np.bincount(lab).argmax(); main=np.where(lab==big)[0]; rest=np.where(lab!=big)[0]; bmesh.ops.delete(bm,geom=[v for v in bm.verts if lab[v.index]!=big],context='VERTS'); bm.to_mesh(G.data); bm.free(); m=G.data; R=co(m); m.calc_loop_triangles(); tri=np.empty(len(m.loop_triangles)*3,np.int32); m.loop_triangles.foreach_get('vertices',tri); tri=tri.reshape(-1,3)
bv=BVHTree.FromPolygons(R.tolist(),tri.tolist()); ti=[];ba=[];of=[]
def tn(P): a,b,c=P[tri[:,0]],P[tri[:,1]],P[tri[:,2]]; k=np.cross(b-a,c-a); return k/np.maximum(np.linalg.norm(k,axis=1,keepdims=True),1e-12)
N0=tn(R)
for i in rest:
    p,nn,t,_=bv.find_nearest(Vector(full[i])); a,b,c=R[tri[t]]; M=np.stack([b-a,c-a,N0[t]],1); u=np.linalg.solve(M,full[i]-a); ti.append(t);ba.append(u)
ti=np.array(ti,int); ba=np.array(ba).reshape(-1,3)
# ---- pins
z=R[:,2]; vgp=G.vertex_groups.new(name='PIN')
if g=='Shirt':
    # collar ring: border loop nearest to the neck
    a=np.array([rig.data.bones['neck01'].head_local[k] for k in range(3)]); r=np.linalg.norm((R-a)*(1,1,1.0),axis=1); w=np.clip((.155-r)/.055,0,1)
else: w=np.clip((z-(z.max()-.075))/.035,0,1)
for i,k in enumerate(w):
    if k>0: vgp.add([i],float(k),'REPLACE')
print(g,'verts',len(main),'riding',len(rest),'pinned',int((w>.99).sum()),flush=True)
c=G.modifiers.new('cloth','CLOTH'); s=c.settings; s.quality=7; s.mass=.22; s.air_damping=1.2; s.tension_stiffness=s.compression_stiffness=18; s.shear_stiffness=8; s.bending_stiffness=.35 if g=='Shirt' else 1.2; s.tension_damping=s.compression_damping=5; s.shear_damping=5; s.bending_damping=.5; s.vertex_group_mass='PIN'; s.pin_stiffness=1.; s.shrink_min=-.035 if g=='Shirt' else -.02
k=c.collision_settings; k.use_collision=True; k.distance_min=.0025; k.collision_quality=3; k.friction=9; k.use_self_collision=False; c.point_cache.frame_start=1; c.point_cache.frame_end=PRE+HOLD+NF+5
# ---- motion
Q0=np.zeros_like(pose[0]); Q0[:,3]=1
def setp(q,mw):
    rig.matrix_world=Matrix(mw.tolist())
    for n,v in zip(names,q): b=rig.pose.bones[n]; b.location=v[:3]; b.rotation_quaternion=v[3:]
def at(sc,dg=None):
    f=sc.frame_current-1
    if f<PRE:
        k=f/PRE; k=k*k*(3-2*k); a,b=Q0,pose[0].copy(); s=np.sign((a[:,3:]*b[:,3:]).sum(1)); s[s==0]=1; b[:,3:]*=s[:,None]; q=a*(1-k)+b*k; q[:,3:]/=np.linalg.norm(q[:,3:],axis=1,keepdims=True); setp(q,rigm[0])
    else: i=min(max(f-PRE-HOLD,0),NF-1); setp(pose[i],rigm[i])
bpy.app.handlers.frame_change_pre.append(at); res=np.empty((NF,len(full),3),np.float32); deps=bpy.context.evaluated_depsgraph_get(); worst=0
for f in range(1,PRE+HOLD+NF+1):
    S.frame_set(f); ev=G.evaluated_get(bpy.context.evaluated_depsgraph_get()); me=ev.data; j=f-1-PRE-HOLD
    if j>=0:
        P=co(me); mw=np.array(G.matrix_world); P=P@mw[:3,:3].T+mw[:3,3]; res[j,main]=P; 
        if len(rest): N=tn(P); t=tri[ti]; a,b,c_=P[t[:,0]],P[t[:,1]],P[t[:,2]]; res[j,rest]=a+(b-a)*ba[:,:1]+(c_-a)*ba[:,1:2]+N[ti]*ba[:,2:]
        if j: worst=max(worst,float(np.linalg.norm(res[j]-res[j-1],axis=1).max()))
    if f%25==0: print('%d/%d  %.0f s'%(f,PRE+HOLD+NF,time.time()-T0),flush=True)
lo,hi=res.min((0,1)),res.max((0,1)); q=np.round((res-lo)/(hi-lo)*65535).astype(np.uint16); os.makedirs(out,exist_ok=True); np.savez_compressed(f'{out}/{st}_{g}.npz',q=q,lo=lo,hi=hi,frames=fr[rng]); os.environ.get('FRAMES') and os.replace(f'{out}/{st}_{g}.npz',f'{out}/{_k:04d}.png'); print('frame',st,g,q.shape,'%.0f s'%(time.time()-T0),'fastest step %.3f m'%worst,'raw %.0f MB'%(q.nbytes/1e6))
