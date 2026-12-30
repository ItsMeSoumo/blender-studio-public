
import math
ONE=('jawOpen','browInnerUp','mouthPucker','mouthFunnel','cheekPuff','mouthClose','mouthRollLower','mouthRollUpper','mouthShrugLower','mouthShrugUpper','jawForward','jawLeft','jawRight','mouthLeft','mouthRight')
def mk(**k):
    d={}
    for n,v in k.items():
        if n in ONE or n.endswith('Left') or n.endswith('Right'): d[n]=v
        else: d[n+'Left']=d[n+'Right']=v
    return d
def E(gaze=(0,0),head=(0,0,0),**k): return dict(shapes=mk(**k),gaze=gaze,head=head)
EMO=dict(
 soft=E(mouthSmile=0.95,mouthDimple=0.25,cheekRaiser=0.40,browOuterUp=0.25,eyeSquint=0.10,browInnerUp=0.45,gaze=(0, 0),head=(0, 0, 3)),
 neutral  =E(eyeBlink=.06,mouthSmile=.35),
 smile=E(mouthSmile=1.45,mouthStretch=.35,mouthDimple=.45,cheekSquint=.40,browOuterUp=.15,browInnerUp=.10,eyeSquint=.25,head=(0,0,3)),
 joy=E(mouthSmile=1.08,mouthUpperUp=0.52,mouthStretch=0.18,mouthDimple=0.20,mouthLowerDown=0.70,cheekRaiser=0.35,noseWide=0.70,browOuterUp=0.45,eyeWide=0.45,mouthRollUpper=0.25,jawOpen=0.36,browInnerUp=0.75,gaze=(0, 0),head=(-2, 0, 2)),
 laugh=E(mouthSmile=1.35,mouthUpperUp=0.70,mouthStretch=0.25,mouthLowerDown=0.55,cheekRaiser=1.40,noseWide=1.10,browOuterUp=0.55,eyeSquint=0.35,eyeBlink=0.55,mouthRollUpper=0.35,jawOpen=0.60,browInnerUp=0.75,gaze=(0, 0),head=(-5, 0, 3)),
 hope=E(browInnerUp=.90,browOuterUp=.50,eyeWide=.75,mouthSmile=1.25,mouthStretch=.20,cheekSquint=.22,jawOpen=.09,gaze=(0,8),head=(-5,0,0)),
 love=E(browInnerUp=.85,browOuterUp=.20,mouthSmile=1.25,mouthDimple=.35,cheekSquint=.40,eyeBlink=.20,head=(2,0,8)),
 proud=E(eyeBlink=.28,browOuterUp=.45,mouthSmile=1.05,mouthPress=.35,mouthDimple=.55,cheekSquint=.20,head=(-9,0,0)),
 smug=E(eyeBlink=.34,browOuterUpLeft=.95,browKnitRight=.60,mouthSmileLeft=1.8,mouthSmileRight=.15,cheekSquintLeft=.50,mouthDimpleLeft=.70,mouthStretchLeft=.30,mouthPress=.15,gaze=(-8,0),head=(-4,8,4)),
 thinking=E(browKnitRight=.70,browOuterUpLeft=.75,mouthPucker=.45,mouthLeft=.65,mouthPress=.20,eyeSquint=.18,gaze=(18,16),head=(-3,6,5)),
 confused=E(mouthLowerDown=0.35,browOuterUpRight=1.80,browInnerUp=0.50,browKnitLeft=1.30,browDownLeft=0.70,eyeWideRight=0.90,eyeSquintLeft=0.80,eyeBlinkLeft=0.12,mouthUpperUpLeft=0.55,mouthStretchLeft=0.35,jawOpen=0.12,mouthFrownRight=0.50,gaze=(0, 0),head=(0, 0, -5)),
 suspicious=E(browKnit=.80,browDown=.15,eyeSquint=1.1,eyeBlink=.20,mouthPress=.45,mouthRight=.40,mouthStretch=.15,gaze=(14,0),head=(4,-12,0)),
 worry=E(browInnerUp=1.35,browOuterUp=.10,eyeWide=.42,mouthFrown=1.1,mouthPress=.25,mouthShrugLower=.30,mouthStretch=.22,jawOpen=.03),
 scared=E(browKnit=0.60,eyeWide=1.90,mouthStretch=0.75,mouthFrown=0.55,mouthLowerDown=0.95,mouthUpperUp=0.35,browInnerUp=1.90,jawOpen=0.20,gaze=(0, 0),head=(-3, -3, 0)),
 shock=E(mouthFrown=0.35,mouthUpperUp=0.25,mouthLowerDown=0.35,browOuterUp=1.70,eyeWide=2.20,jawOpen=0.72,mouthFunnel=0.20,browInnerUp=1.70,gaze=(0, 0),head=(-3, 0, 0)),
 sad=E(browInnerUp=1.35,eyeBlink=.28,mouthFrown=1.4,mouthShrugLower=.50,mouthPress=.15,gaze=(0,-10),head=(9,0,3)),
 crying=E(mouthFrown=1.00,mouthStretch=0.45,mouthUpperUp=0.55,mouthLowerDown=0.55,noseWide=0.60,noseSneer=0.15,browKnit=1.10,eyeSquint=0.38,cheekRaiser=0.50,jawOpen=0.22,browInnerUp=1.60,gaze=(0, 0),head=(4, 0, 3)),
 angry=E(browKnit=1.70,browDown=0.90,browOuterUp=0.50,noseSneer=0.55,noseWide=1.00,eyeWide=0.55,eyeSquint=0.35,mouthUpperUp=0.75,mouthLowerDown=1.00,mouthStretch=0.55,mouthFrown=0.35,jawOpen=0.03,gaze=(0, 0),head=(5, 0, 0)),
 rage=E(browKnit=1.45,browDown=.15,eyeSquint=.35,eyeWide=.75,noseSneer=1.2,mouthUpperUp=.70,mouthLowerDown=.90,mouthStretch=.60,jawOpen=.34,head=(5,0,0)),
 annoyed=E(browDown=0.75,browKnit=0.70,eyeBlink=0.42,eyeSquint=0.35,mouthPress=0.35,mouthSmileLeft=0.45,mouthFrownRight=0.45,mouthLeft=0.55,mouthShrugLower=0.35,gaze=(0, 4),head=(1, 0, -2)),
 disgust=E(browKnit=.85,noseSneer=1.3,mouthUpperUpLeft=.85,mouthUpperUpRight=.40,eyeSquint=.75,mouthFrown=.95,mouthShrugLower=.30,cheekSquint=.45,head=(-5,8,-3)),
 deadpan  =E(eyeBlink=.36,browDown=.10,browInnerUp=.12,mouthFrown=.10,mouthPress=.10,mouthStretch=.22,mouthDimple=.12),
 bored=E(eyeBlink=.52,browInnerUp=.30,mouthFrown=.80,mouthShrugLower=.45,cheekPuff=.22,mouthLeft=.35,gaze=(12,-4),head=(3,0,9)),
 tired    =E(eyeBlink=.68,browInnerUp=.45,mouthFrown=.25,jawOpen=.10,gaze=(0,-8),head=(10,0,6)),
 pain=E(browKnit=1.0,browInnerUp=.45,eyeSquint=1.0,eyeBlink=.80,noseSneer=.80,cheekSquint=.70,mouthStretch=.90,mouthUpperUp=.45,mouthLowerDown=.45,jawOpen=.12,head=(-3,5,-6)))
def get(name,amount=1.):
    e=EMO[name]; return dict(shapes={k:v*amount for k,v in e['shapes'].items()},gaze=tuple(x*amount for x in e['gaze']),head=tuple(x*amount for x in e['head']))
def mix(a,b,k):
    """k 0..1 from face a to face b"""
    A,B=EMO[a],EMO[b]; f=lambda u,v:tuple(x+(y-x)*k for x,y in zip(u,v)); return dict(shapes={n:A['shapes'].get(n,0)*(1-k)+B['shapes'].get(n,0)*k for n in set(A['shapes'])|set(B['shapes'])},gaze=f(A['gaze'],B['gaze']),head=f(A['head'],B['head']))
def lids(yaw,pitch):
    """the lids follow the eyeball"""
    a=min(abs(yaw)/30,1); b=min(abs(pitch)/25,1); d={('eyeLookOutLeft' if yaw>0 else 'eyeLookInLeft'):a,('eyeLookInRight' if yaw>0 else 'eyeLookOutRight'):a}
    for s in('Left','Right'): d[('eyeLookUp' if pitch>0 else 'eyeLookDown')+s]=b
    return d
def put(e,amount=1.,man='Man',rig='Rig',head=True):
    """puts the face on the man; e = name or the result of get() / mix(). With head=True neck, head and eyes turn too: call it after the body pose is set, once per pose."""
    import bpy; from mathutils import Matrix,Vector,Quaternion
    e=get(e,amount) if isinstance(e,str) else e; o=bpy.data.objects[man]; s=dict(e['shapes'])
    for k,v in lids(*e['gaze']).items(): s[k]=s.get(k,0)+v
    for b in o.data.shape_keys.key_blocks[1:]:
        if b.name.startswith('_'): continue
        v=float(s.get(b.name,0)); b.slider_max=max(1.,v,b.slider_max); b.slider_min=min(0.,v,b.slider_min); b.value=v
    a=bpy.data.objects.get(rig)
    if not a or not head: return e
    P=a.pose.bones; up=bpy.context.view_layer.update; w=a.matrix_world
    def turn(b,ax,deg):
        up(); o_=w@b.head; R=Matrix.Translation(o_)@Matrix.Rotation(math.radians(deg),4,ax)@Matrix.Translation(-o_); b.matrix=w.inverted()@R@w@b.matrix
    def axes():
        up(); h=P['head']; r=(w@h.matrix@a.data.bones['head'].matrix_local.inverted()).to_3x3(); f=(r@Vector((0,-1,0))).normalized(); u=(r@Vector((0,0,1))).normalized(); return f,u,f.cross(u)
    p,y,t=e['head']; N=('neck02','neck03','head')
    for ang,i,sg in ((p,2,-1),(y,1,1),(t,0,-1)):
        if ang:
            ax=axes()[i]
            for n in N: turn(P[n],ax,sg*ang/len(N))
    for n in ('eye.L','eye.R'):
        P[n].matrix_basis=Matrix(); f,u,r=axes()
        if e['gaze'][0]: turn(P[n],u,e['gaze'][0])
        if e['gaze'][1]: turn(P[n],r,e['gaze'][1])
    up(); return e
