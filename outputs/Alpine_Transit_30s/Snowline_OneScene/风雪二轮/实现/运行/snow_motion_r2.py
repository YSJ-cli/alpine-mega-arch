"""Second pass: stable twist of entire trajectories around the existing wind axis."""
from pathlib import Path
import json, math, os, time
import numpy as np
import bpy
from mathutils import Vector

ROOT=Path(os.environ['RSCOPE']).resolve()
SHOT=int(os.environ['SNOW_SHOT'])
MODE=os.environ['SNOW_PHASE']
REPORT=ROOT/f'风雪实测_{SHOT:02d}_{MODE}.json'
LOG={'shot':SHOT,'stage':MODE,'gain':1.21,'wind_rule':'Rotate each original transverse orbit about its own unchanged axial component. Its derivative undergoes the same transform.'}

def publish():
    tmp=REPORT.with_suffix('.part')
    tmp.write_text(json.dumps(LOG,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8');tmp.replace(REPORT)

def unit(x):return x/np.maximum(1e-12,np.linalg.norm(x,axis=-1,keepdims=True))
def orth(axis):
    a=unit(np.asarray(axis,dtype=float).reshape(3));b=unit(np.cross(a,[0.,0.,1.]));return a,b,np.cross(a,b)

def rotate(axis,seed,p,v,anchor):
    a=unit(np.asarray(axis,dtype=float).reshape(3)); u=np.asarray(seed,dtype=float).reshape(-1,1)
    # A seeded azimuth remains constant along an orbit, including at shutter subframes.
    phase=math.tau*np.mod(u*17.61803398875+0.347,1.0)
    s=np.sin(phase)*1.21;c=np.cos(phase)*1.21
    def along(x):
        parallel=np.sum(x*a,axis=1,keepdims=True)*a
        return parallel+c*(x-parallel)+s*np.cross(a,x)
    return anchor+along(p-anchor),along(v)

def motion(base,axis,anchor,t,speed,seed):
    p,v=base(axis,anchor,t,speed,seed)
    pos,vel=rotate(axis,seed,p,v,anchor)
    if 'direction' not in LOG and len(anchor)>80:
        a,b,c=orth(axis); d0=[];d1=[];angles=[];times=[];mag=[];q=[]
        for dt in (-1/12,-1/24,0.,1/24,1/12):
            op,ov=base(axis,anchor,t+dt,speed,seed);np1,nv=rotate(axis,seed,op,ov,anchor)
            for arr,h in ((ov,d0),(nv,d1)):
                h.extend(np.degrees(np.arctan2(np.linalg.norm(np.cross(a,arr),axis=1),arr@a)).tolist())
            q.extend(np.arctan2(nv@b,nv@c).tolist());angles.append(unit(nv));mag.append(float(np.max(abs((ov-nv)@a))))
            times.append(float(dt))
        def summary(xx):return dict(mean=float(np.mean(xx)),p95=float(np.percentile(xx,95)),rms=float(np.sqrt(np.mean(np.square(xx)))))
        old=summary(d0);new=summary(d1); turn=np.degrees(np.arccos(np.clip((np.array(angles[1:])*np.array(angles[:-1])).sum(-1),-1,1)))
        LOG['direction']=dict(axis=a.tolist(),particles=len(anchor),same_sample_count=len(d0),step_seconds=times,previous_deg=old,current_deg=new,ratio={k:new[k]/old[k] for k in old},azimuth_octants=np.histogram(q,8,(-math.pi,math.pi))[0].tolist(),axial_velocity_max_error=max(mag),adjacent_turn_deg=summary(turn),max_turn=float(turn.max()),initial_directions=[w[:5].tolist() for w in angles])
        publish()
    return pos,vel

def grade(layer,seed,near=False):
    # Stable keys precede clipping. A particle keeps its size at the edge of frame.
    u=np.mod(np.asarray(seed,dtype=float).reshape(-1)*71.5278+0.113,1.0)
    if near: scale=1.07+0.44*u**1.8
    elif int(layer)==3:scale=.71+1.33*u**2.25
    else:scale=.50+1.32*u**1.9
    return scale[:,None]

def record_rows(rows,frame):
    if 'layers' in LOG:return
    LOG['reference_frame']=float(frame);LOG['layers']=[]
    for layer in range(4):
        ss=[r for r in rows if r[0]==layer and len(r[1])]
        if not ss:continue
        width=np.concatenate([np.linalg.norm(r[3],axis=1) for r in ss]);length=np.concatenate([np.linalg.norm(r[2],axis=1) for r in ss]);
        LOG['layers'].append(dict(layer=layer,count=len(width),near_burst=sum(len(r[1]) for r in ss if r[4]),half_width_world_p05_50_95=np.percentile(width,[5,50,95]).tolist(),half_length_world_p05_50_95=np.percentile(length,[5,50,95]).tolist()))
    publish()

def record_projected(widths):
    if 'projected' in LOG:return
    a=np.asarray(widths,dtype=float).reshape(-1);a=a[np.isfinite(a)&(a>0)]
    if len(a):LOG['projected']=dict(visible=len(a),width_px_p05_p10_p50_p90_p95_p99=np.percentile(a,[5,10,50,90,95,99]).tolist(),fine_under_half_px=int(np.sum(a<.5)),coarse_over_two_px=int(np.sum(a>2)))
    publish()
def garment_flurry(scene,vertices,bvh,axis,material,frame,base):
    # Free stream around measured clothing. Use the real mesh for sight lines and intersections.
    cloud=np.asarray(vertices,dtype=np.float64).reshape(-1,3)
    lo,hi=np.percentile(cloud,[.4,99.6],axis=0);center=(lo+hi)*.5
    h=float((hi-lo).max());cam=np.array(scene.camera.matrix_world.translation,dtype=float)
    a,b,c=orth(axis);camdist=float(np.linalg.norm(center-cam));view=unit(center-cam)
    if not .025<h<90 or not camdist>.02:
        LOG['garment']=dict(available=False,dimensions=(hi-lo).tolist(),distance=camdist);publish();return
    # Fill an elongated volume in world space. End caps fade before wrap, with no camera-facing cards.
    n=1720;rg=np.random.default_rng(476203);raw=rg.random((n,9));orig=raw[:,0];drift=(2.05+1.8*raw[:,1]);seed=raw[:,2]
    span=h*1.82; oy=(raw[:,3]-.5)*1.32*h; oz=(raw[:,4]-.5)*1.57*h
    anchor=center+oy[:,None]*b+oz[:,None]*c
    def coordinates(f):
        seconds=(f-78.)/24.;phase=np.mod(orig+drift*seconds/span,1.)
        positions=anchor+span*(phase-.5)[:,None]*a
        # Use the identical orbit for airborne snow and for the impact probes.
        p,v=motion(base,a,anchor,seconds,drift,seed)
        p=positions+(p-anchor)*min(1.,h/1.6)
        u=unit(v);right=unit(np.cross(u,unit(p-cam))); edge=np.clip(np.minimum(phase,1.-phase)*11,0,1)
        edge=edge*edge*(3.-2.*edge)
        w=(.00034+.00176*raw[:,6]**2.05)*h*edge
        length=(.003+.0115*raw[:,7]**1.45)*h*edge
        return p,u*length[:,None],right*w[:,None]
    p,L,W=coordinates(float(frame));valid=np.ones(n,dtype=bool);hidden=0;front=0;over=0;free=0;clashed=0;inside=0
    cam_right=np.array(scene.camera.matrix_world.to_3x3().col[0]);cam_up=np.array(scene.camera.matrix_world.to_3x3().col[1]);
    for i in range(n):
        s=Vector(p[i]-L[i]);t=Vector(L[i]*2);rr=t.length
        if rr<1e-7 or bvh.ray_cast(s,t.normalized(),rr)[0] is not None:
            valid[i]=False;clashed+=1;continue
        # Reject particles embedded in the closed garment and retain true foreground/background depth.
        hit,norm,idx,dist=bvh.find_nearest(Vector(p[i]),h*.14)
        if hit is not None and (Vector(p[i])-hit).dot(norm)<0 and dist<h*.052:
            valid[i]=False;inside+=1;continue
        ray=Vector(p[i]-cam);z=ray.length
        contact=bvh.ray_cast(Vector(cam),ray.normalized(),max(z,camdist)+h*1.75)
        if contact[0] is None:free+=1
        elif contact[-1]<z:hidden+=1
        else:over+=1
        if z<camdist:front+=1
    ids=np.flatnonzero(valid);N=len(ids)
    def mesh_positions(p,L,W):
        p=p[ids];L=L[ids];W=W[ids]
        return np.stack((p-L*.98-W*.56,p-L*.72+W*.72,p+L*.64+W,p+L+W*.04,p+L*.56-W*.87,p-L*.42-W),axis=1).reshape(-1,3)
    coords=mesh_positions(p,L,W);faces=np.arange(N*6).reshape(-1,6)
    me=bpy.data.meshes.new('Snow • garment wake');me.from_pydata(coords.tolist(),[],faces.tolist());me.materials.append(material);me.update()
    obj=bpy.data.objects.new('Snow • garment wake',me);scene.collection.objects.link(obj)
    if hasattr(obj,'use_motion_blur'):obj.use_motion_blur=False
    def advance(sc,*unused):
        if sc!=scene or me.name not in bpy.data.meshes:return
        a1=mesh_positions(*coordinates(sc.frame_current_final)).astype('f').ravel();me.vertices.foreach_set('co',a1);me.update()
    bpy.app.handlers.frame_change_pre.append(advance)
    xyz=cloud-center; screen=np.stack([xyz@cam_right,xyz@cam_up],axis=-1);ext=np.percentile(np.abs(screen),99.5,axis=0)
    local=np.stack([(p[ids]-center)@cam_right,(p[ids]-center)@cam_up],axis=-1);isclose=np.all(abs(local)<ext+.13*h,axis=1)
    LOG['garment']=dict(available=True,vertices=len(cloud),dimensions=(hi-lo).tolist(),distance=camdist,airborne=int(N),around_silhouette=int(isclose.sum()),camera_side=front,far_side=int(N-front),crossing_rejected=clashed,embedded_rejected=inside,front_of_cloth=over,occluded_by_cloth=hidden,clear_rays=free,width_median=float(np.median(np.linalg.norm(W[ids],axis=1)*2)),geometry='BVH garment intersection and camera visibility rays, with normal depth testing')
    publish()
