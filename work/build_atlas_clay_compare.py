"""AX 218 | python -B work/build_atlas_clay_compare.py all
Serial Blender sessions. R21 is opened only for measurement and in-memory rendering.
Stages: start, probe, build, studio, insert, check, finish. Optional comma-separated view IDs for studio or insert.
Requires local Blender 5.3.1, Windows Microsoft YaHei, Consolas and Python 3.12+ with Pillow.
"""
import os,sys,json,math,time,hashlib,shutil,subprocess
from pathlib import Path
from math import sin,cos,pi,radians,sqrt,atan2
ROOT=Path('D:/alpine-mega-arch')
BASE=ROOT/'outputs/Alpine_Transit_30s'
TMP=ROOT/'.tmp'
OUT=BASE/'atlas_clay_compare'
EXE=Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
SRC=BASE/'MX_assets_r21_storyboard.blend'
DST=BASE/'MX_atlas_clay_compare.blend'
GUARD=OUT/'clay_protected.json'
REPORT=OUT/'clay_compare_report.json'
SCRIPT=ROOT/'work/build_atlas_clay_compare.py'
STEMS=['01_compare_front_34','02_compare_rear_34','03_compare_side_ortho','04_compare_top_ortho','05_hangar_m05_f565_B','06_hangar_m05_f565_BSlim','07_nacelle_s05_f438_B','08_nacelle_s05_f438_BSlim']

def read(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,x):
    assert p.resolve().is_relative_to(ROOT) and not p.is_symlink() and p.suffix=='.json'
    p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def protected():
    names='16 17_p0fix 18_atmo_turb 18_2_clouds 18_3_clouds_scale 19_step3_mats_cables 19_step4_lights 19_final 20_blizzard 21_storyboard'.split()
    paths=[BASE/f'MX_assets_r{v}.blend' for v in names]+[ROOT/'work'/f'render_angles_r{v}.py' for v in [17,19]]
    return {str(p):dict(sha256=digest(p),bytes=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns) for p in paths}
def plates(pick):
    # Assemble unscaled Cycles subframes, using their common camera. No pixel retouching.
    from PIL import Image, ImageDraw, ImageFont, ImageStat
    def font(name,size):return ImageFont.truetype('C:/Windows/Fonts/'+name,size)
    bold=font('msyhbd.ttc',20);regular=font('msyh.ttc',14);mono=font('consolab.ttf',14);small=font('consola.ttf',13)
    ink=(35,45,56);sub=(47,58,71);line=(101,111,121)
    models=list(read(TMP/'models.json').values())
    for i in pick:
        stem=STEMS[i-1];path=OUT/(stem+'.png');meta=read(TMP/f'image_{i}.json')
        assert meta['stem']==stem
        if i<=4:
            page=Image.new('RGB',(1024,576));draw=ImageDraw.Draw(page)
            for k,lab in enumerate(['原版 B','B-Slim']):
                with Image.open(TMP/f'panel_{i}_{k}.png') as src:
                    assert src.size==((1024,288) if i==3 else (512,576))
                    x,y=(0,288*k) if i==3 else (512*k,0);page.paste(src,(x,y))
                model=models[k];body_height=model['pressure_shell_m']['size'][2]
                draw.text((x+26,y+26),'AX 218',font=mono,fill=sub,anchor='lt')
                draw.text((x+25,y+52),lab,font=bold,fill=ink,anchor='lt')
                if i==3:
                    draw.text((x+26,y+203),'机身纵厚',font=regular,fill=sub,anchor='lt')
                    draw.text((x+26,y+229),f'{body_height*.70:.3f} m',font=mono,fill=ink,anchor='lt')
                    draw.text((994,y+26),'正侧视',font=regular,fill=ink,anchor='rt')
                    draw.text((994,y+52),'ORTHO',font=small,fill=sub,anchor='rt')
                    draw.line((26,y+264,164,y+264),fill=line);draw.line((860,y+264,994,y+264),fill=line)
                    draw.line((884,y+259,884,y+269),fill=line);draw.line((994,y+259,994,y+269),fill=line)
                    draw.text((994,y+235),'3 m',font=small,fill=sub,anchor='rt')
                else:
                    angle={1:'前 3/4',2:'后 3/4',4:'正俯视'}[i]
                    draw.text((x+486,26),angle,font=regular,fill=ink,anchor='rt')
                    draw.text((x+486,52),'50 mm' if i<3 else 'ORTHO',font=small,fill=sub,anchor='rt')
                    label={1:'外凸进气罩' if k==0 else '贴体凹陷进气口',2:'装甲整流罩' if k==0 else '外露减震支柱',4:'涵道壁厚'}[i]
                    value={1:f'机身纵厚  {body_height*.7:.3f} m',2:'涵道高度  %.3f m'%(model['duct']['height']*.7),4:f"{model['duct']['wall']*.7:.3f} m"}[i]
                    draw.line((x+26,512,x+486,512),fill=line)
                    draw.text((x+26,531),label,font=regular,fill=ink,anchor='lt')
                    draw.text((x+486,531),value,font=regular,fill=ink,anchor='rt')
            if i==3:draw.line((0,287,1023,287),fill=line)
            else:draw.line((511,0,511,575),fill=line)
            page.save(path,compress_level=5)
        else:shutil.copyfile(TMP/f'panel_{i}_0.png',path)
        jpg=path.with_suffix('.jpg')
        with Image.open(path) as img:
            assert img.mode=='RGB' and img.size==(1024,576) and img.format=='PNG' and ImageStat.Stat(img).stddev[0]>10
            img.save(jpg,quality=95,subsampling=0)
        with Image.open(jpg) as img:
            img.load();assert img.mode=='RGB' and img.size==(1024,576) and img.format=='JPEG'
        assert path.read_bytes()[24]==8
        for p in (path,jpg):meta[p.suffix[1:]]=dict(path=str(p),bytes=p.stat().st_size,sha256=digest(p))
        save(TMP/f'result_{i}.json',meta)

def gear_plate():
    from PIL import Image,ImageDraw,ImageFont
    frame=Image.new('RGB',(1024,800));draw=ImageDraw.Draw(frame)
    font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',18)
    note=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',14)
    target=OUT/'gear_detail'/'polar_skis.png';target.parent.mkdir(exist_ok=True)
    for k,version in enumerate(['原版 B','B-Slim']):
        with Image.open(TMP/f'gearcheck_{k}.png') as im:
            assert im.size==(1024,480);frame.paste(im.crop((0,0,1024,400)),(0,400*k))
        draw.text((24,400*k+372),version,font=font,fill=(30,40,53),anchor='lm')
        draw.text((999,400*k+372),'前置单橇   /   左右主橇',font=note,fill=(36,47,62),anchor='rm')
    draw.line((0,399,1023,399),fill=(90,102,114));frame.save(target)
    return dict(path=str(target),bytes=target.stat().st_size,sha256=digest(target),seconds=read(TMP/'gear.json')['seconds'],caption='Unscaled detail crops from two matched low-angle renders. Separate from the eight requested views.')

def finish():
    plates(range(1,9));low=gear_plate()
    meta=[read(TMP/f'result_{i}.json') for i in range(1,9)];sk=read(TMP/'skeleton.json');models=read(TMP/'models.json');b,slim=models.values()
    for index in [4,6]:
        a,c=meta[index:index+2]
        for attr in ('camera','camera_matrix','lens_mm','frame','shift','fstop','focus_distance','focus_object','dof','light_rig','source_matrix','attached_matrix'):
            assert a[attr]==c[attr],attr
        assert a['source_matrix']==sk['frames'][str(a['frame'])]['matrix'] and a['attached_matrix']==a['source_matrix']
    for k in ('centers','axis','bore','evaluated_radius'):assert b['duct'][k]==slim['duct'][k]
    assert [r['center'] for r in b['skis']]==[r['center'] for r in slim['skis']]
    assert all(abs(s['evaluated_box']['min'][2]-sk['gear_R17']['min'][2])<.00001 for v in models.values() for s in v['skis'])
    pct=lambda v,base:round(100*(1-v/base),5)
    bh,sh=[m['pressure_shell_m']['size'][2] for m in models.values()]
    ratio=dict(pressure_shell_reduction_percent=pct(sh,bh),dorsal_reduction_percent=14,ventral_reduction_percent=22,
               forebody_extension_percent=9,rear_waist_reduction_percent=12,
               wall_reduction_percent=pct(slim['duct']['wall'],b['duct']['wall']),height_reduction_percent=pct(slim['duct']['height'],b['duct']['height']))
    assert 15<=ratio['pressure_shell_reduction_percent']<=20
    assert all(22<=ratio[k]<=28 for k in ['wall_reduction_percent','height_reduction_percent'])
    assert all(r['device']=='NVIDIA GeForce RTX 2070 SUPER' for r in meta)
    report=dict(title='AX 218 | Atlas dual clay study',source=sk,models=models,dimensions='Lengths are metres. XYZ = length / span / height. Studio captions use installed dimensions at scale 0.70.',
        comparison=ratio,installed_shell_thickness_m=[round(bh*.7,6),round(sh*.7,6)],
        rig_notes=['Atlas +X, unchanged local reference. Both workshop roots have a removable display translation only. Parent with identity basis under Atlas.',
                   'Blades use the evaluated fillet radius of the R21 rotor. The unmodified control cage has a slightly larger swept radius.',
                   'Skis match the 68 R17 parts. The legacy procedural tread sits 0.303 m below these parts in Atlas space.',
                   'Frame 592 is airborne. No world-space descent or animation edit was introduced.',
                   'Three independent articulated skis. A central front ski and two main skis beneath the shoulders share the same support triangle in both variants.',
                   'The turbine rings stay at the measured 34 degree tilt. Both have complete outer winglets, widening the original 32 m local span.',
                   'S05 is a tight shot by design. The far duct and outer tip are outside the native camera gate. No zoom, reframe or lens substitution.',
                   'Clearances are analytical distances to the stated B07 planes for the two requested frames, not a 720-frame collision test.'],
        workshop=dict(path=str(DST),bytes=DST.stat().st_size,sha256=digest(DST),compressed=True,copy=True,save_version=0),
        script=dict(path=str(SCRIPT),sha256=digest(SCRIPT)),
        renderer=dict(engine='Cycles',version='5.3.1',backend='CUDA',gpu_count=1,samples=24,adaptive_sampling=False,tile=512,denoise='OPENIMAGEDENOISE',resolution=[1024,576],png_depth=8,jpeg_quality=95,motion_blur=False,
                      composition='Native 512x576 matched half frames, or 1024x288 in side view. M05/S05 are full native 1024x576.',
                      ao_distance_m=1.8,ao_samples=8,wire_px=.45,wire_weight=.045,architecture_camera_bounce=.113),
        auxiliary_gear_detail=low,images=meta,total_render_seconds=round(sum(r['seconds'] for r in meta),4),protection_file=str(GUARD))
    assert not any(p.is_symlink() for p in [DST,SCRIPT,OUT,GUARD,REPORT])
    guard=read(GUARD);guard['after']=protected();guard['count']=len(guard['before']);guard['unchanged']=guard['before']==guard['after']
    save(GUARD,guard);assert guard['count']==12 and guard['unchanged']
    # Count actual live workers only after the serial Blender processes have returned.
    # Other Blender jobs may run on the same workstation. Never interfere with them.
    status=subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command',
        "Get-CimInstance Win32_Process -Filter \"Name='blender.exe'\" | ForEach-Object { if ($_.CommandLine -like '*build_atlas_clay_compare.py*') { 'CLAY' } else { 'OTHER' } }"],creationflags=subprocess.CREATE_NO_WINDOW).decode('ascii')
    assert 'CLAY' not in status,status
    report['process_check']=dict(workshop_processes=0,unrelated_blender_jobs=status.count('OTHER'))
    assert TMP.resolve()==ROOT/'.tmp' and not TMP.is_symlink() and not TMP.is_junction() and (TMP/'skeleton.json').is_file()
    save(REPORT,report)
    shutil.rmtree(TMP);assert not TMP.exists()
    report.update(cleanup={'temporary_folder_removed':True,'blender_processes_for_this_job':0},protected_unchanged=12);save(REPORT,report)
    print('VERIFIED',ratio,len(meta),guard['unchanged'],not TMP.exists(),flush=True)

def host():
    assert ROOT.resolve()==ROOT and Path(__file__).resolve()==SCRIPT and TMP.resolve()==TMP and not TMP.is_symlink() and not TMP.is_junction()
    os.chdir(ROOT)
    OUT.mkdir(exist_ok=True)
    assert OUT.resolve()==OUT
    stage=sys.argv[1] if len(sys.argv)>1 else 'all'
    if stage in ['start','all']:
        if GUARD.exists():assert read(GUARD)['before']==protected()
        else:save(GUARD,dict(before=protected(),time_unit='Unix UTC nanoseconds'))
        print('12 baseline fingerprints recorded.',flush=True)
    assert len(read(GUARD)['before'])==12
    if stage=='all' and TMP.exists() and any(TMP.iterdir()):raise RuntimeError('Reserved temporary directory is occupied')
    TMP.mkdir(exist_ok=True)
    for k in 'TEMP TMP TMPDIR USERPROFILE HOME APPDATA LOCALAPPDATA XDG_CACHE_HOME BLENDER_USER_RESOURCES BLENDER_USER_CONFIG BLENDER_USER_DATAFILES BLENDER_USER_SCRIPTS BLENDER_USER_EXTENSIONS CUDA_CACHE_PATH OPTIX_CACHE_PATH OIIO_CACHE_PATH'.split():
        p=TMP if k in ('TEMP','TMP','TMPDIR') else TMP/k.lower()
        p.mkdir(exist_ok=True)
        os.environ[k]=str(p)
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    for j in (['probe','build','studio','insert','check','finish'] if stage=='all' else [stage]):
        if j=='start':continue
        if j=='gear':gear_plate();continue
        if j=='plates':
            plates([int(v) for v in sys.argv[2].split(',')] if len(sys.argv)>2 else range(1,9))
            continue
        if j=='finish':
            finish()
            continue
        assert j in ['probe','build','studio','insert','check']
        args=[str(EXE),'-b','--factory-startup','--offline-mode','--disable-autoexec','--python-exit-code','9']
        if j in ('probe','insert'):args.append(str(SRC))
        if j in ('studio','check'):args.append(str(DST))
        args+=['-P',str(SCRIPT),'--',j]+sys.argv[2:]
        with (TMP/(j+'.log')).open('wb') as f:
            proc=subprocess.Popen(args,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            rc=proc.wait()
            save(TMP/(j+'_process.json'),dict(pid=proc.pid,exit_code=rc))
            if rc:raise subprocess.CalledProcessError(rc,args)
        print(j,'complete',flush=True)

if 'bpy' not in sys.modules and '--' not in sys.argv:
    host()
    sys.exit()
import bpy,bmesh,numpy as np
from mathutils import Vector as V,Matrix,Quaternion
D=bpy.data; C=bpy.context; S=C.scene; O=D.objects
assert bpy.app.version==(5,3,1) and Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
C.preferences.filepaths.temporary_directory=str(TMP)+os.sep
C.preferences.filepaths.save_version=0
C.preferences.filepaths.use_auto_save_temporary_files=False
args=sys.argv[sys.argv.index('--')+1:]
job=args[0]
def vec(v):return [round(float(a),7) for a in v]
def mat(m):return list(map(vec,m))
def bounds(v):
    a=np.asarray(v,dtype=float)
    return dict(min=vec(a.min(0)),max=vec(a.max(0)),size=vec(np.ptp(a,axis=0)))
def verts(o,m):
    if o.type=='MESH':
        v=np.empty(len(o.data.vertices)*3,dtype=np.float32)
        o.data.vertices.foreach_get('co',v)
        v=v.reshape((-1,3))
    else:v=np.array(o.bound_box)
    return v@np.array(m)[:3,:3].T+np.array(m)[:3,3]

# Analytical clearance uses the actual R21 translation and scale, never a touchdown offset.
def clearance(b,m):
    p,q=np.array(b['min']),np.array(b['max'])
    a=np.array(m)
    assert np.max(abs(a[:3,:3]-np.eye(3)*.70))<1e-6
    lo=a[:3,:3]@p+a[:3,3]; hi=a[:3,:3]@q+a[:3,3]
    return dict(world_min=vec(lo),world_max=vec(hi),floor_m=round(lo[2]-72.5,6),ceiling_m=round(90.5-hi[2],6),
                south_m=round(lo[1]+411,6),north_m=round(-357-hi[1],6),aft_inside_fascia_m=round(lo[0]+64.9775,6),back_wall_m=round(-4.9105-hi[0],6))
def measure():
    assert Path(D.filepath)==SRC
    s=O['Atlas']; S.frame_set(592); C.view_layer.update()
    geo=C.evaluated_depsgraph_get(); parts={}; groups={}; rotors={}; vis=[]; gear=[]; inst=[]
    def rel(o):return o.matrix_parent_inverse@o.matrix_basis if o.parent==s else rel(o.parent)@o.matrix_parent_inverse@o.matrix_basis
    def evaluated(o):
        ev=o.evaluated_get(geo)
        if ev.type=='MESH':return verts(ev,rel(o))
        return verts(o,rel(o))
    for o in s.children_recursive:
        if o.type not in ('MESH','CURVE','FONT') or o.hide_render:continue
        if o.name.startswith("Atlas_R18_"):continue
        arr=evaluated(o)
        if not len(arr):continue
        assert arr[:,2].min()>-4.15
        vis.append(arr)
        if o.name.startswith('Atlas_Gear_R17_'):gear.append(arr)
        if o.name.startswith(('Atlas / main pressure shell','Atlas / wraparound cockpit','Atlas / dorsal spine','Atlas / side sponson','Duct / bellmouth')):
            parts[o.name]=dict(base_mesh=bounds(verts(o,rel(o))),evaluated=bounds(arr))
    children=set(s.children_recursive)
    for item in geo.object_instances:
        if not item.is_instance or not item.parent or item.parent.original not in children or item.parent.original.hide_render or item.parent.name.startswith("Atlas_R18_"):continue
        ob=item.object
        if ob.type!='MESH':continue
        a=verts(ob,s.matrix_world.inverted()@item.matrix_world)
        if len(a):
            if a[:,2].min()<-3.8:print('LOW',item.parent.name,bounds(a))
            vis.append(a); inst.append(bounds(a))
    for side in (-1,1):
        hub=O['Atlas • turbine '+str(side)]
        m=rel(hub); blades=[o for o in hub.children if o.name.startswith('Fan blade')]
        base=np.vstack([verts(o,o.matrix_parent_inverse@o.matrix_basis) for o in blades]); ev=np.vstack([verts(o.evaluated_get(geo),o.matrix_parent_inverse@o.matrix_basis) for o in blades])
        group=np.vstack([evaluated(o) for o in hub.children if o.type=='MESH' and len(o.data.vertices)])
        radius=lambda v:float(np.linalg.norm(v[:,:2],axis=1).max())
        rotors[str(side)]=dict(center=vec(m.translation),axis=vec(m.to_3x3().col[2].normalized()),
            sweep_radius=radius(base),evaluated_radius=radius(ev),count=len(blades),subtree_local_box=bounds(group),
            empty_local_box=bounds([m.translation]),angle_deg=math.degrees(math.acos(m.to_3x3().col[2].z)))
    gear_box=bounds(np.vstack(gear)); allbox=bounds(np.vstack(vis)); frames={}
    for f in [438,565,592]:
        S.frame_set(f); C.view_layer.update()
        cam=O['S05 / N04 Atlas Nacelle' if f==438 else 'M05  /  Apron 07']
        frames[str(f)]=dict(matrix=mat(s.matrix_world),clearance=clearance(allbox,s.matrix_world),
            R17_floor_gap_m=float((s.matrix_world@V((0,0,gear_box['min'][2]))).z-72.5),camera=cam.name,
            camera_matrix=mat(cam.matrix_world),lens=cam.data.lens,dof=cam.data.dof.use_dof,fstop=cam.data.dof.aperture_fstop,
            focus_distance=cam.data.dof.focus_distance,focus_object=cam.data.dof.focus_object.name if cam.data.dof.focus_object else None,
            rotor_local_matrices={str(i):mat(rel(O['Atlas • turbine '+str(i)])) for i in [-1,1]})
    data=dict(source=str(SRC),source_frame=592,forward='+X',scale=vec(s.scale),parts=parts,rotors=rotors,gear_R17=gear_box,
              gear_count=len(gear),instances=len(inst),visible_envelope=allbox,frames=frames,
              b07_planes_m=dict(floor=72.5,ceiling=90.5,south=-411,north=-357,fascia=-64.9775,back=-4.9105),
              x_plane_reference='angles_r20_scout/scout_report.json / b07 / fascia_x and back_panel_x')
    print('R21',data,flush=True); save(TMP/'skeleton.json',data)
if job=='probe':measure()

# Geometry is expressed in Atlas metres. Each child collection can be appended independently.
X=V((1,0,0));Y=V((0,1,0));Z=V((0,0,1));I=Matrix.Identity(4)
NAMES=['Atlas_Clay_B','Atlas_Clay_BSlim']
WHITE='Clay / Porcelain Aerospace'; DARK='Clay / Dark Graphite Glass'; GREY='Clay / Mid Slate Mechanical'
SK=read(TMP/'skeleton.json') if job!='probe' else None
if SK:
    ZERO=round(SK['gear_R17']['min'][2],5)
    R=SK['rotors']['1']['evaluated_radius']
    BORE=R+.108
    ANG=radians(SK['rotors']['1']['angle_deg'])
    Q=Quaternion(Y,ANG)
    assert abs(R-SK['rotors']['-1']['evaluated_radius'])<.00001

def porcelain(name,rgb,rough,ao=False):
    m=D.materials.new(name);m.diffuse_color=(*rgb,1);m.use_nodes=True
    nt=m.node_tree;nt.nodes.clear();link=nt.links.new
    def node(t,x,y):
        n=nt.nodes.new('ShaderNode'+t);n.location=(x,y);return n
    bs=node('BsdfPrincipled',0,50);bs.inputs['Roughness'].default_value=rough
    bs.inputs['Base Color'].default_value=(*rgb,1)
    if ao:
        bs.inputs['Coat Weight'].default_value=.06
        occ=node('AmbientOcclusion',-760,175);occ.samples=8;occ.inputs['Distance'].default_value=1.8;occ.inputs['Color'].default_value=(*rgb,1)
        wire=node('Wireframe',-765,-95);wire.use_pixel_size=True;wire.inputs['Size'].default_value=.45
        mul=node('Math',-525,-90);mul.operation='MULTIPLY';mul.inputs[1].default_value=.045
        mix=node('MixRGB',-270,115);mix.inputs[2].default_value=(.11,.125,.15,1)
        link(wire.outputs[0],mul.inputs[0]);link(mul.outputs[0],mix.inputs[0]);link(occ.outputs[0],mix.inputs[1]);link(mix.outputs[0],bs.inputs[0])
    link(bs.outputs[0],node('OutputMaterial',305,10).inputs[0]);return m

def linked(name,data,parent=None):
    o=O.new(name,data);collection.objects.link(o);o.parent=parent;return o

def mesh(name,v,f,ma=None,b=0,smooth=True,sharp=36,material_indices=None,parent=None):
    d=D.meshes.new(tag+' / '+name)
    d.from_pydata(v,[],f);d.update()
    materials=ma if isinstance(ma,tuple) else (ma or W,)
    for material in materials:d.materials.append(material)
    if material_indices is not None:d.polygons.foreach_set('material_index',np.asarray(material_indices,dtype=np.int32))
    bm=bmesh.new();bm.from_mesh(d)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    for face in bm.faces:face.smooth=smooth
    for edge in bm.edges:edge.smooth=edge.is_manifold and edge.calc_face_angle(0)<radians(sharp)
    bm.to_mesh(d);bm.free();d.update()
    o=linked(d.name,d,parent or root)
    if b:
        bevel=o.modifiers.new('Rolled edge','BEVEL');bevel.width=b;bevel.segments=3;bevel.harden_normals=True;bevel.limit_method='ANGLE';bevel.angle_limit=radians(sharp);bevel.use_clamp_overlap=True
        norm=o.modifiers.new('Panel normals','WEIGHTED_NORMAL');norm.keep_sharp=True;norm.weight=38
    return o

def loft(name,rings,ma=None,b=0,cyclic=False,**kw):
    m=len(rings);n=len(rings[0]);assert all(len(row)==n for row in rings)
    v=[tuple(p) for ring in rings for p in ring]
    faces=[(i*n+j,i*n+(j+1)%n,((i+1)%m)*n+(j+1)%n,((i+1)%m)*n+j) for i in range(m if cyclic else m-1) for j in range(n)]
    if not cyclic:faces.extend([tuple(reversed(range(n))),tuple(range(n*(m-1),n*m))])
    return mesh(name,v,faces,ma,b,**kw)

def rail(name,pts,r,ma=None,n=8,loop=False,**kw):
    pts=list(map(V,pts));rings=[];up=None
    for i,p in enumerate(pts):
        a=pts[(i-1)%len(pts)] if i or loop else p
        c=pts[(i+1)%len(pts)] if i<len(pts)-1 or loop else p
        tangent=(c-a).normalized()
        if up is None:up=Z if abs(tangent.z)<.93 else X
        u=tangent.cross(up).normalized();up=u.cross(tangent).normalized()
        rings.append([p+r*(u*cos(t*2*pi/n)+up*sin(t*2*pi/n)) for t in range(n)])
    return loft(name,rings,ma,cyclic=loop,sharp=65,**kw)

def rod(name,a,c,r,ma=None,k=20,b=.012):
    a,c=V(a),V(c);v=(c-a).normalized();u=v.orthogonal().normalized();w=v.cross(u)
    radii=[r*(cos(2*pi*i/k)*u+sin(2*pi*i/k)*w) for i in range(k)]
    return loft(name,[[p+u for u in radii] for p in [a,c]],ma,b)

def lathe(name,fn,profile,ma=None,cyclic=True,n=100,ids=None,**kw):
    rings=[[fn(r*cos(2*pi*j/n),r*sin(2*pi*j/n),z) for j in range(n)] for r,z in profile]
    ind=None if ids is None else [i for i in ids for _ in range(n)]+([] if cyclic else [0,0])
    return loft(name,rings,ma,cyclic=cyclic,material_indices=ind,**kw)

def octagon(w,h,e=.24):
    a=min(w,h)*e
    return [(w-a,h),(w,h-a),(w,-h+a),(w-a,-h),(-w+a,-h),(-w,-h+a),(-w,h-a),(-w+a,h)]

def oblong(name,center,u,v,n,w,h,t,ma=None,b=.015,e=.3):
    return loft(name,[[V(center)+x*V(u)+y*V(v)+z*V(n) for x,y in octagon(w,h,e)] for z in (-t,t)],ma,b,sharp=28)

def frame(name,center,u,v,normal,w,h,lip,depth,e=.35,ma=None):
    def ring(d,z):return [V(center)+x*V(u)+y*V(v)+z*V(normal) for x,y in octagon(w-d,h-d,e)]
    return loft(name,[ring(0,-depth),ring(0,depth*.55),ring(lip*.32,depth),ring(lip,depth),ring(lip,0),ring(lip,-depth)],ma,.009,True,sharp=32)

def panel(name,fn,ur,vr,nu,nv,ma=None,th=.025,b=.009):
    # A conformal skin with a returned edge. Ordering along u and v is unrestricted.
    v=[];f=[];L=(nu+1)*(nv+1)
    for z in (0,-th):
        for u in np.linspace(*ur,nu+1):
            for y in np.linspace(*vr,nv+1):v.append(fn(float(u),float(y),z))
    for i in range(nu):
        for j in range(nv):
            k=i*(nv+1)+j
            face=(k,k+1,k+nv+2,k+nv+1);f.extend([face,tuple(m+L for m in reversed(face))])
    rim=[i*(nv+1) for i in range(nu)]+[nu*(nv+1)+j for j in range(nv)]+[i*(nv+1)+nv for i in range(nu,0,-1)]+list(range(nv,0,-1))
    f+=[(a,c,c+L,a+L) for a,c in zip(rim,rim[1:]+rim[:1])]
    return mesh(name,v,f,ma,b,sharp=42)

def interp(rows,x):
    # Shape-preserving cubic Hermite interpolation between measured longitudinal stations.
    j=next((i for i in range(len(rows)-1) if rows[i+1][0]>=x),len(rows)-2)
    a,b=rows[j],rows[j+1];dx=b[0]-a[0];t=max(0,min(1,(x-a[0])/dx))
    def slope(k,c):
        def sec(i):return (rows[i+1][c]-rows[i][c])/(rows[i+1][0]-rows[i][0])
        if k==0:return sec(0)
        if k==len(rows)-1:return sec(k-1)
        l,r=sec(k-1),sec(k)
        return 2*l*r/(l+r) if l*r>0 else 0.
    return [(1-t)**2*((1+2*t)*a[c]+t*dx*slope(j,c))+t*t*((3-2*t)*b[c]+(t-1)*dx*slope(j+1,c)) for c in range(1,len(a))]

def samples(rows,n=4):return [a[0]+(b[0]-a[0])*i/n for a,b in zip(rows,rows[1:]) for i in range(n)]+[rows[-1][0]]

def section(name):
    global collection
    collection=D.collections.new(tag+' | '+name);group.children.link(collection)


# Crown, canopy and flank use one shared parametric surface. The different sections
# compress above and below the stringer independently, leaving the turbine mounts fixed.
def fuselage():
    global surface,body,stations,fore
    section('01  Pressure cell and crown')
    fore=1.09 if slim else 1
    stations=[(-11.48,2.05,1.63,-1.68),(-11.30,2.32,1.77,-1.85),(-10.55,2.74,1.88,-2.02),
              (-8.9,3.12,2.19,-2.26),(-6.2,3.53,2.73,-2.42),(-3.3,3.7,3.11,-2.54),
              (-.2,3.74,3.27,-2.56),(2.6,3.59,3.22,-2.5),(4.55,3.30,3.03,-2.39),
              (6.4,2.96,2.75,-2.15),(7.52,2.72,2.43,-1.99),(8.85,2.30,1.91,-1.78),
              (10.18,1.76,1.18,-1.51),(11.16,1.18,.58,-1.25),(11.58,.80,.23,-1.02),(11.72,.54,-.04,-.84)]
    if slim:
        stations=[(x*fore if x>0 else x,w*(.88+.12*min(1,max(0,(x+5)/9))) if x<5 else w*(1-.43*((x-5)/6.72)**1.55),
                   top*.86-.18*max(0,(x-4)/7),bot*.78+.17*max(0,(x-6)/6)) for x,w,top,bot in stations]
        stations[-2:]=[(11.58*fore,.43,-.13,-.60),(11.72*fore,.25,-.265,-.48)]
    # Deliberate inner shoulder, waterline chine, crash belt and folded lower sill.
    ribs=[(0,0,1),(.18,.18,.994),(.36,.36,.954),(.50,.50,.899),(.61,.61,.812),(.74,.74,.652),
          (.86,.86,.478),(.955,.955,.358),(1.,1.,.25),(1.08,.996,-.17),(1.16,.953,-.51),
          (1.32,.82,-.815),(1.52,.66,-.95),(1.78,.365,-.992),(2.,0,-1)]
    def point(x,s,t,lift=0):
        w,top,bot=interp(stations,x)
        k=next(i for i in range(len(ribs)-1) if ribs[i+1][0]>=t-1e-7)
        a,c=ribs[k:k+2];p=(t-a[0])/(c[0]-a[0]);y=(1-p)*a[1]+p*c[1];h=(1-p)*a[2]+p*c[2]
        mid=(top+bot)/2;hh=(top-bot)/2
        z=mid+hh*h
        # Build the actual cargo ramp into the last three sections.
        x=x+max(0,min(1,(-8.9-x)/2.58))**2*(1.63-z)*.52
        return V((x,s*(w*y+lift*min(1,t)),z+lift*max(-1,min(1,(1.02-t)*2.4))))
    surface=point
    rings=[]
    for x in samples(stations,5):
        rings.append([point(x,1,t) for t,y,z in ribs]+[point(x,-1,t) for t,y,z in ribs[-2:0:-1]])
    body=loft('Chined monocoque',rings,W,.047,sharp=22)
    body['dorsal_height_factor']=.86 if slim else 1.;body['rear_waist_factor']=.88 if slim else 1.
    for s in (-1,1):
        def skin(u,t,d):return point(u,s,t,.052+d)
        def seam(x0,x1,t,h=.027,r=.018,ma=None):
            rail('Flush lap',[point(x,s,t,h) for x in np.linspace(x0,x1,46)],r,ma or M)
        for x0,x1 in [(-10.85,-8.4),(-8.34,-5.35),(-5.29,-2.18),(-2.12,.75),(.81,3.36),(3.42,5.79)]:
            panel('Avionics cover',skin,(x0,x1),(.013,.36),9,4,W,.087,.019)
            rail('Crown split',[point(x0,s,t,.039) for t in [.015,.18,.36,.50,.61]],.019,M)
        seam(-10.75,5.83,.366,.038,.022)
        seam(-10.0,6.53,.61,.016,.022)
        for x0,x1 in [(-9.10,-7.76),(-4.80,-3.08),(.18,1.85),(4.08,5.15)]:
            for k in range(8):
                x=x0+(x1-x0)*k/8
                panel('Thermal louvre',skin,(x,x+.087),(.405,.555),1,4,G,.074,.01)
                rail('Fin edge',[point(x,s,t,.075) for t in [.407,.50,.553]],.016,W)
        # A sunk belt of service panels below the wing carry-through.
        for x0,x1 in [(-9.18,-7.24),(-7.15,-5.31),(-5.22,-3.38),(-3.29,-1.45),(-1.36,.48),(.57,2.41)]:
            panel('Access shutter',skin,(x0,x1),(1.012,1.152),5,4,W,.10,.026)
            rail('Push latch',[point(x,s,1.042,.064) for x in (x0+.21,x0+.55)],.034,M)
            for x in (x0+.16,x1-.16):rail('Captive pin',[point(x,s,1.118,.046),point(x,s,1.118,.078)],.035,M)
        seam(-9,9.4*fore,1.17,.018,.027)
        seam(-9,10.94*fore,.957,.017,.024)
        for x in (6.42,7.8,9.78,10.83):
            rail('Radome joint',[point(x*fore,s,t,.026) for t in [.859,.955,1,1.08,1.16,1.32,1.52]],.017,M)
        for x in [10.42,10.86]:
            rail('Nose sensor shoe',[point(x*fore,s,.982,.02),point(x*fore,s,.982,.098)],.108 if not slim else .073,G,n=16)
    section('02  Pressure glazing')
    for s in [-1,1]:
        # Each frame returns into the skin. The four longitudinal lights wrap onto each cheek.
        def pane(xi,xf,ti,tf,sweep):
            def glazing(u,v,z):
                t=ti+(tf-ti)*v
                x=xi+(xf-xi)*u+sweep*(t-.3)
                return point(x*fore,s,t,.089+z)
            panel('Laminated glass',glazing,(0,1),(0,1),11,10,G,.115,.012)
            for end in (0,1):
                rail('Pressure mullion',[glazing(end,j/14,.016) for j in range(15)],.055 if slim else .068,W,10)
                rail('Pressure longeron',[glazing(j/14,end,.016) for j in range(15)],.054 if slim else .071,W,10)
        for k,(a,c) in enumerate([(6.07,7.83),(7.91,10.42 if not slim else 10.04)]):
            pane(a,c,.022,.55 if slim else .604,-.72 if slim else -.42)
            pane(a,c,.575 if slim else .625,.862 if slim else .912,-.72 if slim else -.42)
        for t in [.2,.80]:rail('Windshield seal',[point(x*fore,s,t,.091) for x in np.linspace(5.74,5.9,4)],.03,M)
        for x0,x1 in [(5.19,5.87),(10.82,11.22)]:
            rail('Radome centreline',[point(x*fore,s,.02,.019) for x in np.linspace(x0,x1,6)],.02,M)
        # Paired shoulder scoops, separate from the cheek intakes.
        def duct(x,w,h,offset):
            a=point(x,s,.487,offset);u=V((0,.85*s,-.52));v=V((0,.52*s,.85))
            return [a+y*u+z*v for y,z in octagon(w,h,.62)]
        k=.68 if slim else 1.
        loft('Crown ram air',[duct(x,w,h*k,off*k) for x,w,h,off in [(1.9,.32,.09,-.06),(3.56,.53,.22,.04),(4.77,.61,.37,.105),(5.28,.59,.35,.135),(5.31,.495,.256,.131),(5.12,.48,.239,.116)]],(W,G),.023,material_indices=[0]*32+[1]*8+[0,1])

    section('03  Flank intakes')
    for s in (-1,1):
        if not slim:
            def scoop(x,y,z,w,h):return [(x,s*(y+a),z+c) for a,c in octagon(w,h,.49)]
            sections=[(-2.4,3.25,.01,.43,.37),(.35,3.69,-.04,.69,.71),(2.75,3.86,-.10,1.02,1.03),(4.72,3.79,-.16,1.07,1.05),(5.57,3.70,-.2,1.03,1.01),(5.76,3.68,-.19,.96,.96),(5.86,3.67,-.19,.81,.83),(5.79,3.67,-.19,.70,.74),(5.34,3.73,-.19,.67,.715),(4.72,3.72,-.19,.62,.675)]
            loft('Armoured scoop',[scoop(*a) for a in sections],(W,G,M),.048,material_indices=[0]*48+[2]*8+[1]*16+[0,1],sharp=32)
            for t in [-.38,0,.38]:rod('FOD baffle',(5.45,s*3.37,t-.19),(5.45,s*4.35,t-.19),.035,M)
            for i in [2,3,4]:rail('Inlet seam',scoop(*sections[i]),.021,M,loop=True)
            for x in [3.12,3.42,3.72]:rail('Cooling slot',[(x,s*4.885,-.54),(x-.13,s*4.885,.14)],.044,G)
        else:
            # A real recessed diverter. The Boolean penetrates only this side of the hull.
            poly=[(3.02,-.50),(3.76,.64),(5.32,.79),(5.55,.61),(4.89,-.68),(3.19,-.71)]
            def ring(y,fac):return [(4.25+(x-4.25)*fac,s*y,z*fac) for x,z in poly]
            cutter=loft('Diverter tool',[ring(2.76,.82),ring(3.94,1.18)],W)
            mod=body.modifiers.new('Recessed intake','BOOLEAN');mod.object=cutter;mod.operation='DIFFERENCE';mod.solver='EXACT'
            C.view_layer.objects.active=body
            # Apply the cut ahead of the retained bevel, keeping the workshop self-contained.
            body.modifiers.move(len(body.modifiers)-1,0)
            bpy.ops.object.modifier_apply(modifier=mod.name);O.remove(cutter,do_unlink=True)
            loft('Boundary layer throat',[ring(2.771,.81),ring(3.035,.88)],G,.02)
            for x in (3.36,3.62,3.88,4.14,4.4):
                rail('Ramp splitter',[(x,s*3.06,-.52),(x+.59,s*3.06,.52)],.031,M)
            def rim(y):
                pts=[]
                for x,z in poly:
                    w,h,l=interp(stations,x);t=(z-(h+l)*.5)/((h-l)*.5)
                    pts.append((x,s*(w*(.996 if t>-.17 else .975)+y),z))
                return pts
            rail('Flush inlet flange',rim(.002),.047,W,n=10,loop=True)


def lifting_surfaces():
    section('04  Shoulders and tip fences')
    # An airfoil section specified by chord fraction, normalized thickness, and an aft hinge break.
    aero=[(0,0),(.013,.36),(.055,.635),(.17,.88),(.37,1),(.55,.917),(.735,.69),(.95,.285),(1,.106),
          (.997,-.14),(.938,-.248),(.69,-.51),(.41,-.669),(.16,-.685),(.038,-.406)]
    for s in (-1,1):
        k=.82 if slim else 1.
        wing=[(1.73,6.08,-9.62,1.10,1.88*k),(2.5,5.94,-9.11,1.22,1.53*k),(3.28,5.55,-8.11,1.32,1.10*k),
              (4.02,4.59,-6.48,1.46,.78*k),(5.36,3.05,-5.10,1.62,.61*k),(6.72,1.77,-4.30,1.81,.46*k),
              (7.37,1.26,-3.96,1.99,.41*k),(7.82,.84,-3.77,2.08,.35*k)]
        def wingpoint(y,p,h=0):
            le,te,z,t=interp(wing,y)
            fall=max(0,(y-6.42)/1.4)
            return V((le+(te-le)*p,s*y,z+h*t-fall*(.46-p)*.82))
        loft('Blended shoulder',[[wingpoint(y,u,h) for u,h in aero] for y in samples(wing,4)],W,.036,sharp=35)
        def wp(y,u):return wingpoint(y,u,np.interp(u,*np.array(aero[:9]).T)+.012)
        for y in [3.92,5.55,6.91]:rail('Wing rib',[wp(y,u) for u,h in aero[1:9]],.022,M)
        for u in [.169,.736,.943]:rail('Flaperon joint',[wp(y,u) for y in np.linspace(3.25,7.79,22)],.022,M)
        for y in np.arange(4.18,5.29,.168):
            rail('Shoulder bleed',[wp(y,u) for u in [.25,.37,.445]],.038,G)
        for xx in [-.8,-2.3]:
            rod('Trunnion',(xx,s*6.91,1.97),(xx,s*7.94,2.13),.34*k,M)
            rod('Bearing collar',(xx,s*7.08,2),(xx,s*7.51,2.06),.418*k,W)
        # Tilted outboard spar follows the circumferential tangent, easing into a flared tip.
        c=V(SK['rotors'][str(s)]['center'])
        outer=BORE+wall
        tip=[(outer-.47,1.82,-2.38,0,.34*k),(outer+.13,1.79,-2.37,0,.31*k),(outer+1.02,1.41,-2.38,.04,.23*k),
             (outer+2.54,.75,-2.42,.18,.16*k),(outer+3.21,.38,-2.46,.37,.106*k),(outer+3.48,.055,-2.36,.49,.052*k)]
        def tp(y,u,h=0):
            le,te,z,t=interp(tip,y);return c+Q@V((le+(te-le)*u,s*y,z+t*h))
        loft('Raked outer plane',[[tp(y,u,h) for u,h in aero] for y in samples(tip,4)],W,.022)
        def ts(y,u,d):return tp(y,u,np.interp(u,*np.array(aero[:9]).T))+Q@Z*(.017+d)
        for v in [outer+2.29,outer+2.87]:
            for side in [aero[:9],aero[8:]+[aero[0]]]:
                rail('Warning stripe rebate',[tp(v,u,h) for u,h in side],.033,M)
        panel('Unpainted caution insert',ts,(outer+2.315,outer+2.845),(.055,.947),4,20,M,.047,.007)
        for u in [.167,.736]:rail('Aileron gap',[ts(y,u,0) for y in np.linspace(outer-.22,outer+3.415,15)],.016,M)
        for j in range(3):
            y=outer+.34+j*.16;rail('Trunnion access',[ts(y,u,.014) for u in [.29,.37,.55,.61]],.03,G)
    section('05  Canted empennage')
    for s in (-1,1):
        # Root fillet plus a hinge, mass balance and separate lower strake.
        size=.88 if slim else 1
        def fin(bottom):
            if bottom:
                table=[(0,-7.56,-11.77,2.95*size,1.43,.29),(.33,-8.79,-11.88,3.49*size,.67,.205),(.92,-10.33,-12.09,4.22*size,-.67,.119),(1,-10.58,-12.02,4.23*size,-.79,.065)]
            else:
                table=[(0,-6.31,-11.83,2.27*size,1.31,.46),(.18,-7.52,-11.93,2.93*size,2.18,.329),(.79,-10.24,-12.46,4.33*size,4.87,.152),(.96,-10.95,-12.59,4.66*size,5.42,.12),(1,-11.18,-12.48,4.70*size,5.53,.081)]
            def fp(r,u,h):
                le,te,y,z,t=interp(table,r);return V((le+(te-le)*u,s*(y+h*t),z-h*t*(.48 if not bottom else -.44)))
            loft('Ventral skeg' if bottom else 'Swept stabiliser',[[fp(r,u,h) for u,h in aero] for r in samples(table,5)],W,.026)
            for side in [aero[:9],list(reversed(aero[8:]+[aero[0]]))]:
                for r in ([.19,.78] if bottom else [.19,.82,.94]):rail('Fin cap break',[fp(r,u,h) for u,h in side],.017,M)
                rail('Rudder hinge',[fp(r,.71,np.interp(.71,*np.array(side).T)) for r in np.linspace(.19,.94,15)],.022,M)
            if not bottom:
                for u in [.69,.77,.85]:rail('Rudder actuator',[fp(u,v,h+.01) for v,h in [( .16,.88),(.37,1),(.48,.95)]],.016,M)
        fin(False);fin(True)
        shelf=[(-11.86,1.51,3.44*size,.135),(-11.53,1.56,3.77*size,.22),(-10.24,1.59,3.53*size,.31),(-8.35,1.65,3.02*size,.46),(-7.03,1.74,2.72*size,.25)]
        loft('Tail shoulder',[[(x,s*(y+dy),z+dz) for dy,dz in octagon(.69,h,.45)] for x,z,y,h in shelf],W,.042)
        loft('Beaver tail',[[(-11.77+u*3.82,s*y,1.54+.23*h) for u,h in aero] for y in (1.48*size,2.62*size,3.53*size)],W,.026)
        # Shoulder-linked fillets and the inset cap on each fin root.
        for side in [1,-1]:
            for xx in [-11.28,-10.81,-10.34]:
                rail('Tail servo',[(xx,s*(3.21*size+side*.18),1.832),(xx+.12,s*(3.21*size+side*.18),1.842)],.028,M)
    # Cargo deck has a continuous slanted perimeter gutter, nested seals and paired nozzles.
    section('06  Aft ramp and nozzles')
    u=Y;v=V((-.52,0,1)).normalized();n=V((-1,0,-.52)).normalized()
    a=V((-11.48+.52*1.63,0,0))+n*.145
    width=1.996*(.88 if slim else 1);hh=1.78*(.84 if slim else 1)
    oblong('Ramp aperture',a,u,v,n,width+.14,hh+.108,.215,M,.055)
    frame('Structural flange',a+n*.235,u,v,n,width+.122,hh+.093,.161,.115,.24,W)
    oblong('Cargo door',a+n*.244,u,v,n,width-.094,hh-.104,.056,W,.029)
    for i in [-1,1]:
        cen=a+u*(width*.476*i)+n*.335+v*(hh*.563)
        w=width*.393
        frame('Ejector lip',cen,u,v,n,w,.302,.082,.104,.45,M)
        oblong('Exhaust well',cen+n*.028,u,v,n,w-.062,.235,.023,G,.014)
        for j in [-.107,.021,.141]:rail('Vectoring vane',[cen+n*.061+v*j+w*u*q for q in (-.82,.82)],.025,M)
        hinge=a+n*.337+u*i*width*.59-v*hh*.73
        rod('Ramp hinge',hinge-u*.34,hinge+u*.34,.081,M)
        for off in (-.27,.27):rod('Ramp knuckle',hinge+u*(off-.04),hinge+u*(off+.04),.099,W)
        for h in [-.29,-.49]:rail('Ramp relief',[a+n*.304+v*(hh*h)+u*i*width*q for q in (.09,.82)],.016,M)
    plaque=a+n*.317+v*.057
    frame('AX 218 rebate',plaque,u,v,n,width*.762,.375,.061,.074,.25,W)
    oblong('Identity plate',plaque+n*.005,u,v,n,width*.714,.326,.021,M,.012)
    # Geometry-only registration. Standard built-in type, converted to mesh.
    data=D.curves.new(tag+' / Registration','FONT');data.body='AX 218';data.align_x='CENTER';data.align_y='CENTER';data.space_character=1.19
    data.size=.66*(.88 if slim else 1);data.extrude=.009;data.bevel_depth=.004;data.resolution_u=5;data.materials.append(W)
    obj=linked(data.name,data,root);obj.location=plaque+n*.044;obj.rotation_euler=Matrix((-Y,v,n)).transposed().to_euler()
    C.view_layer.update();ev=obj.evaluated_get(C.evaluated_depsgraph_get());new_data=D.meshes.new_from_object(ev)
    bm=bmesh.new();bm.from_mesh(new_data);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00003)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(new_data);bm.free();new_data.update()
    text=linked(tag+' / AX 218',new_data,root);text.matrix_basis=obj.matrix_basis.copy();O.remove(obj,do_unlink=True)


def turbines():
    global mounts
    mounts=[]
    for s in (-1,1):
        section('07  Port nacelle' if s==-1 else '08  Starboard nacelle')
        c=V(SK['rotors'][str(s)]['center']);ro=wall+BORE;h=height
        def at(x,y,z):return c+Q@V((x,y,z))
        def polar(a,r,z):return at(r*cos(a),r*sin(a),z)
        # True airfoil of revolution. The blade plane is z=0 in the tilted bearing frame.
        cross=[(0,-.234),(0,.177),(.012,.248),(.052,.324),(.12,.38),(.205,.41),(.38,.423),(.58,.403),(.79,.352),(.935,.266),(.991,.184),(1,.096),
               (1,.034),(.968,.025),(.968,.002),(1,-.006),(1,-.313),(.979,-.362),(.929,-.43),(.812,-.51),(.729,-.548),(.69,-.577),
               (.408,-.577),(.35,-.553),(.175,-.521),(.081,-.467),(.028,-.386),(.004,-.308)]
        palette=[1,1,1,1,0,0,0,0,0,0,0,0,2,2,2,0,0,0,0,2,2,2,0,0,1,1,1,1]
        duct=lathe('Rolled annular cowl',at,[(BORE+u*wall,v*h) for u,v in cross],(W,M,G),True,160,palette,sharp=28)
        duct['bore_m']=BORE*2;duct['radial_wall_m']=wall;duct['axial_height_m']=h
        for i in range(16):
            a=2*pi*i/16+pi/16
            rail('Radial panel return',[polar(a,BORE+u*wall+.007,v*h) for u,v in cross[4:13]],.013,M)
            rail('Barrel split',[polar(a,BORE+u*wall+.007,v*h) for u,v in cross[15:22]],.015,M)
            if i%2==0:
                out=Q@V((cos(a),sin(a),0));tan=Q@V((-sin(a),cos(a),0));ax=Q@Z
                mid=polar(a+.0,ro,-h*.166)
                oblong('Barrel inspection lid',mid,tan,ax,out,.247,.091*h,.019,W,.012,.45)
                oblong('Barrel handhold',mid+.021*out,tan,ax,out,.136,.028*h,.012,M,.005,.38)
            for z in [-.25,-.075]:
                p=polar(a+.032,ro,z*h);rod('Quarter turn',p,polar(a+.032,ro+.023,z*h),.032,M,10,.004)
        for a in [0,pi,-pi/2,pi/2]:
            tangent=Q@V((-sin(a),cos(a),0));out=Q@V((cos(a),sin(a),0));axis=Q@Z
            p=polar(a,ro,-h*.133)
            oblong('Nacelle latch',p,tangent,axis,out,.313,.226*h,.048,W,.024,.25)
            oblong('Latch pocket',p+out*.047,tangent,axis,out,.208,.074*h,.014,M,.01)
            for t in (-.24,.24):rod('Recess pin',p+t*tangent+.049*out,p+t*tangent+.076*out,.03,G,10,.005)
        # Fixed, swept downstream stators remain below the rotating envelope.
        for j in range(5):
            a=j*2*pi/5+s*.16
            def vane(r,shift,w,t):
                return [polar(a+shift+x/r,r,-h*.297+y) for x,y in octagon(w,t,.62)]
            loft('Stator',[vane(.74,0,.196,.111),vane(1.37,s*.085,.157,.094),vane(3.14,s*.173,.107,.079),vane(BORE+.062,s*.19,.165,.115)],W,.022)
            rail('Stator runner',[polar(a+q*s,r,-h*.297-t) for r,q,t in [(.84,.0,.102),(1.37,.085,.092),(3.14,.173,.078),(BORE,.19,.116)]],.018,M)
        lathe('Downstream bearing',at,[(.43,-.536*h),(.52,-.522*h),(.72,-.468*h),(.817,-.363*h),(.827,-.245*h),(.79,-.195*h)],(M,W),False,80,[0,1,1,0,0])
        for j in range(10):
            a=j*2*pi/10
            rod('Aft hub pin',polar(a,.571,-.522*h),polar(a,.571,-.546*h),.045,M,12,.005)
        for z,rad in [(-.432,BORE+.074*wall),(-.486,BORE+.137*wall),(-.565,BORE+.40*wall)]:
            rail('Liner return',[polar(j*2*pi/112,rad,z*h) for j in range(112)],.024,M,loop=True)
        lathe('Oil seal',at,[(.34,-.549*h),(.38,-.545*h),(.42,-.52*h)],G,False,64)
        hub=linked(tag+' / Rotor '+str(s),None,root);hub.location=c;hub.rotation_mode='ZYX';hub.rotation_euler=(0,ANG,0);hub.empty_display_size=.4
        hub['source']='Atlas • turbine '+str(s);hub['sweep_radius_m']=R;mounts.append(hub)
        def local(x,y,z):return (x,y,z)
        lathe('Pitch drum',local,[(.678,-.206*h),(.802,-.182*h),(.847,-.116*h),(.847,.101*h),(.826,.153*h),(.786,.169*h)],(M,G),False,96,[0,1,0,1,0],parent=hub)
        lathe('Parabolic spinner',local,[(.771,.165*h),(.759,.196*h),(.674,.242*h),(.53,.318*h),(.368,.387*h),(.178,.44*h),(.044,.45*h)],W,False,96,parent=hub)
        for j in range(12):
            a=j*2*pi/12
            lathe('Spinner fastener',lambda x,y,z:(.702*cos(a)+x,.702*sin(a)+y,z),[(.035,.212*h),(.034,.238*h)],M,False,10,parent=hub)
        # Cambered sections rotate in pitch while their leading and trailing edges sweep aft.
        # Every tip sample lies on the same cylinder, including at full pitch, all azimuths.
        blades=[]
        for j in range(13):
            a=2*pi*j/13
            rings=[]
            for r,lag,half,pitch in [(.73,0,.158,.123),(.98,-.01,.193,.148),(1.37,-.018,.248,.167),(1.82,.013,.302,.158),(2.38,.056,.38,.145),(2.93,.108,.439,.114),(3.27,.169,.454,.088),(R,.222,.387,.069)]:
                row=[]
                for u,t in [(-1,0),(-.967,.64),(-.76,.98),(-.27,1.15),(.38,.997),(.91,.415),(1,0),(.949,-.43),(.42,-.73),(-.54,-.874),(-.92,-.71)]:
                    phi=a+s*(lag+half*u/r);row.append((r*cos(phi),r*sin(phi),pitch*u+.031*t+.034*(1-u*u)))
                rings.append(row)
            blade=loft('Variable pitch fan',rings,M,sharp=44,parent=hub);blades.append(blade)
        tips=np.vstack([verts(o,I) for o in blades]);assert abs(np.max(np.linalg.norm(tips[:,:2],axis=1))-R)<1e-5
        assert tips[:,2].min()>-h*.297+.116 and tips[:,2].max()<h*.177
        hub['minimum_stator_clearance_m']=float(tips[:,2].min()+h*.297-.116)
        hub['blade_tip_clearance_m']=BORE*math.cos(pi/160)-R

# Three separate articulated snow shoes as in the marked reference, not continuous runners.
CONTACTS=[('Nose',8.76,0.),('Port main',-3.8,-4.67),('Starboard main',-3.8,4.67)]
def landing():
    section('09  Polar undercarriage')
    for label,x,y in CONTACTS:
        nose=(y==0);s=1 if y>=0 else -1
        k=(.739 if slim else 1)*(.87 if nose else 1)
        if not nose and not slim:
            def bulge(t,w,h,d):return [(x+t,s*(3.21+a),d+z) for a,z in octagon(w,h,.55)]
            fair=[(-2.39,.39,.31,-1.08),(-1.93,.83,.65,-1.35),(-1.13,1.04,.73,-1.51),(.61,1.10,.75,-1.47),(1.55,.91,.58,-1.32),(2.3,.54,.29,-1.16)]
            loft('Oleo blister',[bulge(*row) for row in fair],W,.071,sharp=27)
            for i in [1,3,4]:rail('Gear door seal',bulge(*fair[i]),.024,M,loop=True)
            oblong('Gear socket',(x,3.58*s,-2.154),X,Y,Z,.81,.443,.095,G,.03)
        kx=(.9 if nose else 1)*(1 if slim else 1.055)
        ky=(.76 if nose else 1)*(.86 if slim else 1.)
        shoe=[(-2.06,.42,.167),(-1.92,.64,.085),(-1.53,.694,.022),(-1.09,.716,0),(.90,.718,0),(1.43,.704,.048),(1.85,.662,.184),(2.14,.552,.347),(2.25,.421,.48)]
        def runner(dx,w,d):
            return [(x+dx*kx,y+t*ky,ZERO+d+z) for t,z in [(w,.079*k),(.931*w,.165*k),(-.931*w,.165*k),(-w,.079*k),(-.90*w,0),(.90*w,0)]]
        ski=loft(label+' | ski',[runner(*row) for row in shoe],M,.022)
        ski['contact_center']=(x,y,ZERO);ski['assembly']=label
        for side in (-1,1):
            rail('Forged ski lip',[(x+dx*kx,y+.876*side*w*ky,ZERO+d+.153*k) for dx,w,d in shoe],.041*k,W)
            rail('Ski stiffener',[(x+dx*kx,y+.474*side*w*ky,ZERO+d+.162*k) for dx,w,d in shoe[1:8]],.049*k,M)
            p=V((x,y+.265*ky*side,ZERO+.182*k))
            loft('Axle cheek',[[p+X*(u*k)+Z*(v*k)+Y*offset*k for u,v in [(-.731,-.05),(-.647,.101),(-.295,.439),(-.19,.516),(.19,.516),(.37,.322),(.66,.101),(.735,-.05)]] for offset in (-.078,.078)],W,.021)
        foot=V((x,y,ZERO+.464*k));axle=Y*.45*ky
        rod('Walking beam',foot-axle,foot+axle,.247*k,M)
        for sign in [-1,1]:
            rod('Ski trunnion',foot+sign*axle,foot+sign*1.105*axle,.175*k,W,b=.006)
            rod('Pin bore',foot+sign*1.105*axle,foot+sign*1.16*axle,.091*k,G,b=.004)
        if nose:
            mount=V((x-.81,0,-1.2 if slim else -1.61));brace=V((x-2.02,0,-1.47 if slim else -1.72))
        else:
            mount=V((x+.40,s*(2.91 if slim else 3.47),-.94 if slim else -1.75));brace=V((x+1.89,2.77*s,-1.03 if slim else -1.48))
        for q1,q2,r,ma in [(0,.56,.226,M),(.39,1,.142,W),(.36,.45,.263,W),(.51,.88,.17,M),(.81,.9,.195,W)]:
            rod('Hydraulic damper',mount.lerp(foot,q1),mount.lerp(foot,q2),r*k,ma)
        rod('Raked strut',foot,brace,.113*k,M)
        rod('Scissors link',foot.lerp(brace,.46),foot.lerp(mount,.26),.078*k,W)
        rail('Flexible service',[mount+X*.27,mount.lerp(foot,.54)+X*.36,foot+X*.153],.039*k,G)
        for i in [-1,1]:
            rail('Anti-dive limiter',[foot+X*i*.98*kx-Z*.271*k,foot.lerp(mount,.205)+X*i*.104*k],.048*k,M)

def metrics():
    C.view_layer.update();geo=C.evaluated_depsgraph_get();arrays=[];nv=nf=nobj=0;nonmanifold=[];degenerate=[]
    for o in root.children_recursive:
        if o.type!='MESH':continue
        ev=o.evaluated_get(geo);m=root.matrix_world.inverted()@ev.matrix_world
        a=verts(ev,m);arrays.append(a);nv+=len(a);nf+=len(ev.data.polygons);nobj+=1
        bm=bmesh.new();bm.from_mesh(ev.data)
        if any(not e.is_manifold for e in bm.edges):nonmanifold.append(o.name)
        if any(f.calc_area()<1e-10 for f in bm.faces):degenerate.append(o.name)
        bm.free()
    full=bounds(np.vstack(arrays)); hull=bounds(verts(body.evaluated_get(geo),I))
    assert abs(full['min'][2]-ZERO)<.00005 and len(mounts)==2
    skis=[]
    for o in root.children:
        if 'contact_center' in o:
            seat=vec(o['contact_center']);ev=o.evaluated_get(geo)
            skid=bounds(verts(ev,ev.matrix_basis));assert abs(skid['min'][2]-ZERO)<.00001
            skis.append(dict(name=o['assembly'],center=seat,evaluated_box=skid))
    assert len(skis)==3 and not nonmanifold and not degenerate
    ret=dict(name=tag,local_m=full,world_size_at_070_m=vec(np.array(full['size'])*.7),pressure_shell_m=hull,
             mesh_objects=nobj,vertices=nv,faces=nf,nonmanifold_objects=nonmanifold,subnanometric_faces=degenerate,
             dorsal_factor=body['dorsal_height_factor'],nose_scale=fore,waist_factor=body['rear_waist_factor'],
             duct=dict(bore=2*BORE,wall=wall,height=height,blade_count=13,evaluated_radius=R,tilt_deg=math.degrees(ANG),
                       centers=[vec(o.location) for o in mounts],axis=vec(Q@Z),minimum_radial_gap=mounts[0]['blade_tip_clearance_m'],min_stator_gap=mounts[0]['minimum_stator_clearance_m']),
             ground_local_m=ZERO,skis=skis,clearance={f:clearance(full,SK['frames'][f]['matrix']) for f in ['565','592']})
    for v in ret['clearance'].values():assert min(s for k,s in v.items() if k.endswith('_m'))>0
    print('AIRFRAME',ret,flush=True);return ret

def set_render():
    r=S.render;r.engine='CYCLES';cy=S.cycles;pref=C.preferences.addons['cycles'].preferences
    pref.compute_device_type='CUDA';pref.get_devices()
    for d in pref.devices:d.use=d.type=='CUDA' and '2070 SUPER' in d.name
    names=[d.name for d in pref.devices if d.use];assert len(names)==1
    cy.device='GPU';cy.samples=24;cy.use_adaptive_sampling=False;cy.use_denoising=True;cy.denoiser='OPENIMAGEDENOISE';cy.use_auto_tile=True;cy.tile_size=512
    cy.max_bounces=4;cy.diffuse_bounces=2;cy.glossy_bounces=2;cy.seed=218;cy.use_animated_seed=False
    r.use_motion_blur=False;r.use_border=False;r.use_crop_to_border=False;r.use_persistent_data=False
    r.use_compositing=False;r.use_sequencer=False;r.film_transparent=False;r.dither_intensity=1
    r.resolution_x=1024;r.resolution_y=576;r.resolution_percentage=100;r.pixel_aspect_x=1;r.pixel_aspect_y=1
    im=r.image_settings;im.file_format='PNG';im.color_mode='RGB';im.color_depth='8';im.compression=24;im.color_management='FOLLOW_SCENE'
    vs=S.view_settings;vs.view_transform='AgX';vs.look='AgX - Medium High Contrast';vs.exposure=.06;vs.gamma=1;vs.use_white_balance=False;vs.use_curve_mapping=False
    for vl in S.view_layers:vl.material_override=None;vl.cycles.use_denoising=True
    return names[0]

def light(name,pos,target,energy,size,color,kind='AREA'):
    lamp=D.lights.new(name,kind);lamp.energy=energy;lamp.color=color
    if kind=='SUN':lamp.angle=radians(14)
    else:lamp.shape='DISK';lamp.size=size
    o=linked(name,lamp);o.location=pos;o.rotation_euler=(V(target)-V(pos)).to_track_quat('-Z','Y').to_euler();return o

def sky(strength=.65):
    w=D.worlds.new('North light');w.use_nodes=True;S.world=w
    bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND');bg.inputs[0].default_value=(.77,.83,.927,1);bg.inputs[1].default_value=strength

def build():
    global D,O,C,S,root,group,collection,W,M,G,wall,height,slim,tag
    bpy.ops.wm.read_factory_settings(use_empty=True);D=bpy.data;O=D.objects;C=bpy.context;S=C.scene;S.name='AX 218  |  Form study'
    C.preferences.filepaths.temporary_directory=str(TMP)+os.sep;C.preferences.filepaths.save_version=0;C.preferences.filepaths.use_auto_save_temporary_files=False
    assert not D.filepath
    W=porcelain(WHITE,(.70,.72,.75),.46,True);G=porcelain(DARK,(.14,.16,.19),.22);M=porcelain(GREY,(.36,.39,.43),.40)
    models={}
    for i,tag in enumerate(NAMES):
        slim=bool(i);wall=.89*(.74 if slim else 1);height=2.24*(.735 if slim else 1)
        group=collection=D.collections.new(tag);S.collection.children.link(group)
        root=linked(tag,None);root.empty_display_type='PLAIN_AXES';root.empty_display_size=1.
        root['origin']='Atlas local space | forward +X | Atlas scale 0.70 applied by parent only';root['R17_contact']=ZERO
        fuselage();lifting_surfaces();turbines();landing();models[tag]=metrics()
        root.location=V((.81,1.13,0)).normalized()*(i-.5)*38.8
    save(TMP/'models.json',models)
    collection=D.collections.new('00  Studio');S.collection.children.link(collection);root=None;tag='Studio'
    floor=porcelain('Studio / Warm limestone',(.36,.382,.406),.73)
    mesh('Seamless floor',[(x,y,ZERO-.001) for x,y in [(-1800,-1800),(1800,-1800),(1800,1800),(-1800,1800)]],[(0,1,2,3)],floor,smooth=False)
    sky(.34);light('Soft key',(13,-9,22),(0,0,0),2.12,0,(1,.965,.92),'SUN')
    light('Cool softbox',(7,-19,23),(0,0,0),3050,18,(.74,.855,1))
    light('Warm rim',(-15,16,18),(0,0,1),7500,15,(1,.90,.78))
    light('Strip',(-22,-9,9),(0,0,1),2220,13,(.94,.967,1))
    cam=linked('Studio / Twin review',D.cameras.new('Review 50'));cam.data.lens=50;cam.data.sensor_fit='HORIZONTAL';cam.data.clip_end=5000;S.camera=cam
    cam.location=(82.8,-59.4,47.0);cam.rotation_euler=(-cam.location).to_track_quat('-Z','Y').to_euler()
    set_render();S.render.filepath=str(OUT/'Studio_Review.png')
    for area in C.screen.areas:
        if area.type=='VIEW_3D':
            r=area.spaces.active.region_3d;r.view_location=(0,0,0);r.view_distance=62;r.view_rotation=cam.rotation_euler.to_quaternion()
            area.spaces.active.overlay.show_overlays=False;area.spaces.active.shading.color_type='MATERIAL';area.spaces.active.shading.show_cavity=True
    C.view_layer.update()
    assert not D.filepath and DST.resolve()==DST and DST!=SRC and (not DST.exists() or not DST.samefile(SRC))
    assert bpy.ops.wm.save_as_mainfile(filepath=str(DST),compress=True,copy=True,relative_remap=False)=={'FINISHED'}
    assert not D.filepath
if job=='build':build()


def render_to(p):
    assert p.parent==TMP and p.suffix=='.png'
    S.render.filepath=str(p);t=time.perf_counter()
    assert bpy.ops.render.render(write_still=True)=={'FINISHED'}
    return round(time.perf_counter()-t,4)

def selected(ids):return [i for i in ids if len(args)<2 or i in [int(v) for v in args[1].split(',')]]
def studio():
    assert Path(D.filepath)==DST
    gpu=set_render();cam=S.camera;roots=[O[n] for n in NAMES];r=S.render
    for o in roots:o.location=(0,0,0)
    C.view_layer.update();geo=C.evaluated_depsgraph_get()
    clouds=[]
    for top in roots:
        pts=[]
        for o in top.children_recursive:
            if o.type!='MESH':continue
            e=o.evaluated_get(geo);pts.append(verts(e,e.matrix_world))
        clouds.append(np.vstack(pts))
    allv=np.vstack(clouds);cam.data.lens=50;cam.data.sensor_width=36;cam.data.sensor_fit='HORIZONTAL'
    for id in selected(range(1,5)):
        side=id==3
        r.resolution_x,r.resolution_y=(1024,288) if side else (512,576)
        if id==4:rot=Matrix((-Y,X,Z)).transposed()
        else:
            eye={1:(1.13,-.81,.641),2:(-.956,-.755,.53),3:(0,-1,0)}[id]
            rot=V(eye).to_track_quat('Z','Y').to_matrix()
        cam.rotation_euler=rot.to_euler();v=allv@np.asarray(rot);lo,hi=v.min(0),v.max(0);center=(lo+hi)*.5
        if id in [1,2]:
            cam.data.type='PERSP';dist=53.
            for k in range(15):
                proj=(v[:,:2]-center[:2])/(dist+center[2]-v[:,2:3])/.72
                center[:2]+=(proj.min(0)+proj.max(0))*.5*dist*.72
                dist*=np.ptp(proj,axis=0)[0]/.917
        else:
            cam.data.type='ORTHO';dist=74
            cam.data.ortho_scale=39.8 if side else 42.5
        cam.location=rot@V(center+[0,0,dist]);cam.data.dof.use_dof=False
        meta=dict(stem=STEMS[id-1],device=gpu,view=cam.data.type,angle=id,subframes=[],camera_matrix=None,
                  lens_mm=50 if id<3 else None,ortho_width=cam.data.ortho_scale if id>=3 else None)
        for i,k in enumerate(NAMES):
            for n in NAMES:D.collections[n].hide_render=n!=k
            C.view_layer.update();meta['camera_matrix']=mat(cam.matrix_world)
            t=render_to(TMP/f'panel_{id}_{i}.png');meta['subframes'].append(dict(name=k,seconds=t))
        meta['seconds']=round(sum(m['seconds'] for m in meta['subframes']),4);save(TMP/f'image_{id}.json',meta)
if job=='studio':studio()


def is_weather(o):
    if o.type=='VOLUME' or o.name.startswith(('R21 / Pelting','R21 / OTS Ridge Spindrift')):return True
    if any(c.name.startswith(('07 ','24 ','26 ','44 ','55 ','67 ','96 ','R18 /','R20 /','R21 / Storyboard Pelting','R21 / OTS Foreground Ridge')) for c in o.users_collection):return True
    m=o.active_material
    return bool(m and m.name.startswith(('trail','Soft-focus flake','Aircraft ice crystals','MX / wind ','cloud','Blowing snow /','Ice / SnowBanner','Ice / Entrained ice')))

def insert():
    global collection
    assert Path(D.filepath)==SRC
    source=O['Atlas'];children=set(source.children_recursive);hidden=[]
    for marker in S.timeline_markers:marker.camera=None
    for o in list(S.objects):
        if o.type=='LIGHT' or (o in children and o.type!='EMPTY') or is_weather(o):
            for prop in ('hide_viewport','hide_render'):
                o.driver_remove(prop);setattr(o,prop,True)
            hidden.append(o)
    # Remap geometry-node prototype materials too. The append comes AFTER this remap,
    # keeping aircraft glass, turbine blades and struts on their dedicated clay values.
    clay=porcelain(WHITE+' / Architecture',(.70,.72,.75),.46,True)
    # Hold a small, camera-only fill at the overlapping steelwork in the door channel.
    tree=clay.node_tree;bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Emission Color'].default_value=(.66,.69,.73,1)
    path=tree.nodes.new('ShaderNodeLightPath');fac=tree.nodes.new('ShaderNodeMath');fac.operation='MULTIPLY';fac.inputs[1].default_value=.113
    tree.links.new(path.outputs['Is Camera Ray'],fac.inputs[0]);tree.links.new(fac.outputs[0],bs.inputs['Emission Strength'])
    for material in list(D.materials):
        if material!=clay and material.users:material.user_remap(clay)
    with D.libraries.load(str(DST),link=False) as (src,dst):
        assert all(k in src.collections for k in NAMES);dst.collections=NAMES[:]
    for col in dst.collections:
        S.collection.children.link(col)
        obj=O[col.name];obj.parent=source;obj.matrix_parent_inverse=I;obj.matrix_basis=I
    gpu=set_render();sky(.53);collection=D.collections.new('Studio | In situ');S.collection.children.link(collection)
    light('Skylight',(-7,-13,18),(0,0,0),2.05,0,(1,.967,.92),'SUN')
    light('Apron softbox',(-70,-396,88),(-40,-384,77),4500,17,(.83,.91,1))
    light('Bay overhead',(-44,-377,89.5),(-46,-384,79),2150,13,(1,.925,.835))
    light('S05 bounce',(-155,-379,93),(-145,-384,81),2600,12,(1,.952,.871))
    light('S05 key',(-159,-397,85),(-145,-384,82),1500,11,(.88,.932,1))
    S.view_settings.exposure=.02
    for f,ids in [(565,[5,6]),(438,[7,8])]:
        pick=selected(ids)
        if not pick:continue
        ref=SK['frames'][str(f)];cam=O[ref['camera']];S.camera=cam;S.frame_set(f);C.view_layer.update()
        for o in hidden:
            if not o.hide_render:o.hide_render=True
        assert cam.data.dof.use_dof and not any(not o.hide_render for o in S.objects if o.type=='VOLUME')
        assert mat(source.matrix_world)==ref['matrix']
        assert abs(cam.data.lens-ref['lens'])<.0003
        if f==438:assert abs(cam.data.dof.focus_distance-ref['focus_distance'])<.0001
        for id in pick:
            variant=NAMES[(id-1)%2]
            for key in NAMES:
                D.collections[key].hide_render=key!=variant
                for child in O[key].children:
                    if 'source' in child:
                        old=O[child['source']];child.rotation_euler=old.rotation_euler.copy()
                        assert (child.location-old.location).length<.0001
            C.view_layer.update()
            assert mat(O[variant].matrix_world)==mat(source.matrix_world)
            meta=dict(stem=STEMS[id-1],device=gpu,variant=variant,camera=cam.name,frame=f,camera_matrix=mat(cam.matrix_world),
                      source_matrix=mat(source.matrix_world),attached_matrix=mat(O[variant].matrix_world),lens_mm=cam.data.lens,
                      shift=[cam.data.shift_x,cam.data.shift_y],dof=cam.data.dof.use_dof,fstop=cam.data.dof.aperture_fstop,
                      focus_distance=cam.data.dof.focus_distance,focus_object=cam.data.dof.focus_object.name if cam.data.dof.focus_object else None,
                      hidden_objects=len(hidden),volumes_visible=0,weather_visible=0,light_rig=collection.name)
            print('SHOT',meta,flush=True)
            meta['seconds']=render_to(TMP/f'panel_{id}_0.png');save(TMP/f'image_{id}.json',meta)
            assert mat(cam.matrix_world)==meta['camera_matrix'] and Path(D.filepath)==SRC
if job=='insert':insert()



if job=='check':
    assert Path(D.filepath)==DST
    set_render();S.render.resolution_x=1024;S.render.resolution_y=480
    for n in NAMES:O[n].location=(0,0,0)
    times=[]
    for j,n in enumerate(NAMES):
        for k in NAMES:D.collections[k].hide_render=(k!=n)
        eye=V((22,34,-2.34));cam=S.camera;cam.location=eye;cam.data.lens=60
        cam.rotation_euler=(V((1.4,0,-1.83))-eye).to_track_quat('-Z','Y').to_euler();C.view_layer.update()
        times.append(render_to(TMP/f'gearcheck_{j}.png'))
    save(TMP/'gear.json',dict(seconds=times))

