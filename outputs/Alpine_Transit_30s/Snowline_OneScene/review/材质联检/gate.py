"""隔离候选的离线核验，保留原镜绑定的证明，不写专项。"""
from plan import *
import ast, traceback, subprocess, contextlib, io, datetime
from types import SimpleNamespace as Obj
def bind_t09(p, scene, frame):
    q=read(V/'one_scene.json')
    r=read(C/'review/plan.json')
    row=q['shots']['T09'];ref=r['shots']['T09']
    proof=read(V/'S02B_V5_LONG_checked.json')
    need(proof['sha256']==r['sha256']==read(H/'静帧清单.json')['source'] and proof['passed'],31)
    need(proof['scene']==q['scene']==scene.name and scene.camera.type=='CAMERA',32)
    need(frame==scene.frame_current and 1393<=frame<=1578 and
         (row['start'],row['end'],row['frame'],row['source'])==(1393,1578,1498,586),33)
    need(scene.camera.name==row['camera']==ref['camera'] and scene.camera.get('shot_id')=='T09',34)
    track=read(Path(row['document']))['09']['frames'][frame-row['start']]
    need(abs(scene.camera.data.lens-track['l'])<.002 and abs(track['sw']-row['sw'])<.002,35)
    from adapter import projection
    p.CENTER=projection(track)
    need(0<p.CENTER[0]<1 and 0<p.CENTER[1]<1,52)
    identifier=hashlib.sha256((scene.name+'\0'+scene.camera.name).encode('utf8')).hexdigest()
    # 单独加载的候选模块仅绑定已经由总镜表、相机和帧段三重验证的这一对，不改变原补丁。
    p._BINDING=identifier
    need(p._matches(scene),36)
def test3():
    off=loadmod(N/'三/offline.py','grade_fixture')
    p=loadmod(N/'三/patch.py','testgrade')
    orig=p._BINDING
    anchor,_=off.inputs()
    need(hashlib.sha256(('\0'.join(anchor)).encode('utf8')).hexdigest()==orig,37)
    report=off.measurements()
    ratio=float(report['核心亮度比例'])
    need(abs(ratio-.85)<.015 and report['外区最大绝对差']<.0001,38)
    q=read(V/'one_scene.json'); row=q['shots']['T09']
    class Camera(dict):
        type='CAMERA'
        name=row['camera']
        data=Obj(lens=row['expected']['lens_mm'])
    s=Obj(name=q['scene'],camera=Camera(shot_id='T09'),frame_current=1498)
    prior=p._matches(s)
    for fr in range(1393,1579):
        s.camera.data.lens=read(Path(row['document']))['09']['frames'][fr-1393]['l']
        s.frame_current=fr
        bind_t09(p,s,fr)
        need(p._matches(s),39)
    for k in ('T06','T08','S03','S02B','T12'):
        s.frame_current=1498;s.camera['shot_id']=k
        try:bind_t09(p,s,1498)
        except ValueError:pass
        else:raise ValueError(40)
        s.camera.name=q['shots'][k]['camera']
        need(not p._matches(s),41)
        s.camera.name=row['camera']
    return dict(旧镜名直接适用=int(prior),主镜绑定=186,错误镜头拒绝=5,中心线性百分比=round(ratio*100,3),
        外区差值=round(float(report['外区最大绝对差']),6))
def test7():
    sys.path.insert(0,str(N/'七'))
    checker=loadmod(N/'七/verify.py','skychecker')
    r=checker.run()
    need(r['poses']==276 and r['visible']==34 and r['interpolated']==267 and r['drift']<1e-8,42)
    return dict(姿态=r['poses'],太阳入画=r['visible'],子帧=r['interpolated'],跟踪样本=r['track'],远区衰减百分比=round(100*r['reduction'],2))
def test1():
    r=read(N/'一/核验.json')
    need(r['时间']['局部帧数']==120 and r['时间']['首尾源帧']==[181,240],43)
    checks=r['遮挡与净距']
    need(checks['轨迹采样数']==239 and checks['实例射线数']==360 and checks['面片抽测射线数']>=36 and checks['先于目标代理的面片命中数']==0,44)
    a=loadmod(N/'一/patch.py','tower_control')
    samples=[a.sample(1+i*.5) for i in range(239)]
    need(all(0<=e['omega']<1 and abs(e['speed']-a.RADIUS*math.radians(e['omega']))<1e-8 for e in samples) and abs(max(e['speed'] for e in samples)-r['运动']['线速度峰值'])<1e-6,45)
    need(max(abs(sum(x*x for x in e['quaternion'])-1) for e in samples)<1e-6,46)
    return dict(机位抽样=len(samples),实例射线=checks['实例射线数'],提前命中=0)
def testgroup(n):
    d=N/n
    if n=='三':return test3()
    if n=='七':return test7()
    if n=='一':return test1()
    if n=='九':
        a=read(d/'数值验收.json');b=read(d/'视线验收.json')
        for k,count in [('正式',360),('独立',450)]:
            r=a[k];w=b[k]
            need(r['帧数']==w['帧数']==count and r['接触总数']>count and r['最低外间距毫米']>0,53)
            need(r['去重样例']>0 and r['贴合误差']<1e-5 and r['形状重复率']<.001 and r['中心透明覆盖上限']<.1,54)
            need(w['位置最大误差米']<.001 and w['旋转元素最大误差']<.001 and len(w['视线抽样'])>=3,55)
        return dict(双版帧数=810,正式接触=a['正式']['接触总数'],独立接触=a['独立']['接触总数'])
    if n=='五':
        x=read(d/'验证数值.json')
        need(x['正式镜数']==12 and x['独立段帧数']==450 and x['总帧数']==2082 and x['校验点数']>=2082,56)
        need(x['投影最大误差']<1e-3 and x['切点最大位置误差']<1e-5 and x['方向误差']<1e-6,57)
    if n not in ('二','四','五','八','十'):raise ValueError(47)
    runner=d/{'二':'离线验证.py','四':'verify.py','五':'接口模拟.py','八':'verify.py','十':'offline_check.py'}[n]
    result=subprocess.run([sys.executable,'-B','-X','utf8',str(runner)],cwd=d,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,stdin=subprocess.DEVNULL,timeout=150)
    need(result.returncode==0,48)
    return dict(离线验证=1)
def inspect(n):
    d=N/n;files=sorted(d.glob('*.py'));modules={}
    for p in files:
        tree=ast.parse(p.read_text(encoding='utf-8-sig'))
        compile(tree,str(p),'exec')
        modules[p.name]=digest(p)
        for fn in ast.walk(tree):
            if isinstance(fn,ast.Call) and isinstance(fn.func,ast.Attribute):
                need(fn.func.attr not in ['save_as_mainfile','save_mainfile','quit_blender'],49)
    return dict(代码=modules,交件=(d/'交件.md').is_file(),断点=(d/'断点.md').is_file())
def run(groups):
    status=read(H/'专项核验.json') if (H/'专项核验.json').is_file() else {}
    for n in groups:
        try:
            old=status.get(n,{})
            entry=inspect(n)
            need(entry['断点'],50)
            if old.get('代码')==entry['代码'] and old.get('测试版')==digest(Path(__file__)) and old.get('通过') is True:
                entry.update(通过=True,检查=old['检查'])
            elif n in '一二三四五七八九十' and (entry['交件'] or n in '一三七'):
                with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                    stats=testgroup(n)
                need(entry==inspect(n),51)
                entry.update(通过=True,检查=stats)
            else:entry.update(通过=None)
            print(n,'已交件' if entry['交件'] else '在制','脚本',len(entry['代码']),
                ' '.join(k+' '+str(v) for k,v in entry.get('检查',{}).items()))
        except Exception as ex:
            entry=dict(通过=False,异常=type(ex).__name__,位置=[t.lineno for t in traceback.extract_tb(ex.__traceback__)][-4:])
            print(n,'检查未过',*entry['位置'],ex.args[0] if type(ex)==ValueError and type(ex.args[0])==int else 0)
        entry['测试版']=digest(Path(__file__))
        entry['时点']=datetime.datetime.now().isoformat(timespec='seconds')
        status[n]=entry
        write(H/'专项核验.json',status)
if __name__=='__main__':run(sys.argv[1] if len(sys.argv)>1 else '一二三四五六七八九十')
