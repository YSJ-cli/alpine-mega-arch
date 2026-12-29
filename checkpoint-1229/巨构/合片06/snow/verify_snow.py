import bpy,sys,importlib.util,time,json,math
from pathlib import Path
import numpy as np
sys.stdout.reconfigure(encoding='utf-8');sys.dont_write_bytecode=True
home=Path(__file__).parent
spec=importlib.util.spec_from_file_location('snow',home/'patch.py');p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
s=bpy.context.scene;t=time.time();before=(s.frame_current,s.camera,s.world,len(bpy.app.handlers.frame_change_post),len(bpy.app.handlers.frame_change_pre))
res=p.apply(s);print(json.dumps(res,ensure_ascii=False),time.time()-t,flush=True);assert p.apply(s)==res
assert (s.frame_current,s.camera,s.world,len(bpy.app.handlers.frame_change_post),len(bpy.app.handlers.frame_change_pre))==before
ob=s.objects[p.NAME];assert ob.parent is None
from mathutils import Vector
path=p.paths(s);seen={};rays=[];metrics=[];tracks={};speeds={}
keys=[619,646,672,709,736,762,811,856,900,961,1006,1050,1101,1130,1159,1208,1249,1290,1334,1356,1377,1430,1486,1541,1590,1606,1621]
def sample(f):
 s.frame_set(f);dg=bpy.context.evaluated_depsgraph_get();me=ob.evaluated_get(dg).data
 cam=s.camera;mat=cam.matrix_world;eye=np.array(mat.translation);R=np.array(mat.to_quaternion().to_matrix());fl=cam.data.lens/cam.data.sensor_width*2560
 err=float(np.linalg.norm(path[0][f]-eye));rot_err=float(np.max(abs(path[1][f]-R)))
 assert all(s.objects[k].hide_render and s.objects[k].hide_viewport and not s.objects[k].visible_camera for k in p.OLD)
 def stream(key):
  a=me.attributes[key];vec=a.data_type=='FLOAT_VECTOR';out=np.empty((len(a.data),3) if vec else len(a.data),'f' if vec or a.data_type=='FLOAT' else 'i');a.data.foreach_get('vector' if vec else 'value',out.ravel());return out
 co=stream('position').astype(float);center=co.reshape(-1,4,3).mean(1);ids=stream('sl_id')[::4];layers=stream('sl_layer')[::4];alpha=stream('sl_alpha')[::4]
 assert np.allclose(abs(stream('sl_uv')[:4,:2]),1) and np.all(np.isfinite(co)) and len(np.unique(ids))==len(ids)
 def project(a):
  local=(a-eye)@R;z=-local[...,2];return local[...,:2]*[fl,-fl]/z[...,None]+[1280,720],z
 uv,z=project(center);corners,_=project(co.reshape(-1,4,3));uv4=stream('sl_uv').reshape(-1,4,3);delta=(corners*uv4[:,:,:1]).sum(1)*.5;delta2=(corners*uv4[:,:,1:2]).sum(1)*.5;L=np.linalg.norm(delta,axis=1);W=np.linalg.norm(delta2,axis=1)
 mask=(z>0)&(uv[:,0]>0)&(uv[:,1]>0)&(uv[:,0]<2560)&(uv[:,1]<1440)&(alpha>.06)
 near=float(np.linalg.norm(co-eye,axis=1).min());angle=np.degrees(np.arctan2(delta[:,1],delta[:,0]))
 def qt(a):return np.percentile(a,[10,50,90]).round(3).tolist() if len(a) else []
 stat=dict(frame=f,visible=int(mask.sum()),layers=np.bincount(layers[mask],minlength=6).tolist(),min_gap=round(near,4),length=qt(L[mask]),width=qt(W[mask]),alpha=qt(alpha[mask]),angle=qt(angle[mask]),eye_error=round(err,5),rot_error=round(rot_err,6))
 stat['tilt_deg']=qt((angle[mask]+90)%180-90)
 stat['elongated_fraction']=float(round(np.mean(L[mask]>W[mask]*2.5),4))
 stat['max_length']=float(round(L[mask].max(),2))
 if f<=180:
  h,hd=project(np.array([-1233.16235,-652.89471,407.81418]));stat['hood_overlap']=int(np.sum(mask&(z<hd)&(np.linalg.norm(uv-h,axis=1)<.24*fl/hd+.5*L)))
 if f in (193,210,228):
  ix=np.flatnonzero(mask&(layers==0)&(z>365)&(uv[:,0]>1150)&(uv[:,0]<1900)&(uv[:,1]>320)&(uv[:,1]<1120))
  for k in ix[::max(1,len(ix)//6)][:7]:
   ray=Vector(center[k]-eye);hit=s.ray_cast(dg,Vector(eye),ray.normalized(),distance=ray.length-.5)
   rays.append([f,int(ids[k]),round(ray.length,2),getattr(hit[4],'name',None),round((hit[1]-Vector(eye)).length,2) if hit[0] else None])
 if f in (193,210,228,194,211,229):
  seen[f]={int(ids[k]):[int(layers[k]),center[k].round(6).tolist(),uv[k].round(3).tolist(),round(float(z[k]),3),round(float(angle[k]),2),round(float(L[k]),3)] for k in np.where(mask)[0]}
 print(json.dumps(stat),flush=True);return stat
for f in [193,194,210,211,228,229,37,90,144,313,420,528,1723,1858,1992,640,662,752]+keys:
 metrics.append(sample(f))
 if f==229:
  common=sorted(set(seen[193])&set(seen[210])&set(seen[228]));print('COMMON',len(common),'OCCLUSION',rays,flush=True)
  for j in (0,1,2,3):
   same=[k for k in common if seen[193][k][0]==j]
   if j==0 and 16868 in same:same=[16868]+same
   if same:tracks[j]={k:[seen[f][k] for f in (193,210,228)] for k in same[:3]}
  for t0 in (193,210,228):
   ids=sorted(set(seen[t0])&set(seen[t0+1]));speeds[t0]=[round(float(np.median([np.linalg.norm(np.subtract(seen[t0+1][k][2],seen[t0][k][2])) for k in ids if seen[t0][k][0]==j])),2) for j in (0,1,2,3)]
  (home/'s02_tracks.json').write_text(json.dumps(dict(common=len(common),rays=rays,tracks=tracks,speeds=speeds),ensure_ascii=False,indent=2),encoding='utf8')
snap=seen[210]; assert sample(210)==metrics[2] and snap==seen[210]
print('motion blur flags',getattr(ob,'use_motion_blur','n/a'),getattr(ob.cycles,'use_motion_blur','n/a'),ob.visible_transmission,ob.visible_shadow,flush=True)
assert max(r['eye_error'] for r in metrics)<.01 and max(r['rot_error'] for r in metrics)<.001
assert all(r['min_gap']>13 for r in metrics if 241<=r['frame']<=600 or r['frame']>=1633)
assert all(not r.get('hood_overlap') for r in metrics)
assert all(r['visible']>100 for r in metrics)
assert len(common)>1000 and sum(row[3]!=None for row in rays)>=10
(home/'metrics.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=1),encoding='utf8')
print('PASS',time.time()-t)
