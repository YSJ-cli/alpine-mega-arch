"""Shot-specific illumination, opening move and side-light exclusion. Run in the assembly copy only."""
from pathlib import Path
import os,sys,ctypes,json,math,bpy,hashlib
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view as project
sys.dont_write_bytecode=True
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D))
from queue_sl import O,G,paused,R
M=Path('D:/Snowline-Final-1K-8101583/review/材质联检');N=M.parent/'夜间优化';L=R/'work/dusk_lighting';Q=R/'work/总控接续/实装接续';Q4=Q/'四项装配'
sys.path[:0]=[str(L),str(M)]
k=ctypes.windll.kernel32;proc=ctypes.c_void_p(-1);assert k.SetPriorityClass(proc,64) and k.SetProcessAffinityMask(proc,ctypes.c_size_t(15<<(os.cpu_count()-4)))
os.environ.update(RSCOPE=str(D),SNOW_SHOT='11',SNOW_PHASE='optics')
from plan import loadmod
from 八实测适配 import install
from adapter import install_sky
import right_sun as sun, dusk,arc
read=lambda p:json.loads(p.read_text('utf-8-sig'))
def dump(p,value):p.write_text(json.dumps(value,ensure_ascii=False,indent=1),'utf8')
def say(*a):print('LIGHT',*a,flush=True)
def sha(path):
 with path.open('rb')as file:return hashlib.file_digest(file,'sha256').hexdigest()
def guard():assert G.read_text('utf8')==os.environ['SL_TOKEN'] and not paused()
def seek(s,f):s.frame_set(math.floor(f),subframe=f%1);bpy.context.view_layer.update()
def keyframe_visibility(x,prop,v,on,first=1180,last=1578):
 for f,value in ((1,v),(first-1,v),(first,on),(last,on),(last+1,v),(2082,v)):
  setattr(x,prop,value);x.keyframe_insert(data_path=prop,frame=f,group='雪线 · 按镜切换')
 a=x.id_data.animation_data.action
 for layer in a.layers:
  for st in layer.strips:
   for bag in st.channelbags:
    for fc in bag.fcurves:
     if fc.data_path==x.path_from_id(prop):
      for pt in fc.keyframe_points:pt.interpolation='CONSTANT'
def open_copy(path):
 guard();assert 'FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False);s=bpy.context.scene
 assert s.frame_end==2082 and len([m for m in s.timeline_markers if m.camera])==13
 return s
def setup(s):
 meta={};notes={};V=bpy.context.view_layer;obs=s.objects
 def module(name):return install(loadmod(N/name/'patch.py','sl_join_'+name),name,s,notes)
 seek(s,181);move=module('一');temp=move.apply(s);assert move.verify(temp);cam=move.seek(temp,61);s.collection.objects.link(cam);mark=next(m for m in s.timeline_markers if m.camera and m.frame==181);mark.camera=cam;bpy.data.scenes.remove(temp);seek(s,210.74789915966386);assert s.camera==cam
 meta['S02']=cam.name; say('CAMERA',cam.name,tuple(cam.matrix_world.translation))
 seek(s,640);sky=module('七');sky.locate(s.world.node_tree);solar=module('六');solar.apply(s);module('八').apply(s);install_sky(s,sky,solar)
 t=s.world.node_tree;nodes=t.nodes;out=next(v for v in nodes if v.type=='OUTPUT_WORLD'and v.is_active_output);prev=out.inputs[0].links[0].from_socket
 assert len(t.animation_data.drivers)==1 and t.animation_data.drivers[0].driver.expression==sky.SCOPE and not t.animation_data.action
 cut=next(z.outputs[0]for z in nodes if z.label=='只在过境镜头启用');cut.driver_remove('default_value');t.animation_data_clear();seek(s,1498)
 solar_obj=next(ob for ob in obs if ob.type=='LIGHT' and ob.data.type=='SUN' and not ob.hide_render);srccolor=solar_obj.data.color[:];srcname=solar_obj.name
 lamps={ob:(ob.hide_render,ob.hide_viewport)for ob in bpy.data.objects if ob.type=='LIGHT' and ob!=solar_obj}
 say('BASE',len(lamps),srcname,srccolor,prev.node.name,[(o.name,o.hide_render)for o in lamps if o.animation_data][:4])
 # 日光模块内部会触发时间轴重新求值。仅在安装期暂离辅助灯的动画。
 saved_light_actions=[]
 try:
     for light_obj in lamps:
         ad=light_obj.animation_data
         if ad is None:continue
         act=ad.action
         slot=getattr(ad,'action_slot',None)
         visibility_drivers=[(fc,fc.mute) for fc in ad.drivers if fc.data_path in ('hide_render','hide_viewport')]
         saved_light_actions.append((ad,act,slot,ad.use_nla,visibility_drivers))
         ad.use_nla=False
         for visibility_channel,_ in visibility_drivers:visibility_channel.mute=True
         if act is not None:ad.action=None
     print('temporary_light_actions',len(saved_light_actions),flush=True)
     meta['rig']=dusk.install(s)
 finally:
     for ad,act,slot,nla,vis in reversed(saved_light_actions):
         if act is not None:
             ad.action=act
             if slot is not None:ad.action_slot=slot
         ad.use_nla=nla
         for visibility_channel,muted in vis:visibility_channel.mute=muted
         assert ad.action==act and ad.use_nla==nla and all(visibility_channel.mute==muted for visibility_channel,muted in vis)
         if slot is not None:assert ad.action_slot==slot
     for light_obj,(was_hidden,was_hidden_view) in lamps.items():
         light_obj.hide_render=was_hidden
         light_obj.hide_viewport=was_hidden_view
 meta['tower']=sun.configure(s,1.)
 reference=read(L/'right_master_verified.json')['grade']['placement'];assert math.dist(reference['arc']['direction'],nodes[arc.SHIFT].inputs[1].default_value)<.00001
 assert abs(arc.check(s)['delta_ev']-reference['arc']['delta_ev'])<1.e-5
 say('TOWER',meta['tower'],sun.c.X,sun.c.Y,sun.DOOR_EV,sun.LOW_EV)
 # Use the original world outside shots 09 through 11, with the passage-only sky correction.
 after=out.inputs[0].links[0].from_socket
 mix=nodes.new('ShaderNodeMixShader');mix.name=mix.label='09–11 · 暮色天光';mix.location=(out.location.x+100,out.location.y);out.location.x+=410
 t.links.new(prev,mix.inputs[1]);t.links.new(after,mix.inputs[2]);t.links.new(mix.outputs[0],out.inputs[0]);keyframe_visibility(mix.inputs[0],'default_value',0.,1.)
 cut.driver_add('default_value').driver.expression=sky.SCOPE
 for key,value in [(dusk.HEIGHT,10.),(dusk.SUN,100.),(dusk.EDGE,100.)]:
  duskval=dusk.PARAMS[key][0]
  for f in (1,1179,1180,1578,1579,2082):s[key]=duskval if 1180<=f<=1578 else value;s.keyframe_insert(data_path='["'+key+'"]',frame=f,group='雪线 · 暮光')
 keyframe_visibility(solar_obj.data,'color',srccolor,(1.,.715,.512))
 # Preserve all existing practicals for camp, aircraft and bridge shots. Dusk uses the existing lens emitters.
 changed=[]
 for o,(hide,view) in lamps.items():
  o.hide_render=hide;o.hide_viewport=view
  if o.name.startswith('Refuge lamp')or o.name not in obs or hide:continue
  if o.animation_data and o.animation_data.action:
   old=o.animation_data.action;o.animation_data.action=old.copy()
  keyframe_visibility(o,'hide_render',hide,True);keyframe_visibility(o,'hide_viewport',view,True);changed.append(o.name)
 meta['lamps_cut']=len(changed)
 # Weighted material AOV follows the new bodywork. Use per-object slots to avoid affecting the tail and side markers.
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
    z=new.node_tree.nodes.new('ShaderNodeOutputAOV');z.aov_name=sun.AOV;z.name=sun.AOV;z.label='迎塔 · 新车背部';z.inputs['Value'].default_value=weight;z.location=(450,-850)
   slot.link='OBJECT';slot.material=cache[(m,weight)];count+=1;applied[token]=weight
 meta['rear_aov']=dict(mats=len(cache),slots=count,objects=applied,excluded=sorted(skip));say('AOV',count,len(cache),sorted(applied),list(skip)[:12]);assert len(applied)>=4
 s['灯光说明']='09–11 镜为 3.5° 暮色，直射保留 15%。11 镜光心右移 12%，亮度沿核准版，车背局部遮罩已换新。营地两灯各 52.92 W。其他机位沿用校准后的 10° 日照。'
 return meta
def check(s,quick=False):
 tests={};n=s.world.node_tree.nodes;light=next(o for o in s.objects if o.type=='LIGHT'and o.data.type=='SUN'and not o.hide_render)
 for f in [474,640,752,1179,1180,1249,1377,1392,1393,1498,1578,1579,1868]:
  seek(s,f);active=1180<=f<1579;target=.72 if active else 4.8;passage=next(z for z in n if z.label=='只在过境镜头启用').outputs[0].default_value
  rec=arc.check(s);sun.check_value(s);mt=n['09–11 · 暮色天光'].inputs[0].default_value;power=light.data.energy;height=s[dusk.HEIGHT]; lamps=[(o.name,round(o.data.energy,3))for o in s.objects if o.type=='LIGHT'and not o.hide_render and o.data.type!='SUN'];warm=[z for z in lamps if z[0].startswith('Refuge lamp')]
  say('F',f,mt,height,power,len(lamps),warm,rec['delta_ev'],passage);assert len(warm)==2 and all(abs(z[1]-52.92)<.001 for z in warm)
  assert abs(power-target)<.001 and abs(height-(3.5 if active else 10.))<.001 and mt==int(active) and int(601<=f<=690)==passage
  assert abs(s.view_settings.exposure-.08)<1.e-5 and math.dist(light.matrix_world.col[2].xyz[:],dusk.direction(height))<.0001
  tests[f]=[s.camera.name,height,round(power,3),len(lamps),rec['delta_ev'],mt,passage]
  if f==1498:
   say('T09 VEHICLES',[(o.name,tuple(round(a,2)for a in o.matrix_world.translation))for o in s.objects if o.name.startswith('Unit ') and o.type=='EMPTY' and -465<o.matrix_world.translation.x<-320]);sun.validate(s)
 return tests
if __name__=='__main__':
 s=open_copy(O/'雪线巨拱_实装04.blend');import crossing;road=crossing.setup(s);assert crossing.check(s);dump(D/'crossing-test.json',road);result=setup(s);result['test']=check(s);dump(D/'optics-test.json',result);say('PASSED')
