import bpy as b, sys,math,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from model import *
b.ops.wm.read_factory_settings(use_empty=True)
d=b.data;s=b.context.scene
s.render.engine='CYCLES';s.render.fps=30;s.frame_start=1;s.frame_end=2082
s.render.resolution_x=1600;s.render.resolution_y=900
s.cycles.transparent_max_bounces=128;s.cycles.volume_biased=True;s.cycles.volume_step_rate=.75;s.cycles.volume_max_steps=384
def packed(filename,name):
 a=d.images.load(str(P/filename));a.name=name
 a.colorspace_settings.name='Non-Color';a.alpha_mode='CHANNEL_PACKED'
 a.use_half_precision=False
 a.pack()
 assert a.packed_file
 return a
atlas=packed('eddies.png','SL07 · 卷吸场 | 128³')
routes=packed('routes.exr','SL07 · 路径与弧长 | 512')
def node(tp,label=''):
 n=g.nodes.new(tp)
 if label:n.name=label;n.label=label
 return n
def put(p,i):
 if isinstance(p,b.types.NodeSocket):g.links.new(p,i)
 else:i.default_value=p
def M(op,*args):
 n=node('ShaderNodeMath');n.operation=op
 for j,x in enumerate(args):put(x,n.inputs[j])
 return n.outputs[0]
def add(a,*rest):
 for v in rest:a=M('ADD',a,v)
 return a
def sub(a,v):return M('SUBTRACT',a,v)
def mul(a,*rest):
 for v in rest:a=M('MULTIPLY',a,v)
 return a
def div(a,v):return M('DIVIDE',a,v)
def vec(x,y,z):
 n=node('ShaderNodeCombineXYZ')
 for i,a in enumerate((x,y,z)):put(a,n.inputs[i])
 return n.outputs[0]
def split(a):
 n=node('ShaderNodeSeparateXYZ');put(a,n.inputs[0]);return n.outputs[:3]
def vm(op,a,v=None):
 n=node('ShaderNodeVectorMath');n.operation=op;put(a,n.inputs[0])
 if v is not None:put(v,n.inputs[3 if op=='SCALE' else 1])
 return n.outputs[1 if op=='LENGTH' else 0]
def ramp(a,lo,hi,label=''):
 n=node('ShaderNodeMapRange',label);n.interpolation_type='SMOOTHSTEP';n.clamp=True
 for i,v in enumerate((a,lo,hi,0.,1.)):put(v,n.inputs[i])
 return n.outputs[0]
def tex(im,uv,label):
 n=node('ShaderNodeTexImage',label);n.image=im;n.interpolation='Linear';n.extension='EXTEND'
 put(uv,n.inputs[0]);return n.outputs[0]
def control(name,label,value):
 n=node('ShaderNodeValue',name);n.label=label;n.width=210;n.use_custom_color=True;n.color=(.055,.29,.48);n.outputs[0].default_value=value
 return n.outputs[0]
def tree(name,inputs,outputs):
 global g
 g=d.node_groups.new('SL07 · '+name,'ShaderNodeTree')
 for kind,entries in [('INPUT',inputs),('OUTPUT',outputs)]:
  for name,ty in entries:g.interface.new_socket(name=name,in_out=kind,socket_type='NodeSocket'+ty)
 return g,node('NodeGroupInput')if inputs else None,node('NodeGroupOutput')
def group(which,label,*args):
 n=node('ShaderNodeGroup',label);n.node_tree=which;n.width=211
 for i,v in enumerate(args):put(v,n.inputs[i])
 return n
def layout(end):
 levels={};ls={}
 def visit(n,depth):
  if levels.get(n,-1)>=depth:return
  levels[n]=depth
  for p in n.inputs:
   for l in p.links:visit(l.from_node,depth+1)
 visit(end,0)
 for n in g.nodes:
  k=levels.get(n,0)
  if n.type in ('GROUP_INPUT','VALUE'):k=max(levels.values())+1
  n.location=(-k*266,-ls.get(k,0));ls[k]=ls.get(k,0)+{'TEX_IMAGE':360,'MAP_RANGE':360,'GROUP':380,'ATTRIBUTE':300,'VALUE':130}.get(n.type,242)
  n.select=False
# Hardware trilinear lookup of a periodic 128-cubed field packed with gutter texels.
noise,ins,end=tree('三维卷吸纹理',[('取样位置','Vector')],[('涡场','Vector')])
x,y,z=split(vm('FRACTION',ins.outputs[0]))
z=sub(mul(z,128),.5)
f=M('FRACT',z);iz=add(M('FLOOR',z),128.)
def slice_at(j):
 j=M('MODULO',j,128.)
 row=M('FLOOR',mul(j,1/16))
 col=M('MODULO',j,16)
 u=mul(add(mul(col,130.),mul(x,128.),1.),1/2080)
 v=mul(add(mul(row,130.),mul(y,128.),1.),1/1040)
 return tex(atlas,vec(u,v,0.),'体素切片')
q=slice_at(iz);q1=slice_at(add(iz,1))
mix=vm('ADD',q,vm('SCALE',vm('SUBTRACT',q1,q),f))
put(vm('SUBTRACT',vm('SCALE',mix,2.),(1.,1.,1.)),end.inputs[0]);layout(end)
# Frame is a simple expression, no Python script is embedded or required.
timer,_,end=tree('横风积分与总控',[],[('秒','Float'),('累计时间','Float'),('总密度','Float'),('卷吸','Float')])
fr=control('Time','时间线 · 帧',752)
dr=fr.driver_add('default_value').driver;dr.type='SCRIPTED';dr.expression='frame'
power=control('Density','密度 / 0.50',fog);boost=control('Speed','输运 / V3 倍率',6.)
swirl=control('Eddy','卷吸 / 边缘翻卷',1.)
wind=control('WindMS','环境风速 / m·s⁻¹',31.);gust_gain=control('Gust','阵风强度',1.)
t=mul(sub(fr,1),1/30);periods=M('FLOOR',mul(t,1/6));phase=sub(t,mul(periods,6))
area=mul(periods,.116*16/3)
for c in gust:
 area=add(area,mul(ramp(phase,c-.116,c+.116,'阵风 %.2fs'%c),.116*4/3))
timeint=mul(add(mul(t,wind),mul(area,sub(46.,wind),gust_gain)),1/31,boost)
for j,a in enumerate((t,timeint,power,swirl)):put(a,end.inputs[j])
layout(end)
# Protect the camp and deck camera ranges with continuous falloffs.
guard,_,end=tree('近景保护',[],[('V7 权重','Float')])
pos=node('ShaderNodeVectorTransform','机位世界坐标')
pos.vector_type='POINT';pos.convert_from='CAMERA';pos.convert_to='WORLD';pos.inputs[0].default_value=(0.,0.,0.)
eye=pos.outputs[0]
cx,_,_=split(eye)
lane=vec(M('MINIMUM',M('MAXIMUM',cx,-850.),-120.),-12.,104.)
camp=vm('LENGTH',vm('SUBTRACT',eye,(-1240.,-653.,407.)))
road=vm('LENGTH',vm('SUBTRACT',eye,lane))
fade=M('MINIMUM',ramp(camp,50.,105.,'营地与雪地'),ramp(road,18.,50.,'桥面车队'))
put(fade,end.inputs[0]);layout(end)
mat=d.materials.new('SL07 · 雪雾 | 三维消光');mat.use_nodes=True
mat.cycles.volume_step_rate=1.
g=mat.node_tree;g.nodes.clear()
def prop(k):
 n=node('ShaderNodeAttribute',k);n.attribute_type='OBJECT';n.attribute_name=k;return n.outputs[2]
time,adv,power,tw=group(timer,'横风积分与总控').outputs[:]
weight=group(guard,'近景保护').outputs[0]
p=node('ShaderNodeTexCoord','风口局部坐标').outputs['Object']
px,py,pz=split(p)
u=div(px,prop('sl_length'));unit=prop('sl_unit')
ss,cy,cz=split(tex(routes,vec(mul(add(mul(u,511),.5),1/512),prop('sl_row'),0.),'沿壁路径'))
y=sub(py,cy);z=sub(pz,cz)
spread=ramp(px,0.,mul(100,unit),'混合层增厚')
def shape(key):
 return add(1.,mul(weight,sub(prop('sl_'+key),1.)))
grain_scale=shape('texture')
ry=mul(prop('sl_ry'),shape('width'),add(6.4,mul(spread,11.2)))
rz=mul(prop('sl_rz'),shape('height'),add(4.5,mul(spread,8.7)))
plane=vec(div(y,ry),div(z,rz),0.)
q=vec(add(mul(sub(ss,mul(adv,prop('sl_rate'))),prop('sl_stretch'),1/508),prop('sl_x'),mul(weight,prop('sl_phase'))),
      add(div(y,mul(149.,unit,grain_scale)),mul(time,.019),prop('sl_y')),add(div(z,mul(118.,unit,grain_scale)),mul(time,-.023),prop('sl_z')))
a=group(noise,'大涡 · 横风平移',q).outputs[0];ar,ag,ab=split(a)
q2=vm('ADD',vm('ADD',vm('MULTIPLY',q,(2.0731,1.82,1.89)),vm('SCALE',vec(ag,ab,ar),.038)),vec(mul(time,.017),0.,mul(time,.008)))
m=group(noise,'中涡 · 回卷',q2).outputs[0];mr,mg,mb=split(m)
q3=vm('ADD',vm('ADD',vm('MULTIPLY',q,(5.157,4.25,4.67)),vm('SCALE',vec(mb,mr,mg),.024)),vec(0.,mul(time,-.047),mul(time,.026)))
hr,hg,hb=split(group(noise,'小涡 · 破碎边缘',q3).outputs[0])
def shift(x,y,z):return mul(tw,add(mul(x,1.02),mul(y,.53),mul(z,.14)))
offset=vec(shift(ag,mg,hg),shift(ab,mb,hb),0.)
edge=sub(1.,ramp(vm('LENGTH',plane),1.68,2.35,'柔边'))
body=ramp(add(sub(1.15,vm('LENGTH',vm('SUBTRACT',plane,offset))),mul(ar,.18),mul(mg,.16),mul(hg,.102)),0.,1.2,'雾团横截面')
grain=add(.075,mul(1.32,ramp(add(mul(ar,.84),mul(mr,.58),mul(hr,.345)),-.24,.72,'团块与间隙')))
tail=mul(ramp(sub(px,mul(weight,prop('sl_lag'))),0.,mul(11.,unit),'离壁'),sub(1.,ramp(u,.39,1.,'消散')))
head=prop('sl_head');tip=prop('sl_tail')
local=add(head,mul(sub(tip,head),ramp(u,.04,.74,'迎风与尾迹')))
amount=add(1.,mul(weight,sub(local,1.+0.)))
amount=mul(amount,sub(1.,mul(prop('sl_outer'),sub(1.,weight))))
sigma=mul(prop('sl_gain'),power,tail,body,grain,edge,amount)
vol=node('ShaderNodeVolumeCoefficients','雪雾消光与天空补光')
vol.inputs['Scatter Coefficients'].default_value=(0.,0.,0.)
put(vec(sigma,sigma,sigma),vol.inputs['Absorption Coefficients'])
put(vm('SCALE',ice,sigma),vol.inputs['Emission Coefficients'])
end=node('ShaderNodeOutputMaterial');put(vol.outputs[0],end.inputs['Volume']);layout(end)
layer=d.collections.new(root);s.collection.children.link(layer)
layer['主风轴']=read(V/'axis.json')['axis'];layer['相对桥身夹角']=75.;layer['阵风时刻 / 6s']=gust
layer['说明']='V7 六档宽窄。按对象查看宽度档、sl_width、sl_height。沿用 V6B 雾源和中心线。整组追加。近景保护在营地与车队机位保留 V5 远雾。按区域开关。材质中的 SL07 · 横风积分与总控 可调整浓度、阵风、卷吸和速度。'
cols={}
for k in part:
 c=d.collections.new('SL07 | '+k);layer.children.link(c);cols[k]=c
paths=np.load(P/'routes.npy')
for e in items:
 # Closed variable cross-section volumes. Bounds include the full support of the density field.
 name='V7 雾 %03d · %s %s'%(e['no'],e['part'],e['kind'])
 path=paths[e['idx']]
 xyz=[];faces=[]
 n=32
 for i in range(n+1):
  x=i*e['L']/n
  a=path[max(0,int((i-.65)*511/n)):min(512,int((i+.65)*511/n)+2),1:]
  r=smooth(((i+.75)*e['L']/n)/(100*e['unit']))
  pad=np.array([e['wy']*max(1.,e['width'])*(6.4+11.2*r),e['wz']*max(1.,e['height'])*(4.5+8.7*r)])*2.365+.012
  l,dn=a.min(0)-pad;h,up=a.max(0)+pad
  xyz.extend([(x,l,dn),(x,h,dn),(x,h,up),(x,l,up)])
  if i:
   k=(i-1)*4
   for j in range(4):faces.append((k+j,k+(j+1)%4,k+4+(j+1)%4,k+4+j))
 faces.extend([(3,2,1,0),tuple(range(n*4,n*4+4))])
 me=d.meshes.new(name);me.from_pydata(xyz,[],faces);me.update()
 me.materials.append(mat)
 ob=d.objects.new(name,me);cols[e['part']].objects.link(ob)
 ob.location=e['origin'];ob.rotation_euler.z=math.atan2(e['axis'][1],e['axis'][0]);ob.display_type='WIRE'
 ob.visible_diffuse=ob.visible_glossy=ob.visible_transmission=ob.visible_shadow=ob.visible_volume_scatter=False
 ob['编号']=e['no']
 ob['宽度档']=e['tier']
 ob['横截面']=e['label']
 for key,value in dict(width=e['width'],height=e['height'],texture=e['texture'],length=e['L'],unit=e['unit'],row=(e['idx']+.5)/len(items),ry=e['wy'],rz=e['wz'],rate=e['v3'],stretch=e['scale'],
                       head=e.get('head',1.),tail=e.get('tail',1.),phase=e.get('shift',0.),lag=e.get('lag',0.),outer=float(11<=e['group']<=13),
                       x=e['seed'][0],y=e['seed'][1],z=e['seed'][2],gain=factor(e)).items():ob['sl_'+key]=float(value)
s.frame_set(752);b.context.view_layer.update()
assert len(layer.all_objects)==len(items)
print('Built',len(items),len(g.nodes),'driver',dr.is_valid,'time',fr.default_value,flush=True)
DST.mkdir(exist_ok=True)
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=str(DST/kit),compress=True,relative_remap=False)

