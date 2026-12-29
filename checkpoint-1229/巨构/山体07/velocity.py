import bpy,numpy as np,math,json,sys
from pathlib import Path
r=Path(__file__).parent;s=bpy.context.scene
snow=s.objects['SL06 · 世界风雪 R2'];m=snow.data;main=np.array(json.loads(snow['sl06_manifest'])['wind']);hz=main.copy();hz[2]=0;hz/=np.linalg.norm(hz)
def field(name):
 v=np.empty((len(m.vertices),3),np.float32);m.attributes[name].data.foreach_get('vector',v.ravel());return v
vel=field('sl_u');om=field('sl_v'); shifts=field('sl_flow');pos=np.empty_like(vel);m.vertices.foreach_get('co',pos.ravel());vec=shifts[2084:];clock=field('sl_clock')[2084:];ids=np.empty(len(m.vertices),'i');m.attributes['sl_shot'].data.foreach_get('value',ids);which=ids[2084:]==2;U=np.cross(main,[0.,0.,1.]);U/=np.linalg.norm(U);V=np.cross(main,U)
cam=next(c.camera for c in s.timeline_markers if c.frame==181);data={};fps=s.render.fps/s.render.fps_base
for f in [181,193,200,209,210,211,220,228,240]:
 s.frame_set(f);R=np.array(cam.matrix_world.to_3x3());forward=-R[:,2];right=R[:,0];up=R[:,1];dir=forward.copy();dir[2]=0;dir/=np.linalg.norm(dir);ang=np.degrees(np.arccos(np.clip(-hz@dir,-1,1)));active=which & (np.abs(clock[:,0]-f)<clock[:,1]);speeds=clock[active,2];gust,du,dv=shifts[f];ustream=vec[active]*(speeds+(46.-speeds)*gust)[:,None]+U*du+V*dv;wind=np.median(ustream,axis=0);rel=wind-vel[f];pr=np.array([right,up,-forward]);relative=pr@rel;alfa=np.degrees(np.arctan2(abs(relative[0]),relative[2]));data[f]=dict(fps=fps,eye=pos[f].tolist(),heading=forward.tolist(),main_angle=float(ang),velocity=vel[f].tolist(),lateral=float(vel[f]@right),spin=om[f].tolist(),wind=wind.tolist(),wind_cam=(pr@wind).tolist(),relative=relative.tolist(),relative_angle=alfa,depth_for_zero_x=float((relative[0]/-(om[f]@up))),max_position_err=float(np.linalg.norm(np.array(cam.matrix_world.translation)-pos[f])))
 print(f,round(ang,2),'camera',vel[f],round(float(vel[f]@right),2),'spin',om[f],'wind',wind.round(2),'relative',relative.round(2),'ang',round(alfa,1),'check',data[f]['max_position_err'],flush=True)
(r/'速度复核.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8');print('fps',fps,'delta',.5*(pos[211]-pos[209])*fps,flush=True)
