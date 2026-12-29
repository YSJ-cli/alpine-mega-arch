import bpy
from core import *
texdir=D.parent/'雪山验收'/'来图原件'
tex=['snow_windpack_basecolor.webp','gneiss_scree_basecolor.webp','snow_scoured_ice_basecolor.webp']
def pictures():
 out=[]
 for name in tex:
  src=texdir/name;im=bpy.data.images.get(name) or bpy.data.images.load(str(src),check_existing=False)
  im.colorspace_settings.name='sRGB'
  if not im.packed_file:im.pack()
  assert im.packed_file.data==src.read_bytes() and tuple(im.size)==(1024,1024);out.append(im)
 return out
def setfield(m,name,vals):
 att=m.attributes.get(name) or m.attributes.new(name,'FLOAT','POINT')
 att.data.foreach_set('value',np.ascontiguousarray(vals,dtype='f').ravel())
def lay(o,k):
 m=o.data;cover=np.load(G/(k+'_cover.npy')).ravel()
 d=np.load(G/(k+'_pack.npz'));dep=d['depth'].ravel();delta=d['delta'].ravel()
 assert len(cover)==len(m.vertices)
 if k in ['near','low']:
  g,a=grids(k);assert np.max(abs(world(o)-g.reshape(-1,3)))<.0002 and np.max(abs(field(m,'S02_snow')-a.ravel()))<.0002
  co=np.empty((len(cover),3),'f');m.vertices.foreach_get('co',co.ravel());co[:,2]+=delta
  m.vertices.foreach_set('co',co.ravel())
 setfield(m,'SL10_cover',cover);setfield(m,'SL10_depth',dep)
 for fieldname in ('scree','ice','pack'):
  if fieldname in d:setfield(m,'SL10_'+fieldname,d[fieldname])
 m.update()
 log(k,len(cover),'mean coverage',float(cover.mean()),'max change',float(delta.max()))
def paint(mt,imgs,kind):
 t=mt.node_tree;ns=t.nodes;links=t.links
 def node(k,x,y,label=''):
  n=ns.new('ShaderNode'+k);n.location=(x,y);n.label=label;return n
 def put(q,v):
  if hasattr(v,'is_output'):links.new(v,q)
  else:q.default_value=v
 def find(s):return next(n for n in ns if n.label.startswith(s))
 def src(q):return q.links[0].from_socket
 def calc(op,v,x,y,title='',clamp=True):
  n=node('Math',x,y,title);n.operation=op;n.use_clamp=clamp
  for i,a in enumerate(v):put(n.inputs[i],a)
  return n.outputs[0]
 def attr(key,x,y):
  n=node('Attribute',x,y,'10A / '+key);n.attribute_name='SL10_'+key;return n.outputs['Fac']
 def mix(a,b,f,x,y,name):
  n=node('MixRGB',x,y,name)
  for i,v in enumerate([f,a,b]):put(n.inputs[i],v)
  return n.outputs[0]
 def mod(q,b,f,x,y,name):put(q,mix(src(q),b,f,x,y,name))
 def vmath(op,a,b,x,y):
  m=node('VectorMath',x,y);m.operation=op;put(m.inputs[0],a);put(m.inputs[1],b);return m.outputs[0]
 pos=node('NewGeometry',-4310,-5300,'10A / 固定世界米').outputs['Position']
 warp=node('TexNoise',-4090,-5350,'10A / 小范围坐标偏移');put(warp.inputs[0],pos);warp.inputs['Scale'].default_value=.17;warp.inputs['Detail'].default_value=2.
 off=vmath('MULTIPLY',warp.outputs['Color'],(1.24,1.15,.91),-3850,-5510)
 loc=vmath('ADD',pos,off,-3600,-5430)
 def mapped(i):
  y=-5070-i*980
  samples=[]
  for j in range(2):
   z=y-j*460;rot=node('VectorRotate',-3310,z);rot.rotation_type='Z_AXIS';put(rot.inputs[0],loc)
   rot.inputs['Angle'].default_value=[-.262,.11,-.262][i]+j*[.097,1.16,-.72][i]
   unit=[6.,4.,2.][i]*(1.271 if j else 1)
   sc=vmath('MULTIPLY',rot.outputs[0],(1.02/unit,.91/unit,1./unit),-3070,z)
   coord=vmath('ADD',sc,((.41,.33,.72) if j else (.08,.04,.17)),-2850,z)
   p=node('TexImage',-2620,z,'10A / '+['风压厚雪','岩脚碎屑','迎风磨冰'][i]+[' A',' B'][j])
   p.image=imgs[i];p.projection='BOX';p.projection_blend=.52;p.extension='MIRROR';put(p.inputs[0],coord);samples.append(p.outputs[0])
  return mix(*samples,warp.outputs['Fac'],-2310,y,'10A / 双尺度错位')
 bs=next(n for n in ns if n.type=='BSDF_PRINCIPLED')
 view=node('CameraData',-1880,-7430,'10A / 细节收束').outputs['View Distance']
 fade=calc('MULTIPLY_ADD',[view,-1/1270,1.16],-1650,-7430)
 if kind=='camp':
  mod(bs.inputs['Base Color'],mapped(0),.23,-1350,-5090,'10A / 营地压实风雪')
  bump=find('08 / 细雪粒法线');bump.inputs['Strength'].default_value=.26
  return
 old=find('坡面留雪' if kind=='wall' else '留雪量').outputs[0]
 cover=attr('cover',-1870,-4650);depth=attr('depth',-1870,-4870);pack=attr('pack',-1870,-5090)
 for q in [l.to_socket for l in old.links]:put(q,cover)
 join=find('岩雪分界' if kind=='wall' else '雪线')
 assert src(join.inputs[0])==cover
 def weight(a,b,x,y):return calc('MULTIPLY',[a,b],x,y)
 # New sources are strictly albedo; radiometric, atmospheric and displacement paths stay independent.
 f=weight(pack,.61,-1370,-5030)
 mod(join.inputs[2],mapped(0),f,-1110,-5000,'10A / 连续风积层')
 ice=attr('ice',-1880,-6830);scree=attr('scree',-1870,-5970)
 mod(join.inputs[1],mapped(1),weight(weight(scree,fade,-1390,-5840),.64,-1180,-5840),-920,-5790,'10A / 仅缓坡岩脚')
 mod(join.inputs[2],mapped(2),weight(weight(ice,fade,-1390,-6750),.67,-1180,-6750),-930,-6660,'10A / 迎风凸脊薄冰')
 damp=calc('MULTIPLY_ADD',[depth,-.36,1.],-950,-7430,'10A / 厚雪压低底纹')
 for n in list(ns):
  if n.type!='BUMP' or n.label.startswith('10A'):continue
  q=n.inputs['Strength'];strength=src(q) if q.is_linked else q.default_value
  f=calc('MULTIPLY_ADD',[damp,.73,.27],-670,-7480)
  put(q,weight(f,strength,n.location.x-165,n.location.y-250))
 mod(bs.inputs['Roughness'],(.82,.82,.82,1),weight(pack,.37,-750,-5120),-500,-5120,'10A / 积雪独立粗糙度')
 assert all(l.is_valid for l in links)
 mt['SL10']='以 SL10_cover 为岩雪分界。SL10_depth 控制压平，SL10_pack、ice、scree 分区控制三张 sRGB 来图。'

