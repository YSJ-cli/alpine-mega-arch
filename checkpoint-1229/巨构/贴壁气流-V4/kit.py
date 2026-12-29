import bpy as b,sys,math,json,numpy as np
from pathlib import Path
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P))
from paths import seeds,generate,D,C,Z,spec
cal=json.loads((P/'calibration.json').read_text('utf-8-sig'))
assert cal['gust']==[.85,2.25,3.75,5.15]
s=b.context.scene;d=b.data
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='CYCLES';s.cycles.transparent_max_bounces=128
s.render.fps=30;s.frame_start=1;s.frame_end=2082
s.render.resolution_x=1600;s.render.resolution_y=900
root=d.collections.new('SL_AIR_04 | 横风 · 沿壁飞雪');s.collection.children.link(root)
root['使用说明']='按 Collection 追加，一次只用一版。Cycles 透明反弹上限建议 128。四区独立，30 fps。无需脚本或缓存。'
root['风向']=D.tolist();root['水平夹角']=75.;root['阵风时刻 / 6s']=cal['gust']
root['风场']='合片06/wind/axis.json · SL06 世界风雪 R2 · 31→46 m/s · 贴壁速度按 V3 基准单独放大。'
cols={}
for name in ['拱肋','塔腰','塔冠','承台']:
 c=d.collections.new('SL_AIR_04 · '+name);root.children.link(c);cols[name]=c
def new(typ,title='',at=None):
 n=g.nodes.new(typ);n.name=title or n.name;n.label=title
 if at:n.location=at
 return n
def link(x,y):
 if isinstance(x,b.types.NodeSocket):g.links.new(x,y)
 else:y.default_value=x
def M(op,*args,title=''):
 n=new('ShaderNodeMath',title);n.operation=op
 for i,x in enumerate(args):link(x,n.inputs[i])
 return n.outputs[0]
def plus(a,*args):
 for v in args:a=M('ADD',a,v)
 return a
def times(a,*args):
 for v in args:a=M('MULTIPLY',a,v)
 return a
def sub(x,y):return M('SUBTRACT',x,y)
def combine(x,y,z):
 n=new('ShaderNodeCombineXYZ')
 for i,v in enumerate((x,y,z)):link(v,n.inputs[i])
 return n.outputs[0]
def vec(op,x,y,title=''):
 n=new('ShaderNodeVectorMath',title);n.operation=op
 link(x,n.inputs[0]);link(y,n.inputs[3 if op=='SCALE' else 1]);return n.outputs[0]
def xyz(v):
 n=new('ShaderNodeSeparateXYZ');link(v,n.inputs[0]);return n.outputs[:3]
def val(name,init,label):
 n=new('ShaderNodeValue');n.name=name;n.label=label;n.outputs[0].default_value=init;n.use_custom_color=True;n.color=(.08,.29,.45);n.width=190
 return n.outputs[0]
def clamp(v):
 n=new('ShaderNodeClamp');link(v,n.inputs[0]);return n.outputs[0]
def layout(end):
 nodes=list(g.nodes);levels={}
 def position(n,k):
  if levels.get(n,-1)>=k:return
  levels[n]=k
  for i in n.inputs:
   for l in i.links:position(l.from_node,k+1)
 position(end,0)
 layers={};maximum=max(levels.values())
 for n in nodes:
  level=levels.get(n,0)
  if n.type=='VALUE':level=maximum+1
  n.location=(-244*level,-layers.get(level,0)); layers[level]=layers.get(level,0)+(440 if n.type=='TEX_NOISE' else 252 if n.type=='MATH' else 300)
  n.select=False
# An optically thin emission/extinction pair. Deterministic even with many stacked veils.
mat=d.materials.new('SL_AIR_04 · 冰晶 / 雪丝和薄雾');mat.use_nodes=True
g=mat.node_tree;g.nodes.clear()
def attr(k):
 n=new('ShaderNodeAttribute',k);n.attribute_name=k;return n.outputs['Fac']
edge=attr('edge')
profile=M('POWER',clamp(sub(1,times(edge,edge))),3.7,title='柔边 / 横截面')
opacity=clamp(times(profile,attr('spray')))
tr=new('ShaderNodeBsdfTransparent','透射');link(sub(1,opacity),tr.inputs[0])
em=new('ShaderNodeEmission','冰晶散射');em.inputs[0].default_value=(.68,.855,1.,1.)
link(times(opacity,1.15),em.inputs[1])
ad=new('ShaderNodeAddShader'); link(tr.outputs[0],ad.inputs[0]); link(em.outputs[0],ad.inputs[1])
out=new('ShaderNodeOutputMaterial');link(ad.outputs[0],out.inputs[0]);layout(out)
# Continuous integrated R2 wind clock. Separate from the particle travel multiplier.
g=d.node_groups.new('SL_AIR_04 · 阵风积分与沿壁输运','GeometryNodeTree')
for k in ('INPUT','OUTPUT'):g.interface.new_socket(name='Geometry',in_out=k,socket_type='NodeSocketGeometry')
inp=new('NodeGroupInput');out=new('NodeGroupOutput')
boost=val('Speed',6.,'速度 / V3 倍率')
power=val('Density',1.,'浓度 / 总量')
twist=val('Eddy',1.,'紊流 / 横向扩散')
gain=val('Gust',1.,'阵风 / SL06')
snow=val('WindMS',31.,'环境风 / m·s⁻¹')
yaw=val('Yaw',-75.,'主风朝向 / 度（−80 至 −70）')
t=times(sub(new('GeometryNodeInputSceneTime','全片时间').outputs['Frame'],1.),1./30.)
cycles=M('FLOOR',times(t,1./6.));local=sub(t,times(cycles,6.));area=times(cycles,.116*16./3.)
for c in cal['gust']:
 x=clamp(times(sub(local,c-.116),1/.232))
 q=times(x,x,sub(3,times(2,x)),.116*4./3.);q.node.label='阵风 · %.2fs'%c
 area=plus(area,q)
clock=times(plus(times(t,snow),times(area,sub(46,snow),gain)),1./31.,boost)
clock.node.label='沿程累计时间 · 相位连续'
a=times(3.65,sub(t,6.25))
lateral=plus(times(2.05,M('SINE',a)),times(.77,M('SINE',times(t,6.4))))
lift=plus(times(2.62,M('SINE',sub(a,1.05))),times(.55,M('COSINE',times(t,5.2))))
def get(k):
 n=new('GeometryNodeInputNamedAttribute',k);n.data_type='FLOAT_VECTOR';n.inputs['Name'].default_value=k
 return xyz(n.outputs['Attribute'])
dist,speed,seed=get('air_motion')
branch,grain,stretch=get('air_seed')
fade,density,band=get('air_shade')
axial,spare,unused=get('air_axis')
travel=sub(dist,times(speed,clock));travel.node.label='雪丝在真实弧长上平移'
def noise(name,x,y,z,d):
 n=new('ShaderNodeTexNoise',name);n.noise_dimensions='3D';n.inputs['Scale'].default_value=1.; n.inputs['Detail'].default_value=d;n.inputs['Roughness'].default_value=.57
 link(combine(x,y,z),n.inputs['Vector'])
 return xyz(n.outputs['Color'])
# Long coherent intermittent impulses, smaller divergent branches, then sparse torn fibres.
A=noise('大尺度卷吸',times(travel,.0084),seed,times(t,.48),1.3)
B=noise('脱体 / 分流',times(travel,.016,stretch),branch,times(t,.83),1.7)
F=noise('雪线 · 断续',times(travel,.043),plus(branch,grain),times(t,1.23),1.25)
H=noise('风口 · 转向',times(axial,.009),times(seed,1.231),times(t,.74),1.)
def offset(idx,gust):
 return times(plus(times(sub(A[idx],.5),35.),times(sub(B[idx],.5),17.),times(sub(F[idx],.5),2.35),times(sub(H[idx],.5),34.),times(gust,gain)),plus(.076,times(.924,fade)),twist)
cross=offset(1,lateral);height=offset(2,lift)
angle=times(plus(yaw,75.),math.pi/180.)
delta=vec('ADD',vec('SCALE',C.tolist(),plus(cross,times(axial,M('SINE',angle)))),vec('SCALE',Z.tolist(),height))
delta=vec('ADD',delta,vec('SCALE',D.tolist(),times(axial,sub(M('COSINE',angle),1.))))
setpos=new('GeometryNodeSetPosition','绕壁与尾迹');link(delta,setpos.inputs['Offset']);link(inp.outputs[0],setpos.inputs['Geometry'])
envelope=clamp(plus(.44,times(sub(A[0],.5),3.24),times(sub(B[0],.5),1.52)))
gaps=clamp(plus(.58,times(sub(F[0],.5),3.5),times(sub(B[0],.5),1.25)))
ice=times(density,power,plus(.045,times(envelope,1.78)),plus(.054,times(gaps,1.54)))
write=new('GeometryNodeStoreNamedAttribute','随风浓度');write.data_type='FLOAT';write.domain='POINT';write.inputs['Name'].default_value='spray'
link(setpos.outputs[0],write.inputs['Geometry']);link(M('MINIMUM',.68,ice),write.inputs['Value']);link(write.outputs['Geometry'],out.inputs[0])
layout(out)
es=seeds();total=0
for e in es:
 v,f=generate(e);n=len(v);total+=n
 name='A4.%02d %s · %s'%(e['no'],e['part'],e['kind'])
 me=d.meshes.new(name);me.vertices.add(n);me.vertices.foreach_set('co',np.ascontiguousarray(v[:,:3]).ravel())
 me.loops.add(f.size);me.loops.foreach_set('vertex_index',f.ravel());me.polygons.add(len(f))
 me.polygons.foreach_set('loop_start',np.arange(0,f.size,4,dtype='i'))
 for key,raw in [('air_motion',v[:,3:6]),('air_seed',v[:,6:9]),('air_shade',v[:,9:12]),('air_axis',np.column_stack((v[:,12],np.zeros((n,2),'f'))))]:
  attr0=me.attributes.new(key,'FLOAT_VECTOR','POINT')
  attr0.data.foreach_set('vector',np.ascontiguousarray(raw,dtype='f').ravel())
 me.attributes.new('edge','FLOAT','POINT').data.foreach_set('value',np.ascontiguousarray(v[:,-1]))
 me.materials.append(mat);me.update(calc_edges=True)
 ob=d.objects.new(name,me);cols[e['part']].objects.link(ob);ob.location=e['origin']
 ob['源区']=e['part'];ob['原域编号']=e['ref'];ob['基速 m/s']=e['v3'];ob['沿程 m']=e['arc'];ob['常风输运 m/s']=e['v3']*6;ob['编号']=e['no']
 mod=ob.modifiers.new('SL06 · 阵风场','NODES');mod.node_group=g
 ob.display_type='WIRE';ob.visible_shadow=ob.visible_glossy=ob.visible_diffuse=ob.visible_transmission=ob.visible_volume_scatter=False
s.frame_set(752)
b.context.view_layer.update()
q=b.context.evaluated_depsgraph_get()
for ob in root.all_objects:
 m=ob.evaluated_get(q).data
 assert 'spray' in m.attributes,ob.name
 assert len(m.vertices)==len(ob.data.vertices)
print('Built',len(es),total,'verts',len(g.nodes),'nodes',flush=True)
(P/'seeds.json').write_text(json.dumps(es,ensure_ascii=False,indent=1),encoding='utf8')
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=str(P/'雪线巨拱_横风V4_可追加.blend'),compress=True)

