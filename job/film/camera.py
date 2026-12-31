
import numpy as np,math,sys,os
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0]=[p for p in (P,P+'/world') if p not in sys.path]
import layout as Y
A=np.array; Z=A([0,0,1.])
def n(v): return v/np.linalg.norm(v)
class Bake:
    def __init__(s,f):
        d=np.load(f); s.f=d['frames']/Y.FPS; s.e=d['eyes']; s.fw=d['fwd']; s.u=d['up']; s.m=d['thing']; s.st=d['state']
    def at(s,a,t,lo,hi):
        """smoothed value, never across a change of place"""
        t=min(max(t,lo),hi); k=np.where((s.f>=lo-1e-6)&(s.f<=hi+1e-6))[0]; w=np.exp(-((s.f[k]-t)/.055)**2); w=w if w.sum()>1e-9 else (np.abs(s.f[k]-t)==np.abs(s.f[k]-t).min())*1.; return np.tensordot(w/w.sum(),a[k],1)
SEG=[(0,8.03),(8.07,27.9),(27.95,38.03),(Y.CUT+.02,Y.END)]
class X:
    """anchors at time t for the place g (0 A, 1 B, 2 C, 3 D)"""
    def __init__(s,b,t,g):
        lo,hi=SEG[g]; m=b.at(b.m,t,lo,hi); s.P=m[:3,3]; s.x,s.y,s.z=[n(m[:3,i]) for i in range(3)]; s.E=b.at(b.e,t,lo,hi); s.F=n(b.at(b.fw,t,lo,hi)); d=s.P-s.E; d[2]=0; s.H=n(d); s.S=np.cross(s.H,Z); s.t=t
def bag(t): return A([Y.MORNING[0],Y.MORNING[1],.25])
def tr(s): return A(Y.trunk(s))
CR=A([Y.CRAB[0],Y.CRAB[1],Y.beach_z(*Y.CRAB)])
def climb(s,az,r,dz=0): return tr(s)+A([math.cos(math.radians(az))*r,math.sin(math.radians(az))*r,dz])
def mac(d,ox=0.,oy=0.,lx=0.,ly=-.022,lens=42,fs=5.6,fz=0.): return lambda a:(a.P+a.z*d+a.x*ox+a.y*oy,a.P+a.x*lx+a.y*ly,lens,a.P+a.x*lx+a.y*ly+a.z*(.009+fz+(.013 if a.t>=Y.CUT else 0)),fs)
def side(a_,d,h,k=.5,lens=38,fs=4.): return lambda a:(a.P+a.S*d+a.H*a_+Z*h,a.E*(1-k)+a.P*k,lens,a.E*(1-k)+a.P*k,fs)
def pas(q,d,u,k=.45,lens=29,fs=4.): return lambda a:((a.E+a.P)*.5+a.S*d+a.H*q+Z*u,a.E*(1-k)+a.P*k,lens,a.E*(1-k)+a.P*k,fs)
def front(h,s,u,k=.0,lens=38,fs=2.2,lu=-.04): return lambda a:(a.E+a.H*h+a.S*s+Z*u,a.E*(1-k)+a.P*k+Z*lu,lens,a.E+a.H*.07,fs)
def rel(p,l,lens,fs,f=None): return lambda a:(a.E+A(p),a.E+A(l),lens,a.E+A(f or (0,0,0)),fs)
def fix(p,l,lens,fs,f=None): return lambda a:(A(p),A(l),lens,A(f if f is not None else l),fs)
def crab(p,l,lens=35,fs=2.8): return lambda a:(CR+A(p),CR+A(l),lens,CR+A((0,0,.07)),fs)
def bagk(p,l,lens=36,fs=2.8,foc=(0,0,.08)): return lambda a:(bag(a.t)+A(p),bag(a.t)+A(l),lens,bag(a.t)+A(foc),fs)
F0=n(A([-.80,-.52,0.])); S0=np.cross(F0,Z); M0=A([Y.MAN_BEACH[0],Y.MAN_BEACH[1],Y.beach_z(*Y.MAN_BEACH)]); LK=n(A([.70,-.75,0]));LS=np.cross(LK,Z)
def low(h,s,u,lk,lens,fs): return lambda a:(M0+F0*h+S0*s+Z*u,M0+A(lk),lens,a.E,fs)
KEY=[
 (0.00,0,fix((66,-250,86),(-62,70,40),22,16,(0,0,8))),
 (0.42,0,fix((38,-140,46),(-30,40,24),23,16,(0,0,5))),
 (0.80,0,fix((13,-46,14),(-6,4,5),25,16,(0,0,3))),
 (1.12,0,lambda a:(a.E+A([2.3,-3.4,1.6]),a.P*.6+a.E*.4-Z*.2,30,a.P,8)),
 (1.52,0,mac(.31,.035,.015)),
 (2.65,0,mac(.215,.012,.0,.012,-.022,42,5.6)),
 (2.98,0,pas(.12,-.68,.12,.5)),
 (3.45,0,front(.78,-.24,.02,.10,38,2.2)),
 (5.05,0,front(.52,-.13,-.01,.02,41,1.8)),
 (5.85,0,low(1.42,-.46,1.08,(-.05,0,1.80),29,3.2)),
 (6.65,0,low(1.28,-.66,1.02,(-.05,.05,1.82),29,3.2)),
 (6.98,0,lambda a:(A([-.35,-5.0,1.25]),tr(.36),26,tr(.2),5.6)),
 (7.34,0,lambda a:(climb(.075,-110,1.35),tr(.30),24,tr(.12),5.6)),
 (7.80,0,lambda a:(climb(.28,-150,1.05),tr(.60),24,tr(.40),5.6)),
 (8.25,1,lambda a:(climb(.60,-178,1.15),tr(.86),25,tr(.74),5.6)),
 (8.75,1,lambda a:(climb(.93,-203,1.45,.4),a.E*.6+a.P*.4,28,a.E,5.6)),
 (9.40,1,lambda a:(a.P+a.z*1.00+a.S*.26+Z*.36,a.P*.75+a.E*.25,32,a.P,4)),
 (10.25,1,mac(.42,.07,.05,0,-.016,40,4)),
 (11.30,1,mac(.33,.03,.02,0,-.022,42,5.6)),
 (12.45,1,mac(.25,.02,-.01,0,-.030,42,5.6)),
 (13.62,1,mac(.165,.012,-.030,.002,-.040,42,5.0)),
 (13.95,1,mac(.29,.02,.01,0,-.018,42,5.6)),
 (14.22,1,mac(.31,.035,.01,0,-.016,42,5.6)),
 (14.60,1,pas(.02,.98,.12,.36,28)),
 (15.05,1,front(.90,.10,.06,.18,36,2.2)),
 (16.60,1,front(.80,.09,.05,.10,38,2.0)),
 (18.55,1,front(.63,.08,.03,.02,42,1.8)),
 (18.98,1,pas(.02,.98,.12,.38,28)),
 (19.40,1,mac(.28,.015,.0,0,-.028,42,5.6)),
 (20.10,1,mac(.235,.014,.0,.004,-.022,42,5.6)),
 (22.35,1,mac(.120,.040,-.050,.0135,-.0215,42,4.0)),
 (23.00,1,mac(.27,.01,.0,0,-.030,42,5.6)),
 (23.62,1,mac(.31,.02,.01,0,-.022,42,5.0)),
 (23.84,1,lambda a:(a.E+a.H*.40+a.S*.62+Z*.10,a.E*.35+a.P*.65,29,a.P,4)),
 (24.12,1,lambda a:(a.E+LK*.48+LS*1.02+Z*.04,a.E*.75+a.P*.25-Z*.05,29,a.E,3.5)),
 (24.36,1,lambda a:(a.E+LK*.72+LS*.86+Z*.02,a.E-Z*.06,32,a.E,2.8)),
 (24.74,1,lambda a:(a.E+LK*.80+LS*.24+Z*.01,a.E-Z*.045,38,a.E+LK*.07,2.0)),
 (25.80,1,lambda a:(a.E+LK*.66+LS*.18+Z*.0,a.E-Z*.035,40,a.E+LK*.07,1.8)),
 (26.14,1,lambda a:(a.E+a.H*.32+a.S*.84+Z*.07,a.E*.52+a.P*.48,30,a.E*.5+a.P*.5,4)),
 (26.52,1,mac(.33,.02,.01,0,-.018,42,5.0)),
 (27.25,1,mac(.215,.0,.0,0,-.010,42,5.6)),
 (27.65,1,mac(.115,.0,.004,0,.004,42,5.6)),
 (27.90,1,mac(.040,.0,.010,0,.010,42,4.0,.05)),
 (27.94,2,lambda a:(a.E+A([-.30,-.30,.02]),a.E+A([-.05,.05,-.03]),42,a.E+A([-.28,-.27,.02]),1.8)),
 (28.35,2,lambda a:(a.E+A([-.48,-1.05,.10]),a.E+A([0,0,-.10]),38,a.E,2.8)),
 (29.35,2,lambda a:(a.E+A([.75,-3.7,-2.0]),a.E+A([-.32,0,-.50]),24,a.E,5.6)),
 (30.35,2,lambda a:(a.E+A([-.42,-1.0,.10]),a.E+A([.02,0,-.05]),40,a.E+A([0,-.07,0]),2.2)),
 (31.10,2,lambda a:(a.E+A([-.36,-.88,.03]),a.E+A([.02,0,-.06]),40,a.E+A([0,-.07,0]),2.2)),
 (31.48,2,lambda a:(a.E+A([-.45,-1.9,-4.2]),CR+A([0,.4,.4]),30,CR+Z*.1,4)),
 (31.88,2,crab((-.22,-.50,.16),(.0,.05,.070),30,2.8)),
 (32.85,2,crab((.16,-.46,.10),(.0,.05,.078),31,2.5)),
 (33.22,2,lambda a:(a.E+A([-.45,-1.9,-4.4]),a.E+A([0,0,-1.3]),30,a.E,4)),
 (33.75,2,lambda a:(a.E+A([-.34,-.92,.0]),a.E+A([.02,0,-.045]),40,a.E+A([0,-.07,0]),2.0)),
 (35.25,2,lambda a:(a.E+A([-.22,-.66,.02]),a.E+A([.01,0,-.035]),43,a.E+A([0,-.07,0]),1.8)),
 (35.60,2,lambda a:(a.E+A([-.48,-.70,.05]),a.E*.62+a.P*.38,35,a.E*.62+a.P*.38,3.5)),
 (35.92,2,lambda a:(a.E+A([-.56,-.30,.12]),a.E*.2+a.P*.8,34,a.P,4)),
 (36.22,2,mac(.27,.018,.008,0,-.016,42,5.6)),
 (36.75,2,mac(.245,.012,.004,0,-.012,42,5.6)),
 (37.35,2,mac(.225,.008,.002,0,-.010,42,2.8,-.32)),
 (38.02,2,mac(.195,.004,.0,0,-.006,42,2.8,-.32)),
 (Y.CUT,3,bagk((-.90,-1.90,.55),(.02,.45,.26),27,5.6,(0,.2,.1))),
 (39.60,3,bagk((-.50,-1.05,.36),(.04,.34,.26),28,3.5)),
 (41.05,3,bagk((-.13,-.50,.34),(.01,.05,.05),34,3.2,(0,-.02,.05))),
 (41.42,3,lambda a:(bag(a.t)*.6+a.E*.4+A([-.20,-.62,-.05]),a.E+Z*-.06,40,a.E+A([0,-.07,0]),2.2)),
 (41.72,3,lambda a:(a.E+A([-.36,-.42,-.06]),a.E*.6+a.P*.4,38,a.E*.6+a.P*.4,4)),
 (42.12,3,mac(.30,.02,.012,0,-.022,42,5.0)),
 (43.25,3,mac(.225,.012,-.004,0,-.026,42,5.0)),
 (43.95,3,mac(.250,.008,.0,0,-.004,42,5.6)),
 (45.08,3,mac(.150,.010,-.012,0,.020,42,4.5)),
 (45.40,3,pas(.08,.70,.08,.45)),
 (45.78,3,lambda a:(a.E+A([-.14,-1.10,.05]),a.E+A([.02,0,-.20]),36,a.E+A([0,-.07,0]),2.8)),
 (46.70,3,lambda a:(a.E+A([-.08,-.68,.0]),a.E+A([.01,0,-.07]),38,a.E+A([0,-.07,0]),2.2))]
def soft(t,mm,d,fs):
    """the background is never sharp behind a person: smallest blur of the far distance in parts of the picture height"""
    m=float(np.interp(d,[0,2.6,4.5,7,12],[.016,.016,.008,.004,0])); m*=float(np.interp(t,[0,1.3,1.6,6.7,7.0,8.1,8.5,38.3,38.9,40.9,41.4],[0,0,1,1,.2,.2,1,1,.62,.62,1]))
    return min(fs,(mm/1000)**2/(.036*m*d)) if m>1e-5 else fs
def cam(b,t):
    lo,hi=(0,Y.CUT) if t<Y.CUT-1e-6 else (Y.CUT,99); K=[k for k in KEY if (k[0]<Y.CUT-1e-6)==(t<Y.CUT-1e-6)]; T=[k[0] for k in K]; i=max(0,min(len(K)-2,int(np.searchsorted(T,t,'right'))-1)); ix=[max(0,i-1),i,i+1,min(len(K)-1,i+2)]
    def val(j):
        k=K[j]; p,l,ln,f,fs=k[2](X(b,t,k[1])); return np.concatenate([p,l,[ln],f,[math.log(fs)]])
    v=[val(j) for j in ix]; tt=[T[j] for j in ix]
    if ix[0]==ix[1]: v[0]=v[1]; tt[0]=tt[1]-1
    if ix[3]==ix[2]: v[3]=v[2]; tt[3]=tt[2]+1
    h=[max(tt[q+1]-tt[q],1e-3) for q in range(3)]; d=[(v[q+1]-v[q])/h[q] for q in range(3)]
    def tang(d0,d1,h0,h1):
        w1,w2=2*h1+h0,h1+2*h0; s=d0*d1; return np.where(s>0,(w1+w2)/(w1/np.where(d0==0,1e-9,d0)+w2/np.where(d1==0,1e-9,d1)),0)
    m1=tang(d[0],d[1],h[0],h[1]); m2=tang(d[1],d[2],h[1],h[2]); u=min(1,max(0,(t-tt[1])/h[1])); a=(1+2*u)*(1-u)**2; c=u*(1-u)**2; e=u*u*(3-2*u); g=u*u*(u-1); r=a*v[1]+c*h[1]*m1+e*v[2]+g*h[1]*m2
    p,l=r[:3],r[3:6]; foc=max(.03,float(np.dot(r[7:10]-p,n(l-p)))); return p,l,float(r[6]),foc,soft(t,float(r[6]),foc,float(math.exp(r[10])))
if __name__=='__main__':
    b=Bake(sys.argv[1]); p0=None
    for i in range(0,round(Y.END*2)+1): t=i/2; p,l,ln,f,fs=cam(b,t); print('%5.1f'%t,p.round(2),l.round(2),round(ln),'focus %.2f f/%.1f'%(f,fs))
