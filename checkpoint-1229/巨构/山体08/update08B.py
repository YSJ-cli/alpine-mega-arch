import bpy,runpy,json,sys,os,hashlib
from pathlib import Path
r=Path(__file__).parent
s=bpy.context.scene
out=r/'雪线巨拱_联合08B_雪山.blend'
assert not out.exists()
assert Path(bpy.data.filepath).name=='雪线巨拱_联合08_雪山.blend'
assert abs(s.render.motion_blur_shutter-.21)<.0001

def adjust(mat,tower=False):
 t=mat.node_tree;ns=t.nodes;ls=t.links
 def label(txt):return next(n for n in ns if n.label.startswith(txt))
 def new(k,x,y,title):
  a=ns.new('ShaderNode'+k);a.label=title;a.location=x,y;return a
 def put(sock,x):
  if hasattr(x,'is_output'):ls.new(x,sock)
  else:sock.default_value=x
 def calc(op,xx,x,y,title='',clamp=False):
  n=new('Math',x,y,title);n.operation=op;n.use_clamp=clamp
  for k,v in enumerate(xx):put(n.inputs[k],v)
  return n.outputs[0]
 def tint(sock,fac,x,y,title):
  n=new('MixRGB',x,y,title);n.blend_type='MULTIPLY';n.use_clamp=True;n.inputs[0].default_value=1.
  put(n.inputs[1],sock.links[0].from_socket);put(n.inputs[2],fac);put(sock,n.outputs[0])
 label('08 / 照片叠入积雪').inputs[0].default_value=.54 if tower else .52
 label('风蚀露冰').inputs[0].default_value=.36 if tower else .31
 join=label('岩雪分界' if tower else '雪线')
 tint(join.inputs[2],(1.22,1.17,1.12,1) if tower else (1.38,1.29,1.2,1),-1310,-3360,'08B / 雪壳反照率')
 if tower:return
 snow=label('留雪量');snow.inputs['From Min'].default_value=.82;snow.inputs['From Max'].default_value=1.095;snow.label='留雪量 · 08B 覆雪坡面'
 label('暗部反照率下限').inputs[2].default_value=(.034,.043,.053,1)
 label('地层明度').inputs[1].default_value=1.24;label('地层明度').inputs[2].default_value=.38
 label('局部岩缝').inputs[0].default_value=.52
 label('地形遮蔽').inputs[1].default_value=.76;label('地形遮蔽').inputs[2].default_value=.24
 # Bounded, camera-only sky return. Modulate with the painted albedo, occlusion and slope.
 # Fade out at the camp and do not contribute any light on indirect rays.
 cam=label('视距').outputs['View Distance'];bs=label('岩雪共用表面');path=label('仅主视线');geo=label('固定世界坐标')
 z=new('SeparateXYZ',-100,3300,'08B / 朝天坡面');put(z.inputs[0],geo.outputs['Normal'])
 facing=calc('MULTIPLY_ADD',(z.outputs['Z'],.68,.32),150,3300,'迎天程度',True)
 ramp=calc('MULTIPLY_ADD',(cam,1/134.,-54/134.),150,3020,'保护营地近景',True)
 weight=calc('MULTIPLY_ADD',(snow.outputs[0],.075,.043),150,2720,'雪面对天光的响应')
 sky=calc('MULTIPLY',(weight,facing),420,3260);sky=calc('MULTIPLY',(sky,ramp),650,3260);sky=calc('MULTIPLY',(sky,path.outputs['Is Camera Ray']),870,3260,'只补山体主视线')
 col=new('MixRGB',870,2860,'08B / 冷天光散射色');col.blend_type='MULTIPLY';put(col.inputs[0],1.);put(col.inputs[1],label('沟脊层次').outputs[0]);put(col.inputs[2],(.71,.87,1.,1.))
 put(bs.inputs['Emission Color'],col.outputs[0]);put(bs.inputs['Emission Strength'],sky)
 if hasattr(mat.cycles,'emission_sampling'):mat.cycles.emission_sampling='NONE'
 assert all(l.is_valid for l in ls)

adjust(s.objects['Traverse / wind cornice'].active_material)
adjust(s.objects['S02  /  艾格峰 · 北壁'].active_material,True)
s['08B · 材质']='雪壳减少叠乘，收窄过渡。03 + 13 岩雪材质只有相机主视线叠加随坡向变化的天光散射近似，54 m 内归零，不参与场景照明。'
runpy.run_path(str(r/'detail.py'))['check']()
s.frame_set(210);bpy.context.preferences.filepaths.save_version=0
assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True,relative_remap=True)
print('SAVED08B',out.stat().st_size,flush=True)
