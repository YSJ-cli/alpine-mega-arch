"""Airborne ice and mineral fines, F360. Geometry Nodes particles and true volumetric scattering."""
from pathlib import Path
from assembly import *
from frost_finish import shader
from pathlight import Graph
work=Path(__file__).resolve().parent
def plumes():
 group('22  /  Spindrift • separation and vortices')
 for k,clr,amount,aniso in [('plumes',(.949,.976,1.),.112,.356),('ashdust',(.504,.293,.151),.162,.284)]:
  a=bpy.data.volumes.new(k);a.filepath=str(work/(k+'.vdb'));a.grids.load()
  assert a.grids.is_loaded and a.grids.get('density')
  a.render.clipping=.00001
  q=Quaternion(Z,radians(-42));o=obj('Saltation / '+k,a,V((-380.,0.,404.08))+q@V((-151,-142,-58)));o.rotation_euler=q.to_euler()
  m=bpy.data.materials.new('Suspended ice' if k=='plumes' else 'Mineral aerosol');a.materials.append(m);g=Graph(m.node_tree);out=g.new('OutputMaterial')
  n=g.new('VolumePrincipled','Turbulent advection')
  g.put(n,'Density Attribute','density');g.put(n,'Density',amount);g.put(n,'Anisotropy',aniso);g.put(n,'Color',(*clr,1.));g.put(n,'Emission Strength',0)
  g.put(out,'Volume',n.outputs[0]);g.arrange(out)
  m.cycles.volume_interpolation='LINEAR';m.cycles.volume_sampling='MULTIPLE_IMPORTANCE'
def ice():
 S.frame_set(360);c=S.camera;cam=c.matrix_world.copy();eye=cam.translation
 side=cam.to_quaternion()@X;up=cam.to_quaternion()@Y;forward=cam.to_quaternion()@(-Z)
 fov=c.data.sensor_width/c.data.lens
 r=random.Random(2448)
 for name,col,em in [('niveous',(.835,.929,1),.58),('flurry',(.74,.848,1.),.23),('silt',(.226,.113,.044),.047),('shards',(.881,.961,1),1.17)]:
  g,b,out=shader(name,col,.05,.382)
  g.put(b,'Emission Color',(*col,1.));g.put(b,'Emission Strength',em);g.arrange(out)
 sect='23  /  Frozen spray • exposed grains'
 wind=V((.744,-.668,-.1)).normalized()
 for j in range(32):
  group(sect);root=empty('Gust / %02d'%j);group(sect,root)
  large=j%4==1;near=j%6==0;dust=j%9==5
  speed=r.uniform(27,53)
  vz=r.uniform(-.172,.036) if j<25 else r.uniform(.063,.255)
  d=(wind+Z*vz+forward*r.uniform(-.27,.21)).normalized()
  for f in [359,360,361]:
   root.location=d*((f-360)*speed/24.);root.keyframe_insert('location',frame=f)
  import importlib
  importlib.import_module('03_cameras_anim').linear(root)
  cy=r.uniform(-.26,.27);phase=r.uniform(-2,3)
  N=148 if near else (264 if large else 491)
  for k in range(N):
   dist=r.uniform(28,96) if near else r.uniform(97,429)
   x=r.uniform(-.555,.555);y=cy+x*(vz-.069)+.042*sin(7*x+phase)+r.gauss(0,.047+.038*(j%2))
   if abs(y)>.322:continue
   pos=eye+(forward+fov*(side*x+up*y))*dist
   radius=r.uniform(.0058,.0155) if near else r.uniform(.008,.027)
   if large:radius*=1.32
   if dust:radius*=.829
   v=(d+Z*r.uniform(-.067,.076)).normalized()
   # The group transform supplies a real shutter path. Ellipsoids represent unresolved granular packets.
   ma='silt' if dust else ('shards' if k%17==0 else 'niveous' if large else 'flurry')
   dot(pos,1,ma,(r.uniform(.063,.171) if near else r.uniform(.073,.246),radius,radius*r.uniform(.6,1.02)),X.rotation_difference(v))
 group(sect)
 for j in range(18):
  group(sect);root=empty('Surface gust %02d'%j);group(sect,root)
  x0=r.choice([-97,-62,-49,-10,3,6,44,82])
  y0=r.choice([-32,-31,-23,24,30]);z0=462-362*((x0-380)/950)**2+18.4
  speed=r.uniform(29,46)
  d=V((.743,-.669,r.uniform(-.16,.343)))
  for f in (359,360,361):
   root.location=d*((f-360)*speed/24.);root.keyframe_insert('location',frame=f)
  importlib.import_module('03_cameras_anim').linear(root)
  for k in range(327):
   t=r.random()**1.4*67;w=1+t*.103
   dy,dx=r.gauss(0,w),r.gauss(0,w)
   pos=V((-380+x0+dx,y0+dy,z0+w*r.gauss(.2,.635)+1.82*sin(t*.13)+4*(1-math.exp(-t*.096))))+t*d
   rad=r.uniform(.018,.061)
   dot(pos,1,'niveous' if k%7 else 'shards',(r.uniform(.079,.247),rad,.707*rad),X.rotation_difference(d))
 S.frame_set(360)
