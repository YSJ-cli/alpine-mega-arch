"""Second pass. Snow-roof transitions, atmospheric depth, sunset key and a textured upper sky."""
from pathlib import Path
import bpy,sys
work=Path(__file__).resolve().parent;root=work.parent;sys.path[:0]=[str(work),str(root)]
from assembly import *
from pathlight import Graph,fieldlight
from atelier_one import mat
from wide_span import crown
from terrain import noise,grid
from frost_finish import ridge
def classify_drift():
 group('41  /  Cornices · terminal shoulders')
 r=random.Random(5444);fm=([],[])
 for sign in (-1,1):
  east=sign==1;skew=0 if east else -1.31;base=888 if east else 808
  high=59.2 if east else 67.3
  def p(d,y,z):return V((d*sign,y,z))
  def b(d,y,z,l,w,h,m,rot=0,be=.136):box(p(d,y,z),(l,w,h),m,Quaternion(Y,rot*sign),be)
  def tube_at(a,b,r,m):tube(p(*a),p(*b),r,m,12)
  # Transverse closure of the arched ribs. The vehicle gauge stays clear throughout.
  def cap(d):return crown(871.25)+(175.43-crown(871.25))*(d-871.25)/105
  for j in range(9):
   x=871.25+j*13.10
   h=cap(x+6.55)
   if j<8:
    b(x+6.548,0,h+9.84,13.55,56,8.49,'iron',.21)
    b(x+6.548,0,h+14.5,13.01,40,2.06,'steel',.21)
    for k in (-1,1):b(x+6.54,k*14.7,h+15.76,13.16,1.61,1.27,'ash',.21)
   if j in (0,4):
    b(x,0,cap(x)+16.3,8.2,121.,5.66,'Bushing',.213)
    for t in (-3.45,3.45):
     b(x+t,0,cap(x+t)+19.1,1.84,119.72,1.21,'Pewter',.218)
    for s in (-1,1):
     b(x,s*57.54,cap(x),7.6,6.41,38.22,'iron',.198)
     b(x,s*60.25,cap(x),5.81,2.49,37.15,'ash',.198)
     b(x,s*60.51,cap(x)-10,4.55,3.11,6.96,'Bushing')
     worklight(p(x,s*62.2,cap(x)-10),.714)
     if j==0:beacon(p(x,s*51,cap(x)+19.41),.71,1.78)
   for y in (-49,-27,-14,13.8,26.84,49):
    ridge(fm,p(x,y,cap(x)+17.87),p(x+13.4,y,cap(x+13.4)+17.87),r.uniform(1.43,3.4),r.uniform(1.09,2.69),tilt=.47)
   if j<=7:
    for k in range(14):
     y=r.choice([-51,51,-45,45,-29,29,-35,35]);x0=r.uniform(x,x+13)
     dot(p(x0,y+r.uniform(-3,3),cap(x0)+17.22),r.uniform(.19,1.19),'frost',(1.59,1.01,.72))
  # Deep mechanical skirts over both portals and turbine ventilation crowns.
  for s in [-1,1]:
   for j in range(6):
    x=880+14.42*j;h=cap(x)
    b(x,59*s,h-1,12.17,2.42,14.73,'Case iron',.206)
    b(x,60.34*s,h-1,10.68,1.31,12.64,'Bushing',.206)
    for z in (-4.8,-2.31,.15,2.58,5.07):b(x,61.3*s,h+z-1.4,10.53,1.13,.91,'steel',.206)
    for z in (11.68,-12.18):b(x,s*58.54,h+z,14.49,1.57,1.36,'Pewter',.204)
    if j%2==0:
     b(x,s*57.14,cap(x)+16.,2.41,5.32,4.83,'iron')
     b(x,s*58.54,cap(x)+17.79,2.77,4.11,1.36,'ash')
   y=54*s;d=base+skew*y
   for k in (-1,1):
    tube_at((d-6.94,y+k*4.31,101),(d-6.94,y+k*4.31,139),.68,'ash')
   beam_end=p(d-6.9,y,120.)
   fieldlight('Shed · sodium cluster',beam_end,264.,2.31,(1,.4,.122))
   b(d-4.74,y,143,8.44,14.93,2.18,'ash')
   b(d-4.77,y,143.78,8.21,14.54,1.29,'snow')
   for k in range(4):
    d1=d-3.8-16*k
    b(d1,y*.84,105.79,1.64,2.81,7.33,'steel')
    b(d1,y*.84,109.83,1.81,3.03,1.18,'iron')
    worklight(p(d1,y*.84,110.59),.513)
  # Blasted approach rock rises against and partially over the portal skin.
  aa=np.linspace(756.,1367.,258,dtype='f')[None,:]
  vv=np.linspace(-480.,459.,363,dtype='f')[:,None]
  fields=0
  for k,(w,h) in enumerate([(156,44),(83,34),(37,20),(18,10),(8,5),(4,2.8)]):
   f=noise(.81*aa-.61*vv,.41*aa+vv,w,209+13*sign+k)
   fields=fields+h*((1.-np.abs(f))**1.85-.45)
  dx=aa+noise(aa,vv,37.,17)*7.44
  dy=vv+noise(aa,vv,42.,18)*11.84
  vabs=np.abs(vv)
  zz=211.-.756*np.abs(dx-1056.)-.639*np.abs(dy+66)+fields
  zz=np.maximum(zz,165.-.763*np.abs(dx-978)-.783*np.abs(dy+113)+fields*.639)
  zz=np.maximum(zz,212.-.803*np.abs(dx-1091)-.715*np.abs(dy-99)+fields*.817)
  if not east:
   zz=np.maximum(zz,236.-.735*np.abs(dx-1004)-.659*np.abs(dy+39)+fields*.467)
  zz-=np.maximum(0.,826.-aa)*1.5+np.maximum(0.,aa-1207.)*1.11+np.maximum(0.,vabs-285)*1.96
  # The top of the throat, never its floor, is covered by the drift.
  leading=921.+np.maximum(0.,58.-vabs)*.61+noise(aa,vv,47.,69)*15.
  d=leading+np.maximum(0.,aa-756.)*(1367.-leading)/611.
  cap_z=np.maximum(zz,161.+8.*noise(aa,vv,64.,53)-np.maximum(0,vabs-55.)*.95)
  cap_z+=np.clip((d-927.)/68.,0,1)*19.
  cap_z-=np.maximum(0.,d-1222.)*.412
  # Add a natural face around the two sides without crossing the lining.
  edge=d[:,0:1]
  front=np.clip((vabs-51.)/32.,0.,1.)
  toe=edge-67.*front
  u=np.concatenate([toe,edge-16.*front,d],axis=1)
  zleft=np.minimum(cap_z[:,0:1]-3,159.-front*200)
  leftz=np.minimum(cap_z[:,0:1]-1.5,163.-front*69)
  top=np.concatenate([zleft,leftz,cap_z],axis=1)
  if east:grid('Eastern schist eyebrow',u,vv,top,'rock',True)
  else:grid('Western schist eyebrow',-u[:,::-1],vv,top[:,::-1],'rock',True)
  for y in (-84,-69,72,91):
   for j in range(6):
    u=r.uniform(923,983)
    z=r.uniform(38,124)
    dot(p(u,y+r.uniform(-7,6),z),r.uniform(8,19),'rock',(1.16,.94,1.91),Quaternion(Y,r.uniform(-.5,.41)))
 mesh('Wind-pressed snow over the sill',*fm,'frost',True)
def valleys():
 # Replace the interior density field. All other volumes (gusts, scud, iron dust and spindrift) stay in place.
 o=next(a for a in S.objects if a.name.startswith('Cloud field'))
 old=o.data
 a=bpy.data.volumes.new('Glacier air · dusk');a.filepath=str(work/'EveningReef.vdb')
 a.grids.load();assert a.grids.get('density') is not None
 a.render.clipping=.00001;a.materials.append(M['Mixed-phase droplets']);o.data=a
 if not old.users:bpy.data.volumes.remove(old)
 o.name='Cloud field  /  evening convection'
 m=a.materials[0];n=next(n for n in m.node_tree.nodes if n.type=='PRINCIPLED_VOLUME')
 n.inputs['Anisotropy'].default_value=.46;n.inputs['Density'].default_value=.034
 n.inputs['Color'].default_value=(.917,.959,1,1)
 for k,amount in [('summit',.00525),('plumes',.0187),('cornice',.096)]:
  n=next(n for n in M['Blowing snow / '+k].node_tree.nodes if n.type=='PRINCIPLED_VOLUME')
  n.inputs['Density'].default_value=amount
 from whitewind import airsheet
 # Snow entrained at the foot and drawn right under the portal waist.
 pos=airsheet('summit',(.883,.946,.996),.0104,.407,(-95,-165,-150),(-1005,-51,171),.539,-.31)
 pos((939,-134,63),.518,-.255)
 pos((-151,76,96),.403,-.516)
 pos((-576,263,63),.487,-.24)
 pos((-388,-427,-132),.69,-.261)
def low_sun():
 # Faint cirrus bands and a veil of forward scatter; the original multiple-scattering sky lights the surfaces.
 tr=S.world.node_tree;g=Graph.__new__(Graph);g.t=tr;g.count=0;nd=tr.nodes
 bg=nd['Background.001'];base=bg.inputs[0].links[0].from_socket
 tc=nd['Texture Coordinate'].outputs['Generated'];z=g.z(tc)
 dp=g.new('VectorMath','Toward the western limb');dp.operation='DOT_PRODUCT';g.put(dp,0,tc);g.put(dp,1,(.982,.064,.197))
 limb=g.op('POWER',g.ramp(dp.outputs[1],.671,1.),5.3)
 shelf=g.ramp(z,.143,-.031);band=g.vec(tc,(.976,2.89,16.14))
 wisps=g.noise(band,4.03,5.1,.652,'Alpenglow ribbons')
 fbm=g.noise(g.vec(tc,(1.44,1.69,6.2)),6.73,6,.641,'Feathery stratocumulus')
 patch=g.ramp(g.add(g.mul(.42,wisps),g.mul(.58,fbm)),.438,.672)
 ice=g.mul(g.add(.095,g.mul(.291,shelf)),patch)
 highlights=g.mix(limb,(.713,.784,.907),(2.06,1.48,.851))
 col=g.mix(ice,base,highlights)
 nd['Mix (Legacy)'].inputs[1].default_value=(.019,.059,.137,1)
 g.put(bg,0,col);g.arrange(next(n for n in nd if n.type=='OUTPUT_WORLD'))
 d=next(o for o in S.objects if o.type=='LIGHT' and o.data.type=='SUN')
 d.data.energy=10.96;d.data.angle=radians(.645);d.data.color=(1,.703,.458)
 nd['Background'].inputs[1].default_value=.121
 # Lift cold brushed flats on the lee side without lifting black joint seams.
 for m in ('skin','steel','bright','ash'):
  tree=M[m].node_tree;ng=Graph.__new__(Graph);ng.t=tree;ng.count=0
  bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED');out=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
  color=bs.inputs['Base Color'].links[0].from_socket
  ng.put(bs,'Base Color',ng.vec(color,(1.062,1.075,1.092)));ng.arrange(out)
def create():
 classify_drift();valleys();low_sun()
 build_parts()
 for name,c in links.items():
  if name.startswith(('41 ','24 ')):
   for ob in c.objects:ob.cycles.use_motion_blur=False
 S.frame_set(440)
