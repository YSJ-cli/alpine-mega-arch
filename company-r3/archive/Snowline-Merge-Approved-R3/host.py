from source import *
import bpy as b,numpy as np,time
import lens_r2 as lens,combined as flow,light11 as light
from bridge import base as cp,host as hh
db=b.data
def stage(*x):print('STAGE',*x,flush=True)
def start(path):
    need(b.app.background and b.app.version==(5,3,1) and '--disable-autoexec' in sys.argv and '--offline-mode' in sys.argv,'offline 5.3.1')
    pref=b.context.preferences
    pref.use_preferences_save=False
    paths=pref.filepaths
    paths.use_auto_save_temporary_files=False
    paths.file_preview_type='NONE'
    paths.save_version=0
    paths.temporary_directory=str(D/'tmp')
    for k in ('use_load_ui','use_scripts_auto_execute'):
        if hasattr(paths,k):setattr(paths,k,False)
    if hasattr(pref.system,'use_gpu_subdivision'):pref.system.use_gpu_subdivision=False
    need(Path(b.app.tempdir).resolve().is_relative_to(D),'blender temp')
    need(read(L/'check_status.json')['exit']==0 and read(L/'verification.json')['status']=='technical_pass_only','lens release')
    if path==B:
        need(sha(B)==read(D/'check/inputs.json')[B.relative_to(D.parent).as_posix()]['sha256'],'09B')
    stage('open',path==B)
    need('FINISHED' in b.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False),'open')
    need(Path(db.filepath)==path and paths.file_preview_type=='NONE','open state')
    s=b.context.scene
    stage('loaded',len(db.scenes),len(s.objects),len(db.images),len(db.libraries),s.frame_current)
    return s
def ad(o):
    a=o.animation_data
    if not a:return {}
    return {'action':a.action.name if a.action else None,'nla':len(a.nla_tracks),'drivers':[[fc.data_path,fc.array_index,fc.driver.expression,fc.driver.is_valid] for fc in a.drivers]}
def deps():
    uu=[]
    for im in db.images:
        if im.source not in ('GENERATED','VIEWER') and not im.packed_file:
            uu.append([im.name,im.source,im.filepath,Path(b.path.abspath(im.filepath)).is_file()])
    return {'libs':[i.filepath for i in db.libraries],'unpacked':uu,'packed':sum(bool(im.packed_file) for im in db.images),
         'external':list(b.utils.blend_paths(absolute=True,packed=False,local=True)),
         'others':{k:[[o.name,getattr(o,'filepath',''),bool(getattr(o,'packed_file',None))] for o in getattr(db,k)] for k in ('sounds','movieclips','cache_files','volumes','fonts')}}
def mounts(s,shot,f):
    dg=b.context.evaluated_depsgraph_get()
    cam=s.camera.evaluated_get(dg)
    data=cam.data
    rig=s.objects[cp.SHOTS[shot][3]]
    rw=cp.matrix(rig.evaluated_get(dg).matrix_world)
    cw=cp.matrix(cam.matrix_world)
    need(s.camera.name==cp.SHOTS[shot][2] and cam.data.type=='PERSP','camera name')
    params=dict(fps=s.render.fps/s.render.fps_base,lens_mm=data.lens,sensor_mm=data.sensor_width,aspect=s.render.resolution_x/s.render.resolution_y,shift=(data.shift_x,data.shift_y))
    return rw,cw,params
def surface(s,shot,f):
    rw,cw,params=mounts(s,shot,f)
    dg=b.context.evaluated_depsgraph_get()
    optics=cp.active_optics(dg)
    v,tri=hh.mesh_arrays(db.objects[hh.GLASS].data)
    v=cp.apply_points(np.linalg.inv(rw)@optics[hh.GLASS][1],v)
    return v,tri,cp.native_weather(s,dg,f,shot,cw)

