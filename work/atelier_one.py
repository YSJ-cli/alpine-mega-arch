"""Still F440, first refinement: support transitions, tension hardware and aircraft separation."""
import bpy,math,sys,random,importlib
from pathlib import Path
work=Path(__file__).resolve().parent;project=work.parent;sys.path[:0]=[str(work),str(project)]
from pathlight import Graph,fieldlight,set_quality
from assembly import *
from wide_span import crown
from bpy_extras.object_utils import world_to_camera_view
def mat(name,color,metal,rough,emit=0,emission=(1,.44,.17),noise_=.24):
 m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);M[name]=m;g=Graph(m.node_tree)
 out=g.new('OutputMaterial');bs=g.new('BsdfPrincipled',name)
 world=g.new('NewGeometry');p=world.outputs['Position']
 if noise_>0:
  n=g.noise(g.vec(p,(1.41,.76,.47)),.73,4,.59,'Patina and wash')
  f=g.noise(p,3,3,.63,'Mill finish')
  base=g.mix(g.ramp(n,.33,.66),tuple(t*(1-noise_) for t in color),tuple(t*(1+noise_) for t in color))
  g.put(bs,'Base Color',base);g.bump(bs,f,.038,.304)
 else:g.put(bs,'Base Color',(*color,1))
 g.put(bs,'Metallic',metal);g.put(bs,'Roughness',rough)
 if emit:
  g.put(bs,'Emission Color',(*emission,1));g.put(bs,'Emission Strength',emit)
 g.put(out,0,bs.outputs[0]);m.cycles.emission_sampling='NONE';g.arrange(out)
 return m
def millwork():
 mat('Pewter',(.325,.37,.415),.531,.46,.031,(.52,.683,.88))
 mat('Bushing',(.141,.156,.17),.582,.384,.016,(.46,.59,.72))
 mat('Ti satin',(.511,.544,.572),.608,.377,.041,(.46,.59,.76))
 mat('Case iron',(.147,.159,.182),.457,.543,.029,(.46,.59,.772))
 mat('Dull oxide',(.228,.071,.026),.37,.613)
 mat('Tinted glazing',(.021,.042,.059),.31,.203,.038,(.376,.578,.74),.08)
 mat('Shop amber',(.5,.22,.048),.05,.41,3.46,(1,.32,.073),.0)
def diaphragm():
 group('33  /  Axial bearing housings')
 for i in range(4):
  q=Quaternion(Z,i*pi/2+pi/4)
  def p(u,d,h):return q@V((u,-d,h))
  def pl(u,d,h,l,w,r,m):box(p(u,d,h),(l,w,r),m,q,.15)
  def run(x,y,z,a,b,c,w,d,m):bar(p(x,y,z),p(a,b,c),w,d,m,.15,q@X)
  def rod(x,y,z,a,b,c,r,m):tube(p(x,y,z),p(a,b,c),r,m,14)
  # Deep tapered ribs with continuous rolled edges. Carry gallery loads to the narrow core.
  for s in (-1,1):
   path=[(-157,54,18),(-104,56,19),(-71,57,19),(-45,59,19.5),(-26,63.1,20.7),(-9,70,22),(5,80,24.6),(18,95,28),(31,114,33),(41,136,38),(53,152.1,42)]
   for j,((z,r,x),(zz,rr,xx)) in enumerate(zip(path,path[1:])):
    run(s*x,r,z,s*xx,rr,zz,10.34,7.43,'Case iron')
    run(s*x,r+4,z,s*xx,rr+4,zz,7.16,2.68,'Pewter')
    for off in (-4.58,4.58):run(s*x+off,r+4.84,z,s*xx+off,rr+4.84,zz,1.47,1.62,'Ti satin')
    pl(s*x,r+4.7,z,11.93,2.6,1.77,'Bushing')
    if j in (2,6,9):
     pl(s*x,r+6,z+1.06,8.92,2.19,3.77,'iron')
     for dx in (-2.87,2.87):rod(s*x+dx,r+7,z+1.06,s*x+dx,r+7.64,z+1.06,.71,'Pewter')
     worklight(p(s*x,r+7.9,z+1.24),.702)
   for x in (3,8):
    curve('Underdeck tendon',[p(s*(x+.16*(ax-18)),r-1.1,z) for z,r,ax in path],1.37 if x==3 else 1.04,'pipe',2)
   for z,r in [(-96,56),(-42,61),(-11,69),(5,81)]:
    pl(s*8,r,z,13.54,2.31,1.89,'steel');pl(s*8,r+1.48,z+.37,13.44,.86,.85,'Pewter')
   # A pair of massive horizontal trunnions is visible below the outer gallery.
   for x in (19,37):
    xx=x*s
    pl(xx,150.2,53.34,13.19,13.74,9.73,'iron');pl(xx,156.42,54.51,10.34,2.94,6.78,'Pewter')
    rod(xx,158,54.33,xx,159.45,54.33,3.21,'Bushing')
    rod(xx,159.45,54.33,xx,160.41,54.33,2.08,'Ti satin')
    rod(xx,160.41,54.33,xx,160.91,54.33,1.14,'Dull oxide')
   # Side panels under the operating deck. One lit bay per group leaves the structure legible.
   for k in range(5):
    x=s*(8.1+k*8.2)
    pl(x,155.,86.52,7.67,1.9,4.31,'Tinted glazing')
    pl(x,156.1,84.62,7.26,.98,.48,'Pewter')
    if k in (0,3):
     pl(x+.14,156.11,86.21,3.51,.24,.59,'Shop amber')
    pl(x,154.36,64.29,6.57,2.84,6.1,'Case iron')
    pl(x,155.98,64.29,5.59,.46,4.72,'Bushing')
    for t in (-1,0,1):pl(x,156.59,64.29+t*1.54,4.54,.86,.499,'ash')
   # Splayed heel under tower blade. The splayed webs transition into sleds on the widening.
   top=[(213,46.02,9.8),(181,51.5,11.62),(162,61,14.38),(142,76,18.8),(125,94,24.6),(113.4,113,31.37),(105.75,136.,39.03)]
   for (z,r,x),(zz,rr,xx) in zip(top,top[1:]):
    run(s*x,r+1.7,z,s*xx,rr+1.7,zz,6.63,4.66,'steel')
    run(s*x,r+4.12,z,s*xx,rr+4.12,zz,4.85,1.05,'Pewter')
    run(s*x+s*3.06,r+4.39,z,s*(xx+3.06),rr+4.39,zz,.84,1.11,'bright')
    pl(s*x,r+4.9,z,7.46,1.55,.77,'Bushing')
   pl(s*40.2,132.,105.22,12.1,26.41,4.57,'Case iron')
   pl(s*40.2,132.,107.23,10.66,25.77,1.91,'steel')
   for k in range(5):pl(s*40.2,131.1+k*3.05,108.39,9.46,1.74,.533,'ash' if k%2 else 'Bushing')
   for h in (110,113):
    rod(s*24,107,h,s*36,141,105.26,.54,'pipe')
  pl(0,154.3,65.01,8.68,6.37,10.27,'steel')
  pl(0,157.9,64.94,5.71,1.99,7.36,'iron')
  for h in (61.8,68.23):pl(0,159.34,h,5.53,.48,.74,'Pewter')
  for s in (-1,1):
   for hh in (64.,66.25):pl(s*1.33,159.11,hh,1.5,.46,.88,'ash')
  # A set of protected access ledges on the tower corners.
  for h,d in [(229,51.66),(261,51.5),(331,51.5)]:
   pl(0,d,h,17.68,9.83,1.46,'steel');pl(0,d+5.11,h-.37,17.89,.72,.72,'Pewter')
   rail(p(-8.41,d+5.09,h+.76),p(8.41,d+5.09,h+.76),1.37,3.33,'iron')
   for s in (-1,1):run(6.16*s,d-2.5,h-8.39,6.16*s,d+3.58,h-.59,1.39,1.26,'Bushing')
   if h==261:worklight(p(0,d+4.91,h-.76),.546)
def service():
 group('34  /  Access to the inspection race')
 for i in range(4):
  q=Quaternion(Z,i*pi/2)
  def p(x,y,z):return q@V((x,y,z))
  def pl(x,y,z,l,w,h,m):box(p(x,y,z),(l,w,h),m,q,.142)
  for sign in (-1,1):
   # Curved returns to the straight outer chords.
   for k in (-1,1):
    pts=[p(126+150*t,sign*(61.33-19.41*(1.-(1.-t)**2.38)+k*1.89),53.01-5.5*(1-t)**2) for t in np.linspace(0,1,22)]
    curve('Rolled transfer branch',pts,1.42,'Pewter' if k==1 else 'steel',2)
   for x in (147,166,186,206):
    d=sign*(61.33-19.41*(1-(1-(x-126)/150.)**2.38))
    pl(x,d,56.93,9.81,7.24,9.1,'steel');pl(x,d+sign*3.15,57.4,7.26,2.62,6.91,'Bushing')
    tube(p(x,d+sign*4.,57),p(x,d+sign*5.1,57),2.35,'ash',12)
   # Outer stringer lips, diaphragms and joint boxes under the main suspenders.
   for j in range(1,8):
    u=60+(673 if i%2 else 713.)*j/8
    pl(u,sign*39.6,102.09,10.12,10.41,6.56,'steel')
    pl(u,sign*43.6,99.12,12.41,4.52,6.02,'Bushing')
    pl(u,sign*46.31,100.01,10.88,1.83,4.28,'Pewter')
    pl(u,sign*33.1,107.23,6.61,6.36,2.57,'iron')
    for k in (-1,1):
     pl(u+k*3.17,sign*35.32,105.68,.96,8.61,3.96,'ash')
     tube(p(u+k*3,46.44*sign,99.78),p(u+k*3,47.91*sign,99.78),.88,'iron',8)
    pl(u,47.56*sign,99.81,2.66,.43,1.25,'Dull oxide')
    if j%2==0:worklight(p(u,47.82*sign,99.8),.442)
   if (i,sign) in ((0,1),(3,-1)):continue
   mid=342 if i==2 and sign==1 else 339+45*(i%2)
   for off in (-35,35):
    u=mid+off
    for h in (80.,84.23):
     pl(u,sign*138.4,h,19.62,2.12,.78,'ash')
    pl(u,sign*139,82,11.96,.87,3.23,'iron')
    for d in (-1,1):
     pl(u+d*7.34,sign*139.48,82.,3.4,1.61,4.22,'Bushing')
     worklight(p(u+7.34*d,140.54*sign,82.),.628)
     for k in range(4):
      pl(u+d*8.15,sign*(81.+13*k),87.87,1.64,10.21,1.38,'ash')
      pl(u+d*8.15,sign*(84.24+13*k),88.61,1.43,1.44,.5,'bright')
    for k in range(6):
     pl(u,sign*(89.1+6.87*k),87.38,9.45,6.12,.57,'steel' if k<4 else 'iron')
     for d in (-1,1):pl(u+d*4.72,sign*(89.1+6.87*k),87.76,.48,6,.41,'bright')
   # Loops and isolators terminate in the suspended service trunk.
   for off in (-1,1):
    curve('Berth bus',[p(mid+49+79*t,sign*(34+off*1.81),54.92-13.41*sin(pi*t)) for t in np.linspace(0,1,25)],.83,'pipe')
def arch_race():
 group('35  /  Compression straps and lifelines')
 for i in range(-39,40):
  x=i*25.625;z=crown(x);dz=crown(x+25.625)-z;a=V((x,0,z))
  q=Quaternion(Y,-atan2(dz,25.625));l=math.hypot(25.625,dz)
  def pt(u,y,h):return a+q@V((u,y,h))
  def pl(u,y,h,ll,d,r,m):box(pt(u,y,h),(ll,d,r),m,q,.126)
  for s in (-1,1):
   for h in (-15.94,16.12):
    pl(l*.5,s*51.98,h,l+.24,1.22,.76,'Pewter')
   # Flush metallic finish at the rib tops. Leave a clear dark central open lattice.
   pl(l*.5,s*26.76,17.42,l+.42,1.32,.65,'Pewter')
   pl(l*.5,s*46.6,17.49,l+.38,1.11,.57,'Pewter')
   for j in range(3):
    u=l*(j+.5)/3
    pl(u,s*51.89,12.87,l/3-.28,.759,4.87,'Pewter' if (i+j)%6 else 'ash')
    for dx in (-1,1):
     pl(u+dx*(l/6-.48),s*52.43,12.87,.261,.328,4.32,'steel')
   if i%8==0 and i:
    pl(0,s*58.89,1.22,8.32,1.36,21.38,'steel')
    for dx in (-1,1):
     pl(dx*4.12,s*59.14,.55,1.18,1.28,27.31,'Pewter')
     for h in (-12.,0.,13.4):
      tube(pt(dx*3.87,s*59.,h),pt(dx*3.87,s*60.53,h),.68,'Bushing',10)
    pl(0,s*52.7,20.57,7.96,5.21,.624,'Case iron')
   if i%8 in (2,5):
    pl(l*.5,s*30.27,17.54,7.56,4.69,1.31,'steel')
    for j in range(4):pl(l*.5-2.35+j*1.52,s*30.27,18.31,.75,3.91,.33,'iron')
def convoy():
 # Subtle banking and a broken ice plume make the two small ships readable over the cloud.
 for obj_ in list(S.objects):
  if obj_.name.startswith('trail') or obj_.name.startswith('Crystalline wake'):obj_.hide_render=True
 for k in ('blue','amber','red'):
  m=M[k];em=next(n for n in m.node_tree.nodes if n.type=='EMISSION')
  if k=='red':
   tree=m.node_tree;tree.animation_data_clear();em.inputs[1].default_value=47
  else:em.inputs[1].default_value=66.4 if k=='blue' else 12.8
 mk='Aircraft ice crystals';m=bpy.data.materials.new(mk);M[mk]=m;g=Graph(m.node_tree)
 out=g.new('OutputMaterial');geo=g.new('NewGeometry')
 n=g.noise(geo.outputs['Position'],.44,4,.647);th=g.new('VectorMath');th.operation='DOT_PRODUCT';g.put(th,0,geo.outputs['Normal']);g.put(th,1,geo.outputs['Incoming'])
 lit=g.mul(g.ramp(n,.16,.72),g.op('POWER',g.op('ABSOLUTE',th.outputs[1],.0),2.28))
 shape=g.new('TexCoord').outputs['Generated']
 sp=g.new('SeparateXYZ');g.put(sp,0,shape)
 mask=g.mul(.34,g.mul(lit,g.ramp(sp.outputs[0],.01,.978)))
 g.put(out,0,g.shader(mask,g.new('BsdfTransparent').outputs[0],g.em((.692,.836,.982),1.42)));g.arrange(out);m.cycles.emission_sampling='NONE'
 for i,(position,aim,bank) in enumerate([((306,-406,153),(.99,-.127,.084),.18),((-609,-188,77),(.99,-.072,.089),-.246),((-107,-258,9),(.983,-.201,.065),-.164)]):
  o=S.objects['Kestrel.%d'%i];o.location=position;o.rotation_euler=(V(aim).to_track_quat('X','Z')@Quaternion(X,bank)).to_euler()
  group('36  /  Ice deposition',o)
  for s in (-1,1):
   rings=[]
   for k in range(48):
    t=k/47;d=(157 if i==1 else 131)*t
    off=t*t*(8.31+4.2*i)+t*.55*sin(34*t+s)+t*.24*sin(59*t)
    cen=V((-12-d,6.16*s+off,-.35+t*(2.81*cos(t*5)+.376*sin(55*t+s))))
    radius=(.627+1.61*t)*(1+sin(t*26+s)*.14)
    rings.append([cen+V((0,cos(a*pi/6)*radius,sin(a*pi/6)*radius)) for a in range(12)])
   ob=loopmesh('Vapour trail',rings,mk,False,0,True)
   ob.visible_shadow=False;ob.visible_diffuse=False;ob.visible_glossy=False
def create():
 millwork();diaphragm();service();arch_race();convoy();build_parts()
 for name,c in links.items():
  for o in c.objects:o.cycles.use_motion_blur=False
 S.frame_set(440)
 for name in ('Kestrel.0','Kestrel.1','Kestrel.2'):
  q=world_to_camera_view(S,S.camera,S.objects[name].matrix_world.translation)
  print(name,round(1920*q.x),round(1080*(1-q.y)),round(q.z))
