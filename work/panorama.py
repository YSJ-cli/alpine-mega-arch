"""Alpine Mega-Arch · single 35 mm sundown master."""
from pathlib import Path
import sys,bpy,os,time
work=Path(__file__).resolve().parent;root=work.parent;sys.path[:0]=[str(work),str(root)]
import pathlight
from assembly import *
from wide_span import crown,arch,bridges
from bearing import body,cables,WIDTH,DECK
import whitewind
from terrain import grid,noise
tag=sys.argv[sys.argv.index('--')+1]
quick=tag.startswith('study')
start=time.time()
S.frame_end=440;S.frame_start=440;S.frame_set(440)
r=S.render;c=S.cycles
def prepare():
 for col in list(bpy.data.collections):
  if col.name.split(' ')[0] in ('01','02','03','04','05','15','16','19','20','21','22','23'):
   for ob in list(col.objects):bpy.data.objects.remove(ob,do_unlink=True)
   bpy.data.collections.remove(col)
 for o in list(S.objects):
  if o.type=='LIGHT' and o.data.type=='POINT' and not o.parent and not o.name.startswith('Refuge lamp'):
   bpy.data.objects.remove(o,do_unlink=True)
 def lift(outpost):
  for o in S.objects:
   if o.parent:continue
   if o.name.startswith(('Survey camp','Refuge lamp','Traverse / wind')) or (any(cc.name.startswith('06 ') for cc in o.users_collection) and o.name.startswith(('snow','stone'))):
    o.location.z+=outpost
 dh=95.;lift(dh)
 cam=S.camera;assert cam.name.startswith('C06')
 cam.animation_data_clear();cam.location=site(70.25,-145,dh+74.25)
 az=.951;el=-.212
 cam.rotation_euler=V((sin(az)*cos(el),cos(az)*cos(el),sin(el))).to_track_quat('-Z','Y').to_euler()
 cam.data.sensor_width=40.85
 # Translate the two visible couriers into a clear lane at a consistent scale.
 for i,pos,dir in [(1,(-502,-157,56),(.999,.048,.039)),(2,(-32,-227,29),(.86,.412,.049)),(0,(308,-407,153),(.99,.08,.075))]:
  o=S.objects['Kestrel.%d'%i];o.animation_data_clear();o.location=pos;o.rotation_euler=(V(dir).to_track_quat('X','Z')@Quaternion(X,.111 if i==1 else -.054)).to_euler()
 for o in S.objects:
  if o.name.startswith('Crystalline wake'):o.hide_render=True
 for k in range(7):
  m=M['trail'+str(k)];n=next(n for n in m.node_tree.nodes if n.type=='MIX_SHADER');n.inputs[0].default_value*=.92
 S.frame_set(440)
 # A lower foreground spur defines the valley mouth on the right of the frame.
 group('27  /  Glacier spur')
 x=np.linspace(-1260,135,341,dtype='f')[None,:];y=np.linspace(-1380,-115,330,dtype='f')[:,None]
 a=x+.27*y+noise(x,y,124,18)*31
 b=y-.411*x+noise(x,y,104,74)*22
 e=0
 for j,(w,d) in enumerate([(154,51),(76,27),(34,17),(16,8.4),(7,4.5),(3.1,1.4)]):
  h=noise(a,b*1.33,w,89+j);e=e+d*((1-np.abs(h))**2-.57)
 z=111.-np.abs(y+639+.127*(x+567))*.564-np.abs(x+407)*.193+e*.624
 z=np.maximum(z,81.-np.abs(y+542+.104*(x+528))*.719-.47*np.abs(x+686)+e*.58)
 z-=np.maximum(0,-y-935)*1.26+np.maximum(0,y+392)*1.72+np.maximum(0,x+175)*1.06
 grid('Foreground nunatak',x,y,z,'rock',True)
 # Rock shoulders cover the two far-side terminal piles and frame the opening.
 for turn in (0,1):
  u=np.linspace(460.,1935.,415,dtype='f')[None,:];v=np.linspace(-844,784,452,dtype='f')[:,None]
  crag=178.+.123*(u-1127)-np.abs(v+11)*.74-np.maximum(0,1111-u)*1.03
  crag-=np.maximum(0,u-1335)*1.24
  crag+=noise(u,v,82,5+turn)*28+noise(v,u,38,80+turn)*19+noise(u,v,18,18)*7
  crag=np.minimum(crag,77+np.maximum(0,u-1040)*1.52+np.abs(v)*.52)
  # Widen the natural shoulder below the pier and cut a flat rock socket at the seat.
  u0=u+noise(u,v,89,26+turn)*17+noise(u,v,28,62+turn)*5
  v0=v+noise(u,v,118,35+turn)*26+noise(u,v,46,13+turn)*8
  veins=.0
  for j,(pd,amp) in enumerate([(104,34),(46,19),(22,12),(9.5,5.4)]):
   a1=noise(.87*u0+.25*v0,v0-.43*u0,pd,110+4*turn+j)
   veins+=amp*((1-np.abs(a1))**2-.47)
  crag=np.maximum(crag,100.-.72*np.maximum(0,992-u0)-.26*np.abs(v0+23)-.32*np.maximum(0,u0-1290)+veins)
  for ux,uy,top,slope in [(1075,-101,144,.82),(1161,-168,209,.93),(1072,-276,151,1.06),(1026,-160,101,.92),(1314,-354,209,.78),(1099,95,138,.82),(904,-158,24,.91),(975,-339,104,1.27)]:
   du=u0-ux;dv=v0-uy
   cut=np.maximum.reduce([.88*du+.34*dv,-.66*du+.49*dv,-.37*du-.67*dv,.41*du-.71*dv])
   crag=np.maximum(crag,top-slope*cut+veins)
  socket=79+.49*np.maximum(0,np.abs(v)-53)+.897*np.maximum(0,u-1031)-.64*np.maximum(0,984-u)
  crag=np.minimum(crag,socket+noise(u,v,19,7)*2.46)
  crag-=np.maximum(0,np.abs(v)-520)*1.48+np.maximum(0,u-1600)*1.14+np.maximum(0,730-u)*1.27
  if turn:grid('Northern abutment',v[::-1,:],u,crag[::-1,:],'rock',True)
  else:grid('East cut',u,v,crag,'rock',True)
 arch();bridges();body();cables()
 group('29  /  Terminal quay')
 for k in (0,1):
  q=Quaternion(Z,k*pi/2)
  for x in (1006,1031):
   box(q@V((x,0,82)),(15,108,44),'steel',q,.16)
   for t in (-1,1):
    box(q@V((x,t*51,101)),(18.,11.,21.),'skin',q,.16)
    beacon(q@V((x,t*51,111.)),.79,1.52)
 for t in (-1,1):
  for y in (13,22,37):
   for x in (-32,32):box((x,t*y,427.4),(8,6,3.3),'iron')
  box((t*34,0,431),(9.3,27,8.2),'steel')
  for y in (-9,-3,3,9):box((t*34,y,435.4),(9.6,3.3,.95),'skin')
 for y in (-1,1):
  for z in (218,314,345):
   box((0,y*40,z),(46,3.8,1.44),'steel')
   for x in (-11,11):worklight((x,y*42.33,z-1.1),.71)
 group('28  /  Signal lanterns')
 for i in range(-4,5):
  if i==0:continue
  x=i*205.;z=crown(x);up=V(((crown(x)-crown(x+25.625))/25.625,0,1)).normalized()
  for s in (-1,1):pathlight.fieldlight('Locator',V((x,s*29.5*WIDTH,z))+up*22.88,434,1.32,(1,.007,.003))
 for i in range(4):
  q=Quaternion(Z,pi*.5*i)
  for s in (-1,1):
   for y,z in ((55,281),(44,337),(91,128),(122,88),(66,28)):
    pathlight.fieldlight('Accessway light',q@V((s*28,-y,z)),235,.83)
   for j in (0,1):
    if i%2==0:
     pathlight.fieldlight('Saddle shoulder',q@V((s*31,-60-j*2,282+j*32)),161,.91)
 whitewind.snow();whitewind.skyweather(dh);whitewind.flecks()
 build_parts()
 for key,col in links.items():
  if key.startswith('01 '):
   for ob in col.objects:ob.scale.y*=WIDTH
  if key.startswith(('03 ','05 ')):
   i=int(key[-1]);ax=1 if i%2==0 else 0
   for ob in col.objects:ob.scale[ax]*=DECK
 # Retroreflective position lights. Lower sun from camera right, cool fill from the vault.
 sun=next(o for o in S.objects if o.type=='LIGHT' and o.data.type=='SUN')
 sun.rotation_euler=V((-.985,.105,-.313)).to_track_quat('-Z','Y').to_euler()
 sun.data.energy=10.68;sun.data.angle=radians(.71);sun.data.color=(1,.684,.392)
 nd=S.world.node_tree.nodes
 sky=next(n for n in nd if n.type=='TEX_SKY');sky.sun_elevation=radians(17.49);sky.sun_rotation=radians(-99);sky.aerosol_density=.788
 nd['Background'].inputs[1].default_value=.121
 nd['Background.001'].inputs[1].default_value=.91
 nd['Mix (Legacy)'].inputs[1].default_value=(.021,.064,.141,1)
 nd['Mix (Legacy)'].inputs[2].default_value=(.605,.663,.779,1)
 nd['Mix (Legacy).002'].inputs[2].default_value=(1.68,1.07,.552,1)
 # The solar limb is out of frame. Increase off-axis scattering to camera right.
 g=pathlight.Graph.__new__(pathlight.Graph);g.t=S.world.node_tree;g.count=0
 look=nd['Background.001'];prev=look.inputs[0].links[0].from_socket
 axis=g.new('VectorMath','Warm eastern edge');axis.operation='DOT_PRODUCT'
 g.put(axis,0,nd['Texture Coordinate'].outputs['Generated']);g.put(axis,1,(.976,.174,.113))
 limb=g.op('POWER',g.ramp(axis.outputs[1],.58,1.),5.72)
 g.put(look,0,g.mix(g.mul(limb,.432),prev,(2.44,1.58,.829),'ADD'))
 g.arrange(next(n for n in nd if n.type=='OUTPUT_WORLD'))
 vol=M['Mixed-phase droplets'].node_tree.nodes
 n=next(n for n in vol if n.type=='PRINCIPLED_VOLUME');n.inputs['Anisotropy'].default_value=.376;n.inputs['Density'].default_value=.028;n.inputs['Color'].default_value=(.882,.94,1.,1.)
 for o in S.objects:
  if o.type in ('VOLUME','CURVE','MESH'):
   o.cycles.use_motion_blur=any(cc.name.startswith('26 ') for cc in o.users_collection)
 S.frame_set(440)
if not any(col.name.startswith('24  /') for col in bpy.data.collections):prepare()
pathlight.set_quality('test' if quick else 'still')
S.frame_set(440);assert S.camera.name.startswith('C06')
r.resolution_x=1152 if quick else 1920;r.resolution_y=r.resolution_x*9//16
c.samples=12 if quick else 256;c.adaptive_min_samples=6 if quick else 32;c.adaptive_threshold=.07 if quick else .016
r.use_motion_blur=True;r.motion_blur_shutter=.316;r.motion_blur_position='CENTER'
S.view_settings.exposure=-.094
r.use_persistent_data=False
folder=work/'wind';r.filepath=str(folder/(tag+'.png'))
bpy.context.preferences.filepaths.save_version=0
if not quick:
 bpy.ops.file.pack_all()
 bpy.ops.wm.save_as_mainfile(filepath=str(folder/(tag+'.blend')),compress=True)
print('SHOT',S.camera.name,S.camera.location[:],S.frame_current,c.samples,round(time.time()-start,2),flush=True)
bpy.ops.render.render(write_still=True)
print('OK',tag,'TIME',round(time.time()-start,2),flush=True)
