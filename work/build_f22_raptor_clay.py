# -*- coding: utf-8 -*-
"""F-22A | Polar airframe in metres. No imported geometry or scene files.
Windows: run Blender 5.3's bundled python.exe -B -I -S with this file.
Default: rebuild from factory settings, render six plates and clean scratch.
--study keeps scratch until --finish. --only 1 5 selects plates for a study.
"""
from pathlib import Path
import os, sys, time, json, math, subprocess, shutil, argparse, struct, ctypes
BASE=Path(__file__).resolve().parents[1]
SCRATCH=BASE/'.tmp_f22'
OUT=BASE/'outputs'/'Alpine_Transit_30s'
PLATES=OUT/'f22_clay_study'
MODEL=OUT/'MX_f22_raptor_clay.blend'
AUDIT=PLATES/'f22_clay_report.json'
HIDE=dict(CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='-1',ROCR_VISIBLE_DEVICES='-1',
          ONEAPI_DEVICE_SELECTOR='*:cpu',OIDN_DEFAULT_DEVICE='CPU',CUDA_CACHE_DISABLE='1')

def command_line(args):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--study',action='store_true')
    p.add_argument('--only',type=int,nargs='+',choices=range(1,7))
    p.add_argument('--finish',action='store_true',help='Verify all plates and clean scratch')
    p.add_argument('--blender',default=r'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe')
    return p.parse_args(args)

def audit_files(clean):
    data=json.loads(AUDIT.read_text(encoding='utf8'))
    assert len(data['plates'])==6 and MODEL.stat().st_size>50000
    for shot in data['plates']:
        with open(shot['png'],'rb') as f:
            h=f.read(25)
            assert h[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>IIB',h[16:25])==(1024,576,8)
        with open(shot['jpg'],'rb') as f:
            assert f.read(2)==b'\xff\xd8'
            f.seek(-2,2)
            assert f.read()==b'\xff\xd9'
    if clean:
        assert SCRATCH.parent==BASE and SCRATCH.name=='.tmp_f22'
        if SCRATCH.exists():
            if SCRATCH.is_symlink() or SCRATCH.is_junction() or SCRATCH.resolve()!=SCRATCH:
                raise RuntimeError('Refusing redirected scratch path')
            shutil.rmtree(SCRATCH)
        assert not SCRATCH.exists()
    data['tmp_f22_cleaned']=not SCRATCH.exists()
    data['isolation']['scratch_exists_after_cleanup']=SCRATCH.exists()
    data['file_check']='all six 1024x576 PNG8 headers and six JPEG start/end markers verified'
    AUDIT.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
    print('validated',len(data['plates']),'plates | scratch cleaned',data['tmp_f22_cleaned'])

def launch(args):
    cfg=command_line(args)
    if cfg.finish: return audit_files(True)
    if cfg.only and not cfg.study: raise ValueError('--only requires --study')
    SCRATCH.mkdir(exist_ok=True)
    if SCRATCH.resolve()!=SCRATCH or SCRATCH.is_junction(): raise ValueError('scratch redirection')
    env=dict(os.environ,**HIDE)
    env.update(OMP_NUM_THREADS='4',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',TBB_NUM_THREADS='4',
               PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',PYTHONUTF8='1')
    for key,path in dict(TEMP='',TMP='',TMPDIR='',HOME='',USERPROFILE='',APPDATA='roaming',LOCALAPPDATA='local',
            XDG_CACHE_HOME='cache',XDG_CONFIG_HOME='config',BLENDER_USER_RESOURCES='blender',
            BLENDER_USER_CONFIG='config',BLENDER_USER_DATAFILES='datafiles',BLENDER_USER_SCRIPTS='scripts',
            BLENDER_USER_EXTENSIONS='extensions',PYTHONPYCACHEPREFIX='pyc').items():
        d=SCRATCH/path
        d.mkdir(exist_ok=True)
        env[key]=str(d)
    cmd=[cfg.blender,'-b','--factory-startup','--offline-mode','--disable-autoexec','--threads','4',
           '--python-exit-code','6','--python',str(Path(__file__).resolve()),'--',*args]
    log=SCRATCH/'cycles_cpu.log'
    with log.open('wb') as stream:
        status=subprocess.call(cmd,env=env,cwd=SCRATCH,stdin=subprocess.DEVNULL,stdout=stream,
                    stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    lines=log.read_text(encoding='utf8',errors='replace').splitlines()
    for line in (lines[-28:] if status else [s for s in lines if s.startswith('F22 ')]):print(line)
    if status: raise SystemExit(status)
    if not cfg.only: audit_files(not cfg.study)

if 'bpy' not in sys.modules:
    launch(sys.argv[1:])
    sys.exit(0)

import bpy
from mathutils import Vector, Matrix, Quaternion
from math import pi,sin,cos,sqrt,atan2,radians,exp,ceil,tan
from functools import lru_cache
from bisect import bisect_right
cfg=command_line(sys.argv[sys.argv.index('--')+1:])
assert all(os.environ.get(k)==v for k,v in HIDE.items())
assert Path(bpy.app.tempdir).resolve().is_relative_to(SCRATCH)
k32=ctypes.windll.kernel32
process=ctypes.c_void_p(-1)
# Limit only this background Blender process. 410 MiB leaves room for the
# lightweight launcher. OIDN may reserve more virtual than resident memory.
WS_MAX_MIB=410
assert k32.SetProcessWorkingSetSizeEx(process,ctypes.c_size_t(32<<20),ctypes.c_size_t(WS_MAX_MIB<<20),4),k32.GetLastError()
assert k32.GetPriorityClass(process)==0x4000, k32.GetPriorityClass(process)
start=time.perf_counter()
PLATES.mkdir(parents=True,exist_ok=True)

def say(*msgs): print('F22',*msgs,flush=True)

def peak_memory():
    counts=(ctypes.c_size_t*10)()
    ctypes.windll.psapi.GetProcessMemoryInfo(process,ctypes.byref(counts),ctypes.sizeof(counts))
    return round(counts[1]/1048576,2)

pref=bpy.context.preferences
pref.filepaths.use_auto_save_temporary_files=False
pref.filepaths.temporary_directory=str(SCRATCH)
pref.filepaths.save_version=0
pref.edit.use_global_undo=False
pref.system.memory_cache_limit=32
pref.system.use_gpu_subdivision=False
cycles_pref=pref.addons['cycles'].preferences
assert cycles_pref.compute_device_type=='NONE'
s=bpy.context.scene
s.name='F22 | Polar flight study'
for ob in list(bpy.data.objects): bpy.data.objects.remove(ob,do_unlink=True)
for c in list(bpy.data.collections): bpy.data.collections.remove(c)
s.unit_settings.system='METRIC'
s.unit_settings.scale_length=1.0
r=s.render
r.engine='CYCLES'
r.resolution_x,r.resolution_y,r.resolution_percentage=1024,576,100
r.threads_mode='FIXED'
r.threads=4
r.film_transparent=False
r.use_persistent_data=False
r.use_compositing=False
r.use_sequencer=False
r.compositor_device='CPU'
r.compositor_denoise_device='CPU'
r.dither_intensity=.65
cy=s.cycles
cy.device='CPU'
cy.samples=24
cy.use_adaptive_sampling=False
cy.use_denoising=True
cy.denoiser='OPENIMAGEDENOISE'
cy.denoising_use_gpu=False
cy.preview_denoising_use_gpu=False
cy.denoising_quality='HIGH'
cy.denoising_prefilter='ACCURATE'
cy.seed=71
cy.max_bounces=4
cy.diffuse_bounces=2
cy.glossy_bounces=2
cy.transparent_max_bounces=6
cy.transmission_bounces=3
cy.caustics_reflective=False
cy.caustics_refractive=False
cy.sample_clamp_indirect=3.5
cy.use_light_tree=True
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=0.0
say('boot',bpy.app.version_string,'priority 0x4000 | CPU x 4 |',peak_memory(),'MiB peak')

def collection(name,parent=None):
    c=bpy.data.collections.new(name)
    (parent or s.collection).children.link(c)
    return c
asset=collection('F22 / Raptor Clay')
studio=collection('STUDIO / CPU turntable')
root=bpy.data.objects.new('F22_Raptor_Root',None)
root.empty_display_type='PLAIN_AXES'
root.empty_display_size=1.0
root['axis_convention']='+X nose / +Y port / +Z up'
root['nominal_LWH_m']=[18.92,13.56,5.08]
root['integration_scale']=.70
asset.objects.link(root)
parts=[]
V=Vector

def section(title):
    global group
    group=collection(title,asset)

def surface(name,col,rough=.55,metal=0,ao=False,glass=0):
    m=bpy.data.materials.new('F22 / Clay / '+name)
    if isinstance(col,(int,float)): col=(col*1.018,col,col*.958)
    m.diffuse_color=(*col,1)
    t=m.node_tree
    t.nodes.clear()
    def node(kind,x,y):
        a=t.nodes.new('ShaderNode'+kind); a.location=(x,y); return a
    out=node('OutputMaterial',500,0)
    bs=node('BsdfPrincipled',-60,0)
    bs.inputs['Base Color'].default_value=(*col,1)
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    if ao:
        a=node('AmbientOcclusion',-660,40)
        a.inputs['Distance'].default_value=.26
        a.samples=4
        mix=node('MixRGB',-350,50)
        mix.inputs[1].default_value=(*(k*.48 for k in col),1)
        mix.inputs[2].default_value=(*col,1)
        t.links.new(a.outputs['AO'],mix.inputs[0]);t.links.new(mix.outputs[0],bs.inputs['Base Color'])
    out_socket=bs.outputs[0]
    if glass:
        bs.inputs['Coat Weight'].default_value=.42
        bs.inputs['Coat Roughness'].default_value=.13
        see=node('BsdfTransparent',-75,230)
        blend=node('MixShader',245,0)
        blend.inputs[0].default_value=glass
        t.links.new(out_socket,blend.inputs[1]); t.links.new(see.outputs[0],blend.inputs[2]);out_socket=blend.outputs[0]
    t.links.new(out_socket,out.inputs['Surface'])
    return m
clay=surface('Warm Matte Studio',.62,.51,0,True)
foil=surface('Porcelain edges',.716,.405,.065)
radome=surface('Quartz radome',.56,.52)
flap=surface('Flight controls',.531,.54,.025,True)
access=surface('Ceramic access panels',.572,.53,.01,True)
seal=surface('Elastic seals',(.265,.272,.28),.55)
gap=surface('Inset graphite',(.107,.116,.127),.65)
line=surface('Panel oxide',(.319,.323,.328),.6)
vent=surface('Vent titanium',(.215,.232,.241),.46,.30)
metal=surface('Nozzle vanes',(.333,.332,.32),.41,.51,True)
metal2=surface('Nozzle shields',(.43,.429,.42),.385,.42)
inner=surface('Ceramic throat',(.073,.079,.086),.59,.22)
black=surface('Light traps',(.010,.013,.017),.84)
frame=surface('Canopy joint',(.125,.143,.16),.34,.33)
smoke=surface('Smoke quartz',(.094,.114,.132),.215,.30,False,.385)
lens=surface('Opal nav lights',(.74,.785,.795),.23,.28)
seat=surface('ACES graphite',(.18,.195,.20),.71)


def mesh(name,verts,faces,mat=clay,smooth=False,reverse=False,ids=None):
    if not faces: raise ValueError(name)
    b=bpy.data.meshes.new(name)
    b.from_pydata(verts,[],[f[::-1] for f in faces] if reverse else faces)
    for m in mat if isinstance(mat,(tuple,list)) else [mat]: b.materials.append(m)
    if ids is not None: b.polygons.foreach_set('material_index',ids)
    if smooth: b.polygons.foreach_set('use_smooth',[True]*len(faces))
    b.update()
    ob=bpy.data.objects.new(name,b)
    group.objects.link(ob)
    ob.parent=root
    parts.append(ob)
    return ob

def mix(a,b,t): return a+(b-a)*t

def ramp(a,b,t):
    u=max(0.,min(1.,(t-a)/(b-a)))
    return u*u*(3-2*u)

def seq(a,b,n):return [mix(a,b,i/n) for i in range(n+1)]

def grid(name,rows,mat=clay,rev=False,smooth=True,wrap=False,ends=False,indices=None):
    n=len(rows[0]); m=len(rows)
    faces=[]; ids=[]
    for i in range(m-1):
        for j in range(n if wrap else n-1):
            a=i*n+j; b=i*n+(j+1)%n
            faces.append((a,a+n,b+n,b))
            if indices:ids.append(indices(i,j))
    if ends:
        faces.extend([tuple(range(n)),tuple(range(n*m-1,n*(m-1)-1,-1))])
        if indices:ids.extend([0,0])
    return mesh(name,[p for row in rows for p in row],faces,mat,smooth,rev,ids if indices else None)

def block(name,c,d,mat,bevel=0,ax=None):
    ax=ax or Matrix.Identity(3)
    v=[V(c)+ax@V((x*d[0]*.5,y*d[1]*.5,z*d[2]*.5)) for z in [-1,1] for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    ob=mesh(name,v,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],mat)
    if bevel:
        bev=ob.modifiers.new('Milled edges','BEVEL');bev.width=bevel;bev.segments=3;bev.harden_normals=True
    return ob

def oval(name,c,rad,mat,axis=None,n=20,m=10):
    ax=axis or Matrix.Identity(3)
    p=[V(c)+ax@V((rad[0]*cos(u)*cos(v),rad[1]*cos(u)*sin(v),rad[2]*sin(u)))
       for u in seq(-pi*.5+.012,pi*.5-.012,m) for v in seq(0,pi*2,n)[:-1]]
    return grid(name,[p[i:i+n] for i in range(0,len(p),n)],mat,True,True,True,True)

def wire(name,path,radius,mat,closed=False,n=7):
    path=[V(p) for p in path]; rows=[]; prev=None
    for i,p in enumerate(path):
        a=path[(i-1)%len(path)] if closed or i else p
        b=path[(i+1)%len(path)] if closed or i<len(path)-1 else p
        t=((p-a).normalized()+(b-p).normalized()).normalized()
        if prev is None: prev=V((0,0,1)) if abs(t.z)<.85 else V((0,1,0))
        up=t.cross(prev).normalized();prev=up.cross(t).normalized()
        rows.append([p+radius*(prev*cos(j*2*pi/n)+up*sin(j*2*pi/n)) for j in range(n)])
    if closed:rows.append(rows[0])
    return grid(name,rows,mat,True,True,True,not closed)

# Shape preserving Hermite interpolation keeps chines clear of overshoot.
def spline(pairs):
    x,y=zip(*sorted(pairs)); n=len(x)
    d=[(y[i+1]-y[i])/(x[i+1]-x[i]) for i in range(n-1)]
    m=[d[0]]+[0 if a*b<=0 else 2*a*b/(a+b) for a,b in zip(d,d[1:])]+[d[-1]]
    def value(u):
        if u<=x[0]:return y[0]
        if u>=x[-1]:return y[-1]
        k=bisect_right(x,u)-1; h=x[k+1]-x[k];t=(u-x[k])/h
        return mix(y[k],y[k+1],t*t*(3-2*t))+t*(1-t)*h*((1-t)*m[k]-t*m[k+1])
    return value

def table(records):
    return [spline((a[0],a[j]) for a in records) for j in range(1,len(records[0]))]

SIDE=[(1,'L'),(-1,'R')]

# Conformal skins are sliced at each vertex. The rebate is a separate swept
# section with a graphite floor and two bevels, in metres on the final surface.
class Skin:
    def __init__(self,func,rev=False):
        self.fn=func;self.rev=rev
    def __call__(self,x,y,h=0):return V(self.fn(x,y,h))
    def seam(self,name,poly,w=.014,mat=line,h=.007,loop=False,step=.135):
        path=[]
        p=[V(q) for q in poly]
        if loop:p.append(p[0])
        for a,b in zip(p,p[1:]):
            d=(b-a).length
            if d<.00001:continue
            for t in seq(0,1,max(1,ceil(d/step)))[:-1]:
                hit=self(*a.lerp(b,t),h)
                if not path or (path[-1]-hit).length>.0001:path.append(hit)
        if not loop:path.append(self(*p[-1],h))
        return wire(name,path,w*.5,mat,loop,5)
    def patch(self,name,poly,mat=access,w=.014,joint=line,h=.008,step=.12):
        # Subdivide on the shorter cross sections. This also supports notched edges.
        xs=sorted(set(round(x,6) for x,y in poly))
        edges=list(zip(poly,poly[1:]+poly[:1]));v=[];fs=[]
        for a,b in zip(xs,xs[1:]):
            mid=(a+b)*.5
            def y_at(e,x):
                (x0,y0),(x1,y1)=e
                return mix(y0,y1,(x-x0)/(x1-x0))
            spans=sorted([e for e in edges if min(e[0][0],e[1][0])<mid<max(e[0][0],e[1][0])],key=lambda e:y_at(e,mid))
            for lo,hi in zip(spans[::2],spans[1::2]):
                nx=max(1,ceil((b-a)/step)); ny=max(1,ceil(max(y_at(hi,q)-y_at(lo,q) for q in [a,b])/step))
                prev=[]
                for x in seq(a,b,nx):
                    u,d=y_at(lo,x),y_at(hi,x)
                    if abs(u-d)<1.e-5:
                        row=[len(v)]*(ny+1);v.append(self(x,u,h))
                    else:
                        row=list(range(len(v),len(v)+ny+1));v.extend(self(x,y,h) for y in seq(u,d,ny))
                    if prev:
                        for i in range(ny):
                            f=tuple(dict.fromkeys([prev[i],row[i],row[i+1],prev[i+1]]))
                            if len(f)>=3:fs.append(f)
                    prev=row
        ob=mesh(name,v,fs,mat,True,self.rev)
        if w:self.seam(name+' | reveal',poly,w,joint,h-.002,True,min(step,.108))
        return ob
    def disc(self,name,x,y,a,b,mat=seal,h=.017,n=18):
        outline=[(x+a*cos(t),y+b*sin(t)) for t in seq(0,2*pi,n)[:-1]]
        return mesh(name,[self(i,j,h) for i,j in outline]+[self(x,y,h+.002)],[(i,(i+1)%n,n) for i in range(n)],mat,True,self.rev)

def chamfer(x,y,l,w,c):
    a,b=l*.5,w*.5
    return [(x+u,y+v) for u,v in [(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c),(-a+c,-b)]]

def slats(sf,prefix,x,y,l,w,n,skew=0,h=.014):
    def pt(u,v):return (x+u+skew*v,y+v)
    sf.patch(prefix+' | surround',[pt(u,v) for u,v in chamfer(0,0,l+.105,w+.082,.043)],flap,.014,line,h)
    sf.patch(prefix+' | throat',[pt(u,v) for u,v in chamfer(0,0,l,w,.024)],inner,.018,seal,h+.007)
    pitch=l/(n+.3)
    for i in range(n):
        u=-l/2+(.58+i)*pitch
        rows=[[sf(*pt(u+j*pitch,v),h+z) for v in seq(-.48*w,.48*w,4)] for j,z in [(-.32,.01),(-.18,.039),(.18,.024),(.29,.01)]]
        grid(prefix+' | louvre %02d'%(i+1),rows,metal2,sf.rev,False)

say('materials',len(bpy.data.materials))

# 01. Station loft. Stations are longitudinal X, with separate dorsal and
# ventral ordinates at the stringers. Y=1.10 / 1.00 are the intake joints.
section('01  •  Chines and blended centrebody')
J=2.08
A=-7.12
fw,ft,fb,fc=table([
 (J,1.10,1.007,-1.054,.56),(2.85,1.087,.974,-1.01,.442),
 (3.6,1.049,.862,-.977,.329),(4.36,1.008,.778,-.921,.228),
 (5.45,.929,.739,-.838,.104),(6.38,.823,.673,-.73,.045),
 (7.30,.699,.518,-.602,-.006),(8.20,.509,.311,-.436,-.051),
 (9.05,.246,.057,-.255,-.088),(9.47,.084,-.053,-.166,-.11),(9.65,.001,-.12,-.121,-.1205)])
upnose=spline([(0,1),(.015,.99995),(.24,.972),(.42,.899),(.57,.78),(.7,.591),(.813,.352),(.937,.113),(1,0)])
dnnose=spline([(0,1),(.015,.99998),(.28,.985),(.5,.932),(.68,.8),(.79,.614),(.895,.312),(.971,.083),(1,0)])
dnbay=spline([(0,1),(.28,.999),(.5,.994),(.78,.981),(.88,.972),(1/1.10,.955),(.942,.80),(.98,.26),(1,0)])
def nose(x,t,k):
    t=abs(t)
    if k==1:return mix(fc(x),ft(x),upnose(t))
    return mix(fc(x),fb(x),mix(dnnose(t),dnbay(t),ramp(7.65,3.45,x)))

YU=[0,.24,.52,.8,1.10,1.42,1.77,2.10,2.32,2.45,2.50]
YD=[0,.19,.38,.66,1.,1.32,1.68,1.92,2.09,2.22,2.4,2.50]
width=spline([(A,2.18),(-6.4,2.36),(-5.05,2.485),(-4.2,2.5),(-1.5,2.54),(1.4,2.52),(J,2.50)])
U=table([
 [J]+[nose(J,y/1.1,1) for y in YU[:5]]+[.431,.321,.242,.196,.166,.145],
 [1.32,1.022,1.005,.944,.831,.695,.548,.403,.282,.228,.181,.14],
 [.30,.983,.964,.921,.865,.789,.677,.505,.334,.231,.166,.131],
 [-1.24,.904,.906,.904,.89,.851,.739,.555,.363,.23,.157,.11],
 [-2.8,.703,.73,.834,.926,.96,.857,.64,.393,.213,.129,.086],
 [-4.18,.476,.527,.731,.933,.985,.869,.622,.349,.194,.101,.049],
 [-5.41,.309,.386,.679,.847,.902,.816,.535,.271,.133,.035,.002],
 [-6.32,.229,.352,.572,.713,.746,.69,.464,.199,.074,.002,-.024],
 [A,.106,.277,.427,.51,.531,.513,.38,.134,.03,-.026,-.053]])
D=table([
 [J]+[nose(J,y/1.1,-1) for y in YD[:5]]+[-.987,-.922,-.826,-.688,-.526,-.107,.145],
 [1.32,-1.046,-1.046,-1.044,-1.037,-1.013,-.987,-.879,-.681,-.528,-.415,-.122,.14],
 [.30,-1.062,-1.062,-1.061,-1.056,-1.046,-1.021,-.877,-.639,-.487,-.338,-.11,.131],
 [-1.3,-1.055,-1.057,-1.059,-1.064,-1.075,-1.055,-.909,-.653,-.49,-.338,-.095,.11],
 [-2.06,-1.05,-1.062,-1.081,-1.095,-1.104,-1.071,-.971,-.824,-.637,-.438,-.105,.09],
 [-3.21,-1.012,-1.021,-1.043,-1.084,-1.125,-1.080,-.934,-.73,-.504,-.354,-.113,.073],
 [-4.62,-.668,-.746,-.911,-1.054,-1.115,-1.055,-.882,-.626,-.41,-.25,-.108,.028],
 [-5.75,-.381,-.497,-.764,-.931,-1.00,-.953,-.815,-.575,-.35,-.23,-.13,-.011],
 [-6.39,-.326,-.481,-.693,-.843,-.91,-.89,-.786,-.554,-.329,-.216,-.14,-.027],
 [A,-.296,-.436,-.656,-.747,-.78,-.759,-.702,-.543,-.31,-.213,-.146,-.053]])
@lru_cache(maxsize=1024)
def aftline(x,k):
    ys,fs=(YU,U) if k==1 else (YD,D)
    return spline(zip(ys,[f(x) for f in fs]))

def hull(x,y,k):
    return nose(x,y/fw(x),k) if x>J else aftline(x,k)(abs(y)*2.5/width(x))

def body(k,sg=1):return Skin(lambda x,y,h:(x,sg*y,hull(x,y,k)+k*h),k*sg<0)
T,B=body(1),body(-1)
# Unified half profiles on each side of the chine. The plane of the inlet is
# left open. No forebody cap or solid nacelle crosses the two ducts.
for k,label in SIDE:
    xs=sorted(set(seq(J,9.65,98)+[4.36,7.34,9.47]))
    ts=sorted(set(seq(-1,1,72)+[-1/1.10,1/1.10,-.98,.98]))
    grid('Radome to cockpit | '+label, [[(x,t*fw(x),nose(x,t,k)) for t in ts] for x in xs],
         [clay,radome],k<0,indices=lambda i,j:int(xs[i]>=7.34))
    ys=YU if k==1 else YD
    q=sorted(set(seq(-2.5,2.5,92)+ys+[-y for y in ys]))
    grid('Continuous twin shoulders | '+label,[[(x,t*width(x)/2.5,aftline(x,k)(abs(t))) for t in q] for x in seq(A,J,116)],clay,k<0)
    for x in [7.34,6.83]:
        wire('Radome dielectric scarf',[(x,t*fw(x),nose(x,t,k)+k*.002) for t in ts],.011 if x>7 else .0055,seal if x>7 else line)
for sign,p in SIDE:
    wire(p+' | Knife chine',[(x,sign*fw(x),fc(x)) for x in seq(4.36,9.53,67)],.008,foil)
# Close the buried aft former inside the two transition sleeves.
grid('Aft titanium former',[[(A,y,hull(A,y,k)) for k in [-1,1]] for y in seq(-width(A),width(A),96)],inner,True)

section('02  •  Caret lips and inlet trunks')
for sg,p in SIDE:
    # The outer cowl and splitter are ruled back to exactly the same stringers
    # as the shoulder shell. Each radiator-like inlet is open into a curved duct.
    def P(x,y,z):return V((x,y*sg,z))
    C0=P(4.36,fw(4.36),fc(4.36)); C1=P(3.37,2.454,.174)
    C2=P(2.845,1.837,-.906); C3=P(3.712,.758,-.876)
    def caret(u,v):return C0.lerp(C1,u).lerp(C3.lerp(C2,u),v)
    def cowling(u,t,k):
        a=caret(u,0 if k>0 else 1)
        y=mix(1.1,2.5,u) if k>0 else mix(1.,2.09,u)
        b=P(J,y,hull(J,y,k))
        c=a.lerp(b,t)
        if k>0:
            # Shoulder inboard edge follows the cockpit rail, without a gap.
            c.z+=((fc(c.x)-mix(C0.z,fc(J),t))*(1-u)**3+.026*sin(pi*t)*sin(pi*u))
            c.y+=sg*(fw(c.x)-mix(abs(C0.y),fw(J),t))*(1-u)**3
        else:
            c.z-=.029*sin(pi*t)*sin(pi*u)
        return c
    for k in [1,-1]:
        sf=Skin(lambda t,u,h:cowling(u,t,k)+V((0,0,k*h)),sg*k>0)
        grid(p+' | '+('Upper ramp' if k==1 else 'Lower cowl'),[[sf(t,u) for u in seq(0,1,26)] for t in seq(0,1,20)],clay,sf.rev)
        sf.seam(p+' | Scarf lip',[(.125,.01),(.125,.99)],.013,line)
        if k>0:
            sf.patch(p+' | Aperture window',[(.34,.43),(.38,.5),(.67,.55),(.59,.43)],seal,.014,metal2,.012,.055)
            sf.seam(p+' | Compression ramp',[(.2,.839),(.72,.81),(.91,.73),(.998,.73)],.012,line)
        else:
            sf.patch(p+' | Lower splitter service',[(.25,.17),(.24,.76),(.55,.84),(.82,.76),(.81,.17)],access,.016,seal,.012,.08)
    def wall(v,t):
        y=2.5-.41*v
        return C1.lerp(C2,v).lerp(P(J,y,hull(J,y,-1)),t)
    grid(p+' | Trapezoid outboard cheek',[[wall(v,t) for v in seq(0,1,20)] for t in seq(0,1,14)],clay,sg>0)
    for t in [.115,.27]:wire(p+' | Cheek break',[wall(v,t) for v in seq(0,1,16)],.0085,line)
    # Diverter edge at the junction of inlet and nose.
    grid(p+' | Splitter floor',[[C3.lerp(P(J,1,hull(J,1,-1)),t).lerp(P(mix(3.712,J,t),.741,hull(mix(3.712,J,t),.741,-1)),v) for v in [0,1]] for t in seq(0,1,20)],flap,sg<0)
    uv=[(0,0),(1,0),(1,1),(0,1)]
    def ring(a,b,left):return [caret(mix(left,1-a,u),mix(b,1-b,v)) for u,v in uv]
    perimeter=[ring(0,0,0),ring(.012,.016,.046),ring(.098,.063,.079),ring(.119,.079,.094)]
    for i,rr in enumerate(perimeter[1:]):
        for pt in rr: pt.x+=[.021,.005,-.035][i]
    grid(p+' | Machined caret lip',perimeter,[foil,clay,metal2],sg>0,False,True,indices=lambda i,j:i)
    duct=[perimeter[-1]]
    for x,yt,yb,yi,zt,zb in [(2.48,2.249,1.785,1.053,.098,-.727),(1.73,2.123,1.756,1.103,.086,-.684),(.95,1.966,1.625,.998,.117,-.65),(.18,1.762,1.536,.79,.187,-.641)]:
        duct.append([P(x,yi,zt),P(x,yt,zt),P(x,yb,zb),P(x,yi,zb)])
    grid(p+' | Deep S duct',duct,[inner,black,metal2,vent],sg>0,False,True,indices=lambda i,j:2 if i==0 and j==3 else (3 if i==0 and j in [1,2] else int(i>=2 or j==0)))
    mesh(p+' | Recessed labyrinth',duct[-1],[(0,1,2,3)],black,False,sg>0)
    for k,t in enumerate([.28,.39,.50]):
        a,b=duct[0],duct[1]
        wire(p+' | Boundary layer slot',[a[3].lerp(b[3],t).lerp(a[0].lerp(b[0],t),v) for v in [.09,.82]],.012,vent)
    wire(p+' | Splitter lip',[caret(.061,t)+V((.019,0,0)) for t in [0,1]],.016,inner)
    oval(p+' | Duct guide',(1.82,1.22*sg,-.32),(.79,.128,.249),inner)
say('loft + intakes',len(parts),peak_memory())


# 03. Airfoil ordinates are given from the trailing edge to the stagnation line.
section('03  •  Diamond wings and flaperons')
profile=spline([(0,.016),(.053,.165),(.146,.373),(.33,.694),(.55,.966),(.64,1),(.78,.934),(.89,.704),(.966,.355),(.994,.13),(1,.003)])
LE=tan(radians(42)); TE=tan(radians(17)); CANT=tan(radians(28))

def foil_pair(title,lo,hi,tail,lead,coords,sg,vertical=False,breaks=()):
    spans=sorted(set(seq(lo,hi,34)+list(breaks)))
    chords=sorted(set(seq(0,1,27)+[.012,.97,.989,.997]))
    sides=[]
    for k in [1,-1]:
        sf=Skin(lambda x,y,h,k=k:coords(x,y,k,h),sg*k*(1 if vertical else -1)>0)
        sides.append(sf)
        grid(title+(' | A' if k==1 else ' | B'),[[sf(mix(tail(y),lead(y),u),y) for y in spans] for u in chords],clay,sf.rev)
    for i,edge in enumerate([tail,lead]):
        grid(title+(' | TE' if i==0 else ' | LE'),[[face(edge(y),y) for face in sides] for y in spans],foil,sides[0].rev^(i==1),False)
    for i,y in enumerate([lo,hi]):
        grid(title+(' | root' if i==0 else ' | cap'),[[sf(mix(tail(y),lead(y),u),y) for sf in sides] for u in chords],foil,sides[0].rev^(i==0),False)
    return sides

def wle(y):return 1.375-LE*(y-2.5)-max(0,y-6.42)*.38
def wte(y):return -5.292+TE*(y-2.5)+max(0,y-6.36)*.809
def wing(x,y,k,h):
    u=(x-wte(y))/(wle(y)-wte(y))
    t=(y-2.5)/4.28
    return .046-.078*t+(.055-.045*t)*u+.025*sin(pi*u)*(1-t)+k*(.009+(.218-.173*t)*profile(u)+h)

for sg,p in SIDE:
    fs=foil_pair(p+' | Main plane',1.86,6.78,wte,wle,lambda x,y,k,h:(x,y*sg,wing(x,y,k,h)),sg,False,[2.5,6.36,6.42])
    for k,sf in zip([1,-1],fs):
        lab=p+(' | upper ' if k==1 else ' | lower ')
        def wh(y):return wle(y)-.505+.058*(y-2.56)
        for a,b in [(2.56,4.51),(4.529,6.42)]:
            sf.patch(lab+'LEF',[(wle(a)-.046,a),(wle(b)-.046,b),(wh(b),b),(wh(a),a)],flap,.012,line,.007,.13)
        sf.seam(lab+'LEF hinge',[(wh(2.56),2.56),(wh(6.42),6.42)],.021,seal,.005)
        sf.seam(lab+'LE abrasion shield',[(wle(2.58)-.092,2.58),(wle(6.41)-.081,6.41)],.009,metal2)
        for i,(a,b,d0,d1) in enumerate([(2.585,4.53,1.09,.862),(4.562,6.056,.841,.556)]):
            poly=[(wte(a)+.028,a),(wte(b)+.028,b),(wte(b)+d1-.09,b),(wte(b)+d1,b-.066),(wte(a)+d0,a+.07),(wte(a)+d0-.075,a)]
            sf.patch(lab+['flaperon','aileron'][i],poly,flap,.021,seal,.008,.13)
            sf.seam(lab+'hinge fairing',[(wte(a)+d0+.049,a+.11),(wte(b)+d1+.055,b-.111)],.014,line)
            sf.seam(lab+'trailing edge',[(wte(a)+.172,a+.026),(wte(b)+.102,b-.026)],.011,metal2,.014)
            sf.seam(lab+'control slot',[(wte(b)+.025,b),(wte(b)+d1,b)],.034,gap,.011)
            for f in [.134,.874]:
                y=mix(a,b,f);x=wte(y)+mix(d0,d1,f)
                sf.patch(lab+'hinge knuckle',[(x-.078,y-.066),(x+.071,y-.055),(x+.092,y+.065),(x-.041,y+.055)],metal2,.009,seal,.015)
        if k==1:
            for i,y in enumerate([3.43,4.508,5.371,6.206]):
                d=1.156-(y-2.5)*.129
                sf.seam(lab+'rib break',[(wte(y)+d,y),(wh(y)-.03,y)],.011,metal2,.006)
            sf.seam(lab+'spar',[(-.82,2.6),(-1.381,3.43),(-2.19,4.51),(-2.637,5.37),(-2.885,6.206)],.011,metal2)
            sf.patch(lab+'root walk',[(.574,2.675),(-.076,3.214),(-2.427,3.214),(-2.602,3.044),(-2.501,2.692)],access,.011,metal2)
        else:
            sf.patch(lab+'root shield',[(.719,2.569),(.309,3.054),(-.477,3.054),(-.192,2.569)],access,.013,metal2)
            sf.seam(lab+'spanwise splice',[(-3.541,2.713),(-3.423,3.322),(-3.041,4.55),(-2.908,5.631)],.009,metal2)
            for j in range(5):
                x=-.761-.431*j;y=3.277+.086*j
                sf.patch(lab+'access diamond',[(x+.157,y),(x,y+.131),(x-.157,y),(x,y-.131)],access,.009,metal2,.009)
            sf.patch(lab+'drain', [(-2.875,3.77),(-2.97,3.839),(-3.065,3.77),(-2.97,3.70)],vent,.01,metal2)
        sf.patch(lab+'tip insert',[(-2.583,6.214),(-2.89,6.704),(-3.58,6.704),(-3.87,6.214)],flap,.014,metal2)
        sf.patch(lab+'formation strip',chamfer(-3.36,6.536,.375,.049,.019),foil,.011,line,.016)
        sf.disc(lab+'wing light bezel',-3.029,6.392,.104,.085,vent,.025)
        oval(lab+'wing light',sf(-3.029,6.392,.034),(.078,.061,.039),lens)
    # Two pronounced spindle-shaped actuator covers per half-wing, as seen on
    # the closed-door flypast. The broad ends blend into the control surfaces.
    for i,y in enumerate([2.842,4.987]):
        x=wte(y)+[1.017,.759][i]
        size=[.918,.71][i];rows=[]
        for u in seq(-1,1,32):
            r0=(.232-.018*i)*(1.001-abs(u)**1.66)**.86*(1-.071*u)
            q=x+size*u
            rows.append([(q,sg*(y+r0*cos(v)),wing(q,y+r0*cos(v),-1,.001)-.924*r0*sin(v)) for v in seq(0,pi,16)])
        grid(p+' | Flaperon jack %d'%i,rows,[access,metal2],sg<0,True,indices=lambda i,j:int(i in [13,14]))
        wire(p+' | Fairing seal',rows[15],.009,seal)

section('04  •  Stabilators and pivot housings')
def hle(y):return -5.353-(y-2.12)*LE-max(0,y-4.23)*.43
def hte(y):return -8.785-.311*(y-2.12)+max(0,y-3.59)*1.237
def stab(x,y,k,h):
    u=(x-hte(y))/(hle(y)-hte(y))
    return -.065-.037*(y-2.1)+.075*u+k*(.011+(.117-.028*(y-2.1))*profile(u)+h)
for sg,p in SIDE:
    fs=foil_pair(p+' | All-moving slab',1.964,4.675,hte,hle,lambda x,y,k,h:(x,sg*y,stab(x,y,k,h)),sg,False,[3.59,4.23])
    for sf in fs:
        sf.patch(p+' | Tip reinforcement',[(hle(2.36)-.264,2.36),(hle(4.16)-.263,4.16),(-7.993,4.486),(-8.113,4.486),(-8.984,3.573),(-8.603,2.36)],access,.014,line)
        sf.seam(p+' | Spar break',[(hle(2.32)-.157,2.32),(hle(4.16)-.155,4.16)],.013,line)
        sf.seam(p+' | Pivot rib',[(-8.56,2.491),(-5.982,2.491)],.018,line,.014)
    oval(p+' | Pivot sleeve',(-6.574,sg*2.34,-.052),(.544,.294,.194),metal2)

section('05  •  Canted fins and rudders')
Z0=.1; Z1=3.83
def vle(z):return -2.947-.919*(z-Z0)-max(0,z-3.723)*1.30
def vte(z):return -7.903+.182*(z-Z0)+max(0,z-3.707)*.812
def fin_y(x,z,k,h):
    u=(x-vte(z))/(vle(z)-vte(z))
    return 1.958+CANT*(z-Z0)+k*(.012+(.163-.033*(z-Z0))*profile(u)+h)
for sg,p in SIDE:
    fs=foil_pair(p+' | 28 degree fin',Z0,Z1,vte,vle,lambda x,z,k,h:(x,sg*fin_y(x,z,k,h),z),sg,True,[3.707,3.723])
    for sf in fs:
        hinge=lambda z:vte(z)+1.11-.221*(z-.42)
        sf.patch(p+' | Balanced rudder',[(vte(.5)+.102,.5),(hinge(.5)-.1,.5),(hinge(.61),.61),(hinge(3.29),3.29),(vte(3.395)+.047,3.395),(vte(.66)+.042,.66)],flap,.026,gap)
        sf.seam(p+' | Rudder spar',[(hinge(.59)+.099,.59),(hinge(3.36)+.1,3.36)],.014,line)
        sf.patch(p+' | Fin access',[(-3.909,.72),(-5.84,2.828),(-6.334,2.828),(-6.25,.863),(-6.11,.729)],access,.015,line)
        sf.seam(p+' | Fin LE',[(vle(.51)-.195,.51),(vle(3.628)-.171,3.628)],.016,line)
        sf.patch(p+' | Dielectric tip',[(vle(3.471)-.04,3.471),(vle(3.691)-.044,3.691),(vte(3.691)+.05,3.691),(vte(3.471)+.05,3.471)],metal2,.013,seal)
        sf.patch(p+' | Formation blade',chamfer(-6.568,3.582,.517,.082,.028),foil,.012,seal,.019)
        sf.seam(p+' | Root joint',[(vte(.442)+.12,.442),(vle(.442)-.095,.442)],.024,gap)
        for z in [.778,1.956,3.139]:
            sf.patch(p+' | Rudder hinge',chamfer(hinge(z),z,.133,.112,.024),metal2,.012,line,.022)
    oval(p+' | Root fillet',(-4.522,sg*2.045,.313),(1.771,.293,.238),clay)
    oval(p+' | Fin tip antenna',(-6.711,sg*fin_y(-6.711,3.74,1,-.055),3.739),(.364,.083,.072),access)
say('lifting surfaces',len(parts),peak_memory())


section('06  •  Exhaust transitions and booms')
# The liner and shroud blend between a superellipse and four flat leaves.
# Paddle edge teeth are explicit vertices, including the underside.
for sg,p in SIDE:
    CY=.991; CZ=-.119
    def ep(x,y,z):return V((x,sg*(CY+y),CZ+z))
    def sleeve(x,hw,hh,power):
        def q(a):return math.copysign(abs(a)**power,a)
        return [ep(x,hw*q(cos(t)),hh*q(sin(t))) for t in seq(0,2*pi,48)[:-1]]
    shells=[sleeve(*params) for params in [(-6.51,.903,.718,.76),(-6.98,.908,.665,.715),(-7.365,.884,.579,.466),(-7.61,.87,.53,.26),(-7.9,.858,.47,.135)]]
    grid(p+' | Shoulder shield',shells,[access,metal2,vent],sg<0,False,True,indices=lambda i,j:0 if i<2 else (1 if i==2 else 2))
    # Open refractory liner. Stepped rings, two flameholders and radial links
    # are all behind the throat. The centrebody aft former is hidden here.
    grid(p+' | Refractory tunnel',[sleeve(-7.133,.717,.473,.68),sleeve(-7.42,.736,.458,.41),sleeve(-7.92,.762,.381,.12)],black,sg>0,False,True)
    for i,(x,w,h,q) in enumerate([(-7.191,.586,.405,.84),(-7.238,.362,.28,.89),(-7.51,.739,.428,.34),(-7.76,.754,.387,.21)]):
        wire(p+' | Burner frame '+str(i),sleeve(x,w,h,q),.028 if i<2 else .014,inner if i>=2 else vent,True)
    for j in range(12):
        v=pi*j/6
        wire(p+' | Flameholder stay',[ep(-7.198,.356*cos(v),.272*sin(v)),ep(-7.19,.629*cos(v),.407*sin(v))],.013,inner)
    for k in [1,-1]:
        title=p+(' | Upper' if k==1 else ' | Lower')
        # Spanwise trapezoidal armour petals on the convergent transition.
        def joint(j):return -7.77+.364*abs(abs(j-5)-3)/3-.135*(j==5)
        rows=[]
        for t in [0,.31,.62,.965,1]:
            row=[]
            for j in range(11):
                y=(j-5)/5; x=mix(-6.624,joint(j),t)
                hh=mix(.783-.339*abs(y)**2.2,.516-.019*abs(y)**3,t)
                row.append(ep(x,y*mix(.817,.853,t),k*hh))
            rows.append(row)
        grid(title+' | Chevron cuffs',rows,[flap,access,metal2],sg*k>0,False,indices=lambda i,j:2 if i==3 else int((j//2)%2))
        wire(title+' | Chevron gasket',rows[-1],.021,inner)
        # Each paddle is built in two skins, with a serrated terminal edge and
        # actual tapered thickness. Ten spanwise thermal strips run into it.
        def point(j,f,under=0):
            y=(j-5)*.2
            x=mix(-7.564,-9.27+.376*abs(y),f)
            h=mix(.454,.302,f)-.012*y*y+.028*sin(pi*f)-under*mix(.104,.076,f)
            return ep(x,y*mix(.822,.77,f),k*h)
        # The six central back corners establish the common rear reference.
        def blade_pt(j,f,under=0):
            v=point(j,f,under)
            if j==5:v.x=-7.564-1.706*f
            return v
        fs=[0,.12,.205,.23,.629,.659,.936,.982,1]
        outer=[[blade_pt(j,t) for j in range(11)] for t in fs]
        inside=[[blade_pt(j,t,1) for j in range(11)] for t in fs]
        grid(title+' | Vector paddle',outer,[metal,metal2,vent,seal],sg*k>0,False,
             indices=lambda i,j:2 if i in [0,2,5] else (1 if i==7 else int(j in [0,9])))
        grid(title+' | Cooled interior',inside,[inner,vent],sg*k<0,False,indices=lambda i,j:int(i in [4,6]))
        grid(title+' | Ceramic edge',[outer[-1],inside[-1]],metal2,sg*k>0,False)
        for j in range(11):
            if j in [0,10]:
                grid(title+' | End flange',[[a[j],b[j]] for a,b in zip(outer,inside)],vent,(j==0)^(sg*k<0),False)
            else:
                wire(title+' | Petal seal',[row[j] for row in outer[1:-1]],.011,inner)
                wire(title+' | Inner flute',[row[j] for row in inside[:-1]],.015,vent)
        for j in [1,3,7,9]:
            startpt=blade_pt(j,.24);endpt=blade_pt(j,.58)
            wire(title+' | Actuator rib',[startpt,endpt],.021,metal2)
    for d in [1,-1]:
        # Cheeks are thick, forward-canted plates, leaving a real rectangular gap.
        outline=[(-7.56,.489),(-7.982,.441),(-8.735,.317),(-9.024,.163),(-8.908,0),(-9.024,-.163),(-8.735,-.317),(-7.982,-.441),(-7.56,-.489)]
        verts=[[ep(x,d*(w+.04*(x+7.6)),z) for x,z in outline] for w in [.81,.912]]
        grid(p+' | Nozzle cheek',verts,[vent,metal2,inner],sg*d>0,False,True,True,lambda i,j:1 if j in [1,2,5,6] else 0)
        wire(p+' | Cheek reinforcement',[ep(x,d*(.918+.04*(x+7.6)),z) for x,z in [(-7.736,.207),(-8.622,.131),(-8.762,0),(-8.622,-.131),(-7.736,-.207)]],.018,seal)
        oval(p+' | Hinge trunnion',ep(-8.064,d*.889,0),(.116,.042,.116),metal2)
    # Thrust fairings run under the fins and support the stabilator roots.
    rows=[]
    for x,y,w,h,z in [(-4.35,2.116,.16,.114,.064),(-5.607,2.15,.303,.24,.026),(-6.727,2.127,.292,.263,-.016),(-7.658,2.064,.243,.204,-.063),(-8.183,2.022,.201,.128,-.093),(-8.667,2.01,.102,.046,-.103)]:
        rows.append([(x-(.153 if x<-8.6 and i in [0,3] else 0),sg*(y+w*u),z+v*h) for i,(u,v) in enumerate([(-1,0),(-.49,1),(.48,1),(1,0),(.48,-1),(-.49,-1)])])
    grid(p+' | Tail sting',rows,[clay,flap,metal2],sg>0,False,True,True,lambda i,j:2 if i==4 else int(j in [1,4]))
    for row in rows[3:5]:wire(p+' | Boom joint',row,.012,line,True)
rows=[]
for x,w,h in [(-5.17,.174,.308),(-5.791,.229,.421),(-6.96,.221,.343),(-7.684,.173,.224),(-8.922,.158,.253),(-9.182,.097,.226)]:
    rows.append([(x,w*math.cos(t),-.108+h*math.sin(t)) for t in seq(0,2*pi,14)[:-1]])
grid('Centre beaver tail',rows,flap,False,True,True,True)
say('exhaust',len(parts),peak_memory())


section('07  •  Canopy and cockpit')
can_w,can_h=table([(2.614,.021,.006),(2.98,.351,.136),(3.45,.501,.388),
    (3.94,.564,.612),(4.49,.579,.754),(4.99,.564,.753),(5.46,.523,.655),
    (5.98,.443,.473),(6.419,.308,.276),(6.789,.151,.109),(7.038,.012,.004)])

def bubble(x,v,offset=0):
    w=can_w(x)
    base=hull(x,w,1)+.039
    return V((x,w*sin(v),mix(base,ft(x)+can_h(x)+.049,cos(v)**.97)+offset))
xx=seq(2.614,7.038,86)
grid('Single piece smoke canopy',[[bubble(x,a) for a in seq(-pi/2,pi/2,40)] for x in xx],smoke)
for sg,p in SIDE:
    rows=[]
    for x in xx:
        w=can_w(x);sill=.111*(.07+.93*ramp(2.614,2.98,x)*ramp(7.038,6.76,x))
        rows.append([bubble(x,sg*pi/2),T(x,sg*(w+.016),.049),T(x,sg*(w+sill*.88),.029),T(x,sg*(w+sill),.003)])
    grid(p+' | Raised canopy sill',rows,[frame,flap,foil],sg<0,False,indices=lambda i,j:j)
    wire(p+' | Canopy seal',[bubble(x,sg*pi/2) for x in xx],.024,frame)
    wire(p+' | Rim rebate',[r0[-1] for r0 in rows],.012,gap)
    wire(p+' | Inside rail',[bubble(x,sg*pi/2,-.017) for x in xx],.026,inner)
    block(p+' | Seat side bolster',(4.238,.239*sg,1.051),(.388,.084,.348),seat,.036)
    wire(p+' | Harness',[(4.17,.137*sg,1.267),(4.294,.168*sg,1.211),(4.401,.091*sg,.951)],.032,metal2)
    wire(p+' | Combiner arm',[(5.518,.151*sg,.88),(5.384,.142*sg,1.106)],.013,inner)
for x,h in [(2.887,.019),(6.872,.011)]:
    wire('Terminal bonding bead',[bubble(x,v,.002) for v in seq(-pi/2,pi/2,32)],h,frame)
block('ACES II | pan',(4.477,0,.856),(.778,.544,.128),inner,.048)
block('ACES II | backrest',(4.203,0,1.061),(.243,.47,.551),inner,.064,Matrix.Rotation(-.216,3,'Y'))
block('ACES II | headbox',(4.102,0,1.316),(.33,.341,.326),seat,.067)
block('ACES II | headrest insert',(4.261,0,1.336),(.072,.264,.188),inner,.033)
block('HUD | instrument case',(5.445,0,.888),(.57,.672,.277),inner,.061,Matrix.Rotation(.1,3,'Y'))
block('HUD | coaming',(5.451,0,1.007),(.657,.706,.059),frame,.024)
block('HUD | combiner',(5.407,0,1.115),(.024,.302,.202),smoke,.008,Matrix.Rotation(-.261,3,'Y'))
for i in range(3):block('Display '+str(i),(5.147,(i-1)*.193,.916),(.014,.145,.123),seal,.005)

section('08  •  Dorsal service hatches')
for sg,p in SIDE:
    t=body(1,sg); b=body(-1,sg)
    # Nose facets and distributed sensors.
    for sf in [t,b]:
        sf.seam(p+' | Chine strip',[(x,.936*fw(x)) for x in seq(4.39,7.338,30)],.013,line,.007)
        sf.seam(p+' | Radome access',[(6.789,.566),(6.172,.608),(5.97,.714),(5.147,.764),(4.851,.855),(4.451,.857)],.013,line)
    t.patch(p+' | RWR bezel',[(5.467,.683),(5.888,.648),(5.747,.734),(5.352,.772)],metal2,.012,seal,.009,.05)
    b.patch(p+' | Air data recess',[(6.742,.409),(6.478,.445),(6.234,.592),(6.594,.563)],seal,.016,flap,.013,.061)
    b.disc(p+' | Probe glass',6.51,.502,.065,.039,inner,.025)
    b.disc(p+' | Probe face',6.51,.502,.042,.026,lens,.03)
    t.patch(p+' | Cockpit side hatch',[(3.902,.758),(3.037,.709),(2.773,.807),(2.908,.984),(3.473,.983),(3.82,.901)],access,.014,line)
    t.seam(p+' | Shoulder rail',[(2.432,1.031),(1.271,1.391),(.76,1.949),(.687,2.337)],.019,line)
    slats(t,p+' | ECS exhaust',1.356,1.61,.557,.391,6,-.65)
    t.patch(p+' | Pack cover',[(1.101,.918),(.453,1.114),(.356,1.498),(.158,1.534),(-.308,1.961),(-.193,2.297),(.428,2.297),(.67,1.896),(.897,1.278)],access,.015,line)
    t.patch(p+' | Inboard avionics',[(2.349,.647),(2.128,.811),(1.496,1.053),(1.212,.938),(1.534,.658),(1.371,.581),(1.539,.471),(2.094,.473)],flap,.015,line)
    t.seam(p+' | Systems tray',[(2.598,.326),(2.021,.338),(1.505,.343),(1.218,.534),(.838,.517),(.703,.741),(-1.682,.748),(-1.926,.582),(-2.515,.589)],.014,line)
    t.patch(p+' | Engine maintenance',[(.001,1.041),(-.421,.859),(-1.939,.866),(-2.539,1.196),(-2.313,1.567),(-2.448,1.668),(-2.109,1.957),(-.586,1.935),(-.713,1.797),(-.349,1.636)],access,.017,line)
    t.seam(p+' | Wing glove',[(.081,2.378),(-1.051,2.218),(-1.317,2.34),(-2.417,2.34),(-3.49,1.9),(-4.392,1.68),(-5.722,1.629),(-6.72,1.727)],.016,line)
    t.patch(p+' | Starter screen',chamfer(-2.93,1.295,.531,.283,.084),metal2,.016,seal,.013)
    slats(t,p+' | Turbine cooler',-2.943,1.29,.322,.17,4,.46,.023)
    for i,x in enumerate([-3.423,-4.832,-5.704,-6.297]):
        pts=[(x+.192,.188),(x-.107,.487),(x+.068,.636),(x-.113,.777),(x+.068,.916),(x-.109,1.074),(x+.04,1.227),(x-.22,1.575)]
        t.seam(p+' | Serrated upper break '+str(i),pts,.016 if i<2 else .022,line,.009,False,.069)
    t.seam(p+' | Cowl seam',[(-2.755,.846),(-3.65,.692),(-4.172,.641),(-5.832,.643),(-6.768,.526)],.016,line)
    t.patch(p+' | Turbine inspection',chamfer(-4.121,1.175,.946,.465,.121),access,.014,line,.012,.076)
    for x,y in [(.031,1.847),(-1.765,1.424),(-4.181,1.164),(-5.227,.995)]:
        t.disc(p+' | Flush fuel cap',x,y,.099,.094,seal)
        t.disc(p+' | Flush centre',x,y,.081,.076,access,.021)
T.patch('Dorsal refuelling recess',[(1.034,0),(.527,.444),(-.498,.444),(-.812,.282),(-.55,0),(-.812,-.282),(-.498,-.444),(.527,-.444)],flap,.025,gap,.011)
T.patch('Fuel receptacle door',[(.765,0),(.425,.304),(.065,.304),(-.246,0),(.065,-.304),(.425,-.304)],access,.025,seal,.022)
T.seam('Tank centreline',[(-.618,0),(-2.731,0)],.013,line,.014)
T.patch('APU lid',[(-2.361,.381),(-2.674,.54),(-3.011,.43),(-3.221,0),(-3.011,-.43),(-2.674,-.54),(-2.361,-.381),(-2.489,0)],flap,.024,line)
T.patch('Engine spine',chamfer(-4.692,0,2.222,.316,.101),access,.017,seal,.011,.064)
T.disc('Dorsal beacon collar',-1.374,0,.159,.115,seal)
oval('Dorsal beacon',T(-1.374,0,.023),(.119,.086,.056),lens)
say('cockpit and topsides',len(parts),peak_memory())


section('09  •  Ventral doors and blade seals')
# Photo study: F22_Raptor_underside_(4811699982), 030926-F-7709A-010,
# 20081972231. Door outlines follow the closed, clean-flight configuration.
# The cockpit-side splitter meets the underside forward of the two large bays.
def door(sf,name,poly,mat,pivot,w=.024):
    cx,cy=pivot
    sf.patch(name+' | reveal bed',poly,seal,0,h=.007,step=.062)
    sf.seam(name+' | seal',poly,w,gap,.0065,True,.056)
    def inset(amount):return [(mix(x,cx,amount),mix(y,cy,amount*1.67)) for x,y in poly]
    sf.patch(name+' | bevel',inset(.004),foil,.007,metal2,.012,.062)
    sf.patch(name+' | outer skin',inset(.009),mat,0,metal2,.0165,.055)

def latch(sf,name,x,y,w=.087,h=.039):
    sf.patch(name+' | latch',chamfer(x,y,w,h,min(w,h)*.21),metal2,.006,line,.022,.041)
    sf.disc(name+' | lock',x,y,.18*w,.241*h,seal,.028,10)

# The middle of the front ramp narrows over the forward fuselage. The door
# extension follows the underside of the intake right up to its inner lip.
for sg,p in SIDE:
    def ventral(x,y,h):
        if x<=J or y<=.67:return (x,sg*y,hull(x,y,-1)-h)
        u=(y-1.)/1.09
        for _ in range(5):
            xl=mix(3.712,2.845,u);t=(xl-x)/(xl-J)
            u=(y-mix(.758,1.,t))/mix(1.837-.758,1.09,t)
        u=max(0.,u)
        z=mix(mix(-.876,-.906,u),hull(J,1.+1.09*u,-1),t)-.029*sin(pi*t)*sin(pi*u)
        if y<fw(x):z=min(z,hull(x,y,-1))
        return (x,sg*y,z-h)
    b=Skin(ventral,sg>0)
    # Broad parallel doors, with a fine-toothed forward scarf and one aft V.
    main=[(2.759,.009),(2.891,.159),(2.761,.295),(2.893,.43),(2.756,.57),(2.9,.703),
          (2.761,.845),(2.898,.981),(2.759,1.122),(2.808,1.193),(2.72,1.29),
          (-1.904,1.29),(-2.002,1.228),(-1.935,1.126),(-2.352,.634),(-1.935,.116),(-1.988,.009)]
    door(b,p+' | Main bay door',main,access,(.42,.654),.032)
    b.patch(p+' | Inboard door leaf',[(2.706,.014),(2.837,.157),(2.719,.294),(2.765,.381),(-2.079,.381),(-1.871,.12),(-1.928,.014)],flap,.012,line,.022,.057)
    b.seam(p+' | Leaf joint',[(2.773,.402),(-2.131,.402)],.026,seal,.021)
    b.seam(p+' | Hinge channel',[(2.671,1.189),(-1.895,1.189)],.023,seal,.021)
    b.seam(p+' | Edge tape',[(2.623,1.134),(-1.895,1.134)],.012,foil,.021)
    b.seam(p+' | Forward scarf tape',[(2.599,.448),(2.523,.525),(2.605,.612),(2.523,.702),(2.604,.788),(2.524,.872),(2.605,.961),(2.522,1.052)],.011,metal2,.023)
    for i,x in enumerate([2.41,1.51,.4,-.729,-1.602]):
        b.patch(p+' | Recessed hinge',chamfer(x,1.236,.218,.062,.018),metal2,.008,line,.024)
        b.seam(p+' | Hinge pin',[(x-.072,1.234),(x+.072,1.234)],.014,foil,.032)
        if i in [0,2,4]:latch(b,p+' | Flush door catch',x,.321,.072,.035)
    # A separate longitudinal door on the outboard chine. Lower and upper
    # hinges follow the rolling sidewall rather than lying on the belly plane.
    sidepoly=[(2.144,1.563),(2.37,1.808),(2.236,1.911),(2.294,1.985),(2.139,2.106),(-1.22,2.106),
              (-1.347,2.031),(-1.24,1.94),(-1.355,1.849),(-1.238,1.754),(-1.36,1.654),(-1.219,1.539),(1.936,1.539)]
    door(b,p+' | Side bay',sidepoly,access,(.54,1.817),.024)
    b.seam(p+' | Side leaf joint',[(2.245,1.861),(-1.284,1.861)],.018,seal,.021,False,.058)
    b.seam(p+' | Side bay rail',[(2.053,1.614),(-1.232,1.614)],.015,metal2,.022)
    for x in [1.628,.39,-.944]:latch(b,p+' | Side door catch',x,1.656,.155,.035)
    # The main wheel well sits outboard and aft of the side bay, running
    # from the steep sidewall onto the flat lower wing glove.
    gear=[(-1.429,1.663),(-1.329,1.746),(-1.443,1.838),(-1.313,1.94),(-1.431,2.034),(-1.334,2.144),
          (-1.578,2.34),(-2.417,2.343),(-2.788,2.116),(-2.811,1.871),(-2.538,1.484),(-2.146,1.398),(-1.646,1.418)]
    door(b,p+' | Main landing gear',gear,flap,(-2.024,1.872),.022)
    b.seam(p+' | Wheel well return',[(-1.797,1.451),(-1.818,1.897),(-1.721,2.014),(-1.826,2.111),(-1.738,2.201),(-1.815,2.335)],.02,seal,.023,False,.042)
    b.seam(p+' | Wheel well hinge',[(-2.532,1.54),(-2.546,2.142),(-2.408,2.294)],.014,line,.024,False,.04)
    latch(b,p+' | Gear door lock',-2.178,1.584)
    b.seam(p+' | Side fairing break',[(2.519,1.369),(-1.925,1.369),(-2.377,1.285),(-2.795,1.52),(-3.347,1.864),(-4.175,1.963),(-5.188,2.089)],.018,line,.009,False,.055)
    b.seam(p+' | Shoulder break',[(2.085,2.207),(.75,2.223),(-.767,2.197),(-1.165,2.314)],.017,line,.009,False,.062)
    b.patch(p+' | Cooling intake',[(1.002,2.162),(.834,2.223),(.655,2.167),(.843,2.124)],vent,.01,metal2,.014,.033)
    slats(b,p+' | Intake bleed',2.574,1.578,.209,.182,4,-.484,.013)
    sf=Skin(lambda x,y,h:(x,sg*y,wing(x,y,-1,h)),sg>0)
    sf.patch(p+' | Wheel well outer door',[(-1.482,2.438),(-1.338,2.578),(-1.437,2.665),(-1.354,2.738),(-1.461,2.839),(-1.39,2.936),(-1.568,3.079),(-2.179,3.063),(-2.469,2.619),(-2.403,2.438)],access,.02,line,.012,.062)
    sf.seam(p+' | Gear knuckle seam',[(-1.822,2.449),(-1.69,2.563),(-1.781,2.653),(-1.705,2.751),(-1.801,2.841),(-1.727,2.945),(-1.826,3.061)],.018,seal,.019)
    sf.seam(p+' | Glove access',[(-1.028,2.513),(-.831,2.612),(-.913,2.718),(-.812,2.811),(-.969,2.935),(-1.374,2.94)],.014,line,.01)
    leg=[(5.692,.008),(5.51,.142),(5.622,.238),(5.391,.333),(3.686,.333),(3.532,.396),(3.024,.15),(3.149,.079),(3.067,.008)]
    door(b,p+' | Nose landing gear',leg,access,(4.39,.186),.021)
    b.seam(p+' | Steering joint',[(3.782,.019),(3.941,.182),(3.801,.321)],.017,seal,.022)
    for x in [5.242,4.428,3.722]:latch(b,p+' | Forward lock',x,.272,.093,.034)
    b.seam(p+' | Forward keel',[(5.31,.444),(4.913,.511),(3.715,.509),(3.314,.361),(2.998,.115)],.015,line,.009)
    b.seam(p+' | Nose bevel',[(6.732,.119),(6.482,.314),(6.342,.315),(6.207,.434),(5.931,.611)],.014,line,.009)
B.seam('Primary door centre gasket',[(-1.969,0),(2.758,0)],.033,inner,.023)
B.seam('Nose door gasket',[(3.077,0),(5.693,0)],.024,seal,.018)
B.disc('Forward beacon bezel',3.007,0,.097,.086,metal2,.023)
oval('Forward position light',B(3.007,0,.025),(.078,.061,.047),lens)

section('10  •  Ventral keel and engine access')
for sg,p in SIDE:
    b=body(-1,sg)
    # Three graduated diamond-shaped screens follow the sloping duct shoulders.
    for i,(x,y,a,c) in enumerate([(-2.621,.659,.202,.211),(-3.235,.602,.165,.156),(-3.786,.562,.117,.109)]):
        def rhomb(q):return [(x+a*q,y),(x-.03*q,y+c*q),(x-a*q,y),(x+.03*q,y-c*q)]
        b.patch(p+' | Diamond screen rim',rhomb(1.18),metal2,.012,line,.013,.041)
        b.patch(p+' | Diamond aperture',rhomb(.98),inner,.011,seal,.021,.042)
        for j in range(-3,4):
            t=j/4
            b.seam(p+' | Diamond grille',[(x+a*t-.03*u,y+c*u) for u in [-.918*(1-abs(t)),.918*(1-abs(t))]],.012,vent,.026,False,.031)
    b.seam(p+' | Keel edge',[(-2.512,.229),(-3.786,.218),(-4.19,.351),(-4.753,.193),(-5.381,.221),(-6.623,.163)],.018,line,.009,False,.045)
    b.seam(p+' | Service spine',[(-2.118,1.306),(-2.867,1.284),(-3.882,1.128),(-4.472,.844),(-5.216,.231)],.019,line,.01,False,.059)
    b.patch(p+' | Starter hatch',[(-3.003,1.011),(-3.34,1.018),(-3.549,.938),(-3.534,.824),(-3.366,.747),(-2.981,.773),(-2.879,.889)],access,.014,line,.012,.049)
    b.patch(p+' | Engine service cover',[(-4.502,.96),(-4.016,1.181),(-3.796,1.506),(-4.151,1.77),(-5.127,1.809),(-5.716,1.615),(-5.423,1.482),(-5.719,1.179),(-5.432,.928)],access,.015,metal2,.012,.058)
    b.seam(p+' | Longeron',[(-4.671,.488),(-5.237,.594),(-6.293,.58),(-6.596,.407)],.015,line,.014,False,.053)
    b.seam(p+' | Hot section joint',[(-6.471,.306),(-6.195,.598),(-6.48,.921),(-6.226,1.219),(-6.464,1.504),(-6.311,1.793)],.024,line,.012,False,.047)
    for x in [-4.33,-5.213]:latch(b,p+' | Cowl lock',x,1.475,.128,.047)
    for x,y in [(-3.225,1.569),(-4.106,1.038),(-5.992,1.148)]:
        b.disc(p+' | Bleed port collar',x,y,.053,.045,metal2,.018)
        b.disc(p+' | Bleed port',x,y,.031,.029,seal,.021)
B.patch('Ventral equipment base',[(-2.26,0),(-2.48,.159),(-2.943,.154),(-3.139,0),(-2.943,-.154),(-2.48,-.159)],flap,.016,line,.019,.056)
B.disc('Ventral sensor collar',-2.649,0,.165,.129,vent,.032)
oval('Ventral anti-collision blister',(-2.649,0,-1.111),(.124,.109,.139/cos(.012)),access)
oval('Ventral beacon lens',(-2.535,0,-1.164),(.031,.074,.058),lens)
B.seam('Dorsal edge of keel tunnel',[(-3.184,0),(-4.419,0),(-5.238,0)],.021,seal,.011,False,.046)
# Fairing for the central tail sting. Faceted cross section catches light on
# the rails, then tapers into a single point between both afterburner nozzles.
rows=[]
for x,w,z,h in [(-5.236,.021,-.49,.042),(-5.66,.123,-.446,.124),(-6.146,.155,-.422,.149),(-6.977,.171,-.383,.17),(-7.889,.174,-.367,.167),(-8.86,.153,-.346,.148),(-9.138,.062,-.306,.061)]:
    rows.append([(x,u*w,z+v*h) for u,v in [(-1,0),(-.61,-1),(.61,-1),(1,0),(.68,1),(-.68,1)]])
grid('Arrestor housing | ventral fairing',rows,[flap,metal2,access],False,False,True,True,lambda i,j:1 if i>=4 else (2 if j==1 else 0))
for row in rows[2:5]:wire('Arrestor cover | collar',row,.009,line,True)
say('ventral package',len(parts),peak_memory())

# 11. Floating, camera-independent studio. The gradient is visible to camera
# rays only. Three large softboxes provide the reflection lines and soft fill.
world=bpy.data.worlds.new('STUDIO | Polar slate')
s.world=world
nt=world.node_tree
nt.nodes.clear()
def wn(label,pos):
    node=nt.nodes.new('ShaderNode'+label);node.location=pos;return node
st=wn('TexCoord',(-1050,0))
dist=wn('VectorMath',(-824,0));dist.operation='DISTANCE';dist.inputs[1].default_value=(.443,.666,0)
nt.links.new(st.outputs['Window'],dist.inputs[0]);cr=wn('ValToRGB',(-592,0))
cr.color_ramp.elements[0].color=(.136,.173,.217,1)
cr.color_ramp.elements[1].position=.799
cr.color_ramp.elements[1].color=(.018,.025,.04,1)
cr.color_ramp.interpolation='EASE'
nt.links.new(dist.outputs['Value'],cr.inputs[0]);path=wn('LightPath',(-585,345))
mixbg=wn('MixRGB',(-246,25));mixbg.inputs[1].default_value=(.204,.238,.289,1)
nt.links.new(path.outputs['Is Camera Ray'],mixbg.inputs[0]);nt.links.new(cr.outputs[0],mixbg.inputs[2]);bg=wn('Background',(-12,32))
nt.links.new(mixbg.outputs[0],bg.inputs[0]);nt.links.new(bg.outputs[0],wn('OutputWorld',(254,0)).inputs[0])
world.cycles.sampling_method='NONE'

def lamp(name,pos,color,power,w,h,aim=(0,0,0)):
    l=bpy.data.lights.new(name,'AREA');l.shape='RECTANGLE';l.size=w;l.size_y=h;l.energy=power;l.color=color
    a=bpy.data.objects.new(name,l);studio.objects.link(a);a.location=pos
    a.rotation_euler=(V(aim)-V(pos)).to_track_quat('-Z','Y').to_euler()
lamp('01 | Key silk',(4.75,6.6,12.4),(1,.918,.832),2450,10.2,7.5)
lamp('02 | Ice strip',(-5.85,-7.8,6.64),(.676,.823,1),3130,10.5,4.5,(-2.72,0,.42))
lamp('03 | Belly bounce',(2.44,-7.71,-8.42),(1,.952,.892),2330,9.35,5.1,(.3,0,-.46))
bpy.context.view_layer.update()
# An exact vertex projection, not a sphere fit. Camera shifts preserve the
# viewing direction even when the nose is much closer to camera than the tail.
points=[v.co.copy() for o in parts if len(o.data.vertices)>0 for v in o.data.vertices]
lo=[min(v[j] for v in points) for j in range(3)]
hi=[max(v[j] for v in points) for j in range(3)]
dims=[round(b-a,5) for a,b in zip(lo,hi)]
say('XYZ bounds',lo,hi,dims, len(points),'vertices')
assert all(abs(x-y)<.00005 for x,y in zip(dims,(18.92,13.56,5.08)))
view_specs=[
 ('01_f22_front_34',(17.7,21.8,9.44),-2,.916),
 ('02_f22_rear_34',(-18.5,-12.4,5.64),2,.91),
 ('03_f22_side_ortho',(0,34,0),0,.917),
 ('04_f22_top_ortho',(0,0,35),0,.908),
 ('05_f22_bottom_ortho',(0,0,-35),0,.908),
 ('06_f22_belly_flyby_low',(8.786,11.941,-10.17),1,.927)]
views=[]
for i,(name,ori,roll,fill) in enumerate(view_specs):
    data=bpy.data.cameras.new(name);data.sensor_fit='HORIZONTAL';data.sensor_width=36
    cam=bpy.data.objects.new(name,data);studio.objects.link(cam)
    axis=V(ori).normalized();right=V((-1,0,0)) if i in [3,4] else V((0,0,1)).cross(axis).normalized()
    right=Quaternion(axis,radians(roll))@right;up=axis.cross(right).normalized()
    cam.matrix_world=Matrix((right,up,axis)).transposed().to_4x4();cam.location=ori
    ortho=i in [2,3,4];d=V(ori).length
    x0=y0=999.;x1=y1=-999.
    for pt in points:
        depth=1 if ortho else d-axis.dot(pt)
        u=right.dot(pt)/depth;v=up.dot(pt)/depth
        x0=min(x0,u);x1=max(x1,u);y0=min(y0,v);y1=max(y1,v)
    scale=max(x1-x0,(y1-y0)*16/9)/fill
    if ortho:data.type='ORTHO';data.ortho_scale=scale
    else:data.lens=36/scale
    data.shift_x=(x1+x0)*.5/scale;data.shift_y=(y1+y0)*.5/scale
    frame=[round((x1-x0)/scale*1024,2),round((y1-y0)/scale*1024,2)]
    views.append((cam,frame))
    mark=s.timeline_markers.new(name,frame=i+1);mark.camera=cam
    say(name,'extent px',frame,'lens',data.lens)
del points
s.frame_start=1;s.frame_end=6
s.frame_set(1);s.camera=views[0][0]
for area in bpy.context.screen.areas if bpy.context.screen else []:
    if area.type=='VIEW_3D':
        area.spaces.active.region_3d.view_distance=19
        area.spaces.active.overlay.show_overlays=False
        area.spaces.active.region_3d.view_perspective='CAMERA'
r.image_settings.file_format='PNG';r.image_settings.color_mode='RGB';r.image_settings.color_depth='8'
r.filepath=str(PLATES/view_specs[0][0])+'.png'
bpy.context.view_layer.objects.active=root
root.select_set(True)

inventory=[dict(name=o.name,group=o.users_collection[0].name,vertices=len(o.data.vertices),faces=len(o.data.polygons),
                materials=[m.name for m in o.data.materials]) for o in parts]
assert all(o.parent==root for o in parts)
stats=dict(objects=len(parts),vertices=sum(item['vertices'] for item in inventory),faces=sum(item['faces'] for item in inventory))
# Include evaluated geometry in addition to editable mesh counts.
dg=bpy.context.evaluated_depsgraph_get()
stats.update(evaluated_faces=sum(len(o.evaluated_get(dg).data.polygons) for o in parts),
             evaluated_vertices=sum(len(o.evaluated_get(dg).data.vertices) for o in parts))
say('model',stats,'peak',peak_memory())
if not cfg.only:
    status=bpy.ops.wm.save_as_mainfile(filepath=str(MODEL),compress=True,relative_remap=False,copy=True,check_existing=False)
    assert 'FINISHED' in status
    say('saved',MODEL.name,MODEL.stat().st_size)

report=dict(asset='F-22A | Raptor polar clay',blender=bpy.app.version_string,root=root.name,collection=asset.name,
    part_counts=stats,dimensions_m=dict(zip(('length','span','height'),dims)),
    bounds_xyz_m={'min':[round(v,6) for v in lo],'max':[round(v,6) for v in hi]},
    origin=[0,0,0],axes=root['axis_convention'],angle_degrees=dict(leading_edge=42,trailing_edge=-17,fin_cant=28),
    gpu_used=False,renderer=r.engine,device=cy.device,threads=r.threads,spp=cy.samples,resolution=[1024,576],
    denoiser=cy.denoiser,denoising_use_gpu=cy.denoising_use_gpu,compute_device_type=cycles_pref.compute_device_type,
    priority='BELOW_NORMAL_PRIORITY_CLASS',isolation=dict(environment=HIDE,scratch=str(SCRATCH),factory_startup=True,
    offline=True,autoexec=False),tmp_f22_cleaned=False,project=str(MODEL),script=str(Path(__file__).resolve()),
    format=['RGB PNG 8-bit','JPEG quality 95'],
    reference_sources=[
        {'title':'F-22 Raptor bottom.jpg','url':'https://commons.wikimedia.org/wiki/File:F-22_Raptor_bottom.jpg','use':'overall underside silhouette and panel layout'},
        {'title':'F-22 underside.jpeg','url':'https://commons.wikimedia.org/wiki/File:F-22_underside.jpeg','use':'open weapon bay geometry and hinge placement'},
        {'title':'F22 Raptor underside (4811699982).jpg','url':'https://commons.wikimedia.org/wiki/File:F22_Raptor_underside_(4811699982).jpg','use':'in-flight belly panel and intake lower lip reference'}],
    visual_review={'status':'reviewed','plates':['01_f22_front_34','02_f22_rear_34','03_f22_side_ortho','04_f22_top_ortho','05_f22_bottom_ortho','06_f22_belly_flyby_low'],'notes':'All six plates visually reviewed. Bottom and low belly views show the center bay split, side bays, landing gear doors, intake openings, ventral keel and rectangular nozzle faces. No clipping or blacked-out underside details observed.'},
    plates=[],parts=inventory)
for index in (cfg.only or [1,2,3,4,5,6]):
    cam,frame=views[index-1]
    s.frame_set(index);s.camera=cam
    assert cy.device=='CPU' and not cy.denoising_use_gpu and cy.denoiser=='OPENIMAGEDENOISE'
    assert r.threads==4 and k32.GetPriorityClass(process)==0x4000
    say('render',cam.name,'CPU',peak_memory())
    p=PLATES/(cam.name+'.png');j=PLATES/(cam.name+'.jpg')
    r.filepath=str(p)
    r.image_settings.file_format='PNG';r.image_settings.color_mode='RGB';r.image_settings.color_depth='8';r.image_settings.compression=22
    t=time.perf_counter()
    assert 'FINISHED' in bpy.ops.render.render(write_still=True)
    elapsed=round(time.perf_counter()-t,3)
    r.image_settings.file_format='JPEG';r.image_settings.quality=95
    bpy.data.images['Render Result'].save_render(str(j),scene=s)
    report['plates'].append(dict(camera=cam.name,png=str(p),jpg=str(j),device=cy.device,cpu_render_seconds=elapsed,
                    projection=cam.data.type,projected_extent_px=frame,lens_mm=None if cam.data.type=='ORTHO' else cam.data.lens,
                    camera_xyz=list(cam.location),peak_working_set_mib=peak_memory()))
    say('complete',cam.name,elapsed,'s | peak',peak_memory(),'MiB')
report['total_cpu_render_seconds']=round(sum(v['cpu_render_seconds'] for v in report['plates']),3)
report['total_wall_seconds']=round(time.perf_counter()-start,3)
report['peak_working_set_mib']=peak_memory()
report['windows_resident_set_limit_mib']=WS_MAX_MIB
if not cfg.only:AUDIT.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
say('complete all',report['total_cpu_render_seconds'],'seconds | peak',peak_memory(),'MiB')

