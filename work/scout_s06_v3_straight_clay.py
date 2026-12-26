"""S06 / The crossing. python -B work/scout_s06_v3_straight_clay.py [check|keys|render].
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
TMP=ROOT/'.tmp_s06_v3'
BASE=ROOT/'outputs/Alpine_Transit_30s'
MASTER=BASE/'MX_assets_r22_1_master_30fps.blend'
RAPTOR=BASE/'MX_f22_raptor_clay.blend'
F22_SHA='fe951ee562adbec98012a03b4e8c0daa624b0202d3c15e4ce3ec964bde3041a9'
R22=BASE/'trailer_r22'

OUT=R22/'s06_v3_straight_clay'
AUDIT=OUT/'s06_v3_straight_clay_geometry_audit.json'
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
        assert TMP.resolve()==Path('D:/alpine-mega-arch/.tmp_s06_v3')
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
NAMES=('F22_S06_WE_Arch','F22_S06_EW_Deck','F22_S06_Diag_SW_NE','F22_S06_Diag_NW_SE')

def source(i): return FIRST+(LAST-FIRST)*i/(N-1)

def seek(f): S.frame_set(math.floor(f),subframe=f-math.floor(f))


# Metres in the master coordinate system. A single affine segment covers the whole
# exposure (including shutter overhang). No parking, retiming, steering or roll keys.
# Start/end are aircraft origins at delivery frames 1 and 150.
ROUTES=(
    ((-915., 153.55,233.75), (1045.,-571.65,135.75),  17.),  # west aperture, south tower flank
    (( 467.,-656.64,143.00),(-1008., 700.36,143.00), -26.),  # low reverse, through the hangers
    ((-766.2,-1110.,159.80), ( -1.8, 710.,  378.20), -14.),  # climbing SW to NE
    ((-993.64, 998.,287.89), (46.76,-532.,  203.74),  23.),  # descending NW to SE
)
TRAIL=144.
STATIONS=48


class Flight:
    def __init__(self,start,end,bank):
        self.origin=np.array(start,dtype=np.float64)
        delta=np.asarray(end,dtype=np.float64)-self.origin
        self.length=float(np.linalg.norm(delta))
        self.speed=self.length*FPS/(N-1)
        self.direction=delta/self.length
        self.velocity=self.direction*self.speed
        self.bank=bank
        x,y,z=self.direction
        self.rotation=(Q(Z,math.atan2(y,x)) @ Q(Y,-math.asin(z)) @ Q(X,math.radians(bank))).normalized()
        assert math.dist(self.rotation@X,self.direction)<1e-6
        assert 350<=self.speed<=490 and abs(self.bank)<=30

    def at(self,seconds):
        return self.origin+self.velocity*seconds

    def active(self,i): return 0<=i<N


def bake(obj,path):
    # Integer abscissae give a single, exactly linear velocity on [600,721].
    # Audit the actual stored coefficients separately from world-space float quantization.
    obj.rotation_quaternion=path.rotation
    for src in (FIRST-1,LAST+1):
        obj.location=path.at((src-FIRST)/(STEP*FPS))
        obj.keyframe_insert(data_path='location',frame=src)
    curves=[fc for layer in obj.animation_data.action.layers for st in layer.strips
            for bag in st.channelbags for fc in bag.fcurves]
    assert len(curves)==3 and {fc.array_index for fc in curves}=={0,1,2}
    for fc in curves:
        assert fc.data_path=='location' and len(fc.keyframe_points)==2 and not fc.modifiers
        for key in fc.keyframe_points: key.interpolation='LINEAR'
    keys=np.array([[list(k.co) for k in fc.keyframe_points] for fc in sorted(curves,key=lambda c:c.array_index)])
    assert (keys[:,:,0]==[FIRST-1,LAST+1]).all() and not obj.parent and not obj.constraints
    velocity=(keys[:,1,1]-keys[:,0,1])*(STEP*FPS/(LAST-FIRST+2))
    v=float(np.linalg.norm(velocity))
    assert 350<=v<=490 and math.dist(velocity,path.velocity)<.0001
    return dict(start_m=path.at(0).tolist(),end_m=path.at((N-1)/FPS).tolist(),direction=path.direction.tolist(),
                velocity_m_s=path.velocity.tolist(),speed_m_s=path.speed,bank_deg=path.bank,
                window_frames=[1,N],window_s=[0.,(N-1)/FPS],distance_m=path.length,
                keys_per_axis=2,source_keys=[FIRST-1,LAST+1],interpolation='LINEAR',attitude_keys=0,
                stored_velocity_m_s=velocity.tolist(),stored_speed_m_s=v,stored_positions_m=keys[:,:,1].T.tolist())


def straight_check(rows,motion):
    # Every evaluated time falls in the SAME degree-1 polynomial, whose derivative is
    # its key slope. Differentiating rounded float32 subframe coordinates would instead
    # measure Blender's position quantization. Also verify every evaluated attitude,
    # compare world positions with p(t), and measure secants of the float64 design.
    seconds=np.array([r['time_s'] for r in rows])
    assert len(seconds)==N*len(EDGES) and np.all(np.diff(seconds)>0)
    coefficients=np.array(motion['stored_positions_m'])
    vel=np.diff(coefficients,axis=0)*STEP*FPS/(LAST-FIRST+2)
    velocities=np.repeat(vel,len(seconds),axis=0)
    speed=np.linalg.norm(velocities,axis=1); unit=velocities/speed[:,None]
    accel=np.diff(velocities,axis=0)/np.diff(seconds)[:,None]
    curvature=np.linalg.norm(np.cross(velocities[:-1],accel),axis=1)/speed[:-1]**3
    changes=np.degrees(2*np.arcsin(np.linalg.norm(unit-unit[0],axis=1)*.5))
    quats=np.array([r['rotation_wxyz'] for r in rows])
    assert np.ptp(quats,axis=0).max()==0.
    banks=np.array([r['bank_deg'] for r in rows])
    design=np.array([r['analytic_position_m'] for r in rows])
    secants=np.diff(design,axis=0)/np.diff(seconds)[:,None]
    errors=np.linalg.norm(secants-np.array(motion['velocity_m_s']),axis=1)
    result=dict(max_direction_change_deg=float(changes.max()),max_curvature_per_m=float(curvature.max()),
                bank_variation_deg=float(np.ptp(banks)),speed_variation_m_s=float(np.ptp(speed)),
                max_design_secant_velocity_error_m_s=float(errors.max()),
                max_bake_position_error_m=max(r['bake_error_m'] for r in rows),
                measured_samples=len(rows),constant_attitude=True)
    result['passed']=bool(result['max_direction_change_deg']<1e-9 and result['max_curvature_per_m']==0.
                          and result['bank_variation_deg']==0. and result['speed_variation_m_s']<1e-6
                          and speed.min()>=350 and speed.max()<=490 and np.abs(banks).max()<=30
                          and errors.max()<1e-6 and result['max_bake_position_error_m']<.005)
    assert result['passed'],result
    return result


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
    atlas_ref=read(R22/'r22_3_overhaul_coords.json')['S06']['aircraft']['aircraft']['Atlas']
    assert pbr.action(D.objects['Atlas'])['sha256']==atlas_ref['action_sha256']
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
    # Unlink the single source collection. The four animated collection instances retain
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
    # In uniform rectilinear flight, past wingtip positions are EXACTLY a rigid
    # extension along local -X. Parenting produces continuous shutter motion without
    # shape keys, frame handlers or interpolation of historical positions.
    def __init__(self,root,path,tips):
        self.path=path; self.tips=tips; self.burners=plumes(root); self.tubes=[]
        self.u=np.linspace(0.,1.,STATIONS+1); self.rings=8
        angles=np.arange(self.rings)*math.tau/self.rings
        radial=np.stack([np.zeros_like(angles),np.cos(angles),np.sin(angles)],axis=1)
        width=(.55+.24*np.sin(self.u*math.pi))*(1.-.93*self.u**3)
        faces=[]
        for j in range(STATIONS):
            for k in range(self.rings):
                m=j*self.rings+k; n=j*self.rings+(k+1)%self.rings
                faces.append((m,m+self.rings,n+self.rings,n))
        for side,tip in zip((-1,1),tips):
            spine=tip-self.u[:,None]*[TRAIL,0.,0.]
            vertices=spine[:,None,:]+width[:,None,None]*radial
            obj=effect(root.name+' / Wingtip '+str(side),'ice',vertices.reshape(-1,3).tolist(),faces)
            obj.parent=root
            falloff=obj.data.attributes.new('S06_Fade','FLOAT','POINT')
            falloff.data.foreach_set('value',np.repeat((1-self.u**1.65)**1.35,self.rings).astype(np.float32))
            self.tubes.append(obj)
        self.group=[root,*self.burners,*self.tubes]

    def verify(self,graph,seconds):
        errors=[]; lengths=[]; deviations=[]
        for o,tip in zip(self.tubes,self.tips):
            ev=o.evaluated_get(graph); mesh=ev.data
            coords=np.empty(len(mesh.vertices)*3,np.float32); mesh.vertices.foreach_get('co',coords)
            spine=world_points(ev.matrix_world,coords.reshape(-1,self.rings,3).mean(axis=1,dtype=float))
            lengths.append(math.dist(spine[0],spine[-1]))
            design=self.path.at(seconds)+np.asarray(self.path.rotation.to_matrix())@tip
            expected=design-TRAIL*self.u[:,None]*self.path.direction
            errors.append(float(np.linalg.norm(spine-expected,axis=1).max()))
            line=(1-self.u[:,None])*spine[0]+self.u[:,None]*spine[-1]
            deviations.append(float(np.linalg.norm(spine-line,axis=1).max()))
        assert 120<=min(lengths)<=max(lengths)<=160 and max(errors)<.006 and max(deviations)<.0001
        return dict(lengths_m=lengths,max_anchor_error_m=max(errors),max_line_deviation_m=max(deviations))


def solid_scene(graph,frozen,parts,visual):
    from build_r22_master import SolidRays
    rays=SolidRays(graph,frozen)
    # The Raptor instances have animated parents, so they are always in the dynamic prefix.
    # Exclude only the four test bodies and their optical effects. Atlas stays in the scene.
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


def architecture(graph):
    # Several parent meshes are empty in this master. Their evaluated instances carry
    # the bridge. Use the same show_self/render filter as SolidRays and group by owner.
    codes=('01 ','02 ','04 ','30 ','31 ','53 ','94 ')
    families={obj:c.name for c in D.collections if c.name.startswith(codes) for obj in c.objects}
    groups={}
    for inst in graph.object_instances:
        obj=inst.instance_object if inst.is_instance else inst.object
        if obj is None or obj.type not in GEOMETRY or obj.hide_render or not inst.show_self: continue
        owner=inst.parent.original if inst.is_instance else obj.original
        c=families.get(owner)
        if not c or (obj.type=='MESH' and not len(obj.data.polygons)): continue
        corners=world_points(inst.matrix_world,np.asarray(obj.bound_box))
        groups.setdefault(c,[]).append(bounds(corners))
    result={name:dict(count=len(a),world_aabb_m=bounds(np.asarray(a).reshape(-1,3)).tolist())
            for name,a in sorted(groups.items())}
    def combine(prefix):
        bb=np.array([r['world_aabb_m'] for k,r in result.items() if k.startswith(prefix)])
        return bounds(bb.reshape(-1,3)).tolist()
    assert all(any(k.startswith(c) for k in result) for c in codes)
    arch=combine('01 '); decks=combine('30 ')
    assert arch[0][0]<-800 and arch[1][0]>800 and arch[1][2]>400 and 100<decks[1][2]<120
    return dict(world_aabb_m=combine(codes),arch_aabb_m=arch,deck_aabb_m=decks,collections=result,
                method='World AABBs of evaluated bridge meshes and instances grouped by generating parent. '
                       'Require the full rib crossing above the deck, below the crown and a vertical BVH hit '
                       'both above and below the route inside the actual arch window.')


def in_box(point,box): return bool((box[0]<=point).all() and (point<=box[1]).all())


def corridor_probe(rays,bridge,path):
    # Independent of view. Intersect the analytic line with both nominal rib planes,
    # then locate physical overhead AND underfoot surfaces on the same vertical ray.
    spec=read(R22/'r22_3_overhaul_coords.json')['S06']['bridge_airspace_coordinates']['arch_ribs']
    planes=spec['nominal_rib_centres_y_m']; bound=bridge['world_aabb_m']
    def at_axis(axis,value):
        t=(value-path.origin[axis])/path.velocity[axis]
        p=path.at(t); x,y,z=p
        return dict(frame=1.+float(t)*FPS,position_m=p.tolist(),inside_world_aabb=in_box(p,bound),
                    nominal_crown_m=410.-310.*abs(float(x)/1025.)**2.33)
    ribs=sorted([at_axis(1,y) for y in planes],key=lambda r:r['frame'])
    portal=at_axis(1,0.)
    arch_lo,arch_hi=bridge['arch_aabb_m']; deck_top=bridge['deck_aabb_m'][1][2]
    for entry in [*ribs,portal]:
        x,y,z=entry['position_m']
        assert 1<entry['frame']<N and entry['inside_world_aabb'] and arch_lo[0]<x<arch_hi[0]
        assert abs(x)>150 and deck_top+8<z<entry['nominal_crown_m']-18,entry
    vertical=[]
    for y in (*planes,*np.arange(-36.,37.,3.)):
        r=at_axis(1,y); point=V(r['position_m'])
        above,below=rays.cast(point,[Z,-Z],380.)
        if above and below and point.z+above['distance_m']>r['nominal_crown_m']-55 and point.z-below['distance_m']>40:
            vertical.append(dict(frame=r['frame'],position_m=r['position_m'],above=above,below=below))
            if len(vertical)==2: break
    assert vertical,portal
    log('Bridge aperture',portal['frame'],portal['position_m'],vertical[0])
    return dict(arch_center_plane=portal,rib_planes=ribs,over_under_bvh=vertical,
                transverse_arm=at_axis(0,0.),passed=True)


def projection(cam,graph,rays,p,r,pts,probes):
    proj=np.asarray(cam.calc_matrix_camera(graph,x=1280,y=720))@np.linalg.inv(np.asarray(cam.matrix_world))
    center=proj@np.r_[p,1.]; cp=cam.matrix_world.translation
    verts=(pts@(proj[:,:3]@r).T)+center
    # The SW approach begins behind the optical plane. Never count mirrored NDC.
    verts=verts[verts[:,3]>cam.data.clip_start]
    ndc=verts[:,:2]/verts[:,3:4]
    bb=bounds(ndc) if len(ndc) else None
    inside=bool(((abs(ndc)<=1.).all(axis=1)).any())
    xy=center[:2]/center[3] if center[3]>cam.data.clip_start else None
    core=bool(xy is not None and -.85<=xy[0]<=.85 and -.70<=xy[1]<=.75)
    occlusion={}
    if inside and xy is not None:
        for label,offset in probes.items():
            delta=V(p+r@offset)-cp
            occlusion[label]=rays.cast(cp,[delta.normalized()],delta.length-.05)[0]
    return dict(center=xy.tolist() if xy is not None else None,bounds=bb.tolist() if bb is not None else None,
                range_m=math.dist(cp,p),extent_px=((bb[1]-bb[0])*[640.,360.]).tolist() if bb is not None else None,
                in_frame=inside,in_core=core,occlusion=occlusion,other_aircraft=[],
                clear_center=bool(occlusion and not occlusion['center']),
                clear_all=bool(occlusion and not any(occlusion.values())))


def occlusion_pairs(row):
    # SolidRays omits the four test bodies. Conservatively reject projected airframe
    # box overlaps for the farther jet when counting unoccluded frames.
    for a,b in itertools.combinations(row.values(),2):
        near,far=sorted([a,b],key=lambda q:q['ndc']['range_m'])
        first,second=near['ndc'],far['ndc']
        if not first['in_frame'] or not second['in_frame']: continue
        lo,hi=np.array(first['bounds']); x,y=np.array(second['bounds'])
        if (np.maximum(lo,x)<=np.minimum(hi,y)).all():
            second['other_aircraft'].append(near['name']); second['clear_all']=False


def prepare():
    cam,old,hidden=scene_setup()
    rigs,parts,pts,faces=append_jet()
    assert len(ROUTES)==len(NAMES)==len(rigs)==4
    paths={name:Flight(*route) for name,route in zip(NAMES,ROUTES)}
    motion={name:bake(rigs[name],path) for name,path in paths.items()}
    tips=[]
    for side in (-1,1):
        tip=pts[side*pts[:,1]>6.779]
        tips.append(tip[tip[:,0].argmin()])
    wakes={name:Wake(rigs[name],path,tips) for name,path in paths.items()}
    C.view_layer.update()
    log('Baked four single-segment flights, 8 burners and 8 rigid straight wakes',tips)
    return cam,old,hidden,rigs,parts,pts,faces,paths,motion,wakes


def evaluate(cam,rigs,parts,pts,faces,paths,wakes,hidden):
    shell=Shell(pts,faces); frozen={}; samples=[]; frames=[]
    visual={o for wake in wakes.values() for o in wake.group}
    left,right=wakes[NAMES[0]].tips
    probes=dict(center=np.zeros(3),nose=pts[pts[:,0].argmax()],tail=pts[pts[:,0].argmin()],
                negative_y_tip=left,positive_y_tip=right)
    inventory=None; bridge=None; tic=time.monotonic()
    for i in range(N):
        for off in EDGES:
            t=source(i)+off; seconds=(i+off/STEP)/FPS
            seek(t)
            assert abs(S.frame_current_final-t)<.0001 and S.camera==cam
            graph=C.evaluated_depsgraph_get()
            assert all(o.hide_render and o.hide_viewport for o in hidden)
            rays=solid_scene(graph,frozen,parts,visual)
            if inventory is None:
                inventory=coverage(rays)
                inventory.update(excluded_jet_and_fx_items=len(rays.excluded),
                                 audited_items=len(rays.items)-len(rays.excluded))
                log('Inventory',inventory['audited_items'],inventory['clamp_parts'],inventory['atlas_objects'])
                bridge=architecture(graph)
                bridge['routes']={n:corridor_probe(rays,bridge,path) for n,path in paths.items()}
            row={}; atlas=D.objects['Atlas'].evaluated_get(graph).matrix_world.translation
            assert not D.objects['Atlas'].hide_render and not D.objects['Atlas'].hide_viewport
            assert not D.objects[RIDGE_OBJ].hide_render and not D.collections[RIDGE].hide_render
            for name,obj in rigs.items():
                path=paths[name]; wake=wakes[name]
                assert all(not o.hide_render and not o.hide_viewport for o in wake.group)
                expected=path.at(seconds)
                ev=obj.evaluated_get(graph); world=ev.matrix_world
                assert max(abs(h-1.) for h in world.to_scale())<1.e-5
                p=np.array(world.translation); rot=np.array(world.to_3x3()); q=ev.rotation_quaternion.copy()
                error=math.dist(p,expected)
                assert error<.005 and q.dot(path.rotation)>.99999 and math.dist(rot[:,0],path.direction)<1e-6
                result=measure(rays,shell,p,rot)
                data=dict(name=name,frame=i+1,source_frame=t,offset=off,time_s=seconds,active=True,
                          position=p.tolist(),analytic_position_m=expected.tolist(),rotation_wxyz=list(q),
                          bank_deg=path.bank,bake_error_m=error,wake=wake.verify(graph,seconds),
                          inside_bridge_aabb=in_box(p,bridge['world_aabb_m']),**result)
                if off==0.:
                    data['ndc']=projection(cam,graph,rays,p,rot,pts,probes); row[name]=data
                samples.append(data)
                assert result['lower_m']>=8.,data
            if off==0.:
                occlusion_pairs(row)
                frames.append(dict(frame=i+1,time_s=seconds,source_frame=t,camera_location=list(cam.matrix_world.translation),
                                   rotation_wxyz=list(cam.matrix_world.to_quaternion()),lens_mm=cam.data.lens,
                                   atlas_position=list(atlas),jets=row))
            del rays
        if i%10==0 or i==N-1:
            log('Evaluated',i+1,len(samples),'elapsed_s',round(time.monotonic()-tic,1),
                'lower_m',round(min(d['lower_m'] for d in samples),3))
    return frames,samples,inventory,shell.radius,bridge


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


def runs(values):
    result=[]
    for frame in sorted(values):
        if result and frame==result[-1][1]+1: result[-1][1]=frame
        else: result.append([frame,frame])
    return result


def composition(frames,name,corridor):
    track=[f['jets'][name] for f in frames]
    inside=[r for r in track if r['ndc']['in_frame']]
    visible=[r for r in inside if r['ndc']['clear_all']]
    core=[r for r in visible if r['ndc']['in_core']]
    assert len(core)>=22,(name,len(core))
    points=np.array([r['ndc']['center'] for r in inside]); span=np.ptp(points,axis=0)
    bridge=[r for r in track if r['inside_bridge_aabb']]
    clear=[r['frame'] for r in core if r['inside_bridge_aabb']]
    assert len(clear)>=22
    corridor.update(first_frame=bridge[0]['frame'],last_frame=bridge[-1]['frame'],
                    first_position_m=bridge[0]['position'],last_position_m=bridge[-1]['position'],
                    inside_frames=len(bridge),distance_inside_m=math.dist(bridge[0]['position'],bridge[-1]['position']),
                    visible_core_frames=clear,visible_core_ranges=runs(clear))
    extents=[max(r['ndc']['extent_px']) for r in core]
    result=dict(first_frame=inside[0]['frame'],last_frame=inside[-1]['frame'],
                first_clear_frame=visible[0]['frame'],last_clear_frame=visible[-1]['frame'],
                ndc_bounds=bounds(points).tolist(),span_ndc=span.tolist(),span_px=(span*[640.,360.]).tolist(),
                in_frame_count=len(inside),visible_core_count=len(core),visible_core_frames=[r['frame'] for r in core],
                visible_core_bridge_count=len(clear),core_min_extent_px=min(extents),
                core_median_extent_px=float(np.median(extents)),core_max_extent_px=max(extents))
    log(name,'clear core',len(core),'bridge',runs(clear))
    return result


def crossings(frames,bridge):
    # A simultaneous fly-by counts only if the projected order reverses, both jets
    # remain clear in the bridge core, and their image centres get within 120 px.
    routes=bridge['routes']
    clear={n:set(routes[n]['visible_core_frames']) for n in NAMES}
    groups={i:[n for n in NAMES if i in clear[n]] for i in range(1,N+1)}
    events=[]
    for a,b in itertools.combinations(NAMES,2):
        close={}
        for f in sorted(clear[a]&clear[b]):
            row=frames[f-1]['jets']
            u,v=[np.array(row[n]['ndc']['center']) for n in (a,b)]
            dx,dy=(u-v)*[640.,360.]; d=math.hypot(dx,dy)
            if d<=120: close[f]=(float(dx),d)
        for l,h in runs(close):
            if h-l<2 or close[l][0]*close[h][0]>=0: continue
            cross=min(range(l,h+1),key=lambda i:abs(close[i][0]))
            events.append(dict(pair=[a,b],frames=[l,h],order_swap_frame=cross,
                               center_distance_px=close[cross][1],min_center_distance_px=min(close[j][1] for j in range(l,h+1)),
                               positions_m=[frames[cross-1]['jets'][n]['position'] for n in (a,b)]))
    events.sort(key=lambda e:e['order_swap_frame'])
    log('Visible bridge crossings',events)
    main=[next(e for e in events if e['pair']==list(pair)) for pair in (NAMES[:2],NAMES[2:])]
    assert main[0]['frames'][1]<main[1]['frames'][0]
    bridge.update(crossing_segments=events,primary_crossings=main,simultaneous_core_ranges=runs(i for i,g in groups.items() if len(g)>=2),
                  four_visible_ranges=runs(i for i,g in groups.items() if len(g)==4),
                  passed=all(r['passed'] and r['inside_frames']>1 for r in routes.values()) and len(events)>=2)
    # Eight distinct editorial stills. Cover both order swaps, all four actual arch
    # transits and the most populated, legible views before/after the encounters.
    keys=set()
    def select(pool,target):
        choices=set(pool)-keys
        f=min(choices,key=lambda j:(sum(abs(j-k)<4 for k in keys),abs(j-target)-1.25*len(groups[j]),j))
        keys.add(f)
    for e in main: keys.add(e['order_swap_frame'])
    for n in NAMES: select(clear[n],routes[n]['arch_center_plane']['frame'])
    four=[i for i,g in groups.items() if len(g)==4]
    multi=[i for i,g in groups.items() if len(g)>=2]
    select(four if set(four)-keys else multi,main[0]['order_swap_frame']-10)
    select(multi,main[1]['order_swap_frame']+24)
    assert len(keys)==8 and all(any(f in clear[n] for f in keys) for n in NAMES)
    return sorted(keys)


def separation(motion,radius):
    # Continuous relative motion from the actual two Blender location keys. Include
    # shutter overhang and reserve 2 cm beyond both measured enclosing radii.
    minima={}; start=(FIRST+EDGES[0]-(FIRST-1))/(STEP*FPS); end=(LAST+EDGES[-1]-(FIRST-1))/(STEP*FPS)
    for a,b in itertools.combinations(NAMES,2):
        r,v=[np.subtract(motion[a][k],motion[b][k]) for k in ('stored_positions_m','stored_velocity_m_s')]
        r=r[0]; t=float(np.clip(-(r@v)/(v@v),start,end)); value=float(np.linalg.norm(r+t*v))
        seconds=t-1./(STEP*FPS)
        minima[a+' / '+b]=dict(center_m=value,airframe_lower_m=value-2*radius-.02,time_s=seconds,frame=1+seconds*FPS)
    smallest=min(v['center_m'] for v in minima.values()); solid=min(v['airframe_lower_m'] for v in minima.values())
    log('Continuous pairwise minimum',smallest,'surface >=',solid)
    assert solid>=25,minima
    return dict(minimum_m=smallest,surface_lower_m=solid,threshold_m=25.,pairs=minima,
                method='Continuous analytic closest approach of each stored affine pair, including shutter overhang. '
                       'Subtract two full-mesh bounding radii and a 0.02 m numerical allowance.')


def audit(cam,old,hidden,rigs,parts,pts,faces,paths,motion,wakes):
    spacing=separation(motion,float(np.linalg.norm(pts,axis=1).max())+.0005)
    frames,samples,inventory,radius,bridge=evaluate(cam,rigs,parts,pts,faces,paths,wakes,hidden)
    camera=camera_check(cam,frames)
    compositions={n:composition(frames,n,bridge['routes'][n]) for n in NAMES}
    key_frames=crossings(frames,bridge)
    tests={}
    for name in NAMES:
        rows=[s for s in samples if s['name']==name]
        tests[name]=straight_check(rows,motion[name])
        low=min(rows,key=lambda s:s['lower_m'])
        assert len(rows)==len(EDGES)*N
        upper=[v['upper_m'] for s in rows for v in s['refined']]
        motion[name].update(min_clearance_m=low['lower_m'],min_clearance_frame=low['frame'],
                            min_clearance_offset=low['offset'],limiting_object=low['limiting_object'],
                            min_upper_witness_m=min(upper) if upper else None,samples=len(rows))
        log(name,'clearance >=',low['lower_m'],'m, speed',motion[name]['speed_m_s'])
    straight=dict(per_aircraft=tests,passed=all(r['passed'] for r in tests.values()),
                  method='Exact derivatives of each stored two-key LINEAR segment, no animated rotation. '
                         'Verify all evaluated quaternions, float64 design secants and actual world pose errors separately.')
    for k in ('max_direction_change_deg','max_curvature_per_m','bank_variation_deg','speed_variation_m_s'):
        straight[k]=max(r[k] for r in tests.values())
    threshold=8.; lower=min(s['lower_m'] for s in samples)
    collisions=sum(s['lower_m']<=0. for s in samples)
    physical=dict(sample_count=len(samples),samples_per_frame_per_jet=len(EDGES),source_offsets=EDGES,
                  collision_count=collisions,threshold_m=threshold,min_clearance_m=lower,airframe_radius_m=radius,
                  refinement_count=sum(len(s['refined']) for s in samples),inventory=inventory,
                  method='Full evaluated scene including instances, excluding only the test subjects and optical effects. '
                         'AABB, metric nearest-surface BVH, enclosing sphere, adaptive triangle subdivision below '
                         '18 m where the bound can improve. 5 cm tolerance, 50 m cap on root distance. Distances are lower bounds.',
                  samples=samples)
    probes=[r['wake'] for r in samples]
    lengths=[v for probe in probes for v in probe['lengths_m']]
    effects=dict(burners=8,plume_length_m=18.59,body_srgb='#2D3644',burner_srgb='#66B8FF',
                 wingtip_trails=8,history_m=TRAIL,stations=STATIONS+1,probes=len(probes),
                 min_trail_m=min(lengths),max_trail_m=max(lengths),max_wingtip_path_error_m=max(r['max_anchor_error_m'] for r in probes),
                 max_line_deviation_m=max(r['max_line_deviation_m'] for r in probes),
                 model='Rigid linear extensions of the measured tips along local -X. All ring centers checked at all shutter samples.')
    asset=dict(file=str(RAPTOR),collection='F22 / Raptor Clay',source_collections=1,instances=list(rigs),
               dimensions_m=np.ptp(pts,axis=0).tolist(),scale=[1.,1.,1.],solid_parts=len(parts),
               vertices=len(pts),triangles=len(faces),legacy_hidden={name:len(group) for name,group in old.items()},
               atlas_preserved=True,ridge=RIDGE)
    gates=dict(full_scene=len(samples)==4*N*len(EDGES) and lower>=threshold and collisions==0,
               straight_lines=straight['passed'],bridge_corridor=bridge['passed'],
               separation=spacing['surface_lower_m']>=25.,camera=camera['unchanged'],
               framing=all(r['visible_core_count']>=22 for r in compositions.values()),
               trails=120<=min(lengths)<=max(lengths)<=160,legacy_hidden=all(o.hide_render and o.hide_viewport for o in hidden),
               cpu=S.cycles.device=='CPU' and S.render.threads==2 and all(os.environ[k]==v for k,v in CPU_ENV.items()))
    data=dict(shot='S06',mode='check',master=str(MASTER),blender=bpy.app.version_string,
              priority='BELOW_NORMAL_PRIORITY_CLASS | CREATE_NO_WINDOW',threads=S.render.threads,device=S.cycles.device,
              isolation={k:os.environ[k] for k in [*REDIRECT,*CPU_ENV]},fps=FPS,frame_count=N,duration_s=N/FPS,
              source_frames=[FIRST,LAST],source_formula='601 + 119*i/149',shutter=SHUTTER,motion_blur_position='CENTER',
              frame_convention='Delivery frames 1..150. Time is (frame-1)/30. Shutter offsets in source frames. '
                               'NDC is [-1,1], right/up. Visibility requires center, nose, tail and both tips clear '
                               'of scene BVH occluders, and no closer overlapping projected aircraft box.',
              resolution=[1280,720],key_frames=key_frames,asset=asset,effects=effects,camera=camera,
              motion_model='p(t) = P0 + v * t * unit_direction, t0=0 s. Constant 3D velocity and fixed attitude throughout.',
              straight_line_gates=straight,bridge_corridor=bridge,motion=motion,flight_clearance=physical,
              separation=spacing,composition=compositions,frames=frames,gates=gates)
    assert all(gates.values()),gates
    dump(TMP/'geometry.json',data)
    log('Passed geometry gates',gates,'key frames',key_frames)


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
    assert c.samples==8 and c.use_denoising and not c.denoising_use_gpu and c.denoising_prefilter=='FAST'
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
    schedule=ref['key_frames'] if mode=='keys' else range(1,N+1)
    folder=OUT/'key_check' if mode=='keys' else TMP/'frames720'
    assert folder.resolve()==folder
    folder.mkdir(exist_ok=True)
    for f in schedule:
        i=f-1; expected=ref['frames'][i]
        seek(source(i)); C.view_layer.update()
        assert abs(cam.data.lens-expected['lens_mm'])<.00001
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
    target=OUT/'S06_v3_straight_clay_720p_30fps.mp4'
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
    assert meta.get('color_range')=='tv'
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
