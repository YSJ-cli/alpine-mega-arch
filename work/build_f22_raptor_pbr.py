# -*- coding: utf-8 -*-
"""F-22A  |  MX-22   •   polar interceptor, scheme C

From the project directory, use Blender 5.3's bundled python.exe with
-B -I -S work/build_f22_raptor_pbr.py. No pip, fonts or downloaded files.
The launcher stages a read-only clay load, then starts another headless
Blender to open the new project, check it and render the actual plates.
--study leaves scratch and defers cleanup. --only 2 5 renders selected
plates of a study. --finish verifies files and removes the owned scratch.
"""
from pathlib import Path
import os, sys, math, argparse, time, ctypes, hashlib, subprocess, struct, zlib, json, shutil, random
from math import sin, cos, pi, exp, radians, sqrt, ceil, tan

SCRIPT=Path(__file__).resolve()
BASE=SCRIPT.parents[1]
TMP=BASE/'.tmp_f22'
OUT=BASE/'outputs'/'Alpine_Transit_30s'
CLAY=OUT/'MX_f22_raptor_clay.blend'
REFERENCE=OUT/'concept_f22'/'f22_concept_C_dark_interceptor.jpg'
BLEND=OUT/'MX_f22_raptor_pbr.blend'
STUDY=OUT/'f22_pbr_study'
REPORT=STUDY/'f22_pbr_report.json'
DECAL=TMP/'MX-22_suppressed_2048.png'
COL='F22 / Raptor PBR'
LGT='Studio / Lookdev Lights'
FX='F22_Afterburner_FX'
VTX='F22_Vortex_FX'
NAV='F22_Nav_Emissive'
NAMES=['01_f22_pbr_front_34','02_f22_pbr_rear_34_afterburner','03_f22_pbr_side_profile',
       '04_f22_pbr_bottom_ortho','05_f22_pbr_s03_belly_sky_flyby']
MASK=dict(CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='-1',ROCR_VISIBLE_DEVICES='-1',
          ONEAPI_DEVICE_SELECTOR='*:cpu',OIDN_DEFAULT_DEVICE='CPU',CUDA_CACHE_DISABLE='1',
          OMP_NUM_THREADS='4',TBB_NUM_THREADS='4',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
          PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')
OWNER='MX-22 | CPU lookdev | '+str(SCRIPT)
K=ctypes.windll.kernel32
SELF=ctypes.c_void_p(-1)

def say(*args):print('MX22',*args,flush=True)
def dump(p,v):p.write_text(json.dumps(v,indent=2,ensure_ascii=False),encoding='utf8')
def read(p):return json.loads(p.read_text(encoding='utf8'))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def snapshot(p):return dict(file=str(p),bytes=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns,sha256=sha(p))

def arguments(args):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blender',default=r'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe')
    parser.add_argument('--study',action='store_true')
    parser.add_argument('--only',nargs='+',type=int,choices=range(1,6))
    parser.add_argument('--finish',action='store_true')
    parser.add_argument('--check-only',action='store_true',help='Rebuild and verify in another process, skipping renders')
    parser.add_argument('--details',action='store_true',help='Also render two cockpit angles and an exhaust inspection in scratch')
    parser.add_argument('--stage',choices=['build','reopen'])
    return parser.parse_args(args)

def guarded_scratch():
    assert BASE==Path('D:/alpine-mega-arch') and TMP==Path('D:/alpine-mega-arch/.tmp_f22')
    assert not TMP.is_junction() and not TMP.is_symlink() and TMP.resolve()==TMP
    marker=TMP/'lookdev.owner'
    if TMP.exists():
        if any(TMP.iterdir()) and (not marker.is_file() or marker.read_text(encoding='utf8')!=OWNER):
            raise RuntimeError('Scratch directory already in use')
    else:TMP.mkdir()
    marker.write_text(OWNER,encoding='utf8')

def make_stencil():
    # Original chamfered lettering. Rasterize the outlines as scanline spans.
    # Physical size 2.06 m x 515 mm along the fin. No text datablock or font.
    w,h=2048,512
    M=[(0,0),(86,0),(184,184),(282,0),(368,0),(368,394),(283,394),(283,157),(202,313),(166,313),(85,157),(85,394),(0,394)]
    X=[(0,0),(102,0),(188,126),(272,0),(376,0),(242,192),(382,394),(278,394),(187,256),(96,394),(-6,394),(132,192)]
    dash=[(0,164),(212,164),(212,235),(0,235)]
    two=[(0,57),(58,0),(290,0),(347,57),(347,161),(292,218),(86,258),(86,314),(347,314),(347,394),(0,394),(0,237),(53,184),(261,142),(261,81),(86,81),(86,125),(0,125)]
    shapes=[[(x+dx,y+59) for x,y in poly] for dx,poly in [(66,M),(481,X),(887,dash),(1145,two),(1548,two)]]
    rng=random.Random(22)
    data=bytearray()
    for y in range(h):
        line=bytearray(4*w)
        for poly in shapes:
            xs=sorted(round(x0+(x1-x0)*(y+.5-y0)/(y1-y0)) for (x0,y0),(x1,y1) in zip(poly,poly[1:]+poly[:1]) if min(y0,y1)<=y+.5<max(y0,y1))
            for a,b in zip(xs[::2],xs[1::2]):
                for i in range(a,b):
                    wear=rng.random()
                    alpha=0 if wear<.008 else (110 if wear<.027 else 232)
                    line[i*4:i*4+4]=bytes((119,131,143,alpha))
        data.append(0);data.extend(line)
    def chunk(tag,raw):return struct.pack('>I',len(raw))+tag+raw+struct.pack('>I',zlib.crc32(tag+raw))
    DECAL.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0))+
                      chunk(b'IDAT',zlib.compress(data,8))+chunk(b'IEND',b''))

def check_plate(plate):
    p,j=map(lambda key:Path(plate[key]),('png','jpg'))
    with p.open('rb') as f:
        header=f.read(26);f.seek(-12,2);end=f.read()
    assert header[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>IIBB',header[16:26])==(1024,576,8,2) and end[4:8]==b'IEND'
    b=j.read_bytes();assert b[:2]==b'\xff\xd8' and b[-2:]==b'\xff\xd9'
    i=2
    while b[i:i+2] not in (b'\xff\xc0',b'\xff\xc1',b'\xff\xc2'):
        assert b[i]==255;i+=2+int.from_bytes(b[i+2:i+4],'big')
    assert struct.unpack('>BHH',b[i+4:i+9])==(8,576,1024)
    assert [sha(p),sha(j)]==plate['sha256_png_jpg']

def finish(clean):
    report=read(REPORT)
    assert [s['camera'] for s in report['plates']]==NAMES
    assert report['verification']['saved_file_sha256']==sha(BLEND)
    assert report['clay_before']==snapshot(CLAY)==report['clay_after']
    for item in report['plates']:check_plate(item)
    if clean and TMP.exists():
        guarded_scratch();shutil.rmtree(TMP)
        assert not TMP.exists()
    report.update(tmp_f22_cleaned=not TMP.exists(),file_check='5 x 1024x576 RGB PNG8 + 5 x 1024x576 JPEG95, headers, end markers and hashes verified')
    report['isolation']['scratch_exists_after_cleanup']=TMP.exists()
    dump(REPORT,report)
    say(report['file_check'],'| scratch absent',not TMP.exists())

def launch():
    assert K.SetPriorityClass(SELF,0x4000) and K.GetPriorityClass(SELF)==0x4000
    cfg=arguments(sys.argv[1:])
    if cfg.finish:return finish(True)
    if (cfg.only or cfg.check_only) and not cfg.study:raise ValueError('Use --study for a partial run')
    guarded_scratch();STUDY.mkdir(exist_ok=True)
    assert not STUDY.is_junction() and STUDY.resolve()==STUDY and BLEND.resolve()==BLEND and BLEND!=CLAY
    assert not BLEND.exists() or not BLEND.samefile(CLAY)
    env=dict(os.environ,**MASK)
    for key,sub in dict(TEMP='',TMP='',TMPDIR='',HOME='',USERPROFILE='',APPDATA='roaming',LOCALAPPDATA='local',
          BLENDER_USER_RESOURCES='blender',BLENDER_USER_CONFIG='config',BLENDER_USER_DATAFILES='datafiles',
          BLENDER_USER_SCRIPTS='scripts',BLENDER_USER_EXTENSIONS='extensions',XDG_CACHE_HOME='cache',
          XDG_CONFIG_HOME='config',PYTHONPYCACHEPREFIX='pyc',CUDA_CACHE_PATH='cudaoff',OIIO_TMPDIR='').items():
        p=TMP/sub;p.mkdir(exist_ok=True);env[key]=str(p)
    info=snapshot(CLAY)
    original=TMP/'input.json'
    if original.exists():assert info==read(original)
    else:dump(original,info)
    make_stencil()
    for stage in ('build','reopen'):
        cmd=[cfg.blender,'--background','--factory-startup','--offline-mode','--disable-autoexec','--threads','4',
            '--python-exit-code','7','--python',str(SCRIPT),'--','--stage',stage,*sys.argv[1:]]
        log=TMP/(stage+'.log')
        with log.open('wb') as out:
            status=subprocess.call(cmd,env=env,cwd=TMP,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,
                       creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        lines=log.read_text(encoding='utf8',errors='replace').splitlines()
        for ln in (lines[-35:] if status else [v for v in lines if v.startswith('MX22')]):print(ln,flush=True)
        assert info==snapshot(CLAY)
        if status:raise SystemExit(status)
    if not cfg.only and not cfg.check_only:finish(not cfg.study)

if 'bpy' not in sys.modules:
    launch();sys.exit(0)

import bpy
from mathutils import Vector as V, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
cfg=arguments(sys.argv[sys.argv.index('--')+1:])
assert all(os.environ.get(key)==val for key,val in MASK.items())
assert all(Path(os.environ[k])==TMP for k in ('TEMP','TMP','TMPDIR'))
assert K.GetPriorityClass(SELF)==0x4000 and Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
assert K.SetProcessWorkingSetSizeEx(SELF,ctypes.c_size_t(32<<20),ctypes.c_size_t(565<<20),4)
started=time.perf_counter()
def peak():
    counts=(ctypes.c_size_t*10)()
    ctypes.windll.psapi.GetProcessMemoryInfo(SELF,ctypes.byref(counts),ctypes.sizeof(counts))
    return round(counts[1]/1048576,2)

pref=bpy.context.preferences
pref.filepaths.use_auto_save_temporary_files=False
pref.filepaths.temporary_directory=str(TMP)
pref.filepaths.save_version=0
pref.edit.use_global_undo=False
pref.system.use_gpu_subdivision=False
pref.system.memory_cache_limit=32
assert pref.addons['cycles'].preferences.compute_device_type=='NONE'
D=bpy.data
source=CLAY if cfg.stage=='build' else BLEND
assert 'FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
assert Path(D.filepath)==source
s=bpy.context.scene
r=s.render
cy=s.cycles
root=D.objects['F22_Raptor_Root']
say(cfg.stage,source.name,bpy.app.version_string,'below normal | CPU x 4 | temp',bpy.app.tempdir)


def collection(name,parent=None):
    c=D.collections.new(name);(parent or s.collection).children.link(c);return c

def to_linear(x):return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def col(h):
    if isinstance(h,str):return (*[to_linear(c/255.) for c in bytes.fromhex(h.lstrip('#'))],1.)
    if isinstance(h,tuple) and len(h)==3:return (*h,1.)
    return h

class Graph:
    """Small socket helpers. All connections are ordinary editable Cycles nodes."""
    def __init__(self,tree):
        self.t=tree;tree.nodes.clear();self.cols={};self.depth={}
    def put(self,socket,v):
        if isinstance(v,bpy.types.NodeSocket):self.t.links.new(v,socket)
        elif v is not None:socket.default_value=col(v) if socket.type=='RGBA' else v
    def node(self,kind,inputs=None,name='',**props):
        a=self.t.nodes.new('ShaderNode'+kind)
        if name:a.label=name
        for key,v in props.items():setattr(a,key,v)
        depth=0
        for k,v in (inputs or {}).items():
            self.put(a.inputs[k],v)
            if isinstance(v,bpy.types.NodeSocket):depth=max(depth,self.depth.get(v.node,0)+1)
        a.location=(depth*265,self.cols.get(depth,0));self.depth[a]=depth
        self.cols[depth]=a.location.y-(760 if kind=='BsdfPrincipled' else 465 if kind in ('TexNoise','TexImage') else 310)
        return a
    def math(self,op,a,b=None,c=None,clamp=False):return self.node('Math',{0:a,1:b,2:c},operation=op,use_clamp=clamp).outputs[0]
    def mul(self,a,b):return self.math('MULTIPLY',a,b)
    def plus(self,a,b):return self.math('ADD',a,b)
    def sub(self,a,b):return self.math('SUBTRACT',a,b)
    def mad(self,a,b,c,clamp=False):return self.math('MULTIPLY_ADD',a,b,c,clamp)
    def smooth(self,a,x,y,b=0,c=1,name=''):
        return self.node('MapRange',{0:a,1:x,2:y,3:b,4:c},name,interpolation_type='SMOOTHSTEP',clamp=True).outputs[0]
    def vec(self,op,a,b=None):return self.node('VectorMath',{0:a,1:b},operation=op).outputs[0]
    def xyz(self,v):return self.node('SeparateXYZ',{0:v}).outputs
    def ramp(self,v,points,name='',mode='EASE'):
        ramp=self.node('ValToRGB',{0:v},name);a=ramp.color_ramp;a.interpolation=mode
        for i,(x,c) in enumerate(points):
            e=a.elements[i] if i<2 else a.elements.new(x);e.position=x;e.color=col(c)
        return ramp.outputs[0]
    def noise(self,v,scale,detail=3,rough=.58,dist=0,name=''):
        return self.node('TexNoise',{'Vector':v,'Scale':scale,'Detail':detail,'Roughness':rough,'Distortion':dist},name).outputs['Fac']
    def mix(self,f,a,b,mode='MIX',name=''):return self.node('MixRGB',{0:f,1:a,2:b},name,blend_type=mode).outputs[0]
    def blend(self,f,a,b):return self.node('MixShader',{0:f,1:a,2:b}).outputs[0]
    def emission(self,c,strength):return self.node('Emission',{0:c,1:strength}).outputs[0]
    def trans(self,c=(1,1,1)):return self.node('BsdfTransparent',{0:c}).outputs[0]
    def attr(self,key):return self.node('Attribute',name=key,attribute_name=key).outputs['Fac']
    def bs(self,color,metal,rough,**more):
        return self.node('BsdfPrincipled',{'Base Color':color,'Metallic':metal,'Roughness':rough,**more}).outputs[0]
    def bump(self,h,strength=.11,dist=.001):return self.node('Bump',{'Strength':strength,'Distance':dist,'Height':h}).outputs[0]
    def material(self,out):
        self.node('OutputMaterial',{'Surface':out})
        return self.mat

def material(name,base,metal=.0,rough=.42):
    m=D.materials.new('MX22 | '+name);m.diffuse_color=col(base);m.metallic=metal;m.roughness=rough
    g=Graph(m.node_tree);g.mat=m;return g

def simple(name,base,metal=.0,rough=.42):
    g=material(name,base,metal,rough);return g.material(g.bs(base,metal,rough))

def coat_fields():
    # Shared, aircraft-local fields prevent pattern drift during a flight pass.
    t=D.node_groups.new('MX22 | Atomised RAM, melt lines and windward rime','ShaderNodeTree')
    for key in ('Two tone','Weather','Polish','Rime','Tape','Grain','Drift','Scour'):
        t.interface.new_socket(name=key,in_out='OUTPUT',socket_type='NodeSocketFloat')
    g=Graph(t);p=g.node('TexCoord').outputs['Object']
    mirrored=g.vec('ABSOLUTE',g.vec('MULTIPLY',p,(0,1,0)))
    film=g.vec('ADD',mirrored,g.vec('MULTIPLY',p,(.71,0,1.22)))
    patches=g.noise(film,.427,2.15,.49,.19,'Broad, broken low-observable pattern')
    mottling=g.noise(p,3.6,4.4,.66,.18,'Deicing residue')
    dry=g.noise(g.vec('MULTIPLY',p,(.15,1,1.4)),19,3.1,.59,.08,'Slipstream rain scour')
    grain=g.noise(p,86,2,.62,0,'Sub-centimetre grain')
    camo=g.smooth(g.plus(patches,g.mad(mottling,.104,-.052)),.473,.516,name='Soft sprayed boundary')
    weather=g.mad(dry,.39,g.mul(mottling,.61))
    rough=g.mad(grain,.17,g.mad(weather,.43,-.30))
    edge=g.attr('MX | Edge distance');width=g.attr('MX | Band width')
    tape=g.smooth(g.sub(edge,width),-.007,-.00005,1,0,'Cut RAM foil')
    ice=g.attr('MX | Windward')
    speckle=g.mad(grain,.55,g.mad(mottling,.28,g.mul(dry,.17)))
    rime=g.mul(ice,g.smooth(speckle,.499,.672,0,.78,'Patchy ice crystals'))
    # Local up stays fixed to the airframe when the shot rig banks. Fine
    # windswept deposits sit on upper surfaces and in lee-side creases.
    normal=g.node('VectorTransform',{0:g.node('NewGeometry').outputs['Normal']},
                  vector_type='NORMAL',convert_from='WORLD',convert_to='OBJECT').outputs[0]
    nz=g.xyz(normal)[2];x,y,z=g.xyz(p);ay=g.math('ABSOLUTE',y)
    upper=g.smooth(nz,.46,.91,0,1,'Snow catchment')
    cool=g.math('MAXIMUM',g.smooth(x,-7.34,-6.44),g.smooth(ay,2.09,2.65))
    catch=g.mul(g.mul(upper,cool),g.smooth(x,7.53,5.62))
    swept=g.noise(g.vec('MULTIPLY',p,(.36,1.42,1)),2.45,4.9,.64,.36,'Broken snow tongues')
    flakes=g.noise(g.vec('MULTIPLY',p,(.63,1.36,1)),15.4,2.9,.65,.11,'Snow crust')
    drift=g.mad(swept,.5,g.mad(flakes,.226,g.mad(dry,.157,g.mul(grain,.117))))
    pocket=g.smooth(g.math('ABSOLUTE',g.sub(ay,2.41)),.408,.033)
    ridge=g.smooth(g.math('ABSOLUTE',g.sub(ay,.165)),.156,.021)
    lee=g.plus(g.mul(ice,.105),g.plus(g.mul(pocket,.058),g.mul(ridge,.046)))
    deposit=g.mul(catch,g.smooth(g.plus(drift,lee),.558,.67,0,.918,'Snow with granular margins'))
    scratch=g.noise(g.vec('MULTIPLY',p,(.074,1.29,1.35)),39,2.8,.58,.045,'Eroded paint streaks')
    chipped=g.smooth(g.mad(flakes,.38,g.mad(grain,.26,g.mul(mottling,.36))),.561,.661)
    pitting=g.mul(g.math('MAXIMUM',tape,ice),chipped)
    scour=g.mad(pitting,.77,g.mul(g.smooth(scratch,.663,.745),g.mad(ice,.29,.118)),True)
    out=t.nodes.new('NodeGroupOutput');out.location=(max(n.location.x for n in t.nodes)+300,0)
    for sock,v in zip(out.inputs,[camo,weather,rough,rime,tape,grain,deposit,scour]):g.put(sock,v)
    return t

def ram(name,dark,slate,metal=.445,rough=.383,edge='707D8C',taped=True):
    metal=max(.335,metal-.068);rough+=.258
    g=material(name,dark,metal,rough)
    fields=g.node('Group',node_tree=fields_tree);fields.width=225
    camo,weather,polish,rime,tape,grain,drift,wear=fields.outputs[:8]
    base=g.mix(camo,dark,slate,name='Charcoal / blue slate')
    if taped:base=g.mix(tape,base,edge,name='Cool grey edge tape')
    patina=g.mix(1,base,g.mad(weather,1.025,.486),'MULTIPLY','Wind wash')
    scuffed=g.mix(wear,patina,'90999E',name='Exposed primer')
    dust=g.mix(rime,scuffed,'C8D7DF',name='Rime dust')
    surface=g.mix(drift,dust,'D6E2EA',name='Wind deposited snow')
    frozen=g.math('MAXIMUM',rime,drift)
    rgh=g.plus(rough,g.plus(polish,g.mul(frozen,.205)))
    metalness=g.mul(metal,g.sub(1,frozen))
    normal=g.bump(g.plus(g.mul(grain,.28),g.plus(g.mul(rime,.48),drift)),.28,.0051)
    return g.material(g.bs(surface,metalness,rgh,Normal=normal,**{'Specular IOR Level':.186,'Coat Weight':.0}))

def titanium(name,colors,lightness=.0):
    g=material(name,colors[1],.81,.34)
    p=g.node('TexCoord').outputs['Object'];x=g.xyz(p)[0]
    axial=g.smooth(x,-7.23,-9.30,.05,.90,'Tempering towards hot lip')
    scale=g.vec('MULTIPLY',p,(.162,1.43,1.43))
    scratch=g.noise(scale,33,3,.6,.05,'Drawn metal')
    wash=g.noise(p,3.8,3.35,.583,.18)
    band=g.plus(g.mad(wash,.29,-.145),g.mad(scratch,.21,g.plus(axial,-.105)))
    c=g.ramp(band,list(zip([0,.28,.48,.69,.83,1],colors)),'Oxidised titanium / violet heat bloom')
    return g.material(g.bs(c,.775,g.mad(scratch,.31,.16+lightness),Normal=g.bump(scratch,.16,.0017),**{'Anisotropic':.315}))

def canopy():
    g=material('Canopy | gold interference and smoke quartz','6E5831',.63,.158)
    f=g.node('LayerWeight',{'Blend':.5}).outputs['Facing']
    coat=g.ramp(f,[(0,'2E210E'),(.36,'694F29'),(.68,'A98245'),(.89,'C8AC76'),(1,'677C89')],'Sputtered gold film')
    gold=g.bs(coat,.621,.217,**{'Coat Weight':.54,'Coat Roughness':.141,'Coat IOR':1.48,
                 'Thin Film Thickness':291,'Thin Film IOR':1.175})
    smoke=g.trans((.731,.672,.502))
    return g.material(g.blend(g.smooth(f,.075,.966,.416,.92),smoke,gold))

def emissive(name,base,color,power,glassy=False):
    g=material(name,base,.35,.19)
    lens=g.bs(base,.37,.19,**{'Emission Color':color,'Emission Strength':power,'Coat Weight':.41})
    if glassy:lens=g.blend(.41,g.trans((.65,.88,.91)),lens)
    return g.material(lens)

def coatings():
    global fields_tree
    fields_tree=coat_fields()
    m={}
    m['Warm Matte Studio']=ram('01 | ferrite charcoal • upper','#28303B','#404B59')
    m['lower']=ram('02 | shadow slate • ventral','#2D3642','#3F4B59',.402,.403,'748191')
    m['Flight controls']=ram('03 | movable panels','333E4D','404B59',.475,.369,'697787')
    m['Ceramic access panels']=ram('04 | dielectric hatches','303B49','3D4957',.385,.407,'73808F')
    m['deep']=ram('05 | fin and stab fields','242D38','323C49',.441,.388,'63707F')
    m['Quartz radome']=ram('06 | dielectric nose cone','3A4553','404B59',.335,.406,'717E8E')
    m['Porcelain edges']=ram('07 | cool edge tape','647080','798694',.38,.402,'768391')
    m['silver']=ram('08 | serrated joint tape','647080','738090',.39,.411,taped=False)
    m['joint']=ram('09 | upper seam veil','505C6D','5F6D7B',.395,.392,taped=False)
    m['Elastic seals']=simple('Fluorosilicone seals','1C232D',.18,.52)
    m['Inset graphite']=simple('Shadow gasket','0C1015',.12,.536)
    m['Panel oxide']=simple('Graphite panel breaks','141D26',.28,.47)
    m['Vent titanium']=simple('Cooled slot walls','2D3239',.63,.412)
    m['Nozzle vanes']=titanium('F119 | refractory vector leaves',['46494F','756D61','665B52','46475B','786F65','322D2C'])
    m['shield']=titanium('F119 | ceramic thermal barrier',['747574','908878','71665F','61616D','908473','665C55'],-.018)
    m['hot']=titanium('F119 | carburised ribs',['282831','47474F','413A3B','30303A','3F3E45','252934'],.053)
    m['Nozzle shields']=simple('Unpainted fittings','67717B',.614,.366)
    m['Ceramic throat']=simple('Duct liners','13191F',.284,.526)
    m['Light traps']=simple('Absorber','06090E',.06,.753)
    m['Canopy joint']=simple('Canopy bedding','242932',.52,.34)
    m['Smoke quartz']=canopy()
    m['Opal nav lights']=simple('Probe optics','36474D',.52,.185)
    m['ACES graphite']=simple('Seat | black Nomex','151A1F',.06,.691)
    m['HUD']=emissive('HUD | faint combiner','0E5457',(.10,.86,.72),1.28,True)
    m['L']=emissive('Port +Y | red position light','690D08',(1,.008,.002),3.26)
    m['R']=emissive('Starboard -Y | green position light','005738',(.002,1,.254),3.17)
    m['red']=emissive('Anti-collision lenses','641215',(1,.025,.012),2.51)
    m['white']=emissive('Landing ID | opal','CBD7D6',(.77,.895,1),1.99)
    m['phosphor']=emissive('Formation strips | dim electroluminescence','898C7B',(.76,.806,.67),.24)
    return m


def steps(a,b,count):return [a+(b-a)*i/count for i in range(count+1)]
def sat(t):return min(1.,max(0.,t))
def s_curve(t):a=sat(t);return a*a*(3.-2.*a)
def lerp(a,b,v):return a+(b-a)*v

def mesh(group,name,verts,faces,materials,parent=None,smooth=True,ids=None,uv=None):
    me=D.meshes.new(name);me.from_pydata(verts,[],faces)
    for mat in (materials if isinstance(materials,list) else [materials]):me.materials.append(mat)
    if ids is not None:me.polygons.foreach_set('material_index',ids)
    if smooth:me.polygons.foreach_set('use_smooth',[True]*len(faces))
    me.update()
    if uv:
        layer=me.uv_layers.new(name='MX | Parameterisation')
        layer.data.foreach_set('uv',[c for loop in me.loops for c in uv[loop.vertex_index]])
    obj=D.objects.new(name,me);group.objects.link(obj);obj.parent=parent or root
    return obj

def grid(group,name,rows,mat,reverse=False,wrap=False,smooth=True,idx=None,parent=None,uv=None):
    n=len(rows[0]);faces=[];ids=[]
    for i in range(len(rows)-1):
        for j in range(n if wrap else n-1):
            a=i*n+j;b=i*n+(j+1)%n
            f=(a,a+n,b+n,b);faces.append(f[::-1] if reverse else f)
            if idx:ids.append(idx(i,j))
    return mesh(group,name,[v for row in rows for v in row],faces,mat,parent,smooth,ids if idx else None,uv)

def tubing(group,name,path,radius,mat,n=7):
    rows=[];path=[V(v) for v in path];up=V((0,0,1))
    for i,pt in enumerate(path):
        axis=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        if abs(axis.dot(up))>.94:up=V((0,1,0))
        side=axis.cross(up).normalized();up=side.cross(axis).normalized()
        rows.append([pt+radius*(cos(a)*up+sin(a)*side) for a in steps(0,pi*2,n)[:-1]])
    return grid(group,name,rows,mat,True,True)

def block(group,name,center,size,mat,radius=0,rotation=0):
    rot=Matrix.Rotation(rotation,3,'Y')
    corners=[V(center)+rot@V((size[0]*x*.5,size[1]*y*.5,size[2]*z*.5)) for z in (-1,1) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
    ob=mesh(group,name,corners,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],mat,smooth=False)
    if radius:
        bevel=ob.modifiers.new('Corner roll','BEVEL');bevel.segments=3;bevel.width=radius;bevel.harden_normals=True
    return ob

def oval(group,name,center,size,mat,rot=0):
    rotation=Matrix.Rotation(rot,3,'Y')
    rows=[[V(center)+rotation@V((size[0]*cos(u)*cos(v),size[1]*cos(u)*sin(v),size[2]*sin(u)))
           for v in steps(0,2*pi,24)[:-1]] for u in steps(-pi*.5+.001,pi*.5-.001,14)]
    return grid(group,name,rows,mat,True,True)

def hermite(stations,u):
    if u<=stations[0][0]:return stations[0][1]
    if u>=stations[-1][0]:return stations[-1][1]
    for i,((x,y),(a,b)) in enumerate(zip(stations,stations[1:])):
        if x<=u<=a:
            def slope(k):
                if k<0 or k>=len(stations)-1:return (b-y)/(a-x)
                return (stations[k+1][1]-stations[k][1])/(stations[k+1][0]-stations[k][0])
            def tang(k):
                f,g=slope(k-1),slope(k);return 2*f*g/(f+g) if f*g>0 else 0
            t=(u-x)/(a-x)
            return lerp(y,b,s_curve(t))+(a-x)*t*(1-t)*(tang(i)*(1-t)-tang(i+1)*t)

def cockpit():
    group=next(c for c in asset.children if c.name.startswith('07 '))
    for ob in list(group.objects):D.objects.remove(ob,do_unlink=True)
    group.name='07  •  Recessed cockpit and gold bubble'
    shell=D.objects['Radome to cockpit | L']
    old=shell.data;profiles={}
    for v in old.vertices:profiles.setdefault(v.co.x,[]).append(v.co.copy())
    xs=sorted(profiles);first=xs[0];last=min(xs,key=lambda x:abs(x-7.082))
    width=[(first,.711),(2.55,.666),(2.98,.611),(3.46,.563),(4.1,.578),(4.85,.571),(5.39,.532),(5.99,.45),(6.58,.309),(6.87,.189),(last,0)]
    top=[(first,profiles[first][len(profiles[first])//2].z),(2.22,1.006),(2.51,1.033),(2.96,1.134),(3.52,1.342),(4.18,1.518),(4.72,1.562),
         (5.151,1.522),(5.746,1.351),(6.274,1.084),(6.842,.742),(last,profiles[last][len(profiles[last])//2].z)]
    def sample(x,y):
        pts=profiles[x]
        for a,b in zip(pts,pts[1:]):
            if a.y<=y<=b.y:return lerp(a.z,b.z,(y-a.y)/(b.y-a.y))
        return pts[0].z
    def surf(x,y):return V((x,y,sample(x,y)))
    # Keep the chine, dielectric scarf and lower shell. Retopologise only the
    # dorsal half at the existing stations. Each cheek stops at the cutout.
    # There is no continuous roof across the seat or the instrument bay.
    rings=[];rail={-1:[],1:[]};glass=[];deck=[];tub=[];cx=[]
    for x in xs:
        row=profiles[x];w=hermite(width,x);edge=row[-1].y
        neg=[surf(x,-w+(edge-w)*q.y/edge) for q in row if q.y<=0]
        pos=[surf(x, w+(edge-w)*q.y/edge) for q in row if q.y>=0]
        assert len(neg)==len(pos) and neg and abs(neg[-1].y+w)<.0001
        rings.append(neg+pos)
        if x<first or x>last:continue
        cx.append(x);z=sample(x,w);lift=min(1,w/.20)*s_curve((x-2.53)/.88);lip=z+.042*lift
        crown=max(lip,hermite(top,x));corner=w*(1-.016*lift)
        # A continuous loft runs from the fuselage joint across the turtledeck
        # and into the glazing. Tangent and cross section are shared at the
        # colour break. The rear shoulders feather back into the old chines.
        blend=s_curve((x-first)/(3.54-first))
        ring=[]
        for t in steps(-pi*.5,pi*.5,52):
            y=corner*sin(t)
            shell_z=sample(x,y)+(crown-sample(x,0))*cos(t)**2+(lip-z)*sin(t)**2
            ring.append((x,y,lerp(shell_z,lerp(lip,crown,max(0,cos(t))**.952),blend)))
        glass.append(ring)
        for sign in [-1,1]:
            rim=.125*lift*(1+.39*exp(-((x-6.75)/.19)**2)+.65*exp(-((x-3.17)/.19)**2))
            rail[sign].append([(x,sign*(corner-.029*lift),lip-.021*lift),(x,sign*corner,lip),
                   (x,sign*w,lip+.006*lift),(x,sign*(w+.034*lift),lip-.009*lift),
                   surf(x,sign*(w+.87*rim))+V((0,0,.022*lift)),surf(x,sign*(w+rim))+V((0,0,.002*lift))])
        tub.append([(x,sg*k*w,h) for sg,arr in [(-1,[(1,lip),(.94,z-.096),(.84,.254),(.58,-.164)]),
                       (1,[(.58,-.164),(.84,.254),(.94,z-.096),(1,lip)])] for k,h in arr])
        if 3.22<=x<=3.977 or x>=5.23:
            deck.append([(x,w*.984*a,lip-.047-.041*a*a+.082*exp(-((x-3.21)/.65)**2)) for a in steps(-1,1,12)])
    n=len(rings[0]);half=n//2;faces=[];ids=[]
    for i in range(len(rings)-1):
        for j in range(n-1):
            if j==half-1:continue
            a=i*n+j;faces.append((a,a+n,a+n+1,a+1));ids.append(int(xs[i]>=7.3399))
    rebuilt=mesh(group,'Nose • open cockpit shoulders',[v for row in rings for v in row],faces,list(old.materials),ids=ids)
    D.objects.remove(shell,do_unlink=True)
    join=min(range(len(cx)),key=lambda i:abs(cx[i]-3.397))
    bubble=grid(group,'Single piece smoke canopy',glass,[mats['Smoke quartz'],mats['Warm Matte Studio'],mats['joint']],
                idx=lambda i,j:1 if i<join-1 else (2 if i<join else 0))
    tubing(group,'Glazing | flush rear bond',glass[join],.011,mats['Elastic seals'])
    bubble['sill_cutout_m']=[first,last];bubble['film']='continuous frameless gold on smoked quartz'
    liner,black,seat,border,hardware=[mats[k] for k in ('Ceramic throat','Light traps','ACES graphite','Canopy joint','Nozzle shields')]
    grid(group,'Tub | recessed sidewalls, console shelves and floor',tub,[liner,black,border],smooth=False,idx=lambda i,j:[2,0,1,1,1,0,2][j])
    for sign,side in [(1,'L'),(-1,'R')]:
        rows=[row for row in rail[sign] if row[0][0]>2.535]
        grid(group,side+' | Scarfed outer canopy sill',rows,[black,border,mats['Porcelain edges'],mats['Flight controls']],sign<0,smooth=False,idx=lambda i,j:[0,1,1,2,3][j])
        tubing(group,side+' | Sill gasket',[row[1] for row in rows if row[0][0]>=cx[join]],.014,black)
        tubing(group,side+' | Dovetail joint',[row[-1] for row in rows if row[0][0]>2.912],.009,liner)
        tubing(group,side+' | Lock rail',[row[0] for row in rows[4:-4]],.022,border)
        for i,row in enumerate(rows[5:-4:3]):
            oval(group,side+' | Sill fastener',V(row[3]).lerp(V(row[4]),.41),(.010,.010,.008),hardware)
        block(group,side+' | Side console',(4.653,.365*sign,.387),(1.206,.187,.247),seat,.035)
        for i in range(8):block(group,side+' | Circuit breakers',(4.245+i*.124,.362*sign,.526),(.071,.106,.028),border,.007)
    grid(group,'Aft turtledeck | equipment shelf',[r for r in deck if r[0][0]<4],liner)
    grid(group,'Forward glare shield | tapered crown',[r for r in deck if r[0][0]>5],seat)
    # Stepped equipment shelf, oxygen pack, dished ejection seat and restraint.
    for side in [-1,1]:
        block(group,'Turtledeck | rails',(3.604,side*.233,.821),(1.006,.076,.122),border,.024,.212)
        for i in range(5):block(group,'Turtledeck | vent',(3.347+i*.091,side*.112,.943-i*.019),(.043,.172,.046),black,.01,.18)
    block(group,'Aft pressure bulkhead',(3.985,0,.572),(.129,.887,.962),liner,.058,-.089)
    block(group,'ACES II | seat pan',(4.533,0,.338),(.742,.53,.187),seat,.052)
    block(group,'ACES II | backrest',(4.194,0,.771),(.214,.529,.888),black,.065,-.23)
    block(group,'ACES II | headbox',(4.012,0,1.219),(.294,.375,.342),seat,.052,-.18)
    block(group,'ACES II | cushion',(4.172,0,1.227),(.072,.291,.203),black,.033,-.18)
    for sign in [-1,1]:
        tubing(group,'ACES II | ejection rail',[(4.22,.275*sign,.31),(4.02,.275*sign,1.073),(3.977,.167*sign,1.282)],.037,border)
        block(group,'ACES II | canopy breaker',(4.04,sign*.178,1.376),(.146,.024,.07),border,.011,-.32)
        block(group,'ACES II | seat bolster',(4.34,sign*.253,.624),(.352,.072,.48),seat,.032,-.23)
    suit=simple('Flight suit | smoke olive','30352F',.06,.654);helmet=simple('Flight helmet | basalt','414341',.28,.34)
    visor=simple('Visor | dark smoked mirror','101819',.574,.119)
    oval(group,'Aircrew | pressure garment',(4.502,0,.819),(.242,.264,.384),suit,-.176)
    oval(group,'Aircrew | helmet shell',(4.497,0,1.247),(.185,.16,.194),helmet,.078)
    oval(group,'Aircrew | reflective visor',(4.605,0,1.262),(.117,.153,.102),visor,.11)
    oval(group,'Aircrew | oxygen mask',(4.659,0,1.157),(.095,.079,.092),seat,.117)
    tubing(group,'Aircrew | oxygen hose',[(4.726,0,1.121),(4.783,.018,1.04),(4.77,.146,.891),(4.624,.231,.743)],.032,black)
    for sign in [-1,1]:
        oval(group,'Aircrew | ear cup',(4.466,sign*.147,1.231),(.069,.032,.083),border)
        oval(group,'Aircrew | sleeve',(4.516,sign*.26,.819),(.121,.103,.258),suit,-.245)
        tubing(group,'Aircrew | shoulder webbing',[(4.282,sign*.164,1.038),(4.504,sign*.151,1.105),(4.675,sign*.121,.948),(4.71,sign*.116,.774)],.033,border)
    # Instrument cowl has angled cheeks and a thin lit combiner, no spanning bow.
    sections=[]
    for x,w,z in [(5.027,.342,.897),(5.242,.406,.952),(5.58,.369,.902),(5.944,.316,.803),(6.314,.238,.66),(6.557,.119,.564)]:
        sections.append([(x,w*a,h) for a,h in [(-1,.439),(-.962,z-.147),(-.611,z),(.611,z),(.962,z-.147),(1,.439)]])
    grid(group,'HUD | faceted glare shield',sections,[seat,black],smooth=False,idx=lambda i,j:int(j in (0,4)))
    mesh(group,'HUD | instrument panel',sections[0],[(5,4,3,2,1,0)],liner,smooth=False)
    for i in range(3):block(group,'HUD | flight display',(5.012,(i-1)*.189,.689),(.022,.164,.138),visor,.005)
    for side in [-1,1]:
        tubing(group,'HUD | combiner post',[(5.487,side*.154,.923),(5.33,side*.151,1.123),(5.316,side*.147,1.16)],.013,border)
    block(group,'HUD | collimating optics',(5.397,0,.953),(.237,.282,.032),visor,.009)
    block(group,'HUD | ice-green combiner',(5.367,0,1.079),(.009,.276,.188),mats['HUD'],.004,-.382)
    tubing(group,'HUD | combiner reflection',[(5.331,-.13,1.168),(5.331,.13,1.168)],.005,mats['HUD'])
    return dict(cutout_x_m=[first,last],floor_z_m=-.164,frameless=True,group=group.name,parts=len(group.objects))


def cpu_settings():
    r.engine='CYCLES';r.threads_mode='FIXED';r.threads=4;r.use_persistent_data=False
    r.resolution_x,r.resolution_y,r.resolution_percentage=1024,576,100
    r.film_transparent=False;r.use_compositing=False;r.use_sequencer=False
    r.compositor_device=r.compositor_denoise_device='CPU';r.dither_intensity=.86
    cy.samples=24;cy.use_adaptive_sampling=False;cy.device='CPU';cy.use_denoising=True
    cy.denoiser='OPENIMAGEDENOISE';cy.denoising_use_gpu=False;cy.preview_denoising_use_gpu=False
    cy.denoising_quality='HIGH';cy.denoising_prefilter='ACCURATE';cy.transparent_max_bounces=76
    cy.max_bounces=4;cy.diffuse_bounces=2;cy.glossy_bounces=2;cy.transmission_bounces=3
    cy.caustics_reflective=False;cy.caustics_refractive=False;cy.sample_clamp_indirect=3.25
    cy.seed=142;cy.use_light_tree=True
    s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.view_settings.exposure=.0
    r.image_settings.file_format='PNG';r.image_settings.color_mode='RGB';r.image_settings.color_depth='8';r.image_settings.compression=22

def start():
    global asset,studio,lights,nav,after,vapour,mats
    asset=D.collections['F22 / Raptor Clay'];asset.name=COL
    s.name='MX-22  |  Polar flight • scheme C';s.camera=None;s.timeline_markers.clear()
    for ob in list(D.objects):
        if ob.name not in asset.all_objects:D.objects.remove(ob,do_unlink=True)
    for c in list(s.collection.children):
        if c!=asset:D.collections.remove(c)
    for l in list(D.lights):D.lights.remove(l)
    studio=collection('Studio / Cameras and atmosphere');lights=collection(LGT)
    after=collection(FX,asset);vapour=collection(VTX,asset);nav=collection(NAV,asset)
    cpu_settings();mats=coatings()
    for c in list(asset.children):
        if c==nav or c.name.startswith('07 '):continue
        for ob in list(c.objects):
            n=ob.name
            for i,base in enumerate(ob.data.materials):
                key=base.name.split(' / ')[-1]
                if key=='Warm Matte Studio' and (n.endswith(' | R') or 'lower' in n or 'Lower' in n or n.endswith(' | B')):key='lower'
                if ('Fin access' in n or 'Tip reinforcement' in n) and 'reveal' not in n:key='deep'
                if 'Machined caret lip' in n and i==1:key='Porcelain edges'
                if c.name.startswith('06 ') and key in ['Vent titanium','Nozzle shields']:key='hot' if key=='Vent titanium' else 'shield'
                if 'formation strip' in n or 'Formation blade' in n:
                    if 'reveal' not in n:key='phosphor'
                if key=='Opal nav lights' and 'Probe' not in n:
                    key=n[0] if 'wing light' in n else ('white' if 'Forward' in n else 'red')
                    c.objects.unlink(ob);nav.objects.link(ob)
                    center=sum((v.co for v in ob.data.vertices),V())/len(ob.data.vertices)
                    for v in ob.data.vertices:v.co=center+(v.co-center)*.753
                ob.data.materials[i]=mats[key]
    info=cockpit();say('Cockpit',info)
    return info

def lighting():
    world=D.worlds.new('Studio | whiteout • snow bounce');s.world=world
    g=Graph(world.node_tree);tex=g.node('TexCoord')
    window=tex.outputs['Window'];normal=tex.outputs['Normal']
    d=g.node('VectorMath',{0:window,1:(.463,.542,0)},operation='DISTANCE').outputs['Value']
    halo=g.smooth(d,.025,.786,1,0)
    wash=g.noise(g.vec('MULTIPLY',window,(1.47,.92,.13)),3.48,4,.625,.31,'Polar sky • cirrus')
    haze=g.plus(g.mul(halo,.68),g.mad(wash,.55,-.146))
    paper=g.mix(haze,(.345,.434,.541),(1.14,1.276,1.44),name='Soft cyclorama')
    clouds=g.noise(g.vec('MULTIPLY',window,(1.08,1.41,.36)),3.17,4.9,.647,.383,'Storm deck')
    rayx,rayy,_=g.xyz(window)
    opening=g.smooth(g.plus(rayx,g.mul(rayy,-.31)),-.14,.937,1,0,'Break in cloud near nose')
    banks=g.mad(clouds,1.826,g.mad(opening,.73,-.842))
    storm=g.mix(banks,(.221,.351,.545),(2.26,2.465,2.81))
    state=g.node('Value',name='Weather cue | S03');state.name='S03 whiteout'
    for fr,val in [(1,0),(4,0),(5,1)]:
        state.outputs[0].default_value=val;state.outputs[0].keyframe_insert('default_value',frame=fr)
    wallpaper=g.mix(state.outputs[0],paper,storm)
    z=g.xyz(normal)[2];horizon=g.math('ABSOLUTE',z)
    env=g.mix(g.smooth(horizon,.04,.61),(.057,.079,.122),(.294,.338,.404))
    path=g.node('LightPath').outputs['Is Camera Ray']
    bg=g.node('Background',{0:g.mix(path,env,wallpaper)})
    g.node('OutputWorld',{0:bg.outputs[0]});world.cycles.sampling_method='NONE'
    def area(name,loc,watts,size,depth,color,aim=(0,0,0)):
        l=D.lights.new('Studio | '+name,'AREA');l.shape='RECTANGLE';l.size=size;l.size_y=depth;l.color=color;l.energy=watts*.61
        ob=D.objects.new(l.name,l);lights.objects.link(ob);ob.location=loc;ob.rotation_euler=(V(aim)-V(loc)).to_track_quat('-Z','Y').to_euler()
    area('01 • pearl silk',(5.9,6.4,12.71),2640,10,6,(1,.947,.89))
    area('02 • arctic rim',(-6.11,-8.48,8.44),3640,12.5,4,(.711,.83,1),(-1.4,0,.61))
    area('03 • blue snow bounce',(1.5,-5.42,-10.71),2990,11.63,8.14,(.937,.967,1))
    area('04 • long horizon',(6.51,-5.6,5.79),760,10,.585,(1,.952,.86),(4.1,0,1.08))
    area('05 • fill across bays',(-3,8.58,-6.63),1680,10.3,4.47,(.738,.842,1))

def study_details():
    cam=D.cameras.new('inspection');obj=D.objects.new(cam.name,cam);D.collections['Studio / Cameras and atmosphere'].objects.link(obj)
    s.timeline_markers.clear();s.frame_set(1);s.camera=obj
    for n,axis in enumerate([(0,14,0),(7.7,8.55,4.79),(-7.55,-9.94,4.48)]):
        cam.type='ORTHO' if not n else 'PERSP';cam.ortho_scale=8.28;cam.lens=59
        obj.location=V(axis)+V((4.21,0,.654) if n!=2 else (-9.893,0,-.021))
        obj.rotation_euler=(-V(axis)).to_track_quat('-Z','Y').to_euler()
        r.image_settings.file_format='PNG';r.image_settings.color_depth='8'
        r.filepath=str(TMP/('inspection%d.png'%n))
        bpy.context.view_layer.update();assert s.camera==obj
        say('close study',n);assert 'FINISHED' in bpy.ops.render.render(write_still=True)




def floats(ob,name,values):
    a=ob.data.attributes.new(name,'FLOAT','POINT');a.data.foreach_set('value',values)

def wire_tape(obj,width,up,material,exposure):
    # Reuse the existing sampled seal sweep. Flatten it against the
    # surface, preserving the true position of each corner and sawtooth.
    me=obj.data;verts=me.vertices
    sides=7 if 'Radome dielectric scarf' in obj.name else 5
    assert len(verts)%sides==0,obj.name
    ring=[sum((verts[i+k].co for k in range(sides)),V())/sides for i in range(0,len(verts),sides)]
    loop=(ring[0]-ring[-1]).length<.0001
    if loop:ring.pop()
    rows=[];axis=V(up)
    for i,p in enumerate(ring):
        l=p-ring[i-1] if loop or i else ring[1]-p
        r=ring[(i+1)%len(ring)]-p if loop or i+1<len(ring) else l
        u=axis.cross(l).normalized();v=axis.cross(r).normalized();across=(u+v).normalized()
        across*=width*.5/max(.59,across.dot(u))
        row=[]
        ref=receivers[up[2]].ray_cast(p+axis*.174,-axis,.34)[0]
        for q in [-1,-.88,0,.88,1]:
            pt=p+across*q+axis*(exposure-.0018*q*q)
            # Reproject both shoulders of the foil onto the actual curved
            # receiver, avoiding cantilevered white edges on rolling flanks.
            hit=receivers[up[2]].ray_cast(pt+axis*.174,-axis,.34)[0]
            if hit is not None and abs(hit.z-pt.z)<.113:
                # Lift above the crown of the source seal, but keep the
                # shallow slope measured on the underlying aircraft panel.
                lift=exposure if ref is None else max(.005,(p-ref).dot(axis)+exposure)
                pt=hit+axis*(lift-.0018*q*q)
            row.append(pt)
        rows.append(row)
    if loop:rows.append(rows[0])
    tape=grid(obj.users_collection[0],obj.name+' • foil',rows,material)
    floats(tape,'MX | Windward',[.34 if i%5 in (0,4) else .135 for i in range(len(tape.data.vertices))])

def edges():
    global receivers
    receivers={}
    for sign in (1,-1):
        hits=[];faces=[]
        suffix='L' if sign==1 else 'R'
        names=['Continuous twin shoulders | '+suffix,'Radome to cockpit | '+suffix]
        keys=(['Nose • open cockpit shoulders','Upper ramp','Main plane | A','Dorsal refuelling recess','Engine spine','Engine maintenance','Inboard avionics','APU lid']
              if sign==1 else ['Lower cowl','Main plane | B','Wheel well outer door','Engine service cover','outer skin','Inboard door leaf'])
        for o in asset.all_objects:
            if o.type!='MESH' or 'reveal' in o.name or not (o.name in names or any(o.name.endswith(k) for k in keys)):continue
            first=len(hits);hits.extend(v.co.copy() for v in o.data.vertices)
            faces.extend([first+j for j in p.vertices] for p in o.data.polygons)
        receivers[sign]=BVHTree.FromPolygons(hits,faces)
    fields=0;bands=0
    for ob in list(asset.all_objects):
        if ob.type!='MESH':continue
        n=ob.name;verts=ob.data.vertices;tag=ob.users_collection[0].name[:2]
        if n.endswith(' | seal') and any(k in n for k in ['Main bay door','landing gear','Side bay']):
            wire_tape(ob,.066 if 'Main bay' in n else .053,(0,0,-1),mats['silver'],.021);bands+=1
        elif any(k in n for k in ['Forward scarf tape','Gear knuckle seam','Wheel well return','Hot section joint','Steering joint','Side fairing break','Engine service cover | reveal','Nose bevel','Wheel well outer door | reveal','Glove access']):
            wire_tape(ob,.041 if 'joint' not in n else .047,(0,0,-1),mats['silver'],.012);bands+=1
        elif any(k in n for k in ['Serrated upper break','Systems tray','Cowl seam','Wing glove','Engine spine | reveal','APU lid | reveal','Inboard avionics | reveal','Engine maintenance | reveal','Shoulder rail','Dorsal refuelling recess | reveal']):
            wire_tape(ob,.039 if 'Serrated' in n else .031,(0,0,1),mats['joint'],.012);bands+=1
        elif 'Radome dielectric scarf' in n and verts[0].co.x>7:
            wire_tape(ob,.092,(0,0,1 if sum(v.co.z for v in verts)>0 else -1),mats['silver'],.009);bands+=1
        elif any(k in n for k in ['Edge tape','Leaf joint','Hinge channel','Side bay rail']):
            ob.data.materials[0]=mats['silver']
        if 'reveal' in n or 'foil' in n:continue
        wing=tag=='03' and any(k in n for k in ('Main plane',' LEF','flaperon','aileron','tip insert','root shield'))
        tail=tag=='04' and 'All-moving slab' in n
        fin=tag=='05' and ('28 degree fin' in n or 'Balanced rudder' in n)
        inlet=tag=='02' and any(k in n for k in ['Machined caret lip','Upper ramp','Lower cowl','Trapezoid outboard'])
        body=n.startswith(('Continuous twin shoulders','Nose • open','Radome to cockpit'))
        hatch=n.endswith(('outer skin','door leaf','Engine maintenance','Engine spine','Engine service cover','Pack cover'))
        if not any((wing,tail,fin,inlet,body,hatch)):continue
        dist=[];width=[];frost=[]
        for v in verts:
            x,y,z=v.co;y=abs(y);d=.4;w=0.;ice=.04
            if wing or tail or fin:
                if wing:
                    lead=1.375-tan(radians(42))*(y-2.5)-max(0,y-6.42)*.38-x
                    aft=x+5.292-tan(radians(17))*(y-2.5)-max(0,y-6.36)*.809
                    tip=6.78-y;w=.19-.017*(y-2.5)
                elif tail:
                    lead=-5.353-(y-2.12)*tan(radians(42))-max(0,y-4.23)*.43-x
                    aft=x+8.785+.311*(y-2.12)-max(0,y-3.59)*1.237
                    tip=4.675-y;w=.154
                else:
                    lead=-2.947-.919*(z-.1)-max(0,z-3.723)*1.30-x
                    aft=x+7.903-.182*(z-.1)-max(0,z-3.707)*.812
                    tip=3.83-z;w=.171
                d=min(lead,aft*1.32,tip*1.45)
                ice=.81*exp(-max(0,lead)*9)+.21*exp(-max(0,tip)*12)+.022
            if inlet:
                x0=4.36-.99*((y-1.008)/1.446) if z>0 else 3.712-.867*((y-.758)/1.079)
                d=abs(x0-x);w=.115 if 'cheek' not in n else 0
                ice=.68 if 'caret' in n else .73*exp(-d*8)
            if body:
                if x>6.94:d=abs(x-7.34);w=.062
                ice=.048+.17*exp(-abs(y-.108)*3)+.13*exp(-abs(x-7.34)*6)
            if hatch:ice=.079+.056*(.5+.5*sin(23*y))
            dist.append(d);width.append(w);frost.append(min(1,ice))
        for key,data in [('Edge distance',dist),('Band width',width),('Windward',frost)]:floats(ob,'MX | '+key,data)
        fields+=1
    receivers.clear()
    say('Mask fields',fields,'| conformal seal tapes',bands)
    return dict(windward_meshes=fields,conformal_tapes=bands)

def insignia():
    # UV print directly on the outward skin. The same mapping continues over
    # the raised access panel. No floating quad and no depth fighting.
    image=D.images.load(str(DECAL));image.name='MX-22 | 2048 • suppressed grey';image.alpha_mode='STRAIGHT'
    image.pack();image.filepath='//MX-22_suppressed_2048.png';assert image.packed_file
    fin=next(c for c in asset.children if c.name.startswith('05 '))
    targets=[];paint={}
    for ob in list(fin.objects):
        if '28 degree fin | A' not in ob.name and ('Fin access' not in ob.name or 'reveal' in ob.name):continue
        sg=1 if ob.name.startswith('L') else -1
        me=ob.data
        if sum(sg*v.co.y-1.958-tan(radians(28))*(v.co.z-.1) for v in me.vertices)<0:continue
        a=me.uv_layers.new(name='MX22 • conformal paint')
        uv=[]
        for loop in me.loops:
            x,y,z=me.vertices[loop.vertex_index].co
            uv.extend([.5-sg*(x+5.366)/1.874,.5+(z-1.063)/(.4685*cos(radians(28)))])
        a.data.foreach_set('uv',uv)
        base=me.materials[0]
        if base not in paint:
            m=base.copy();m.name=base.name+' | MX-22'
            t=m.node_tree;bs=next(node for node in t.nodes if node.type=='BSDF_PRINCIPLED')
            p=bs.inputs['Base Color'];prev=p.links[0].from_socket
            uvnode=t.nodes.new('ShaderNodeUVMap');uvnode.uv_map=a.name;uvnode.location=bs.location+V((-886,582))
            tex=t.nodes.new('ShaderNodeTexImage');tex.image=image;tex.extension='CLIP';tex.location=bs.location+V((-659,582))
            mix=t.nodes.new('ShaderNodeMixRGB');mix.location=bs.location+V((-304,375));mix.label='Low visibility stencil'
            t.links.new(uvnode.outputs[0],tex.inputs[0]);t.links.new(tex.outputs['Alpha'],mix.inputs[0]);t.links.new(prev,mix.inputs[1])
            t.links.new(tex.outputs[0],mix.inputs[2]);t.links.new(mix.outputs[0],p);paint[base]=m
        me.materials[0]=paint[base];ob['MX-22 outward']='port' if sg>0 else 'starboard';targets.append(ob.name)
    assert len(targets)==4,targets
    return dict(file_sha256=sha(DECAL),targets=targets,mapping='direct surface UV, opposite horizontal sign, 28 deg slope compensated')


def jet_material(layer):
    # Multiple nested shock surfaces integrate along the ray. Tint the
    # transmitted light weakly so the plume remains blue against white skies.
    g=material('Exhaust | '+['shear mixing','expansion fan','shock cells','white hot core'][layer],'80BCFF')
    p=g.node('TexCoord').outputs['Object'];d=g.attr('Nozzle distance')
    turb=g.noise(g.vec('MULTIPLY',p,(.24,1.68,2.1)),4.8,3.9,.61,.27,'Entrained turbulence')
    wisps=g.noise(g.vec('MULTIPLY',p,(.093,1.25,1.86)),17,3,.58,.13,'Axial gas streaks')
    gate=g.smooth(d,-.58,-.105,0,1)
    fall=g.smooth(d,-.45,[6.34,5.39,5.03,4.92][layer],1,0,'Downstream dissipation')
    phase=g.plus(g.attr('Cell phase'),g.mad(turb,1.65,-.825))
    shock=g.smooth(g.math('COSINE',phase),-.75,.992,0,1,'Compression fronts')
    hot=g.smooth(d,-.28,.61,1,0,'Combustion chamber')
    f=g.node('Fresnel',{'IOR':1.136}).outputs[0]
    texture=g.smooth(g.plus(g.mul(turb,.67),g.mul(wisps,.33)),.265,.762,.045,1.973)
    envelope=g.mul(g.mul(g.mul(gate,fall),texture),g.mad(f,-.295,1.046))
    weight=g.mad(shock,[.074,.175,.44,.77][layer],[1.29,1.47,.724,.153][layer])
    fac=g.mul(g.mul(envelope,g.mad(hot,[.11,.45,1.16,1.67][layer],weight)),g.attr('Gas column'))
    tint=g.mix(g.mul(fac,[1.28,1.32,1.06,.84][layer]),(1,1,1),(.0,.266,.93))
    base=[(.004,.34,1.53),(.008,.348,2.13),(.066,.685,2.19),(1.935,1.985,2.39)][layer]
    c=g.mix(g.mul(hot,[.012,.14,.48,.69][layer]),base,(1.88,2.05,3.21))
    if layer==2:
        # A thin, partly broken emission band at the compression front.
        caustic=g.smooth(g.math('COSINE',g.plus(phase,.66)),.81,1,0,1,'Oblique shock rim')
        c=g.mix(g.mul(caustic,.77),c,(.96,2.56,3.86))
    emission=g.emission(c,fac)
    result=g.node('AddShader',{0:g.trans(tint),1:emission}).outputs[0]
    g.mat.cycles.emission_sampling='NONE'
    return g.material(result)

def cloud_material():
    g=material('Vortex | ice nuclei','DAEBFF')
    p=g.node('TexCoord').outputs['Object'];d=g.attr('Nozzle distance')
    n=g.noise(g.vec('MULTIPLY',p,(.09,1,1)),13,4,.65,.26)
    fall=g.mul(g.smooth(d,0,1.18),g.smooth(d,1.12,9.6,1,0))
    mask=g.mul(fall,g.mad(n,.115,-.016,True))
    g.mat.cycles.emission_sampling='NONE'
    return g.material(g.blend(mask,g.trans(),g.emission((1.63,1.9,2.26),1.16)))

def effects():
    jets=[jet_material(i) for i in range(4)];cloud=cloud_material()
    for sg,side in [(1,'L'),(-1,'R')]:
        # Successive isosurfaces approximate the soft optical depth of the jet.
        # The cooler mixing layer and white compression fronts have different
        # cross sections. The Mach cell spacing shortens as the gas cools.
        shells=[[(1.31,.008),(1.165,.019),(1.04,.036),(.951,.048)],
                [(.845,.057),(.708,.074),(.532,.095)],[(.935,.082),(.714,.127),(.51,.131)],
                [(.63,.129),(.407,.241),(.217,.338)]]
        for layer,mat in enumerate(jets):
            for number,(scale,strength) in enumerate(shells[layer]):
                rows=[];distance=[];phase=[];weights=[]
                for d in steps(-.64,[6.53,5.45,5.08,4.95][layer],114):
                    x=-9.136-d;spread=max(d,0)
                    a=(3.94+.237*d)*d-1.75+.098*sg*spread+.118*sin(6*d+sg)
                    cell=abs((a/(pi*2)+.5)%1-.5)*2
                    radius=scale*[1,.965+.042*cos(a),.11+.81*cell,.732-.675*cell][layer]
                    hw=(.715+.009*spread)*radius;hh=(.208+.052*spread)*radius
                    ring=[]
                    for t in steps(0,2*pi,20)[:-1]:
                        def squircle(v):return math.copysign(abs(v)**(.388+.094*spread),v)
                        eddy=1+min(.19,.023+.041*spread)*(.632*sin(4*t+3.7*d+sg)+.61*sin(7*t-4.92*d+layer))
                        y=sg*(.991+.034*spread)+hw*squircle(cos(t))*eddy
                        z=-.119+.014*spread*sin(1.41*spread+sg)+hh*squircle(sin(t))*eddy
                        ring.append((x,y,z));distance.append(d);phase.append(a);weights.append(strength)
                    rows.append(ring)
                ob=grid(after,side+' | F119 • '+mat.name.split(' | ')[-1]+' %02d'%number,rows,mat,False,True)
                floats(ob,'Nozzle distance',distance);floats(ob,'Cell phase',phase);floats(ob,'Gas column',weights)
                ob.visible_shadow=False;ob.visible_diffuse=False
        for k in range(3):
            rows=[];distance=[]
            for d in steps(0,9.66,93):
                loop=[];r0=(.013+.018*d)*[1,.59,.281][k]
                for t in steps(0,2*pi,12)[:-1]:
                    drift=(.009+.0037*d)*sin(4.7*d+sg+k)
                    loop.append((-3.594-d,sg*(6.71-.021*d+.022*sin(1.23*d)+r0*cos(t)),
                             -.032-.013*d+.018*cos(1.61*d)+drift+r0*sin(t)))
                    distance.append(d)
                rows.append(loop)
            ob=grid(vapour,side+' | wingtip condensation %d'%k,rows,cloud,False,True)
            floats(ob,'Nozzle distance',distance);ob.visible_shadow=False;ob.visible_diffuse=False
    for c in [after,vapour,nav]:c['toggle']='Collection render visibility • independent of studio'

def physical():
    excluded={o.name for key in (FX,VTX) for o in D.collections[key].all_objects}
    return [o for o in D.collections[COL].all_objects if o.type=='MESH' and o.name not in excluded]

def bounds(parts):
    dg=bpy.context.evaluated_depsgraph_get()
    pts=[ob.matrix_world@v.co for src in parts for ob in [src.evaluated_get(dg)] for v in ob.data.vertices]
    low=[min(v[i] for v in pts) for i in range(3)];high=[max(v[i] for v in pts) for i in range(3)]
    dims=[round(b-a,5) for a,b in zip(low,high)]
    say('evaluated airframe',dims,'m',len(pts),'points')
    assert dims==[18.92,13.56,5.08],(low,high)
    return pts,dict(dimensions_m=dims,min_m=low,max_m=high,evaluated_vertices=len(pts))

def weather(camera):
    # Only camera rays see these near-field streaks, and only in the flyby.
    # No extra lights, world geometry or animation enter the aircraft collection.
    rng=random.Random(1202);g=material('Studio • wind-driven spindrift','EAF7FF')
    opacity=g.attr('Spindrift');g.mat.cycles.emission_sampling='NONE'
    snow=g.material(g.blend(opacity,g.trans(),g.emission((1.62,1.878,2.04),1.77)))
    vs=[];fs=[];a=[];bpy.context.view_layer.update();data=camera.data
    for i in range(1920):
        depth=rng.uniform(2.89,6.6);scale=36/data.lens*depth
        u=rng.uniform(-.54,.54)+data.shift_x;v=rng.uniform(-.305,.305)+data.shift_y
        t=rng.random()**4;w=(.225+.951*t)/1024;l=(3.6+16.7*t)*rng.uniform(.58,1.33)/1024
        angle=-.328+rng.gauss(0,.038);dx,dy=cos(angle),sin(angle)
        k=len(vs);strength=rng.uniform(.035,.176)*(.467+.72*t)
        for x in [-l,0,l]:
            for y in [-w,0,w]:
                vs.append(camera.matrix_world@V(((u+x*dx-y*dy)*scale,(v+x*dy+y*dx)*scale,-depth)))
                a.append(strength if x==0 and y==0 else 0)
        for o in (0,1,3,4):fs.append(tuple(k+o+j for j in (0,3,4,1)))
    ob=mesh(studio,'S03 • streaking snow',vs,fs,snow);ob.parent=None
    floats(ob,'Spindrift',a);ob.visible_glossy=False;ob.visible_shadow=False;ob.visible_diffuse=False
    for frame,hide in [(1,True),(4,True),(5,False)]:
        ob.hide_render=hide;ob.keyframe_insert('hide_render',frame=frame)
    ob.hide_set(True)

def cameras(pts):
    specs=[((18.7,18.9,13.4),-3,.927,0),((-18.64,-16.25,11.69),3,.929,4.15),
           ((0,34,0),0,.94,4.61),((0,0,-35),0,.923,3.6),((4.32,10.55,-10.1),7,.899,4.23)]
    cams=[]
    for i,(ori,roll,fill,trail) in enumerate(specs):
        name=NAMES[i];data=D.cameras.new(name);data.sensor_fit='HORIZONTAL';data.sensor_width=36
        cam=D.objects.new(name,data);studio.objects.link(cam);cams.append(cam)
        axis=V(ori).normalized();right=V((-1,0,0)) if i==3 else V((0,0,1)).cross(axis).normalized()
        right=Quaternion(axis,radians(roll))@right;up=axis.cross(right).normalized()
        cam.matrix_world=Matrix((right,up,axis)).transposed().to_4x4();cam.location=ori
        ortho=i in (2,3);d=V(ori).length
        x0=y0=999.;x1=y1=-999.
        ends=[V((-9.2-trail,y,z)) for y in (-1.69,1.69) for z in (-.41,.37)] if trail else []
        for pt in pts+ends:
            depth=1 if ortho else d-axis.dot(pt)
            u=right.dot(pt)/depth;v=up.dot(pt)/depth
            x0=min(x0,u);x1=max(x1,u);y0=min(y0,v);y1=max(y1,v)
        scale=max(x1-x0,(y1-y0)*16/9)/fill
        if ortho:data.type='ORTHO';data.ortho_scale=scale
        else:data.lens=36/scale
        data.shift_x=(x1+x0)*.5/scale;data.shift_y=(y1+y0)*.5/scale
        marker=s.timeline_markers.new(name,frame=i+1);marker.camera=cam
    s.frame_start=1;s.frame_end=5;weather(cams[-1]);s.frame_set(1);s.camera=cams[0]
    r.filepath=str(STUDY/(NAMES[0]+'.png'))
    for area in bpy.context.screen.areas if bpy.context.screen else []:
        if area.type=='VIEW_3D':
            space=area.spaces.active;space.region_3d.view_distance=21;space.overlay.show_overlays=False
            space.region_3d.view_perspective='CAMERA';space.shading.color_type='MATERIAL'
    bpy.context.view_layer.objects.active=root;root.select_set(True)


def save_project(info,mask,dec):
    pts,geo=bounds(physical());cameras(pts)
    del pts
    report=dict(asset='F-22A | Raptor polar interceptor | scheme C',blender=bpy.app.version_string,
        root=root.name,collection=COL,part_counts=dict(airframe_objects=len(physical()),fx_objects=len(after.all_objects),vortex_objects=len(vapour.all_objects),nav_objects=len(nav.all_objects)),
        dimensions_m=geo['dimensions_m'],bounds_xyz_m={'min':geo['min_m'],'max':geo['max_m']},origin=[0,0,0],
        axes=root.get('axis_convention','+X nose / +Y port / +Z up'),gpu_used=False,renderer=r.engine,device=cy.device,threads=r.threads,spp=cy.samples,resolution=[1024,576],denoiser=cy.denoiser,denoising_use_gpu=cy.denoising_use_gpu,compute_device_type=pref.addons['cycles'].preferences.compute_device_type,
        priority='BELOW_NORMAL_PRIORITY_CLASS',isolation=dict(environment={k:os.environ.get(k) for k in ('CUDA_VISIBLE_DEVICES','HIP_VISIBLE_DEVICES','ROCR_VISIBLE_DEVICES','ONEAPI_DEVICE_SELECTOR','OIDN_DEFAULT_DEVICE')},scratch=str(TMP),factory_startup=True,offline=True,autoexec=False,scratch_exists_after_cleanup=False),
        project=str(BLEND),script=str(SCRIPT),format=['RGB PNG 8-bit','JPEG quality 95'],reference_image=str(REFERENCE),
        scheme='C dark interceptor',materials=dict(primary='#28303B / #404B59',edge_tape='#647080–#7B8794',metallic='0.335–0.407 before snow',roughness='matte 0.627–0.669 nominal plus local grain and ice',snow='local upper normals, lee pockets and slipstream drift, weathered primer on erosion masks',canopy='smoked amber gold interference'),cockpit=info,mask_fields=mask,insignia=dec,
        fx=dict(afterburner_collection=FX,vortex_collection=VTX,nav_collection=NAV,afterburner_type='transparent emission Fresnel axial-falloff rectangular shock cells',wingtip_vortex='transparent cool-white condensation ribbons',navigation='mesh emissive +Y red / -Y green'),plates=[],verification={})
    s.frame_set(1);s.camera=D.objects[NAMES[0]]
    root['nominal_LWH_m']=[18.92,13.56,5.08]
    root['measurement']='Physical envelope in metres, excludes transparent exhaust and tip vortices'
    root['append_collection']=COL
    D.orphans_purge(do_recursive=True)
    report['build_pid']=os.getpid()
    report['clay_before']=read(TMP/'input.json')
    report['build_seconds']=round(time.perf_counter()-started,3)
    assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True,relative_remap=False,copy=True,check_existing=False)
    report['verification'].update(saved_file_sha256=sha(BLEND),saved_bytes=BLEND.stat().st_size)
    dump(TMP/'build.json',report);say('saved',BLEND.name,BLEND.stat().st_size)

def check_reopen():
    report=read(TMP/'build.json');v=report['verification'];asset=D.collections[COL]
    assert Path(D.filepath)==BLEND and v['saved_file_sha256']==sha(BLEND)
    assert os.getpid()!=report['build_pid']
    assert r.engine=='CYCLES' and cy.device=='CPU' and cy.denoiser=='OPENIMAGEDENOISE'
    assert not cy.denoising_use_gpu and cy.use_denoising and r.threads==4 and cy.samples==24
    assert r.resolution_x==1024 and r.resolution_y==576 and r.resolution_percentage==100 and not cy.use_adaptive_sampling
    assert all(ob.parent==root or ob==root for ob in asset.all_objects)
    assert root.parent is None and not any(o.type=='FONT' for o in D.objects)
    assert all(o.type!='LIGHT' for o in list(asset.all_objects)+list(root.children_recursive))
    assert all(list(o.users_collection)==[D.collections[LGT]] and not o.parent for o in D.objects if o.type=='LIGHT')
    assert len(D.lights)==len(D.collections[LGT].objects)==5
    assert all(D.collections[n].name in asset.children and len(D.collections[n].objects)>0 for n in (FX,VTX,NAV))
    assert all(o.type=='MESH' for o in D.collections[NAV].objects)
    port=[];starboard=[]
    for ob in D.collections[NAV].objects:
        if 'wing light' not in ob.name:continue
        is_left=sum(v.co.y for v in ob.data.vertices)>0
        assert ('Port +Y' if is_left else 'Starboard -Y') in ob.active_material.name
        (port if is_left else starboard).append(ob.name)
    assert len(port)==len(starboard)==2
    imgs=[i for i in D.images if i.type not in ('RENDER_RESULT','COMPOSITING')]
    assert len(imgs)==1 and all(i.packed_file for i in imgs),[(i.name,i.source) for i in imgs]
    assert hashlib.sha256(imgs[0].packed_file.data).hexdigest()==report['insignia']['file_sha256']
    assert list(imgs[0].size)==[2048,512]
    targets=report['insignia']['targets']
    for name in targets:
        ob=D.objects[name];me=ob.data;uv=me.uv_layers.active.data;sg=1 if name.startswith('L') else -1
        for i in range(0,len(me.loops),13):
            x,y,z=me.vertices[me.loops[i].vertex_index].co
            assert abs(uv[i].uv.x-(.5-sg*(x+5.366)/1.874))<.0001
    assert s.frame_current==1 and s.camera.name==NAMES[0]
    assert D.objects[NAMES[2]].data.type==D.objects[NAMES[3]].data.type=='ORTHO'
    assert D.objects[NAMES[3]].location.normalized().dot(V((0,0,-1)))>.99999
    pts,geo=bounds(physical());del pts
    v.update(independent_process=True,reopen_pid=os.getpid(),reopened_file=str(D.filepath),
        root_dimensions=geo['dimensions_m'],measurement='evaluated physical meshes, including cockpit and navigation, excluding only the two trailing FX collections',
        font_objects=0,packed_images=len(imgs),packed_png=[i.name for i in imgs],all_images_packed=True,
        asset_lights=0,root_lights=0,studio_lights=len(D.lights),light_collection=LGT,port_red=port,starboard_green=starboard,
        tested_collection=COL,render_source='independently reopened file')
    report['clay_after']=snapshot(CLAY);assert report['clay_before']==report['clay_after']
    v['protected_clay_unchanged']=True
    say('reopen verified',BLEND.name,geo['dimensions_m'],'packed',len(imgs),'asset lights 0, FONT 0')
    dump(TMP/'verification.json',report)
    return report

def render_and_report(report):
    for index in (cfg.only or [1,2,3,4,5]):
        name=NAMES[index-1];s.frame_set(index);s.camera=D.objects[name]
        png=STUDY/(name+'.png');jpg=STUDY/(name+'.jpg')
        r.filepath=str(png);r.image_settings.file_format='PNG';r.image_settings.color_mode='RGB';r.image_settings.color_depth='8';r.image_settings.compression=22
        assert K.GetPriorityClass(SELF)==0x4000 and cy.device=='CPU' and r.threads==4 and not cy.denoising_use_gpu
        say('rendering',name);t=time.perf_counter()
        assert 'FINISHED' in bpy.ops.render.render(write_still=True)
        elapsed=round(time.perf_counter()-t,3)
        r.image_settings.file_format='JPEG';r.image_settings.quality=95
        D.images['Render Result'].save_render(str(jpg),scene=s)
        item=dict(camera=name,png=str(png),jpg=str(jpg),device=cy.device,cpu_render_seconds=elapsed,
             projection=s.camera.data.type,camera_xyz=list(s.camera.location),spp=cy.samples,
             resolution=[r.resolution_x,r.resolution_y],sha256_png_jpg=[sha(png),sha(jpg)])
        check_plate(item);report['plates'].append(item);say('complete',name,elapsed,'s',peak(),'MiB')
    report['total_cpu_render_seconds']=round(sum(v['cpu_render_seconds'] for v in report['plates']),3)
    report['total_wall_seconds']=round(time.perf_counter()-started+report['build_seconds'],3)
    report['peak_working_set_mib']=peak();report['windows_resident_set_limit_mib']=565
    report['clay_after']=snapshot(CLAY);assert report['clay_after']==report['clay_before']
    dump(TMP/'study.json' if cfg.only else REPORT,report)

if cfg.stage=='build':
    info=start();lighting();mask=edges();dec=insignia();effects();save_project(info,mask,dec)
else:
    report=check_reopen()
    if not cfg.check_only:render_and_report(report)
    if cfg.details:study_details()

