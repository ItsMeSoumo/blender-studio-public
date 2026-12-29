"""mats.py : materials, sky, haze (Cycles). Textures: tex/ (Poly Haven, CC0, see SOURCES.md)"""
import bpy, os, math
from world import nd, math_, mrange, wash_fields
import layout as Lay, geo
H=os.path.dirname(os.path.abspath(__file__))
def img(n,data=False):
    im=bpy.data.images.get(n) or bpy.data.images.load(os.path.join(H,'tex',n)); 
    if data: im.colorspace_settings.name='Non-Color'
    return im
def T(t,n,vec,data=False,box=False):
    k=t.nodes.new('ShaderNodeTexImage'); k.image=img(n,data); k.projection='BOX' if box else 'FLAT'; k.projection_blend=.35; t.links.new(vec,k.inputs[0]); return k.outputs[0]
def noise(t,vec,sc,det=3.,rough=.55,w=None):
    k=t.nodes.new('ShaderNodeTexNoise'); k.noise_dimensions='4D' if w is not None else '3D'; t.links.new(vec,k.inputs['Vector']); k.inputs['Scale'].default_value=sc;k.inputs['Detail'].default_value=det;k.inputs['Roughness'].default_value=rough
    if w is not None: t.links.new(w,k.inputs['W'])
    return k.outputs[0]
def mix(t,f,a,b,mode='MIX'):
    k=t.nodes.new('ShaderNodeMix'); k.data_type='RGBA'; k.blend_type=mode; S=[s for s in k.inputs if s.enabled]
    for s,v in zip(S,(f,a,b)):
        if isinstance(v,bpy.types.NodeSocket): t.links.new(v,s)
        else: s.default_value=(*v,1) if isinstance(v,tuple) and len(v)==3 else v
    return next(s for s in k.outputs if s.enabled)
def ramp(t,f,*st):
    k=t.nodes.new('ShaderNodeValToRGB'); e=k.color_ramp.elements
    while len(e)<len(st): e.new(1.)
    for q,(p,c) in zip(e,st): q.position=p; q.color=(*c,1) if len(c)==3 else c
    t.links.new(f,k.inputs[0]); return k.outputs[0]
def at(t,n): k=t.nodes.new('ShaderNodeAttribute'); k.attribute_name=n; return k.outputs['Fac']
def pos(t): return t.nodes.new('ShaderNodeNewGeometry').outputs['Position']
def vec(t,op,a,b): 
    k=t.nodes.new('ShaderNodeVectorMath'); k.operation=op
    for s,v in zip([s for s in k.inputs if s.enabled],(a,b)):
        if isinstance(v,bpy.types.NodeSocket): t.links.new(v,s)
        else: s.default_value=v
    return next(s for s in k.outputs if s.enabled)
def val(t,expr):
    k=t.nodes.new('ShaderNodeValue'); k.outputs[0].driver_add('default_value').driver.expression=expr; return k.outputs[0]
def nmap(t,c,st):
    k=t.nodes.new('ShaderNodeNormalMap'); k.space='OBJECT' if False else 'TANGENT'; t.links.new(c,k.inputs['Color']); 
    if isinstance(st,bpy.types.NodeSocket): t.links.new(st,k.inputs[0])
    else: k.inputs[0].default_value=st
    return k.outputs[0]
def nflat(t,c,st):
    """normal of a map that lies flat on the ground (x,y), added to the real normal: works without UV"""
    s=t.nodes.new('ShaderNodeSeparateColor'); t.links.new(c,s.inputs[0]); m=lambda o,*a:math_(t,o,*a); x=m('MULTIPLY',m('SUBTRACT',s.outputs[0],.5),st);y=m('MULTIPLY',m('SUBTRACT',s.outputs[1],.5),st)
    return nd(t,'ShaderNodeCombineXYZ',x,y,0.)
def addn(t,*v):
    n=t.nodes.new('ShaderNodeNewGeometry').outputs['Normal']
    for q in v: n=vec(t,'ADD',n,q)
    return nd(t,'ShaderNodeVectorMath',n,operation='NORMALIZE')
def bump(t,h,dist,st=1.,n=None):
    k=t.nodes.new('ShaderNodeBump'); k.inputs['Distance'].default_value=dist
    for nme,v in (('Height',h),('Strength',st),('Normal',n)):
        if isinstance(v,bpy.types.NodeSocket): t.links.new(v,k.inputs[nme])
        elif v is not None: k.inputs[nme].default_value=v
    return k.outputs[0]
def bsdf(t,col,rough=.6,spec=.5,n=None,**k):
    b=t.nodes.new('ShaderNodeBsdfPrincipled')
    for nme,v in [('Base Color',col),('Roughness',rough),('Specular IOR Level',spec),('Normal',n)]+[(a.replace('_',' '),v) for a,v in k.items()]:
        if v is None: continue
        s=b.inputs[nme]
        if isinstance(v,bpy.types.NodeSocket): t.links.new(v,s)
        else: s.default_value=(*v,1) if isinstance(v,tuple) and len(v)==3 else v
    return b.outputs[0]
def sh(t,typ,**k):
    b=t.nodes.new(typ)
    for nme,v in k.items():
        if isinstance(v,bpy.types.NodeSocket): t.links.new(v,b.inputs[nme])
        else: b.inputs[nme].default_value=(*v,1) if isinstance(v,tuple) and len(v)==3 else v
    return b.outputs[0]
def mixs(t,f,a,b): return nd(t,'ShaderNodeMixShader',f,a,b)
def hazegroup():
    g=bpy.data.node_groups.get('W_HAZE')
    if g: return g
    g=bpy.data.node_groups.new('W_HAZE','ShaderNodeTree'); g.interface.new_socket('Shader',in_out='INPUT',socket_type='NodeSocketShader'); g.interface.new_socket('Shader',in_out='OUTPUT',socket_type='NodeSocketShader')
    i=g.nodes.new('NodeGroupInput');o=g.nodes.new('NodeGroupOutput'); lp=g.nodes.new('ShaderNodeLightPath'); e=g.nodes.new('ShaderNodeEmission'); e.name='HAZE'; k=g.nodes.new('ShaderNodeValue'); k.name='DENS'; k.outputs[0].default_value=.0004
    f=math_(g,'SUBTRACT',1.,math_(g,'EXPONENT',math_(g,'MULTIPLY',math_(g,'MULTIPLY',lp.outputs['Ray Length'],k.outputs[0]),-1.))); f=math_(g,'MULTIPLY',f,lp.outputs['Is Camera Ray']); g.links.new(mixs(g,f,i.outputs[0],e.outputs[0]),o.inputs[0]); return g
def mood():
    g=bpy.data.node_groups.get('W_MOOD')
    if not g: g=bpy.data.node_groups.new('W_MOOD','ShaderNodeTree'); g.interface.new_socket('Water',in_out='OUTPUT',socket_type='NodeSocketColor'); r=g.nodes.new('ShaderNodeRGB'); r.name='WATER'; g.interface.new_socket('Gloss',in_out='OUTPUT',socket_type='NodeSocketColor'); r2=g.nodes.new('ShaderNodeRGB'); r2.name='GLOSS'; o=g.nodes.new('NodeGroupOutput'); g.links.new(r.outputs[0],o.inputs[0]); g.links.new(r2.outputs[0],o.inputs[1])
    return g
def new(n,view=(.5,.5,.5)):
    m=bpy.data.materials.new('W_'+n); m.use_nodes=True; m.diffuse_color=(*view,1); m.node_tree.nodes.clear(); return m,m.node_tree
def done(t,s,haze=True,disp=None):
    if haze: g=t.nodes.new('ShaderNodeGroup'); g.node_tree=hazegroup(); t.links.new(s,g.inputs[0]); s=g.outputs[0]
    o=t.nodes.new('ShaderNodeOutputMaterial'); t.links.new(s,o.inputs[0])
# ---------- the materials
def land(far=False):
    m,t=new('farland' if far else 'land',(.8,.7,.5)); P=pos(t); M=lambda o,*a,**k:math_(t,o,*a,**k); d=at(t,'d'); d=M('ADD',d,M('MULTIPLY',M('SUBTRACT',noise(t,P,.09,4.),.5),M('MULTIPLY',mrange(t,d,14.,30.),14.)))
    S=lambda k:vec(t,'SCALE',P,None) if False else vec(t,'MULTIPLY',P,(k,k,k))
    # dry sand: bright and warm, grain close to the camera
    a=nd(t,'ShaderNodeRGBToBW',T(t,'sandb_c.jpg',S(.42)));b=nd(t,'ShaderNodeRGBToBW',T(t,'sand_c.jpg',S(.9))); f=M('ADD',M('MULTIPLY',a,1.3),M('MULTIPLY',b,1.1)); big=noise(t,P,.35,5.); f=M('ADD',f,M('MULTIPLY',M('SUBTRACT',big,.5),.45))
    sand=ramp(t,f,(.25,(.40,.285,.175)),(.52,(.64,.50,.335)),(.80,(.77,.65,.475)),(1.,(.86,.76,.60))); sand=mix(t,1.,sand,mix(t,at(t,'fp'),mix(t,at(t,'hol'),(1.04,1.07,1.13),(.80,.79,.79)),(.56,.52,.48)),'MULTIPLY')
    gr=noise(t,P,420.,1.); sand=mix(t,1.,sand,ramp(t,gr,(.30,(.55,.50,.45)),(.45,(.94,.94,.94)),(.62,(1.,1.,1.)),(.72,(1.25,1.22,1.18))),'MULTIPLY')
    # wet band, strand line
    dw=M('ADD',d,M('MULTIPLY',at(t,'n1'),1.)); wet=M('SUBTRACT',1.,mrange(t,dw,2.35,3.5)); wcol=mix(t,1.,sand,(.56,.51,.47),'MULTIPLY'); base=mix(t,wet,sand,wcol)
    band=M('MULTIPLY',mrange(t,dw,2.7,3.2),M('SUBTRACT',1.,mrange(t,dw,3.5,4.5))); sp=M('GREATER_THAN',noise(t,P,24.,4.,.7),.625); base=mix(t,M('MULTIPLY',M('MULTIPLY',band,sp),.85),base,(.05,.032,.018))
    # leaf litter and dark ground under the jungle
    lit=T(t,'litter_c.jpg',S(.5)); lit=mix(t,1.,mix(t,.45,lit,(.16,.15,.08)),(.62,.72,.48),'MULTIPLY'); v=mrange(t,d,28.,37.); base=mix(t,v,base,lit); gr2=mix(t,noise(t,P,.05,5.),(.024,.062,.010),(.075,.14,.026)); base=mix(t,mrange(t,d,40.,62.),base,gr2)
    # rock faces
    nz=nd(t,'ShaderNodeSeparateXYZ',t.nodes.new('ShaderNodeNewGeometry').outputs['Normal'],out=2); r1=T(t,'rock_c.jpg',S(.045),box=True); r2=T(t,'rock_c.jpg',S(.017),box=True); rk=mix(t,.5,r1,r2); bw=nd(t,'ShaderNodeRGBToBW',rk); rk=mix(t,.6,rk,nd(t,'ShaderNodeCombineColor',bw,bw,bw)); rk=mix(t,1.,rk,(1.15,1.17,1.2),'MULTIPLY'); rf=M('MULTIPLY',M('SUBTRACT',1.,mrange(t,M('ADD',nz,M('MULTIPLY',M('SUBTRACT',noise(t,P,.06,5.),.5),.25)),.47,.58)),mrange(t,d,45.,70.)); base=mix(t,rf,base,rk)
    dry=M('MULTIPLY',M('SUBTRACT',1.,wet),M('SUBTRACT',1.,v)); n=addn(t,nflat(t,T(t,'sandb_n.jpg',S(.42),True),M('MULTIPLY',dry,.65)),nflat(t,T(t,'sand_n.jpg',S(1.1),True),M('MULTIPLY',dry,.9)),nflat(t,T(t,'rip_n.jpg',S(.28),True),M('MULTIPLY',dry,.55)))
    n=bump(t,gr,.0012,M('SUBTRACT',1.,M('MULTIPLY',wet,.7)),n); n=bump(t,noise(t,P,.35,6.,.65),2.2,M('MULTIPLY',mrange(t,d,40.,60.),.8),n)
    # mirror film just after the wave went back (exact at the hero place)
    p=val(t,'((frame/30-%.3f)/5)%%1'%geo.T_UP); film=M('MULTIPLY',M('SUBTRACT',1.,mrange(t,M('ADD',d,M('MULTIPLY',at(t,'n1'),-1.)),1.9,2.4)),M('SUBTRACT',1.,mrange(t,p,.55,1.25,smooth=False)))
    rough=M('SUBTRACT',M('SUBTRACT',.92,M('MULTIPLY',wet,.60)),M('MULTIPLY',film,.27)); 
    rs=noise(t,vec(t,'MULTIPLY',P,(4.5,1.6,1.)),1.,6.,.70); res=M('MULTIPLY',M('MULTIPLY',mrange(t,rs,.55,.66),mrange(t,noise(t,P,48.,3.,.7),.44,.60)),film); base=mix(t,M('MULTIPLY',res,.75),base,(.85,.86,.84)); rough=M('MAXIMUM',rough,M('MULTIPLY',res,.7))
    v2=t.nodes.new('ShaderNodeTexVoronoi'); v2.inputs['Scale'].default_value=130.; t.links.new(P,v2.inputs['Vector']); gl=M('MULTIPLY',M('MULTIPLY',M('LESS_THAN',v2.outputs['Distance'],.16),M('GREATER_THAN',nd(t,'ShaderNodeSeparateColor',v2.outputs['Color']),.80)),M('MULTIPLY',wet,.9)); base=mix(t,gl,base,(1.,.97,.90))
    s=bsdf(t,base,rough,M('ADD',.25,M('MULTIPLY',wet,.6)),n); done(t,s); return m
def water(t,d,alpha,foam,ripple=1.):
    P=pos(t);M=lambda o,*a,**k:math_(t,o,*a,**k); tm=val(t,'frame/30'); lp=t.nodes.new('ShaderNodeLightPath'); dist=lp.outputs['Ray Length']
    dn=M('ADD',d,M('MULTIPLY',M('SUBTRACT',noise(t,P,.022,5.),.5),M('MULTIPLY',mrange(t,d,-12.,-50.),46.)))
    col=ramp(t,mrange(t,dn,0.,-260.,smooth=False),(0.,(.36,.58,.52)),(.05,(.125,.44,.45)),(.16,(.022,.33,.42)),(.36,(.006,.21,.37)),(.62,(.004,.085,.25)),(1.,(.003,.045,.17)))
    reef=M('MULTIPLY',mrange(t,noise(t,P,.035,5.,.6),.53,.62),M('MULTIPLY',mrange(t,dn,-16.,-40.),M('SUBTRACT',1.,mrange(t,dn,-150.,-240.)))); col=mix(t,M('MULTIPLY',reef,.62),col,(.012,.12,.15))
    mv=lambda x,y:vec(t,'ADD',P,nd(t,'ShaderNodeCombineXYZ',M('MULTIPLY',tm,x),M('MULTIPLY',tm,y),M('MULTIPLY',tm,.25)))
    up=t.nodes.new('ShaderNodeMix'); up.data_type='VECTOR'; S=[q for q in up.inputs if q.enabled]; t.links.new(M('MULTIPLY',mrange(t,d,-17.,-13.),mrange(t,d,-7.,-9.)),S[0]); t.links.new(t.nodes.new('ShaderNodeNewGeometry').outputs['Normal'],S[1]); S[2].default_value=(0,0,1); up=next(q for q in up.outputs if q.enabled)
    fade=M('DIVIDE',1.,M('ADD',1.,M('DIVIDE',dist,45.))); h=M('ADD',M('MULTIPLY',noise(t,mv(.12,.35),.9,3.),1.),M('MULTIPLY',noise(t,mv(-.2,.25),4.2,3.),.22)); nn=bump(t,h,.28,M('MULTIPLY',ripple,M('ADD',M('MULTIPLY',fade,.75),.10)),up)
    # far ripples straight as slopes, three sizes for three distances: many small glints instead of one white path
    def slope(sc,w):
        k=t.nodes.new('ShaderNodeTexNoise'); t.links.new(vec(t,'MULTIPLY',mv(.25,.6),(.42*sc,sc,sc)),k.inputs['Vector']); k.inputs['Scale'].default_value=1.; k.inputs['Detail'].default_value=2.; k.inputs['Roughness'].default_value=.6
        q=vec(t,'SUBTRACT',k.outputs['Color'],(.5,.5,.5)); return vec(t,'MULTIPLY',q,nd(t,'ShaderNodeCombineXYZ',w,w,0.))
    wa=mrange(t,dist,55.,20.); wc=mrange(t,dist,130.,380.); wb=M('MAXIMUM',M('SUBTRACT',M('SUBTRACT',1.,wa),wc),0.); wn=mrange(t,dist,6.,22.)
    nn=vec(t,'ADD',vec(t,'ADD',nn,slope(3.2,M('MULTIPLY',M('MULTIPLY',wa,wn),.85*ripple if not isinstance(ripple,bpy.types.NodeSocket) else M('MULTIPLY',ripple,.85)))),vec(t,'ADD',slope(1.05,M('MULTIPLY',wb,1.)),slope(.33,M('MULTIPLY',wc,1.))))
    nn=nd(t,'ShaderNodeVectorMath',nn,operation='NORMALIZE'); ro=M('ADD',.045,M('MULTIPLY',mrange(t,dist,20.,500.),.055)); g=t.nodes.new('ShaderNodeGroup'); g.node_tree=mood(); dif=sh(t,'ShaderNodeBsdfDiffuse',Color=mix(t,1.,col,g.outputs[0],'MULTIPLY'),Normal=up); body=dif if alpha is None else mixs(t,alpha,sh(t,'ShaderNodeBsdfTransparent',Color=(.86,.97,.95)),dif)
    fr=t.nodes.new('ShaderNodeFresnel'); fr.inputs[0].default_value=1.33; t.links.new(nn,fr.inputs[1]); s=mixs(t,M('MINIMUM',fr.outputs[0],.55),body,sh(t,'ShaderNodeBsdfGlossy',Color=g.outputs[1],Roughness=ro,Normal=nn))
    f2=bump(t,foam,.02,.6); return mixs(t,foam,s,bsdf(t,(.90,.93,.94),.75,.3,f2,Subsurface_Weight=0.))
def sea():
    m,t=new('sea',(.1,.45,.55)); P=pos(t);M=lambda o,*a,**k:math_(t,o,*a,**k); d=at(t,'d'); tm=val(t,'frame/30')
    rd0=M('ADD',M('ADD',d,112.),M('MULTIPLY',M('SUBTRACT',noise(t,P,.012,2.),.5),46.)); rd0=M('ADD',rd0,M('MULTIPLY',M('SUBTRACT',noise(t,P,.09,3.),.5),7.)); w=M('MULTIPLY',tm,.22)
    def line(o,a,b): rd=M('SUBTRACT',rd0,M('ADD',o,M('MULTIPLY',M('SINE',M('ADD',M('MULTIPLY',tm,.9),o)),2.))); return M('ADD',M('MULTIPLY',mrange(t,rd,-.9,.3),M('SUBTRACT',1.,mrange(t,rd,1.2,3.6))),M('MULTIPLY',M('MULTIPLY',mrange(t,rd,.3,1.5),M('SUBTRACT',1.,mrange(t,rd,2.,13.))),M('MULTIPLY',mrange(t,lace0,.46,.66),.75))),
    lace0=noise(t,P,.45,4.,.62,w=M('MULTIPLY',tm,.3)); g1=mrange(t,noise(t,P,.030,2.,w=w),.40,.52); g2=mrange(t,noise(t,vec(t,'ADD',P,(300.,0.,0.)),.034,2.,w=w),.50,.60); foam=M('ADD',M('MULTIPLY',line(0.,0,0)[0],g1),M('MULTIPLY',line(-17.,0,0)[0],g2),use_clamp=True); foam=M('MULTIPLY',foam,mrange(t,lace0,.22,.42))
    # small white caps far out
    cap=M('MULTIPLY',mrange(t,noise(t,P,.16,5.,.62,w=w),.68,.73),mrange(t,d,-150.,-260.)); foam=M('MAXIMUM',foam,M('MULTIPLY',cap,.7)); done(t,water(t,d,None,foam)); return m
def wash():
    m,t=new('wash',(.75,.9,.92)); M=lambda o,*a,**k:math_(t,o,*a,**k); P=pos(t); d,z0=at(t,'d'),at(t,'z0'); p,be,bd,bh=wash_fields(t,val(t,'frame/30'),d,at(t,'n1'),at(t,'ph')); X=t.nodes.new('ShaderNodeSeparateXYZ'); t.links.new(P,X.inputs[0]); x,y,z=X.outputs
    dep=M('MAXIMUM',M('SUBTRACT',z,z0),0.); al=M('SUBTRACT',1.,M('EXPONENT',M('MULTIPLY',dep,-1.7))); al=M('MAXIMUM',al,mrange(t,d,-5.,-10.8))
    # foam: closed froth with fine bubbles at the front, behind it thin torn streaks along the flow and small cells of mixed size
    def field(v,ph):
        Q=nd(t,'ShaderNodeCombineXYZ',x,v,M('MULTIPLY',p,ph)); w1=noise(t,Q,2.6,3.); w2=noise(t,vec(t,'ADD',Q,(7.3,2.1,0.)),2.9,3.); w3=noise(t,Q,17.,2.); 
        return vec(t,'ADD',Q,nd(t,'ShaderNodeCombineXYZ',M('ADD',M('MULTIPLY',w1,.42),M('MULTIPLY',w3,.05)),M('ADD',M('MULTIPLY',w2,.60),M('MULTIPLY',w3,.09)),0.)),w1
    def torn(v,age,ph):
        q,w1=field(v,ph); st=noise(t,vec(t,'MULTIPLY',q,(5.5,1.5,1.)),1.,6.,.68); fi=noise(t,vec(t,'MULTIPLY',q,(26.,8.,1.)),1.,4.,.65); th=M('ADD',.43,M('MULTIPLY',age,.21)); body=M('ADD',st,M('MULTIPLY',M('SUBTRACT',fi,.5),.42)); streak=M('MULTIPLY',mrange(t,M('SUBTRACT',body,th),.0,.13),mrange(t,fi,.30,.50))
        def cell(s,w):
            k=t.nodes.new('ShaderNodeTexVoronoi'); k.feature='DISTANCE_TO_EDGE'; t.links.new(vec(t,'MULTIPLY',q,(1.,.55,1.)),k.inputs['Vector']); k.inputs['Scale'].default_value=s; return M('SUBTRACT',1.,mrange(t,k.outputs[0],w*.2,w))
        mk_=mrange(t,w1,.42,.58); ce=M('ADD',M('MULTIPLY',cell(20.,.16),mk_),M('MULTIPLY',cell(42.,.20),M('SUBTRACT',1.,mk_))); near=mrange(t,M('SUBTRACT',body,th),-.16,-.01)
        return M('MAXIMUM',M('MULTIPLY',streak,.88),M('MULTIPLY',M('MULTIPLY',ce,near),.42)),w1
    tf,wob=torn(be,M('DIVIDE',M('MAXIMUM',be,0.),2.6,use_clamp=True),.12); bv=t.nodes.new('ShaderNodeTexVoronoi'); t.links.new(P,bv.inputs['Vector']); bv.inputs['Scale'].default_value=75.; bub=M('MULTIPLY',mrange(t,bv.outputs[0],.75,.35),.35); bub=M('ADD',.65,bub); fine=noise(t,P,38.,4.,.7)
    fr=M('MULTIPLY',mrange(t,be,-.05,.01),M('SUBTRACT',1.,mrange(t,M('ADD',be,M('ADD',M('MULTIPLY',M('SUBTRACT',wob,.5),1.1),M('MULTIPLY',M('SUBTRACT',fine,.5),.30))),.20,.62))); far1=M('SUBTRACT',1.,mrange(t,be,2.2,4.2))
    f=M('MAXIMUM',M('MULTIPLY',fr,.97),M('MULTIPLY',M('MULTIPLY',tf,far1),mrange(t,be,-.05,.02))); f=M('MULTIPLY',M('MULTIPLY',f,bub),M('SUBTRACT',1.,mrange(t,p,.50,.97))); f=M('MULTIPLY',f,mrange(t,p,.0,.07))
    B=nd(t,'ShaderNodeCombineXYZ',x,M('MULTIPLY',bd,1.6),M('MULTIPLY',p,1.2)); bn=noise(t,B,2.6,5.,.65); bf=M('MULTIPLY',M('MULTIPLY',mrange(t,bd,-.28,.0),M('SUBTRACT',1.,mrange(t,M('ADD',bd,M('MULTIPLY',bn,2.6)),1.1,2.9))),mrange(t,bh,.03,.18)); tt,_=torn(bd,M('DIVIDE',M('MAXIMUM',bd,0.),7.,use_clamp=True),.3); trail=M('MULTIPLY',M('MULTIPLY',mrange(t,bd,.0,.6),M('SUBTRACT',1.,mrange(t,bd,2.,7.))),M('MULTIPLY',tt,M('MULTIPLY',mrange(t,p,.52,.70),M('SUBTRACT',1.,mrange(t,p,.86,.99)))))
    foam=M('MAXIMUM',f,M('MAXIMUM',bf,M('MULTIPLY',trail,.8)),use_clamp=True); s=water(t,d,al,foam,M('ADD',.35,M('MULTIPLY',mrange(t,d,-3.,-10.8),.65))); s=mixs(t,M('LESS_THAN',M('SUBTRACT',z,z0),.0005),s,sh(t,'ShaderNodeBsdfTransparent',Color=(1.,1.,1.))); done(t,s); return m
def leafy(name,cols,dead,rough=.36,trans=.34,haze=False,twocol=None):
    """cols: dark, mid, light green; along<0: stalks and inner parts"""
    m,t=new(name,cols[1]); M=lambda o,*a,**k:math_(t,o,*a,**k); age,al=at(t,'age'),at(t,'along'); oi=t.nodes.new('ShaderNodeObjectInfo'); rnd=oi.outputs['Random']; P=pos(t); f=M('ADD',M('MULTIPLY',noise(t,P,.9 if not haze else .05,3.),.7),M('MULTIPLY',rnd,.45 if haze else .2)); g=ramp(t,f,(.22,cols[0]),(.55,cols[1]),(.88,cols[2]))
    if twocol: g=mix(t,mrange(t,age,.0,.9,smooth=False),mix(t,1.,g,(.70,.72,.65),'MULTIPLY'),mix(t,1.,g,(1.35,1.28,1.1),'MULTIPLY')); g=mix(t,M('MULTIPLY',mrange(t,al,0.,1.),.35),g,cols[2]); c=g; tr=trans
    else:
        g=mix(t,M('MULTIPLY',mrange(t,al,.55,1.),.35),g,(.36,.30,.06)); br=mix(t,noise(t,P,3.,4.),dead[0],dead[1]); c=mix(t,mrange(t,age,.10,.55),g,br); tr=M('MULTIPLY',trans,M('SUBTRACT',1.,M('MULTIPLY',mrange(t,age,.2,.6),.7)))
    st=M('LESS_THAN',al,-.5); stc=mix(t,mrange(t,age,.1,.5),(.20,.26,.055),(.20,.12,.055))
    if twocol: stc=mix(t,M('LESS_THAN',al,-1.5),(.14,.11,.075),(.014,.032,.006))
    else: stc=mix(t,M('LESS_THAN',al,-2.5),stc,mix(t,noise(t,P,6.,3.),(.16,.13,.10),(.34,.29,.23)))
    c=mix(t,st,c,stc); a=bsdf(t,c,M('ADD',rough,M('MULTIPLY',st,.15)),.5); b=sh(t,'ShaderNodeBsdfTranslucent',Color=mix(t,1.,c,(1.5,1.55,.6),'MULTIPLY')); done(t,mixs(t,M('MULTIPLY',tr,M('SUBTRACT',1.,st)),a,b),haze); return m
def bark():
    m,t=new('bark',(.45,.36,.27)); M=lambda o,*a,**k:math_(t,o,*a,**k); P=pos(t); u=t.nodes.new('ShaderNodeUVMap').outputs[0]; q=vec(t,'MULTIPLY',u,(2.,1.18,1.)); c=T(t,'bark_c.jpg',q); s=at(t,'s'); g=mix(t,mrange(t,noise(t,P,1.3,5.),.38,.68),(.60,.52,.43),(1.12,1.04,.92)); c=mix(t,1.,c,g,'MULTIPLY')
    c=mix(t,M('MULTIPLY',mrange(t,noise(t,P,5.,5.,.65),.60,.70),.55),c,(.42,.42,.33)); c=mix(t,M('MULTIPLY',mrange(t,noise(t,P,2.1,5.,.65),.60,.75),.45),c,(.10,.10,.035)); c=mix(t,M('MULTIPLY',M('SUBTRACT',1.,mrange(t,s,0.,1.1)),.5),c,(.30,.20,.11))
    n=bump(t,noise(t,vec(t,'MULTIPLY',P,(60.,60.,14.)),1.,4.,.6),.004,.6,nmap(t,T(t,'bark_n.jpg',q,True),1.1)); done(t,bsdf(t,c,.82,.3,n),False); return m
def fibre():
    m,t=new('fibre',(.35,.24,.14)); u=t.nodes.new('ShaderNodeUVMap').outputs[0]; q=vec(t,'MULTIPLY',u,(5.,3.,1.)); P=pos(t); w=t.nodes.new('ShaderNodeTexWave'); w.inputs['Scale'].default_value=26.; w.inputs['Distortion'].default_value=3.; t.links.new(u,w.inputs[0]); w2=t.nodes.new('ShaderNodeTexWave'); w2.bands_direction='DIAGONAL'; w2.inputs['Scale'].default_value=22.; w2.inputs['Distortion'].default_value=4.; t.links.new(u,w2.inputs[0]); h=math_(t,'MAXIMUM',w.outputs[1],w2.outputs[1])
    c=mix(t,h,(.045,.026,.012),(.36,.235,.12)); c=mix(t,.35,c,T(t,'fibre_c.jpg',q),'MULTIPLY'); c=mix(t,math_(t,'MULTIPLY',mrange(t,at(t,'s'),.45,.9),.8),c,(.17,.19,.05)); done(t,bsdf(t,c,.85,.25,bump(t,h,.008,1.)),False); return m
def nut():
    m,t=new('nut',(.35,.42,.12)); P=pos(t); c=mix(t,mrange(t,at(t,'age'),.2,.8),(.17,.26,.035),(.42,.30,.07)); c=mix(t,math_(t,'MULTIPLY',mrange(t,noise(t,P,14.,5.,.65),.52,.68),.6),c,(.13,.08,.035)); done(t,bsdf(t,c,.38,.5,bump(t,noise(t,P,30.,4.),.004,.4)),False); return m
def make():
    G=((.030,.088,.012),(.075,.175,.020),(.21,.32,.04)); J=((.024,.075,.012),(.062,.150,.022),(.18,.29,.045)); D=((.23,.125,.05),(.45,.30,.14))
    leaf=leafy('leaf',G,D); return dict(land=land(),farland=land(True),sea=sea(),wash=wash(),leaf=leaf,palmfar=leafy('palmfar',G,D,.36,.3,True),canopy=leafy('canopy',J,D,.42,.28,True,True),bush=leafy('bush',((.025,.075,.012),(.06,.15,.02),(.18,.28,.05)),D,.33,.3,True,True),bark=bark(),fibre=fibre(),nut=nut())
# ---------- sky: a sharp picture for the camera and for mirrors, the small HDR (sun taken out) for the light, a lamp for the sun
SKY=dict(day=dict(sun_u=.5947,off=-33,gam=.72,cam=1.40,tint=(.80,1.04,1.02),sat=1.06,hdr=1.05,lamp=6.6,col=(1.,.94,.84),ang=.012,haze=(.46,.68,.95),dens=.00020,exp=.12),
 sunset=dict(sun_u=.6045,off=0,gam=.85,cam=1.0,tint=(1.,.98,.98),sat=1.1,duo=((0.,(.13,.085,.12)),(.18,(.34,.19,.17)),(.42,(.82,.42,.15)),(.80,(1.02,.62,.20)),(1.,(1.15,.85,.42))),duo2=((0.,(.055,.07,.16)),(.20,(.14,.17,.34)),(.45,(.40,.36,.50)),(.75,(.92,.66,.52)),(1.,(1.1,.86,.66))),mixduo=.92,glow=(.9,.46,.09),disc=(9.,6.,2.4),hdr=1.0,htint=(1.02,.93,.92),lamp=11.,col=(1.,.655,.33),ang=.03,haze=(.95,.60,.30),dens=.00035,exp=.25,water=(.36,.40,.50),gloss=(1.,.84,.62)),
 morning=dict(sun_u=.6377,off=0,gam=.85,cam=1.45,tint=(1.08,1.,.90),sat=1.2,glow=(.8,.55,.22),disc=(9.,7.5,4.5),hdr=2.1,htint=(1.08,1.,.92),lamp=6.0,col=(1.,.72,.42),ang=.015,haze=(.95,.84,.66),dens=.00045,exp=.12,water=(.95,.95,.92)))
def sky(name,lamp):
    k=SKY[name]; sc=bpy.context.scene; w=bpy.data.worlds.get('W_'+name)
    if not w:
        w=bpy.data.worlds.new('W_'+name); w.use_nodes=True; w.use_fake_user=True; t=w.node_tree; t.nodes.clear(); M=lambda o,*a,**q:math_(t,o,*a,**q); tc=t.nodes.new('ShaderNodeTexCoord').outputs['Generated']; s=Lay.SUN[name]
        def env(f,off=0):   # equirect: direction (x,y) has u = .5 - atan2(y,x)/2pi
            mp=t.nodes.new('ShaderNodeMapping'); t.links.new(tc,mp.inputs[0]); mp.inputs['Rotation'].default_value=(0,0,math.radians(off)-(math.atan2(s[1],s[0])-(.5-k['sun_u'])*2*math.pi)); e=t.nodes.new('ShaderNodeTexEnvironment'); e.image=img(f); t.links.new(mp.outputs[0],e.inputs[0]); return e.outputs[0]
        g=t.nodes.new('ShaderNodeGamma'); g.inputs[1].default_value=k['gam']; t.links.new(env('sky_%s.jpg'%name,k['off']),g.inputs[0]); hs=t.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value=k['sat']; t.links.new(g.outputs[0],hs.inputs['Color']); c=mix(t,1.,hs.outputs[0],k['tint'],'MULTIPLY')
        if 'duo' in k: bw=nd(t,'ShaderNodeRGBToBW',g.outputs[0])
        l=math.sqrt(sum(a*a for a in s)); dt=nd(t,'ShaderNodeVectorMath',tc,tuple(a/l for a in s),operation='DOT_PRODUCT'); 
        if 'duo' in k: ez=nd(t,'ShaderNodeSeparateXYZ',tc,out=2); f=M('MAXIMUM',mrange(t,dt,.45,.97),M('MULTIPLY',M('SUBTRACT',1.,mrange(t,ez,.02,.30)),.55)); c=mix(t,k['mixduo'],c,mix(t,f,ramp(t,bw,*k['duo2']),ramp(t,bw,*k['duo'])))
        def addc(a,col,f): q=mix(t,1.,a,mix(t,f,(0.,0.,0.),col),'ADD'); return q
        if 'glow' in k:
            c=addc(c,k['glow'],M('MULTIPLY',M('POWER',M('MAXIMUM',dt,0.),14.),.55)); c=addc(c,k['glow'],M('MULTIPLY',M('POWER',M('MAXIMUM',dt,0.),180.),1.)); c=addc(c,k['disc'],mrange(t,dt,math.cos(.030),math.cos(.017)))
        h=env('sky_%s.hdr'%name); cl=t.nodes.new('ShaderNodeMix'); cl.data_type='RGBA'; cl.blend_type='DARKEN'; S=[q for q in cl.inputs if q.enabled]; S[0].default_value=1.; t.links.new(h,S[1]); S[2].default_value=(6,6,6,1); h=mix(t,1.,next(q for q in cl.outputs if q.enabled),k.get('htint',k['tint']),'MULTIPLY')
        b1=t.nodes.new('ShaderNodeBackground'); t.links.new(c,b1.inputs[0]); b1.inputs[1].default_value=k['cam']; b2=t.nodes.new('ShaderNodeBackground'); t.links.new(h,b2.inputs[0]); b2.inputs[1].default_value=k['hdr']; lp=t.nodes.new('ShaderNodeLightPath'); o=t.nodes.new('ShaderNodeOutputWorld'); t.links.new(mixs(t,M('MAXIMUM',lp.outputs['Is Camera Ray'],lp.outputs['Is Glossy Ray']),b2.outputs[0],b1.outputs[0]),o.inputs[0]); w.cycles.sampling_method='MANUAL'; w.cycles.sample_map_resolution=512
    sc.world=w; lamp.data.energy=k['lamp']; lamp.data.color=k['col']; lamp.data.angle=k['ang']; g=hazegroup(); g.nodes['HAZE'].inputs[0].default_value=(*k['haze'],1); g.nodes['HAZE'].inputs[1].default_value=.85; g.nodes['DENS'].outputs[0].default_value=k['dens']; mood().nodes['WATER'].outputs[0].default_value=(*k.get('water',(1,1,1)),1); mood().nodes['GLOSS'].outputs[0].default_value=(*k.get('gloss',(1,1,1)),1)
    v=sc.view_settings; v.view_transform='Khronos PBR Neutral'; v.look='None'; v.exposure=k['exp']
