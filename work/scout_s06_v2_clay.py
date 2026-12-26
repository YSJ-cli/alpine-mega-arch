"""S06 / The crossing. python -B work/scout_s06_v2_clay.py [check|keys|render].
The default job loads both assets in memory, evaluates geometry on CPU, and never renders.
Only explicit keys/render jobs can initialize Cycles devices after a matching passed audit.
"""
from bisect import bisect_right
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
TMP=ROOT/'.tmp_s06_v2'
BASE=ROOT/'outputs/Alpine_Transit_30s'
MASTER=BASE/'MX_assets_r22_1_master_30fps.blend'
RAPTOR=BASE/'MX_f22_raptor_clay.blend'
F22_SHA='fe951ee562adbec98012a03b4e8c0daa624b0202d3c15e4ce3ec964bde3041a9'
R22=BASE/'trailer_r22'

OUT=R22/'clay_720p_v2'
AUDIT=OUT/'s06_v2_clay_geometry_audit.json'
KEYS=(13,25,36,61,75,84,88,136)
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
    (TMP/'.s06_owner').write_text(str(os.getpid()),encoding='ascii')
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


def memory_gate():
    start=time.monotonic()
    for wait in range(37):
        state=(ctypes.c_uint64*8)()
        state[0]=ctypes.sizeof(state)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(state): raise ctypes.WinError()
        free_ram_gib=state[2]/2**30
        log(f'Free RAM {free_ram_gib:.3f} GiB (require 11, wait {wait*5}s)')
        if free_ram_gib>=11.0:
            return dict(free_ram_gib=free_ram_gib,threshold_gib=11.,wait_s=time.monotonic()-start)
        if wait==36: raise SystemExit('BLOCKED: <11 GiB free RAM after 180 s. Blender was not started.')
        time.sleep(5)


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
    ram=memory_gate()
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,**subprocess_settings()) as proc:
        for raw in proc.stdout:
            line=raw.decode('utf8',errors='replace').rstrip()
            if line and not line.startswith('Fra:'): log(line)
        rc=proc.wait()
        if rc: raise subprocess.CalledProcessError(rc,cmd)
    return list(map(str,cmd)),ram


def main(mode):
    if mode not in ('check','keys','render'): raise SystemExit('Expected check, keys or render')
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
            cmd,ram=launch(mode)
            if mode=='check': data=read(TMP/'geometry.json')
            if mode=='render': encode()
        finally:
            after=protect()
            assert before==after and fingerprint(SCRIPT)==script
            log('Protected files unchanged',len(after))
    finally:
        assert TMP.resolve()==Path('D:/alpine-mega-arch/.tmp_s06_v2')
        assert not TMP.is_symlink() and not TMP.is_junction()
        assert (TMP/'.s06_owner').read_text(encoding='ascii')==str(os.getpid())
        shutil.rmtree(TMP)
        assert not TMP.exists()
        log('Removed',TMP)
    if mode!='check': return
    data.update(script=script,blender_command=cmd,blender_exit_code=0,memory_before_launch=ram,
                py_compile=dict(command=compile_cmd,exit_code=compiler.returncode),
                protected=dict(before=before,after=after,count=len(after),required=21,unchanged=before==after),
                gpu_used=False,rendered_frames=0,keys_executed=False,render_executed=False,tmp_cleaned=not TMP.exists())
    data['gates'].update(syntax=compiler.returncode==0,protection_cleanup=before==after and data['tmp_cleaned'])
    data['passed']=all(data['gates'].values())
    assert data['passed']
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


N,FPS,FIRST,LAST,SHUTTER=150,30,601,720,.21
STEP=(LAST-FIRST)/(N-1)
EDGES=(-SHUTTER/2,0.,SHUTTER/2)
CAMERA='M06  /  The crossing'
RIDGE='R21 / OTS Foreground Ridge'
RIDGE_OBJ='R21 / OTS Sastrugi Ridge'
OLD=('Atlas_Freight','Kestrel.0','Kestrel.1','Kestrel.2','Pika','Pika_Service','Tern')
GEOMETRY={'MESH','CURVE','FONT','SURFACE'}
NAMES=('F22_S06_Lead','F22_S06_Wing','F22_S06_Counter')

def source(i): return FIRST+(LAST-FIRST)*i/(N-1)

def seek(f): S.frame_set(math.floor(f),subframe=f-math.floor(f))


# Routes in metres, with inclusive, zero-based exposure windows. The ends include offscreen
# handles for trail release. Each 3D natural spline is reparameterized by arc length.
ROUTES=[([(-714,242,566),(-430,0,236),(-236,-80,202),(-75,-100.8688,207),(60,-109.9327,245),(202,-100,381),(307,-15,548),(392,73,841)],6,108),
([(-750,-179,79),(-496,-198,136),(-218,-211,137),(0,-197,152),(191,-133,192),(337,0,251),(407,112,411),(485,18,628),(515,-97,842)],16,123),
([(290,170,700),(254,156,440),(216,96,212),(201,0,168),(0,-109,179),(-391,-147,147),(-588,-108,110),(-809,-149,-42)],52,149)]
G=9.80665
class Path3:
    def __init__(self,points,first,last):
        self.first,self.last=first,last
        p=np.array(points,dtype=float)
        h=np.linalg.norm(np.diff(p,axis=0),axis=1)
        self.ts=np.r_[0,h.cumsum()]
        m=np.zeros((len(p),len(p)))
        m[0,0]=m[-1,-1]=1
        slopes=np.diff(p,axis=0)/h[:,None]
        for i in range(1,len(p)-1): m[i,i-1:i+2]=[h[i-1],2*(h[i-1]+h[i]),h[i]]
        d=np.zeros(p.shape); d[1:-1]=6*np.diff(slopes,axis=0)
        c=np.linalg.solve(m,d)*.5
        a=p[:-1]; b=slopes-h[:,None]*(2*c[:-1]+c[1:])/3
        self.co=a,b,c[:-1],np.diff(c,axis=0)/(3*h[:,None])
        self.us=np.linspace(0.,self.ts[-1],math.ceil(self.ts[-1]*10)+1)
        i=np.clip(np.searchsorted(self.ts,self.us,side='right')-1,0,len(a)-1)
        u=(self.us-self.ts[i])[:,None]
        pts=a[i]+u*(b[i]+u*(c[i]+u*self.co[3][i]))
        self.arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
        self.length=float(self.arc[-1]); self.v=self.length*FPS/(last-first)
        # Smooth rapid sign reversals of the coordinated bank command over about 0.1 s.
        # This avoids a 150-degree snap when the lateral curvature changes sign.
        self.stations=np.linspace(0,self.length,1+16*(last-first))
        cmd=np.array([self.at(s)[2] for s in self.stations])
        impulse=np.hanning(65); impulse/=impulse.sum()
        self.roll=np.convolve(np.pad(cmd,32,mode="edge"),impulse,mode="valid")

    def at(self,s):
        x=float(np.interp(s,self.arc,self.us))
        k=min(len(self.co[0])-1,bisect_right(self.ts,x)-1)
        u=x-self.ts[k]
        a,b,c,d=[q[k] for q in self.co]
        p=a+u*(b+u*(c+u*d))
        v=b+u*(2*c+u*3*d); w=2*c+u*6*d
        e=v/np.linalg.norm(v)
        accel=(w-(e@w)*e)*self.v**2/(v@v)
        load=np.linalg.norm(accel+[0,0,G])/G
        lat=(e[0]*accel[1]-e[1]*accel[0])/math.hypot(e[0],e[1])
        bank=float(np.clip(-math.degrees(math.atan(lat/G)),-75.,75.))
        return p+e*(s-min(self.length,max(0.,s))),e,bank,load

    def active(self,i): return self.first<=i<=self.last

    def distance(self,x):
        # Hold the exposure endpoints while parked. All motion occurs within the scheduled take.
        edge=EDGES[2]/STEP
        return max(-edge,min(self.last-self.first+edge,x-self.first))*self.v/FPS

    def pose(self,s):
        p,e,_,g=self.at(s)
        bank=float(np.interp(s,self.stations,self.roll))
        q=Q(Z,math.atan2(e[1],e[0])) @ Q(Y,-math.asin(e[2])) @ Q(X,math.radians(bank))
        return p,q.normalized(),bank,float(g),e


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
    from build_r22_master import pbr
    reference=read(R22/'r22_3_overhaul_coords.json')['S06']['current_shot']
    assert reference['camera']==CAMERA and reference['source_count']==N and reference['source_frames']==[FIRST,LAST]
    S.timeline_markers.clear()
    S.camera=cam=D.objects[CAMERA]
    assert pbr.action(cam)==reference['action_signature']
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
    ridge.hide_viewport=ridge.hide_render=False
    old={key:{D.objects[key],*D.objects[key].children_recursive} for key in OLD}
    legacy=set.union(*old.values())
    assert not legacy.intersection({D.objects['Atlas'],*D.objects['Atlas'].children_recursive})
    hidden=legacy|{o for o in S.objects if weather(o)}
    hide(hidden)
    seek(666.)
    assert not D.objects[RIDGE_OBJ].hide_render and not D.objects[RIDGE_OBJ].hide_viewport
    assert math.dist(D.objects['Atlas'].matrix_world.translation,(-35.,-384.,80.75))<.001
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
    # Unlink the single source collection. The three animated collection instances retain
    # the exact child transforms, share every original mesh and instantiate no other geometry.
    S.collection.children.unlink(col)
    assert np.linalg.norm(np.asarray(col.instance_offset))<1e-6
    rigs={}
    for name in NAMES:
        obj=D.objects.new(name,None)
        obj.instance_type='COLLECTION'; obj.instance_collection=col
        obj.rotation_mode='QUATERNION'; obj.scale=(1.,)*3
        S.collection.objects.link(obj); rigs[name]=obj
    C.view_layer.update()
    assert len({o.instance_collection for o in rigs.values()})==1
    return rigs,all_parts,pts,faces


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
    assert RIDGE_OBJ in names and not any(o.get('r22_atmosphere') for o in solids)
    counts={c.name:sum(o in solids for o in c.objects) for c in D.collections}
    counts={k:v for k,v in counts.items() if v}
    cables=sum(n.startswith('Locked coil strand') for n in names)
    clamps=sum(n.startswith(('Cable compression collar','Cable collar top plate','Cable collar bolt')) for n in names)
    arms=sorted(k for k in counts if k.startswith('30 '))
    atlas=len(solids.intersection(D.objects['Atlas'].children_recursive))
    assert cables==32 and clamps==480 and len(arms)==4 and atlas>500,(cables,clamps,arms,atlas)
    assert all(any(k.startswith(code+' ') for k in counts) for code in ('01','02','04','06','45','53','94'))
    return dict(solids_and_instances=len(rays.items),collections=counts,main_strands=cables,
                clamp_parts=clamps,bridge_arms=arms,atlas_objects=atlas,foreground=RIDGE_OBJ)


# One timeline in source frames. Extra quarter-frame keys are also evaluated in the BVH pass.
OFFSETS=sorted((*EDGES,STEP*.25,STEP*.50,STEP*.75))
STATIONS=48
TRAIL=118.


def bake(obj,path):
    prev=None; dots=[]; speeds=[]; gmax=0.; bankmax=0.
    for i in range(N):
        for off in OFFSETS:
            x=i+off/STEP
            t=source(i)+off
            p,q,bank,g,e=path.pose(path.distance(x))
            same_side(q,prev)
            if prev is not None: dots.append(q.dot(prev))
            obj.location=p; obj.rotation_quaternion=q
            for prop in ('location','rotation_quaternion'): obj.keyframe_insert(data_path=prop,frame=t)
            prev=q
            if path.active(i): gmax=max(gmax,g); bankmax=max(bankmax,abs(bank))
    linear(obj)
    curves=channels(obj)
    tracks=sorted((f for f in curves if f.data_path=='location'),key=lambda f:f.array_index)
    assert len(curves)==7 and len(tracks)==3 and min(dots)>0
    assert all(len(f.keyframe_points)==N*len(OFFSETS) for f in curves)
    # Use the actual float-valued F-curve abscissae, including the two partial intervals at entry/exit.
    k=np.array([[list(key.co) for key in ch.keyframe_points] for ch in tracks])
    t=k[0,:,0]; p=k[:,:,1].T
    assert np.all(t==k[:,:,0]) and np.all(np.diff(t)>0)
    start=path.first*len(OFFSETS); end=path.last*len(OFFSETS)+2
    assert np.max(np.abs(p[:start]-p[start]))<1e-5 and np.max(np.abs(p[end:]-p[end]))<1e-5
    speeds=np.linalg.norm(np.diff(p[start:end+1],axis=0),axis=1)*STEP*FPS/np.diff(t[start:end+1])
    assert speeds.min()>=340 and speeds.max()<=540,(obj.name,speeds.min(),speeds.max())
    assert 0<bankmax<=75.00001
    path.curves=curves
    return dict(control_points=ROUTES[NAMES.index(obj.name)][0],window_frames=[path.first+1,path.last+1],
                window_s=[path.first/FPS,path.last/FPS],arc_length_m=path.length,analytic_speed_m_s=path.v,
                keys=len(t),interpolation='LINEAR',shutter_offsets=EDGES,hemisphere_continuous=True,
                min_adjacent_q_dot=min(dots),min_speed_m_s=float(speeds.min()),max_speed_m_s=float(speeds.max()),
                mean_speed_m_s=float(np.average(speeds,weights=np.diff(t[start:end+1]))),
                max_load_g=gmax,max_abs_bank_deg=bankmax,parked_constant=True)


def channels(o):
    return [fc for layer in o.animation_data.action.layers for st in layer.strips
            for bag in st.channelbags for fc in bag.fcurves]


def from_curves(path,t):
    # Hidden viewport instances are culled by Blender. Evaluate their baked F-curves directly.
    values={k:[0.]*n for k,n in [('location',3),('rotation_quaternion',4)]}
    for fc in path.curves: values[fc.data_path][fc.array_index]=fc.evaluate(t)
    return np.array(values['location']),Q(values['rotation_quaternion']).normalized()


def effect(name,kind,vertices,faces):
    mesh=D.meshes.new(name)
    mesh.from_pydata(vertices,[],faces); mesh.update()
    obj=D.objects.new(name,mesh); S.collection.objects.link(obj)
    obj['s06_visual']=kind
    obj.visible_shadow=obj.visible_diffuse=obj.visible_glossy=False
    obj.visible_transmission=obj.visible_volume_scatter=False
    return obj


def plumes(root):
    out=[]
    for side in (-1,1):
        verts=[]; faces=[(0,1,2,3)]
        for j,(x,w,h) in enumerate(((-9.01,.71,.22),(-10.2,.83,.37),(-13.4,.74,.36),(-16.2,.8,.33),
                                    (-20.7,.50,.23),(-23.3,.52,.19),(-27.6,.02,.02))):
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
            falloff=o.data.attributes.new('S06_Fade','FLOAT','POINT')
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
            radii=(.54+.34*np.sin(self.u*math.pi)**.75)*(1-.59*self.u**3)
            ring=radii[:,None,None]*(rot[:,None,:,1]*self.cs[None,:,None]+rot[:,None,:,2]*self.sn[None,:,None])
            for o,tip in zip(self.tubes,self.tips):
                spine=pts+rot@tip
                co=np.ascontiguousarray(spine[:,None,:]+ring,dtype=np.float32).reshape(-1)
                o.data.shape_keys.key_blocks[idx].data.foreach_set('co',co)
                if idx==0: o.data.vertices.foreach_set('co',co)
        for o in self.tubes:
            o.data.shape_keys.update_tag(); o.data.update()

    def schedule(self,i):
        hidden=not self.path.active(i)
        for o in self.group:
            if o.hide_render!=hidden: o.hide_render=hidden
            if o.hide_viewport!=hidden: o.hide_viewport=hidden
        if not hidden: self.fill(i)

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
    # The Raptor instances have animated parents, so they are always in the dynamic prefix.
    # Exclude only the three test bodies and their optical effects. Atlas stays in the scene.
    n=len(rays.items)-len(frozen['items'])
    skip=[k for k,(o,_) in enumerate(rays.items[:n]) if o in parts or o in visual]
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
        if gap<min(lower,18.):
            info=shell.precise(pos,rotation,fn,tol=.05)
            precise.append(dict(object=name,**info)); gap=info['lower_m']
        if gap<lower: lower=gap; limiting=name
    return dict(lower_m=lower,limiting_object=limiting,root_distance_capped_m=root_distance,
                root_nearest=nearest,refined=precise)


def projection(cam,graph,rays,p,r,pts):
    proj=np.asarray(cam.calc_matrix_camera(graph,x=1280,y=720))@np.linalg.inv(np.asarray(cam.matrix_world))
    center=proj@np.r_[p,1.]; x,y=center[:2]/center[3]
    assert center[3]>cam.data.clip_start
    verts=(pts@(proj[:,:3]@r).T)+center
    ndc=verts[:,:2]/verts[:,3:4]; bounds2=bounds(ndc)
    inside=bool(((abs(ndc)<=1.).all(axis=1)).any())
    in_core=bool(-.85<=x<=.85 and -.70<=y<=.75)
    cp=cam.matrix_world.translation; delta=V(p)-cp
    occluder=rays.cast(cp,[delta.normalized()],delta.length-.05)[0] if inside else None
    return dict(center=[float(x),float(y)],bounds=bounds2.tolist(),range_m=float(delta.length),
                extent_px=((bounds2[1]-bounds2[0])*[640.,360.]).tolist(),in_frame=inside,
                in_core=in_core,center_occluder=occluder,clear_center=bool(inside and not occluder))


def evaluate(cam,rigs,parts,pts,faces,paths,wakes,hidden):
    shell=Shell(pts,faces); frozen={}; samples=[]; frames=[]; pairs=[]
    visual={o for wake in wakes.values() for o in wake.group}
    inventory=None; prior={}; names=list(itertools.combinations(NAMES,2))
    tic=time.monotonic()
    for i in range(N):
        for wake in wakes.values(): wake.schedule(i)
        for off in OFFSETS:
            t=source(i)+off; x=i+off/STEP
            seek(t)
            assert abs(S.frame_current_final-t)<.0001 and S.camera==cam
            graph=C.evaluated_depsgraph_get()
            assert all(o.hide_render and o.hide_viewport for o in hidden)
            rays=solid_scene(graph,frozen,parts,visual)
            if inventory is None:
                inventory=coverage(rays)
                log('Inventory',inventory['solids_and_instances'],inventory['clamp_parts'],inventory['atlas_objects'])
            poses={}; row={}; atlas=D.objects['Atlas'].evaluated_get(graph).matrix_world.translation
            assert not D.objects['Atlas'].hide_render
            for name,obj in rigs.items():
                path=paths[name]; wake=wakes[name]; active=path.active(i)
                assert all(o.hide_render==o.hide_viewport== (not active) for o in wake.group)
                s=path.distance(x); expected,q,bank,g,tan=path.pose(s)
                p,r=from_curves(path,t)
                if active:
                    world=obj.evaluated_get(graph).matrix_world
                    assert max(abs(h-1.) for h in world.to_scale())<1.e-5
                    assert math.dist(p,world.translation)<.004 and abs(r.dot(world.to_quaternion()))>.99999
                    p=np.array(world.translation)
                error=math.dist(p,expected)
                assert error<.005 and abs(q.dot(r))>.99999,(name,i,off,error,r.dot(q))
                assert name not in prior or r.dot(prior[name])>0
                prior[name]=r; poses[name]=p
                rot=np.array(r.to_matrix())
                result=measure(rays,shell,p,rot)
                data=dict(name=name,frame=i+1,source_frame=t,offset=off,time_s=x/FPS,active=active,
                          position=p.tolist(),rotation_wxyz=list(r),bank_deg=bank,load_g=g,bake_error_m=error,**result)
                if active and off in EDGES: data['wake']=wake.verify(graph,s)
                if off==0.:
                    data['ndc']=projection(cam,graph,rays,p,rot,pts)
                    if not active: assert not data['ndc']['in_frame'],(name,i,data['ndc'])
                    row[name]=data
                samples.append(data)
                assert result['lower_m']>=8.,data
            pairs.append(dict(time_s=x/FPS,distances_m={a+' / '+b:math.dist(poses[a],poses[b]) for a,b in names}))
            if off==0.:
                frames.append(dict(frame=i+1,time_s=i/FPS,source_frame=t,camera_location=list(cam.matrix_world.translation),
                                   rotation_wxyz=list(cam.matrix_world.to_quaternion()),lens_mm=cam.data.lens,
                                   atlas_position=list(atlas),jets=row))
            del rays
        if i%10==0 or i==N-1:
            log('Evaluated',i+1,len(samples),'elapsed_s',round(time.monotonic()-tic,1),
                'lower_m',round(min(d['lower_m'] for d in samples),2))
    return frames,samples,pairs,inventory,shell.radius


def prepare():
    cam,old,hidden=scene_setup()
    rigs,parts,pts,faces=append_jet()
    paths={name:Path3(*route) for name,route in zip(NAMES,ROUTES)}
    motion={name:bake(rigs[name],path) for name,path in paths.items()}
    tips=[]
    for side in (-1,1):
        tip=pts[side*pts[:,1]>6.779]
        tips.append(tip[tip[:,0].argmin()])
    log('Baked, measured tips',tips)
    wakes={name:Wake(rigs[name],path,tips) for name,path in paths.items()}
    log('Created six deforming trails')
    return cam,old,hidden,rigs,parts,pts,faces,paths,motion,wakes


def camera_check(cam,frames):
    from build_r22_master import pbr
    refs=read(R22/'r22_master_audit.json')['shots']['S06']['frames']
    spec=read(R22/'r22_3_overhaul_coords.json')['S06']['current_shot']
    assert len(frames)==len(refs)==N
    assert pbr.action(cam)==spec['action_signature'] and S.camera==cam
    errors=[]; dots=[]
    for r,ref in zip(frames,refs):
        assert abs(r['source_frame']-ref['src_frame'])<1.e-7 and abs(ref['shutter']-SHUTTER)<1.e-6
        errors.append(math.dist(r['camera_location'],ref['camera_location']))
        dots.append(abs(Q(r['rotation_wxyz']).dot(Q(ref['rotation_wxyz']))))
    assert max(errors)<.002 and min(dots)>.999999,(max(errors),min(dots))
    return dict(name=cam.name,action_signature=pbr.action(cam),reference='r22_master_audit.json / shots.S06.frames',
                verified_frames=N,max_position_error_m=max(errors),min_abs_q_dot=min(dots),unchanged=True)


def event(r):
    return dict(frame=r['frame'],time_s=r['time_s'],source=r['source_frame'],position=r['position'],
                bank_deg=r['bank_deg'],ndc=r['ndc']['center'],clear_center=r['ndc']['clear_center'])


def composition(frames,name):
    track=[f['jets'][name] for f in frames if f['jets'][name]['active']]
    inside=[r for r in track if r['ndc']['in_frame']]
    visible=[r for r in inside if r['ndc']['clear_center']]
    core=[r for r in visible if r['ndc']['in_core']]
    assert len(core)>=20 and len(inside)>=40,(name,len(core),len(inside))
    points=np.array([r['ndc']['center'] for r in inside]); span=np.ptp(points,axis=0)
    assert span[0]>.40 and span[1]>1.0,(name,span)
    near=min(track,key=lambda r:math.hypot(*r['position'][:2]))
    crossing=min(track,key=lambda r:abs(r['position'][0]))
    under=min((r for r in track if 115<r['position'][2]<305),key=lambda r:abs(r['position'][1]))
    x,y,z=under['position']
    assert abs(y)<15 and 100<abs(x)<620 and z<410-310*abs(x/1025)**2.33-20,(name,under)
    assert (x<0)==(name==NAMES[0])
    if name==NAMES[0]: assert 165<=z<=240 and 60<=abs(crossing['bank_deg'])<=70
    over=None
    if name!=NAMES[2]:
        ridge=min((r for r in track if r['position'][0]>150 and r['position'][2]>440),key=lambda r:abs(r['position'][1]))
        assert abs(ridge['position'][1])<12
        over=event(ridge)
    extents=[max(r['ndc']['extent_px']) for r in core]
    result=dict(first_frame=inside[0]['frame'],first_clear_frame=visible[0]['frame'],
                last_clear_frame=visible[-1]['frame'],last_frame=inside[-1]['frame'],exit_frame=inside[-1]['frame']+1,
                under_arch=event(under),tower_axis_crossing=event(crossing),nearest_tower_axis=event(near),
                east_crest=over,ndc_bounds=bounds(points).tolist(),span_ndc=span.tolist(),
                span_px=(span*[640.,360.]).tolist(),in_frame_count=len(inside),visible_core_count=len(core),
                visible_core_frames=[r['frame'] for r in core],core_min_extent_px=min(extents),
                core_median_extent_px=float(np.median(extents)),core_max_extent_px=max(extents))
    log(name,'entry, arch, tower, exit',result['first_frame'],under['frame'],crossing['frame'],result['exit_frame'],
        'span',span,'clear core frames',len(core))
    return result


def separation(samples,pairs,radius):
    # All three objects have the same linear key times. Minimize each relative chord analytically.
    positions={n:np.array([r['position'] for r in samples if r['name']==n]) for n in NAMES}
    minima={}
    for a,b in itertools.combinations(NAMES,2):
        r=positions[a]-positions[b]; delta=np.diff(r,axis=0)
        u=np.clip(-np.sum(r[:-1]*delta,axis=1)/np.maximum(1e-16,np.sum(delta**2,axis=1)),0.,1.)
        d=np.linalg.norm(r[:-1]+delta*u[:,None],axis=1)
        k=int(np.argmin(d)); value=float(d[k])
        t=pairs[k]['time_s']+float(u[k])*(pairs[k+1]['time_s']-pairs[k]['time_s'])
        minima[a+' / '+b]=dict(center_m=value,airframe_lower_m=value-2*radius-.02,time_s=t,frame=1+t*FPS)
    smallest=min(v['center_m'] for v in minima.values())
    solid=min(v['airframe_lower_m'] for v in minima.values())
    assert solid>=25
    return dict(minimum_m=smallest,surface_lower_m=solid,threshold_m=25.,pairs=minima,
                sample_times=len(pairs),method='Analytic minimum on each common linear interval, including parked poses.')


def audit(cam,old,hidden,rigs,parts,pts,faces,paths,motion,wakes):
    frames,samples,pairs,inventory,radius=evaluate(cam,rigs,parts,pts,faces,paths,wakes,hidden)
    camera=camera_check(cam,frames)
    compositions={n:composition(frames,n) for n in NAMES}
    spacing=separation(samples,pairs,radius)
    for name in NAMES:
        rows=[s for s in samples if s['name']==name]
        low=min(rows,key=lambda s:s['lower_m'])
        assert len(rows)==len(OFFSETS)*N
        upper=[v['upper_m'] for s in rows for v in s['refined']]
        motion[name].update(min_clearance_m=low['lower_m'],min_clearance_frame=low['frame'],
                            min_clearance_offset=low['offset'],limiting_object=low['limiting_object'],
                            min_upper_witness_m=min(upper) if upper else None,
                            samples=len(rows),max_bake_position_error_m=max(s['bake_error_m'] for s in rows))
        log(name,'certified clearance >=',low['lower_m'],'m, speed',motion[name]['mean_speed_m_s'])
    threshold=8.
    lower=min(s['lower_m'] for s in samples)
    collisions=sum(s['lower_m']<=0. for s in samples)
    physical=dict(sample_count=len(samples),samples_per_frame_per_jet=len(OFFSETS),source_offsets=OFFSETS,
                  collision_count=collisions,threshold_m=threshold,min_clearance_m=lower,airframe_radius_m=radius,
                  refinement_count=sum(len(s['refined']) for s in samples),inventory=inventory,
                  method='Full evaluated scene including instances, excluding only the test subjects and optical effects. '
                         'AABB, metric nearest-surface BVH, enclosing sphere, adaptive triangle subdivision below '
                         '18 m where the bound can improve. 50 m cap on root distance. Distances are lower bounds.',
                  samples=samples)
    probes=[r['wake'] for r in samples if 'wake' in r]
    lengths=[v for probe in probes for v in probe['lengths_m']]
    effects=dict(burners=6,plume_length_m=18.59,body_srgb='#2D3644',burner_srgb='#66B8FF',
                 wingtip_trails=6,history_m=TRAIL,stations=STATIONS+1,probes=len(probes),
                 min_trail_m=min(lengths),max_trail_m=max(lengths),max_wingtip_path_error_m=max(r['max_anchor_error_m'] for r in probes),
                 model='Wingtip trajectories on the arc-length spline, world space, open/center/close deformation keys.')
    asset=dict(file=str(RAPTOR),collection='F22 / Raptor Clay',source_collections=1,instances=list(rigs),
               dimensions_m=np.ptp(pts,axis=0).tolist(),scale=[1.,1.,1.],solid_parts=len(parts),
               vertices=len(pts),triangles=len(faces),legacy_hidden={name:len(group) for name,group in old.items()},
               atlas_preserved=True,ridge=RIDGE)
    gates=dict(full_scene=len(samples)>=1800 and lower>=threshold and collisions==0,
               speed=all(340<=r['min_speed_m_s']<=r['max_speed_m_s']<=540 for r in motion.values()),
               separation=spacing['surface_lower_m']>=25.,camera=camera['unchanged'],
               framing=all(r['visible_core_count']>=20 for r in compositions.values()),
               trails=90<=min(lengths)<=max(lengths)<=140,legacy_hidden=all(o.hide_render and o.hide_viewport for o in hidden),
               cpu=S.cycles.device=='CPU' and S.render.threads==2 and all(os.environ[k]==v for k,v in CPU_ENV.items()))
    data=dict(shot='S06',mode='check',master=str(MASTER),blender=bpy.app.version_string,
              priority='BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW',threads=S.render.threads,device=S.cycles.device,
              isolation={k:os.environ[k] for k in [*REDIRECT,*CPU_ENV]},fps=FPS,frame_count=N,duration_s=N/FPS,
              source_frames=[FIRST,LAST],source_formula='601 + 119*i/149',shutter=SHUTTER,motion_blur_position='CENTER',
              frame_convention='Delivery frames 1..150. Time is (frame-1)/30. Shutter offsets in source frames. '
                               'NDC is [-1,1], right/up. Entry/exit use the projected solid mesh. Clear center uses BVH occlusion.',
              resolution=[1280,720],key_frames=KEYS,asset=asset,effects=effects,camera=camera,
              motion_model='Natural cubic spline, arc-length speed. Signed lateral acceleration v^2/R drives '
                           '-atan(a_lateral/g) with 75 degree clamp and 4 frame Hann smoothing for roll transitions. '
                           'Load is norm(acceleration - gravity) / g. Cinematic choreography exceeds real aircraft loads.',
              motion=motion,flight_clearance=physical,separation=spacing,composition=compositions,frames=frames,gates=gates)
    assert all(gates.values()),gates
    dump(TMP/'geometry.json',data)
    log('Passed geometry gates',gates,'min separation',spacing['minimum_m'])


# Explicit opt-in only. Reuse the animatic's light, world, lens compositor, and porcelain graph.
def clay(parts,wakes):
    import render_trailer_r22 as r22
    from types import SimpleNamespace
    r22.look_functions(S).clay()
    porcelain=C.view_layer.material_override
    assert porcelain is not None
    for layer in S.view_layers: layer.material_override=None; layer.samples=0
    device=r22.configure(S,SimpleNamespace(backend='OPTIX',width=1280,height=720,batch_size=2,
                                           samples=8,adaptive_threshold=.05,tile=512))
    r,c=S.render,S.cycles
    r.use_motion_blur=r.use_persistent_data=True
    r.film_transparent=False; r.image_settings.compression=15
    c.max_bounces,c.diffuse_bounces,c.glossy_bounces,c.transmission_bounces,c.volume_bounces=3,2,1,0,0
    c.transparent_max_bounces=16; c.denoising_prefilter='FAST'; c.denoising_use_gpu=False
    assert c.device=='GPU' and r.threads==2 and c.denoiser=='OPENIMAGEDENOISE'
    log('Configured explicit OPTIX job',device)
    def material(label,rgb,strength=0.,mist=False):
        rgba=tuple(((v/255+.055)/1.055)**2.4 for v in rgb)+(1.,)
        mat=D.materials.new('S06 / '+label); mat.use_nodes=True
        nt=mat.node_tree; nt.nodes.clear()
        def node(kind): return nt.nodes.new('ShaderNode'+kind)
        if not strength:
            shader=node('BsdfPrincipled'); shader.inputs['Base Color'].default_value=rgba
            shader.inputs['Roughness'].default_value=.57
        else:
            mat.cycles.emission_sampling='NONE'
            shader=node('Emission'); shader.inputs['Color'].default_value=rgba
            shader.inputs['Strength'].default_value=strength
            if mist:
                attr=node('Attribute'); attr.attribute_name='S06_Fade'
                alpha=node('Math'); alpha.operation='MULTIPLY'; alpha.inputs[1].default_value=.43
                nt.links.new(attr.outputs['Fac'],alpha.inputs[0])
                mix=node('MixShader'); nt.links.new(alpha.outputs[0],mix.inputs[0])
                nt.links.new(node('BsdfTransparent').outputs[0],mix.inputs[1])
                nt.links.new(shader.outputs[0],mix.inputs[2]); shader=mix
        nt.links.new(shader.outputs[0],node('OutputMaterial').inputs['Surface'])
        return mat
    slate=material('#2D3644',(45,54,68))
    visual={'burner':material('#66B8FF',(102,184,255),10.),'ice':material('wingtip ice',(167,222,255),3.7,True)}
    for o in D.objects:
        if o.type not in GEOMETRY: continue
        mat=slate if o in parts else visual.get(o.get('s06_visual',''),porcelain)
        if not o.material_slots: o.data.materials.append(mat)
        for slot in o.material_slots: slot.link='OBJECT'; slot.material=mat
    assert all(all(s.material==slate for s in o.material_slots) for o in parts)
    assert all(o.active_material==visual[o['s06_visual']] for w in wakes.values() for o in w.group[1:])


def render_pass(mode,cam,old,hidden,rigs,parts,pts,faces,paths,motion,wakes):
    assert mode in ('keys','render') and sys.argv[-2:]==['--cycles-device','OPTIX']
    ref=read(AUDIT)
    assert ref['passed'] and ref['frame_count']==N and ref['script']==fingerprint(SCRIPT)
    clay(parts,wakes)
    schedule=KEYS if mode=='keys' else range(1,N+1)
    folder=OUT/'s06_key_check' if mode=='keys' else TMP/'frames720'
    assert folder.resolve()==folder
    folder.mkdir(exist_ok=True)
    for f in schedule:
        i=f-1; expected=ref['frames'][i]
        for w in wakes.values(): w.schedule(i)
        seek(source(i)); C.view_layer.update()
        assert S.camera==cam and not D.collections[RIDGE].hide_render
        assert math.dist(cam.matrix_world.translation,expected['camera_location'])<.002
        assert abs(cam.matrix_world.to_quaternion().dot(Q(expected['rotation_wxyz'])))>.999999
        assert all(o.hide_render and o.hide_viewport for o in set.union(*old.values()))
        for name,obj in rigs.items():
            info=expected['jets'][name]
            assert all(o.hide_render==o.hide_viewport==(not info['active']) for o in wakes[name].group)
            if info['active']:
                assert math.dist(obj.matrix_world.translation,info['position'])<.005
                assert abs(obj.matrix_world.to_quaternion().dot(Q(info['rotation_wxyz'])))>.99999
        file=folder/f'f{f:04d}.png'
        assert file.resolve()==file
        S.render.filepath=str(file)
        start=time.monotonic(); status=bpy.ops.render.render(write_still=True)
        assert 'FINISHED' in status and file.is_file() and file.stat().st_size>1000
        log('Frame',f,'seconds',round(time.monotonic()-start,2))


def encode():
    ffmpeg,ffprobe=map(shutil.which,('ffmpeg','ffprobe'))
    if not ffmpeg or not ffprobe: raise FileNotFoundError('ffmpeg and ffprobe required')
    target=OUT/'S06_v2_clay_720p_30fps.mp4'
    assert target.resolve()==target
    clip=TMP/target.name
    vf='scale=out_color_matrix=bt709:out_range=tv,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv'
    cmd=[ffmpeg,'-nostdin','-loglevel','error','-framerate','30','-start_number','1','-i',TMP/'frames720/f%04d.png',
         '-frames:v',str(N),'-an','-vf',vf,'-c:v','libx264','-threads','2','-crf','18','-pix_fmt','yuv420p',
         '-x264-params','colorprim=bt709:transfer=bt709:colormatrix=bt709','-colorspace','bt709',
         '-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',clip]
    subprocess.run(cmd,check=True,**subprocess_settings())
    meta=json.loads(subprocess.check_output([ffprobe,'-v','error','-select_streams','v:0','-show_streams','-of','json',clip],
                                            **subprocess_settings()))['streams'][0]
    assert meta['avg_frame_rate']=='30/1' and int(meta['nb_frames'])==150 and abs(float(meta['duration'])-5.)<1e-4
    assert (meta['width'],meta['height'],meta['codec_name'],meta['pix_fmt'])==(1280,720,'h264','yuv420p')
    assert all(meta.get(k)=='bt709' for k in ('color_space','color_transfer','color_primaries'))
    os.replace(clip,target); log('Verified BT.709 H.264',target)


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
