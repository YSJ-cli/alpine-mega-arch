"""Transport the mountain boundary layer to the widened lower bow and the near lookout."""
from pathlib import Path
from assembly import *
from pathlight import Graph
from frost_finish import shader,ridge
from wide_span import crown
work=Path(__file__).resolve().parent
qwind=Quaternion(Z,radians(-42))
def airsheet(key,color,density,amount,offset,origin,scale=1,angle=0):
 a=bpy.data.volumes.new(key);a.filepath=str(work/(key+'.vdb'));a.grids.load()
 assert a.grids.is_loaded and a.grids.get('density')
 a.render.clipping=.00001
 group('24  /  Orographic transport')
 m=bpy.data.materials.new('Blowing snow / '+key);a.materials.append(m)
 g=Graph(m.node_tree);out=g.new('OutputMaterial');n=g.new('VolumePrincipled','Ice and dust / '+key)
 g.put(n,'Density Attribute','density');g.put(n,'Density',density);g.put(n,'Anisotropy',amount);g.put(n,'Color',(*color,1.));g.put(n,'Emission Strength',0)
 g.put(out,'Volume',n.outputs[0]);g.arrange(out);m.cycles.volume_interpolation='LINEAR';m.cycles.volume_sampling='MULTIPLE_IMPORTANCE'
 def place(pos,t,ang):
  q=Quaternion(Z,ang)@qwind
  ob=obj('Snow rotor · '+key,a,V(pos)+q@(V(offset)*t));ob.rotation_euler=q.to_euler();ob.scale=(t,t,t)
  return ob
 place(origin,scale,angle)
 return place
def skyweather(dh):
 airsheet('clearjet',(.949,.973,1.),.013,.285,(-1136,-1056,-264),(0,0,0))
 cloud=airsheet('summit',(.945,.965,1.),.0071,.319,(-95,-165,-150),(1015,3078,556),1.41)
 for x,y,z,s,t in [(2101,25,375,1.12,.124),(610,2323,429,1.38,.05),(3255,589,379,1.51,-.06),(-90,2037,385,.94,.136),(1821,2418,408,1.28,.082),(-764,169,6,.424,-.095),(839,216,104,.581,-.074),(-118,-80,-125,.731,.071)]:
  cloud((x,y,z),s,t)
 airsheet('cornice',(.966,.976,1.),.107,.35,(-38.7,-30.1,-15.05),P+Z*dh,1,0)
 airsheet('ashdust',(.432,.266,.184),.059,.271,(-151,-142,-58),(-418,0,crown(-418)),1.24)
 airsheet('plumes',(.951,.978,1.),.018,.34,(-151,-142,-58),(-415,0,crown(-415)),1.18)
def snow():
 r=random.Random(8149)
 group('25  /  Streaked cornices')
 bed=([],[])
 # Snow prefers the trough, leaving the top center of the dark runner scoured.
 for i in range(-40,40):
  x=25.625*i;p=V((x,0,crown(x)));t=V((25.625,0,crown(x+25.625)-crown(x)));q=Quaternion(Y,-atan2(t.z,t.x));l=t.length
  def at(u,y,z):return p+q@V((u,y,z))
  for y in (-49.63,-43.67,-27.8,27.8,46.67):
   if r.random()<.74:
    left=r.uniform(-.71,5.82)
    width=r.uniform(.81,2.63)
    ridge(bed,at(left,y,16.94),at(left+r.uniform(7.88,l*.91),y,16.94),width,r.uniform(.72,1.38),tilt=.26)
   if y<-48 and r.random()<.71:
    x1=r.uniform(.51,5.33)
    ridge(bed,at(x1,y-1.1,-9.52),at(x1+r.uniform(9.24,20.52),y-1.1,-9.52),1.16,.85)
  if i%8==0:
   for k in (-5.28,5.28):
    for yy in (-49,-18,0,24):ridge(bed,at(k,yy,20.41),at(k,yy+r.uniform(11,27),20.41),r.uniform(.61,1.34),r.uniform(.72,1.35))
 for i in range(4):
  q=Quaternion(Z,pi*.5*i)
  for j in range(78):
   x=93+12.05*j
   side=r.choice((-1,1));y=side*r.choice((31.27,35.82,29.85))
   ridge(bed,q@V((x,y,104.72)),q@V((x+r.uniform(4,17),y,104.72)),r.uniform(.91,2.73),r.uniform(.45,1.4))
 mesh('Drift caps',*bed,'frost',True)
def flecks():
 import importlib
 rr=random.Random(507);c=S.camera;cam=c.matrix_world.copy();eye=cam.translation;rot=cam.to_quaternion()
 right=rot@X;up=rot@Y;f=rot@(-Z);h=c.data.sensor_width/c.data.lens
 for name,col,em in [('glints',(.846,.937,1),.629),('spray',(.821,.93,.994),.349),('grains',(.219,.128,.065),.054)]:
  g,b,out=shader(name,col,.03,.406);g.put(b,'Emission Color',(*col,1.));g.put(b,'Emission Strength',em);g.arrange(out)
 for i in range(30):
  sec='26  /  Advected snow';group(sec);root=empty('Crosswind %02d'%i);group(sec,root)
  d=V((.74,-.669,rr.uniform(-.32,.079)));sp=rr.uniform(28,47)
  for t in (-1,0,1):
   root.location=d*(sp*t/24);root.keyframe_insert('location',frame=440+t)
  importlib.import_module('03_cameras_anim').linear(root)
  near=i%5==0;ma='glints' if near or i%3==0 else 'grains' if i%7==0 else 'spray'
  cent=rr.uniform(-.29,.226);wave=rr.random()*6.28
  for k in range(162 if near else 351):
   x=rr.uniform(-.546,.546);y=cent+x*(d.z-.065)+.033*sin(9*x+wave)+rr.gauss(0,.072)
   if abs(y)>.31:continue
   if y>.164 and rr.random()<.68:continue
   depth=rr.uniform(27,94) if near else 88+319*rr.random()**2
   v=eye+depth*(f+h*(right*x+up*y))
   rad=rr.uniform(.009,.0187) if near else rr.uniform(.016,.048)
   tilt=d+Z*rr.uniform(-.086,.062)
   dot(v,1,ma,(rr.uniform(.034,.115) if near else rr.uniform(.088,.284),rad,rad*.78),X.rotation_difference(tilt.normalized()))
