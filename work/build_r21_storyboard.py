"""R21. python -B work/build_r21_storyboard.py [baseline|build|verify|check]."""
import sys, os, hashlib, subprocess, json, math, datetime
from pathlib import Path
ROOT = Path('D:/alpine-mega-arch')
BASE = ROOT/'outputs/Alpine_Transit_30s'
WORK, TMP = ROOT/'work', ROOT/'.tmp'
OUT = BASE/'storyboard_r21_1k'
GUARD = OUT/'r21_protected.json'
AUDIT = OUT/'r21_build_audit.json'
SRC = BASE/'MX_assets_r20_blizzard.blend'
DST = BASE/'MX_assets_r21_storyboard.blend'
SUNSET = BASE/'MX_assets_r19_final.blend'
BLENDER = Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
SCOUT = BASE/'angles_r20_scout'
CAM = {'S01':'S01 / OTS Explorer','S03':'S03 / N02B Underarch','S05':'S05 / N04 Atlas Nacelle'}
RANGE = dict(S01=(642,666,702),S03=(262,286,310),S05=(414,438,462))

def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,data):
    assert p.resolve().is_relative_to(ROOT)
    t = p.with_suffix('.json.tmp')
    t.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    t.replace(p)

def fingerprint(p):
    stat=p.stat()
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(4194304),b''): h.update(block)
    sec,ns=divmod(stat.st_mtime_ns,10**9)
    utc=datetime.datetime.fromtimestamp(sec,datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')+f'.{ns:09d}Z'
    return dict(sha256=h.hexdigest(),bytes=stat.st_size,mtime_ns=stat.st_mtime_ns,mtime_utc=utc)

def protect(stage):
    tags='16 17_p0fix 18_atmo_turb 18_2_clouds 18_3_clouds_scale 19_step3_mats_cables 19_step4_lights 19_final 20_blizzard'.split()
    paths=[BASE/f'MX_assets_r{tag}.blend' for tag in tags]+[WORK/f'render_angles_r{n}.py' for n in (17,19)]
    snap={str(p):fingerprint(p) for p in paths}
    assert len(snap)==11 and OUT.resolve()==OUT
    if not GUARD.exists():
        assert stage in ('baseline','build')
        OUT.mkdir(exist_ok=True)
        write(GUARD,dict(before=snap))
    state=read(GUARD)
    unchanged=state['before']==snap
    if stage=='check' or not unchanged:
        state.update(after=snap,unchanged=unchanged,checked_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        write(GUARD,state)
    assert unchanged, 'Protected source mismatch'
    print(stage,'11/11 protected sources OK',flush=True)
    return state

def environment():
    assert TMP.resolve()==TMP and not TMP.is_symlink() and not TMP.is_junction()
    TMP.mkdir(exist_ok=True)
    for k in ('TEMP TMP TMPDIR USERPROFILE APPDATA LOCALAPPDATA XDG_CACHE_HOME XDG_CONFIG_HOME XDG_DATA_HOME XDG_STATE_HOME BLENDER_USER_RESOURCES BLENDER_USER_CONFIG BLENDER_USER_DATAFILES BLENDER_USER_SCRIPTS BLENDER_USER_EXTENSIONS BLENDER_USER_CACHE CUDA_CACHE_PATH OPTIX_CACHE_PATH OIIO_CACHE_PATH').split():
        p=TMP if k in ('TEMP','TMP','TMPDIR') else TMP/k.lower()
        p.mkdir(exist_ok=True)
        os.environ[k]=str(p)
    os.environ.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')

def launch(source,script,log,*args):
    environment()
    assert source in (SRC,DST,SUNSET) and log.resolve().is_relative_to(ROOT)
    cmd=[str(BLENDER),'-b','--factory-startup','--offline-mode','--disable-autoexec','--python-exit-code','9',str(source),'-P',str(script),'--',*args]
    with log.open('wb') as f:
        result=subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        print(log.read_text('utf-8',errors='replace')[-2300:],flush=True)
        raise RuntimeError(f'Blender exit {result.returncode} ({log})')

def init_scene(src):
    global bpy,D,C,S,O,V,Q,Euler,world_to_camera_view
    import bpy
    from mathutils import Vector as V, Quaternion as Q, Euler
    from bpy_extras.object_utils import world_to_camera_view
    D,C,S,O=bpy.data,bpy.context,bpy.context.scene,bpy.data.objects
    assert bpy.app.background and bpy.app.version==(5,3,1) and Path(D.filepath).resolve()==src
    assert not C.preferences.filepaths.use_scripts_auto_execute
    assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    C.preferences.filepaths.use_auto_save_temporary_files=False
    C.preferences.filepaths.temporary_directory=str(TMP)
    C.preferences.filepaths.save_version=0
    assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    assert all(Path(os.environ[k]).resolve()==TMP for k in ('TEMP','TMP'))
    sys.path.insert(0,str(WORK))
    print('SCENE',D.filepath,bpy.app.tempdir,flush=True)


def scout_module():
    # Import just the reference modelling/shading functions. Their CLI entry
    # points have their own fixed nine-file guards and must never be run here.
    import importlib
    argv=sys.argv
    try:
        sys.argv=argv[:1]
        scout=importlib.import_module('scout_storyboard_angles')
    finally: sys.argv=argv
    for name in ('bpy','C','D','S','O','V','Euler','world_to_camera_view'):
        setattr(scout,name,globals()[name])
    return scout

def collection(name):
    c=D.collections.new('R21 / '+name)
    S.collection.children.link(c)
    return c

def inventory():
    import build_r19_step5_cam_comp as s5
    import build_r19_step4_lights as s4
    a=s5.actions()
    assert a==read(s5.AUDIT)['before_actions']
    assert len(a)==6 and sum(x['keys'] for x in a.values())==5124 and sum(len(x['channels']) for x in a.values())==42
    geo=read(s4.S3)['geometry']
    strands=[O[x['name']] for x in geo['strands']]
    clamps=[O[x['name']] for x in geo['hardware']['parts']]
    assert len(strands)==32 and len(clamps)==480
    assert len(s4.PLANES)==8 and all(abs(v-.7)<1e-5 for k in s4.PLANES for v in O[k].scale)
    assert len(D.lights)==212 and len(S.compositing_node_group.nodes)==31
    assert len(D.collections['R20 / Blizzard Pelting'].objects)==12
    return dict(camera_actions=a,curves=42,keys=5124,cables=len(strands),clamps=len(clamps),lights=len(D.lights),
        aircraft={n:list(O[n].scale) for n in s4.PLANES},compositor_nodes=31,legacy_pelting=12,
        blink=[l.name for l in D.lights if l.animation_data and l.animation_data.drivers],grids=grids())

def grids():
    for k in ('Front','Foehn'):
        assert not D.materials['R8 / Stormlight / '+k].node_tree.nodes['Material Output'].inputs['Volume'].is_linked
    g={v.name:list(x.name for x in v.grids) if v.grids.load() else [] for v in D.volumes}
    assert len(g)==17 and all('density' in x for x in g.values())
    return g

def ease(t):
    t=max(0,min(1,t))
    return t*t*(3-2*t)

def bezier(ob):
    for l in ob.animation_data.action.layers:
        for s in l.strips:
            for bag in s.channelbags:
                for fc in bag.fcurves:
                    for k in fc.keyframe_points:
                        k.interpolation='BEZIER'
                        k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
                    fc.update()

def hero(scout):
    import mathutils
    argv=sys.argv
    try:
        sys.argv=argv[:1]
        import scout_ots_explorer as h
    finally:sys.argv=argv
    for name in ('bpy','C','D','S','O','V','Euler','world_to_camera_view'):setattr(h,name,globals()[name])
    h.Matrix,h.Quaternion,h.cast=mathutils.Matrix,Q,scout.cast
    h.X,h.Y,h.Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
    S.frame_set(666)
    h.WATCH=collection('Hero Explorer')
    h.ROOTOBJ,h.HEM,h.WHIP=O['Explorer · 1.75 m'],O['Jacket hem'],O['Whip']
    global ADVANCE
    import ots_ridge_r21 as ridge
    # Stand two steps nearer the drop. The base of the new boot tread is 8.5 cm
    # higher here. Keep the cliff fixed and translate the entire OTS rail.
    ADVANCE=ridge.STEP.copy()
    h.ROOTOBJ.location+=h.ROOTOBJ.parent.matrix_world.to_3x3().inverted()@ADVANCE
    C.view_layer.update()
    h.ORIGIN=h.ROOTOBJ.matrix_world.translation.copy()
    hidden=[o for o in D.collections['10   /   Watch'].objects if o.type=='MESH' and o in h.ROOTOBJ.children_recursive]
    assert len(hidden)==9
    for ob in hidden: ob.hide_render=ob.hide_viewport=True
    h.weather_motion()
    h.materials()
    ground=[h.cast(h.ROOTOBJ.matrix_world@V((s*.159,s*.064,.49)),-h.Z,2) for s in (-1,0,1)]
    terrain=ridge.build(collection('OTS Foreground Ridge'),h.ROOTOBJ)
    print('RIDGE',terrain,flush=True)
    head=h.hood()
    h.parka();feet=h.boots();h.pack();h.radio()
    C.view_layer.update()
    terrain['foot_contact']=ridge.feet_check(feet)
    # Two partially overlapping eased movements, preserving the scout rig.
    head.rotation_mode='QUATERNION'
    for f in range(654,691,2):
        rise=ease((f-654)/34)
        turn=ease((f-658)/32)
        head.rotation_quaternion=Euler(tuple(map(math.radians,(3+4*rise,-3.5+.35*math.sin(math.pi*rise),7.44+3*turn)))).to_quaternion()
        head.keyframe_insert('rotation_quaternion',frame=f)
    bezier(head)
    for i,name in enumerate(('amber','ruby')):
        n=next(n for n in h.M[name].node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        light=n.inputs['Emission Strength']
        base=light.default_value
        for f in range(600,727,2):
            x=(f-604-2*i)*math.tau/38
            light.default_value=base*(1+.055*math.sin(x)+.018*math.sin(2*x-.7))
            light.keyframe_insert('default_value',frame=f)
        bezier(h.M[name].node_tree)
    C.view_layer.update()
    return dict(objects=len(h.BUILT),meshes=sum(o.type=='MESH' for o in h.BUILT),hidden=[o.name for o in hidden],
        materials=list(h.M),underfoot=ground,ridge=terrain,measurements=measure_hero(h),head_degrees=[4,3],head_frames=[654,690],wind_through=726)

def measure_hero(h):
    import numpy as np
    dg=C.evaluated_depsgraph_get()
    def bounds(parent,objects,lower=None,upper=None):
        inv=parent.matrix_world.inverted()
        pts=[]
        for obj in objects:
            if obj.type not in {'MESH','CURVE','FONT'}:continue
            ob=obj.evaluated_get(dg)
            mesh=ob.to_mesh()
            mat=np.array(inv@ob.matrix_world)
            co=np.empty(len(mesh.vertices)*3,dtype='f')
            mesh.vertices.foreach_get('co',co)
            pts.append(co.reshape(-1,3)@mat[:3,:3].T+mat[:3,3])
            ob.to_mesh_clear()
        v=np.vstack(pts)
        if lower is not None:v=v[(v[:,2]>=lower)&(v[:,2]<=upper)]
        return v.min(0),v.max(0)
    crown=O['OTS · Look / crown'];pack=O['OTS · Pack / CR-7 relay']
    a,b=bounds(crown,crown.children);head=b[0]-a[0]
    a,b=bounds(h.ROOTOBJ,crown.children);height=b[2]
    shoulders=[o for o in h.BUILT if 'articulated shell' in o.name or 'welded yoke' in o.name]
    a,b=bounds(h.ROOTOBJ,shoulders,1.36,1.42);width=b[0]-a[0]
    a,b=bounds(pack,pack.children)
    measures=dict(height_m=float(height),head_m=float(head),shoulders_m=float(width),ratio=float(head/width),pack_xyz_m=(b-a).tolist())
    assert 1.81<height<1.83 and .22<=head<=.235 and .58<=width<=.62 and .38<=head/width<=.4,measures
    assert .26<=(b-a)[0]<=.28 and .46<=(b-a)[2]<=.48,measures
    print('HERO DIMENSIONS',measures,flush=True)
    return measures

def create_camera(c,shot,rec):
    name=CAM[shot]
    data=D.cameras.new(name)
    cam=O.new(name,data)
    c.objects.link(cam)
    cam.rotation_mode='QUATERNION'
    data.clip_start,data.clip_end=rec['clip']
    data.sensor_width=rec['sensor_width']
    data.lens=rec['lens']
    data.dof.use_dof=True
    data.dof.aperture_blades=9
    data.dof.aperture_fstop=rec['fstop']
    data.dof.focus_distance=rec['focus_distance']
    return cam

def pose(cam,f,p,q,amp,t):
    # Blender composes delta quaternions in world space. Rotate local shake into world space.
    w=(.68*math.sin(.34*t)+.32*math.sin(.79*t),.71*math.sin(.27*t)+.29*math.sin(.68*t),.8*math.sin(.225*t)+.2*math.sin(.62*t))
    shake=Euler(tuple(math.radians(a*b) for a,b in zip(amp,w))).to_quaternion()
    cam.location=p
    cam.rotation_quaternion=q
    cam.delta_rotation_quaternion=q@shake@q.inverted()
    for path in ('location','rotation_quaternion','delta_rotation_quaternion'):cam.keyframe_insert(path,frame=f)
    return q@shake@V((0,0,-1))

def optics(cam,focus,stop,lens,f):
    d=cam.data
    d.dof.focus_distance=focus
    d.dof.aperture_fstop=stop
    d.lens=lens
    for path in ('dof.focus_distance','dof.aperture_fstop','lens'):d.keyframe_insert(path,frame=f)

def cameras():
    from math import radians as rad
    sc=read(SCOUT/'scout_report.json')['shots']
    ref=read(SCOUT/'ots_scout_report.json')['shots']['B']['camera']
    c=collection('Storyboard Cameras')
    up=V((0,0,1));forward=V((0,0,-1))
    cam=create_camera(c,'S01',ref)
    anchor=V(ref['location']);q0=Q(ref['quaternion_wxyz'])
    assert (anchor-V((-1236.6161,-656.1453,407.548))).length<.001
    anchor+=ADVANCE
    # Ease along asymmetric rails through the exact hero pose. Arc pan keeps
    # shoulder on the left third and eases the pack off-screen.
    for f in range(641,704):
        S.frame_set(f)
        t=max(0,min(1,(f-642)/60))
        if f<=666:
            u=max(0,(f-642)/24)
            k=1-ease(u)-.55*u*u*(1-u)
            x,y,z,yaw=-.35*k,-.25*k,-.04*k,-7.9*k
        else:
            u=min(1,(f-666)/36)
            k=ease(u)+1.44*u*(1-u)**2
            x,y,z,yaw=.20*k,.10*k,.02*k,2.5*k
        p=anchor+q0@V((x,z+.042,-y))
        q=Q(up,rad(yaw-1.05+.24*t))@q0
        axis=pose(cam,f,p,q,(.10,.10,.14),f-666)
        hood=O['OTS · Look / crown'].matrix_world@V((0,-.116,.036))
        pack=O['OTS · Pack / CR-7 relay'].matrix_world@V((.02584,-.14352,.106))
        close=((hood+pack)*.5-p).dot(axis)
        if f==663: locked=close
        pull=ease((f-663)/18)
        # Optical power, rather than metres, controls the visible S-curve of blur.
        focus=close if f<=663 else 1/((1-pull)/locked+pull/1280.)
        optics(cam,focus,2.4+.4*pull,39.5+1.7*pull,f)
    bezier(cam);bezier(cam.data)
    ref=sc['03']
    cam=create_camera(c,'S03',ref)
    anchor=V(ref['location']);q0=Q(ref['quaternion_wxyz'])
    flat=q0@forward;flat.z=0;flat.normalize()
    pitch0=math.degrees(math.asin((q0@forward).z))
    for f in range(261,312):
        t=ease((f-262)/48)
        pitch=28.5+2.5*t+(pitch0-29.75)*4*t*(1-t)
        q=Q(up,rad(1.5-3*t))@q0@Q((1,0,0),rad(pitch-pitch0))
        # Clear the surveyed snow cornice on approach. Return to the exact f286 height.
        lift=16*ease(1-2*t)
        pose(cam,f,anchor+flat*(18*t-9)+up*lift,q,(.16,.15,.12),f-286)
    bezier(cam)
    S.frame_set(438)
    ref=sc['05']
    cam=create_camera(c,'S05',ref)
    anchor=V(ref['location']);q0=Q(ref['quaternion_wxyz'])
    atlas=O['Atlas'];m0=atlas.matrix_world.copy()
    target=V(ref['clearance']['target_ray']['point'])
    local=m0.inverted()@target
    cam['fan_local']=list(local)
    for f in range(413,464):
        S.frame_set(f)
        t=ease((f-414)/48)
        follow=atlas.matrix_world.to_quaternion()@m0.to_quaternion().inverted()
        orbit=Q(up,rad(6*t-3))@follow
        point=atlas.matrix_world@local
        q=orbit@q0
        p=point+orbit@(anchor-target)+(q@forward)*(3*t-1.5)
        axis=pose(cam,f,p,q,(.026,.022,.035),f-438)
        optics(cam,(point-p).dot(axis),2.2,65,f)
    bezier(cam);bezier(cam.data)
    return c


def survey(scout):
    rows={}
    S.render.resolution_x,S.render.resolution_y,S.render.resolution_percentage=1024,576,100
    for shot in ('S03','S05','S01'):
        a,ref,b=RANGE[shot]
        cam=O[CAM[shot]]
        rows[shot]={}
        for f in range(a,b+1):
            S.frame_set(f)
            p=cam.matrix_world.translation.copy();d=-cam.matrix_world.col[2].xyz
            key=f in (a,(a+b)//2,ref,b)
            count=64 if key or shot=='S01' else 8
            for i in range(count):
                z=1-2*(i+.5)/count;r=math.sqrt(1-z*z);ang=2.39996323*i
                hit=scout.cast(p,(r*math.cos(ang),r*math.sin(ang),z),.45)
                assert not hit,(shot,f,hit)
            center=scout.cast(p,d,3000)
            assert not center or center['meters']>{'S01':1.,'S03':100,'S05':18}[shot],(shot,f,center)
            if shot=='S05':
                marks={'fan':O['Atlas'].matrix_world@V(cam['fan_local']),'AX218':O['Stencil / AX 218'].matrix_world.translation.copy()}
                for k,v in marks.items():
                    h=scout.cast(p,v-p,(v-p).length+1)
                    assert not h or h['meters']>(v-p).length-4,(shot,f,k,h)
                assert abs((marks['fan']-p).dot(d)-cam.data.dof.focus_distance)<.005
            elif shot=='S03':marks={'Kestrel':O['Kestrel.0'].matrix_world.translation,'tower':V((0,-35,339))}
            else:marks={'hood':O['OTS · Look / crown'].matrix_world.translation,'pack':O['OTS · Pack / CR-7 relay'].matrix_world@V((.02584,-.14352,.106)),'shoulder':O['Explorer · 1.75 m'].matrix_world@V((.269,-.03,1.406)),'tower':V((0,0,410))}
            px={k:[round(co.x*1024,1),round((1-co.y)*576,1)] for k,v in marks.items() for co in [world_to_camera_view(S,cam,v)]}
            rows[shot][str(f)]=dict(location=list(p),center=center,sphere_rays=count,radius=.45,hits=0,px=px,
                focus=cam.data.dof.focus_distance,lens=cam.data.lens,fstop=cam.data.dof.aperture_fstop)
            if key:print(shot,f,px,center,cam.data.dof.focus_distance,flush=True)
    return rows

def snow():
    import build_r20_blizzard as storm
    import numpy as np
    c=collection('Storyboard Pelting')
    result={}
    for shot,code in [('S01','06'),('S03','03'),('S05','04')]:
        a,f,b=RANGE[shot]
        S.frame_set(f)
        cam=O[CAM[shot]]
        half=np.array([1.,9/16])*cam.data.sensor_width/(2*cam.data.lens)
        w=cam.matrix_world.to_3x3().inverted()@V(storm.W)
        for near in (True,False):
            kind='Near' if near else 'MidNear'
            name=f'R21 / Pelting {shot} / {kind}'
            mat=D.materials[storm.NEAR if near else storm.MID]
            if shot=='S01' and near:
                mat=mat.copy();mat.name='R21 / OTS safety band'
                clip=mat.node_tree.nodes['R20_Near clip']
                clip.inputs['From Min'].default_value=2.35
                clip.inputs['From Max'].default_value=2.6
            # Use the original measured R20.2 ballistic flux, shutter and gust profiles.
            row=storm.build_layer(c,cam,code,w,half,f,near,mat)
            o=next(ob for ob in c.objects if ob.parent==cam and ob.name.startswith('R20 /'))
            o.name=o.data.name=name
            tree=o.modifiers['R20_Flight'].node_group
            tree.name=name
            for prop in ('hide_render','hide_viewport'):
                o.driver_remove(prop);setattr(o,prop,True)
            if shot=='S01' and near:
                low=tree.nodes['R20_Band entrance']
                low.inputs[1].default_value=0
                low.inputs[2].default_value=2.35
            row['object']=name
            assert row['span'][0]<=a-10 and row['span'][1]>=b+10
            result[name]=row
            print(name,row['span'],row['tracks'],flush=True)
    return result

def build():
    init_scene(SRC)
    scout=scout_module()
    info=inventory()
    print('INVENTORY OK',flush=True)
    old=scout.hide_effects()
    # Exclude all storm rigs from physical ray tests, including driven flags.
    drivers=[]
    for o in D.collections['R20 / Blizzard Pelting'].objects:
        for fc in o.animation_data.drivers:
            if fc.data_path=='hide_viewport':
                drivers.append(fc);fc.mute=True;o.hide_viewport=True
    body=hero(scout)
    print('BOOT CONTACT',body['ridge']['foot_contact'],flush=True)
    cameras()
    import ots_ridge_r21 as ridge
    body['ridge']['projection']=ridge.frame_coverage(S)
    rays=survey(scout)
    for ob,value in old:ob.hide_viewport=value
    for fc in drivers:fc.mute=False
    rigs=snow()
    S.frame_set(666)
    C.view_layer.update()
    assert S.camera.name.startswith('M06') and DST.resolve()==DST and (not DST.exists() or DST.stat().st_nlink==1)
    assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(DST),compress=True,relative_remap=False,copy=True,check_existing=False)
    write(AUDIT,dict(source=str(SRC),target=str(DST),inventory=info,hero=body,clearance=rays,pelting=rigs,frame=666))

def verify():
    init_scene(DST)
    a=read(AUDIT)
    assert S.frame_current==666 and inventory()==a['inventory']
    c=D.collections['R21 / Storyboard Pelting']
    assert len(c.objects)==6 and all(o.hide_viewport and o.hide_render and o.parent.name in CAM.values() for o in c.objects)
    assert len(D.collections['R21 / Hero Explorer'].objects)==a['hero']['objects']
    assert all(O[k].hide_render and O[k].hide_viewport for k in a['hero']['hidden'])
    assert all(O[k].animation_data.action.frame_range[1]==726 for k in ('Jacket hem','Whip'))
    for shot,frames in RANGE.items():
        for f in frames:
            S.frame_set(f)
            cam=O[CAM[shot]]
            sample=a['clearance'][shot][str(f)]
            assert (V(sample['location'])-cam.matrix_world.translation).length<.001
            assert abs(cam.data.dof.focus_distance-sample['focus'])<.001
    import ots_ridge_r21 as ridge
    a['m06']=ridge.verify(a['hero']['ridge'],S)
    a.update(reopened=True,blend=fingerprint(DST),version=bpy.app.version_string)
    write(AUDIT,a)
    print('REOPEN VERIFIED',flush=True)

if __name__=='__main__':
    if '--' in sys.argv:
        {'build':build,'verify':verify}[sys.argv[-1]]()
    else:
        stage=sys.argv[1] if len(sys.argv)>1 else 'build'
        assert stage in ('baseline','build','verify','check')
        environment()
        protect(stage)
        if stage=='build':launch(SRC,Path(__file__),OUT/'build.log','build')
        if stage in ('build','verify'):
            launch(DST,Path(__file__),OUT/'verify.log','verify')
            protect('check')
