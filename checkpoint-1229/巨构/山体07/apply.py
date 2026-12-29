import bpy, numpy as np, json, time, sys, os, math
from pathlib import Path
r=Path(__file__).parent
s=bpy.context.scene
oldnames=['Snow range  /  42 km','Northern abutment'];news=['S02  /  艾格峰 · 北壁','S02  /  北侧前坡'];matname='S02  /  岩壁、雪槽与风蚀脊'; srckey='© swisstopo · swissALTI3D 2025 (2 m) · 艾格峰区域，按镜头比例旋转及缩放。Rock Face 03 © Dario Barresi & Rico Cilliers / Poly Haven (CC0).'
def geom(name,source,mat):
 with np.load(r/(source+'.npz')) as data:
  grid=data['xyz'];h,w=grid.shape[:2];nv=h*w;nf=(h-1)*(w-1);m=bpy.data.meshes.new(name); m.vertices.add(nv);m.vertices.foreach_set('co',np.ascontiguousarray(grid,dtype='f').ravel())
  a=np.arange(nv,dtype='i').reshape(h,w)[:-1,:-1].ravel(); ids=np.column_stack((a,a+1,a+w+1,a+w));m.loops.add(nf*4);m.loops.foreach_set('vertex_index',ids.ravel());m.polygons.add(nf);m.polygons.foreach_set('loop_start',np.arange(0,4*nf,4,dtype='i'));m.polygons.foreach_set('use_smooth',np.ones(nf,dtype=bool));m.update(calc_edges=True)
  for key in ['snow','ao']:
   field=m.attributes.new('S02_'+key,'FLOAT','POINT');field.data.foreach_set('value',np.ascontiguousarray(data[key],dtype='f').ravel())
  m.materials.append(mat); ob=bpy.data.objects.new(name,m);ob['来源']=srckey;ob['镜头内设置']='181–240 帧，固定世界坐标，双层坡度与沟脊沉积权重。';print('built',name,nv,nf,flush=True);return ob
def gate(ob,new):
 assert not ob.animation_data
 for f,active in [(180,False),(181,True),(240,True),(241,False)]:
  for field in ('hide_render','hide_viewport'):
   setattr(ob,field,active!=new);ob.keyframe_insert(data_path=field,frame=f,group='S02 地形切镜')
 ob.animation_data.action.name='S02  /  '+ob.name
 for layer in ob.animation_data.action.layers:
  for strip in layer.strips:
   for bag in strip.channelbags:
    for fc in bag.fcurves:
     for k in fc.keyframe_points:k.interpolation='CONSTANT'
def shader():
 m=bpy.data.materials.new(matname);m.use_nodes=True;nt=m.node_tree;nt.nodes.clear();m['来源']=srckey
 def node(t,x,y,label=''):
  n=nt.nodes.new('ShaderNode'+t);n.location=x,y;n.label=label;return n
 def put(a,b):
  if hasattr(a,'is_output'):nt.links.new(a,b)
  else:b.default_value=a
 def ar(op,a,b,x,y,clamp=False):
  n=node('Math',x,y);n.operation=op;n.use_clamp=clamp;put(a,n.inputs[0]);put(b,n.inputs[1]);return n.outputs[0]
 def rgb(f,a,b,x,y,mode='MIX',label=''):
  n=node('MixRGB',x,y,label);n.blend_type=mode;put(f,n.inputs[0]);put(a,n.inputs[1]);put(b,n.inputs[2]);return n.outputs[0]
 def attrib(k,x,y):
  n=node('Attribute',x,y);n.attribute_name='S02_'+k;return n.outputs['Fac']
 geom=node('NewGeometry',-2350,380);pos=geom.outputs['Position'];noise=node('TexNoise',-2120,640,'风蚀与冰裂');put(pos,noise.inputs[0]);noise.inputs['Scale'].default_value=.062;noise.inputs['Detail'].default_value=4.0;noise.inputs['Roughness'].default_value=.65
 warp=node('VectorMath',-1900,140);warp.operation='SCALE';put(noise.outputs['Color'],warp.inputs[0]);warp.inputs['Scale'].default_value=11
 shift=node('VectorMath',-1700,160);shift.operation='ADD';put(pos,shift.inputs[0]);put(warp.outputs[0],shift.inputs[1]);uv=node('VectorMath',-1490,180);uv.operation='MULTIPLY';put(shift.outputs[0],uv.inputs[0]);uv.inputs[1].default_value=(1/152,1/142,1/97)
 def tex(k,y):
  path=r/('rock_face_03_'+k+'_2k.jpg');img=bpy.data.images.load(str(path),check_existing=True)
  if k!='diff':img.colorspace_settings.name='Non-Color'
  if not img.packed_file:img.pack()
  n=node('TexImage',-1240,y,'Rock Face 03 · '+k);n.image=img;n.projection='BOX';n.projection_blend=.45;put(uv.outputs[0],n.inputs[0]);return n.outputs[0]
 dif=tex('diff',160);ao=tex('ao',-170);rou=tex('rough',-500);disp=tex('disp',-830)
 w=ar('SUBTRACT',noise.outputs[0],.50,-1720,840); jitter=ar('MULTIPLY',w,.56,-1490,840);sl=ar('ADD',attrib('snow',-1480,1080),jitter,-1250,980);snow=ar('MULTIPLY',ar('SUBTRACT',sl,.461,-1040,980),4.48,-825,980,True);snow.node.label='坡面留雪'
 base=rgb(1,dif,(.44,.475,.51,1),-865,180,'MULTIPLY','冷灰岩面');rock=rgb(.68,base,ao,-638,165,'MULTIPLY');ice=rgb(noise.outputs[0],(.38,.49,.60,1),(.86,.90,.94,1),-636,600,label='迎光积雪'); alb=rgb(snow,rock,ice,-405,380,label='岩雪分界'); alb=rgb(.87,alb,attrib('ao',-402,60),-154,337,'MULTIPLY','凹谷压暗');bump=node('Bump',-91,-392);put(disp,bump.inputs['Height']);put(ar('SUBTRACT',.56,ar('MULTIPLY',snow,.49,-625,-680),-377,-680),bump.inputs['Strength']);bump.inputs['Distance'].default_value=2.8
 bs=node('BsdfPrincipled',130,345);put(alb,bs.inputs[0]);put(rgb(snow,rou,(.78,.78,.78,1),-131,-27),bs.inputs['Roughness']);put(bump.outputs['Normal'],bs.inputs['Normal']);bs.inputs['Specular IOR Level'].default_value=.22
 lp=node('LightPath',-61,1150);a=ar('SUBTRACT',lp.outputs['Ray Length'],800,170,1140);f=ar('MULTIPLY',a,.000114,400,1140,True);mix=ar('MULTIPLY',lp.outputs['Is Camera Ray'],f,600,1060);mix.node.label='山体局部空气透视';fog=node('Emission',605,726,'远山散射');fog.inputs[0].default_value=(.132,.205,.31,1);fog.inputs[1].default_value=.79
 fin=node('MixShader',875,520);put(mix,fin.inputs[0]);put(bs.outputs[0],fin.inputs[1]);put(fog.outputs[0],fin.inputs[2]);out=node('OutputMaterial',1080,520);put(fin.outputs[0],out.inputs[0]);assert all(l.is_valid for l in nt.links);return m
def check():
 ret={}
 for f in [1,180,181,193,228,240,241,1723,210]:
  s.frame_set(f);assert all((s.objects[n].hide_render==s.objects[n].hide_viewport==((n in news)^(181<=f<=240))) for n in oldnames+news)
  ret[f]=[s.camera.name,[n for n in oldnames+news if not s.objects[n].hide_render]]
 assert all(i.packed_file for i in bpy.data.images if i.name.startswith('rock_face_03_')); assert not bpy.data.libraries
 print('CHECK07',ret,flush=True);(r/'switch.json').write_text(json.dumps(ret,ensure_ascii=False,indent=2),encoding='utf8')
def build():
 mat=shader(); group=bpy.data.collections.new('S02  /  北壁实测地形');s.collection.children.link(group)
 for old,n,key in zip(oldnames,news,['dem','lower']):
  ob=geom(n,key,mat);group.objects.link(ob);gate(ob,True);gate(s.objects[old],False)
 s['07 · S02']=srckey;check();bpy.context.preferences.filepaths.save_version=0
 credit=bpy.data.texts.new('S02 · 地形来源与适用镜头');credit.write(srckey+'''
https://www.swisstopo.admin.ch/en/height-model-swissalti3d
https://polyhaven.com/a/rock_face_03
02 / 181–240。主峰来自瑞士测绘高程，前坡沿用 06 坐标并重做材质。其余段落原地形。
''')
 assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(r/'雪线巨拱_联合07_02北壁.blend'),compress=True,copy=True,relative_remap=True)
 print('SAVED07',flush=True)
if __name__=='__main__':build()

