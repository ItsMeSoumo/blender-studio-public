"""test cameras: name -> (place, look at, lens mm on a 36 mm high picture, focus distance or None, frame, light)"""
import bpy
from mathutils import Vector
V=dict(
 a=((14,-52,15),(-35,40,26),24,None,60,'day'),
 b=((-3.2,-11.2,2.5),(.2,4,8.6),19,None,60,'day'),
 c=((2.6,-.9,15.9),(-20,6,9.5),24,2.2,60,'day'),
 d=((1.35,-1.9,16.1),(1.5,-3.4,1.3),30,14.5,60,'day'),
 e=((3.2,-6.6,15.6),(1.0,-.3,16.3),26,6,900,'sunset'),
 f=((4.5,-14.1,.47),(.6,-11.7,.62),26,1.7,1178,'morning'),
 k=((4.5,-14.1,.47),(.6,-11.7,.62),26,1.7,1225,'morning'),
 l=((1.2,-1.4,15.4),(6,-60,2),24,None,900,'sunset'),
 g=((-2.6,1.2,16.3),(14,-16,4),24,2.6,60,'day'),
 h=((2.4,-2.6,15.2),(-16,16,14.2),24,2.6,60,'day'),
 i=((1.2,-1.4,15.4),(.4,-.6,15.2),30,.9,60,'day'),
 j=((0,-15,60),(0,30,0),14,None,60,'day'))
def cam(k):
    p,t,l,fo,*r=V[k]; sc=bpy.context.scene; o=bpy.data.objects.get('TCAM')
    if not o: o=bpy.data.objects.new('TCAM',bpy.data.cameras.new('TCAM')); sc.collection.objects.link(o)
    o.location=p; o.rotation_euler=(Vector(t)-Vector(p)).to_track_quat('-Z','Y').to_euler(); d=o.data; d.sensor_fit='VERTICAL'; d.sensor_height=36; d.lens=l; d.clip_end=40000; d.clip_start=.02; d.dof.use_dof=fo is not None
    if fo: d.dof.focus_distance=fo; d.dof.aperture_fstop=1.8*l/50 if False else .9
    sc.camera=o; return o
