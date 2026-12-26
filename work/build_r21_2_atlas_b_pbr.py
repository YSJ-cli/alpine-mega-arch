"""Atlas Variant B PBR integration for R21.2.
Run python -B work/build_r21_2_atlas_b_pbr.py all for a fresh destination.
Individual stages are start, build, check, render [comma-separated view numbers] and finish.
Keep this task's isolated .tmp_atlas_b until the finish stage. Use check or render
on the completed project too. Review metadata is optional when running unattended.
"""
from __future__ import annotations
import collections,re,os, sys, json, math, time, hashlib, shutil, subprocess
from pathlib import Path

ROOT=Path(r"D:\alpine-mega-arch")
BASE=ROOT/'outputs'/'Alpine_Transit_30s'
SRC=BASE/'MX_assets_r21_storyboard.blend'
CLAY=BASE/'MX_atlas_clay_compare.blend'
R19=BASE/'MX_assets_r19_final.blend'
DST=BASE/'MX_assets_r21_2_atlas_b.blend'
OUT=BASE/'storyboard_r21_2_atlas_b'
TMP=ROOT/'.tmp_atlas_b'
PROTECT=OUT/'r21_2_protected.json'
AUDIT=OUT/'r21_2_atlas_b_audit.json'
EXE=Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
SCRIPT=Path(__file__).resolve()

PROTECTED=[*(BASE/n for n in [
 'MX_assets_r16.blend','MX_assets_r17_p0fix.blend','MX_assets_r18_atmo_turb.blend','MX_assets_r18_2_clouds.blend','MX_assets_r18_3_clouds_scale.blend','MX_assets_r19_step3_mats_cables.blend','MX_assets_r19_step4_lights.blend','MX_assets_r19_final.blend','MX_assets_r20_blizzard.blend','MX_assets_r21_storyboard.blend','MX_atlas_clay_compare.blend']),ROOT/'work'/'render_angles_r17.py',ROOT/'work'/'render_angles_r19.py']

def digest(p:Path):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    s=p.stat()
    return {'path':str(p),'sha256':h.hexdigest(),'bytes':s.st_size,'mtime_ns':s.st_mtime_ns}

def protect_before():
    assert len(PROTECTED)==13
    for p in PROTECTED: assert p.is_file(),p
    return {str(p):digest(p) for p in PROTECTED}

def write_json(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')

def set_env():
    TMP.mkdir(parents=True,exist_ok=True)
    for k in ('TEMP','TMP','TMPDIR'):
        os.environ[k]=str(TMP)
    for k in ('USERPROFILE','HOME','APPDATA','LOCALAPPDATA','XDG_CACHE_HOME','BLENDER_USER_RESOURCES','BLENDER_USER_CONFIG','BLENDER_USER_DATAFILES','BLENDER_USER_SCRIPTS','BLENDER_USER_EXTENSIONS','CUDA_CACHE_PATH','OPTIX_CACHE_PATH','OIIO_CACHE_PATH'):
        p=TMP/k.lower();p.mkdir(parents=True,exist_ok=True);os.environ[k]=str(p)
    os.environ['PYTHONDONTWRITEBYTECODE']='1'

WORK=ROOT/'work';SUN=R19;GUARD=PROTECT

CONCEPT=BASE/'concept_atlas/atlas_concept_B_polar_blended.jpg'
COL='R21.2 / Atlas Variant B'; B='Atlas_Clay_B'; PFX='MX / Atlas B / '
SHOTS=[('S05_01_f414_atlas_b','S05',414,.34),('S05_02_f438_atlas_b','S05',438,.34),('S05_03_f462_atlas_b','S05',462,.34),('S06_01_f538_r20_atlas_b','M05',538,.28),('S06_02_f565_r20_atlas_b','M05',565,.28),('S06_03_f592_r19_atlas_b','M05',592,.28),('beauty_front_34_b07_atlas_b','beauty',485,.30),('S07_04_f718_L4_atlas_b','M06',718,.26)]
def read(p):return json.loads(p.read_text('utf-8-sig'))
def write(p,a):
    assert p.resolve()==p and p.parent in (TMP,OUT) and p.suffix=='.json'
    write_json(p,a)
def signature(a):return hashlib.sha256(json.dumps(a,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def protect(final=False):
    now=protect_before(); prior=read(GUARD)['before'] if GUARD.exists() else now
    doc=dict(before=prior,time_unit='UTC Unix nanoseconds',count=len(prior))
    if final:doc.update(after=now,unchanged=prior==now,unchanged_count=sum(v==now.get(k) for k,v in prior.items()))
    if final or not GUARD.exists():write(GUARD,doc)
    assert now==prior and len(prior)==13

def environment():
    assert SCRIPT==WORK/'build_r21_2_atlas_b_pbr.py' and ROOT.resolve()==ROOT
    for p in [TMP,OUT]:
        assert not p.is_symlink() and not p.is_junction() and p.resolve()==p
        p.mkdir(exist_ok=True)
    set_env();os.environ.update(PYTHONUTF8='1',PYTHONNOUSERSITE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='4')
    for k in 'XDG_CONFIG_HOME XDG_DATA_HOME XDG_STATE_HOME BLENDER_USER_CACHE PYTHONPYCACHEPREFIX'.split():
        p=TMP/k.lower();p.mkdir(exist_ok=True);os.environ[k]=str(p)
    os.chdir(ROOT)

def launch(stage,src,number=0):
    tag=stage+str(number);log=TMP/(tag+'.log');record=TMP/(tag+'_pid.json')
    args=[str(EXE),'-b','--factory-startup','--offline-mode','--disable-autoexec','--python-exit-code','9',str(src),'-P',str(SCRIPT),'--',stage,str(number)]
    with log.open('wb') as stream:
        start=time.monotonic()
        proc=subprocess.Popen(args,stdout=stream,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        info=dict(pid=proc.pid,job=tag,source=str(src),exited=False);write(record,info);print(tag,proc.pid,flush=True)
        rc=proc.wait();info.update(exited=proc.poll() is not None,exit_code=rc,seconds=round(time.monotonic()-start,3));write(record,info)
    if rc:raise RuntimeError(log.read_text('utf8','replace')[-2300:])
    print(tag,'OK',info['seconds'],flush=True)

if '--' in sys.argv:
    import bpy,numpy as np,bmesh
    from mathutils import Vector as V, Matrix, Quaternion
    from mathutils.bvhtree import BVHTree
    sys.path.insert(0,str(WORK));import build_r21_storyboard as r21
    stage,idx=sys.argv[-2:];idx=int(idx);src=Path(bpy.data.filepath)
    r21.TMP=TMP;r21.init_scene(src)
    D=bpy.data;C=bpy.context;S=C.scene;O=D.objects;I=Matrix.Identity(4);A=O['Atlas']
    assert src==({'build':SRC,'check':DST,'render':SUN if idx==6 else DST,'evaluation':DST}[stage])
    from render_angles_r19 import ANGLE_TABLE
    from math import pi,sin,cos,radians

def vec(v):return [round(float(t),7) for t in v]
def mat(m):return list(map(vec,m))
def channels(o):
    ad=o.animation_data
    if ad and ad.action:
        for layer in ad.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:yield layer,strip,bag,fc

# The node graphs use physical object coordinates so the paint follows moving panels.
class Surface:
    def __init__(self,name,rgb,metal,rough,coat=.14):
        m=D.materials.new(PFX+name);self.m=m;m.diffuse_color=(*rgb,1);m.metallic=metal;m.roughness=rough
        if m.node_tree is None:m.use_nodes=True
        self.nt=m.node_tree;self.nt.nodes.clear();self.rgb=rgb
        self.bs=self.node('BsdfPrincipled','Finish',{'Base Color':rgb,'Metallic':metal,'Roughness':rough,'Coat Weight':coat,'Coat Roughness':.14})
        self.out=self.node('OutputMaterial','Surface',{0:self.bs.outputs[0]})
        self.tc=self.node('TexCoord','Panel space').outputs['Object']
    def node(self,kind,label,vals={}):
        n=self.nt.nodes.new('ShaderNode'+kind);n.label=label;n.width=178
        for k,v in vals.items():self.put(n,k,v)
        return n
    def put(self,n,k,v):
        i=n.inputs[k]
        if isinstance(v,bpy.types.NodeSocket):self.nt.links.new(v,i)
        else:i.default_value=(*v,1) if i.type=='RGBA' and len(v)==3 else v
    def finish(self,inputs={}):
        for k,v in inputs.items():self.put(self.bs,k,v)
        # Column layout follows the directed graph upstream of the BSDF.
        depth={self.out:0}
        def place(n,d):
            if depth.get(n,-1)>d:return
            depth[n]=d
            for i in n.inputs:
                if i.is_linked:place(i.links[0].from_node,d+1)
        place(self.out,0);lines=collections.Counter()
        for n,d in depth.items():
            n.location=(300-226*d,-lines[d]);lines[d]+=255 if n.type=='MATH' else 530
        return self.m
    def calc(self,op,a,b,name='',clamp=False):
        n=self.node('Math',name or op,{0:a,1:b});n.operation=op;n.use_clamp=clamp;return n.outputs[0]
    def ramp(self,a,x,y,lo=0.,hi=1.,name='Remap'):
        n=self.node('MapRange',name,{0:a,1:x,2:y,3:lo,4:hi});n.clamp=True;return n.outputs[0]
    def mix(self,f,a,b,tag):return self.node('MixRGB',tag,{0:f,1:a,2:b}).outputs[0]
    def noise(self,s,det=3,coord=None,tag='Grain'):
        return self.node('TexNoise',tag,{'Vector':self.tc if coord is None else coord,'Scale':s,'Detail':det,'Roughness':.64}).outputs['Fac']
    def vec(self,op,a,b,name):
        n=self.node('VectorMath',name);n.operation=op;self.put(n,0,a);self.put(n,1,b)
        return n.outputs['Value' if op=='DOT_PRODUCT' else 'Vector']
    def bump(self,h,strength=.19,dist=.012):return self.node('Bump','Pitted primer and machining marks',{'Height':h,'Strength':strength,'Distance':dist}).outputs[0]

def coated(name,rgb,metal=.57,orange=False,soot=False,ski=False):
    g=Surface(name,rgb,metal,.51,.012 if orange else .024)
    mul=lambda a,b:g.calc('MULTIPLY',a,b);add=lambda a,b:g.calc('ADD',a,b)
    geom=g.node('NewGeometry','Wind exposure and curvature').outputs
    ao=g.node('AmbientOcclusion','Lap shadows • 1.10 m / 8',{'Distance':1.1});ao.samples=8
    oc=g.ramp(ao.outputs['AO'],.97,.34,name='Cavity dirt')
    air=g.vec('MULTIPLY',g.tc,(.29,4.4,6.2),'Lengthwise abrasion')
    patina=g.noise(1.4,5,air,'Runback');chips=g.noise(11,4,tag='Salt chips');dust=g.noise(64,2,tag='Frozen spray')
    macro=g.noise(.76,4,tag='Panel blooms');rand=g.node('ObjectInfo','Batch variation').outputs['Random']
    tint=add(mul(macro,.68),mul(rand,.32));shade=g.mix(g.ramp(tint,.22,.79),tuple(x*.61 for x in rgb),tuple(x*1.13 for x in rgb),'Topcoat • two batches')
    shade=g.mix(mul(oc,g.ramp(patina,.29,.71,.3,.85)),shade,(.017,.023,.030),'Dirt in rebates')
    grime=g.noise(1.6,5,tag='Thaw tide lines')
    abrasion=g.vec('MULTIPLY',g.tc,(.78,14.6,18.3),'Sleet scoring')
    cut=g.noise(1.95,2,abrasion,'Hairline scratches')
    scratches=g.ramp(cut,.636,.746,0,.71,'Interrupted polish')
    staining=g.ramp(add(mul(grime,.54),mul(patina,.46)),.32,.59,.68,.036,'Exhaust residue and brine')
    if 'stencil' in name:staining=mul(staining,.36)
    shade=g.mix(staining,shade,(.013,.021,.029),'Oxidised runback')
    if soot:
        sep=g.node('SeparateXYZ','Aft vent line',{0:g.tc}).outputs
        carbon=mul(mul(g.ramp(sep[0],-3,-10),g.ramp(sep[2],.6,-2)),g.ramp(patina,.21,.8,.07,.49))
        shade=g.mix(carbon,shade,(.028,.019,.014),'Warm carbon exhaust')
    edge=g.ramp(geom['Pointiness'],.503,.565,name='Rolled corner exposure')
    flake=g.ramp(add(mul(chips,.67),mul(macro,.33)),.568 if orange else .605,.684,.0,.89,'Paint loss')
    wear=g.calc('MAXIMUM',flake,mul(edge,g.ramp(chips,.34,.67,.035,.70)),'Bare alloy')
    wear=g.calc('MAXIMUM',wear,mul(scratches,g.ramp(macro,.32,.60)), 'Directional scuffing')
    shade=g.mix(wear,shade,(.447,.508,.577) if not orange else (.18,.227,.263),'Broken steel edges')
    norm=geom['True Normal'];wind=g.vec('DOT_PRODUCT',norm,(-.741797,.670625,0.),'Facing prevailing wind');up=g.vec('DOT_PRODUCT',norm,(0,0,1.),'Upper face')
    wind=g.ramp(wind,-.05,.95);up=g.ramp(up,.05,.96)
    ridge=g.calc('ADD',mul(edge,.63),mul(oc,.87),'Lap and wind lip',True)
    facing=add(mul(up,.93),mul(wind,.43));load=mul(facing,add(.184,mul(.82,ridge)))
    grain=add(add(mul(macro,.22),mul(chips,.43)),mul(dust,.35))
    ice=g.ramp(add(grain,mul(load,.288)),.535 if ski else .566,.679,0,.94,'Rime crystals')
    frost=mul(ice,g.calc('ADD',.12,load,'Captured frost',True))
    if orange:frost=mul(frost,.39)
    color=g.mix(frost,shade,(.699,.792,.874),'Cold rime over enamel')
    base=g.ramp(add(mul(chips,.33),mul(patina,.67)),.25,.75,.44 if orange else .26,.60 if orange else .58,'Satin to matte')
    # Oxidation softens broad dielectric reflections. Edge chips expose polished alloy.
    if not orange:
        base=g.ramp(add(add(mul(grime,.40),mul(patina,.43)),mul(dust,.17)),.29,.63,.36,.58,'Pitted satin finish')
        base=add(base,mul(wear,g.calc('SUBTRACT',.26,base)))
    rough=add(base,mul(frost,g.calc('SUBTRACT',g.ramp(dust,.2,.8,.78,.90,'Ice roughness'),base)))
    metallic=mul(add(metal,mul(wear,.92-metal)),g.calc('SUBTRACT',1.,frost))
    h=add(add(mul(dust,.30),mul(patina,.41)),add(mul(frost,.61),mul(oc,-.31)))
    pits=add(mul(chips,.35),add(mul(grime,.65),mul(scratches,-.28)))
    scoured=g.node('Bump','Hammered metal below paint',{'Height':pits,'Strength':.39,'Distance':.032,'Normal':g.bump(h,.33,.017)})
    return g.finish({'Base Color':color,'Metallic':metallic,'Roughness':rough,'Normal':scoured.outputs[0],'Specular IOR Level':.32,'Coat Roughness':.42})

def palette():
    a={}
    a['a']=coated('Polar Slate Armor',(.17,.21,.26));a['d']=coated('Lower gunmetal',(.09,.115,.145),.48,soot=True)
    a['o']=coated('Weathered Rescue Orange',(.54,.135,.022),.18,orange=True)
    a['s']=coated('Polar Ski Gear',(.067,.09,.119),.68,ski=True)
    a['f']=coated('Mullions and rims',(.063,.081,.108),.66)
    a['w']=coated('AX 218 • worn stencil',(.757,.81,.86),.085)
    for k,n,rgb,m,r in [ ('t','Forged titanium',(.245,.29,.347),.77,.286),('h','Duct & Rotor Hardware',(.066,.083,.11),.78,.317),('b','Carbon blade',(.031,.044,.059),.28,.32),('l','Rub strip and ice scraper',(.47,.533,.612),.89,.236),('p','Hard chrome piston',(.56,.636,.71),.96,.14),('g','FOD and exhaust',(.013,.019,.027),.49,.45),('j','Panel joint',(.023,.033,.045),.37,.56),('i','Identity plate',(.045,.062,.088),.36,.43)]:
        g=Surface(n,rgb,m,r);uv=g.vec('MULTIPLY',g.tc,(1.,1.,13.),'Turned grain')
        fine=g.noise(13,2,uv);a[k]=g.finish({'Normal':g.bump(fine,.095,.003)})
    g=Surface('Smoked Armored Canopy',(.012,.020,.030),.12,.09,.88)
    z=g.node('SeparateXYZ','Sill light',{0:g.tc}).outputs[2]
    a['c']=g.finish({'IOR':1.52,'Roughness':g.ramp(g.noise(2.5),.25,.75,.07,.11),'Coat Roughness':.085,'Emission Color':(.68,.251,.084),'Emission Strength':g.ramp(z,1.36,.59,0,.041)})
    for k,rgb in [('Port',(.95,.008,.003)),('Starboard',(.006,.78,.205)),('Tail',(.83,.89,1.))]:
        a[k]=Surface('Navigation • '+k,rgb,.04,.19,.48).finish({'Emission Color':rgb,'Emission Strength':2.8})
    g=Surface('Wind packed snow',(.76,.855,.933),0,.875,0)
    fine=g.noise(48,3,tag='Spindrift crystals');clumps=g.noise(5,4,tag='Compact wet base')
    a['snow']=g.finish({'Base Color':g.mix(g.ramp(clumps,.27,.7),(.426,.544,.66),(.875,.938,.99),'Layered snow'),'Roughness':g.ramp(fine,.25,.75,.78,.9),'Normal':g.bump(g.calc('ADD',fine,clumps),.36,.019),'Specular IOR Level':.22})
    return a


def part(o):return re.sub(r'\.\d+$','',o.name.split(' / ')[-1])
def bind_slots(o,colors,indices=None):
    d=o.data;d.materials.clear()
    for color in colors:d.materials.append(M[color])
    if indices is not None:d.polygons.foreach_set('material_index',np.asarray(indices,dtype=np.int32))
    d.update()

def paint(o):
    n=part(o);faces=o.data.polygons
    ids=[f.material_index for f in faces]
    if n=='Rolled annular cowl':
        # The workshop lathe has 28 profile edges by 160 sectors. Match both faces of the lower split barrel.
        assert len(ids)==4480
        side=1 if faces[0].center.y>0 else -1
        for i,code in enumerate(ids):
            z,j=divmod(i,160);j=(side*(j+.5))%160
            if z in [3,23]:ids[i]=4
            if z in range(4,22) and z not in (12,13,14,19,20) and any(l<j<h for l,h in [(4,13),(22,30),(49,58),(72,79),(101,107),(136,143)]):ids[i]=3
        return bind_slots(o,'ahjol',ids)
    if n=='Variable pitch fan':
        o.cycles.use_motion_blur=True;o.cycles.motion_steps=4
        return bind_slots(o,'bl',[int(i<77 and i%11 in (0,10)) for i in range(len(ids))])
    if n=='Raked outer plane':
        # Double stripe on upper and lower faces, using the existing spanwise ribs.
        return bind_slots(o,'ao',[int(11<=i//15<=13 or i//15==15) for i in range(len(ids))])
    if n in ['Swept stabiliser','Ventral skeg']:
        return bind_slots(o,'ao',[int(f.center.z>5.16+.08*(f.center.x+11.5) if n=='Swept stabiliser' else f.center.z<-.45-.075*(f.center.x+11.5)) for f in faces])
    if n=='Structural flange':return bind_slots(o,'ao',[int(i//8 in (1,2,3) and i%8 in (1,5)) for i,f in enumerate(faces)])
    if n.endswith('| ski'):return bind_slots(o,'sl',[int(i%6 in (3,4,5) or i>=42) for i in range(len(ids))])
    if n=='Chined monocoque':return bind_slots(o,'ad',[int(f.center.z<-.25) for f in faces])
    if n=='Armoured scoop':return bind_slots(o,'agf',ids)
    if n=='Crown ram air':return bind_slots(o,'ag',ids)
    if n=='Hydraulic damper':
        i=int(o.name.rsplit('.',1)[-1]) if '.' in o.name else 0
        return bind_slots(o,'hptst'[i%5])
    groups={
    'o':'Unpainted caution insert|Warning stripe rebate','w':'AX 218','c':'Laminated glass',
    'f':'Pressure mullion|Pressure longeron|Ejector lip|Nacelle latch|Ramp aperture|Barrel inspection lid|Bearing collar|AX 218 rebate',
    'g':'Exhaust well|Oil seal|Thermal louvre|Nose sensor shoe|FOD baffle|Cooling slot|Shoulder bleed|Trunnion access|Gear socket|Barrel handhold|Latch pocket|Pin bore',
    'h':'Walking beam|Trunnion|Ski stiffener|Axle cheek|Pitch drum|Vectoring vane|Downstream bearing|Ramp hinge',
    'b':'Raked strut|Flexible service|Anti-dive limiter','i':'Identity plate',
    't':'Stator|Parabolic spinner|Spinner fastener|Ramp knuckle|Aft hub pin|Push latch|Rudder actuator|Ski trunnion|Scissors link',
    'l':'Liner return|Recess pin|Quarter turn|Captive pin|Stator runner|Fin edge|Forged ski lip',
    'd':'Ventral fairing|Oleo blister|Access shutter|Beaver tail',
    'j':'Crown split|Flush lap|Radome joint|Windshield seal|Radome centreline|Inlet seam|Wing rib|Flaperon joint|Aileron gap|Fin cap break|Rudder hinge|Tail servo|Ramp relief|Gear door seal|Radial panel return|Barrel split'}
    bind_slots(o,next((k for k,v in groups.items() if n in v.split('|')),'a'))

def decoration(root,col,original):
    # Project each vertex onto the evaluated aft shutter surface. Text orientation is outward on both flanks.
    dg=C.evaluated_depsgraph_get();points=[];poly=[]
    for o in original:
        if part(o)!='Access shutter':continue
        d=o.evaluated_get(dg).data;off=len(points);points.extend([v.co.copy() for v in d.vertices]);poly.extend([tuple(i+off for i in p.vertices) for p in d.polygons])
    tree=BVHTree.FromPolygons(points,poly)
    def link(n,d,k):
        o=O.new('Atlas B / '+n,d);col.objects.link(o);o.parent=root;o.matrix_parent_inverse=I;d.materials.clear();d.materials.append(M[k]);return o
    aft=next(o for o in original if part(o)=='AX 218');assert aft
    for side in (-1,1):
        d=aft.data.copy();o=link('AX 218 flank '+str(side),d,'w');bm=bmesh.new();bm.from_mesh(d)
        bmesh.ops.triangulate(bm,faces=list(bm.faces));bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=2,use_grid_fill=True)
        for vert in bm.verts:
            p=vert.co;x=-5.65-side*(p.x*1.46+p.y*.235);z=-.022+p.y*1.295
            hit=tree.ray_cast((x,side*6,z),(0,-side,0),4)[0]
            if hit is None:
                near=tree.find_nearest((x,side*3.44,z))[0];hit=V((x,near.y,z))
            vert.co=(x,hit.y+side*(.013+.32*p.z),z)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(d);bm.free();d.update()
    for side,k in [(1,'Port'),(-1,'Starboard'),(0,'Tail')]:
        if side:
            tip=next(o for o in original if part(o)=='Raked outer plane' and side*o.data.vertices[0].co.y>0)
            end=[v.co for v in tip.data.vertices][-15:];pos=end[3].lerp(end[4],.5)
        else:pos=V((-10.86,0,1.922))
        d=D.meshes.new(k+' glass');o=link(k+' position',d,k);bm=bmesh.new();bmesh.ops.create_icosphere(bm,subdivisions=3,radius=1)
        for v in bm.verts:v.co=pos+V((v.co.x*.137,v.co.y*.081,v.co.z*.078))
        bm.to_mesh(d);bm.free();d.update()

def action(o):
    a=o.animation_data.action;data=[];count=0
    for l,s,b,f in channels(o):
        keys=[(list(p.co),list(p.handle_left),list(p.handle_right),p.handle_left_type,p.handle_right_type,p.interpolation,p.easing,p.type,p.amplitude,p.back,p.period) for p in f.keyframe_points]
        count+=len(keys);data.append((l.name,s.type,b.slot_handle,f.data_path,f.array_index,f.extrapolation,f.mute,f.auto_smoothing,keys))
    return dict(name=a.name,sha256=signature([a.name,data]),channels=len(data),keys=count)

def invariants():
    S.frame_set(666);C.view_layer.update()
    cams={k:action(O[v[1]]) for k,v in ANGLE_TABLE.items()};assert len(cams)==6 and sum(d['keys'] for d in cams.values())==5124
    geo=read(BASE/'angles_r19_step3/r19_step3_build_audit.json')['geometry']
    cables=[O[x['name']] for x in geo['strands']];clamps=[O[x['name']] for x in geo['hardware']['parts']]
    planes={n:vec(O[n].scale) for n in ('Atlas','Atlas_Freight','Kestrel.0','Kestrel.1','Kestrel.2','Pika','Pika_Service','Tern')}
    assert all(v==[.7]*3 for v in planes.values()) and len(cables)==32 and len(clamps)==480
    assert len(D.lights)==212 and len(S.compositing_node_group.nodes)==31
    layers={n:len(D.collections[n].all_objects) for n in ('R21 / Hero Explorer','R21 / OTS Foreground Ridge','R20 / Blizzard Pelting','R21 / Storyboard Pelting')}
    assert list(layers.values())==[339,2,12,6]
    def fingerprint(objects):
        return signature(sorted((o.name,o.type,o.parent.name if o.parent else '',o.hide_render,o.hide_viewport,mat(o.matrix_basis),[s.material.name if s.material else '' for s in o.material_slots]) for o in objects))
    r18=[o for o in A.children_recursive if o.name.startswith('Atlas_R18_')];assert len(r18)==3
    assert sorted(x.active_material.name for x in r18)==['MX / R18 Ground Wash Ring']+['MX / R18 Turbine Vortex Mist']*2
    freight=O['Atlas_Freight'];rig=r18+[o for o in A.children_recursive if not o.name.startswith(B) and o.type in ('LIGHT','VOLUME','EMPTY')]
    assert all(O[k] in rig for k in ['Atlas / fan lip','Guide / belly reflection'])
    return dict(atlas=action(A),m_camera_actions=cams,m_camera_keys=5124,aircraft=planes,freight=action(freight),freight_tree=fingerprint([freight,*freight.children_recursive]),preserved_rig=fingerprint(rig),rig_names=sorted(x.name for x in rig),lights=len(D.lights),light_digest=fingerprint([x for x in S.objects if x.type=='LIGHT']),compositor_nodes=31,cables=len(cables),clamps=len(clamps),hardware=fingerprint(cables+clamps),collections=layers,vdb=r21.grids(),disconnected=['Front','Foehn'],pelting=18,markers=[(m.name,m.frame,m.camera.name if m.camera else '') for m in S.timeline_markers])

def geometry_hash(objs):
    h=hashlib.sha256();counts=[0,0,0]
    for o in sorted(objs,key=lambda o:o.name):
        if o.type!='MESH':continue
        d=o.data;counts[0]+=1;counts[1]+=len(d.vertices);counts[2]+=len(d.polygons);h.update(o.name.encode())
        for col,key,count,typ in [(d.vertices,'co',3,np.float32),(d.loops,'vertex_index',1,np.int32)]:
            a=np.empty(len(col)*count,dtype=typ);col.foreach_get(key,a);h.update(a.tobytes())
    return dict(meshes=counts[0],vertices=counts[1],polygons=counts[2],sha256=h.hexdigest())


def snowpack(root,col,source):
    # Project a depth field onto the finished hull, including vent openings, cab, rotor voids and angular returns.
    dg=C.evaluated_depsgraph_get();pts=[];polys=[];tags=[];axis={}
    for o in source:
        if o.type!='MESH' or o.parent!=root:continue
        name=part(o);ev=o.evaluated_get(dg);d=ev.data;off=len(pts)
        pts.extend(v.co.copy() for v in d.vertices);polys.extend(tuple(i+off for i in p.vertices) for p in d.polygons);tags.extend([name]*len(d.polygons))
    for s in (-1,1):axis[s]=O[B+' / Rotor '+str(s)].location.copy()
    tree=BVHTree.FromPolygons(pts,polys);step=.0625
    x,y=np.meshgrid(np.arange(-12.75,12,step),np.arange(-19.625,19.626,step),indexing='ij');z=np.zeros_like(x);face=np.zeros_like(x);shelter=np.zeros_like(x)
    trapping={'Blended shoulder':.04,'Avionics cover':.038,'Rolled annular cowl':.055,'Crown ram air':.07,'Raked outer plane':.028,'Tail shoulder':.125,'Beaver tail':.114,'Barrel inspection lid':.104,'Oleo blister':.095,'Armoured scoop':.04,'Structural flange':.1,'Cargo door':.046,'Port main | ski':.08,'Starboard main | ski':.08,'Nose | ski':.1,'Gear door seal':.09,'Forged ski lip':.09,'Crown split':.14,'Wing rib':.14,'Radial panel return':.09,'Flush lap':.14,'Aileron gap':.13,'Tail servo':.1,'Flaperon joint':.14,'Radome joint':.09,'Pressure mullion':.063,'Pressure longeron':.075,'Rudder hinge':.1,'Nacelle latch':.07,'Bearing collar':.085,'Chined monocoque':.016,'Fin cap break':.14,'Swept stabiliser':.03,'Ventral skeg':.012,'Radome centreline':.135,'Trunnion':.055}
    for i,j in zip(*np.where((abs(y)<8.4)|((x<3)&(x>-6)))):
        hit,n,idx,_=tree.ray_cast((x[i,j],y[i,j],8),(0,0,-1),13)
        if idx is None or tags[idx] not in trapping or n.z<.37:continue
        if abs(hit.y)>7.1:
            c=axis[1 if hit.y>0 else -1];u=hit-c
            if math.hypot(.8290376*u.x-.5591929*u.z,u.y)<3.69:continue
        z[i,j]=hit.z;face[i,j]=n.z;shelter[i,j]=trapping[tags[idx]]+.06*max(0,n.y*.670625-n.x*.611797)
    rng=np.random.default_rng(218)
    def field(u,v,sz):
        u=u-u.min();v=v-v.min();i=u.astype(int);j=v.astype(int);p=u-i;q=v-j;p*=p*(3-2*p);q*=q*(3-2*q)
        a=rng.random((i.max()+2,j.max()+2));return sz*((1-p)*((1-q)*a[i,j]+q*a[i,j+1])+p*((1-q)*a[i+1,j]+q*a[i+1,j+1]))
    drift=.741797*x-.670625*y;across=.670625*x+.741797*y
    grain=field(drift*.81,across*1.7,.36)+field(drift*2.25,across*3.1,.27)+field(x*5.1,y*5.1,.18)+field(x*10,y*10,.12)+rng.random(z.shape)*.07
    bank=.092*np.exp(-((abs(y)-3.17)/.63)**2)+.078*np.exp(-(y/.29)**2)+.07*np.exp(-((abs(y)-6.78)/.65)**2)
    score=grain+shelter+bank+.16*(face-1)-.638
    score[face==0]=-1.;score-=.072*(abs(y)>16.8)
    height=(.012+.104*np.clip((score+.04)/.34,0,1))*(.635+field(x*3,y*3,.50))
    # Interpolate contours on each cell. Reject steep cliffs and keep drifts recessed against the outer skin.
    ncol=x.shape[1];xyz=np.column_stack((x.ravel(),y.ravel(),z.ravel()));q=score.ravel();h=height.ravel();valid=face.ravel()>.0
    vertices=[];tris=[];cache={};border={}
    def point(a,b):
        key=(a,b) if a<=b else (b,a)
        if key in cache:return cache[key]
        p=xyz[a];rise=h[a]
        if a!=b:
            p=p+(xyz[b]-p)*(q[a]/(q[a]-q[b]));rise=.003
        k=len(vertices);cache[key]=k;vertices.extend([(p[0],p[1],p[2]+rise),(p[0],p[1],p[2]-.018)]);return k
    def tri(ids):
        if not all(valid[t] for t in ids) or np.ptp(xyz[list(ids),2])>.099:return
        ring=[]
        for a,b in zip(ids,ids[1:]+ids[:1]):
            if q[a]>0:ring.append(point(a,a))
            if (q[a]>0)!=(q[b]>0):ring.append(point(a,b))
        if len(ring)<3:return
        for a,b in zip(ring,ring[1:]+ring[:1]):
            if (b,a) in border:del border[b,a]
            else:border[a,b]=1
        tris.extend([ring,[k+1 for k in reversed(ring)]])
    active=score>0
    for i,j in zip(*np.where(active[:-1,:-1]|active[1:,:-1]|active[1:,1:]|active[:-1,1:])):
        a=int(i*ncol+j);b=a+ncol;tri([a,b,b+1]);tri([a,b+1,a+1])
    for a,b in border:tris.append((b,a,a+1,b+1))
    d=D.meshes.new('Wind packed snow • AX 218');d.from_pydata(vertices,[],tris);d.update()
    for p in d.polygons:p.use_smooth=True
    o=O.new('Atlas B / Wind packed snow',d);col.objects.link(o);o.parent=root;o.matrix_parent_inverse=I;d.materials.append(M['snow'])
    report=dict(vertices=len(vertices),faces=len(tris),field_spacing_local_m=step,peak_depth_world_m=round(.7*float(height[active].max()),5),projected_area_m2=round(int(active.sum())*step**2*.49,3),wind=[.741797,-.670625,0],seed=218)
    print('DRIFTS',report,flush=True);return report


def install():
    global M
    assert src in [SRC,SUN] and not D.collections.get(COL)
    hidden=[]
    for o in list(A.children_recursive):
        if o.type not in ('MESH','FONT','CURVE') or o.name.startswith('Atlas_R18_'):continue
        o.hide_viewport=True;o.hide_render=True;hidden.append(o.name)
    assert sum(n.startswith('Atlas_Gear_R17_') for n in hidden)==68
    with D.libraries.load(str(CLAY),link=False) as (source,target):target.collections=[B]
    col=target.collections[0];col.name=COL;S.collection.children.link(col);root=O[B]
    root.parent=A;root.matrix_parent_inverse=I;root.matrix_basis=I
    original=list(root.children_recursive);geo=geometry_hash(original);print('APPEND',geo,flush=True)
    M=palette()
    for o in original:
        if o.type=='MESH':paint(o)
        elif 'source' in o:
            old=O[o['source']];assert old.rotation_mode==o.rotation_mode=='ZYX' and (o.location-old.location).length<1e-5
            ad=o.animation_data_create();ad.action=old.animation_data.action;ad.action_slot=old.animation_data.action_slot
        else:raise ValueError(o.name)
    C.view_layer.update();decoration(root,col,original);C.view_layer.update();snow=snowpack(root,col,original);C.view_layer.update()
    assert geometry_hash(original)==geo
    return dict(snow=snow,hidden=sorted(hidden),geometry=geo,materials=[m.name for m in M.values()],root=root.name,collection=col.name)

def build():
    before=invariants();write(TMP/'before.json',before);info=install();S.frame_set(666);C.view_layer.update()
    after=invariants();assert before==after,[k for k in before if before[k]!=after[k]];write(TMP/'build.json',info)
    # A build requires a free destination. Never replace a source or an existing output.
    assert DST.resolve()==DST and DST not in PROTECTED and Path(D.filepath)==SRC
    target=DST;assert not target.exists();assert C.preferences.filepaths.save_version==0
    assert bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False,copy=True)=={'FINISHED'}
    assert Path(D.filepath)==SRC

def points(o):
    ar=np.empty(len(o.data.vertices)*3,dtype=np.float32);o.data.vertices.foreach_get('co',ar);return ar.reshape(-1,3).astype(float)
def xform(v,m):
    a=np.array(m);return v@a[:3,:3].T+a[:3,3]
def local_clouds():
    fixed=[];mov={};dg=C.evaluated_depsgraph_get()
    for o in O[B].children_recursive:
        if o.type!='MESH':continue
        q=points(o.evaluated_get(dg));v=xform(q,o.matrix_parent_inverse@o.matrix_basis)
        if o.parent==O[B]:fixed.append(v)
        else:mov.setdefault(o.parent.name,[]).append(v)
    return np.vstack(fixed),{n:np.vstack(a) for n,a in mov.items()}

def beauty():
    cam=O.new('AX 218 / approach reverse',D.cameras.new('Temporary 58 mm'));S.collection.objects.link(cam)
    cam.data.sensor_width=36;cam.data.sensor_fit='HORIZONTAL';cam.data.lens=58;cam.data.clip_end=68000
    cam.data.dof.use_dof=True;cam.data.dof.aperture_fstop=11.0
    rot=V((1.16,-.94,.498)).to_track_quat('Z','Y').to_matrix()
    v=local_clouds()[0]@np.asarray(A.matrix_world.to_3x3()).T@np.asarray(rot)
    center=(v.min(0)+v.max(0))*.5;dist=41.
    for i in range(18):
        p=(v[:,:2]-center[:2])/(dist+center[2]-v[:,2:3])*58/36
        center[:2]+=(p.min(0)+p.max(0))*.5*dist*36/58
        dist*=max(np.ptp(p,axis=0)/np.array([.925,.86*.5625]))
    cam.location=A.matrix_world.translation+rot@V(center+[0.,0.,dist]);cam.rotation_euler=rot.to_euler()
    cam.data.dof.focus_distance=dist+center[2]-3.0
    # Camera tracks the aircraft during exposure to keep the livery sharp and allow rotor blur.
    cam.parent=A;cam.matrix_parent_inverse=A.matrix_world.inverted()
    return cam

def render(i):
    from render_angles_r19 import configure_cycles_gpu,setup_format
    name,rig,f,shutter=SHOTS[i-1];is19=src==SUN;info=read(TMP/'build.json')
    if is19:
        assert install()==info
    assert geometry_hash([o for o in O[B].children_recursive if o.name.startswith(B)])==info['geometry']
    for t in S.timeline_markers:t.camera=None
    S.frame_set(f);C.view_layer.update();cam=beauty() if rig=='beauty' else O[r21.CAM[rig] if rig=='S05' else ANGLE_TABLE[rig[1:]][1]]
    S.camera=cam;r=S.render;cy=S.cycles;backend,gpus=configure_cycles_gpu(S)
    assert backend=='CUDA' and len(gpus)==1 and '2070 SUPER' in gpus[0]
    activeGPU=[d.name for d in C.preferences.addons['cycles'].preferences.devices if d.use];assert len(activeGPU)==1 and '2070 SUPER' in activeGPU[0]
    grids=r21.grids();r.resolution_x=1024;r.resolution_y=576;r.resolution_percentage=100;r.use_motion_blur=True;r.motion_blur_shutter=shutter
    cy.samples=16;cy.use_adaptive_sampling=False;cy.use_denoising=True;cy.denoiser='OPENIMAGEDENOISE'
    cy.denoising_input_passes=next(k.identifier for k in cy.bl_rna.properties['denoising_input_passes'].enum_items if 'ALBEDO' in k.identifier and 'NORMAL' in k.identifier)
    cy.use_auto_tile=True;cy.tile_size=512;setup_format(S,'PNG8')
    curtains=[o for o in S.objects if o.name.startswith(('R20 / Pelting','R21 / Pelting'))];assert len(curtains)==(0 if is19 else 18)
    look={};lens=cam.data
    if not is19 and rig!='M06':D.collections['R21 / OTS Foreground Ridge'].hide_render=True
    for o in curtains:
        for k in ('hide_viewport','hide_render'):
            o.driver_remove(k);setattr(o,k,o.parent!=cam)
    if i==4:
        seq=[]
        for frame in range(536,562):
            S.frame_set(frame);w=1-r21.ease((frame-538)/21);seq.append((frame,lens.lens*(1+.21*w),-.211*w))
        lens.driver_remove('lens')
        for frame,mm,sx in seq:
            lens.lens=mm;lens.shift_x=sx
            for k in ('lens','shift_x'):lens.keyframe_insert(k,frame=frame)
        look['gate_return']=559
    if rig=='S05':
        for frame in range(438,463,2):
            lens.shift_y=.094*r21.ease((frame-438)/24);lens.keyframe_insert('shift_y',frame=frame)
        look['ice_transmission']={}
        for o in curtains:
            if o.parent!=cam:continue
            tree=o.active_material.node_tree;t=tree.nodes['R20_Feathered flake'].inputs[0]
            gain=.34 if o.name.endswith('/ Near') else .47;n=tree.nodes.new('ShaderNodeMath');n.operation='MULTIPLY';n.inputs[1].default_value=gain
            tree.links.new(t.links[0].from_socket,n.inputs[0]);tree.links.new(n.outputs[0],t);look['ice_transmission'][o.name]=gain
    S.frame_set(f);C.view_layer.update();active=[o.name for o in curtains if not o.hide_render]
    assert len(active)==(0 if is19 or rig=='beauty' else 2) and S.camera==cam
    optics=dict(camera=cam.name,lens=lens.lens,shift=[lens.shift_x,lens.shift_y],dof=lens.dof.use_dof,fstop=lens.dof.aperture_fstop,focus_distance=lens.dof.focus_distance,matrix_world=mat(cam.matrix_world))
    if rig!='beauty':
        ref=read(next((BASE/'storyboard_r21_1k').glob(name.split('_atlas_b')[0]+'*.json')))['camera']
        for k in ('lens','shift','fstop','matrix_world','focus_distance'):assert np.allclose(optics[k],ref[k],atol=.0001),(k,optics[k],ref[k])
    else:look['temporary']=True;look['pelting']='No camera-locked sheets. Full volume and scene snow.'
    png=OUT/(name+'.png');r.filepath=str(png)
    settings=dict(engine=r.engine,backend=backend,devices=activeGPU,denoiser=cy.denoiser,tile=cy.tile_size,samples=cy.samples,adaptive=cy.use_adaptive_sampling,motion_blur=r.use_motion_blur,shutter=r.motion_blur_shutter,vdb=len(grids),disconnected=['Foehn','Front'],size=[r.resolution_x,r.resolution_y],look=S.view_settings.look,exposure=S.view_settings.exposure)
    meta=dict(stem=name,frame=f,source=str(src),asset=info['geometry'],settings=settings,camera=optics,pelting=active,adjustments=look,r19_memory_only=is19,version=bpy.app.version_string)
    print('SHOT',meta,flush=True);t=time.perf_counter()
    assert bpy.ops.render.render(write_still=True)=={'FINISHED'}
    assert S.camera==cam and S.frame_current==f and Path(D.filepath)==src
    meta['render_seconds']=round(time.perf_counter()-t,3);write(TMP/(name+'.json'),meta)

def post(i):
    from PIL import Image,ImageStat
    name=SHOTS[i-1][0];row=read(TMP/(name+'.json'));png=OUT/(name+'.png');jpg=png.with_suffix('.jpg')
    with Image.open(png) as im:
        im.load();assert im.size==(1024,576) and im.mode=='RGB' and png.read_bytes()[24]==8
        im.save(jpg,quality=95,subsampling=0);luma=im.convert('L');st=ImageStat.Stat(luma);hist=luma.histogram()
        row['metrics']=dict(luma_mean=st.mean[0],luma_std=st.stddev[0],rgb_mean=ImageStat.Stat(im).mean,black=hist[0],white=hist[-1]);assert st.stddev[0]>6
    with Image.open(jpg) as im:im.load();assert im.size==(1024,576) and im.format=='JPEG'
    row.update(png=digest(png),jpg=digest(jpg),png_depth=8,jpg_quality=95)
    write(png.with_suffix('.json'),row)
# Named obstacles are measured on the evaluated instance geometry, including instanced profiles.
CATEGORIES={'29':'quay','30':'trestle','31':'trestle','43':'trestle','46':'bay','52':'gantry','58':'approach hardware','60':'gate','61':'service gantry','62':'crane','63':'hauler','65':'floor hardware'}
def obstacles():
    dg=C.evaluated_depsgraph_get();owners={o:c.name for c in D.collections if c.name[:2] in CATEGORIES for o in c.objects if not o.hide_render and o.type not in ('LIGHT','VOLUME','EMPTY')}
    names=[];bounds=[];groups=[];base={};offset={};instances=0
    for it in dg.object_instances:
        ev=it.object;owner=it.parent.original if it.is_instance else ev.original
        if owner not in owners or ev.type not in ('MESH','CURVE','FONT'):continue
        col=owners[owner];group=CATEGORIES[col[:2]];m=np.array(it.matrix_world)
        if (np.abs(m[:3,3]-[-100.,-384.,85.])>[1000,1000,500]).any():continue
        pts=xform(np.array(ev.bound_box),m);lo=pts.min(0);hi=pts.max(0)
        if (lo> [220,-185,235]).any() or (hi<[-950,-585,-75]).any():continue
        if ev.type=='MESH' and len(ev.data.vertices)==0:continue
        if not it.is_instance and ev.type=='MESH' and len(ev.data.vertices) and not len(ev.data.polygons):continue
        if owner not in base:base[owner]=np.array(owner.matrix_world)
        if owner.animation_data or owner.parent or owner.constraints:offset.setdefault(owner,[]).append(len(names))
        names.append([col,owner.name,ev.name]);groups.append(group);bounds.append([lo,hi]);instances+=int(it.is_instance)
    print('OBSTACLES',collections.Counter(groups),len(offset),instances,flush=True)
    a=np.array(bounds);ids={g:np.where(np.array(groups)==g)[0] for g in sorted(set(groups))}
    assert all(n in ids for n in ['trestle','gate','crane','gantry','service gantry'])
    # Keep the operating envelope of moving hoists in their parent frame. Transform all eight corners if the parent moves.
    bits=np.array([[i&1,(i>>1)&1,(i>>2)&1] for i in range(8)],dtype=bool)
    dynamic=[(o,np.array(l),np.where(bits,a[l,1,None,:],a[l,0,None,:]),np.linalg.inv(base[o])) for o,l in offset.items()]
    def distances(lo,hi):
        for owner,l,corners,inv in dynamic:
            if np.array_equal(np.array(owner.matrix_world),base[owner]):a[l]=bounds_arr[l];continue
            world=xform(corners,np.array(owner.matrix_world)@inv);a[l,0]=world.min(1);a[l,1]=world.max(1)
        d=np.maximum(np.maximum(a[:,0]-hi,lo-a[:,1]),0);d2=(d*d).sum(1);result={}
        for g,j in ids.items():
            i=int(j[d2[j].argmin()]);result[g]=(round(math.sqrt(d2[i]),6),i)
        return result
    bounds_arr=a.copy()
    return distances,names,{k:len(v) for k,v in ids.items()},len(dynamic),instances


def rotor_audit():
    evidence={};dg=C.evaluated_depsgraph_get()
    for s in (-1,1):
        hub=O[B+' / Rotor '+str(s)];old=O[hub['source']];ad=hub.animation_data
        assert ad.action==old.animation_data.action and ad.action_slot==old.animation_data.action_slot
        moving=[o for o in hub.children if part(o)=='Variable pitch fan'];assert len(moving)==13
        assert len([o for o in hub.children if part(o)=='Parabolic spinner'])==1
        assert all(o.cycles.use_motion_blur and o.cycles.motion_steps==4 for o in moving)
        cowl=next(o for o in O[B].children if part(o)=='Rolled annular cowl' and o.data.vertices[0].co.y*s>0)
        tips=np.vstack([points(o.evaluated_get(dg)) for o in moving]);radius=float(np.linalg.norm(tips[:,:2],axis=1).max())
        throat=cowl['bore_m']*.5*cos(pi/160);gap=(throat-radius)*.70
        stator=np.vstack([points(o.evaluated_get(dg)) for o in O[B].children if part(o)=='Stator' and o.data.vertices[0].co.y*s>0])
        local=xform(stator,hub.matrix_basis.inverted());stator_gap=float((tips[:,2].min()-local[:,2].max())*.7)
        assert gap>.07 and stator_gap>0
        sample={};turns=[];exposures=[];fps=S.render.fps/S.render.fps_base
        for f in (437,438,439,564,565,566):
            S.frame_set(f);C.view_layer.update();m=hub.matrix_world
            assert np.allclose(np.array(m),np.array(old.matrix_world),atol=1e-5)
            local=A.matrix_world.inverted()@m
            sample[f]=dict(angle=hub.rotation_euler.z,source_angle=old.rotation_euler.z,axis=vec(local.col[2].xyz.normalized()),origin=vec(local.translation),blade_tip_world=vec(m@V(tips[-1])))
            if f-1 in sample:
                d=sample[f]['angle']-sample[f-1]['angle'];assert abs(d-s*1.13)<.00015
                turns.append(dict(frames=[f-1,f],rad_per_frame=d,deg_per_frame=math.degrees(d),rpm=d*fps*60/(2*pi)))
        for f,dt in [(438,.34),(565,.28)]:
            angles=[]
            for off in (-dt/2,dt/2):
                x=f+off;S.frame_set(int(x),subframe=x-int(x));angles.append(hub.rotation_euler.z)
            sweep=math.degrees(angles[1]-angles[0]);assert abs(sweep)>17
            exposures.append(dict(frame=f,shutter=dt,sweep_degrees=sweep))
        evidence[str(s)]=dict(source=old.name,action=action(old),shared_slot=True,blade_count=len(moving),spin_axis='tilted local Z',motion_steps=4,blade_tip_gap_m=gap,stator_gap_m=stator_gap,samples=sample,intervals=turns,exposures=exposures)
    return evidence

def measure():
    S.frame_set(666);C.view_layer.update();fixed,moving=local_clouds();lookup,names,counts,parents,instances=obstacles()
    # Verify signed distances only when overlapping a bounded plane. Keep non-negative
    # 3D distances to each finite face over the entire route, including the approach.
    x0,x1=-64.9775,-4.9105;y0,y1=-411.,-357.;z0,z1=72.5,90.5
    surfaces={'floor':([x0,y0,z0],[x1,y1,z0]),'ceiling':([x0,y0,z1],[x1,y1,z1]),'south_wall':([x0,y0,z0],[x1,y0,z1]),'north_wall':([x0,y1,z0],[x1,y1,z1]),'back_wall':([x1,y0,z0],[x1,y1,z1]),'lintel':([x0,y0,z1],[x0,y1,200.])}
    records=[];minima={};entry=[];viol=[];tim=time.monotonic()
    flo=fixed.min(0);fhi=fixed.max(0)
    for f in range(1,721):
        S.frame_set(f);w=np.array(A.matrix_world);assert np.allclose(w,np.array(O[B].matrix_world),atol=1.e-6)
        if np.array_equal(w[:3,:3],np.eye(3)*w[0,0]):lo=flo*w[0,0]+w[:3,3];hi=fhi*w[0,0]+w[:3,3]
        else:
            P=xform(fixed,w);lo=P.min(0);hi=P.max(0)
        for n,v in moving.items():
            hub=O[n];old=O[hub['source']];assert hub.rotation_euler.z==old.rotation_euler.z and np.allclose(np.array(hub.matrix_world),np.array(old.matrix_world),atol=.00001)
            p=xform(v,hub.matrix_world);lo=np.minimum(lo,p.min(0));hi=np.maximum(hi,p.max(0))
        dist=lookup(lo,hi)
        for k,(a,b) in surfaces.items():dist[k]=(round(float(np.linalg.norm(np.maximum(0,np.maximum(a-hi,lo-b)))),6),None)
        if hi[0]>=x0:
            assert min(lo[1]-y0,y1-hi[1],lo[2]-z0,z1-hi[2],x1-hi[0])>0
            entry.append(f)
        for k,(d,j) in dist.items():
            if d<=0:viol.append([f,k,j])
            if k not in minima or d<minima[k]['m']:minima[k]=dict(frame=f,m=d,obstacle=names[j] if j is not None else k)
        records.append(dict(frame=f,world_min=vec(lo),world_max=vec(hi),clearance_m={k:v[0] for k,v in dist.items()}))
        if f%90==0:print('ROUTE',f,round(time.monotonic()-tim,2),'overlap',len(viol),flush=True)
    report=dict(method='Evaluated mesh vertices, including both moving rotors, projecting all axes in world metres each frame. Euclidean separation of aircraft AABB from finite B07 surfaces and evaluated instance AABBs. Moving parent boxes follow parent matrices. Conservative lower bounds, no skin-to-skin approximation needed where positive.',planes=surfaces,frames=records,first_overlap_with_door_x=entry[0],minimums=minima,objects_per_group=counts,moving_parents=parents,instances=instances,intersections=viol,seconds=round(time.monotonic()-tim,3))
    write(TMP/'route.json',report);print('MINIMA',minima,'issues',viol[:10],flush=True);assert not viol

def check():
    data=read(TMP/'build.json');before=read(TMP/'before.json');after=json.loads(json.dumps(invariants()))
    write(TMP/'after.json',after);assert before==after,[k for k in before if before[k]!=after[k]]
    assert O[B].parent==A and O[B].matrix_basis==I and O[B].matrix_parent_inverse==I and not O.get('Atlas_Clay_BSlim')
    assert all(O[n].hide_render and O[n].hide_viewport for n in data['hidden'])
    members=list(D.collections[COL].all_objects);assert len(members)==812 and all(not o.hide_render for o in members)
    assert geometry_hash([o for o in members if o.name.startswith(B)])==data['geometry']
    usage=collections.Counter();slots=collections.defaultdict(list)
    for o in members:
        if o.type!='MESH':continue
        for f in o.data.polygons:
            n=o.data.materials[f.material_index].name;usage[n]+=1
            assert n.startswith(PFX)
            if n.endswith('Rescue Orange'):slots[part(o)].append(f.index)
    assert set(usage)==set(data['materials']);assert all(k in slots for k in ('Rolled annular cowl','Raked outer plane','Swept stabiliser','Ventral skeg','Structural flange'))
    materials=[]
    for n in data['materials']:
        m=D.materials[n];nodes=m.node_tree.nodes
        ao=[(q.inputs['Distance'].default_value,q.samples) for q in nodes if q.type=='AMBIENT_OCCLUSION']
        if ao:assert all(abs(d-1.10)<.00001 and k==8 for d,k in ao)
        materials.append(dict(name=n,faces=usage[n],users=m.users,base_linear=vec(m.diffuse_color[:3]),metal=m.metallic,nominal_roughness=m.roughness,nodes=len(nodes),ao=ao))
    write(TMP/'materials.json',dict(materials=materials,orange_polygons={k:len(a) for k,a in slots.items()}))
    write(TMP/'rotors.json',rotor_audit());measure()

# This independent reopen compares the unmodified part count after all bevels.
def evaluated_mesh_inventory():
    dg=C.evaluated_depsgraph_get();v=f=count=0
    for o in O[B].children_recursive:
        if not (o.type=='MESH' and o.name.startswith(B)):continue
        d=o.evaluated_get(dg).data;count+=1;v+=len(d.vertices);f+=len(d.polygons)
    study=read(BASE/'atlas_clay_compare/clay_compare_report.json')['models'][B]
    observed=dict(mesh_objects=count,vertices=v,faces=f)
    assert observed=={k:study[k] for k in observed},observed
    assert len([o for o in O[B].children if 'contact_center' in o])==3
    assert len([o for o in O[B].children if part(o)=='Laminated glass'])==8
    assert all(not x.name.startswith('Atlas_Clay_BSlim') for x in O)
    orig=set(read(TMP/'build.json')['materials']);members=set(D.collections[COL].all_objects)
    assert not [o for o in O if o not in members and any(m.material and m.material.name in orig for m in o.material_slots)]
    assert all(o.parent in members or o==O[B] for o in members)
    assert not [o.name for o in A.children_recursive if o not in members and o.type in ('MESH','CURVE','FONT') and not o.name.startswith('Atlas_R18_') and not (o.hide_render and o.hide_viewport)]
    details={}
    for m in orig:
        graph=D.materials[m].node_tree;bs=next(n for n in graph.nodes if n.type=='BSDF_PRINCIPLED')
        details[m]={i.name:('linked' if i.is_linked else float(i.default_value)) for i in bs.inputs if i.name in ['Roughness','IOR','Coat Weight','Metallic','Emission Strength']}
    ice=O['Atlas B / Wind packed snow'];assert ice.parent==O[B]
    snow=points(ice.evaluated_get(dg));margin={}
    for sign in [-1,1]:
        hub=O[B+' / Rotor '+str(sign)]
        local=xform(snow,hub.matrix_basis.inverted());r=np.linalg.norm(local[:,:2],axis=1)
        margin[str(sign)]=round(.7*(float(r.min())-hub['sweep_radius_m']),6)
        assert margin[str(sign)]>.06,margin
    tri=ice.data;tri.calc_loop_triangles()
    aspect=np.array([p.area*max(p.normal.z,0.) for p in tri.polygons]);area=float(aspect.sum()*.49)
    matsig=signature(sorted((o.name,[(s.material.name if s.material else '') for s in o.material_slots],[p.material_index for p in o.data.polygons]) for o in members if o.type=='MESH'))
    write(TMP/'evaluation.json',dict(snow_projected_area_m2=round(area,4),snow_to_rotor_radial_clearance_m=margin,evaluated_study_match=observed,material_slot_signature=matsig,material_users_outside_variant=0,principled=details,glass_panes=8,skis=3))

def finish():
    before=read(TMP/'before.json');after=read(TMP/'after.json');assert before==after
    info=read(TMP/'build.json');route=read(TMP/'route.json');assert len(route['frames'])==720 and not route['intersections']
    assert [r['frame'] for r in route['frames']]==list(range(1,721))
    images=[];frames=set()
    workers=[read(path) for path in sorted(TMP.glob('*_pid.json'))]
    assert all(t['exited'] and t['exit_code']==0 for t in workers)
    for i,(stem,rig,f,shutter) in enumerate(SHOTS,1):
        path=OUT/(stem+'.json');row=read(path);s=row['settings'];assert row['asset']==info['geometry']
        assert row['frame']==f and Path(row['source'])==(SUN if i==6 else DST) and row['r19_memory_only']==(i==6)
        assert abs(shutter-s['shutter'])<.00001 and s['motion_blur'] and s['vdb']==17 and s['size']==[1024,576]
        assert s['devices']==['NVIDIA GeForce RTX 2070 SUPER'] and s['tile']==512 and s['samples']==16 and s['backend']=='CUDA' and s['denoiser']=='OPENIMAGEDENOISE'
        for fmt in ('png','jpg'):
            assert row[fmt]==digest(OUT/(stem+'.'+fmt))
        assert row['png']['mtime_ns']>DST.stat().st_mtime_ns
        frames.add(row['png']['sha256']);images.append(dict(row,metadata=str(path)))
    assert len(frames)==8
    # The field mask includes overhang cells rejected at projection time.
    # Store that measurement separately from final triangulated area.
    info['snow']['candidate_mask_area_m2']=info['snow'].pop('projected_area_m2')
    info['snow']['projected_area_m2']=read(TMP/'evaluation.json')['snow_projected_area_m2']
    protect(True)
    record=dict(title='AX 218 • R21.2 • Polar Slate / original B',source=str(SRC),workshop=str(CLAY),concept=digest(CONCEPT),output=digest(DST),script=digest(SCRIPT),
       save=dict(compressed=True,relative_remap=False,copy=True,save_version=0),before=before,reopened=True,after_reopen=after,all_invariants_equal=True,
       atlas_action_sha256=before['atlas']['sha256'],variant=info,evaluation=read(TMP/'evaluation.json'),hidden_legacy_mesh_curve_count=len(info['hidden']),hidden_wheel_components=sum(k.startswith('Atlas_Gear_R17_') for k in info['hidden']),
       shading=read(TMP/'materials.json'),surface_parameters=dict(wind=[.741797,-.670625,0],slate_roughness=[.26,.58],orange_roughness=[.44,.60],frost_roughness=[.78,.90],canopy_roughness=[.07,.11],canopy_emission_max=.041),
       rotors=read(TMP/'rotors.json'),clearance_720_frames=route,images=images,total_render_seconds=round(sum(im['render_seconds'] for im in images),3),
       review=read(TMP/'review.json') if (TMP/'review.json').exists() else None,protected_file=str(GUARD),protected_unchanged=13,workers=workers,active_job_workers=0)
    write(AUDIT,record)
    assert TMP.resolve()==ROOT/'.tmp_atlas_b' and not TMP.is_junction() and not TMP.is_symlink() and (TMP/'route.json').exists()
    shutil.rmtree(TMP);assert not TMP.exists();record['temporary_directory_removed']=True;write(AUDIT,record)
    print('Verified',record['total_render_seconds'],len(images),record['protected_unchanged'],flush=True)

def main():
    if '--' in sys.argv:
        if stage=='build':build()
        elif stage=='check':check();evaluated_mesh_inventory()
        elif stage=='evaluation':evaluated_mesh_inventory()
        elif stage=='render':render(idx)
        return
    job=sys.argv[1] if len(sys.argv)>1 else 'help'
    if job=='help':print(__doc__);return
    assert job in ('start','build','render','check','evaluation','finish','all')
    environment()
    if job in ('start','all','build'):protect()
    if job in ('check','render','evaluation') and AUDIT.exists() and not (TMP/'build.json').exists():
        old=read(AUDIT);assert digest(DST)==old['output']
        saved=old['variant'];saved['snow']['projected_area_m2']=saved['snow'].pop('candidate_mask_area_m2')
        write(TMP/'build.json',saved);write(TMP/'before.json',old['before'])
    if job in ('build','all'):
        if DST.exists():raise FileExistsError('Existing R21.2 project retained. Choose check or render for the saved build.')
        launch('build',SRC)
    if job in ('check','all'):launch('check',DST)
    if job=='evaluation':launch('evaluation',DST)
    if job in ('render','all'):
        selection=list(map(int,sys.argv[2].split(','))) if len(sys.argv)>2 else [7,2,3,1,4,5,6,8]
        assert all(1<=i<=8 for i in selection)
        for i in selection:launch('render',SUN if i==6 else DST,i);post(i)
    if job in ('finish','all'):finish()
if __name__=='__main__':main()

