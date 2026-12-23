"""Camera cuts, lens gates, flight, cloth and atmospheric animation."""
from assembly import *
def linear(item):
 if not item.animation_data:return
 a=item.animation_data.action
 for layer in a.layers:
  for strip in layer.strips:
   for bag in strip.channelbags:
    for c in bag.fcurves:
     for k in c.keyframe_points:k.interpolation='LINEAR'
def pose(i,t):
 # Parameter t spans -1..1. Targets are independent of the parallax dolly.
 if i==1:
  a=site(-1.4,-36.45+1.74*t,9.12-.18*t);b=a+U*100-R*(15.9-.5*t)+Z*(-5.45+.4*t)
  return a,b,85,81
 if i==2:
  a=V((-482+23*t,-346+11*t,235-4*t));return a,a+V((.652,.758,-.297+.005*t))*450,35,28.4
 if i==3:
  a=V((-258+6*t,-358,128+3*t));b=V((-17,3,305+t*15))
  return a,b,24,41.8
 if i==4:
  turn=.915+.043*t;d=2629
  a=V((-sin(turn)*d,-cos(turn)*d,772+13*t));b=V((-88,94,143))
  return a,b,50,29.8
 if i==5:
  a=V((-686+14*t,-307,556+4*t));b=V((-363,0,400-1.8*t))
  return a,b,100,46
 if i==6:
  a=site(100+9*t,-244-39*t,88+8*t);b=V((-105,181,178-7*t));return a,b,35,37
def cameras():
 group('12   /   Photography')
 S.frame_start=1;S.frame_end=480;S.render.fps=24;S.render.fps_base=1
 for i,title in enumerate(['The watch','Atlantic berth','Tension','Confluence','Expansion','The traverse'],1):
  st=(i-1)*80+1;data=bpy.data.cameras.new(title);o=obj('C%02d · '%i+title,data)
  data.clip_start=.18;data.clip_end=68000;data.sensor_fit='HORIZONTAL';data.display_size=20
  for t in (-1,0,1):
   a,b,data.lens,data.sensor_width=pose(i,t)
   o.location=a;o.rotation_euler=(b-a).to_track_quat('-Z','Y').to_euler()
   for k in ('location','rotation_euler'):o.keyframe_insert(data_path=k,frame=st+39.5+t*39.5)
  linear(o);S.timeline_markers.new(title,frame=st).camera=o
  if i==1:S.camera=o
  if i==5:
   data.dof.use_dof=True;data.dof.focus_distance=(b-a).length;data.dof.aperture_fstop=4
 for i in range(3):
  o=parents['Kestrel.%d'%i]
  for f in range(-20,522,4 if not i else 10):
   x=(f-120)/24
   if i==0:pos=approach(f);v=flightpath(f)
   if i==1:pos=V((-306+(f-284)*1.16,-164-18*sin(f/41),31+24*cos(f/52)));v=V((1.16,-.44*cos(f/41),-.46*sin(f/52)))
   if i==2:pos=V((205+133*sin(f/136),-386+(f-365)*1.97,61+29*sin(f/86)));v=V((.98*cos(f/136),1.97,.34*cos(f/86)))
   o.location=pos;o.rotation_euler=(v.to_track_quat('X','Z')@Quaternion(X,bank(f) if not i else .099*sin(f/29))).to_euler()
   for k in ('location','rotation_euler'):o.keyframe_insert(data_path=k,frame=f)
 wake()
 for name,amt in [('Jacket hem',.11),('Whip',.17)]:
  o=parents[name]
  for f in range(0,491,6):
   o.rotation_euler=(amt*(.66+.55*sin(f*.27)),amt*.53*cos(f*.31),amt*.41*sin(f*.4))
   o.keyframe_insert(data_path='rotation_euler',frame=f)
 for o in links['07   /   Aurora · cloud sea'].objects:
  if 'Scud' in o.name or 'Stratocumulus' in o.name:
   o.keyframe_insert(data_path='location',frame=1);o.location.x+=32;o.location.y+=8;o.keyframe_insert(data_path='location',frame=480);linear(o)
 S.frame_set(40)

def approach(f):
 t=(f-120)/24
 # Bank under the near crossing before settling back into the eastbound lane.
 into=min(t,0.)
 yp=-118+5*t-1.9*t*t-42*into**2/(1+.099*into**2)
 zp=81-3*t+.48*t*t-26*math.exp(-((t-3.8)/1.21)**2)-12*math.exp(-((t+1.66)/.79)**2)
 return V((-228+60*t,yp,zp))
def flightpath(f):
 return (approach(f+.06)-approach(f-.06)).normalized()
def bank(f):
 return .087*sin(f/29)+.231*math.exp(-((f-109)/17)**2)
def wake():
 group('11   /   Courier flight')
 for s in (-1,1):
  for j in range(7):
   r=.46+j*.139
   o=curve('Crystalline wake',[(0,0,0)]*5,r,'trail'+str(j))
   o.visible_shadow=False;o.visible_diffuse=False;o.visible_glossy=False
   for f in range(-4,490,6):
    for k,pt in enumerate(o.data.splines[0].points):
     age=(j+k*.25)**1.42*4.94
     f0=f-age
     u=flightpath(f0);q=u.to_track_quat('X','Z')@Quaternion(X,bank(f0))
     pos=approach(f0)+q@V((-11.88,s*6.16,-.35))+V((0,.011*age,-.019*age))
     pt.co=(*pos,1.)
     pt.keyframe_insert('co',frame=f)
