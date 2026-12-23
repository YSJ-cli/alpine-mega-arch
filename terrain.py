"""Multi-resolution alpine relief. Fields are generated in world metres, with continuous borders."""
from assembly import *
def noise(x,y,period,seed=0):
 u=x/period+seed*4.36;v=y/period+seed*1.794
 i=np.floor(u).astype(np.int32);j=np.floor(v).astype(np.int32)
 a=u-i;b=v-j;a=a*a*(3-2*a);b=b*b*(3-2*b)
 r=np.random.default_rng(1654+seed).uniform(-1,1,(521,521)).astype('f')
 return (1-b)*((1-a)*r[i%521,j%521]+a*r[(i+1)%521,j%521])+b*((1-a)*r[i%521,(j+1)%521]+a*r[(i+1)%521,(j+1)%521])
def grid(name,x,y,z,ma,smooth=True,seal=None):
 ny,nx=z.shape;n=nx*ny
 coords=np.stack([np.broadcast_to(x,z.shape),np.broadcast_to(y,z.shape),z],axis=2).astype('f').reshape((-1,3))
 idx=np.arange(n,dtype=np.int32).reshape((ny,nx))
 a=idx[:-1,:-1].ravel();f=np.stack([a,a+1,a+nx+1,a+nx],axis=1)
 if seal!=None:
  e=np.r_[idx[0,:-1],idx[:-1,-1],idx[-1,:0:-1],idx[:0:-1,0]]
  bc=coords[e].copy();bc[:,2]=seal
  coords=np.vstack([coords,bc,[[0,0,seal]]]).astype('f')
  k=n+np.arange(len(e));t=np.roll(k,-1)
  f=np.vstack([f,np.stack([e,k,t,np.roll(e,-1)],axis=1),np.stack([k,k*0+n+len(e),t,t],axis=1)]).astype(np.int32)
 m=bpy.data.meshes.new(name);m.vertices.add(len(coords));m.vertices.foreach_set('co',coords.ravel())
 m.loops.add(f.size);m.loops.foreach_set('vertex_index',f.ravel())
 m.polygons.add(len(f));m.polygons.foreach_set('loop_start',np.arange(len(f),dtype=np.int32)*4)
 if smooth:m.polygons.foreach_set('use_smooth',np.ones(len(f),np.bool_))
 m.materials.append(M[ma]);m.update()
 return obj(name,m)
def axis(keys):
 return np.r_[tuple(np.linspace(x,X,n,endpoint=False,dtype='f') for (x,n),(X,N) in zip(keys,keys[1:]))+(np.array([keys[-1][0]],dtype='f'),)]
def land(white):
 group('06   /   Massif · granite & névé')
 size=183 if white else 275
 a=axis([(-21000,size//3),(-6300,size//2),(-2250,size*2),(2250,size//2),(6300,size//3),(21000,0)])
 x=a[None,:];y=a[:,None];d=np.hypot(x,y)
 # Bent ridge axes, scalloped cirques and sharp watershed crests
 u=x+noise(x,y,590,32)*164+noise(x,y,172,11)*54+noise(x,y,50,31)*13
 v=y+noise(x,y,820,24)*212+noise(x,y,210,4)*80+noise(x,y,50,21)*14
 a1=np.hypot(u,v)
 mount=np.clip((a1-1420)/1460,0,1)
 ridge=0.;weight=1.
 for i,(w,h) in enumerate([(980,660),(510,370),(253,202),(120,107),(52,54),(25,25),(11,12),(5,6)]):
  f=noise(.82*u-.45*v,.61*u+v,w,i+3);r=(1-np.abs(f))**2
  ridge=ridge+h*(r-.435)*weight;weight=np.clip(.4+1.35*r,.45,1.25)
 z=-720+mount*(715+210*noise(u,v,1400,52)+.063*np.minimum(a1-2200,3400))+(ridge*.395)*(.34+.66*mount)
 for px,py,h,steep in [(-1550,900,621,1.06),(630,2070,550,.85),(2160,35,579,1.07),(1690,-1480,558,1.08),(-220,3050,855,1.12),(-2160,1990,1090,1.27),(3260,1240,683,1.1),(-3100,3750,1416,1.11),(5300,2400,1360,1.37),(4360,-1600,1960,1.26),(-128,1940,660,1.42),(-663,1895,890,1.33),(-2870,-310,1210,1.25),(3590,4100,1160,1.1)]:
  z=np.maximum(z,.74*h-steep*np.hypot(.62*u+.38*x-px,(.62*v+.38*y-py)*1.1)*.86+.22*ridge)
 for i in range(4):
  t=i*pi/2;xx=x*cos(t)+y*sin(t);yy=-x*sin(t)+y*cos(t)
  z=np.maximum(z,147-1.42*np.maximum(0,998-xx)-np.abs(yy)*.91+np.maximum(0,xx-1030)*.094+.18*ridge+noise(xx,yy,121,2)*32)
  z=np.where((np.abs(yy)<69)&(xx<991)&(xx>680),np.minimum(z,85+(xx-953)*1.14),z)
  z=np.where((np.abs(yy)<48)&(xx>927)&(xx<1050),np.maximum(z,73+.28*(xx-940)+noise(xx,yy,36)*8),z)
 # Hold the southern approach open. The observation ridge has its own centimetre mesh.
 A=(x-P.x)*R.x+(y-P.y)*R.y;B=(x-P.x)*U.x+(y-P.y)*U.y
 z=np.minimum(z, -128+np.maximum(0,np.abs(A)-80)*1.46+np.maximum(0,B-55)*1.32+np.maximum(0,-B-470)*.7)
 z=np.maximum(z,112-np.abs(A)*.85-np.maximum(0,B-15)*1.77-np.maximum(0,-B-25)*.55+ridge*.16)
 z=np.minimum(z, -410+np.maximum(0,d-610)*2.05)
 z=np.minimum(z, 100+.17*d+.17*ridge)
 z=np.where(d>2700, z*(.61+.39*np.clip((4800-d)/2100,0,1)),z)
 # Lower right spur falls away towards the central saddle.
 ledge=228-.63*np.abs(A-657)-.84*np.abs(B-523)+.18*ridge+noise(x,y,77,53)*28
 z=np.maximum(z,ledge)
 grid('Snow range  /  42 km',x,y,z,'rock',True)
 # Non-uniform sampling reserves the highest resolution for the observer and the brink.
 k=83 if white else 177
 a=axis([(-560,62),(-46,k//2),(-22,k),(16,k//2),(63,62),(560,0)])
 b=axis([(-470,70),(-51,k//2),(-15,k),(26,k//3),(74,45),(435,0)])
 x=a[None,:];y=b[:,None]
 o=noise(x,y,15,2)*3.8+noise(x,y,4,23)*1.28+noise(x,y,.95,7)*.37
 r=np.maximum.reduce([y-10.8+x*.042+o*.47,x-6+o,-x-28+o*.59,-y-51+o*1.3])
 h=.09*noise(x,y,3,13)+.034*noise(x,y,.67,9)+.015*noise(x,y,.19,29)+.20*noise(x,y,8,18)
 # Compacted track beds and individual heel marks.
 for cx,cy,angle in [(-18.23,-2.75,-.78),(-10.8,-2.38,-.58)]:
  a=(x-cx)*cos(angle)+(y-cy)*sin(angle);b=-(x-cx)*sin(angle)+(y-cy)*cos(angle)
  a+=np.minimum(0,b+2.)**2*.018
  dist=np.abs(np.abs(a)-.98)
  h+=np.clip((1.2-b)*3,0,1)*(-.06*np.exp(-(dist/.326)**4)+.027*np.exp(-((dist-.433)/.093)**2))*(.98+.24*np.cos(26*b))
 for i in range(23):
  fx=1.25-.314*i+.116*(-1)**i;fy=4.93-.435*i
  h-=.081*np.exp(-((x-fx)/.135)**2-((y-fy)/.161)**2)
 h=h-.42*np.maximum(0,r+1.2)**1.14-np.maximum(0,r-1.75)*.74+np.clip((r-1)/12,0,1)*(o*1.9+noise(x,y,45,16)*16+noise(x,y,114,88)*42+noise(x,y,7.5,76)*3)
 h+=np.clip((r-3)/60,0,1)*np.maximum(0,-x-.37*y)*.79
 grid('Traverse / wind cornice',P.x+R.x*x+U.x*y,P.y+R.y*x+U.y*y,h+P.z,'rock',True)
 for j in range(135):
  x=rng.uniform(-27,6);y=rng.choice([rng.uniform(7,10),rng.uniform(-16,-5)])
  if x>-6 and y>0 and x<1:continue
  rad=rng.uniform(.08,.83);dot(site(x,y,-rad*.38),rad,'stone' if j%7==0 else 'snow',(1.53,1,.66),Quaternion(Z,rng.uniform(-2,2)))
def clouds(white):
 group('07   /   Aurora · cloud sea')
 k=140 if white else 258
 a=axis([(-28000,k//4),(-6800,k//2),(-2260,k*2),(2260,k//2),(6800,k//4),(28000,0)])
 x=a[None,:];y=a[:,None]
 d=np.hypot(x,y)
 z=-200+np.clip((d-450)/1510,0,1)*210+noise(x,y,462,91)*88
 for j,(w,h) in enumerate([(285,81),(166,53),(83,31),(44,17),(26,9),(12,4)]):
  z+=h*(np.sqrt(np.maximum(.03,.77+noise(x,y,w,j+60)))-.83)
 z-=np.exp(-((x+253)**2+(y+116)**2)/78000)*96
 z-=63*np.exp(-((x-123)**2+(y-45)**2)/220000)
 z+=46*noise(x,y,628,120)
 z+=np.clip((d-2480)/3000,0,1)*225
 grid('Stratocumulus · opaque multiple scatter core',x,y,z,'cloud',True)
 if not white:
  # Actual heterogeneous, closed volumes across the valley with a high veil and a lower rolling bed.
  a=np.linspace(-705,705,102,dtype='f');x=a[None,:];y=a[:,None]
  top=-80+noise(x,y,300,43)*65+noise(x,y,105,6)*34-np.maximum(np.hypot(x,y)-412,0)*.33
  top-=np.exp(-((x+248)**2+(y+120)**2)/78000)*119
  top+=np.exp(-((x-30)**2+(y-35)**2)/12800)*88
  o=grid('Valley mist · moving density',x,y,np.maximum(-302,top),'fog',False,-315)
  o.visible_shadow=False;o.visible_glossy=False;o.visible_diffuse=False;o.visible_volume_scatter=False
  for i,(x,y,z,w,d,h) in enumerate([(78,27,112,324,284,133),(-594,134,64,343,198,105),(317,-290,83,392,255,110),(-878,-229,110,257,163,128),(356,600,146,604,352,158),(-123,-648,86,278,426,94),(-28,-10,-68,365,429,248),(365,772,151,927,457,362),(-611,320,7,587,420,260),(-428,-423,-58,366,313,211),(820,21,100,472,362,194),(-819,-77,74,376,240,139),(82,-112,108,211,140,78),(-33,54,121,227,136,79),(-391,372,35,516,356,293),(414,69,-26,599,294,283),(427,-489,-57,382,285,218),(-18,-892,88,445,266,144),(-725,232,62,307,446,179),(-169,5,92,148,95,83),(-442,215,-8,246,211,169),(41,-127,-92,256,328,185),(-144,26,-103,349,326,188)]):
   bm=bmesh.new();bmesh.ops.create_icosphere(bm,subdivisions=3,radius=1.)
   m=bpy.data.meshes.new('Orographic');bm.to_mesh(m);bm.free();m.materials.append(M['veil'])
   o=obj('Scud.%02d'%i,m,(x,y,z));o.scale=(w*.5,d*.5,h*.5);o.visible_shadow=False;o.visible_glossy=False;o.visible_diffuse=False;o.visible_volume_scatter=False
