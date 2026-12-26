"""S04 / Wingtip pass under the left arch. python -B work/scout_s04_v2_clay.py [check|keys|render].
The default job loads both assets in memory, evaluates geometry on CPU, and never renders.
Only explicit keys/render jobs can initialize Cycles devices after a matching passed audit.
"""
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
TMP=ROOT/'.tmp_s04_v2_clay'
BASE=ROOT/'outputs/Alpine_Transit_30s'
MASTER=BASE/'MX_assets_r22_1_master_30fps.blend'
RAPTOR=BASE/'MX_f22_raptor_clay.blend'
F22_SHA='fe951ee562adbec98012a03b4e8c0daa624b0202d3c15e4ce3ec964bde3041a9'
R22=BASE/'trailer_r22'

OUT=R22/'s04_v2_clay_preview'
AUDIT=OUT/'s04_v2_clay_audit.json'
KEYS=(28,29,30,33,47,70,77,90)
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
    for name in ('r22_pipeline.py','render_trailer_r22.py'):
        refs[str(ROOT/'work'/name)]=None
    measured={}
    for name,ref in refs.items():
        p=Path(name)
        assert p.resolve()==p and p.parent in (BASE,ROOT/'work')
        measured[name]=fingerprint(p)
        assert ref is None or ref==measured[name],name
    assert len(measured)==21 and measured[str(RAPTOR)]['sha256']==F22_SHA
    return measured


def isolate(mode):
    assert ROOT==Path('D:/alpine-mega-arch') and ROOT.resolve()==ROOT
    for p in (TMP,OUT,AUDIT):
        assert p.resolve()==p and not p.is_symlink() and not p.is_junction()
    assert ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x4000)
    TMP.mkdir(exist_ok=False)  # exclusive ownership, never reuse another live job's scratch directory
    (TMP/'.s04_owner').write_text(str(os.getpid()),encoding='ascii')
    for k in REDIRECT:
        p=TMP if k in ('TEMP','TMP','TMPDIR') else TMP/k
        assert p.resolve()==p
        p.mkdir(exist_ok=True)
        os.environ[k]=str(p)
    os.environ.update(CPU_ENV)
    os.environ.update(HOMEDRIVE='D:',HOMEPATH=str(TMP)[2:],PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',
                      PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='2',
                      OIDN_NUM_THREADS='2',NUMEXPR_NUM_THREADS='1',__GL_SHADER_DISK_CACHE='0')
    if mode in ('keys','render'):
        os.environ.pop('CUDA_VISIBLE_DEVICES',None)
        os.environ['CUDA_CACHE_DISABLE']='0'


def launch_gate(mode):
    # Fail closed if CIM returns an unreadable process. Never modify another process.
    query="""$ErrorActionPreference='Stop'
    $jobs=@(Get-CimInstance Win32_Process -Filter "Name='blender.exe'" | Where-Object {
        -not $_.CommandLine -or ($_.CommandLine -match 'alpine-mega-arch' -and $_.CommandLine -match 'OPTIX|CUDA')
    } | Select-Object -ExpandProperty ProcessId)
    ConvertTo-Json -Compress -InputObject $jobs"""
    start=time.monotonic()
    while True:
        blocked=[]; redbox=False
        if mode!='check':
            blocked=json.loads(subprocess.check_output(['powershell.exe','-NoLogo','-NoProfile','-NonInteractive',
                              '-Command',query],**subprocess_settings()))
            redbox=(ROOT/'.tmp_s03_redbox_scout').exists()
        state=(ctypes.c_uint64*8)(); state[0]=ctypes.sizeof(state)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(state): raise ctypes.WinError()
        free=state[2]/2**30
        info=dict(mode=mode,free_ram_gib=round(free,4),threshold_gib=9.,gpu_gate_checked=mode!='check',
                  s03_redbox=redbox if mode!='check' else None,blocking_pids=blocked,wait_s=round(time.monotonic()-start,2))
        log('Launch gate',info)
        if free>=9 and not redbox and not blocked: return info
        time.sleep(10)


def subprocess_settings():
    return dict(cwd=TMP,creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)


def launch(mode):
    cmd=[BLENDER,'-b','--factory-startup','--offline-mode','--disable-autoexec','--disable-crash-handler',
         '--disable-abort-handler','--python-exit-code','9','--threads','2',MASTER,'-P',SCRIPT,'--',mode]
    if mode=='check':
        assert all(os.environ[k]==v for k,v in CPU_ENV.items())
    else:
        assert mode in ('keys','render')
        cmd+=['--cycles-device','OPTIX']
    ram=launch_gate(mode)
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,**subprocess_settings()) as proc:
        for raw in proc.stdout:
            line=raw.decode('utf8',errors='replace').rstrip()
            if line and not line.startswith('Fra:'): log(line)
        rc=proc.wait()
        if rc: raise subprocess.CalledProcessError(rc,cmd)
    return list(map(str,cmd)),ram


def main(mode):
    if mode not in ('check','keys','render'): raise SystemExit('Expected check, keys or render')
    start=time.monotonic()
    isolate(mode)
    try:
        script=fingerprint(SCRIPT)
        compile_cmd=[sys.executable,'-B','-m','py_compile',str(SCRIPT)]
        compiler=subprocess.run(compile_cmd,check=True,**subprocess_settings())
        log('py_compile exit',compiler.returncode)
        before=protect()
        log('Verified protected files before',len(before))
        if mode!='check':
            ref=read(AUDIT)
            assert ref['passed'] and ref['script']==script and ref['protected']['after']==before
        try:
            if mode=='render':
                assert ref['keys_executed'] and key_fingerprints()==ref['keys']['files']
            cmd,ram=launch(mode)
            if mode=='check': data=read(TMP/'geometry.json')
            else:
                data=ref
                result=read(TMP/'render.json')
                result.update(command=cmd,launch_gate=ram)
                if mode=='render': result['video']=encode()
                else: result['files']=key_fingerprints()
        finally:
            after=protect()
            assert before==after and fingerprint(SCRIPT)==script
            log('Protected files unchanged',len(after))
    finally:
        assert TMP.resolve()==Path('D:/alpine-mega-arch/.tmp_s04_v2_clay')
        assert not TMP.is_symlink() and not TMP.is_junction()
        assert (TMP/'.s04_owner').read_text(encoding='ascii')==str(os.getpid())
        shutil.rmtree(TMP)
        assert not TMP.exists()
        log('Removed',TMP)
    elapsed=round(time.monotonic()-start,2)
    if mode=='check':
        data.update(script=script,blender_command=cmd,blender_exit_code=0,memory_before_launch=ram,check_s=elapsed,
                    py_compile=dict(command=compile_cmd,exit_code=compiler.returncode),
                    protected=dict(before=before,after=after,count=len(after),required=21,unchanged=before==after),
                    check_gpu_used=False,rendered_frames=0,keys_executed=False,render_executed=False)
        OUT.mkdir(exist_ok=True)
    else:
        result.update(protected_unchanged=len(after),tmp_cleaned=not TMP.exists(),elapsed_s=elapsed)
        data[mode]=result
        data[mode+'_executed']=True
        if mode=='render': data['rendered_frames']=N
    data['tmp_cleaned']=not TMP.exists()
    data['gates'].update(syntax=compiler.returncode==0,protection_cleanup=before==after and data['tmp_cleaned'])
    data['passed']=all(data['gates'].values())
    assert data['passed']
    dump(AUDIT,data)
    log('Verified',AUDIT,AUDIT.stat().st_size,'bytes, elapsed_s',elapsed)


def key_fingerprints():
    keys=sorted((OUT/'key_check').glob('f*.png'))
    assert [p.name for p in keys]==[f'f{f:04d}.png' for f in KEYS]
    return {p.name:fingerprint(p) for p in keys}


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


N,FPS,FIRST,LAST,SHUTTER=90,30,235,310,.16
STEP=(LAST-FIRST)/(N-1)
EDGES=(-SHUTTER/2,0.,SHUTTER/2)
LENS=24.
PASS,ENTRY=27,29
rad=math.radians
RIDGE='R21 / OTS Foreground Ridge'
RIDGE_OBJ='R21 / OTS Sastrugi Ridge'
OLD=('Atlas_Freight','Kestrel.0','Kestrel.1','Kestrel.2','Pika','Pika_Service','Tern')
GEOMETRY={'MESH','CURVE','FONT','SURFACE'}


def source(i): return FIRST+(LAST-FIRST)*i/(N-1)

def seek(f): S.frame_set(math.floor(f),subframe=f-math.floor(f))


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


def scene_setup():
    S.timeline_markers.clear()
    S.compositing_node_group=None
    cam=D.objects.new('S04 dolly',D.cameras.new('S04 36mm gate')); S.collection.objects.link(cam); S.camera=cam
    cam.rotation_mode='QUATERNION'; d=cam.data; d.lens=LENS; d.sensor_fit='HORIZONTAL'; d.sensor_width=36
    d.clip_start=.12; d.clip_end=68000; d.dof.use_dof=False; d.shift_x=d.shift_y=0
    r=S.render
    r.threads_mode='FIXED'; r.threads=2
    r.fps,r.fps_base=FPS,1.
    r.resolution_x,r.resolution_y,r.resolution_percentage=1280,720,100
    r.pixel_aspect_x=r.pixel_aspect_y=1.
    r.use_border=False
    r.use_motion_blur=True; r.motion_blur_shutter=SHUTTER
    timing=S.cycles if hasattr(S.cycles,'motion_blur_position') else r
    timing.motion_blur_position='CENTER'
    S.frame_start,S.frame_end=FIRST,LAST
    ridge=D.collections[RIDGE]
    ridge.hide_viewport=ridge.hide_render=True
    old={key:{D.objects[key],*D.objects[key].children_recursive} for key in OLD}
    legacy=set.union(*old.values())
    assert not legacy.intersection({D.objects['Atlas'],*D.objects['Atlas'].children_recursive})
    hidden=legacy|{o for o in S.objects if weather(o)}
    hide(hidden)
    seek(source(PASS))
    assert all(o.hide_render and o.hide_viewport for o in hidden)
    log('Hidden legacy trees',{k:len(v) for k,v in old.items()})
    return cam,old,hidden


def world_points(m,pts):
    a=np.asarray(m,dtype=float)
    return pts @ a[:3,:3].T+a[:3,3]


def bounds(pts): return np.stack((pts.min(axis=0),pts.max(axis=0)))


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
    root.rotation_mode='QUATERNION'; root.scale=(1.,1.,1.)
    C.view_layer.update(); graph=C.evaluated_depsgraph_get()
    assert np.max(np.abs(np.asarray(root.evaluated_get(graph).matrix_world)-np.diag([1,1,1,1])))<1e-6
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
    assert np.max(abs(size-[18.92,13.56,5.08]))<.02,size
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


def coverage(rays):
    solids={o for o,m in rays.items}
    names={o.name for o in solids}
    assert RIDGE_OBJ not in names and not any(o.get('r22_atmosphere') for o in solids)
    counts={c.name:sum(o in solids for o in c.objects) for c in D.collections}
    counts={k:v for k,v in counts.items() if v}
    cables=sum(n.startswith('Locked coil strand') for n in names)
    clamps=sum(n.startswith(('Cable compression collar','Cable collar top plate','Cable collar bolt')) for n in names)
    arms=sorted(k for k in counts if k.startswith('30 '))
    atlas=len(solids.intersection(D.objects['Atlas'].children_recursive))
    assert cables==32 and clamps==480 and len(arms)==4 and atlas>500,(cables,clamps,arms,atlas)
    assert all(any(k.startswith(code+' ') for k in counts) for code in ('01','02','04','06','45','53','94'))
    return dict(solids_and_instances=len(rays.items),collections=counts,main_strands=cables,
                clamp_parts=clamps,bridge_arms=arms,atlas_objects=atlas,foreground_hidden=RIDGE_OBJ)



# A fixed orthonormal basis, unrelated to the moving camera after the match at entry.
# s is physical distance travelled. The only curvature switch is 0 -> 1/R.
SPEED=362.
S0=2.6
JOIN=15.
RADIUS=948.
PAN,TILT=6.6,6.6
STATIONS,TRAIL=64,112.


def ease(u):
    u=min(1.,max(0.,u))
    return u**3*(10.-15.*u+6.*u*u)


def dolly(i): return V((-84.,-535.+21.*(i-PASS)/(N-1),130.))


def camera_pose(i):
    u=ease((i-31.)/58.)
    yaw,pitch=3.4-PAN*u,4.45+TILT*u
    base=Q(Z,-rad(yaw))@Q(X,rad(90+pitch))
    # The operator flinches back on the first exposure of the jet, overshoots,
    # then recovers. Smooth attack between shutters, one strong rebound and a quiet tail.
    t=(i-ENTRY+1)/FPS
    env=ease(1+t*FPS/.78) if t<0 else math.exp(-8.6*t)*(1-ease((t-.32)/.17))
    def pulse(freq): return env*math.cos(math.tau*freq*max(t,0.))
    rx,ry,rz=1.45*pulse(5.3),-.84*pulse(4.9),1.68*pulse(5.75)
    shift=V((.17*pulse(5.4),-.14*pulse(6.2),.26*pulse(4.5)))
    q=base@Q(X,rad(rx))@Q(Y,rad(ry))@Q(Z,rad(rz))
    return dolly(i)+base@shift,q.normalized(),dict(yaw_deg=yaw,pitch_deg=pitch,shock_envelope=env,
                kick_deg=[rx,ry,rz],recoil_m=list(shift))


class Flight:
    def __init__(self):
        # Opening gate: right, up, positive depth. Double precision world basis.
        a,b=rad(3.4),rad(4.45)
        c,s=math.cos,math.sin
        self.basis=np.array([[c(a),-s(a),0.],[-s(a)*s(b),-c(a)*s(b),c(b)],
                             [s(a)*c(b),c(a)*c(b),s(b)]]).T
        self.zero=np.array(dolly(ENTRY-1))+self.basis@[-3.38,-2.52,0.]
        tx,ty=-.112,.011
        self.t=np.array([tx,ty,math.sqrt(1.-tx**2-ty**2)])
        nx=-.797
        ny=math.sqrt(1-nx**2)
        n=np.array([nx,ny,-(tx*nx+ty*ny)/self.t[2]])
        self.n=n/np.linalg.norm(n)
        self.T=self.basis@self.t
        self.B=self.basis@self.n
        self.join=self.zero+self.T*JOIN

    def distance(self,i): return S0+(i-ENTRY+1)*SPEED/FPS

    def pose(self,s):
        theta=max(0.,s-JOIN)/RADIUS
        si,co=math.sin(theta),math.cos(theta)
        p=self.zero+self.T*(min(s,JOIN)+RADIUS*si)+self.B*(RADIUS*(1-co))
        tangent=co*self.T+si*self.B
        # Bank into the plane before the pull, then align lift with centripetal
        # acceleration plus gravity as the heading changes. Roll never flips sign.
        level=Q(Z,math.atan2(tangent[1],tangent[0]))@Q(Y,-math.asin(tangent[2]))
        lift=SPEED**2/RADIUS*(co*self.B-si*self.T)+np.array([0.,0.,9.80665])
        lateral,up=np.asarray(level.to_matrix()).T[1:]@lift
        bank=-math.degrees(math.atan2(lateral,up))*ease((s-JOIN+116.)/116.)
        q=level@Q(X,rad(bank))
        return p,q.normalized(),bank

    def proof(self):
        # In the opening gate dx/dd = vx/vd, d2x/dd2 = det(T,N)/(R vd^3).
        # The turn is strictly forward out to the far end of the audit interval.
        t,n=self.t,self.n
        grid=np.linspace(-60.,max(480.,self.distance(N)),12001)
        theta=np.maximum(grid-JOIN,0.)/RADIUS
        a,b=np.cos(theta)[:,None],np.sin(theta)[:,None]
        xyz=(np.minimum(grid,JOIN)[:,None]+RADIUS*b)*t+RADIUS*(1.-a)*n
        vel=a*t+b*n
        det=float(n[0]*t[2]-t[0]*n[2])
        assert xyz[0,2]<-40. and xyz[-1,2]>320. and vel[:,2].min()>0
        assert det<0 and t[0]<0 and n[0]<0 and theta.max()<math.pi/2
        slope=vel[:,0]/vel[:,2]
        second=np.where(grid<=JOIN,0.,det/(RADIUS*vel[:,2]**3))
        def flips(v):
            signs=np.sign(v[v!=0.]); return int(np.sum(signs[:-1]!=signs[1:]))
        assert np.max(abs(np.linalg.norm(vel,axis=1)-1))<1e-12 and np.max(slope)<0
        assert not flips(slope) and not flips(second)
        return dict(parameter='s in metres, d = axial depth along the opening gate; coordinates fixed in world space',
                    formula='Line P0+s*T; then J+R*(sin(u)*T+(1-cos(u))*B), u=(s-join)/R, J=P0+join*T',
                    join_continuity='C1; single prescribed curvature step at tangency; no internal spline knots',
                    P0=self.zero.tolist(),T=self.T.tolist(),B=self.B.tolist(),T_dot_B=float(self.T@self.B),
                    join_m=JOIN,join_depth_m=float(JOIN*t[2]),radius_m=RADIUS,curvature_per_m=[0.,1/RADIUS],
                    speed_m_s=SPEED,speed_kmh=3.6*SPEED,turn_angle_deg=math.degrees((self.distance(N-1)-JOIN)/RADIUS),
                    requested_depth_m=[-40,320],tested_depth_m=xyz[[0,-1],2].tolist(),stations=len(grid),
                    vx_vd_coefficients=[t.tolist(),n.tolist()],min_depth_rate=float(vel[:,2].min()),
                    dx_dd_range=[float(slope.min()),float(slope.max())],lateral_derivative_sign_changes=flips(slope),
                    d2x_dd2='0 then determinant / (R * depth_rate^3)',determinant=det,
                    lateral_curvature_sign_changes=flips(second),roll='lead with quintic ease then align to required lift')


def bake(cam,root,path):
    previous={cam:None,root:None}
    for i in range(-1,N+1):
        for off in EDGES:
            x=i+off/STEP; t=source(i)+off
            for obj,(p,q,_) in ((cam,camera_pose(x)),(root,path.pose(path.distance(x)))):
                previous[obj]=same_side(q,previous[obj])
                obj.location=p; obj.rotation_quaternion=q
                for k in ('location','rotation_quaternion'): obj.keyframe_insert(data_path=k,frame=t)
    for obj in (cam,root): linear(obj)


def effect(name,kind,vertices,faces):
    mesh=D.meshes.new(name)
    mesh.from_pydata(vertices,[],faces); mesh.update()
    obj=D.objects.new(name,mesh); S.collection.objects.link(obj)
    obj['s04_visual']=kind
    obj.visible_shadow=obj.visible_diffuse=obj.visible_glossy=False
    obj.visible_transmission=obj.visible_volume_scatter=False
    return obj


def plumes(root):
    out=[]
    for side in (-1,1):
        verts=[]; faces=[(0,1,2,3)]
        # Retain a dark gap between the two flat exhausts even at grazing angles.
        for j,(x,w,h) in enumerate(((-9.01,.64,.18),(-10.2,.63,.24),(-13.4,.56,.22),(-16.2,.58,.21),
                                    (-20.7,.40,.15),(-23.3,.36,.12),(-27.6,.02,.02))):
            for k,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                verts.append((x,side*.991+a*w,-.119+b*h))
                if j:
                    m=j*4+k; n=j*4+(k+1)%4; faces.append((m-4,m,n,n-4))
        faces.append((27,26,25,24))
        obj=effect(root.name+' / Burner '+str(side),'burner',verts,faces); obj.parent=root
        out.append(obj)
    return out


class Wake:
    # Constant topology. The three key blocks store this exposure's opening, centre and closing
    # geometry in WORLD space. Drivers are unnecessary and the render engine can sample motion
    # blur at arbitrary fractional times inside the shutter, including on nonsequential stills.
    def __init__(self,root,path,tips):
        self.path=path; self.tips=tips; self.burners=plumes(root)
        self.u=np.linspace(0,1,STATIONS+1)
        self.rings=6
        a=np.arange(self.rings)*math.tau/self.rings
        self.cs=np.cos(a); self.sn=np.sin(a)
        faces=[]
        for j in range(STATIONS):
            for k in range(self.rings):
                m=j*self.rings+k; n=j*self.rings+(k+1)%self.rings
                faces.append((m,n,n+self.rings,m+self.rings))
        self.tubes=[]
        for side in (-1,1):
            count=(STATIONS+1)*self.rings
            o=effect(root.name+' / Wingtip '+str(side),'ice',[(0,0,0)]*count,faces)
            o.cycles.use_deform_motion=True
            falloff=o.data.attributes.new('S04_Fade','FLOAT','POINT')
            falloff.data.foreach_set('value',np.repeat((1-self.u**1.65)**1.35,self.rings).astype(np.float32))
            for key in ('Centre','Open','Close'): o.shape_key_add(name=key,from_mix=False)
            sk=o.data.shape_keys; sk.use_relative=True
            for k in (1,2):
                r=sk.key_blocks[k]
                for i in range(N):
                    for j,off in enumerate(EDGES):
                        r.value=float(j==(0 if k==1 else 2)); r.keyframe_insert(data_path='value',frame=source(i)+off)
            linear(sk)
            self.tubes.append(o)
        self.group=[root,*self.burners,*self.tubes]

    def fill(self,i):
        for idx,off in zip((1,0,2),EDGES):
            s=self.path.distance(i+off/STEP)
            samples=[self.path.pose(s-u*TRAIL) for u in self.u]
            pts=np.array([p for p,*_ in samples]); rot=np.array([q.to_matrix() for _,q,*_ in samples])
            radii=(.108+.218*np.sin(self.u*math.pi)**.75)*(1-.59*self.u**3)
            ring=radii[:,None,None]*(rot[:,None,:,1]*self.cs[None,:,None]+rot[:,None,:,2]*self.sn[None,:,None])
            for o,tip in zip(self.tubes,self.tips):
                spine=pts+rot@tip
                co=np.ascontiguousarray(spine[:,None,:]+ring,dtype=np.float32).reshape(-1)
                o.data.shape_keys.key_blocks[idx].data.foreach_set('co',co)
                if idx==0: o.data.vertices.foreach_set('co',co)
        for o in self.tubes:
            o.data.shape_keys.update_tag(); o.data.update()

    def verify(self,graph,s):
        errors=[]; lengths=[]
        for o,tip in zip(self.tubes,self.tips):
            mesh=o.evaluated_get(graph).data
            coords=np.empty(len(mesh.vertices)*3,np.float32); mesh.vertices.foreach_get('co',coords)
            spine=coords.reshape(-1,self.rings,3).mean(axis=1)
            lengths.append(float(np.linalg.norm(np.diff(spine,axis=0),axis=1).sum()))
            for n in (0,STATIONS//2,STATIONS):
                p,q,*_=self.path.pose(s-self.u[n]*TRAIL)
                errors.append(math.dist(spine[n],p+np.asarray(q.to_matrix())@tip))
        assert min(lengths)>90 and max(lengths)<140 and max(errors)<.005,(lengths,errors)
        return dict(lengths_m=lengths,max_anchor_error_m=max(errors))


def prepare():
    cam,old,hidden=scene_setup()
    root,parts,pts,faces=append_jet()
    path=Flight(); bake(cam,root,path)
    tips=[]
    for side in (-1,1):
        rim=pts[side*pts[:,1]>6.779]
        tips.append(rim[rim[:,0].argmin()])
    log('Baked, measured tips',tips)
    return cam,old,hidden,root,parts,pts,faces,path,Wake(root,path,tips)


def measure(rays,shell,pos,rotation):
    # A distant surface only needs a certified lower bound. Restrict narrow phase to candidates
    # that could reduce that bound. Close passes refine ALL airframe triangles to 3 cm tolerance.
    cap=50.
    lower=cap-shell.radius-.002
    dists=box_distances(rays,pos)
    close=np.flatnonzero(dists<=cap)
    root_distance=cap; nearest=None; limiting=None; precise=[]
    for k in close[np.argsort(dists[close])]:
        if dists[k]>lower+shell.radius+.002: break
        fn=mesh_distance(rays,k)
        if not fn: continue
        d,q=fn(V(pos)); name=rays.items[k][0].name
        if d<root_distance: root_distance=d; nearest=name
        gap=d-shell.radius-.002
        if gap<min(lower,28.):
            info=shell.precise(pos,rotation,fn,tol=.03)
            precise.append(dict(object=name,**info)); gap=info['lower_m']
        if gap<lower: lower=gap; limiting=name
    return dict(lower_m=lower,limiting_object=limiting,root_distance_capped_m=root_distance,
                root_nearest=nearest,refined=precise)


def projected(cam,graph,rays,p,r,pts):
    proj=np.asarray(cam.calc_matrix_camera(graph,x=1280,y=720))@np.linalg.inv(np.asarray(cam.matrix_world))
    center=proj@np.r_[p,1.]
    verts=pts@(proj[:,:3]@r).T+center
    front=verts[:,3]>cam.data.clip_start
    ndc=verts[front,:2]/verts[front,3:4]
    inside=bool((abs(ndc)<=1).all(axis=1).any())
    center_ndc=(center[:2]/center[3]).tolist() if center[3]>cam.data.clip_start else None
    cp=cam.matrix_world.translation; delta=V(p)-cp
    occ=rays.cast(cp,[delta.normalized()],delta.length-.05)[0] if inside else None
    return dict(center=center_ndc,bounds=bounds(ndc).tolist() if len(ndc) else None,inside=inside,
                full=bool(front.all() and (abs(ndc)<1).all()),occluder=occ,range_m=delta.length)


def wing_pass(cam,root,pts,faces):
    # Evaluate the baked transforms, including the gap between shutter windows.
    tree=BVHTree.FromPolygons(pts.tolist(),faces.tolist(),all_triangles=True)
    best=math.inf
    for x in np.linspace(ENTRY-2,ENTRY,401):
        seek(source(float(x)))
        local=root.matrix_world.inverted()@cam.matrix_world.translation
        hit,normal,index,distance=tree.find_nearest(local)
        if distance<best:
            best=distance
            closest=dict(distance_m=distance,frame=float(x+1),surface_local=list(hit),camera_local=list(local),samples=401)
    log('Closest pass',closest)
    return closest


def audit(cam,old,hidden,root,parts,pts,faces,path,wake):
    from build_r22_master import SolidRays,sphere
    proof=path.proof(); log('Arc proof',proof)
    shell=Shell(pts,faces); frozen={}; dirs=list(sphere()); assert len(dirs)==64
    flyby=wing_pass(cam,root,pts,faces)
    samples=[]; frames=[]; tic=time.monotonic(); camera_dots=[]; aircraft_dots=[]
    visual=set(wake.group[1:]); last=None
    for i in range(N):
        wake.fill(i)
        for off in EDGES:
            t=source(i)+off; x=i+off/STEP; s=path.distance(x)
            seek(t); graph=C.evaluated_depsgraph_get()
            assert abs(S.frame_current_final-t)<.0001 and S.camera==cam
            assert all(o.hide_render and o.hide_viewport for o in hidden)
            world=root.evaluated_get(graph).matrix_world
            assert max(abs(h-1.) for h in world.to_scale())<1.e-5
            p=np.array(world.translation); rot=np.array(world.to_3x3())
            point,q,bank=path.pose(s); cp,cq,move=camera_pose(x)
            c=cam.matrix_world.translation; err=math.dist(point,p)
            assert err<.002 and math.dist(cp,c)<.002
            assert abs(q.dot(world.to_quaternion()))>.999999 and abs(cq.dot(cam.matrix_world.to_quaternion()))>.999999
            if last:
                camera_dots.append(cam.rotation_quaternion.dot(last[0]))
                aircraft_dots.append(root.rotation_quaternion.dot(last[1]))
            last=cam.rotation_quaternion.copy(),root.rotation_quaternion.copy()
            rays=SolidRays(graph,frozen)
            if not samples:
                inventory=coverage(rays)
                log('Inventory',inventory['solids_and_instances'],inventory['bridge_arms'])
            n=len(rays.items)-len(frozen['items'])
            skip=[k for k,(o,_) in enumerate(rays.items[:n]) if o in visual]
            rays.lo[skip]=rays.hi[skip]=1.e9
            hits=[hit for hit in rays.cast(c,dirs,160.) if hit]
            nearest=min(hits,key=lambda h:h['distance_m'])
            assert nearest['distance_m']>.45,nearest
            skip=[k for k,(o,_) in enumerate(rays.items[:n]) if o in parts]
            assert len(skip)==len(parts),(len(skip),len(parts))
            rays.lo[skip]=rays.hi[skip]=1.e9
            metrics=measure(rays,shell,p,rot)
            ndc=projected(cam,graph,rays,p,rot,pts)
            # Project the entire airframe on the bridge-normal axis. Check the
            # overhead steel and the cables on both sides of the left opening.
            extent=pts@rot[1]+p[1]
            gate=dict(y_min=float(extent.min()),y_max=float(extent.max()))
            if off==0 and abs(p[1])<65.:
                for side in (-1,1):
                    for y,sign,label in ((44.,1,'roof'),(33.3,-1,'cable')):
                        origin=V((p[0],side*y,p[2]))
                        hit=rays.cast(origin,[V((0,0,sign))],210.)[0]
                        if hit: gate[label+str(side)]=dict(z_m=p[2].item()+sign*hit['distance_m'],**hit)
            row=dict(frame=i+1,source_frame=t,offset=off,time_s=x/FPS,position=p.tolist(),rotation_wxyz=list(last[1]),
                     camera_location=list(c),camera_rotation_wxyz=list(last[0]),bank_deg=bank,camera_move=move,
                     wake=wake.verify(graph,s),ndc=ndc,bake_error_m=err,nearest_ray=nearest,arch=gate,**metrics)
            del rays
            samples.append(row)
            if off==0: frames.append(row)
            if (26<=i<=33 or i%10==0 or i==N-1) and off==0:
                log('Frame',i+1,'NDC',ndc,'bank',round(bank,3),'lower',round(row['lower_m'],3),
                    row['limiting_object'],'elapsed_s',round(time.monotonic()-tic,2))
    low=min(samples,key=lambda r:r['lower_m'])
    upper=min((w['upper_m'] for row in samples for w in row['refined']),default=None)
    log('Minimum',low['frame'],low['offset'],low['lower_m'],low['limiting_object'],'upper',upper)
    hits=sum(r['lower_m']<=0. for r in samples)
    physical=dict(sample_count=len(samples),shutter_offsets=EDGES,inventory=inventory,collision_count=hits,
                  method='Evaluated scene including instances. SolidRays AABB, metric BVH, whole airframe bounding sphere. '
                         'Refine potential minima below 28 m with triangle subdivision to 3 cm. Optical effects excluded.',
                  min_clearance_m=low['lower_m'],min_upper_witness_m=upper,frame=low['frame'],offset=low['offset'],
                  limiting_object=low['limiting_object'],threshold_m=8.,shell_radius_m=shell.radius,samples=samples)
    times=np.array([r['time_s'] for r in samples]); pos=np.array([r['position'] for r in samples])
    speeds=np.linalg.norm(np.diff(pos,axis=0),axis=1)/np.diff(times)
    banks=np.array([r['bank_deg'] for r in samples])
    proof.update(baked_speed_range_m_s=[float(speeds.min()),float(speeds.max())],
                 bank_range_deg=[float(banks.min()),float(banks.max())],min_q_dot=min(aircraft_dots),
                 max_bake_error_m=max(r['bake_error_m'] for r in samples))
    angles=np.array([[r['camera_move'][k] for k in ('yaw_deg','pitch_deg')] for r in frames])
    first=next(r['frame'] for r in samples if r['ndc']['inside'])
    peak=max(frames,key=lambda r:r['camera_move']['shock_envelope'])['frame']
    nearest=min(r['nearest_ray']['distance_m'] for r in samples)
    camera=dict(name=cam.name,dolly_length_m=21.,lens_mm=LENS,anchor=list(dolly(PASS)),pan_left_deg=PAN,
                tilt_up_deg=TILT,yaw_pitch_endpoints=angles[[0,-1]].tolist(),min_q_dot=min(camera_dots),
                smooth_max_deg_s=np.max(abs(np.diff(angles,axis=0))*FPS,axis=0).tolist(),
                smooth_max_deg_s2=np.max(abs(np.diff(angles,n=2,axis=0))*FPS**2,axis=0).tolist(),
                shake_peak_frame=peak,peak=frames[peak-1]['camera_move'],rays=len(dirs)*len(samples),
                min_ray_hit_m=nearest,radius_m=.45,collisions=sum(r['nearest_ray']['distance_m']<=.45 for r in samples))
    camera['close_pass']=flyby
    crossing=min(frames,key=lambda row:abs(row['position'][1]))
    portal=dict(near_y_m=-65.,far_y_m=65.,first_nose_frame=next(r['frame'] for r in frames if r['arch']['y_max']>=-65.),
                center_frame=crossing['frame'],center_m=crossing['position'],section=crossing['arch'],
                tail_clear_frame=next(r['frame'] for r in frames if r['arch']['y_min']>65.))
    log('Through arch',portal)
    physical['under_arch']=portal
    follow=[r['ndc'] for r in samples if r['frame']>=35]
    comp=dict(first_frame=first,ndc='[-1,1], +x right and +y up',follow_from_frame=35,
              follow_bounds=bounds(np.array([r['center'] for r in follow])).tolist(),
              key_centers={r['frame']:r['ndc']['center'] for r in frames if r['frame'] in KEYS},
              first_complete_frame=next(r['frame'] for r in frames if r['ndc']['full']))
    effects=dict(body_srgb='#2D3644',burner_srgb='#66B8FF',burners=2,wingtip_trails=2,
                 tip_local=[tip.tolist() for tip in wake.tips],history_m=TRAIL,stations=STATIONS+1,
                 keys=['Open','Centre','Close'],max_anchor_error_m=max(r['wake']['max_anchor_error_m'] for r in samples))
    asset=dict(file=str(RAPTOR),collection='F22 / Raptor Clay',root=root.name,scale=1.,
               dimensions_m=np.ptp(pts,axis=0).tolist(),solid_parts=len(parts),vertices=len(pts),triangles=len(faces),
               legacy_hidden={name:len(group) for name,group in old.items()})
    gates=dict(full_scene=len(samples)==270 and low['lower_m']>=8. and not hits,
               speed=bool(np.max(abs(speeds-SPEED))<.12),zero_s_bend=not proof['lateral_curvature_sign_changes'] and
               not proof['lateral_derivative_sign_changes'],timing=first==peak==ENTRY and frames[ENTRY-1]['ndc']['inside'],
               camera=nearest>.45 and min(camera_dots)>.99 and min(aircraft_dots)>.99,
               close_pass=.50<flyby['distance_m']<1.55,
               under_arch=portal['first_nose_frame']<crossing['frame']<portal['tail_clear_frame']<N and
               crossing['position'][0]<-170 and all(crossing['arch'].get(k,{}).get('distance_m',0.)>18.
                                                   for k in ('roof-1','roof1','cable-1','cable1')),
               framing=all(r['full'] and -.7<r['center'][0]<-.21 and -.03<r['center'][1]<.65 and not r['occluder'] for r in follow),
               trails=effects['max_anchor_error_m']<.005,legacy_hidden=all(o.hide_render and o.hide_viewport for o in hidden),
               cpu=S.cycles.device=='CPU' and S.render.threads==2 and all(os.environ[k]==v for k,v in CPU_ENV.items()))
    log('Camera',camera,'composition',comp,'speed',proof['baked_speed_range_m_s'],'gates',gates)
    assert all(gates.values()),gates
    data=dict(shot='S04',master=str(MASTER),blender=bpy.app.version_string,
              priority='BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW',threads=S.render.threads,device=S.cycles.device,
              isolation={k:os.environ[k] for k in [*REDIRECT,*CPU_ENV]},fps=FPS,frame_count=N,duration_s=N/FPS,
              source_frames=[FIRST,LAST],source_formula='235 + 75*i/89',shutter=SHUTTER,motion_blur_position='CENTER',
              resolution=[1280,720],key_frames=KEYS,asset=asset,effects=effects,camera=camera,motion=proof,
              flight_clearance=physical,composition=comp,frames=frames,gates=gates)
    dump(TMP/'geometry.json',data)


def clay(parts,wake):
    from render_angles_r19 import configure_cycles_gpu
    r,c=S.render,S.cycles
    backend,devices=configure_cycles_gpu(S,preferred_backend='OPTIX')
    log('Cycles',backend,devices)
    assert backend=='OPTIX' and len(devices)==1 and '2070 SUPER' in devices[0]
    r.threads_mode='FIXED'; r.threads=2
    r.resolution_x,r.resolution_y,r.resolution_percentage=1280,720,100
    r.fps,r.fps_base=30,1.
    r.use_motion_blur,r.motion_blur_shutter,r.use_persistent_data=True,SHUTTER,True
    timing=c if hasattr(c,'motion_blur_position') else r
    timing.motion_blur_position='CENTER'
    r.film_transparent=False
    r.image_settings.file_format='PNG'; r.image_settings.color_mode='RGB'; r.image_settings.color_depth='8'
    r.image_settings.compression=15
    c.samples=8; c.use_adaptive_sampling=True; c.adaptive_threshold=.05; c.use_auto_tile=True; c.tile_size=512
    c.max_bounces,c.diffuse_bounces,c.glossy_bounces,c.transmission_bounces,c.volume_bounces=3,2,1,0,0
    c.transparent_max_bounces=max(12,c.transparent_max_bounces)
    c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.denoising_use_gpu=False
    c.denoising_prefilter='FAST'
    if hasattr(c,'denoising_quality'): c.denoising_quality='FAST'
    S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'
    S.view_settings.exposure=.22; S.view_settings.gamma=1
    for vl in S.view_layers: vl.material_override=None; vl.samples=0
    S.world=D.worlds.new('S04 cool skylight'); S.world.use_nodes=True
    bg=next(n for n in S.world.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs[0].default_value=(.68,.79,.96,1); bg.inputs[1].default_value=.72
    sun=D.lights.new('S04 key','SUN'); sun.energy=3.25; sun.angle=rad(7); sun.color=(1,.966,.90)
    key=D.objects.new(sun.name,sun); S.collection.objects.link(key)
    key.rotation_euler=V((.78,.36,-.88)).to_track_quat('-Z','Y').to_euler()
    def shader(name,color,glow=False):
        m=D.materials.new(name); m.use_nodes=True
        nt=m.node_tree; nt.nodes.clear()
        if glow:
            b=nt.nodes.new('ShaderNodeEmission'); b.inputs[0].default_value=(*color,1); b.inputs[1].default_value=4.4
            m.cycles.emission_sampling='NONE'
        else:
            b=nt.nodes.new('ShaderNodeBsdfPrincipled'); b.inputs['Roughness'].default_value=.55
            ao=nt.nodes.new('ShaderNodeAmbientOcclusion'); ao.samples=1; ao.inputs['Distance'].default_value=4
            ao.inputs['Color'].default_value=(*color,1); nt.links.new(ao.outputs[0],b.inputs['Base Color'])
        nt.links.new(b.outputs[0],nt.nodes.new('ShaderNodeOutputMaterial').inputs[0]); return m
    white=shader('S04 frost',(.68,.71,.75))
    def material(label,rgb,strength=0.,mist=False):
        rgba=tuple(((v/255+.055)/1.055)**2.4 for v in rgb)+(1.,)
        mat=D.materials.new('S04 / '+label); mat.use_nodes=True
        nt=mat.node_tree; nt.nodes.clear()
        def node(kind): return nt.nodes.new('ShaderNode'+kind)
        if not strength:
            shader=node('BsdfPrincipled'); shader.inputs['Base Color'].default_value=rgba
            shader.inputs['Roughness'].default_value=.78
            shader.inputs['Specular IOR Level'].default_value=.08
            # Keep a dark, legible slate silhouette against sunlit trusswork.
            fill=node('Emission'); fill.inputs['Color'].default_value=rgba; fill.inputs['Strength'].default_value=.48
            matte=node('MixShader'); matte.inputs[0].default_value=.46
            nt.links.new(shader.outputs[0],matte.inputs[1]); nt.links.new(fill.outputs[0],matte.inputs[2]); shader=matte
        else:
            mat.cycles.emission_sampling='NONE'
            shader=node('Emission'); shader.inputs['Color'].default_value=rgba
            shader.inputs['Strength'].default_value=strength
            if mist:
                attr=node('Attribute'); attr.attribute_name='S04_Fade'
                alpha=node('Math'); alpha.operation='MULTIPLY'; alpha.inputs[1].default_value=.37
                nt.links.new(attr.outputs['Fac'],alpha.inputs[0])
                mix=node('MixShader'); nt.links.new(alpha.outputs[0],mix.inputs[0])
                nt.links.new(node('BsdfTransparent').outputs[0],mix.inputs[1])
                nt.links.new(shader.outputs[0],mix.inputs[2]); shader=mix
            else:
                # AgX rolls high emissions toward white. Preserve the ice-blue hue
                # and roll from a bright nozzle to a blue tip in local +X.
                tint=node('Gamma'); tint.inputs[0].default_value=rgba; tint.inputs[1].default_value=1.72
                nt.links.new(tint.outputs[0],shader.inputs['Color'])
                axis=node('SeparateXYZ'); nt.links.new(node('TexCoord').outputs['Generated'],axis.inputs[0])
                heat=node('Math'); heat.operation='POWER'; heat.inputs[1].default_value=3.
                nt.links.new(axis.outputs['X'],heat.inputs[0])
                ramp=node('Math'); ramp.operation='MULTIPLY_ADD'
                ramp.inputs[1].default_value=strength-.88; ramp.inputs[2].default_value=.88
                nt.links.new(heat.outputs[0],ramp.inputs[0]); nt.links.new(ramp.outputs[0],shader.inputs['Strength'])
        nt.links.new(shader.outputs[0],node('OutputMaterial').inputs['Surface'])
        return mat
    slate=material('#2D3644',(45,54,68))
    visual={'burner':material('#66B8FF',(102,184,255),3.6),'ice':material('wingtip ice',(146,211,255),2.65,True)}
    for o in D.objects:
        if o.type not in GEOMETRY: continue
        mat=slate if o in parts else visual.get(o.get('s04_visual',''),white)
        if not o.material_slots: o.data.materials.append(mat)
        for slot in o.material_slots: slot.link='OBJECT'; slot.material=mat
    assert all(all(s.material==slate for s in o.material_slots) for o in parts)
    assert all(o.active_material==visual[o['s04_visual']] for o in wake.group[1:])


    assert c.device=='GPU' and c.samples==8 and r.threads==2 and c.denoiser=='OPENIMAGEDENOISE' and not c.denoising_use_gpu
    return dict(backend=backend,devices=devices,threads=r.threads,samples=c.samples,denoiser=c.denoiser,
                denoising_gpu=c.denoising_use_gpu,prefilter=c.denoising_prefilter,quality=getattr(c,'denoising_quality',None))


def render_pass(mode,cam,old,hidden,root,parts,pts,faces,path,wake):
    ref=read(AUDIT); assert ref['passed'] and ref['script']==fingerprint(SCRIPT)
    settings=clay(parts,wake)
    schedule=KEYS if mode=='keys' else range(1,N+1)
    folder=OUT/'key_check' if mode=='keys' else TMP/'frames720'
    assert folder.resolve()==folder
    folder.mkdir(exist_ok=True)
    times=[]
    for f in schedule:
        i=f-1; row=ref['frames'][i]
        wake.fill(i); seek(source(i)); C.view_layer.update()
        assert S.camera==cam and all(o.hide_render and o.hide_viewport for o in hidden)
        for obj,loc,quat in ((cam,'camera_location','camera_rotation_wxyz'),(root,'position','rotation_wxyz')):
            assert math.dist(obj.matrix_world.translation,row[loc])<.002
            assert abs(obj.matrix_world.to_quaternion().dot(Q(row[quat])))>.999999
        wake.verify(C.evaluated_depsgraph_get(),path.distance(i))
        file=folder/f'f{f:04d}.png'
        assert file.resolve()==file
        S.render.filepath=str(file)
        start=time.monotonic(); status=bpy.ops.render.render(write_still=True)
        assert 'FINISHED' in status and file.is_file() and file.stat().st_size>1000
        times.append(round(time.monotonic()-start,3))
        log('Frame',f,'seconds',times[-1])
    dump(TMP/'render.json',dict(settings=settings,frames=list(schedule),seconds=times,total_render_s=sum(times)))


def encode():
    ffmpeg,ffprobe=map(shutil.which,('ffmpeg','ffprobe'))
    if not ffmpeg or not ffprobe: raise FileNotFoundError('ffmpeg and ffprobe required')
    target=OUT/'S04_v2_clay_720p_30fps.mp4'
    assert target.resolve()==target
    clip=TMP/target.name
    vf='scale=out_color_matrix=bt709:out_range=tv,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv'
    cmd=[ffmpeg,'-nostdin','-loglevel','error','-framerate','30','-start_number','1','-i',TMP/'frames720/f%04d.png',
         '-frames:v',str(N),'-an','-vf',vf,'-c:v','libx264','-threads','2','-crf','18','-pix_fmt','yuv420p',
         '-x264-params','colorprim=bt709:transfer=bt709:colormatrix=bt709','-colorspace','bt709',
         '-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',clip]
    subprocess.run(cmd,check=True,**subprocess_settings())
    meta=json.loads(subprocess.check_output([ffprobe,'-v','error','-select_streams','v:0','-count_frames','-show_streams','-of','json',clip],
                                            **subprocess_settings()))['streams'][0]
    assert meta['avg_frame_rate']=='30/1' and int(meta['nb_frames'])==int(meta['nb_read_frames'])==N and abs(float(meta['duration'])-3.)<1e-4
    assert (meta['width'],meta['height'],meta['codec_name'],meta['pix_fmt'])==(1280,720,'h264','yuv420p')
    assert all(meta.get(k)=='bt709' for k in ('color_space','color_transfer','color_primaries'))
    os.replace(clip,target); log('Verified BT.709 H.264',target,target.stat().st_size)
    return dict(path=str(target),fingerprint=fingerprint(target),ffprobe=meta)


def worker():
    args=sys.argv[sys.argv.index('--')+1:]
    if args==['check']:
        assert '--cycles-device' not in sys.argv and all(os.environ[k]==v for k,v in CPU_ENV.items())
        S.cycles.device='CPU'
        return audit(*prepare())
    assert args in (['keys','--cycles-device','OPTIX'],['render','--cycles-device','OPTIX'])
    return render_pass(args[0],*prepare())


if __name__=='__main__':
    if not __debug__: raise SystemExit('Audits require assertions. Do not use -O.')
    if 'bpy' in sys.modules: worker()
    else: main(sys.argv[1] if len(sys.argv)==2 else 'check' if len(sys.argv)==1 else '')
