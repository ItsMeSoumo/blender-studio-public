
import bpy,sys,os,math,numpy as np
D=os.path.dirname(os.path.abspath(__file__)); P=os.path.dirname(D); sys.path[:0]=[p for p in (P+'/film',P+'/man',P+'/world',P+'/props',P) if p not in sys.path]
from mathutils import Vector,Matrix,Quaternion
import layout as Y,acting as AC,camera as CA,expr as X
O=bpy.data.objects; B=None; IX=None; WD=None
def start(npz):
    global B,IX,BK
    BK=CA.Bake(npz); d=np.load(npz); B={k:d[k] for k in d.files}; IX={int(f):i for i,f in enumerate(B['frames'])}; a=O['Rig']
    for b in a.pose.bones: b.rotation_mode='QUATERNION'
    B['names']=[str(n) for n in B['bones']]; return a
def near(f): f=min(max(int(round(f)),0),int(B['frames'][-1])); return IX[f] if f in IX else min(range(len(B['frames'])),key=lambda i:abs(B['frames'][i]-f))
def man(f):
    i=near(f); a=O['Rig']; a.matrix_world=Matrix(B['rig'][i].tolist()); pb=a.pose.bones; Q=B['pose'][i]
    for n,q in zip(B['names'],Q): b=pb[n]; b.location=q[:3]; b.rotation_quaternion=q[3:]
    return i
def face(f):
    i=near(f); e=dict(AC.face(f/Y.FPS)); m=O['Man']; kb=m.data.shape_keys.key_blocks; g=X.look_shapes(*[float(v) for v in B['gaze'][i]])
    for k,v in g.items(): e[k]=e.get(k,0)+v
    for b in kb[1:]:
        if b.name.startswith('_'): continue
        v=float(e.get(b.name,0)); b.slider_max=max(1.,v,b.slider_max); b.slider_min=min(0.,v,b.slider_min); b.value=v
def things(f):
    t=f/Y.FPS; i=near(f); M=Matrix(B['thing'][i].tolist()); ph=O.get('PHONE_ROOT'); bank=O.get('POWERBANK_ROOT')
    dph=t<Y.CUT-1e-6; dead=not dph and t<DROP; show('PHONE',dph or dead); show('POWERBANK',not dph)
    if ph and (dph or dead): ph.matrix_world=M if dph else M@Matrix.Translation((0,0,.004)); import props; s,ts=AC.screen(min(t,Y.CUT-.05)); props.screen(s,ts); hasattr(props,'mirror') and not GREY and props.mirror(AC.K(t,(36.5,1),(36.95,13)) if dph else 1.5)
    if bank and not dph: bank.matrix_world=M if t>=DROP else bankbag(t)
    show('BAG',not dph)
    if not dph:
        got=t>=DROP
        for o in bpy.data.collections['BAG'].objects:
            if o and o.name.startswith('BAG_BANK'): o.hide_render=got
        for o in bpy.data.collections['POWERBANK'].objects:
            if o: o.hide_render=not got
        import props; props.press(AC.K(t,(43.46,0),(43.54,1),(43.66,1),(43.76,0))); props.bank(led(t)); dashes(dash(t) if got else 0)
    if O.get('CRAB_ROOT') or O.get('BAG_ROOT'): import actors; actors.at(t)
def led(t):
    """strength of the red 1% on the bank: dark, short flicker, on"""
    if t<44.0: return 0.
    if t<44.61: return 0.
    return LED*min(1,(t-44.61)/.05+.3)
def dash(t): return LED*.8*max([max(0,min(1,(t-a)/.034,(b-t)/.05)) for a,b in ((43.97,44.17),(44.27,44.45))])
def dashes(k):
    o=O.get('BANK_dash')
    if not o:
        import props; m=bpy.data.materials['BANK_LED'].copy(); m.name='BANK_DASH'; me=bpy.data.meshes.new('BANK_dash'); MM=.001; V=[]; F=[]
        for a,b in ((-18.,-7.5),(5.5,16.)):
            n=len(V); V+=[(x*MM,(26+y)*MM,22.19*MM) for x,y in ((a-2.6,0),(a,2.6),(b,2.6),(b+2.6,0),(b,-2.6),(a,-2.6))]; F.append(tuple(range(n,n+6))[::-1])
        me.from_pydata(V,[],F); me.materials.append(m); o=O.new('BANK_dash',me) if hasattr(O,'new') else None; bpy.data.collections['POWERBANK'].objects.link(o); o.parent=O['POWERBANK_ROOT']
    m=o.data.materials[0]; m.node_tree.nodes['LED'].inputs[1].default_value=float(k); m.diffuse_color=(.95,.05,.03,1); o.hide_render=k<.01
LED=.85; DROP=41.68
def bankbag(t):
    import actors; return actors.bank(t)
_vis={}
def show(c,on):
    if _vis.get(c)==on: return
    q=bpy.data.collections.get(c)
    if q:
        for o in [o for o in q.objects if o]: o.hide_render=(not on) or o.name=='PHONE_glass' and GREY
        _vis[c]=on
GREY=True
def cam(f,real=False):
    t=f/Y.FPS; p,l,ln,fo,fs=CA.cam(BK,t); c=bpy.context.scene.camera; sh=shake(t,fo)*(1. if real else 1.); p=p+sh[0]; l=l+sh[0]; c.rotation_mode='QUATERNION'; q=(Vector(l)-Vector(p)).to_track_quat('-Z','Y'); c.location=p; c.rotation_quaternion=q@Quaternion((0,0,1),sh[1][0]); d=c.data; d.sensor_fit='VERTICAL'; d.sensor_height=36; d.lens=ln; d.clip_start=.006; d.clip_end=40000; d.dof.use_dof=True; d.dof.focus_distance=fo; d.dof.aperture_fstop=fs; return p,l,ln,fo,fs
def shake(t,fo):
    k=min(.004,.0022*fo); w=lambda a,s:math.sin(6.283*a*t+s)*.6+math.sin(6.283*a*1.7*t+s*2)*.4; buzz=.0008*math.sin(t*170) if 13.75<t<14.5 else 0
    return np.array([np.array([w(.31,1),w(.27,3),w(.35,5)])*k+buzz,np.array([w(.23,2)*.004,0,0])],dtype=object)
def grey_setup():
    S=bpy.context.scene; S.render.engine='BLENDER_WORKBENCH'; d=S.display.shading; d.light='STUDIO'; d.color_type='TEXTURE'; d.show_cavity=True; d.use_dof=True; d.show_shadows=False; S.view_settings.view_transform='Standard'; S.view_settings.look='None'; S.render.resolution_x=360; S.render.resolution_y=640; S.render.resolution_percentage=100; S.render.image_settings.file_format='JPEG'; S.display.render_aa='FXAA'
CLOTH=None
def cloth(f):
    if CLOTH: import clothplay as C; C.DIR==CLOTH or C.use(CLOTH); C.put(f,int(B['state'][near(f)]))
def frame(f,out=None):
    cloth(f); man(f); bpy.context.view_layer.update(); face(f); things(f)
    try:
        import world as W
        if hasattr(W,'at'): W.at(f/Y.FPS)
    except Exception as e: pass
    S=bpy.context.scene
    if S.frame_current!=int(f): S.frame_set(int(f)); man(f); face(f); things(f)
    r=cam(f)
    if out: S.render.filepath=out; bpy.ops.render.render(write_still=True)
    return r
