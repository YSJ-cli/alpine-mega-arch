import bpy, math, json
from pathlib import Path
D=Path(__file__).resolve().parent
LOW=(.96412418,.2583363,.06104854)
ARC=(.98383045,.11429719,.13789059)
AOV='T09_RearDoor'
CTRL='暮光 · 太阳直射倍率'
def cut(x,p,v,start=1180):
 old=getattr(x,p);old=old[:] if hasattr(old,'__len__') else old
 for f,val in ((start-1,old),(start,v),(1578,v),(1579,old)):
  setattr(x,p,val);x.keyframe_insert(data_path=p,frame=f,group='06 · 暮光')
 for l in x.id_data.animation_data.action.layers:
  for st in l.strips:
   for bag in st.channelbags:
    for fc in bag.fcurves:
     if fc.data_path==x.path_from_id(p):
      for pt in fc.keyframe_points:pt.interpolation='CONSTANT'
def change(sock,val,start=1180):cut(sock,'default_value',val,start)
def node(t,typ,title,x,y):
 if t.type=='COMPOSITING' and typ in ('ShaderNodeRGBToBW','ShaderNodeMath'):
  typ=next(a.bl_idname for a in t.nodes if a.type==('MATH' if typ=='ShaderNodeMath' else 'RGBTOBW'))
 n=t.nodes.new(typ);n.name=n.label=title;n.location=(x,y);return n
def op(t,name,kind,a,b,x,y,vec=False):
 n=node(t,'ShaderNodeVectorMath' if vec else 'ShaderNodeMath',name,x,y);n.operation=kind
 for i,z in enumerate((a,b)):
  if hasattr(z,'node'):t.links.new(z,n.inputs[i])
  else:n.inputs[i].default_value=z
 return n.outputs['Value'] if vec else n.outputs[0]
def sky(s):
 t=s.world.node_tree;n=t.nodes;link=t.links.new
 sun=n['Sky Texture'];cut(sun,'sun_elevation',math.radians(3.5));cut(sun,'sun_rotation',math.radians(-75))
 for i in (2,3,9,10,12):
  q=n['Vector Math.%03d'%i];assert q.operation=='DOT_PRODUCT';change(q.inputs[1],LOW)
 change(n['Background'].inputs[1],.09625);change(n['Background.001'].inputs[1],.2652)
 for i in (5,6,12,20,21):
  q=n['Mix (Legacy).%03d'%i].inputs[2];assert not q.is_linked;change(q,tuple(.36*x for x in q.default_value[:3])+(1.,))
 dst=n['Background.001'].inputs[0];orig=dst.links[0].from_socket;tex=n['Texture Coordinate'].outputs['Generated']
 x,y=n['Background.001'].location;y-=1800
 dot=op(t,'迎塔 · 光心右移 12%','DOT_PRODUCT',tex,ARC,x-1700,y,True)
 dot=op(t,'前半球','MAXIMUM',dot,0.,x-1480,y)
 tg=op(t,'低日 · 水平切线','DOT_PRODUCT',tex,(.11539954,-.99331915,0.),x-1700,y-230,True)
 sq=op(t,'偏距平方','MULTIPLY',tg,tg,x-1480,y-230);adj=op(t,'云隙弧度','MULTIPLY',sq,.4475,x-1260,y-230)
 stretch=op(t,'云隙展宽','ADD',dot,adj,x-1040,y);stretch.node.use_clamp=True
 crack=op(t,'低日 · 云隙','POWER',stretch,911.148254,x-820,y);haze=op(t,'低日 · 冰雾','POWER',dot,109.372932,x-820,y-230)
 glow=orig
 for i,(name,mask,rgb) in enumerate([('透云余晖',crack,(5.2,2.74,1.29)),('冰雾散射',haze,(1.14,.68,.36))]):
  q=node(t,'ShaderNodeMixRGB',name,x-610+210*i,y);q.blend_type='ADD';link(mask,q.inputs[0]);link(glow,q.inputs[1]);q.inputs[2].default_value=(*rgb,1);glow=q.outputs[0]
 q=node(t,'ShaderNodeMixRGB','11 · 迎塔逆光',x-180,y);q.inputs[0].default_value=0.;change(q.inputs[0],1.,1393);link(orig,q.inputs[1]);link(glow,q.inputs[2]);link(q.outputs[0],dst)
def rear(s):
 v=bpy.context.view_layer;a=v.aovs.add();a.type='VALUE';a.name=AOV;obs=s.objects
 cache={};applied={};skip=set();count=0
 for o in obs:
  if not(o.name.startswith('SL ') and o.type=='MESH'):continue
  token=o.name.split(' / ')[-1];weight=next((v for frag,v in [('.Habitat.Rear',1.),('.Tank.Shell',.7),('.Ladder.Rear',.58),('.Tail.Crossmember',.8),('.Kit.Tail',.58),('.Recovery.Bed',.72),('.Bed',.72),('.Cargo',.72),('.Drums',.55)] if frag in token),0.)
  if not weight:continue
  for slot in o.material_slots:
   m=slot.material
   if not m or not m.node_tree:continue
   if any(x in m.name.lower() for x in ['red led','light','led ','tail lamp','lamp','amber','glow','emit','beacon','lumino','reflector','marker','lens']) or any(n.type=='EMISSION' or (n.type=='BSDF_PRINCIPLED'and (n.inputs['Emission Strength'].is_linked or n.inputs['Emission Strength'].default_value>0)) for n in m.node_tree.nodes):skip.add(m.name);continue
   if (m,weight) not in cache:
    new=m.copy();new.name='迎塔背光 / '+m.name;cache[(m,weight)]=new
    z=new.node_tree.nodes.new('ShaderNodeOutputAOV');z.aov_name=AOV;z.name=AOV;z.label='迎塔 · 新车背部';z.inputs['Value'].default_value=weight;z.location=(450,-850)
   slot.link='OBJECT';slot.material=cache[(m,weight)];count+=1;applied[token]=weight
 v.update_render_passes();v.update();t=s.compositing_node_group;r=next(n for n in t.nodes if n.type=='R_LAYERS');link=t.links.new
 print('MASK',count,len(cache),list(r.outputs.keys()),flush=True)
 img=r.outputs['Image'];old=[k.to_socket for k in img.links];value=r.outputs[AOV];x,y=r.location;y-=570
 luma=node(t,'ShaderNodeRGBToBW','车背 · 亮度',x+200,y);link(img,luma.inputs[0]);shade=op(t,'车背 · 暗部','MULTIPLY',luma.outputs[0],-4.,x+420,y);shade=op(t,'迎塔 · 暗部限幅','ADD',shade,1.,x+620,y);shade.node.use_clamp=True
 low=op(t,'迎塔 · 暗部曝光 EV','MULTIPLY',shade,-.2,x+820,y);door=op(t,'车背 · 后门曝光 EV','ADD',low,-.48,x+1020,y)
 mask=op(t,'车背 · 加权遮罩','MULTIPLY',door,value,x+1220,y);ev=op(t,'11 · 逆光 EV','ADD',mask,.40053793788,x+1420,y)
 gate=op(t,'11 · 迎塔开关','MULTIPLY',ev,0.,x+1620,y);change(gate.node.inputs[1],1.,1393)
 q=node(t,'CompositorNodeExposure','迎塔 · 分区曝光',x+1820,y);link(img,q.inputs[0]);link(gate,q.inputs[1]);
 for sock in old:link(q.outputs[0],sock)
 return dict(slots=count,mats=len(cache),excluded=sorted(skip))
def apply(s):
 s.frame_set(1498);v=bpy.context.view_layer;v.update();sun=next(o for o in s.objects if o.type=='LIGHT' and o.data.type=='SUN' and not o.hide_render)
 assert sun.parent is None and abs(sun.data.energy-4.8)<.0001 and not sun.data.animation_data
 s[CTRL]=1.30;s.id_properties_ui(CTRL).update(min=0.,max=6.,soft_max=2.5,description='仅09–11镜，1.0 = 0.72，1.3 = 0.936。日光固定4.8。')
 dr=sun.data.driver_add('energy').driver;var=dr.variables.new();var.name='gain';var.type='SINGLE_PROP';tar=var.targets[0];tar.id_type='SCENE';tar.id=s;tar.data_path='["'+CTRL+'"]';dr.expression='0.72*gain if 1180 <= frame < 1579 else 4.8'
 cut(sun,'rotation_euler',(math.radians(86.5),0.,math.radians(105.)))
 cut(sun.data,'color',(1.,.715,.512));sky(s)
 groups=[o for o in s.objects if o.type=='LIGHT' and o!=sun and not o.name.startswith('Refuge lamp')]
 # Preserve animation slots and original non-dusk keys. Gate only the object's bound visibility track.
 for o in groups:
  ad=o.animation_data
  if ad and any(d.data_path=='hide_render' for d in ad.drivers):
   d=next(d.driver for d in ad.drivers if d.data_path=='hide_render');d.expression='1 if 1180 <= frame < 1579 else ('+d.expression+')';continue
  fc=None
  if ad and ad.action:
   slot=ad.action_slot.identifier if ad.action_slot else None
   ad.action=ad.action.copy()
   if slot:ad.action_slot=next(sl for sl in ad.action.slots if sl.identifier==slot)
   fc=next((c for l in ad.action.layers for st in l.strips for bag in st.channelbags if bag.slot==ad.action_slot for c in bag.fcurves if c.data_path=='hide_render'),None)
  if fc:
   before,after=[fc.evaluate(f)>0.5 for f in (1179,1579)]
   for pt in fc.keyframe_points:
    if 1180<=pt.co.x<=1578:pt.co.y=1.
   for f,val in [(1179,before),(1180,True),(1578,True),(1579,after)]:
    o.hide_render=val;o.keyframe_insert(data_path='hide_render',frame=f)
   fc.update()
  elif not o.hide_render:cut(o,'hide_render',True)
 m=rear(s);print('REAR',m,flush=True)
 s['灯光说明']='06 复建 · 09–11 镜 3.5° 暮光。太阳直射 = 0.72 × 场景倍率。11 镜沿用核验光心，遮罩排除发光标识。其他镜保留原灯光。'
 return dict(reconstruction=True,control=CTRL,sun=sun.name,lighting_groups=len(groups),rear=m)
