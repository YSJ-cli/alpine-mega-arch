"""第十三任双向照明复测。只读取既有数值，不打开场景或图像，不接触队列和索引。"""
import os, sys, json, math, hashlib, io, contextlib, ctypes
from pathlib import Path
from collections import Counter
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
if os.name=='nt' and __name__=='__main__':
    kernel=ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype=ctypes.c_void_p
    kernel.SetPriorityClass.argtypes=(ctypes.c_void_p,ctypes.c_ulong)
    if not kernel.SetPriorityClass(kernel.GetCurrentProcess(),0x40):raise RuntimeError()
import numpy as np
ROOT=Path(__file__).resolve().parent
SOURCES={"101": ["第十任分层受光报告.json", "0696bbdf3921e970df1aec7abe16ba1d458057d9604b05acf005979322c4514c"], "69": ["第十一任逆光分层受光报告.json", "f223c3a4a65300ecf71c4d2fa4269a1b01e78f69bb4ec98d4038c71aa1a1ffb1"]}
def data(i):
    fn,sha=SOURCES[str(i)]
    file=ROOT/fn
    raw=file.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError()
    return json.loads(raw.decode('utf-8-sig'))
def at(x,k):return list(x.values())[k] if isinstance(x,dict) else x[k]
def safe(x):
    if isinstance(x,dict):return {k:safe(v) for k,v in x.items()}
    if isinstance(x,(list,tuple,np.ndarray)):return [safe(z) for z in x]
    if isinstance(x,(bool,np.bool_)):return bool(x)
    if isinstance(x,(int,np.integer)):return int(x)
    if isinstance(x,(float,np.floating)):
        if not math.isfinite(x):raise ValueError()
        return round(float(x),9)
    return x
def unit(v):
    a=np.asarray(v,float)
    return a/np.linalg.norm(a,axis=-1,keepdims=True)
def angle(a,b):return np.degrees(np.arccos(np.clip(np.sum(a*b,axis=-1),-1.,1.)))
def check(ok):
    if not ok:raise ValueError()
def basis(n):
    ref=np.array([0.,0.,1.]) if abs(n[2])<.92 else np.array([1.,0.,0.])
    t=unit(np.cross(n,ref))
    return t,np.cross(n,t)

def rays(n,k=32,side=None):
    a=int(np.argmax(np.abs(n)))
    f=np.full(3,n[a]);f[a]=n[a]-n.sum()
    t=unit(f)
    b=np.cross(n,t)
    i=np.arange(k)
    r=np.sqrt((i+.5)/k)
    phi=i*2.399963229728653
    if side is None:
        return np.sqrt(1-r*r)[:,None]*n+r[:,None]*(np.cos(phi)[:,None]*t+np.sin(phi)[:,None]*b)
    return unit(n+np.tan(np.radians(side))*r[:,None]*(np.cos(phi)[:,None]*t+np.sin(phi)[:,None]*b))


def direct(n,v,ds,a):
    # 各向同性长尾微表面分布、分离式几何衰减和常数单位菲涅耳，仅用于隔离粗糙度和法线。
    # 输入维度为法线组、单点视向和日盘方向。输出为范围内的相对响应，不是实测材质的绝对亮度。
    nv=n@v
    nl=n@ds.T
    h=unit(v+ds)
    nh=np.clip(n@h.T,0,1)
    a2=a*a
    D=a2/(np.pi*((1-nh*nh)+nh*nh*a2)**2)
    def smith(t):
        u=np.clip(t,0.,1.)
        return 2*u/(u+np.sqrt(a2+(1-a2)*u*u))
    return ((D*smith(nl)).mean(1)*smith(nv)/(4*np.maximum(nv,1e-12)))
def ring(n,degrees,k):
    u,w=basis(n)
    a=math.radians(degrees);phi=np.arange(k)*2*math.pi/k
    return np.cos(a)*n+np.sin(a)*(np.cos(phi)[:,None]*u+np.sin(phi)[:,None]*w)
def response(n,v,d,alpha,steps,tol):
    base=direct(n[None],v,d,alpha)[0]
    check(base>0)
    rows=[]
    for a in steps:
        u=ring(n,a,96)
        check(np.min(u@v)>0 and np.min(u@d.T)>0)
        ans=direct(u,v,d,alpha)/base
        spread=np.max(np.abs(ans-1))
        rows.append({'偏转角':a,'最小相对量':ans.min(),'最大相对量':ans.max(),'最大相对变化':spread,
                     '方位加密前后差':max(abs(ans[::2].min()-ans.min()),abs(ans[::2].max()-ans.max())),
                     '越过参考变化':bool(spread>tol)})
    first=next((k for k,t in enumerate(rows) if t['越过参考变化']),len(rows))
    return {'分布宽度':alpha,'未扰动相对响应':base,'首个超过参考变化的抽样角':rows[first]['偏转角'] if first<len(rows) else None,
            '最高连续通过的抽样角':rows[first-1]['偏转角'] if first else 0,'各档':rows}
def evaluate():
    p=Path(__file__).with_name('第十三任双向光照复测.json')
    base=json.loads(p.read_text(encoding='utf-8'))
    check(len(base['逐点'])==17)
    allrows=[];groups=[];props=[]
    steps=[.015625,.03125,.0625,.125,.25,.5,1.,1.5,2.,3.,4.,5.]
    widths=[.025,.05,.10,.20,.40]
    counts=Counter()
    for num,ix in enumerate((101,69)):
        src=data(ix);sun=unit(at(src,14));ang=at(src,15)*.5
        for q in at(src,8):
            if len(q)<21:continue
            hit=at(q,10);n=unit(at(hit,10));v=-unit(at(q,3))
            ref=next(z for z in base['逐点'] if z['帧']==at(src,1) and z['采样格']==[at(q,0),at(q,1)])
            check(np.max(np.abs(n-np.array(ref['世界法线'])))<1e-7)
            direct_count=at(q,15).get('clear',0)
            check(direct_count==ref['日盘通畅方向'] and sum(at(q,15).values())==37)
            item={'帧':at(src,1),'采样格':ref['采样格'],'局部材质组':ref['局部材质组'],
                  '受光判定':ref['受光判定'],'日盘通畅方向':direct_count,'法线连接数':ref['法线连接数'],
                  '常数粗糙度':ref['常数粗糙度'],'镜面偏转下界':ref['镜面命中日盘所需法线偏转下界']}
            mincos=math.degrees(math.asin(np.clip(n@sun,-1,1)))
            check(abs(mincos)>ang+max(steps))
            item['五度内跨越几何受光面']=False
            check(direct_count in (0,37))
            if direct_count==0:
                check(ref['受光判定'] in ('太阳在表面背侧','日盘被挡'))
                item['可见直射项']=0
                item['建议']='保留几何背光约束，复核天空与间接光' if mincos<0 else '保留日盘遮挡，禁止法线单独恢复直射项'
                counts['背面' if mincos<0 else '遮挡']+=1
            else:
                check(ref['受光判定']=='日盘通畅')
                saved=at(at(q,21),0)
                check(len(saved)==37 and all(s[1]=='clear' for s in saved))
                ds=unit([s[0] for s in saved])
                check(np.max(abs(ds-rays(sun,37,ang)))<1.e-5)
                check(np.max(angle(ds,sun))<ang+.001)
                check(np.min(ds@n)>0 and np.min(v@n)>0)
                hs=unit(v+ds)
                true_angles=angle(hs,n)
                item['日盘采样最小半向量夹角']=true_angles.min()
                check(true_angles.min()+.0001>=item['镜面偏转下界'])
                # 利用反射方向转角上界，逐点检验镜面中心能否进入日盘。
                item['五度内可排除镜面中心进入日盘']=item['镜面偏转下界']>5
                item['镜面中心下界余量']=item['镜面偏转下界']-5
                item['最高对照档']=max(steps)
                item['建议']='隔离测量实际着色法线和粗糙度，再核对微表面高光。不可把镜面中心在日盘外误判为没有光泽。'
                item['分布隔离']=[response(n,v,ds,a,steps,.05) for a in widths]
                item['直射漫反射最高相对变化']=float(np.max(abs((ring(n,5.,384)@ds.T).mean(1)/np.mean(ds@n)-1)))
                counts['通畅']+=1
                props.append(item)
            allrows.append(item)
    check(dict(counts)=={'背面':12,'遮挡':2,'通畅':3})
    check(all(t['五度内可排除镜面中心进入日盘'] for t in props))
    for w,width in enumerate(widths):
        group=[p['分布隔离'][w] for p in props]
        tests=[y for v in group for y in v['各档']]
        groups.append({'分布宽度':width,'三点连续通过的最高抽测角':min(t['最高连续通过的抽样角'] for t in group),
                       '所有方位最大相对变化':max(t['最大相对变化'] for t in tests),
                       '方位加密最大差':max(t['方位加密前后差'] for t in tests)})
    return safe({'用途':'几何遮挡固定，以测得的三十七个日盘方向做法线与微表面宽度隔离。通过角仅描述离散测试，不是资产设定或生产放行。真实着色法线、贴图粗糙度、反射遮挡和间接光仍须实测。',
                 '约定':'宽度为分布参数，不是材质面板数值。单位菲涅耳，只比较同点归一量。百分之五为本轮诊断参考，不改变原验收标准。',
                 '固定照明判定':dict(counts),'法线偏转测试档':steps,'每档方位数':96,'日盘方向数':37,
                 '对比结论':groups,'逐点':allrows})
def encode(report):
    return json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
if __name__=='__main__':
    try:
        payload=encode(evaluate())
        dest=Path(__file__).with_suffix('.json')
        if dest.exists():check(dest.read_text(encoding='utf-8')==payload)
        elif sys.argv[1:]==['保存核验']:
            with dest.open('x',encoding='utf-8',newline='\n') as out:out.write(payload)
        print('法线对照通过')
    except Exception:
        print('法线对照未通过')
        sys.exit(1)
