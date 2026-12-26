"""S03 abyss and Raptor. Default/check is an isolated CPU geometry audit, with no render.
After a successful check, explicit keys or render performs the corresponding OPTIX pass.
"""
import bisect
import ctypes
import hashlib
import heapq
import itertools
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode=True
SCRIPT=Path(__file__).resolve()
ROOT=SCRIPT.parents[1]
TMP=ROOT/'.tmp_s03_clay'
BASE=ROOT/'outputs/Alpine_Transit_30s'
MASTER=BASE/'MX_assets_r22_1_master_30fps.blend'
RAPTOR=BASE/'MX_f22_raptor_clay.blend'
F22_SHA='fe951ee562adbec98012a03b4e8c0daa624b0202d3c15e4ce3ec964bde3041a9'
R22=BASE/'trailer_r22'
OUT=R22/'s03_3s_clay_preview'
AUDIT=OUT/'s03_3s_clay_geometry_audit.json'
KEYS=(1,30,35,36,38,44,59,85)
BLENDER=Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
REDIRECT=('TEMP TMP TMPDIR HOME USERPROFILE APPDATA LOCALAPPDATA XDG_CACHE_HOME XDG_CONFIG_HOME '
          'XDG_DATA_HOME XDG_STATE_HOME BLENDER_USER_RESOURCES BLENDER_USER_CONFIG BLENDER_USER_DATAFILES '
          'BLENDER_USER_SCRIPTS BLENDER_USER_EXTENSIONS BLENDER_USER_CACHE OPTIX_CACHE_PATH CUDA_CACHE_PATH '
          'OIIO_CACHE_PATH PYTHONPYCACHEPREFIX NUMBA_CACHE_DIR __GL_SHADER_DISK_CACHE_PATH').split()
CPU_ENV=dict(CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='-1',ROCR_VISIBLE_DEVICES='-1',
             ONEAPI_DEVICE_SELECTOR='*:cpu',OIDN_DEFAULT_DEVICE='CPU',CUDA_CACHE_DISABLE='1')


def log(*args): print(*args,flush=True)
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))


def dump(p,data):
    assert p.resolve()==p and p.parent in (TMP,OUT) and p.suffix=='.json'
    p.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')


def fingerprint(p):
    s=p.stat()
    with p.open('rb') as f: sha=hashlib.file_digest(f,'sha256').hexdigest()
    return dict(sha256=sha,bytes=s.st_size,mtime_ns=s.st_mtime_ns)


def protect():
    refs=read(R22/'r22_1_protected.json')['before']
    assert len(refs)==17
    refs[str(MASTER)]=read(R22/'r22_1_s04_audit.json')['master_fingerprint']
    refs[str(RAPTOR)]=None
    for name in ('r22_pipeline.py','render_trailer_r22.py','build_r22_master.py','scout_s04_3s_clay.py'):
        refs[str(ROOT/'work'/name)]=None
    measured={}
    for name,ref in refs.items():
        p=Path(name)
        assert p.resolve()==p and p.parent in (BASE,ROOT/'work')
        measured[name]=fingerprint(p)
        assert ref is None or ref==measured[name],name
    assert len(measured)==23 and measured[str(RAPTOR)]['sha256']==F22_SHA
    return measured


def isolate(mode):
    assert ROOT==Path('D:/alpine-mega-arch') and ROOT.resolve()==ROOT
    assert TMP.resolve()==TMP and not TMP.is_symlink() and not TMP.is_junction()
    assert OUT.resolve()==OUT and not OUT.is_symlink() and not OUT.is_junction()
    assert ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x4000)
    if mode=='check' and TMP.exists():
        # Never clean a render staging area or unrelated content on a later audit.
        if not (TMP/'.s03_audit').is_file() or (TMP/'frames720').exists():
            raise RuntimeError('Preserve existing staging directory before check: '+str(TMP))
    TMP.mkdir(exist_ok=True)
    if mode=='check': (TMP/'.s03_audit').touch()
    for k in REDIRECT:
        p=TMP if k in ('TEMP','TMP','TMPDIR') else TMP/k
        assert p.resolve()==p
        p.mkdir(exist_ok=True)
        os.environ[k]=str(p)
    os.environ.update(CPU_ENV)
    os.environ.update(HOMEDRIVE='D:',HOMEPATH=str(TMP)[2:],PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',
                      PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='4',
                      OIDN_NUM_THREADS='4',NUMEXPR_NUM_THREADS='1',__GL_SHADER_DISK_CACHE='0')
    if mode in ('keys','render'):
        os.environ.pop('CUDA_VISIBLE_DEVICES',None)
        os.environ['CUDA_CACHE_DISABLE']='0'


def launch(mode):
    cmd=[BLENDER,'-b','--factory-startup','--offline-mode','--disable-autoexec','--disable-crash-handler',
         '--disable-abort-handler','--python-exit-code','9','--threads','4',MASTER,'-P',SCRIPT,'--',mode]
    if mode=='check':
        assert all(os.environ[k]==v for k,v in CPU_ENV.items())
    else:
        assert mode in ('keys','render')
        cmd+=['--cycles-device','OPTIX']
    flags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW
    with (TMP/(mode+'.log')).open('wb') as out:
        result=subprocess.run(cmd,cwd=TMP,creationflags=flags,stdout=out,stderr=subprocess.STDOUT)
    tail=(TMP/(mode+'.log')).read_text(encoding='utf8',errors='replace')[-3500:]
    log(tail)
    result.check_returncode()
    return list(map(str,cmd))


def main(mode):
    if mode not in ('check','keys','render'): raise SystemExit('Expected check, keys or render')
    isolate(mode)
    before=protect()
    script=fingerprint(SCRIPT)
    if mode=='check':
        initial=TMP/'initial.json'
        if initial.exists(): assert before==read(initial)
        compile_cmd=[sys.executable,'-B','-m','py_compile',str(SCRIPT)]
        compiler=subprocess.run(compile_cmd,cwd=TMP,check=True,creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS |
                                subprocess.CREATE_NO_WINDOW)
        log('CPU audit, protected files',len(before),'compile exit',compiler.returncode)
    else:
        ref=read(AUDIT)
        assert ref['passed'] and ref['script']==script and ref['protected']['after']==before
    cmd=launch(mode)
    after=protect()
    assert before==after and fingerprint(SCRIPT)==script
    if mode!='check':
        log(mode,'complete, protected files unchanged:',len(after))
        return
    data=read(TMP/'geometry.json')
    data.update(script=script,blender_command=cmd,py_compile=dict(command=compile_cmd,exit_code=compiler.returncode),
                protected=dict(before=before,after=after,count=len(after),required=21,unchanged=before==after),
                gpu_used=False,rendered_frames=0,keys_executed=False,render_executed=False)
    assert TMP.resolve()==Path(r'D:\alpine-mega-arch\.tmp_s03_clay') and (TMP/'.s03_audit').is_file()
    assert not TMP.is_symlink() and not TMP.is_junction() and not (TMP/'frames720').exists()
    shutil.rmtree(Path(r'D:\alpine-mega-arch\.tmp_s03_clay'))
    assert not TMP.exists()
    data['tmp_cleaned']=not TMP.exists()
    data['gates'].update(syntax=compiler.returncode==0,protection_cleanup=before==after and data['tmp_cleaned'])
    data['passed']=all(data['gates'].values())
    assert data['passed'] and len(data['gates'])==6
    OUT.mkdir(exist_ok=True)
    dump(AUDIT,data)
    log('Verified',AUDIT,AUDIT.stat().st_size,'bytes')


if 'bpy' in sys.modules:
    import bpy
    import numpy as np
    from mathutils import Vector as V, Quaternion as Q
    from mathutils.bvhtree import BVHTree
    C,D=bpy.context,bpy.data
    S=C.scene
    X,Y,Z=(V(v) for v in ((1,0,0),(0,1,0),(0,0,1)))
    sys.path.insert(0,str(ROOT/'work'))
    assert bpy.app.background and Path(D.filepath)==MASTER and Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    assert ctypes.windll.kernel32.GetPriorityClass(ctypes.c_void_p(-1))==0x4000
    assert all(Path(os.environ[k]).resolve().is_relative_to(TMP) for k in REDIRECT)
    C.preferences.filepaths.use_auto_save_temporary_files=False
    C.preferences.filepaths.temporary_directory=str(TMP)



# Continuous delivery index i (zero-based). A source shutter offset is in Blender frames.
N,FPS,FIRST,LAST,SHUTTER=90,30,230,320,.28
STEP=(LAST-FIRST)/(N-1)
EDGES=(-SHUTTER/2,0.,SHUTTER/2)
P0=(-267.16,-547.98,23.)
P29=(-258.84,-532.02,7.)
P41=(-257.,-528.,7.)
P89=(-245.,-496.,12.)
P36=(-251.,-516.,28.)
VELOCITY=(409.326520,286.613515,-17.449748)
PATH=((0,P0),(29,P29),(41,P41),(89,P89))
ANGLES=((0,64.,28.40,-.15),(29,62.50,30.50,0.),(32,61.80,40.,.30),(34,62.80,48.,.60),
        (36,63.60,52.,.80),(38,55.,40.,-.40),(40,50.,27.,-1.),(42,46.,14.,-1.30),
        (44,43.50,7.,-1.60),(48,41.50,3.,-1.80),(53,39.,2.20,-2.),(58,36.50,1.20,-2.),
        (60,35.50,1.,-2.),(64,31.,1.20,-2.),(70,27.,2.,-1.70),(78,22.50,4.50,-1.50),(89,21.,2.80,-2.))
LENSES=((0,18.5),(29,18.5),(31,17.2),(36,15.5),(38,18.5),(41,21.5),(48,24.),(60,23.),(89,22.))
FREQ=(10.7,16.3,22.9)
WEIGHTS=(.52,.31,.17)
SHIFT=(.24,.20,.015)
TURN=(.95,.65,1.50)
PHASES=(-1.88,1.54,-.96,0.,0.,0.)
LEAD=(-.68,-.64,.51,0.,0.,0.)
rad=math.radians


def source(i): return FIRST+(LAST-FIRST)*i/(N-1)


def smooth(u):
    u=min(1.,max(0.,u))
    return u**3*(10+u*(-15+6*u))


def pchip(points):
    # Scalar PCHIP with weighted harmonic interior slopes and one-sided limited ends.
    x,y=zip(*points)
    h=[b-a for a,b in zip(x,x[1:])]
    d=[(b-a)/s for a,b,s in zip(y,y[1:],h)]
    def end(a,b,u,v):
        t=((2*a+b)*u-a*v)/(a+b)
        if t*u<=0: return 0.
        return 3*u if u*v<0 and abs(t)>3*abs(u) else t
    m=[end(h[0],h[1],d[0],d[1])]
    for a,b,u,v in zip(h,h[1:],d,d[1:]):
        m.append(3*(a+b)/((2*b+a)/u+(b+2*a)/v) if u*v>0 else 0.)
    m.append(end(h[-1],h[-2],d[-1],d[-2]))
    def interpolate(i):
        k=max(0,min(len(h)-1,bisect.bisect_right(x,i)-1))
        u=min(1.,max(0.,(i-x[k])/h[k]))
        return y[k]+(y[k+1]-y[k])*u*u*(3-2*u)+h[k]*u*(1-u)*((1-u)*m[k]-u*m[k+1])
    return interpolate


yaw,pitch,roll=[pchip([(row[0],row[j]) for row in ANGLES]) for j in (1,2,3)]
lens=pchip(LENSES)


def envelope(t):
    if t<.88: return .04+.02*smooth(t/.88)
    if t<1.2: return .06+.94*smooth((t-.88)/.32)
    if t<1.3: return math.exp(-(t-1.2)/.075)
    if t<2.2: return math.exp(-.10/.075-(t-1.30)/.24)
    return math.exp(-.10/.075-.90/.24-(t-2.20)/.12)


def wave(phase,t):
    return sum(w*math.sin(math.tau*f*(t-1.20)+math.pi/2+phase) for f,w in zip(FREQ,WEIGHTS))


def pose(i):
    k=0 if i<=29 else 1 if i<=41 else 2
    (a,p),(b,q)=PATH[k:k+2]
    base=V(p).lerp(V(q),smooth((i-a)/(b-a)))
    y,h,r=map(rad,(yaw(i),pitch(i),roll(i)))
    forward=V((math.cos(h)*math.cos(y),math.cos(h)*math.sin(y),math.sin(h)))
    base_q=forward.to_track_quat('-Z','Y') @ Q(Z,r)
    t=i/FPS; e=envelope(t)
    # Fade the translation phase lead through the whip. The angular impulse stays phase-locked.
    phases=[p+d*(1-smooth((i-31)/4)) for p,d in zip(PHASES,LEAD)]
    dx,dy,dz,rx,ry,rz=[a*e*wave(phase,t) for a,phase in zip(SHIFT+TURN,phases)]
    dq=Q(X,rad(rx)) @ Q(Y,rad(ry)) @ Q(Z,rad(rz))
    point=base+base_q @ V((dx,dy,-dz))
    angle=math.degrees(2*math.atan2(math.hypot(*dq[1:]),abs(dq.w)))
    shock=dict(envelope=e,right_up_forward_m=[dx,dy,dz],xyz_deg=[rx,ry,rz],angle_deg=angle)
    return point,(base_q @ dq).normalized(),base,base_q,shock


# Incoming tangent and circular pull-out. Parameterize by arc length in metres.
JOIN=33.84
ARC_FRAMES=3.80
IN_YAW,IN_DIVE=5.,50.
BANK=-6.


def straight(i):
    return np.array(P36)+np.array(VELOCITY)*((i-36)/FPS)


class Approach:
    def __init__(self):
        self.speed=math.hypot(*VELOCITY)
        self.w=np.array(VELOCITY)/self.speed
        y,p=rad(IN_YAW),rad(IN_DIVE)
        self.head=np.array([math.cos(y)*math.cos(p),math.sin(y)*math.cos(p),-math.sin(p)])
        self.turn=math.acos(self.head @ self.w)
        self.u=(self.head-self.w*math.cos(self.turn))/math.sin(self.turn)
        self.radius=self.speed*ARC_FRAMES/(FPS*self.turn)
        self.join=straight(JOIN)
        self.final_q=(Q(Z,rad(35)) @ Q(Y,rad(2)) @ Q(X,rad(BANK))).normalized()

    def path(self,i):
        if i>=JOIN: return straight(i),self.w,self.final_q.copy()
        s=(JOIN-i)*self.speed/FPS
        a=min(self.turn,s/self.radius)
        tangent=math.cos(a)*self.w+math.sin(a)*self.u
        p=self.join-self.radius*(math.sin(a)*self.w+(1-math.cos(a))*self.u)
        p-=max(0.,s-self.turn*self.radius)*tangent
        yaw0=math.atan2(tangent[1],tangent[0]); dive=math.asin(-tangent[2])
        return p,tangent,(Q(Z,yaw0) @ Q(Y,dive) @ Q(X,rad(BANK))).normalized()


OLD=('Atlas','Atlas_Freight','Kestrel.0','Kestrel.1','Kestrel.2','Pika','Pika_Service','Tern')
GEOMETRY={'MESH','CURVE','FONT','SURFACE'}
CORNICE='Foreground nunatak · cornice'
CLOUDS={'R18.2 / Valley bank':((60,-460,-190),(560,-40,44.6)),
        'R18.2 / Valley filaments':((60,-520,-130),(420,-140,34.8))}


def weather(o):
    mat=o.active_material
    return (o.type in ('VOLUME','LIGHT') or 'Pelting ' in o.name or o.get('r22_atmosphere') or
            o.name.startswith(('R21 / OTS Ridge Spindrift','Vapour trail','Crystalline wake','Kestrel_R18_','Atlas_R18_')) or
            any(c.name.startswith(('07 ','24 ','26 ','44 ','55 ','67 ','96 ','R18 /','R20 /')) for c in o.users_collection) or
            mat and mat.name.startswith(('trail','Soft-focus flake','Aircraft ice crystals','MX / wind ','cloud',
                                        'Blowing snow /','Ice / SnowBanner','Ice / Entrained ice')))


def hide(objects):
    for o in objects:
        for k in ('hide_render','hide_viewport'):
            o.driver_remove(k); setattr(o,k,True)


def remove_weather():
    ridge=D.collections['R21 / OTS Foreground Ridge']
    ridge.hide_render=ridge.hide_viewport=True
    hide([o for o in S.objects if weather(o)])
    C.view_layer.update()
    assert not D.objects[CORNICE].hide_render


def seek(f): S.frame_set(math.floor(f),subframe=f-math.floor(f))


def scene_setup():
    S.timeline_markers.clear()
    S.compositing_node_group=None
    r=S.render
    r.threads_mode='FIXED'; r.threads=4
    r.fps,r.fps_base=FPS,1.
    r.resolution_x,r.resolution_y,r.resolution_percentage=1280,720,100
    r.pixel_aspect_x=r.pixel_aspect_y=1.
    r.use_border=False
    r.use_motion_blur=True; r.motion_blur_shutter=SHUTTER
    timing=S.cycles if hasattr(S.cycles,'motion_blur_position') else r
    timing.motion_blur_position='CENTER'
    S.frame_start,S.frame_end=FIRST,LAST
    cam=D.objects.new('S03 / abyss',D.cameras.new('S03 / 36mm gate'))
    S.collection.objects.link(cam); S.camera=cam
    cam.rotation_mode='QUATERNION'
    d=cam.data; d.sensor_fit='HORIZONTAL'; d.sensor_width=36.
    d.clip_start=.08; d.clip_end=68000.; d.shift_x=d.shift_y=0.; d.dof.use_dof=False
    seek(source(36))
    return cam


def world_points(m,pts):
    a=np.asarray(m,dtype=float)
    return pts @ a[:3,:3].T+a[:3,3]


def bounds(pts): return np.stack((pts.min(axis=0),pts.max(axis=0)))


def cloud_boxes():
    # Preserve both the requested world AABB and the tighter, rotated grid box. No density claim.
    graph=C.evaluated_depsgraph_get(); boxes={}
    for key,expected in CLOUDS.items():
        obj=D.objects[key].evaluated_get(graph)
        m=np.array(obj.matrix_world); local=np.array(obj.bound_box)
        box=bounds(world_points(m,local))
        assert obj.type=='VOLUME' and np.max(np.abs(box-np.array(expected)))<.01
        boxes[key]=dict(aabb_world_m=box.tolist(),local_box=bounds(local).tolist(),matrix_world=m.tolist())
    return boxes


def slab_interval(box,p,v):
    a,b=(np.asarray(box)-p)/v
    start=float(np.minimum(a,b).max()); end=float(np.maximum(a,b).min())
    assert start<end
    return [36+start*FPS,36+end*FPS]


def cloud_audit(boxes):
    for name,b in boxes.items():
        i,j=slab_interval(b['aabb_world_m'],np.asarray(P36),np.asarray(VELOCITY))
        m=np.linalg.inv(b['matrix_world'])
        a,c=slab_interval(b['local_box'],world_points(m,np.array(P36)),m[:3,:3]@VELOCITY)
        b.update(entry_i=i,exit_i=j,entry_time_s=i/FPS,entry_src=source(i),inside_i84=i<=84<=j,
                 rotated_box_interval_i=[a,c],rotated_box_inside_i84=a<=84<=c)
    bank=boxes['R18.2 / Valley bank']
    assert abs(bank['entry_i']-58.79)<.03 and bank['inside_i84']
    return dict(volumes=boxes,entry_i=bank['entry_i'],entry_time_s=bank['entry_time_s'],hide_from_i=84,
                convention='World AABB trigger and a per-exposure visibility holdout. Volumes are disabled in clay. '
                           'The rotated grid box and sampled volume density are different from the world AABB. '
                           'No VDB density or light transmittance inferred.')


def rejected_straights():
    graph=C.evaluated_depsgraph_get()
    o=D.objects[CORNICE].evaluated_get(graph)
    assert np.allclose(np.array(o.matrix_world),np.eye(4)) and not o.hide_render
    results=[]
    for shift in ((0,0,0),(0,0,4),(5,-5,4)):
        p=V(straight(0)+shift); v=V(VELOCITY).normalized()
        h,enter,_,_=o.ray_cast(p,v,distance=1500,depsgraph=graph)
        k,leave,_,_=o.ray_cast(V(straight(89)+shift),-v,distance=1500,depsgraph=graph)
        assert h and k
        first,last=[(q-p).length*FPS/math.hypot(*VELOCITY) for q in (enter,leave)]
        depths=[]
        for j in range(math.ceil(first*64),math.floor(last*64)+1):
            pt=V(straight(j/64)+shift); ok,near,_,_=o.closest_point_on_mesh(pt,depsgraph=graph)
            assert ok
            depths.append(((pt-near).length,j/64))
        d,i=max(depths)
        results.append(dict(offset_m=shift,object=o.name,intersects=True,entry_i=first,exit_i=last,
                            entry_point=list(enter),exit_point=list(leave),deepest_center_m=d,deepest_i=i,
                            depth_method='BVH distance to nearest face between ray crossings, 1/64 frame'))
    assert abs(results[0]['entry_i']-16.75486)<.01 and results[0]['deepest_center_m']>43
    log('Rejected straight lines',results)
    return results


def append_jet():
    before=set(D.objects)
    with D.libraries.load(str(RAPTOR),link=False) as (src,dst):
        assert 'F22 / Raptor Clay' in src.collections
        dst.collections=['F22 / Raptor Clay']
    col=dst.collections[0]; S.collection.children.link(col)
    root=D.objects['F22_Raptor_Root']
    all_parts=set(root.children_recursive)
    assert set(D.objects)-before==set(col.all_objects)==all_parts|{root}
    assert not root.parent and not root.constraints and not root.animation_data
    assert all(o.type=='MESH' and not o.get('r22_atmosphere') and not o.hide_render for o in all_parts)
    assert root['axis_convention']=='+X nose / +Y port / +Z up'
    root.rotation_mode='QUATERNION'; root.scale=(.70,.70,.70)
    C.view_layer.update(); graph=C.evaluated_depsgraph_get()
    assert np.max(np.abs(np.asarray(root.evaluated_get(graph).matrix_world)-np.diag([.7,.7,.7,1])))<1e-6
    coords=[]; tris=[]; offset=0
    for part in sorted(all_parts,key=lambda o:o.name):
        o=part.evaluated_get(graph); me=o.data
        xyz=np.empty(3*len(me.vertices),np.float32); me.vertices.foreach_get('co',xyz)
        coords.append(world_points(o.matrix_world,xyz.reshape(-1,3)))
        me.calc_loop_triangles()
        indices=np.empty(3*len(me.loop_triangles),np.int32); me.loop_triangles.foreach_get('vertices',indices)
        tris.append(indices.reshape(-1,3)+offset); offset+=len(me.vertices)
    pts,faces=np.vstack(coords),np.vstack(tris)
    size=np.ptp(pts,axis=0)
    assert np.max(abs(size-[13.244,9.492,3.556]))<.02,size
    log('Raptor',root.name,len(all_parts),size,len(pts),len(faces))
    return root,all_parts,pts,faces


def same_side(q,prev):
    if prev is not None and q.dot(prev)<0: q.negate()
    return q


def linear(obj):
    for layer in obj.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for key in fc.keyframe_points: key.interpolation='LINEAR'


def bake(cam,jet,arc):
    # Three mandatory source keys per output. Extra subkeys bound chord and tangent error on the arc.
    prev=None; times=[]
    for i in range(N):
        for off in EDGES:
            f=source(i)+off; x=i+off/STEP
            p,q=pose(x)[:2]; prev=same_side(q,prev)
            cam.location=p; cam.rotation_quaternion=prev; cam.data.lens=lens(x)
            for prop in ('location','rotation_quaternion'): cam.keyframe_insert(data_path=prop,frame=f)
            cam.data.keyframe_insert(data_path='lens',frame=f)
            times.append(x)
    times=sorted(set(times+[JOIN-ARC_FRAMES,JOIN]))
    keys=[times[0]]
    for a,b in zip(times,times[1:]):
        n=math.ceil((b-a)*24) if JOIN-ARC_FRAMES<=a<JOIN else 1
        keys.extend(a+(b-a)*j/n for j in range(1,n))
        keys.append(b)
    prev=None; speeds=[]; err=[]; prev_p=prev_t=None
    for x in keys:
        p,t,q=arc.path(x); q=same_side(q,prev)
        if prev is not None:
            assert q.dot(prev)>0
            d=p-prev_p; length=np.linalg.norm(d)
            speeds.append(float(length*FPS/(x-prev_x)))
            err.extend(angle_deg(d,a) for a in (prev_t,t))
        jet.location=V(p); jet.rotation_quaternion=q
        for prop in ('location','rotation_quaternion'): jet.keyframe_insert(data_path=prop,frame=source(x))
        prev=q; prev_p=p; prev_t=t; prev_x=x
    for o in (cam,cam.data,jet): linear(o)
    assert min(speeds)>=495 and max(speeds)<=505 and max(err)<.5
    return dict(camera_keys=3*N,jet_keys=len(keys),interpolation='LINEAR',shutter_offsets_source=EDGES,
                hemisphere_continuous=True,min_chord_speed_m_s=min(speeds),max_chord_speed_m_s=max(speeds),
                max_chord_tangent_angle_deg=max(err))


def angle_deg(a,b):
    a,b=np.array(a),np.array(b)
    return math.degrees(math.atan2(np.linalg.norm(np.cross(a,b)),a@b))



# For every solid, world AABBs reject distant objects, then a BVH gives the true root-to-surface
# distance. The maximum vertex radius encloses all filled triangles. Near the minimum, refine
# the entire triangle surface by branch and bound. A point sampled on a triangle is an upper
# witness. Distance from a sphere center less its radius is a lower bound for every covered face.
class Shell:
    def __init__(self,vertices,faces):
        self.vertices=vertices; self.faces=faces
        self.radius=float(np.linalg.norm(vertices,axis=1).max())+.0005
        self.nodes={}
        self.centers=vertices[faces].mean(axis=1)
        self.root=self.pack(np.arange(len(faces)))

    def pack(self,ids):
        tri=self.vertices[self.faces[ids]]
        mid=(tri.min(axis=(0,1))+tri.max(axis=(0,1)))*.5
        radius=float(np.linalg.norm(tri-mid,axis=2).max())
        return mid,radius,ids

    def children(self,key,ids):
        if key not in self.nodes:
            c=self.centers[ids]; axis=np.ptp(c,axis=0).argmax()
            left,right=np.array_split(ids[np.argpartition(c[:,axis],len(c)//2)],2)
            self.nodes[key]=(self.pack(left),self.pack(right))
        return self.nodes[key]

    def precise(self,origin,rotation,query,tol=.012):
        # Adaptive subdivision handles interiors and edge/edge minima as well as vertices.
        work=[]; count=itertools.count(); best=math.inf; witness=None
        def visit(center,radius,key=0,ids=None,tri=None):
            nonlocal best,witness
            pt=origin+rotation@center
            d,near=query(V(pt))
            if tri is not None and d<best:
                best=d; witness=(pt.tolist(),list(near))
            low=d-radius
            if low<best-tol:
                heapq.heappush(work,(low,next(count),key,ids,tri))
        def patch(t):
            mid=t.mean(axis=0)
            visit(mid,float(np.linalg.norm(t-mid,axis=1).max()),tri=t)
        a,r,ids=self.root; visit(a,r,1,ids)
        while work:
            lower,_,key,ids,t=heapq.heappop(work)
            if lower>=best-tol: break
            if t is not None:
                a,b,c=t; x=(a+b)*.5; y=(b+c)*.5; z=(a+c)*.5
                for corners in ((a,x,z),(b,y,x),(c,z,y),(x,y,z)): patch(np.array(corners))
            elif len(ids)<=12:
                for t in self.vertices[self.faces[ids]]: patch(t)
            else:
                for j,(mid,radius,sub) in enumerate(self.children(key,ids)):
                    visit(mid,radius,key*2+j,sub)
        assert witness is not None
        return dict(lower_m=best-tol-.001,upper_m=best+.001,airframe_point=witness[0],scene_point=witness[1],
                    bvh_queries=next(count),method='triangle subdivision / BVH')


def mesh_distance(rays,index):
    original,m=rays.items[index]; graph=rays.graph; obj=original.evaluated_get(graph)
    metric=np.asarray(m)[:3,:3]; gram=metric.T@metric
    if obj.type=='MESH' and not len(obj.data.polygons): return None
    if obj.type=='MESH' and np.allclose(gram,np.eye(3)*gram[0,0],rtol=1e-6,atol=1e-8):
        inv=m.inverted_safe()
        def nearest(pt):
            ok,p,_,_=obj.closest_point_on_mesh(inv@pt,depsgraph=graph)
            assert ok,original.name
            q=m@p
            return (pt-q).length,q
    else:
        # BVH must be in the world metric for nonuniform instances and bevelled curves.
        me=obj.to_mesh()
        try:
            if not len(me.polygons): return None
            me.transform(m); me.calc_loop_triangles()
            tree=BVHTree.FromPolygons([v.co[:] for v in me.vertices],
                                      [p.vertices[:] for p in me.loop_triangles],all_triangles=True)
        finally: obj.to_mesh_clear()
        def nearest(pt):
            p,_,_,d=tree.find_nearest(pt)
            assert p is not None,original.name
            return d,p
    return nearest


def box_distances(rays,pos):
    gap=np.maximum(0.,np.maximum(rays.lo-pos,pos-rays.hi))
    return np.sqrt(np.einsum('ij,ij->i',gap,gap))


def clearance(rays,shell,origin,rotation,parts,old_map,dynamic):
    distances=box_distances(rays,origin)
    old={name:math.inf for name in OLD}
    for k,(obj,m) in enumerate(rays.items[:dynamic]):
        if obj in parts: distances[k]=math.inf
        if obj in old_map:
            label=old_map[obj]
            old[label]=min(old[label],float(distances[k])-shell.radius)
    # All instanced geometry (including aircraft GN instances) stays in the unified set.
    assert all(math.isfinite(d) and d>=3 for d in old.values()),old
    ordered=np.argsort(distances)
    pt=V(origin); center=math.inf; lower=math.inf; upper=math.inf; closest=None; precise=[]
    for k in ordered:
        if distances[k]>max(center,shell.radius+8.5): break
        obj,m=rays.items[k]
        assert obj not in parts and not obj.get('r22_atmosphere')
        fn=mesh_distance(rays,k)
        if fn is None: continue
        d,q=fn(pt)
        if d<center:
            center=d; closest=dict(object=obj.name,distance_m=d,point=list(q))
        gap=d-shell.radius-.001
        if gap<=8.5:
            detail=shell.precise(origin,rotation,fn)
            precise.append(dict(object=obj.name,**detail))
            gap=detail['lower_m']; upper=min(upper,detail['upper_m'])
        lower=min(lower,gap)
    assert closest and math.isfinite(lower) and lower>=3.,(origin,closest,lower,precise)
    return dict(nearest_to_root=closest,surface_lower_m=lower,
                surface_upper_m=None if math.isinf(upper) else upper,refined=precise,
                old_aircraft_direct_aabb_lower_m=old)


def camera_clearance(rays,dirs,cam,previous,jet_pos,shell):
    pos=cam.matrix_world.translation
    hits=rays.cast(pos,dirs,160.)
    valid=[dict(ray=k,point=list(pos+dirs[k]*h['distance_m']),**h) for k,h in enumerate(hits) if h]
    nearest=min(valid,key=lambda h:h['distance_m'])
    collisions=[h for h in valid if h['distance_m']<=.45]
    # Evaluate an enclosing sphere of each camera segment for a continuous capsule bound.
    length=(pos-previous).length if previous is not None else 0.
    mid=(pos+previous)*.5 if previous is not None else pos
    dist=box_distances(rays,np.array(mid)); best=math.inf
    for k in np.argsort(dist):
        if dist[k]>best: break
        fn=mesh_distance(rays,k)
        if fn:
            d,point=fn(mid)
            if d<best:
                best=d; witness=dict(object=rays.items[k][0].name,point=list(point),midpoint_distance_m=d)
    swept=max(0.,best-length*.5-.001)
    segment=None
    if length:
        segment=rays.cast(previous,[(pos-previous).normalized()],length)[0]
        if segment: collisions.append(segment)
    assert swept>=3 and nearest['distance_m']>=3 and not collisions,(nearest,swept,collisions)
    return dict(ray_count=len(hits),nearest=nearest,collisions=collisions,
                sweep=dict(length_m=length,segment_hit=segment,lower_m=swept,**witness),
                camera_to_airframe_lower_m=math.dist(pos,jet_pos)-shell.radius)


def coverage(rays,old_map,parts):
    solids={o for o,m in rays.items}
    assert parts<=solids and CORNICE in {o.name for o in solids}
    assert not any(o.get('r22_atmosphere') for o in solids)
    by_collection={c.name:sum(o in solids for o in c.objects) for c in D.collections}
    by_collection={k:v for k,v in by_collection.items() if v}
    cables=sorted(o.name for o in solids if o.name.startswith('Locked coil strand'))
    decks=sorted(k for k in by_collection if k.startswith('30 '))
    ties=sorted(o.name for o in solids if o.name.startswith('Compression arch · deck tie'))
    assert len(cables)==32 and len(decks)==4 and ties
    assert all(any(k.startswith(code+' ') for k in by_collection) for code in ('01','02','04','06','45','53','94'))
    counts={key:sum(old_map.get(o)==key for o,m in rays.items) for key in OLD}
    assert min(counts.values())>0
    return dict(first_sample_solids_and_instances=len(rays.items),collections=by_collection,main_strands=cables,
                deck_arms=decks,arch_ties=ties,aircraft_objects=counts,
                method='Evaluated master solids before hiding the eight legacy rigs. All their dynamic geometry and '
                       'GN instances are tested in the full scene. Per-rig AABB numbers cover direct parts only.')


def continuity(rows):
    p=np.array([r['camera_location'] for r in rows]); q=np.array([r['rotation_wxyz'] for r in rows])
    q/=np.linalg.norm(q,axis=1)[:,None]
    assert np.isfinite(p).all() and np.isfinite(q).all() and np.all(np.sum(q[:-1]*q[1:],axis=1)>0)
    v=np.diff(p,axis=0); steps=np.linalg.norm(v,axis=1); delta=np.linalg.norm(np.diff(v,axis=0),axis=1)
    angles=np.degrees(4*np.arcsin(np.linalg.norm(np.diff(q,axis=0),axis=1)/2))
    change=np.abs(np.diff(angles)); shock=[r['shock']['angle_deg'] for r in rows]
    for k,row in enumerate(rows[1:]):
        row.update(step_m=float(steps[k]),frame_rotation_deg=float(angles[k]))
        if k: row.update(step_change_m=float(delta[k-1]),delta_angle_deg=float(change[k-1]))
    vals=dict(max_step_m=float(steps.max()),max_step_change_m=float(delta.max()),
              max_frame_rotation_deg=float(angles.max()),peak_angular_velocity_deg_s=float(angles.max()*FPS),
              max_delta_angle_deg=float(change.max()),shock_peak_deg=max(shock))
    limits=dict(zip(vals,(1.60,.35,9.,270.,4.2,2.)))
    assert all(v<=limits[k] for k,v in vals.items()) and shock.index(max(shock))==36,vals
    log('Camera continuity',vals)
    return dict(**vals,limits=limits,shock_peak_i=36,shock_peak_time_s=1.2,passed=True)


def approach_audit(arc,keys,rejected):
    assert JOIN<34+EDGES[0]/STEP
    err=angle_deg(arc.final_q @ X,arc.w)
    assert err<.01 and abs(arc.speed-500)<.001
    qprev=None; bank=[]; qdots=[]
    for x in np.linspace(0,36,3601):
        _,t,q=arc.path(x)
        if qprev is not None: qdots.append(float(qprev.dot(q)))
        bank.append(math.degrees(q.to_euler('XYZ').x)); qprev=q
    assert min(qdots)>0 and max(abs(x-BANK) for x in bank)<.001
    return dict(reference='ds-r22-s03-abyss-f22-choreography-01',P36=P36,V_m_s=VELOCITY,
                rotation_deg_zyx=[35,2,BANK],speed_m_s=arc.speed,axis_error_deg=err,
                original_straight_failures=rejected,diff='Approved offscreen approach only. Camera P0, P29, P41, '
                'P89 and Raptor P36/V/R unchanged. Incoming tangent line and constant-speed circular arc join the '
                'specified straight before the opening edge of i=34. No terrain edit.',
                design_diff_from_i34=dict(position_m=0,rotation_deg=0,velocity_m_s=0),
                join_i=JOIN,join_source=source(JOIN),opening_i34=34+EDGES[0]/STEP,join_position=arc.join.tolist(),
                initial_point=arc.path(0)[0].tolist(),incoming_heading_deg=IN_YAW,incoming_dive_deg=IN_DIVE,
                arc_start_i=JOIN-ARC_FRAMES,arc_start_position=arc.path(JOIN-ARC_FRAMES)[0].tolist(),
                arc_duration_frames=ARC_FRAMES,arc_angle_deg=math.degrees(arc.turn),radius_m=arc.radius,
                curvature_per_m=1/arc.radius,straight_curvature_per_m=0,arc_turn_rate_deg_s=math.degrees(arc.speed/arc.radius),
                arc_end_tangent=arc.w.tolist(),in_plane_normal=arc.u.tolist(),roll_deg=BANK,roll_rate_deg_s=0.,
                min_adjacent_q_dot=min(qdots),tangent_continuous=True,keys=keys)


def physical(cam,jet,parts,arc,shell,old_map):
    from build_r22_master import SolidRays,sphere
    directions=list(sphere()); assert len(directions)==64
    frozen={}; rows=[]; samples=[]; previous=None; prev_q=None
    # Refine the critical pull-out in addition to the quarter frames and both pass shutter edges.
    times={k/4 for k in range(357)} | {k/16 for k in range(30*16,34*16+1)}
    times.update(i+offset/STEP for i in (0,34,35,36,37,83,84,89) for offset in EDGES if offset)
    times.update((JOIN-ARC_FRAMES,JOIN))
    log('Evaluated clearance samples',len(times))
    for i in sorted(times):
        seek(source(i)); graph=C.evaluated_depsgraph_get()
        jmat=jet.evaluated_get(graph).matrix_world.copy(); pos=np.array(jmat.translation)
        rot=jmat.to_quaternion(); r=np.array(rot.to_matrix())
        assert max(abs(s-.7) for s in jmat.to_scale())<1e-5
        p,t,q=arc.path(i); angle=angle_deg(rot@X,t); diff=math.dist(pos,p)
        assert diff<.003 and angle<(.01 if i>=JOIN else .5) and abs(q.dot(rot))>.999999,(i,diff,angle)
        rays=SolidRays(graph,frozen)
        if not samples: inventory=coverage(rays,old_map,parts)
        dynamic=len(rays.items)-len(frozen['items'])
        measure=clearance(rays,shell,pos,r,parts,old_map,dynamic)
        legacy={n:[list(row) for row in D.objects[n].evaluated_get(graph).matrix_world] for n in OLD}
        samples.append(dict(i=i,source_frame=source(i),position=pos.tolist(),rotation_wxyz=list(rot),
                            tangent=t.tolist(),axis_error_deg=angle,bake_error_m=diff,
                            delta_from_original_m=(p-straight(i)).tolist(),old_world=legacy,**measure))
        if i.is_integer():
            k=int(i); m=cam.matrix_world.copy(); c=m.translation.copy(); cq=same_side(m.to_quaternion(),prev_q)
            prev_q=cq; a,b,base,bq,shake=pose(i)
            assert (c-a).length<.002 and abs(cq.dot(b))>.999999 and abs(cam.data.lens-lens(i))<.001
            audit=camera_clearance(rays,directions,cam,previous,pos,shell); previous=c
            rows.append(dict(frame=k+1,i=k,source_frame=source(i),time_s=i/FPS,camera_location=list(c),
                             rotation_wxyz=list(cq),lens_mm=cam.data.lens,base_location=list(base),
                             base_rotation_wxyz=list(bq),shock=shake,shutter=SHUTTER,
                             jet=dict(location=pos.tolist(),rotation_wxyz=list(rot),scale=list(jmat.to_scale()),
                                      range_m=math.dist(c,pos),surface_lower_m=measure['surface_lower_m']),**audit))
            if k%10==0: log('Checked',k,'camera',audit['nearest'],'F22 lower',measure['surface_lower_m'])
        del rays
    assert len(rows)==90 and len(samples)>=365
    nearest=min(rows,key=lambda r:r['nearest']['distance_m'])
    camdata=dict(rays=sum(r['ray_count'] for r in rows),sweeps=len(rows)-1,radius_m=.45,threshold_m=3.,
                 nearest=dict(i=nearest['i'],**nearest['nearest']),min_sweep_lower_m=min(r['sweep']['lower_m'] for r in rows),
                 collision_count=sum(len(r['collisions']) for r in rows))
    assert camdata['rays']==5760 and camdata['collision_count']==0
    low=min(samples,key=lambda s:s['surface_lower_m'])
    upper=min(s['surface_upper_m'] for s in samples if s['surface_upper_m'] is not None)
    assert upper-low['surface_lower_m']<.02 and low['surface_lower_m']>=3
    minimum=dict(i=low['i'],object=low['nearest_to_root']['object'],lower_m=low['surface_lower_m'],upper_m=upper)
    log('Minima',camdata,minimum)
    close=dict(sample_count=len(samples),quarter_frame_samples=357,special_shutter_centers=[34,35,36,37],
               min_clearance_m=minimum['lower_m'],minimum=minimum,threshold_m=3.,
               collision_count=sum(s['surface_lower_m']<=0 for s in samples),radius_m=shell.radius,
               max_nose_error_deg=max(s['axis_error_deg'] for s in samples),
               max_baked_straight_error_m=max(s['bake_error_m'] for s in samples if s['i']>=JOIN),
               method='World boxes, then metric BVH point distance minus enclosing radius. Where that bound is '
                      'at most 8.5 m, refine all evaluated triangles by enclosing spheres and subdivision to '
                      '0.012 m plus 1 mm rounding per side. Positive lower bounds certify disjoint surfaces.',
               inventory=inventory,samples=samples)
    return rows,camdata,close,continuity(rows)


def effects(jet):
    # Create only geometric proxies here. The identical vertices are projected in check mode.
    # They are attached after the solid audit, and have no material in the CPU branch.
    fx=[]
    def make(label,kind,verts,faces,weights=None):
        me=D.meshes.new('S03 / '+label); me.from_pydata(verts,[],faces); me.update()
        if weights is not None:
            me.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
            attr=me.attributes.new('S03 falloff','FLOAT','POINT')
            attr.data.foreach_set('value',np.array(weights,dtype=np.float32))
        o=D.objects.new(me.name,me); S.collection.objects.link(o); o.parent=jet
        o['r22_atmosphere']=True; o['s03_kind']=kind
        o.visible_shadow=o.visible_diffuse=o.visible_glossy=False
        o.visible_transmission=o.visible_volume_scatter=False
        fx.append(o)
    # Paddles terminate at local x=-9.27, with throat centers y=+/-0.991 and z=-0.119.
    for side in (-1,1):
        verts=[]; faces=[(0,1,2,3)]
        for j,(x,wy,hz) in enumerate(((-8.96,.705,.196),(-9.55,.662,.191),(-11.10,.42,.134),
                                         (-12.3,.456,.138),(-14.8,.175,.059),(-16.2,.018,.012))):
            for k,(s,z) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                verts.append((x,side*.991+s*wy,-.119+z*hz))
                if j:
                    a=j*4+k; b=j*4+(k+1)%4
                    faces.append((a-4,a,b,b-4))
        faces.append((23,22,21,20))
        make('rectangular plume '+str(side),'exhaust',verts,faces)
    def sheet(label,kind,rows,cols,sampler,wrap=False):
        verts=[]; weights=[]; faces=[]
        for j in range(rows+1):
            for k in range(cols):
                v,w=sampler(j/rows,k/(cols if wrap else cols-1)); verts.append(v); weights.append(w)
                if j and (wrap or k+1<cols):
                    a=j*cols+k; b=j*cols+(k+1)%cols
                    faces.append((a-cols,a,b,b-cols))
        make(label,kind,verts,faces,weights)
    def bow(t,v):
        d=.02+9.4*t**1.35; a=math.tau*v; y=math.cos(a); z=math.sin(a)
        r=(.348*d+.475*math.sqrt(d))*(1+.015*t*math.sin(a*7+3*t))
        fade=smooth(t/.10)*(1-smooth((t-.19)/.81))
        lane=math.exp(-((abs(z)-.42+.04*math.sin(6*t))/.085)**2)
        return (9.91-d,r*y,-.035+.70*r*z),fade*(.39+.18*y*y+.32*lane)
    sheet('open compression front','mist',48,128,bow,True)
    for side in (-1,1):
        for level in (-1,1):
            def ribbon(t,v):
                w=v*2-1; lift=smooth(t/.56)
                y=.57+1.99*lift+.55*t; z=level*(.23+.48*lift+.35*t)
                edge=.39*math.exp(-4*w*w)+.61*math.exp(-39*(w+.085*t*math.sin(11*t))**2)
                width=(.105+.315*lift)*w
                return ((8.64-14.9*t,side*(y-.29*width),z+width),
                        smooth(t/.16)*(1-smooth((t-.47)/.53))*edge)
            sheet('LEX %d %d'%(side,level),'thread',60,15,ribbon)
    C.view_layer.update()
    return fx


def show_for_exposure(group,i):
    # No visibility F-curves. The same state holds for every subframe of this exposure.
    hidden=i>=84
    for o in group:
        if o.hide_render!=hidden: o.hide_render=hidden
        if o.hide_viewport!=hidden: o.hide_viewport=hidden
    C.view_layer.update()
    assert all(o.hide_render==o.hide_viewport==hidden for o in group)
    return hidden


def projected(points,m,clip):
    v=points@m[:,:3].T+m[:,3]
    ahead=v[:,3]>=clip
    if not np.any(ahead): return dict(inside=0,raw=None,clipped=None,width=0.,height=0.,above=False)
    ndc=v[ahead,:2]/v[ahead,3,None]
    b=bounds(ndc); trimmed=np.clip(b,-1.,1.)
    size=np.diff(trimmed,axis=0)[0]*.5
    return dict(inside=int(np.count_nonzero((abs(ndc)<=1.).all(axis=1))),raw=b.tolist(),clipped=trimmed.tolist(),
                width=float(size[0]),height=float(size[1]),above=bool(b[0,1]>1.))


def project(cam,jet,clouds):
    mat=np.array(cam.calc_matrix_camera(C.evaluated_depsgraph_get(),x=1280,y=720))
    # All coordinates in clouds carry the measured root scale already.
    world=np.array(jet.matrix_world); world[:3,:3]/=.7
    m=mat@np.linalg.inv(np.array(cam.matrix_world))@world
    center=(m[:2,3]/m[3,3]).tolist() if m[3,3]>=cam.data.clip_start else None
    return dict(center=center,depth_m=float(m[3,3]),
                **{k:projected(v,m,cam.data.clip_start) for k,v in clouds.items()})


def composition(cam,jet,parts,old_map,pts,fx,cloud,rows):
    group=[jet,*parts,*fx]; probes=[]; toggle=[]
    clouds=dict(box=np.array(list(itertools.product(*zip(*bounds(pts))))),body=pts)
    for name in ('exhaust','airflow'):
        clouds[name]=.7*np.vstack([np.array([v.co[:] for v in o.data.vertices]) for o in fx
                                   if (o['s03_kind']=='exhaust')==(name=='exhaust')])
    assert all(o.get('r22_atmosphere') and not o.visible_shadow and not o.visible_diffuse for o in fx)
    assert len([o for o in fx if o['s03_kind']=='exhaust'])==2
    for i,row in enumerate(rows):
        hidden=show_for_exposure(group,i)
        row['jet']['hidden']=hidden
        row['jet']['inside_world_aabb']={k:b['entry_i']<=i<=b['exit_i'] for k,b in cloud['volumes'].items()}
        for off in EDGES:
            seek(source(i)+off)
            assert S.camera==cam and all(o.hide_render==hidden and o.hide_viewport==hidden for o in group)
            assert all(o.hide_render and o.hide_viewport for o in old_map)
            assert all(o.hide_render for o in S.objects if o.type=='VOLUME' or 'Pelting ' in o.name)
            assert not D.objects[CORNICE].hide_render
            if i>=82:
                toggle.append(dict(i=i,source_offset=off,hidden=jet.hide_render,objects=len(group),all_agree=True))
            # Invisible viewport IDs need not evaluate. Project their physical poses from the BVH pass below.
            if i>=84: continue
            p,q=pose(i+off/STEP)[:2]
            assert (cam.matrix_world.translation-p).length<.002 and abs(cam.matrix_world.to_quaternion().dot(q))>.999999
            if off and i>37: continue
            ndc=project(cam,jet,clouds)
            if i<=34:
                assert all(ndc[k]['inside']==0 for k in ('body','exhaust','airflow')),(i,off,ndc)
                # A common frustum plane excludes connected faces too, even if a triangle has no inside vertex.
                assert all(ndc[k]['raw'] is None or ndc[k]['above'] for k in ('body','exhaust','airflow')),(i,off,ndc)
            if i<=37:
                probes.append(dict(i=i,source_offset=off,**{k:ndc[k]['inside'] for k in ('body','exhaust','airflow')}))
            if not off: row['ndc']=ndc
    # The final six are physically present in the clearance pass. Compute their geometric projection
    # separately while leaving hide flags asserted for both exposure edges and centers in the live scene.
    for row in rows[84:]:
        seek(row['source_frame']); data=row['jet']
        world=np.eye(4); world[:3,:3]=np.asarray(Q(data['rotation_wxyz']).to_matrix()); world[:3,3]=data['location']
        m=np.array(cam.calc_matrix_camera(C.evaluated_depsgraph_get(),x=1280,y=720))@np.linalg.inv(np.array(cam.matrix_world))@world
        row['ndc']=dict(center=(m[:2,3]/m[3,3]).tolist(),depth_m=float(m[3,3]),
                        **{k:projected(v,m,cam.data.clip_start) for k,v in clouds.items()})
    f=[r['ndc'] for r in rows]; fly=f[36]; w=fly['box']['width']; h=fly['box']['height']
    assert f[34]['body']['above'] and f[35]['body']['inside']>0 and f[35]['body']['raw'][1][1]>1
    assert abs(fly['center'][0])<=.15 and abs(fly['center'][1])<=.20 and .20<=w<=.32 and .38<=h<=.55,fly
    assert 21<=rows[36]['jet']['range_m']<=26
    assert all(f[k]['center'][0]>0 and f[k]['center'][1]<0 and f[k]['body']['width']<f[k-1]['body']['width']
               for k in range(37,43))
    assert all(f[k]['body']['inside'] and f[k]['body']['width']<.05 and math.hypot(*f[k]['center'])<.16
               for k in range(44,59))
    assert f[58]['body']['width']<f[44]['body']['width'] and math.hypot(*f[58]['center'])<.05
    assert all(r['jet']['hidden']==(r['i']>=84) for r in rows)
    assert rows[84]['jet']['inside_world_aabb']['R18.2 / Valley bank']
    cloud.update(visibility_probes=toggle,hidden_indices=[r['i'] for r in rows if r['jet']['hidden']],
                 schedule='Static per-exposure flags on root, solids, both plumes and all sheets, checked at both shutter edges.')
    log('Flyby NDC',fly)
    return dict(convention='[-1,+1], right/up. Box is the projected 8-corner scaled local bounding box, '
                           'clipped to the gate. Body is the evaluated solid mesh vertex envelope. Extents are fractions.',
                first_body_i=next(i for i,r in enumerate(f) if r['body']['inside']),pre_entry_inside=0,
                pass_i=36,pass_center=fly['center'],box_width=w,box_height=h,body_width=fly['body']['width'],
                body_height=fly['body']['height'],probes=probes,early_exit_plane='above or behind near plane',
                right_down_37_42=True,reacquired_44_58=True,passed=True)


def audit(cam,jet,parts,pts,faces,arc,keys,old_map,cloud):
    approach=approach_audit(arc,keys,rejected_straights())
    shell=Shell(pts,faces)
    # Keep the actual animated rigs in the physical graph, including their instances.
    rows,camdata,flight_data,motion=physical(cam,jet,parts,arc,shell,old_map)
    hide(old_map)
    fx=effects(jet)
    framing=composition(cam,jet,parts,old_map,pts,fx,cloud,rows)
    asset=dict(file=str(RAPTOR),collection='F22 / Raptor Clay',root=jet.name,scale=list(jet.scale),
               dimensions_m=np.ptp(pts,axis=0).tolist(),scaled_local_box=bounds(pts).tolist(),
               vertices=len(pts),triangles=len(faces),solid_parts=len(parts),appended_lights_and_cameras=0,
               atmosphere_excluded=[o.name for o in fx],hidden_legacy_objects=len(old_map))
    controls=dict(position=PATH,position_adjustment_m=dict(P29=[0,0,0],P41=[0,0,0],P36=[0,0,0]),
                  yaw_pitch_roll_deg=ANGLES,lens_mm=LENSES,sensor_width_mm=36.,sensor_fit='HORIZONTAL',
                  clip_m=[.08,68000],shift=[0,0],dof=False,
                  shock=dict(freq_hz=FREQ,weights=WEIGHTS,displacement_m=SHIFT,rotation_deg=TURN,
                             phases_rad=PHASES,lead_rad=LEAD,lead_rule='phase + lead * (1 - smootherstep((i-31)/4))',
                             peak_time_s=1.20))
    data=dict(shot='S03',master=str(MASTER),blender=bpy.app.version_string,mode='check',
              priority='BELOW_NORMAL_PRIORITY_CLASS',threads=S.render.threads,device=S.cycles.device,
              isolation={k:os.environ[k] for k in [*REDIRECT,*CPU_ENV]},fps=FPS,frame_count=N,duration_s=N/FPS,
              source_frames=[FIRST,LAST],source_formula='230 + 90*i/89',shutter=SHUTTER,motion_blur_position='CENTER',
              resolution=[1280,720],key_frames=KEYS,asset=asset,controls=controls,approach=approach,
              camera=camdata,flight_clearance=flight_data,continuity=motion,composition=framing,cloud_wall=cloud,
              frames=rows,gates=dict(camera_clearance=camdata['collision_count']==0 and camdata['nearest']['distance_m']>=3,
                                    flight_clearance=flight_data['collision_count']==0 and flight_data['min_clearance_m']>=3,
                                    continuity_shock=motion['passed'],composition_cloud=framing['passed'] and
                                    cloud['hidden_indices']==list(range(84,90))))
    assert all(data['gates'].values()) and data['device']=='CPU' and data['threads']==4
    dump(TMP/'geometry.json',data)
    log('All physical and composition gates passed')


# Only entered for explicitly requested future keys/render jobs, never in check.
def clay(parts,fx):
    from render_angles_r19 import configure_cycles_gpu
    backend,devices=configure_cycles_gpu(S,preferred_backend='OPTIX')
    r,c=S.render,S.cycles
    assert backend=='OPTIX' and c.device=='GPU' and len(devices)==1 and '2070 SUPER' in devices[0]
    r.use_persistent_data=True; r.film_transparent=False
    r.image_settings.file_format='PNG'; r.image_settings.color_mode='RGB'; r.image_settings.color_depth='8'
    r.image_settings.compression=15; r.image_settings.color_management='FOLLOW_SCENE'
    c.samples=8; c.use_adaptive_sampling=True; c.adaptive_threshold=.05; c.use_auto_tile=True; c.tile_size=512
    c.max_bounces,c.diffuse_bounces,c.glossy_bounces,c.transmission_bounces,c.volume_bounces=3,2,1,0,0
    c.transparent_max_bounces=max(12,c.transparent_max_bounces)
    c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.denoising_use_gpu=False
    c.denoising_prefilter='FAST'
    if hasattr(c,'denoising_quality'): c.denoising_quality='FAST'
    S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'
    S.view_settings.exposure=.22; S.view_settings.gamma=1
    for vl in S.view_layers: vl.material_override=None; vl.samples=0
    S.world=D.worlds.new('S03 cool skylight'); S.world.use_nodes=True
    bg=next(n for n in S.world.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs[0].default_value=(.68,.79,.96,1); bg.inputs[1].default_value=.72
    sun=D.lights.new('S03 key','SUN'); sun.energy=3.25; sun.angle=rad(7); sun.color=(1,.966,.90)
    key=D.objects.new(sun.name,sun); S.collection.objects.link(key)
    key.rotation_euler=V((.78,.36,-.88)).to_track_quat('-Z','Y').to_euler()
    assert sum(o.type=='LIGHT' and not o.hide_render for o in S.objects)==1

    def srgb(rgb): return tuple(((v/255+.055)/1.055)**2.4 for v in rgb)
    def shader(name,rgb,kind='clay'):
        mat=D.materials.new('S03 / '+name); mat.use_nodes=True
        nt=mat.node_tree; nt.nodes.clear()
        def node(kind,*values):
            n=nt.nodes.new('ShaderNode'+kind)
            for sock,value in zip(n.inputs,values):
                if isinstance(value,bpy.types.NodeSocket): nt.links.new(value,sock)
                else: sock.default_value=value
            return n
        def op(operation,*values):
            n=node('Math',*values); n.operation=operation
            return n.outputs[0]
        if kind=='clay':
            ao=node('AmbientOcclusion'); ao.samples=1; ao.inputs['Distance'].default_value=4.
            ao.inputs['Color'].default_value=(*rgb,1)
            b=node('BsdfPrincipled'); b.inputs['Roughness'].default_value=.55
            nt.links.new(ao.outputs[0],b.inputs['Base Color'])
        else:
            mat.cycles.emission_sampling='NONE'
            b=node('Emission',(*rgb,1),4.4 if kind=='exhaust' else 3.6)
            if kind!='exhaust':
                # Cancel backface IOR inversion on the open, two-sided condensation sheets.
                back=node('NewGeometry').outputs['Backfacing']
                eta=op('MULTIPLY_ADD',back,1/1.18-1.18,1.18)
                fresnel=node('Fresnel',eta).outputs[0]
                base,rim=(.022,.155) if kind=='mist' else (.070,.165)
                opacity=op('MULTIPLY_ADD',op('SQRT',fresnel),rim,base)
                a=node('Attribute'); a.attribute_name='S03 falloff'
                alpha=op('MULTIPLY',opacity,a.outputs['Fac'])
                clear=node('BsdfTransparent',(1.,1.,1.,1.))
                b=node('MixShader',alpha,clear.outputs[0],b.outputs[0])
        node('OutputMaterial',b.outputs[0])
        return mat
    white=shader('frost',(.68,.71,.75)); slate=shader('#2D3644',srgb((45,54,68)))
    mats=dict(exhaust=shader('#66B8FF',srgb((102,184,255)),'exhaust'),
              mist=shader('bow mist',(.28,.78,1.),'mist'),thread=shader('LEX frost',(.33,.88,1.),'thread'))
    for o in D.objects:
        if o.type not in GEOMETRY: continue
        mat=mats[o['s03_kind']] if o in fx else slate if o in parts else white
        if not o.material_slots: o.data.materials.append(mat)
        for slot in o.material_slots:
            slot.link='OBJECT'; slot.material=mat
    assert all(all(s.material==slate for s in o.material_slots) for o in parts)
    assert r.threads==4 and c.denoiser=='OPENIMAGEDENOISE' and not c.denoising_use_gpu
    assert c.samples==8 and r.use_motion_blur and r.use_persistent_data and c.denoising_prefilter=='FAST'
    assert c.use_auto_tile and c.tile_size==512 and c.use_adaptive_sampling and abs(c.adaptive_threshold-.05)<1e-6
    return dict(engine=r.engine,device=c.device,backend=backend,devices=devices,blender=bpy.app.version_string,
                samples=c.samples,tile=c.tile_size,adaptive_threshold=c.adaptive_threshold,threads=r.threads,
                persistent=r.use_persistent_data,denoiser=c.denoiser,denoising_gpu=c.denoising_use_gpu,
                prefilter=c.denoising_prefilter,quality=getattr(c,'denoising_quality',None),
                size=[r.resolution_x,r.resolution_y],fps=r.fps,shutter=r.motion_blur_shutter,
                motion_blur_position='CENTER',look=S.view_settings.look,exposure=S.view_settings.exposure,
                atmosphere=[o.name for o in fx],hide_from_index=84)


def render_pass(mode,cam,jet,parts,old_map):
    assert mode in ('keys','render') and sys.argv[-2:]==['--cycles-device','OPTIX']
    ref=read(AUDIT)
    assert ref['passed'] and ref['frame_count']==90 and ref['camera']['rays']==5760
    hide(old_map); fx=effects(jet); group=[jet,*parts,*fx]
    settings=clay(parts,fx)
    schedule=KEYS if mode=='keys' else tuple(range(1,91))
    folder=OUT/'key_check' if mode=='keys' else TMP/'frames720'
    assert folder.resolve()==folder
    folder.mkdir(parents=True,exist_ok=True)
    for f in schedule:
        i=f-1; expected=ref['frames'][i]
        hidden=show_for_exposure(group,i)
        seek(source(i))
        assert hidden==expected['jet']['hidden'] and all(o.hide_render==hidden for o in group)
        assert all(o.hide_render for o in old_map) and S.camera==cam
        assert math.dist(cam.matrix_world.translation,expected['camera_location'])<.002
        assert abs(cam.matrix_world.to_quaternion().dot(Q(expected['rotation_wxyz'])))>.999999
        assert abs(cam.data.lens-expected['lens_mm'])<.001
        if not hidden:
            assert math.dist(jet.matrix_world.translation,expected['jet']['location'])<.002
            assert abs(jet.matrix_world.to_quaternion().dot(Q(expected['jet']['rotation_wxyz'])))>.999999
        file=folder/f'f{f:04d}.png'; S.render.filepath=str(file)
        start=time.monotonic()
        status=bpy.ops.render.render(write_still=True)
        assert 'FINISHED' in status and file.is_file() and file.stat().st_size>0
        log('Frame',f,'seconds',round(time.monotonic()-start,2))
    dump(TMP/(mode+'_settings.json'),dict(render=settings,folder=str(folder),frames=schedule))


def worker(mode):
    assert mode in ('check','keys','render')
    if mode=='check':
        assert sys.argv[sys.argv.index('--')+1:]==['check'] and '--cycles-device' not in sys.argv
        assert all(os.environ[k]==v for k,v in CPU_ENV.items())
        S.cycles.device='CPU'
    cam=scene_setup()
    cloud=cloud_audit(cloud_boxes())
    old_map={o:k for k in OLD for o in (D.objects[k],*D.objects[k].children_recursive)}
    remove_weather()
    jet,parts,pts,faces=append_jet()
    arc=Approach(); keys=bake(cam,jet,arc)
    if mode=='check': return audit(cam,jet,parts,pts,faces,arc,keys,old_map,cloud)
    return render_pass(mode,cam,jet,parts,old_map)


if __name__=='__main__':
    if not __debug__: raise SystemExit('Audits require assertions. Do not use -O.')
    if 'bpy' in sys.modules: worker(sys.argv[sys.argv.index('--')+1])
    else: main(sys.argv[1] if len(sys.argv)==2 else 'check' if len(sys.argv)==1 else '')

