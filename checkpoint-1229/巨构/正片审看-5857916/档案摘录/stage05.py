"""Consume only a verified copy from the four-part integration. Save under a different name."""
from pathlib import Path
import os,sys,bpy,json,math,hashlib,time,ctypes
sys.dont_write_bytecode=True
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D))
import optics as op,crossing
from optics import guard,read,dump,seek,sha,say,O,Q4,R
sys.path.insert(0,str(Q4));import runtime,layer
source=R/'outputs/雪线巨拱_四项实装/合并实装.blend';dst=O/'雪线巨拱_实装05.blend';tmp=O/'实装05_待核.blend'
scene_info=read(D/'assembly04.json');rows=read(op.M/'静帧清单.json')['rows']
def review(s):
 info=runtime.audit(s);assert info['cockpit']==2564 and crossing.check(s)
 info['frames_checked']=op.check(s);cameras=[];metal={};elevations=[];names=set();tracks={};snow={};old=list(layer.snow_source().a._old(s));assert len(old)==12
 caches=[o for o in s.objects if o.get('四项天气源帧')];assert len(caches)==3
 for row in rows:
  if row['key']=='TR2':continue
  f=row['source'];seek(s,f);eye=math.dist(s.camera.matrix_world.translation,row['eye']);say('CAM',f,s.camera.name,'error',round(eye,6));assert eye<.01
  names.add(s.camera.name);cameras.append([row['key'],f,s.camera.name,round(eye,6)])
  metal[f]=layer.verify_metal(s,f,read(Q4/'colors.json'));assert metal[f]=={'S02':9,'T06':5,'T08':6}.get(row['key'],0)
  layer.check_terrain(s,f,full=f==752);visible=[o['四项天气源帧'] for o in caches if not o.hide_render];assert visible==([f] if f in [640,662,752] else [])
  if visible:assert all(o.hide_render for o in old)
  if f in [1200,1249,1298,1333,1377,1422,1498,1549,1593,1632]:
   for num,r in scene_info['traffic'].items():
    root=s.objects[r[2]];u=root.parent
    if root.hide_render or not u:continue
    p=u.matrix_world.translation
    if -770<p.x<-150 and -20.5<p.y<-9.5:
     tracks.setdefault(num,[]).append([f,round(p.x,4),round(p.y,4),round(p.z,4),round(u.rotation_euler.z,6)])
     assert abs(p.z-crossing.Z)<.022
     if f==1249:
      for a in root.children_recursive:
       if '.Axle_' in a.name and a.type=='MESH' and not a.hide_render:
        center=a.matrix_world.translation;z=center.z-a.dimensions.z*.5-crossing.Z;elevations.append(round(z,5))
  if f in [640,662,752]:snow[f]=visible
 say('WHEELS',len(elevations),min(elevations),max(elevations));assert len(names)==13 and len(tracks)>=6 and max(abs(i)for i in elevations)<.04
 wrong=[]
 for num,v in tracks.items():
  for a,b in zip(v,v[1:]):
   if a[1]!=b[1] and abs(b[1]-a[1])<135 and abs(b[2]-a[2])<.1 and math.cos(a[4])*(b[1]-a[1])<-.01:wrong.append([num,a,b])
 say('DIRECTION',len(wrong),wrong[:2]);assert not wrong
 info.update(cameras=cameras,enabled=metal,wheels=[len(elevations),min(elevations),max(elevations)],traffic=tracks,weather=snow)
 return info
if __name__=='__main__':
 guard();rec=read(Q4/'合并重开.json');assert sha(source)==rec['hash'] and read(Q4/'合并核对.json')['hash']==sha(O/'雪线巨拱_实装04.blend');say('VERIFIED SOURCE')
 if not dst.exists() and not tmp.exists():
  s=op.open_copy(source);say('ORIGINAL',runtime.audit(s));report={'in':rec['hash']};report['road']=crossing.setup(s);report['light']=op.setup(s)
  s['版本']='实装05 · 13 镜实拍光照审片';s['远山']='第 05 镜四层远山与四层低雾';s['风雪说明']='三帧雪场已保留，出片按镜头程序逐帧重算，驾驶舱另有风挡接触。';s['审片时间线']='主片 1–1632，第二镜以 120 帧重定时，第 13 镜为单独的 450 帧长镜。'
  s.render.filepath='//审片输出/镜头_';s.render.engine='CYCLES';s.cycles.device='GPU';s.render.resolution_x=2560;s.render.resolution_y=1440;s.render.resolution_percentage=100;s.render.pixel_aspect_x=s.render.pixel_aspect_y=1.;s.render.use_border=False;s.render.use_sequencer=False
  s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=94
  dump(D/'stage05-start.json',report);report['checks']=review(s);dump(D/'stage05-in.json',report);seek(s,752);guard();bpy.context.preferences.filepaths.save_version=0
  assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(tmp),compress=True,relative_remap=False);say('SAVED',tmp.stat().st_size)
 report=read(D/'stage05-in.json');assert report['in']==rec['hash'];candidate=dst if dst.exists()else tmp;s=op.open_copy(candidate);say('REOPENED');fresh=review(s)
 dump(D/'stage05-check.json',fresh);assert read(D/'stage05-check.json')==report['checks'];guard();assert sha(source)==rec['hash']
 if candidate==tmp:assert not dst.exists();tmp.rename(dst)
 report.update(file=dst.name,hash=sha(dst),size=dst.stat().st_size,reopened=True);dump(D/'stage05-ok.json',report);say('ASSEMBLY READY',dst.name)
