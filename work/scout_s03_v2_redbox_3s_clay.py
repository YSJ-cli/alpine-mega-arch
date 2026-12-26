"""Ochre reversal. python -B work/scout_s03_v2_redbox_3s_clay.py [check|keys|render].
The default job loads both assets in memory, evaluates geometry on CPU, and never renders.
Only explicit keys/render jobs can initialize Cycles devices after a matching passed audit.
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
TMP=ROOT/'.tmp_s03_v2_redbox'
BASE=ROOT/'outputs/Alpine_Transit_30s'
MASTER=BASE/'MX_assets_r22_1_master_30fps.blend'
RAPTOR=BASE/'MX_f22_raptor_clay.blend'
F22_SHA='fe951ee562adbec98012a03b4e8c0daa624b0202d3c15e4ce3ec964bde3041a9'
R22=BASE/'trailer_r22'

OUT=R22/'s03_v2_redbox_3s_clay'
AUDIT=OUT/'s03_v2_redbox_3s_audit.json'
KEYS=(1,32,37,40,42,47,66,90)
BLENDER=Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
REDIRECT=('TEMP TMP TMPDIR HOME USERPROFILE APPDATA LOCALAPPDATA XDG_CACHE_HOME XDG_CONFIG_HOME '
          'XDG_DATA_HOME XDG_STATE_HOME BLENDER_USER_RESOURCES BLENDER_USER_CONFIG BLENDER_USER_DATAFILES '
          'BLENDER_USER_SCRIPTS BLENDER_USER_EXTENSIONS BLENDER_USER_CACHE OPTIX_CACHE_PATH CUDA_CACHE_PATH NVIDIA_CACHE_PATH '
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
    (TMP/'.s03_owner').write_text(str(os.getpid()),encoding='ascii')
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


def subprocess_settings():
    return dict(cwd=TMP,creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)


def gate(mode):
    # Query only matching Blender PIDs. No process or lock file is ever modified.
    q="""$ErrorActionPreference='Stop'
    $b = Get-CimInstance Win32_Process -Filter \"Name='blender.exe'\"
    $blockers = @($b | Where-Object { $_.CommandLine -match 'alpine-mega-arch' -and $_.CommandLine -match 'OPTIX|CUDA' })
    Write-Output $blockers.Count"""
    start=time.monotonic(); attempt=0
    os.environ['PSModuleAnalysisCachePath']=str(TMP/'module-cache')
    while True:
        attempt+=1
        if mode!='check':
            query=['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-Command',q]
            count=int(subprocess.check_output(query,**subprocess_settings()).strip())
            busy=(ROOT/'.tmp_s04_v2_clay').exists()
        else: count=0; busy=False
        mem=(ctypes.c_uint64*8)(); mem[0]=ctypes.sizeof(mem)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(mem): raise ctypes.WinError()
        ram=mem[2]/2**30
        log(mode,'free GiB',round(ram,2),'S04 active',busy if mode!='check' else 'CPU only','GPU matches',count)
        if ram>=9 and not busy and not count:
            return dict(available_gib=ram,threshold_gib=9,polls=attempt,wait_s=time.monotonic()-start,
                        checked_gpu=mode!='check',s04_exists=busy if mode!='check' else None,
                        matching_blender=count if mode!='check' else None,at=time.strftime('%Y-%m-%dT%H:%M:%S%z'))
        time.sleep(10)


def launch(mode):
    cmd=[BLENDER,'-b','--factory-startup','--offline-mode','--disable-autoexec','--disable-crash-handler',
         '--disable-abort-handler','--python-exit-code','9','--threads','2',MASTER,'-P',SCRIPT,'--',mode]
    if mode=='check':
        assert all(os.environ[k]==v for k,v in CPU_ENV.items())
    else:
        assert mode in ('keys','render')
        cmd+=['--cycles-device','OPTIX']
    ram=gate(mode)
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,**subprocess_settings()) as proc:
        for raw in proc.stdout:
            line=raw.decode('utf8',errors='replace').rstrip()
            if line and not line.startswith('Fra:') and ' | ' not in line: log(line)
        rc=proc.wait()
        if rc: raise subprocess.CalledProcessError(rc,cmd)
    return list(map(str,cmd)),ram


def keyfiles():
    folder=OUT/'key_check'
    pngs=sorted(folder.glob('f*.png'))
    assert [p.name for p in pngs]==[f'f{f:04d}.png' for f in KEYS]
    return {p.name:fingerprint(p) for p in pngs}


def main(mode):
    if mode not in ('check','keys','render'): raise SystemExit('Expected check, keys or render')
    isolate(mode); start=time.monotonic()
    try:
        script=fingerprint(SCRIPT)
        compile_cmd=[sys.executable,'-B','-m','py_compile',str(SCRIPT)]
        compiler=subprocess.run(compile_cmd,check=True,**subprocess_settings())
        log('py_compile exit',compiler.returncode)
        before=protect()
        log('Verified protected files before',len(before))
        if mode!='check':
            data=read(AUDIT)
            assert data['passed'] and data['script']==script and data['protected']['after']==before
            if mode=='render': assert data['keys']['files']==keyfiles()
        try:
            cmd,state=launch(mode)
            if mode=='check':
                data=read(TMP/'geometry.json')
                data.update(script=script,blender_command=cmd,blender_exit_code=0,preflight=state,
                            py_compile=dict(command=compile_cmd,exit_code=compiler.returncode),
                            protected=dict(before=before,count=len(before)),gpu_used_for_check=False)
            else:
                stage=read(TMP/'stage.json')
                stage.update(blender_command=cmd,preflight=state,script=script)
                if mode=='keys': stage['files']=keyfiles()
                else: stage['movie']=encode()
                data[mode]=stage
        finally:
            after=protect()
            assert before==after and fingerprint(SCRIPT)==script
            log('Protected files unchanged',len(after))
    finally:
        assert TMP.resolve()==Path('D:/alpine-mega-arch/.tmp_s03_v2_redbox')
        assert not TMP.is_symlink() and not TMP.is_junction()
        assert (TMP/'.s03_owner').read_text(encoding='ascii')==str(os.getpid())
        shutil.rmtree(TMP)
        assert not TMP.exists()
        log('Removed',TMP)
    data['tmp_cleaned']=not TMP.exists()
    data['protected'].update(after=after,unchanged=data['protected']['before']==after)
    data.setdefault('wall_seconds',{})[mode]=time.monotonic()-start
    data['gates'].update(syntax=compiler.returncode==0,protection_cleanup=data['protected']['unchanged'] and data['tmp_cleaned'])
    data['passed']=all(data['gates'].values())
    assert data['passed']
    OUT.mkdir(exist_ok=True)
    dump(AUDIT,data)
    log('Verified',AUDIT,data['wall_seconds'])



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


N,FPS,FIRST,LAST,SHUTTER=90,30,230,319,.21
STEP=1.
EDGES=(-SHUTTER/2,0.,SHUTTER/2)
RIDGE='R21 / OTS Foreground Ridge'
RIDGE_OBJ='R21 / OTS Sastrugi Ridge'
FEET=(-296.,-136.,87.086)
EYE=(*FEET[:2],FEET[2]+1.65)
TOWER=(0.,0.,308.)
PASS=39
RADIUS,SPEED=312.,382.
HEADING,CLIMB,INCLINATION=-3.,13.,11.7
LATERAL,HEIGHT=30.,22.
rad=math.radians
OLD=('Atlas','Atlas_Freight','Kestrel.0','Kestrel.1','Kestrel.2','Pika','Pika_Service','Tern')
GEOMETRY={'MESH','CURVE','FONT','SURFACE'}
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


# Angles measured from +X toward +Y. Increasing azimuth pans screen-left.
ANGLES=((0,-138.35,16.1,-.15),(13,-135.05,16.5,-.12),(25,-131.55,16.15,-.14),
        (32,-130.2,16.1,-.25),(35,-128.1,16.5,-.15),(37,-123.,18.6,.8),
        (38,-115.,21.5,1.4),(39,-103.,24.3,1.8),(40,-86.,26.0,1.1),
        (41,-68.,26.7,-.7),(42,-53.,26.4,-2.2),(44,-32.,24.8,-3.6),
        (47,-15.,22.85,-3.8),(51,-3.8,22.4,-2.7),(56,3.7,23.5,-1.4),
        (63,9.,28.3,.65),(71,14.,33.75,1.05),(80,18.9,37.1,.25),(89,21.1,38.,-.6))
yaw,pitch,roll=[pchip([(a[0],a[j]) for a in ANGLES]) for j in (1,2,3)]


def eye_pose(i):
    t=i/FPS; dt=(i-PASS)/FPS
    def gust(phi):
        return sum(w*math.sin(math.tau*t*f+phi*j) for j,(w,f) in enumerate(((.54,.71),(.24,1.9),(.15,4.1),(.07,7.2)),1))
    impact=smooth((dt+.045)/.075)*math.exp(-max(0.,dt-.03)/.12)
    def kick(phi): return impact*(.68*math.sin(64*dt+phi)+.32*math.sin(91*dt+phi*.4))
    lean=smooth((dt+.045)/.15)*(1-smooth((dt-.105)/.46))
    p=V(EYE)+V((.011*gust(.3)+.014*kick(.3),.125*lean+.008*gust(.9),
                .012*math.sin(3.3*t)-.041*lean+.009*kick(1.5)))
    y=yaw(i)+.084*gust(.8)+.96*kick(.57)
    h=pitch(i)+.16*gust(.45)+1.46*kick(1.55)
    r=roll(i)+.13*gust(2.)+2.05*kick(-1.)
    q=Q(Z,rad(y-90))@Q(X,rad(90+h))@Q(Z,rad(r))
    assert math.dist(p,EYE)<.15
    return p,q.normalized(),(y,h,r)


class Arc:
    # Positive arc length is forward. Acceleration points to a single immutable centre.
    def __init__(self):
        y,p,b=map(rad,(HEADING,CLIMB,INCLINATION))
        forward=np.array([math.cos(y),math.sin(y),0.]); left=np.array([-math.sin(y),math.cos(y),0.])
        up=np.array([0.,0.,1.])
        self.T=forward*math.cos(p)+up*math.sin(p)
        lift=up*math.cos(p)-forward*math.sin(p)
        self.N=left*math.sin(b)+lift*math.cos(b)
        self.axis=np.cross(self.T,self.N)
        self.center=EYE-LATERAL*left+HEIGHT*lift+RADIUS*self.N
        self.basis=Q(Z,y)@Q(Y,-p)@Q(X,-b)
        assert abs(self.T@self.N)<1.e-12 and abs(np.linalg.norm(self.axis)-1)<1.e-12

    def distance(self,x): return (x-PASS)*SPEED/FPS

    def pose(self,s):
        a=s/RADIUS; sn,cs=math.sin(a),math.cos(a)
        p=self.center+RADIUS*(sn*self.T-cs*self.N)
        tangent=cs*self.T+sn*self.N
        # Parallel transport through the vertical. Show the belly as the port wing lifts.
        trim=1.+35.*smooth((s+215.)/220.)-35.*smooth((s-25.)/243.)
        q=(self.basis@Q(Y,-a)@Q(X,rad(trim))).normalized()
        assert math.dist(q@X,tangent)<1.e-5
        return p,q,trim,tangent


def bake(cam,jet,path):
    prev={}; dots=[]
    for i in range(N):
        for off in EDGES:
            x=i+off; frame=source(x)
            cp,cq,_=eye_pose(x); jp,jq,*_=path.pose(path.distance(x))
            for obj,pos,quat in ((cam,cp,cq),(jet,jp,jq)):
                q=same_side(quat,prev.get(obj))
                if obj in prev: dots.append(prev[obj].dot(q))
                prev[obj]=q.copy()
                obj.location=pos; obj.rotation_quaternion=q
                for prop in ('location','rotation_quaternion'): obj.keyframe_insert(data_path=prop,frame=frame)
    for obj in (cam,jet): linear(obj)
    assert min(dots)>.94
    return min(dots)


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


def seek(f): S.frame_set(math.floor(f),subframe=f-math.floor(f))


def scene_setup():
    S.timeline_markers.clear()
    S.compositing_node_group=None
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
    cam=D.objects.new('S03 / Ochre',D.cameras.new('S03 / 36mm gate'))
    S.collection.objects.link(cam); S.camera=cam
    cam.rotation_mode='QUATERNION'
    d=cam.data; d.sensor_fit='HORIZONTAL'; d.sensor_width=36.
    d.clip_start=.08; d.clip_end=68000.; d.shift_x=d.shift_y=0.; d.dof.use_dof=False
    d.lens=20.
    ridge=D.collections[RIDGE]; ridge.hide_render=ridge.hide_viewport=True
    legacy={o for n in OLD for o in (D.objects[n],*D.objects[n].children_recursive)}
    hidden=legacy|{o for o in S.objects if weather(o)}
    hide(hidden)
    seek(source(PASS))
    return cam,hidden



def rail():
    rail_segments=[('east',V((-294.81,-136.42,87.086)),V((-294.81,-135.,87.086))),
                   ('lip',V((-301.9,-136.49,87.086)),V((-294.81,-136.49,87.086)))]
    rail_col = D.collections.new("R22.3 / RedBox Edge Rail")
    S.collection.children.link(rail_col)
    rail_objs = []

    def add_tube(name: str, p0: V, p1: V, radius: float, segs: int = 12):
        vec = p1 - p0
        if vec.length < 1e-4:
            return None
        rot = vec.to_track_quat("Z", "Y").to_matrix()
        verts = []
        for end in (p0, p1):
            for i in range(segs):
                a = math.tau * i / segs
                verts.append(tuple(end + rot @ V((math.cos(a) * radius, math.sin(a) * radius, 0.0))))
        faces = [(i, (i + 1) % segs, segs + (i + 1) % segs, segs + i) for i in range(segs)]
        faces.append(tuple(reversed(range(segs))))
        faces.append(tuple(range(segs, 2 * segs)))
        me = D.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.update()
        me.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
        ob = D.objects.new(name, me)
        rail_col.objects.link(ob)
        rail_objs.append(ob)
        return ob

    for label, p_start, p_end in rail_segments:
        span = (p_end - p_start).length
        n_posts = max(2, int(math.ceil(span / 1.5)) + 1)
        for i in range(n_posts):
            bp = p_start.lerp(p_end, i / (n_posts - 1))
            add_tube(f"RB / post {label}", bp, bp + V((0.0, 0.0, 1.00)), 0.012)
        add_tube(f"RB / top {label}", p_start + V((0.0, 0.0, 1.00)), p_end + V((0.0, 0.0, 1.00)), 0.012)
        add_tube(f"RB / mid {label}", p_start + V((0.0, 0.0, 0.50)), p_end + V((0.0, 0.0, 0.50)), 0.011)

    return set(rail_objs)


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
    assert cables==32 and clamps==480 and len(arms)==4 and atlas==0,(cables,clamps,arms,atlas)
    assert all(any(k.startswith(code+' ') for k in counts) for code in ('01','02','04','06','45','53','94'))
    return dict(solids_and_instances=len(rays.items),collections=counts,main_strands=cables,
                clamp_parts=clamps,bridge_arms=arms,atlas_objects=atlas,hidden_ridge=RIDGE_OBJ)


STATIONS=48
TRAIL=108.


def effect(name,kind,vertices,faces):
    mesh=D.meshes.new(name)
    mesh.from_pydata(vertices,[],faces); mesh.update()
    obj=D.objects.new(name,mesh); S.collection.objects.link(obj)
    obj['s03_visual']=kind
    obj.visible_shadow=obj.visible_diffuse=obj.visible_glossy=False
    obj.visible_transmission=obj.visible_volume_scatter=False
    return obj


def plumes(root):
    out=[]
    for side in (-1,1):
        verts=[]; faces=[(0,1,2,3)]
        for j,(x,w,h) in enumerate(((-9.01,.68,.195),(-10.2,.61,.235),(-12.8,.45,.21),(-14.2,.49,.22),
                                    (-16.1,.31,.15),(-17.3,.33,.14),(-19.8,.02,.02))):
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
            falloff=o.data.attributes.new('S03_Fade','FLOAT','POINT')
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
            radii=(.105+.22*np.sin(self.u*math.pi)**.75)*(1-.59*self.u**3)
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
        assert min(lengths)>90 and max(lengths)<140 and max(errors)<.06,(lengths,errors)
        return dict(lengths_m=lengths,max_anchor_error_m=max(errors))


def solid_scene(graph,frozen,parts,visual):
    from build_r22_master import SolidRays
    rays=SolidRays(graph,frozen)
    # Only exclude the test object and its optical effects from its own collision test.
    n=len(rays.items)-len(frozen['items'])
    skip=[k for k,(o,_) in enumerate(rays.items[:n]) if o in parts or o in visual]
    assert len(skip)==len(parts)+4,(len(skip),len(parts))
    rays.lo[skip]=rays.hi[skip]=1.e9
    rays.excluded=skip
    return rays


def measure(rays,shell,pos,rotation):
    # A distant surface only needs a certified lower bound. Restrict narrow phase to candidates
    # that could reduce that bound. Close passes refine ALL airframe triangles to 5 cm tolerance.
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
        if gap<min(lower,22.):
            info=shell.precise(pos,rotation,fn,tol=.05)
            precise.append(dict(object=name,**info)); gap=info['lower_m']
        if gap<lower: lower=gap; limiting=name
    return dict(lower_m=lower,limiting_object=limiting,root_distance_capped_m=root_distance,
                root_nearest=nearest,refined=precise)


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
    assert swept>=.55 and nearest['distance_m']>=.55 and not collisions,(nearest,swept,collisions)
    return dict(ray_count=len(hits),nearest=nearest,collisions=collisions,
                sweep=dict(length_m=length,segment_hit=segment,lower_m=swept,**witness),
                camera_to_airframe_lower_m=math.dist(pos,jet_pos)-shell.radius)


def prepare():
    cam,hidden=scene_setup(); rails=rail()
    jet,parts,pts,faces=append_jet()
    path=Arc(); dot=bake(cam,jet,path)
    tips=[]
    for side in (-1,1):
        tip=pts[side*pts[:,1]>6.779]
        tips.append(tip[tip[:,0].argmin()])
    wake=Wake(jet,path,tips)
    log('Baked / tips',tips)
    return cam,hidden,rails,jet,parts,pts,faces,path,dot,wake


def composition(cam,rays,p,rot,pts,f):
    cp=cam.matrix_world.translation
    m=np.asarray(cam.calc_matrix_camera(rays.graph,x=1280,y=720))@np.linalg.inv(np.asarray(cam.matrix_world))
    def project(x):
        v=m@np.r_[x,1.]
        return (.5+.5*v[:2]/v[3]).tolist() if v[3]>.08 else None
    clip=pts@(m[:,:3]@rot).T+(m@np.r_[p,1.])
    assert clip[:,3].min()>.08
    uv=.5+.5*clip[:,:2]/clip[:,3,None]
    bb=bounds(uv)
    visible=bool(((uv>=0)&(uv<=1)).all(axis=1).any())
    target=V(p)-cp
    hit=rays.cast(cp,[target.normalized()],target.length-.05)[0] if visible else None
    # Ray grid on every frame, twice as dense on all keyframes. Additional 64 rays are spherical.
    w,h=(41,19) if f in KEYS else (21,10)
    coords=[(a/(w-1),.25+.75*b/(h-1)) for a in range(w) for b in range(h)]
    q=cam.matrix_world.to_quaternion()
    dirs=[q@V(((u-.5)*1.8,(v-.5)*1.0125,-1.)).normalized() for u,v in coords]
    hits=rays.cast(cp,dirs,30.)
    foreground=[dict(uv=uv,**hit) for uv,hit in zip(coords,hits) if hit]
    solids=[h for h in foreground if not h['object'].startswith('RB /')]
    return dict(center=project(p),bounds=bb.tolist(),width_px=float(np.ptp(uv[:,0])*1280),
                height_px=float(np.ptp(uv[:,1])*720),range_m=target.length,in_frame=visible,
                occluder=hit,crown=project(TOWER),tower_mid=project((0.,0.,220.)),south_arm=project((-65.,-384.,90.)),
                upper_rays=len(dirs),upper_solid_hits=len(solids),rail_hits=len(foreground)-len(solids),examples=solids[:2])


def audit(cam,hidden,rails,jet,parts,pts,faces,path,dot,wake):
    from build_r22_master import sphere
    dirs=list(sphere()); assert len(dirs)==64
    frozen={}; shell=Shell(pts,faces); samples=[]; rows=[]; previous=None; inventory=None
    start=time.monotonic(); yaws=[]; prior={}; dots=[]
    for i in range(N):
        wake.fill(i)
        for off in EDGES:
            x=i+off; seek(source(x)); graph=C.evaluated_depsgraph_get()
            assert S.camera==cam and D.collections[RIDGE].hide_render and all(o.hide_render and o.hide_viewport for o in hidden)
            rays=solid_scene(graph,frozen,parts,set(wake.group))
            if inventory is None:
                inventory=coverage(rays)
                assert rails<={o for o,_ in rays.items}
                inventory.update(rail_parts=len(rails),excluded_from_environment=len(rays.excluded))
                log('Solids',inventory['solids_and_instances'],'Cables',inventory['main_strands'],'clamps',inventory['clamp_parts'])
            s=path.distance(x); expected,q,trim,tangent=path.pose(s)
            cp,cq,angles=eye_pose(x); cm=cam.matrix_world; jm=jet.matrix_world
            assert math.dist(cp,cm.translation)<.002 and abs(cq.dot(cm.to_quaternion()))>.999999
            assert abs(q.dot(jm.to_quaternion()))>.999999 and math.dist(jm.to_scale(),(1,1,1))<1.e-5
            for o in (cam,jet):
                value=o.rotation_quaternion.normalized()
                if o in prior: dots.append(value.dot(prior[o]))
                prior[o]=value
            p=np.array(jm.translation); rot=np.array(jm.to_3x3()); err=math.dist(p,expected)
            assert err<.002 and math.dist(rot[:,0],tangent)<.0001
            result=measure(rays,shell,p,rot)
            data=dict(frame=i+1,shutter_offset=off,source=source(x),time_s=x/FPS,position=p.tolist(),
                      rotation_wxyz=list(jet.rotation_quaternion),trim_roll_deg=trim,bake_error_m=err,
                      radius_error_m=abs(math.dist(p,path.center)-RADIUS),wake=wake.verify(graph,s),**result)
            samples.append(data)
            if result['lower_m']<10: log('UNSAFE',i+1,off,result['lower_m'],result['refined'][-1:])
            if off==0:
                camera=camera_clearance(rays,dirs,cam,previous,p,shell)
                previous=cm.translation.copy()
                ground=rays.cast(previous,[-Z],2.)[0]
                assert ground and 'Ochre' in ground['object'] and abs(ground['distance_m']-1.65)<.15,ground
                ndc=composition(cam,rays,p,rot,pts,i+1)
                forward=cm.to_quaternion()@(-Z)
                yaws.append(math.degrees(math.atan2(forward.y,forward.x)))
                row=dict(frame=i+1,time_s=i/FPS,source=source(i),camera_location=list(previous),
                         rotation_wxyz=list(cam.rotation_quaternion),yaw_pitch_roll_deg=angles,
                         delta_eye_m=math.dist(EYE,previous),camera=camera,ground=ground,jet=data,ndc=ndc)
                rows.append(row)
                if (i+1 in KEYS or i%10==0 or ndc['upper_solid_hits'] or ndc['occluder']):
                    log('Frame',i+1,'NDC',[round(v,3) for v in ndc['center']],round(ndc['range_m'],1),
                        'near',round(result['lower_m'],1),'upper',ndc['upper_solid_hits'],ndc['examples'][:1],
                        'LOS',ndc['occluder'],'sec',round(time.monotonic()-start,1))
            del rays
    closest=min(samples,key=lambda d:d['lower_m'])
    visible=[r['frame'] for r in rows if r['ndc']['in_frame']]
    near=min(rows,key=lambda r:r['ndc']['range_m'])
    upper=sum(r['ndc']['upper_solid_hits'] for r in rows)
    occlusion=[r['frame'] for r in rows if r['ndc']['occluder']]
    delta=np.diff(yaws)
    centers=np.array([d['position'] for d in samples])-path.center
    turn=np.cross(centers[:-1],centers[1:])@path.axis
    radii=np.linalg.norm(centers,axis=1)
    plane=abs(centers@path.axis)
    elapsed=np.diff([r['time_s'] for r in samples])
    speeds=np.arctan2(turn,(centers[:-1]*centers[1:]).sum(axis=1))*RADIUS/elapsed
    log('Range frames',visible[0],visible[-1],'occlusions',occlusion,'upper hits',upper,
        'clearance',closest['lower_m'],closest['frame'],closest['limiting_object'],'yaw delta min',min(delta),
        'speed',min(speeds),max(speeds),'min q dot',min(dots))
    camera=dict(foot=FEET,eye=EYE,rail_diameters_mm=[22,24],rail_height_m=1.,lens_mm=20.,sensor_width_mm=36.,
                max_displacement_m=max(r['delta_eye_m'] for r in rows),controls=ANGLES,
                rays=sum(r['camera']['ray_count'] for r in rows),collision_count=sum(len(r['camera']['collisions']) for r in rows),
                min_swept_clearance_m=min(r['camera']['sweep']['lower_m'] for r in rows),
                yaw_start_end_deg=[yaws[0],yaws[-1]],ccw_span_deg=yaws[-1]-yaws[0],min_step_deg=float(min(delta)),
                max_step_deg=float(max(delta)),upper_rays=sum(r['ndc']['upper_rays'] for r in rows),
                upper_solid_hits_below_30m=upper,upper_rail_hits=sum(r['ndc']['rail_hits'] for r in rows))
    arc=dict(center=path.center.tolist(),radius_m=RADIUS,speed_m_s=SPEED,curvature_per_m=1./RADIUS,
             axis=path.axis.tolist(),T=path.T.tolist(),N=path.N.tolist(),min_oriented_cross=float(turn.min()),
             max_radial_error_m=float(abs(radii-RADIUS).max()),max_plane_error_m=float(plane.max()),
             measured_speed_m_s=[float(min(speeds)),float(max(speeds))],min_quaternion_dot=min(dots+[dot]),
             proof='P=C+R(sin(s/R)T-cos(s/R)N). T,N orthonormal. P prime cross P double prime is fixed (T cross N)/R. No sign change.',
             pass_frame=near['frame'],pass_range_m=near['ndc']['range_m'])
    gates=dict(camera=camera['rays']==5760 and camera['collision_count']==0 and camera['max_displacement_m']<=.15,
               visibility=not upper and not occlusion and 24<=visible[0]<=32 and 80<=visible[-1]<90,
               composition=near['frame']==PASS+1 and 32<=arc['pass_range_m']<=50 and near['ndc']['width_px']>275,
               clearance=len(samples)>=270 and closest['lower_m']>=10.,continuity=min(dots)>0 and min(delta)>0,
               circle=bool(arc['max_radial_error_m']<.002 and plane.max()<.002 and min(turn)>0 and max(abs(speeds-SPEED))<.5))
    gates={k:bool(v) for k,v in gates.items()}
    assert all(gates.values()),(gates,near['ndc'])
    assert S.cycles.device=='CPU' and S.render.threads==2
    dump(TMP/'geometry.json',dict(shot='S03 v2 Ochre reversal',master=str(MASTER),blender=bpy.app.version_string,
         frame_count=N,resolution=[1280,720],fps=FPS,duration_s=N/FPS,shutter=SHUTTER,key_frames=KEYS,
         cpu_check=dict(threads=2,device=S.cycles.device,environment={k:os.environ[k] for k in [*REDIRECT,*CPU_ENV]}),
         camera=camera,arc=arc,frames=rows,gates=gates,inventory=inventory,
         asset=dict(source=str(RAPTOR),scale=list(jet.scale),size_m=np.ptp(pts,axis=0).tolist(),triangles=len(faces),
                    hidden_legacy=OLD,hidden_weather_and_legacy_count=len(hidden),vortex_keys=['Open','Centre','Close']),
         composition=dict(ndc='[0,1] bottom left, x right, y up. Out-of-range is outside the gate.',
                          first_visible=visible[0],last_visible=visible[-1],occluded_frames=occlusion),
         flight_clearance=dict(min_clearance_m=closest['lower_m'],limiting=closest,sample_count=len(samples),
                               collision_count=sum(s['lower_m']<=0 for s in samples),samples=samples,
                               method='Evaluated BVH. Conservative enclosing radius, triangle subdivision for close pairs.')))


def clay(parts,rails,fx):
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
            b=node('Emission',(*rgb,1),4.25 if kind=='exhaust' else 2.65)
            if kind=='ice':
                a=node('Attribute'); a.attribute_name='S03_Fade'
                alpha=op('MULTIPLY',.47,a.outputs['Fac'])
                clear=node('BsdfTransparent',(1.,1.,1.,1.))
                b=node('MixShader',alpha,clear.outputs[0],b.outputs[0])
        node('OutputMaterial',b.outputs[0])
        return mat
    white=shader('frost',(.68,.71,.75)); slate=shader('#2D3644',srgb((45,54,68)))
    metal=shader('rail',(.27,.32,.39))
    mats=dict(burner=shader('#66B8FF',srgb((102,184,255)),'exhaust'),ice=shader('ice',(.56,.82,1.),'ice'))
    for o in D.objects:
        if o.type not in GEOMETRY: continue
        mat=mats[o['s03_visual']] if o in fx else slate if o in parts else metal if o in rails else white
        if not o.material_slots: o.data.materials.append(mat)
        for slot in o.material_slots:
            slot.link='OBJECT'; slot.material=mat
    assert all(all(s.material==slate for s in o.material_slots) for o in parts)
    assert r.threads==2 and c.denoiser=='OPENIMAGEDENOISE' and not c.denoising_use_gpu
    assert c.samples==8 and r.use_motion_blur and r.use_persistent_data and c.denoising_prefilter=='FAST'
    assert c.use_auto_tile and c.tile_size==512 and c.use_adaptive_sampling and abs(c.adaptive_threshold-.05)<1e-6
    return dict(engine=r.engine,device=c.device,backend=backend,devices=devices,blender=bpy.app.version_string,
                samples=c.samples,tile=c.tile_size,adaptive_threshold=c.adaptive_threshold,threads=r.threads,
                persistent=r.use_persistent_data,denoiser=c.denoiser,denoising_gpu=c.denoising_use_gpu,
                prefilter=c.denoising_prefilter,quality=getattr(c,'denoising_quality',None),
                size=[r.resolution_x,r.resolution_y],fps=r.fps,shutter=r.motion_blur_shutter,
                motion_blur_position='CENTER',look=S.view_settings.look,exposure=S.view_settings.exposure,
                atmosphere=[o.name for o in fx])



def render_pass(mode,cam,hidden,rails,jet,parts,pts,faces,path,dot,wake):
    ref=read(AUDIT)
    assert ref['passed'] and ref['script']==fingerprint(SCRIPT)
    settings=clay(parts,rails,wake.group[1:])
    schedule=KEYS if mode=='keys' else tuple(range(1,N+1))
    folder=OUT/'key_check' if mode=='keys' else TMP/'frames720'
    assert folder.resolve()==folder
    folder.mkdir(exist_ok=True)
    timings=[]
    for f in schedule:
        i=f-1; expected=ref['frames'][i]
        wake.fill(i); seek(source(i)); C.view_layer.update()
        assert S.camera==cam and D.collections[RIDGE].hide_render and all(o.hide_render for o in hidden)
        assert math.dist(cam.matrix_world.translation,expected['camera_location'])<.002
        assert abs(cam.matrix_world.to_quaternion().dot(Q(expected['rotation_wxyz'])))>.999999
        assert math.dist(jet.matrix_world.translation,expected['jet']['position'])<.002
        assert abs(jet.matrix_world.to_quaternion().dot(Q(expected['jet']['rotation_wxyz'])))>.999999
        wake.verify(C.evaluated_depsgraph_get(),path.distance(i))
        file=folder/f'f{f:04d}.png'
        assert file.resolve()==file
        S.render.filepath=str(file)
        start=time.monotonic(); status=bpy.ops.render.render(write_still=True)
        assert 'FINISHED' in status and file.is_file() and file.stat().st_size>1000
        timings.append(time.monotonic()-start)
        log('Frame',f,'seconds',round(timings[-1],2))
    dump(TMP/'stage.json',dict(settings=settings,frames=schedule,seconds=timings,total_seconds=sum(timings)))


def encode():
    ffmpeg,ffprobe=map(shutil.which,('ffmpeg','ffprobe'))
    if not ffmpeg or not ffprobe: raise FileNotFoundError('ffmpeg and ffprobe required')
    target=OUT/'S03_v2_redbox_3s_clay_720p_30fps.mp4'
    assert target.resolve()==target
    clip=TMP/target.name
    vf='scale=out_color_matrix=bt709:out_range=tv,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv'
    cmd=[ffmpeg,'-nostdin','-loglevel','error','-threads','2','-filter_threads','2','-framerate','30','-start_number','1','-i',TMP/'frames720/f%04d.png',
         '-frames:v',str(N),'-an','-vf',vf,'-c:v','libx264','-threads','2','-crf','18','-pix_fmt','yuv420p',
         '-x264-params','colorprim=bt709:transfer=bt709:colormatrix=bt709','-colorspace','bt709',
         '-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',clip]
    subprocess.run(cmd,check=True,**subprocess_settings())
    meta=json.loads(subprocess.check_output([ffprobe,'-v','error','-count_frames','-select_streams','v:0','-show_streams','-of','json',clip],
                                            **subprocess_settings()))['streams'][0]
    assert meta['avg_frame_rate']=='30/1' and int(meta['nb_frames'])==N==int(meta['nb_read_frames']) and abs(float(meta['duration'])-3.)<1e-4
    assert (meta['width'],meta['height'],meta['codec_name'],meta['pix_fmt'])==(1280,720,'h264','yuv420p')
    assert all(meta.get(k)=='bt709' for k in ('color_space','color_transfer','color_primaries'))
    os.replace(clip,target); log('Verified BT.709 H.264',target)
    return dict(path=str(target),metadata=meta,**fingerprint(target))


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
