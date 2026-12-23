"""Metre-scale kit of parts. One vertex per placement, shared GN references per profile."""
import bpy,bmesh,math,random
from math import sin,cos,pi,radians,atan2,sqrt
from mathutils import Vector as V, Matrix, Quaternion, Euler
import numpy as np
S=bpy.context.scene
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
I=Quaternion()
M={}; batches={};catalog={};links={};parents={}
sector='00'
parent=None
rng=random.Random(276)
P=V((-1240,-655,311))
U=V((-P.x,-P.y,0)).normalized()
R=V((U.y,-U.x,0))
def site(x=0,y=0,z=0):return P+x*R+y*U+z*Z
siteq=Quaternion(Z,atan2(R.y,R.x))
def group(name,par=None):
 global sector,parent
 sector=name;parent=par
 if name not in links:
  links[name]=bpy.data.collections.new(name);S.collection.children.link(links[name])
def obj(name,data=None,loc=(0,0,0),par=True):
 o=bpy.data.objects.new(name,data);links[sector].objects.link(o);o.location=loc
 if par and parent:o.parent=parent
 return o
def empty(name,loc=(0,0,0),q=I):
 o=obj(name,None,loc);o.rotation_euler=q.to_euler();o.empty_display_size=.4;parents[name]=o;return o
def mesh(name,points,faces,mat,smooth=False):
 m=bpy.data.meshes.new(name);m.from_pydata(points,[],faces);m.update()
 if mat:m.materials.append(M[mat])
 if smooth:m.polygons.foreach_set('use_smooth',np.ones(len(m.polygons),np.bool_))
 return obj(name,m)
def edge(o,b=.12):
 md=o.modifiers.new('Machined edge','BEVEL');md.width=b;md.segments=2;md.limit_method='ANGLE'
 return o
def keysize(d):
 return 2**(round(math.log2(max(d,.0001))*1.0))
def part(typ,pt,dim,m,q=I,b=.12):
 d=tuple(dim)
 # A shared physical section keeps the edge radius independent of member length.
 if typ=='box' and b>0:
  ref=tuple(keysize(max(.18,x)) for x in d)
  k=(typ,m,ref,round(min(min(ref)*.20,b),4))
 else:k=(typ,m,(1,1,1),0.)
 tag=(sector,parent,k)
 if tag not in batches:batches[tag]=[[],[],[]]
 p,a,c=batches[tag]
 p.append(tuple(pt));a.append(tuple(q.to_euler()));c.append(tuple(t/u for t,u in zip(d,k[2])))
def box(p,d,m='skin',q=I,b=.12):part('box',p,d,m,q,b)
def dot(p,r,m,ratio=(1,1,1),q=I):part('orb',p,tuple(r*x for x in ratio),m,q,0)
def tube(a,b,r,m='dark',n=10):
 a=V(a);v=V(b)-a
 if v.length>.0001:part('rod'+str(n),a+v*.5,(2*r,2*r,v.length),m,Z.rotation_difference(v),0)
def bar(a,b,w,h=None,m='steel',be=.12,axis=None):
 a=V(a);v=V(b)-a
 if v.length<.0001:return
 if axis is None:q=v.to_track_quat('X','Z') if abs(v.normalized().z)<.9999 else X.rotation_difference(v)
 else:
  f=v.normalized();up=f.cross(axis).normalized();q=Matrix((f,up.cross(f),up)).transposed().to_quaternion()
 box(a+v*.5,(v.length+.01,w,h or w),m,q,be)
def curve(name,pts,r,mat,reso=1):
 d=bpy.data.curves.new(name,'CURVE');d.dimensions='3D';d.resolution_u=1;d.bevel_depth=r;d.bevel_resolution=reso;d.use_fill_caps=True
 s=d.splines.new('POLY');s.points.add(len(pts)-1)
 s.points.foreach_set('co',[c for v in pts for c in (*v,1.)]);d.materials.append(M[mat])
 return obj(name,d)
def loopmesh(name,rings,mat,closed=True,bev=0,smooth=False):
 v=[tuple(p) for ring in rings for p in ring];n=len(rings[0])
 f=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(rings)-1) for i in range(n)]
 if closed:f+=[tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))]
 o=mesh(name,v,f,mat,smooth)
 if bev:edge(o,bev)
 return o
def rect(x,y,c):
 return [(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),(x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)]
def drum(name,levels,m,b=.12):
 return loopmesh(name,[[(x,y,z) for x,y in rect(w,w,c)] for z,w,c in levels],m,True,b)
def prototype(k):
 if k in catalog:return catalog[k]
 typ,m,ref,b=k;bm=bmesh.new()
 if typ=='box':
  bmesh.ops.create_cube(bm,size=1)
  if b:
   bmesh.ops.scale(bm,vec=ref,verts=bm.verts[:])
   bmesh.ops.bevel(bm,geom=bm.edges[:],offset=b,segments=2 if b>=.08 else 1,affect='EDGES',profile=.5)
 elif typ=='orb':bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1.)
 else:
  bmesh.ops.create_cone(bm,cap_ends=True,cap_tris=False,segments=int(typ[3:]),radius1=.5,radius2=.5,depth=1)
 if typ=='orb':
  for f in bm.faces:f.smooth=True
 bm.normal_update();data=bpy.data.meshes.new(typ+' / '+m);bm.to_mesh(data);bm.free();data.materials.append(M[m])
 o=bpy.data.objects.new('Profile / '+str(k),data)
 # Unlinked source is retained by the modifier object socket.
 catalog[k]=o
 return o
def assembler():
 t=bpy.data.node_groups.new('ALPINE   /   Modular steel assembly','GeometryNodeTree')
 for name,io,st in [('Geometry','INPUT','Geometry'),('Section','INPUT','Object'),('Geometry','OUTPUT','Geometry')]:
  a=t.interface.new_socket(name=name,in_out=io,socket_type='NodeSocket'+st)
  if name=='Section':ident=a.identifier
 def node(id,x,y):
  n=t.nodes.new(id);n.location=x,y;return n
 gi=node('NodeGroupInput',-620,120);go=node('NodeGroupOutput',320,120);ins=node('GeometryNodeInstanceOnPoints',60,120)
 oi=node('GeometryNodeObjectInfo',-360,0);oi.inputs['As Instance'].default_value=True
 c=t.links.new;c(gi.outputs['Geometry'],ins.inputs['Points']);c(gi.outputs['Section'],oi.inputs['Object']);c(oi.outputs['Geometry'],ins.inputs['Instance'])
 for i,att in enumerate(('Rotation','Scale')):
  n=node('GeometryNodeInputNamedAttribute',-590,-250-i*180);n.data_type='FLOAT_VECTOR';n.inputs['Name'].default_value='module_'+att
  a=n.outputs['Attribute']
  if i==0:
   r=node('FunctionNodeEulerToRotation',-215,-236);c(a,r.inputs[0]);a=r.outputs[0]
  c(a,ins.inputs[att])
 c(ins.outputs[0],go.inputs['Geometry'])
 return t,ident
def build_parts():
 tree,ident=assembler();count=0
 for (sec,pa,k),(p,rot,scale) in batches.items():
  group(sec,pa);count+=len(p);name=f'{k[1]} · {k[0]} × {len(p)}'
  data=bpy.data.meshes.new(name);data.from_pydata(p,[],[])
  for values,att in ((rot,'Rotation'),(scale,'Scale')):
   a=data.attributes.new('module_'+att,'FLOAT_VECTOR','POINT');a.data.foreach_set('vector',np.asarray(values,dtype='f').ravel())
  data.update();o=obj(name,data);mod=o.modifiers.new('Field assembly','NODES');mod.node_group=tree;getattr(mod.properties.inputs,ident).value=prototype(k)
 print('KIT',count,'parts,',len(batches),'batches,',len(catalog),'profiles',flush=True);batches.clear()
def rail(a,b,h=1.18,step=3,m='steel',net=False):
 a=V(a);b=V(b);n=max(1,math.ceil((b-a).length/step))
 for i in range(n+1):
  p=a.lerp(b,i/n);bar(p,p+Z*h,.088,.085,m,.014);box(p+Z*.06,(.22,.19,.12),'dark',I,.02)
 for e in ([.12,.35,.58,.85,1] if net else [.17,.52,1]):
  tube(a+Z*h*e,b+Z*h*e,.055 if e==1 else .029,m,8)
 if net:
  n=round((a-b).length/.21)
  for i in range(n):
   p=a.lerp(b,i/n);tube(p+Z*.12,p+Z*h,.012,m,6)
def beacon(p,r=.7,post=1.2):
 p=V(p);tube(p,p+Z*post,.44*r,'dark',12);tube(p+Z*(post-.27*r),p+Z*post,.94*r,'rust',12)
 dot(p+Z*(post+.42*r),r,'red',(1,1,1.3))
def worklight(p,r=.26):dot(p,r,'amber',(1,1,.76))
