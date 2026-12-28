"""真实场景临时挂接检查。只在单层共享队列中运行，无保存与渲染操作。"""
import os,sys,traceback,ctypes,time
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from plan import *
from gate import bind_t09
def guard():
    kernel=ctypes.windll.kernel32
    proc=ctypes.c_void_p(-1);pm=ctypes.c_size_t();sm=ctypes.c_size_t()
    need(kernel.GetProcessAffinityMask(proc,ctypes.byref(pm),ctypes.byref(sm)) and pm.value.bit_count()==2,60)
    need(kernel.GetPriorityClass(proc)==0x40 and bpy.app.background and not bpy.context.preferences.filepaths.use_scripts_auto_execute,61)
    need(sys.argv[-2:]==['--cycles-device','CPU'] and not (C/'PAUSE').exists() and not (H/'PAUSE').exists(),62)
def scene_start(file,frame,key):
    need('FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False,use_scripts=False),63)
    s=bpy.context.scene;s.frame_set(frame);bpy.context.view_layer.update()
    r=s.render
    r.engine='CYCLES';r.threads_mode='FIXED';r.threads=2;s.cycles.device='CPU'
    r.compositor_device='CPU';r.use_sequencer=False
    r.use_border=False
    need(s.camera.name==read(C/'review/plan.json')['shots'][key]['camera'] and s.frame_current==frame,64)
    need(all(v.material_override is None for v in s.view_layers),65)
    return s
def baseline(s):
    return [len(s.objects),len(bpy.data.materials),len(bpy.data.node_groups),len(bpy.data.scenes),len(bpy.app.handlers.frame_change_post)]
def check_one(p,n,s):
    if n=='一':
        other=p.apply(s)
        need(other!=s and p.verify(other) and p.apply(s)==other,66)
        p.check_samples(other)
        for local in (6,61,115):
            cam=p.seek(other,local);bpy.context.view_layer.update()
            need(math.dist(cam.matrix_world.translation,p.sample(local)['location'])<.005,67)
        p.revert(other)
    elif n=='三':
        bind_t09(p,s,1498)
        need(p.apply(s) and p.verify(s),68)
        prior=baseline(s)
        need(p.apply(s) and p.verify(s) and baseline(s)==prior,69)
        need(p.restore(s),70)
    elif n=='七':
        need(p.apply(s),71)
        world=s.world
        need(not p.apply(s) and s.world==world,72)
        need(p.rollback(s),73)
    elif n=='二':
        need(p.apply(s) and p.verify(s),74)
        need(p.apply(s) and p.verify(s) and p.restore(s),75)
    else:raise ValueError(76)
def main():
    guard()
    ticket=read(Path(sys.argv[sys.argv.index('--')+1]))
    statefile=H/ticket['report']
    target=read(C/'review/plan.json');file=Path(target['source'])
    need(file.resolve().parent==R and digest(file)==ticket['source']==target['sha256'],77)
    stamp=file.stat().st_mtime_ns
    result={}
    for n,entry in ticket['tasks'].items():
        try:
            guard()
            key={'一':'S02','二':'T06','三':'T09','七':'S03'}[n]
            path=N/n/'patch.py'
            need(digest(path)==entry,78)
            p=loadmod(path,'local_candidate_'+n)
            s=scene_start(file,target['shots'][key]['frame'],key)
            before=baseline(s)
            check_one(p,n,s)
            need(file.stat().st_mtime_ns==stamp and before==baseline(s),79)
            result[n]=dict(ok=True,code=entry)
        except Exception as ex:
            result[n]=dict(ok=False,error=type(ex).__name__,line=[row.lineno for row in traceback.extract_tb(ex.__traceback__)][-5:],
                           reason=ex.args[0] if isinstance(ex,ValueError) and ex.args and type(ex.args[0])==int else 0)
        write(statefile,result)
    need(all(m['ok'] for m in result.values()),80)
if __name__=='__main__':main()
