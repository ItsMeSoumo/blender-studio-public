
import bpy,math,sys,os
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0]=[p for p in (P,P+'/props',P+'/world') if p not in sys.path]
from mathutils import Vector as V,Matrix,Quaternion
import layout as Y,props
O=bpy.data.objects
PICK=33.36
def placed(loc,face,up=(0,0,1)):
    u=V(up).normalized(); f=V(face); f=(f-u*f.dot(u)).normalized(); y=-f; x=y.cross(u); m=Matrix((x,y,u)).transposed().to_4x4(); m.translation=V(loc); return m
def thigh():
    """middle of his left thigh (top side) and its direction towards the knee"""
    a=O['Rig']; b=a.pose.bones; h=a.matrix_world@b['upperleg01.L'].head; k=a.matrix_world@b['lowerleg01.L'].head; d=(k-h).normalized(); return h.lerp(k,.56),d
def crab(t):
    r=O.get('CRAB_ROOT')
    if not r: return
    x,y=Y.CRAB; g=lambda u,v:Y.beach_z(u,v)
    if t<27.6:
        r.matrix_world=placed((x,y,g(x,y)+.002),(-.5,-.86,0)); 
        if 13.75<t<15.4: props.crab(t,'dance',beat0=13.75,bpm=112)
        elif 9.<t<=13.75: props.crab(t-9.,'look_up')
        else: props.crab(t,'idle')
    elif t<Y.CUT-1e-6:
        r.matrix_world=placed((x,y,g(x,y)+.002),(-.18,-.98,0))
        if t<PICK: props.crab(t,'dance')
        else: props.crab(t,'offended',start=PICK)
    else:
        c,d=thigh(); s=d.cross(V((0,0,1))).normalized(); up=(s.cross(d)).normalized(); up=up if up.z>0 else -up; R=.088
        r.matrix_world=placed(c+up*(R-.012),(-.02,-1,-.02),up*.55+V((0,0,.45))); inv=r.matrix_world.inverted()
        def gr(u,v):
            q=r.matrix_world@V((u,v,0)); w=(q-c); o=w.dot(s); return max(-.05,(math.sqrt(max(R*R-o*o,0))-R)*1.0-.004)
        props.crab(max(0,t-44.3),'stare',ground=gr,spread=.62)
def bagpos(t):
    import geo
    v=geo.bag_path(t); return v
def bag(t):
    r=O.get('BAG_ROOT')
    if not r or t<Y.CUT-1e-6: return
    r.matrix_world=bagm(t)
def bagm(t):
    v=bagpos(t); ang=v[3] if len(v)>3 else 0; return Matrix.Translation(V(v[:3])+V((0,0,(.058+.015*(1-min(1,max(0,(t-39.9)/.7))))+.012*math.sin(t*5)*(1-min(1,max(0,(t-39.6)/.6))))))@Matrix.Rotation(math.radians(200)+ang,4,'Z')@Matrix.Rotation(.10*math.sin(t*2.1)*max(0,1-(t-Y.CUT)/2.4),4,'X')
def bank(t):
    """inside the bag: lies behind the clear window"""
    r=O.get('BAG_ROOT'); s=O.get('BAG_BANK_PLACE')
    if s: return s.matrix_world.copy()
    v=bagpos(t); return Matrix.Translation(V(v[:3])+V((0,-.02,.12)))@Matrix.Rotation(1.2,4,'X')
def crab_key(t,f):
    if t<PICK: props.crab(t,'dance',frame=f)
    else: props.crab(t,'offended',start=PICK,frame=f)
def at(t): crab(t); bag(t)
