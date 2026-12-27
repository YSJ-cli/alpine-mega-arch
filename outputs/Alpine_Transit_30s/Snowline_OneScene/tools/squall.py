"""Directional camera-space spindrift at five physical depths, ray occluded by foreground solids."""
import bpy,math,random,json
from pathlib import Path
from mathutils import Vector
D=bpy.data

def scatter(shot,meta):
 s=bpy.context.scene;cam=s.camera
 s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=1024,576,100
 bpy.context.view_layer.update()
 seed=220301+sum((j+51)*ord(t) for j,t in enumerate(shot))
 rng=random.Random(seed);view=cam.data.view_frame(scene=s)
 z=abs(view[0].z);left=min(q.x for q in view)/z;right=max(q.x for q in view)/z;top=max(q.y for q in view)/z
 scale=(right-left)/1024
 f=meta.get('F',1);angle=9.0
 p=Path('D:/Snowline-Wind-8101583/review')/(shot+'.json')
 if shot.startswith('S') and p.is_file():
  fr=json.loads(p.read_text('utf-8-sig')).get('frames',[])
  if len(fr)>=f:angle=float(fr[f-1].get('angle',angle))
 assert 0<angle<28
 v=[];faces=[];ids=[];mats=[]
 for j in range(9):
  m=D.materials.new('Wind / frost scatter '+str(j));m.use_nodes=True;g=m.node_tree;g.nodes.clear()
  out=g.nodes.new('ShaderNodeOutputMaterial');multi=g.nodes.new('ShaderNodeMixShader');multi.inputs[0].default_value=(.032,.055,.079,.11,.165,.23,.32,.45,.61)[j]
  tr=g.nodes.new('ShaderNodeBsdfTransparent');emit=g.nodes.new('ShaderNodeEmission');emit.inputs[0].default_value=(.64,.8,1.,1.);emit.inputs[1].default_value=1.6
  for a,b in [(tr.outputs[0],multi.inputs[1]),(emit.outputs[0],multi.inputs[2]),(multi.outputs[0],out.inputs[0])]:g.links.new(a,b)
  mats.append(m)
 groups=[]
 for layer,(n,depth,length,width,base) in enumerate([(2350,34,3.3,.76,6),(1510,15,7.8,1.05,5),(645,6,15.7,1.36,4),(178,2.6,30,2.55,3),(53,1.2,54,5,1)]):
  count=0
  for _ in range(n):
   x=rng.uniform(-48,1072);y=rng.uniform(-22,598)
   if layer>=3 and (x/1024-.5)**2+(y/576-.5)**2<.045 and rng.random()<.86:continue
   d=max(cam.data.clip_start*1.1,depth*rng.uniform(.72,1.42));a=math.radians(rng.gauss(angle,1.6+layer*.27))
   u,w=math.cos(a),math.sin(a);size=length*rng.uniform(.5,1.58);thick=width*rng.uniform(.57,1.38)
   k=len(v);strength=max(1,min(8,base+rng.choice([-2,-1,-1,0,0,1,2])))
   for offset,weight in [(-.53,.10),(-.2,.40),(.28,.50),(.5,.10)]:
    for q in [-1.,1.]:
     xx=x+offset*size*u-weight*thick*q*w;yy=y+offset*size*w+weight*thick*q*u
     v.append((d*(left+scale*xx),d*(top-scale*yy),-d))
   for j,mu in enumerate([-2,0,-1]):
    base_id=k+j*2;faces.append((base_id,base_id+1,base_id+3,base_id+2));ids.append(max(0,strength+mu))
   count+=1
  groups.append(count)
 mesh=D.meshes.new('Wind / shutter tracks');mesh.from_pydata(v,[],faces);mesh.update()
 for m in mats:mesh.materials.append(m)
 mesh.polygons.foreach_set('material_index',ids)
 obj=D.objects.new('Wind / snow exposure '+shot,mesh);s.collection.objects.link(obj);obj.parent=cam
 obj.visible_shadow=False;obj.visible_diffuse=False;obj.visible_glossy=False;obj.visible_transmission=False;obj.visible_volume_scatter=False
 return dict(seed=seed,angle_down_right_deg=angle,depth_groups=groups,method='camera-relative shutter meshes, actual depth occlusion, transparent scattering')

