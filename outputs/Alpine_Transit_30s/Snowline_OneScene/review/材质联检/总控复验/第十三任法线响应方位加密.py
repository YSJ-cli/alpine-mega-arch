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
SOURCES={"69": ["第十一任逆光分层受光报告.json", "f223c3a4a65300ecf71c4d2fa4269a1b01e78f69bb4ec98d4038c71aa1a1ffb1"]}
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

def evaluate():
    prior=json.loads(Path(__file__).with_name('第十三任法线与遮挡隔离对照.json').read_text('utf-8'))
    src=data(69)
    eligible=[x for x in prior['逐点'] if x['受光判定']=='日盘通畅']
    check(len(eligible)==3)
    results=[]; peak=0.; errors=[];bounds=[]
    for e in eligible:
        source=next(p for p in at(src,8) if [at(p,0),at(p,1)]==e['采样格'])
        n=unit(at(at(source,10),10));v=-unit(at(source,3))
        rays0=at(at(source,21),0)
        check(all(r[1]=='clear' for r in rays0) and len(rays0)==37)
        ds=unit([r[0] for r in rays0])
        check(np.max(abs(ds-rays(unit(at(src,14)),37,at(src,15)/2)))<1e-5)
        per=[]
        for block in e['分布隔离']:
            alpha=block['分布宽度']
            base=direct(n[None],v,ds,alpha)[0]
            check(abs(base-block['未扰动相对响应'])<1e-8)
            def bias(tilt,k):
                normals=ring(n,tilt,k)
                check(np.min(normals@v)>0 and np.min(normals@ds.T)>0)
                scale=direct(normals,v,ds,alpha)/base
                return float(abs(scale-1.).max())
            coarse=[bias(v0['偏转角'],96) for v0 in block['各档']]
            check(max(abs(x-y['最大相对变化']) for x,y in zip(coarse,block['各档']))<1e-8)
            limits=[]
            for eps in (.01,.02,.05,.1):
                prev=0.; nxt=None
                for row in block['各档']:
                    if bias(row['偏转角'],384)>=eps:
                        nxt=row['偏转角'];break
                    prev=row['偏转角']
                if nxt is None:
                    limits.append({'变化参考':eps,'下端':prev,'上端':None});continue
                for _ in range(13):
                    mid=(prev+nxt)/2
                    if bias(mid,384)>=eps:nxt=mid
                    else:prev=mid
                check(bias(prev,384)<eps<=bias(nxt,384))
                dense_lo=bias(prev,1536);dense_hi=bias(nxt,1536)
                check(dense_hi>=eps-1e-9)
                check(nxt-prev<.0002)
                widened=False
                if dense_lo>=eps:
                    widened=True
                    # 加密方位后若下界越线，重新把区间夹紧并验证两端。
                    prev=max(0.,prev-.002)
                    check(bias(prev,1536)<eps)
                    for _ in range(10):
                        mid=(prev+nxt)/2
                        if bias(mid,1536)>=eps:nxt=mid
                        else:prev=mid
                lo=bias(prev,1536);hi=bias(nxt,1536)
                check(lo<eps<=hi)
                errors.append(abs(hi-bias(nxt,384)))
                bounds.append(nxt-prev)
                limits.append({'变化参考':eps,'下端':prev,'上端':nxt,'下端相对变化':lo,'上端相对变化':hi,'加密后修订':widened})
            per.append({'分布宽度':alpha,'对照角区间':limits})
        results.append({'采样格':e['采样格'],'局部材质组':e['局部材质组'],'敏感度':per})
    prioritization=[]
    for k in range(4):
        pool=[(a['对照角区间'][k]['下端'],p['局部材质组'],a['分布宽度'],a['对照角区间'][k]) for p in results for a in p['敏感度']]
        best=min(pool,key=lambda t:t[0])
        prioritization.append({'变化参考':best[3]['变化参考'],'敏感组':best[1],'分布宽度':best[2],'复测区间':[best[0],best[3]['上端']]})
    return safe({'范围':'仅对三处日盘全通的几何表面做参数响应分析。保留三十七条实测日盘方向，复用既定五组宽度，检查四个对照变化水平。实际贴图参数未在本轮替换。',
                 '方法':'先比较原有抽样档，再在相邻档之间二分，以一千五百三十六个方位复查端点。角区间为离散方位试验结果，不是全局界或验收标准。',
                 '粗细方位上端响应最大差':max(errors),'最大角区间宽度':max(bounds),'已夹紧区间数':len(bounds),
                 '优先复测':prioritization,'逐项':results})
def encode(report):
    return json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
if __name__=='__main__':
    try:
        payload=encode(evaluate())
        dest=Path(__file__).with_suffix('.json')
        if dest.exists():check(dest.read_text(encoding='utf-8')==payload)
        elif sys.argv[1:]==['保存核验']:
            with dest.open('x',encoding='utf-8',newline='\n') as out:out.write(payload)
        print('方位加密核查通过')
    except Exception:
        print('方位加密核查未通过')
        sys.exit(1)
