"""Snow sheds & bored tunnel returns. Coordinates are chainage outward, cross-track offset, altitude."""
from assembly import *
from terrain import grid,noise
from pathlight import fieldlight,Graph
from wide_span import crown
def shape(name,stations,m,reverse=False):
 v=[];f=[];n=len(stations[0])
 for j,row in enumerate(stations):
  for k,pt in enumerate(row):
   v.append(pt)
   if j*k>0:
    a=j*n+k;face=(a-n-1,a-n,a,a-1)
    f.append(face[::-1] if reverse else face)
 return mesh(name,v,f,m,False)
def trim_ends():
 # Shorten parametric rails at the new reinforced castings. Preserve the middle eighty-five percent.
 for col in list(bpy.data.collections):
  if not col.name.startswith(('01  ','35  ','30  ','29  ')):continue
  for o in list(col.objects):
   if o.type!='MESH' or not o.modifiers or o.modifiers[0].type!='NODES':continue
   m=o.data
   v=np.empty((len(m.vertices),3),'f');m.vertices.foreach_get('co',v.ravel())
   if col.name.startswith(('01  ','35  ')):hide=np.abs(v[:,0])>872.02
   elif col.name.startswith('29  '):hide=np.abs(v[:,0])>970
   else:
    hide=(np.abs(v[:,0])>990)&(np.abs(v[:,1])<60)
    # Keep the through road surface. Remove only the block pier, end lamps & toe hardware.
    hide &= ((v[:,2]<-60)|(v[:,2]>104.7))
   if not np.any(hide):continue
   if np.all(hide):bpy.data.objects.remove(o,do_unlink=True);continue
   r=np.empty_like(v);scale=np.empty_like(v)
   for data,suffix in [(r,'Rotation'),(scale,'Scale')]:
    m.attributes['module_'+suffix].data.foreach_get('vector',data.ravel())
   mn=bpy.data.meshes.new(m.name+' / portal cut');mn.from_pydata(v[~hide].tolist(),[],[])
   for data,suffix in [(r,'Rotation'),(scale,'Scale')]:
    a=mn.attributes.new('module_'+suffix,'FLOAT_VECTOR','POINT');a.data.foreach_set('vector',data[~hide].ravel())
   mn.update();o.data=mn
 # The old drift caps beyond the collar were on the removed pieces.
 drift=next(o for o in S.objects if o.name.startswith('Drift caps'))
 m=drift.data
 v=np.empty((len(m.vertices),3),'f');m.vertices.foreach_get('co',v.ravel())
 idx=np.empty(len(m.loops),'i');m.loops.foreach_get('vertex_index',idx)
 if len(idx)==4*len(m.polygons):
  idx=idx.reshape(-1,4);keep=~np.any((np.abs(v[idx,0])>871.6)&(v[idx,2]>129.),axis=1)
  idx=np.ascontiguousarray(idx[keep],dtype=np.int32).ravel()
  mn=bpy.data.meshes.new('Receding pack');mn.vertices.add(len(v));mn.vertices.foreach_set('co',v.ravel())
  mn.loops.add(len(idx));mn.loops.foreach_set('vertex_index',idx);mn.polygons.add(len(idx)//4)
  mn.polygons.foreach_set('loop_start',np.arange(len(idx)//4,dtype='i')*4)
  mn.polygons.foreach_set('use_smooth',np.ones(len(idx)//4,dtype='?'));mn.materials.append(m.materials[0]);mn.update();drift.data=mn
 # Recess all terrain that would otherwise block through traffic. New custom landforms bridge this cut.
 for ob in S.objects:
  if not ob.name.startswith(('Snow range','East cut','Traverse / wind')):continue
  m=ob.data
  v=np.empty((len(m.vertices),3),'f');m.vertices.foreach_get('co',v.ravel())
  x,y,z=v.T;u=np.abs(x);lat=np.abs(y)
  h=71.+np.maximum(0,lat-59.)*1.43+np.maximum(0,818.-u)*1.57+np.maximum(0,u-1401.)*1.53
  z[:]=np.minimum(z,h-ob.location.z)
  m.vertices.foreach_set('co',v.ravel());m.update()
def bore(sign):
 east=sign==1
 base=888 if east else 808
 skew=0. if east else -1.31
 sill=102.84
 length=1360.
 def portal(y):return base+skew*y
 def pt(d,y,z):return V((d*sign,y,z))
 def slab(d,y,z,l,w,h,m='steel',be=.144):box(pt(d,y,z),(l,w,h),m,I,be)
 def beam(a,b,w,d,m='steel',axis=None):bar(pt(*a),pt(*b),w,d,m,.145,axis)
 def dowel(a,b,r,m):tube(pt(*a),pt(*b),r,m,16)
 def lamp(d,y,z,r=.633):worklight(pt(d,y,z),r)
 name='East' if east else 'West'
 group('38  /  '+name+' bore · rail alignment')
 # The road is fully open from the slab through a 300m curved-out-of-sight bore.
 def drift(d):return 0 if d<1120 else sign*.00151*(d-1120)**2
 def path(d,y,z):return pt(d,y+drift(d),z)
 def road(name,y,z,w,h,mat,start=1046):
  for a in range(start,1358,16):
   b=a+16
   bar(path(a,y,z),path(b,y,z),w,h,mat,.091)
 road('Slab',0,98.61,93.,6.39,'stone',1036)
 for s in (-1,1):
  road('Way',s*17.18,102.01,34.31,1.18,'Bushing')
  for lat in (5.24,7.51,22.94,25.56):road('Rail',s*lat,102.84,.81,.665,'Ti satin')
  road('Walk',s*34,103.48,9.61,2.53,'steel')
  for a in range(1046,1355,4):bar(path(a,5*s,102.51),path(a,28*s,102.51),.58,.38,'iron')
 # The lining has a broad faceted vault. Its reveal is skewed at the west abutment.
 def xy(k):
  return [(-1.,0.),(-1.,.684),(-.894,.851),(-.596,.973),(-.364,1.),(.364,1.),(.596,.973),(.894,.851),(1.,.684),(1.,0.)][k]
 def cross(d,w,h,shift=0.,flat=False,baseZ=101.38):
  row=[]
  for k in range(10):
   y,t=xy(k);s=shift*y*w if not flat else 0.
   row.append(path(d+s,w*y,baseZ+h*t))
  return row
 # through shell; only structural rings over the opening, no cap or texture plane
 def shell(a,b,wa,ha,wb,hb,material,sa=0,sb=0,nm='Reveal'):
  shape(name+' / '+nm,[cross(a,wa,ha,sa),cross(b,wb,hb,sb)],material,east)
 width=48.42;high=59.2 if east else 67.3
 transition=1020.
 shell(base,transition,width,high,43.,44.7,'Case iron',skew,0,nm='Tapered throat')
 for d in range(1020,1360,10):shell(d,d+10,43.,44.7,43.,44.7,'Bushing',0,0,nm='Vault segment')
 def rib(pos,w,h,oblique,size,t,ma):
  pts=cross(pos,w,h,oblique)
  for j,(a,b) in enumerate(zip(pts,pts[1:])):
   bar(a,b,size,t,ma,.135,V((sign,skew*.12,0)))
 # Intermediate compression rings, alternating fixtures and dual lines of perspective lighting.
 for j,t in enumerate([.037,.099,.178,.281,.402,.539,.692,.84,.98]):
  w=width*(1-t)+43*t;h=high*(1-t)+44.7*t;d=base*(1-t)+transition*t
  rib(d,w-.72,h-.71,skew*(1-t),2.72,2.73,'Pewter' if j==0 else 'steel' if j%3 else 'ash')
  for side in (-1,1):
   y=(w-2.67)*side
   x=d+skew*y*(1-t)
   slab(x,y,114.,2.02,1.68,5.63,'iron')
   if j in (0,2,4,7):
    slab(x,y,114.9,1.24,2.16,3.62,'Shop amber')
    slab(d+skew*(1-t)*side*14.7,side*14.7,101.38+h-2.,2.11,3.12,.91,'Shop amber')
    lamp(d+skew*(1-t)*side*14.71,side*14.71,101.38+h-3.68,.736 if j<2 else .522)
    lamp(x,y-side*.89,115.17,.55)
    if j in [0,2,4,6]:
     fieldlight('Rail gallery lamp',pt(x+1,y-side*3.91,124.),568 if j<3 else 261,2.14,(1,.352,.083))
   slab(x,y,128.,1.7,2.11,1.92,'Bushing')
 for j,d in enumerate(range(1026,1356,17)):
  rib(d,42.4,44.,0,1.37,1.77,'steel')
  for s in (-1,1):
   a=path(d,s*39.31,115)
   box(a,(2.88,1.32,1.46),'Shop amber')
   if j<9:worklight(a+Z*.95,.52)
   if j%3==1:fieldlight('Tunnel sodium',path(d,s*37.,129.),158,1.65,(1.,.356,.071))
 for s in (-1,1):
  for y,z,r in [(41.38,118.,.76),(41.07,126.,.43),(39.72,107.3,.37)]:
   curve('Tunnel services',[path(d,s*y,z) for d in np.linspace(portal(y*s),1358.,46)],r,'pipe',1)
 # A continuous, stepped concrete and alloy reveal under a weather visor.
 group('39  /  '+name+' portal · hood & intake')
 w,h=width,high
 shell(base-1.3,base+6.1,w,h,w-1.71,h-1.32,'iron',skew,skew)
 shell(base-1.39,base-1.41,w,h,w+13.51,h+12.3,'stone',skew,skew)
 shell(base-1.44,base+47.,w+13.51,h+12.3,w+16.,h+15.6,'steel',skew,skew)
 for dd,ex,wd,m in [(-2.1,.1,2.58,'Ti satin'),(-2.68,2.67,2.43,'Bushing'),(-3.3,5.27,2.58,'Pewter'),(-2.12,8.8,2.79,'ash'),(-1.9,11.63,2.46,'steel')]:
  rib(base+dd,w+ex,h+ex,skew,wd,wd,m)
 for s in (-1,1):
  # Heavy vertical cheeks frame and anchor the foot of the arch.
  y=57.2*s;lip=portal(y)
  slab(lip+34.,y,123.,64.16,14.2,50.6,'iron')
  slab(lip+5.6,y,121.21,17.77,16.6,45.79,'steel')
  slab(lip-3.77,y,120.41,4.9,12.51,42.73,'Pewter')
  for d in (-4.26,4.26):
   slab(lip-7.48,y+d,120.61,2.86,2.13,40.5,'Ti satin')
  for z in (102.,114.,126.,139.):
   slab(lip-6.11,y,z,4.4,15.,2.36,'Bushing')
   for dy in (-5.7,5.7):dowel((lip-8.2,y+dy,z),(lip-9.22,y+dy,z),.781,'ash')
  slab(lip+12.4,y,87.82,43.,18.71,24.67,'steel')
  slab(lip+8.33,y,99.8,36.41,21.33,4.2,'ash')
  slab(lip-4.87,y,108.,7.9,7.81,13.69,'Bushing')
  beacon(pt(lip-4.87,y,115.),.84,2.61)
  slab(lip-7.57,y,133.87,4.32,8.7,5.74,'Bushing')
  for k in (-1,1):lamp(lip-10.,y+k*2.31,134.,.766)
  # An enclosed service spine hinges into each arch flange.
  u=871.25
  for yy in (35.5,49.3):
   # Longitudinal keel sits above roadway and lands directly on the vault.
   beam((u-12,yy*s,crown(u-12)-6),(971,yy*s,166.47),9.7,13.,'iron',Y)
   beam((u-12,yy*s,crown(u-12)+8),(972,yy*s,188.48),9.9,10.46,'steel',Y)
  for j in range(8):
   d=u+j*13.11;r=(d-u)/105.
   top=crown(u)*(1-r)+r*175.43
   box(pt(d+6.3,37.33*s,top+14.),(13.12,35.96,6.84),'ash' if j%4 else 'steel',Quaternion(Y,.157*sign),.158)
   for off in (-1,1):slab(d+6.3,37.33*s+off*13.,top+17.51,13.6,1.87,1.09,'bright')
   slab(d+6.22,54.76*s,top,12.81,5.24,28.07,'steel')
   slab(d+6.24,57.65*s,top,12.24,.921,21.84,'ash' if j%4 else 'Pewter')
   for off in (-8.97,9.1):slab(d+6.24,58.51*s,top+off,12.52,.84,.98,'Bushing')
   if j%3==0:slab(d,57.21*s,top,2.65,7.76,34.81,'iron')
  # Lateral armored springer and angled return to the abutment on either side.
  if lip<875:
   beam((lip,y,139.),(lip+48,49*s,crown(lip+48)-13.41),12,11,'iron',Y)
   beam((lip+28,y,135.52),(lip+84,54*s,crown(lip+84)-12.),8,7.,'steel',Y)
   for k in range(3):
    d=lip+6+k*15
    if d<850:slab(d,56*s,(crown(d)+133)*.5,8,10,crown(d)-143,'steel')
  slab(941,59*s,118.,97.,11.63,81.73,'steel')
  for j in range(5):
   d=901+19*j
   slab(d,66.27*s,122.,7.51,6.13,76.16,'iron')
   slab(d,69.4*s,123.,4.89,1.61,72.9,'Pewter')
   slab(d+6.2,65.61*s,135.13,10.,1.97,12.11,'Bushing')
   for z in (130,133,136,139):slab(d+6.2,66.79*s,z,9.33,1.1,.96,'ash')
   if j in (0,3):lamp(d,70.81*s,141,.69)
  # Root housing and its foundation are carried down to exposed rock.
  slab(964,s*55.6,-24.,148.,17.,245.,'stone')
  slab(960,s*64,59,113,5,10,'steel')
  for t in (907,944,979):
   slab(t,s*64,72.,9,14.,63.,'steel')
 for z in (0.,3.9):
  beam((portal(-28)-6.21,-28,102+high+z),(portal(28)-6.21,28,102+high+z),3.22,2.71,'steel')
 for y in (-23,-9,9,23):
  slab(portal(y)-6.95,y,high+96.67,4.1,5.04,2.81,'iron')
  lamp(portal(y)-9.14,y,high+96.59,.72)
 # Stone arch roof extends over the deep tunnel and rises into the massif.
 group('40  /  '+name+' • buried crown')
 uu=np.linspace(841,1870,296,dtype='f')[None,:]
 yy=np.linspace(-614,614,357,dtype='f')[:,None]
 rnd=0.
 for j,(period,amp) in enumerate([(131,43),(72,26),(31,13),(14,6.8),(6,2.88)]):
  rnd+=amp*((1-np.abs(noise(.931*uu-.341*yy,.699*uu+yy,period,116+j+13*sign)))**2-.48)
 # Smooth rock around the lining. The leading lip drops away outside the clear arch.
 yabs=np.abs(yy)
 edge=958.+13*noise(uu,yy,36,22)+11*noise(uu,yy,81,17)+np.clip(62-yabs,0,62)*.31
 d=edge+np.maximum(0,uu-841.)*(1870.-edge)/(1870-841)
 slope=212+.57*(d-1017)-.682*np.abs(yy+86)+rnd
 slope-=1.24*np.maximum(0,d-1259.)
 spur=226.-.675*np.abs(d-1125)-.72*np.abs(yy-85)+rnd
 z=np.maximum(slope,spur)
 z=np.maximum(z,159.-.71*np.maximum(0,yabs-44)+.37*rnd)
 # Close the rock behind the reinforced visor. No polygons cross the running rails.
 z=np.maximum(z,167-.063*np.maximum(0,d-970)-np.maximum(0,yabs-45)*.49+np.clip((d-966)/73,0,1)*12+close_noise(rnd))
 z-=np.maximum(0,d-1417.)*1.64+np.maximum(0,yabs-324.)*1.54
 z+=(np.clip((d-1005.)/116.,0,1)*np.clip((1609-d)/182.,0,1))*27
 zfirst=z[:,0:1];xx=d[:,0:1]
 a=np.clip((yabs-42.)/25,0,1)
 lower=(np.ones_like(xx)*155.-a*223.+np.minimum(np.zeros_like(xx),120-yabs)*.58)
 lower=np.minimum(lower,zfirst-1.)
 botx=xx-a*(24+18*noise(xx,yy,39,35))
 xfull=np.concatenate([botx,d],axis=1);zfull=np.concatenate([lower,z],axis=1)
 if east:grid('Gneiss · east avalanche roof',xfull,yy,zfull,'rock',True)
 else:grid('Gneiss · west avalanche roof',-xfull[:,::-1],yy,zfull[:,::-1],'rock',True)
def close_noise(f):return np.clip(f*.26,-6,6)
def create():
 trim_ends()
 for sign in [-1,1]:bore(sign)
 build_parts()
 for k,c in links.items():
  if k.startswith(('38  ','39  ','40  ')):
   for ob in c.objects:ob.cycles.use_motion_blur=False
