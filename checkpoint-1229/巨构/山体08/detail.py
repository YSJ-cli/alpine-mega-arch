import bpy,numpy as np,runpy,sys,os,time,math,json
from pathlib import Path
from mathutils import Vector
r=Path(__file__).parent;a=r.parent/'山体07';s=bpy.context.scene
src=runpy.run_path(str(a/'apply.py')); FAR,LOWER=src['oldnames'];NEAR='Traverse / wind cornice'; snowname='SL06 · 世界风雪 R2';P='R21 / OTS Sastrugi Ridge';ids=['East cut','Overcut cornice','Foreground nunatak · cornice',LOWER,'Gneiss · west avalanche roof','Gneiss · east avalanche roof','Shelf · protected approach']
def pack():
 imgs={}
 for k in ('diff','rough','disp','ao'):
  path=r/f'snow_02_{k}_2k.jpg';im=bpy.data.images.get(path.name) or bpy.data.images.load(str(path),check_existing=True)
  if k!='diff':im.colorspace_settings.name='Non-Color'
  if not im.packed_file:im.pack()
  imgs[k]=im
 return imgs

def snowcap(mat,imgs,kind):
 t=mat.node_tree;ns=t.nodes;ls=t.links
 def node(k,x,y,label=''):
  n=ns.new('ShaderNode'+k);n.location=(x,y);n.label=label;return n
 def put(inp,v):
  if hasattr(v,'is_output'):ls.new(v,inp)
  else:inp.default_value=v
 def source(sock):return sock.links[0].from_socket if sock.is_linked else (tuple(sock.default_value) if hasattr(sock.default_value,'__len__') else sock.default_value)
 def mix(x,y,f,a,b,mode='MULTIPLY',title=''):
  q=node('MixRGB',x,y,title);q.blend_type=mode
  for i,v in enumerate((f,a,b)):put(q.inputs[i],v)
  return q.outputs[0]
 geo=node('NewGeometry',-760,-2640,'08 / 世界定位');rot=node('VectorRotate',-545,-2650);rot.rotation_type='Z_AXIS';put(rot.inputs[0],geo.outputs['Position']);rot.inputs['Angle'].default_value=-.2617994
 scale=node('VectorMath',-340,-2650,'迎风细节');scale.operation='MULTIPLY';put(scale.inputs[0],rot.outputs[0]);scale.inputs[1].default_value=(.222,.131,.186) if kind=='camp' else (.142,.065,.110)
 def img(k,y,title):
  i=node('TexImage',-85,y,title);i.image=imgs[k];i.projection='BOX';i.projection_blend=.35;put(i.inputs[0],scale.outputs[0]);return i.outputs[0]
 c=img('diff',-2360,'08 / 近景风蚀硬雪 · 可换底色');h=img('disp',-3080,'08 / 雪壳表面');ao=img('ao',-2720,'08 / 雪槽');rr=img('rough',-3440,'08 / 粗糙度')
 cap=mix(240,-2390,.44,c,ao);bs=next(n for n in ns if n.type=='BSDF_PRINCIPLED');q=bs.inputs['Base Color'];sh=bs.inputs['Normal'];rough=bs.inputs['Roughness']
 if kind=='flight':
  split=next((n for n in ns if n.label=='雪线'),None)
  if split is not None:q=split.inputs[2]
  for n in ns:
   if n.type=='TEX_IMAGE' and n.label.startswith('主岩面'):n.label='08 / 远景岩层 · 可换底色'
 elif kind=='tower':
  split=next((n for n in ns if n.label=='岩雪分界'),None)
  if split is not None:q=split.inputs[2]
  for n in ns:
   if n.type=='TEX_IMAGE' and n.label=='Rock Face 03 · diff':n.label='08 / 远景岩层 · 可换底色'
 put(q,mix(500,-2320,.52 if kind=='camp' else .39,source(q),cap,title='08 / 照片叠入积雪'))
 put(rough,mix(534,-3200,.22 if kind=='camp' else .07,source(rough),rr,'MIX'))
 bump=node('Bump',544,-2730,'08 / 细雪粒法线');bump.inputs['Strength'].default_value=.36 if kind=='camp' else .19;bump.inputs['Distance'].default_value=.043 if kind=='camp' else .059
 if sh.is_linked:put(bump.inputs['Normal'],source(sh))
 put(bump.inputs['Height'],h);put(sh,bump.outputs[0]);mat['雪面来源']='Snow 02 · Rob Tuytel / Poly Haven · CC0';assert all(l.is_valid for l in ls)
def side(ob,mat):
 # mesh-space shading, terrain vertices stay intact
 m=ob.data;nv=len(m.vertices);vs=np.empty((nv,3),'f');m.vertices.foreach_get('normal',vs.ravel());co=np.empty((nv,3),'f');m.vertices.foreach_get('co',co.ravel());up=vs[:,2];fl=m.attributes.get('SL06_snow_retention');bias=np.zeros(nv,'f')
 if fl:fl.data.foreach_get('value',bias)
 snow=np.clip(up+.4*bias+np.clip((co[:,2]-260)*.0002,-.11,.09),0,1);ao=np.clip(.9+.1*up,.64,1)
 for key,data in [('S02_snow',snow),('S02_ao',ao)]:
  att=m.attributes.get(key) or m.attributes.new(key,'FLOAT','POINT');att.data.foreach_set('value',np.ascontiguousarray(data,dtype='f'))
 assert len(m.materials)==1;m.materials[0]=mat

def install():
 m=runpy.run_path(str(r/'surface/patch.py'))['material']();imgs=pack();snowcap(m,imgs,'flight');snowcap(s.objects[P].active_material,imgs,'camp')
 tower=s.objects[src['news'][0]].active_material;snowcap(tower,imgs,'tower');art=runpy.run_path(str(r/'art.py'))['art']
 for mt,kind in [(m,'flight'),(s.objects[P].active_material,'camp'),(tower,'tower')]:art(mt,kind)
 for key,name in [('near',NEAR),('far',FAR)]:
  ob=s.objects[name];tmp=src['geom'];tmp.__globals__['r']=r;part=tmp('08 / '+key,key+'_data',m);part['来源']=src['srckey'];mesh=part.data
  if key=='near':mesh.transform(ob.matrix_world.inverted());mesh.update()
  old=ob.data;ob.data=mesh;bpy.data.objects.remove(part,do_unlink=True);ob['来源']=src['srckey'] if key=='far' else '保留原营地和飞行路线，按地形坡向补岩沟与冰蚀细节';print('changed',name,len(old.vertices),len(mesh.vertices),flush=True)
  if not old.users:bpy.data.meshes.remove(old)
 for k in ids:side(s.objects[k],m)
 s['08 · 来源']=src['srckey']+' Snow 02 · Rob Tuytel / Poly Haven, CC0.'
 credit=bpy.data.texts.new('08 / 岩雪素材与更新');credit.write(s['08 · 来源']+chr(10)+'https://polyhaven.com/a/snow_02'+chr(10)+'https://polyhaven.com/a/rock_face_03'+chr(10)+'材质中查找「可换底色」主岩面和近景硬雪两处。')
 print('MATERIALS',[(im.name,im.packed_file is not None) for im in bpy.data.images if im.name.startswith(('rock_face_03_','snow_02_'))],flush=True)
 check();s.frame_set(313);bpy.context.preferences.filepaths.save_version=0;assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(r/'雪线巨拱_联合08_雪山.blend'),compress=True,copy=True,relative_remap=True);print('SAVED08',flush=True)
def check():
 assert not bpy.data.libraries;assert len([i for i in bpy.data.images if i.packed_file and i.name.startswith(('rock_face_03_','snow_02_'))])>=8
 verify=runpy.run_path(str(r/'art.py'))['verify']
 for mt,c in [(s.objects[NEAR].active_material,2),(s.objects[P].active_material,1),(s.objects[src['news'][0]].active_material,2)]:assert verify(mt)==c
 src['check']();assert abs(json.loads(s.objects[snowname]['sl06_manifest'])['axis'][0]-.258819)<1.e-4
 for name in [FAR,NEAR]+ids:assert s.objects[name].active_material==s.objects[NEAR].active_material and s.objects[name].data.attributes.get('S02_snow')
 for f in [313,420,474,528,1486,1723,210]:
  s.frame_set(f); print('frame',f,s.camera.name,'loc',list(s.camera.matrix_world.translation),'focus',s.camera.data.dof.use_dof,'exposure',s.view_settings.exposure,flush=True)
if __name__=='__main__':install()

