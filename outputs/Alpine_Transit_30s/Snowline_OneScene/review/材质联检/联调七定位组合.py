"""总控实机组合核验。启动一次只占一个队列位置，不复制保存工程。"""
import sys,os,traceback,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from plan import *
from probe import guard,scene_start,baseline
from gate import bind_t09
from adapter import install_sky
def prepare(file,row,hashes,diag):
    key=row['key']
    def module(n):
        f=N/n/'patch.py'
        need(digest(f)==hashes[n],120)
        from 联调七定位适配 import install as install_compat
        return install_compat(loadmod(f, 'candidate_' + n),n,s,diag)
    def log(step):
        diag['step']=step
    log('载入')
    frame=row['source']
    s=scene_start(file,math.floor(frame),key)
    native=s
    context=bpy.context
    if key=='S02':
        log('运镜')
        tower=module('一')
        s=tower.apply(native)
        need(tower.apply(native)==s and tower.verify(s),121)
        context.window.scene=s
        context.view_layer.update()
        # 使用副本自己的计算图，在亚帧比较实际矩阵与解析轨迹。
        gaps=[]
        for j in (1,2,30,60,61,90,119,120,row['local']):
            cam=tower.seek(s,j)
            context.view_layer.update()
            obj=cam.evaluated_get(context.evaluated_depsgraph_get())
            target=tower.sample(j)
            gaps.append(math.dist(obj.matrix_world.translation,target['location']))
            rotation=obj.matrix_world.to_quaternion()
            gap=abs(abs(sum(a*b for a,b in zip(rotation,target['quaternion'])))-1)
            diag['arc_count']=len(gaps)
            diag['arc_gap']=max(gaps)
            diag['arc_rot']=gap
            need(gaps[-1]<.001 and gap<.00001,122)
    r=s.render
    r.resolution_x=1024;r.resolution_y=576;r.resolution_percentage=100
    r.pixel_aspect_x=1.;r.pixel_aspect_y=1.;r.use_border=False;r.use_multiview=False
    r.use_sequencer=False
    need(abs(s.frame_current+s.frame_subframe-frame)<.0001,123)
    need(math.dist(s.camera.matrix_world.translation,row['eye'])<.006,124)
    if key=='S03':
        sky=module('七')
        sky.locate(s.world.node_tree)
    log('风雪')
    wind=module('五')
    wind.apply(s)
    before=baseline(s)
    wind.apply(s)
    need(wind.verify(s) and before==baseline(s),125)
    log('日光')
    solar=module('六')
    solar.apply(s);solar.apply(s);solar.verify(s)
    log('云层')
    cloud=module('八');a=cloud.apply(s);b=cloud.apply(s)
    need(list(a.values())[0]>0 and list(b.values())[1]==0,126)
    if key=='S03':
        log('过境')
        install_sky(s,sky,solar)
    if key=='T06':
        log('侧光')
        side=module('二')
        need(side.apply(s) and side.apply(s) and side.verify(s),127)
    if key=='T09':
        log('逆光')
        grade=module('三')
        bind_t09(grade,s,frame)
        diag['domain']=grade._valid_domain(s)
        diag['group']=any(hasattr(s,z) for z in ('compositing_node_group','compositor_node_group'))
        diag['center']=grade.CENTER
        need(grade.apply(s) and grade.verify(s),128)
        before=baseline(s)
        need(grade.apply(s) and grade.verify(s) and before==baseline(s),129)
    if key in ('S02B','S02B_V5_LONG'):
        log('撞雪')
        ice=module('九')
        check=ice.apply(s)
        need(check and check['verified'],130)
        before=baseline(s)
        need(ice.apply(s) and ice.verify(s) and before==baseline(s),131)
        diag['strokes']=check['strokes']
        log('磨损')
        wear=module('十')
        n=wear.apply(s)
        diag['wear']=n
        status=wear.verify(s)
        diag['wear_state']=list(status.values())[:7]
        need(n>0 and wear.apply(s)==0 and status["全部通过"] is True,132)
    log('组合')
    context.view_layer.update()
    need(wind.verify(s) and solar.verify(s),133)
    need(math.dist(s.camera.matrix_world.translation,row['eye'])<.006,134)
    need(s.cycles.device=='CPU' and r.threads==2 and r.threads_mode=='FIXED',135)
    need(all(x.material_override is None for x in s.view_layers),136)
    return s
def main():
    guard()
    ticket=read(Path(sys.argv[sys.argv.index('--')+1]))
    plan=read(C/'review/plan.json');file=Path(plan['source'])
    need(digest(file)==ticket['source']==plan['sha256'],137)
    stamp=file.stat().st_mtime_ns
    out=H/ticket['report']
    results={}
    for key in ticket['keys']:
        diag={}
        try:
            guard()
            data=read(H/'静帧清单.json')
            row=min((r for r in data['rows'] if r['key']==key),key=lambda r:abs(r['source']-plan['shots'][key]['frame']))
            s=prepare(file,row,ticket['tasks'],diag)
            need(file.stat().st_mtime_ns==stamp,138)
            diag.update(ok=True,local=row['local'])
        except Exception as ex:
            diag.update(ok=False,error=type(ex).__name__,line=[t.lineno for t in traceback.extract_tb(ex.__traceback__)][-5:],
                        reason=ex.args[0] if isinstance(ex,ValueError) and ex.args and type(ex.args[0])==int else 0)
        results[key]=diag
        write(out,results)
    need(all(z['ok'] for z in results.values()),139)
if __name__=='__main__':main()
