"""layout.py : one plan for everybody (metres, Z up, sea level z=0, 30 frames a second). Import it, never copy numbers."""
import math
FPS=30; END=46.7; CUT=38.05                      
W,H=1080,1920

SHORE_Y=-15.0                                      
def beach_z(x,y):                                  
    d=y-SHORE_Y
    return 1.55*(1-math.exp(-max(d,0)/9.0))+(0.10*d if d<0 else 0)+0.02*math.sin(x*.35)*math.cos(y*.3)*(1 if d>2 else 0)

P0,P1,P2=(0,0,1.15),(-.9,1.1,8.5),(.5,-.6,17.2)     
def trunk(s):
    a,b,c=(1-s)**2,2*s*(1-s),s*s; return tuple(a*p+b*q+c*r for p,q,r in zip(P0,P1,P2))
def trunk_r(s): return .25*(1-s)+.125*s+.13*math.exp(-s*30)   
CROWN=P2
MAN_BEACH=(-1.7,-4.2)                              
CRAB=(1.6,-3.4)                                    
MORNING=(3.0,-13.4)                                

SUN=dict(day=(-.22,-.72,.80), sunset=(-.92,-.38,.16), morning=(.93,-.30,.24))

L=[]
BPM=112.0; MUSIC0=27.55                            
SUNSET_FROM=27.9                                   
