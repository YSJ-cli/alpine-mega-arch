"""Optional, separate water look-development surface below the original piers."""
import bpy as b, numpy as np,math
def water(s,off=False):
 d=b.data
 col=d.collections.new('SL05 · 水面试镜底板（独立开关）')
 s.collection.children.link(col)
 # Level just above the central low cloud bank. The distant patch edges extend into terrain.
 n=417
 x,y=np.meshgrid(np.linspace(-1440,1440,n),np.linspace(-1650,1650,n))
 z=np.full_like(x,-405.)
 rng=np.random.default_rng(7212941)
 for i in range(19):
  direction=-1.309+rng.normal(0,.47)
  angle=(x*np.cos(direction)+y*np.sin(direction))*2*np.pi/rng.uniform(21,91)+rng.uniform(0,6.28)
  z+=.097*np.sin(angle)+.018*np.sin(2*angle)
 p=np.column_stack([q.ravel() for q in (x,y,z)]).astype('f')
 start=np.arange(n*n).reshape(n,n)[:-1,:-1].ravel()
 idx=(start[:,None]+np.array([0,1,n+1,n])).astype('i')
 me=d.meshes.new('水面试镜 · 湾内横浪')
 me.vertices.add(len(p));me.vertices.foreach_set('co',p.ravel())
 me.loops.add(idx.size);me.loops.foreach_set('vertex_index',idx.ravel())
 me.polygons.add(len(idx));me.polygons.foreach_set('loop_start',np.arange(0,idx.size,4,dtype='i'))
 me.polygons.foreach_set('use_smooth',np.ones(len(idx),dtype=bool))
 me.update(calc_edges=True)
 ob=d.objects.new('水面试镜 · 冷水与碎浪',me);col.objects.link(ob)
 mat=d.materials.new('SL05 · 深水风纹');mat.use_nodes=True
 g=mat.node_tree;g.nodes.clear()
 def node(k,x,y):q=g.nodes.new('ShaderNode'+k);q.location=(x,y);return q
 link=g.links.new
 t=node('TexCoord',-1200,0)
 v=node('VectorMath',-1000,0);v.operation='MULTIPLY';v.inputs[1].default_value=(.29,1.,.34)
 link(t.outputs['Object'],v.inputs[0])
 prev=None
 for i,(scale,amp) in enumerate([(.22,.38),(1.35,.125),(4.76,.042)]):
  q=node('TexNoise',-760,-i*410);q.inputs['Scale'].default_value=scale;q.inputs['Detail'].default_value=4.;q.inputs['Roughness'].default_value=.59
  link(v.outputs[0],q.inputs['Vector'])
  bump=node('Bump',-530+188*i,-170*i)
  bump.inputs['Distance'].default_value=amp;bump.inputs['Strength'].default_value=.74;link(q.outputs['Fac'],bump.inputs['Height'])
  if prev is not None:link(prev,bump.inputs['Normal'])
  prev=bump.outputs[0]
 bs=node('BsdfPrincipled',140,0);bs.inputs['Base Color'].default_value=(.016,.053,.072,1.)
 bs.inputs['Roughness'].default_value=.245;bs.inputs['IOR'].default_value=1.335;bs.inputs['Metallic'].default_value=.14
 link(prev,bs.inputs['Normal']);out=node('OutputMaterial',480,0);link(bs.outputs[0],out.inputs['Surface'])
 me.materials.append(mat)
 col['用途']='只在水面低机位试片使用。原景为云海。单独打开此集合预览水面，关闭还原。'
 col.hide_render=off;col.hide_viewport=off
 return col
