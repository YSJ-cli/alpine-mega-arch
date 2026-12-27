import bpy,math,json,hashlib
from pathlib import Path
from mathutils import Matrix, Quaternion
R=Path.cwd();D=bpy.data;C=bpy.context
P=Path('D:/alpine-mega-arch/outputs/Alpine_Transit_30s/trailer_r22')
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
H=read('D:/Snowline-Centre-8101583/review/HANDOFF_1K.json');A=read(H['source']['main']);T=read(H['source']['freight']);PLAN=read(R/'review/truck_plan.json');ORIG=read(Path(PLAN['root'])/PLAN['camera_table']);HOLD=read(R/'review/S02B_flight_receipt.json')
SAMPLES={'S01':78,'S02':31,'S02B':234,'S03':40,'S04':33,'S05':75,'S06':72}
def info():
 tracks={};shots={}
 for p in P.rglob('*audit.json'):
  d=read(p);assert d['passed']
  if 'shots' in d:
   for k,j in d['shots'].items():tracks[k]=(p,j['frames'],d['shutter'],j['lens_mm'])
  elif p.name.startswith('s01'):tracks['S01']=(p,d['camera']['samples'],d['shutter'],38.)
  else:tracks[p.name[:3].upper()]=(p,d['frames'],d['shutter'],d['camera'].get('lens_mm',30.85))
 for cut in A['cuts']:
  k=cut['shot'];first=cut['start']+1;last=first+cut['frames']-1;f=SAMPLES[k];sample=first+f-1
  if k=='S02B':
   p=Path(HOLD['source_blend']).parent/'review/evaluated.json';d=read(p);assert d['sha']==HOLD['sha256'] and d['fps']==30;rows=[]
   for q in d['frames'][:360]:
    m=Matrix(q['eye']);rows.append(dict(camera_location=list(m.translation),rotation_wxyz=list(m.to_quaternion()),lens_mm=17.8,src_frame=q['f']))
   shutter=.255;mm=17.8
  else:p,rows,shutter,mm=tracks[k]
  assert len(rows)==cut['frames']
  poses=[]
  for r in rows:
   src=next(r[n] for n in ['src_frame','source_frame','source'] if n in r)
   poses.append(dict(p=r['camera_location'],q=r.get('camera_rotation_wxyz',r['rotation_wxyz']),l=r.get('lens_mm',mm),src=src,focus=r.get('focus_m',10),stop=r.get('fstop',2.8),sx=0.,sy=0.))
  shots[k]=dict(shot=k,start=first,end=last,frame=sample,F=f,G=sample,source=poses[f-1]['src'],shutter=shutter,document=str(p),poses=poses,held=k=='S02B',dof=k=='S01',sw=51.5 if k=='S01' else 36.,clip=[.012 if k in ('S02B','S01') else .08,68000.])
 for seg in T['segments']:
  k='T'+seg['shot'];q=PLAN['shots'][k];original=ORIG[seg['shot']];rows=original['frames'];first=1081+seg['output_in'];last=1080+seg['output_out_exclusive'];f=q['F'];sample=first+f-1
  poses=[dict(p=r['p'],q=r['q'],l=r['l'],src=r['f'],focus=r['focus'],stop=r['stop'],sx=r['sx'],sy=r['sy']) for r in rows]
  assert len(poses)==last-first+1 and poses[f-1]['src']==q['source']
  shots[k]=dict(shot=k,start=first,end=last,frame=sample,F=f,G=q['G'],source=q['source'],shutter=.17,document=str(Path(PLAN['root'])/PLAN['camera_table']),poses=poses,held=False,dof=original['dof'],sw=rows[0]['sw'],clip=original['clip'])
 assert [b['start']-a['end'] for a,b in zip(shots.values(),list(shots.values())[1:])]==[1]*11
 return shots

def curves(obj):
 ad=getattr(obj,'animation_data',None);act=ad.action if ad else None
 if act:
  for l in act.layers:
   for st in l.strips:
    for bag in st.channelbags:
     yield from bag.fcurves

def camera_track(s,col,k,row):
 data=D.cameras.new(k+' | Camera gate');cam=D.objects.new(k+' | 拍摄机位',data);col.objects.link(cam)
 data.type='PERSP';data.sensor_fit='HORIZONTAL';data.sensor_width=row['sw'];data.clip_start=max(.005,row['clip'][0]);data.clip_end=row['clip'][1];data.dof.use_dof=bool(row['dof']);cam.rotation_mode='QUATERNION';data.display_size=.35
 last=None
 for f,pose in enumerate(row['poses'],row['start']):
  q=Quaternion(pose['q']).normalized()
  if last is not None and q.dot(last)<0:q.negate()
  last=q.copy();cam.location=pose['p'];cam.rotation_quaternion=q
  for field in ('location','rotation_quaternion'):cam.keyframe_insert(data_path=field,frame=f)
  data.lens=pose['l'];data.shift_x=pose['sx'];data.shift_y=pose['sy'];data.dof.focus_distance=pose['focus'];data.dof.aperture_fstop=pose['stop']
  for field in ('lens','shift_x','shift_y','dof.focus_distance','dof.aperture_fstop'):data.keyframe_insert(data_path=field,frame=f)
 for obj in (cam,data):
  for fc in curves(obj):
   for key in fc.keyframe_points:key.interpolation='LINEAR'
 return cam

def select_range(o,first,last):
 for t,v in ((0,True),(first-1,True),(first,False),(last,False),(last+1,True)):
  for field in ('hide_viewport','hide_render'):
   setattr(o,field,v);o.keyframe_insert(data_path=field,frame=t)

def cabin(s,col):
 p=Path(HOLD['source_blend']);assert hashlib.sha256(p.read_bytes()).hexdigest()==HOLD['sha256']
 with D.libraries.load(str(p),link=False) as (src,dst):
  names=[n for n in src.collections if n=='S02B | cockpit and flight only'];assert len(names)==1,src.collections[:8];dst.collections=names
 rig=dst.collections[0];s.collection.children.link(rig);original=next(o for o in rig.all_objects if o.type=='CAMERA' and o.name.startswith('P  /  Pilot'));plane=original.parent
 for o in (plane,original):
  for fc in curves(o):
   for point in fc.keyframe_points:
    left=point.handle_left.x;right=point.handle_right.x;point.co.x+=240;point.handle_left.x=left+240;point.handle_right.x=right+240
   fc.update()
 # A single local cockpit. Only the first 360 handoff samples are used by this camera.
 for c in list(rig.children):
  rig.children.unlink(c)
  proxy=D.objects.new('S02B | '+c.name,None);rig.objects.link(proxy);proxy.instance_type='COLLECTION';proxy.instance_collection=c;select_range(proxy,241,600)
 if plane.name not in s.objects:rig.objects.link(plane)
 if plane.parent and plane.parent.name not in s.objects:rig.objects.link(plane.parent)
 original.name='S02B | 舱内参考 · 停渲';return original

def build(s,shots):
 col=D.collections.new('00 | 分镜相机 · 12');s.collection.children.link(col);s.timeline_markers.clear();s.frame_start=1;s.frame_end=1632;s.render.fps=30;s.render.fps_base=1.
 for k,row in shots.items():
  cam=cabin(s,col) if k=='S02B' else camera_track(s,col,k,row)
  cam['shot_id']=k;cam['review_frame']=row['frame'];cam['timing_source']=row['document'];row['camera']=cam.name
  marker=s.timeline_markers.new(k+(' · HOLD' if row['held'] else ''),frame=row['start']);marker.camera=cam
  s['FRAME_'+k]=row['frame']
 return shots

