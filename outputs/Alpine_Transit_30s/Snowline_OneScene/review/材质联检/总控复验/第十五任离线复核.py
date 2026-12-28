# 离线复核。只读已登记的计算输入，禁止图片读写和场景调用。
import ast, collections, ctypes, hashlib, json, math, os, sys, types
from pathlib import Path
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
if os.name=='nt':
    ll=ctypes.windll.kernel32
    h=ctypes.c_void_p(-1)
    a,b=ctypes.c_size_t(),ctypes.c_size_t()
    if not ll.GetProcessAffinityMask(h,ctypes.byref(a),ctypes.byref(b)):raise RuntimeError
    first=a.value & -a.value
    bits=first | ((a.value^first)&-(a.value^first))
    if not ll.SetProcessAffinityMask(h,ctypes.c_size_t(bits)) or not ll.SetPriorityClass(h,0x4000):raise RuntimeError
import numpy as np
ROOT=Path(__file__).resolve().parent
INPUTS=[('第十一任天空散射隔离.py', '7209845d1e888d59ac12d3cb38b04f0cb4a8ca1fc30991253bc7b4d4c418ac0d'), ('第十任曲率天空隔离试验.py', 'ce150398da9d0b91ce01c4ce128d9247bb85c75fbd6de7a56a9a12f8f832edf2'), ('第十任曲率天空隔离试验.py', 'ce150398da9d0b91ce01c4ce128d9247bb85c75fbd6de7a56a9a12f8f832edf2'), ('第十任分层受光报告.json', '0696bbdf3921e970df1aec7abe16ba1d458057d9604b05acf005979322c4514c'), ('第十一任逆光分层受光报告.json', 'f223c3a4a65300ecf71c4d2fa4269a1b01e78f69bb4ec98d4038c71aa1a1ffb1'), ('第十一任天空散射隔离表.json', '9a9fc42a6f0a724977b93436dd3dc9ae1dc9f2a231294c034a2fd254abc09e3d'), ('第十三任法线与遮挡隔离对照.json', 'cacd939be1221d98fe16c99e20d7fb2db099605f826f36deb21f9bfc01b83fa4')]
def data(i):
    f=ROOT/INPUTS[i][0]
    if f.parent!=ROOT or f.suffix not in ('.py','.json'):raise ValueError
    raw=f.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=INPUTS[i][1]:raise ValueError
    return raw.decode('utf-8-sig')
def load(i):return json.loads(data(i))
def records(d):
    if type(d)==list and d and type(d[0])==dict:yield d
    elif type(d)==dict:
        for x in d.values():yield from records(x)
def val(item,j):return list(item.values())[j]
def field(item,j):return list(item.keys())[j]
def data_sources():
    # 沿用只读散射参考函数和双线性插值函数，排除所有入口与写入操作。
    import time,datetime,math,json,os,sys,hashlib,pathlib
    text=data(0)
    for i in (1,2):data(i)
    ctx=dict(locals(),np=np,Path=Path,__file__=str(ROOT/INPUTS[0][0]),__name__='offline')
    tree=ast.parse(text)
    import importlib
    for n in tree.body:
        if isinstance(n,ast.Import):
            for q in n.names:
                if q.name in sys.stdlib_module_names:
                    ctx[q.asname or q.name]=importlib.import_module(q.name)
    funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef)]
    subset=[]
    for n in tree.body:
        if isinstance(n,(ast.Import,ast.ImportFrom)):
            names=[n.module] if isinstance(n,ast.ImportFrom) else [q.name for q in n.names]
            if set(names)<={'__future__','numpy','sys','os','json','math','pathlib','time','hashlib','datetime','statistics','itertools','typing','collections','copy','functools','re'}:subset.append(n)
        if isinstance(n,(ast.Assign,ast.AnnAssign)) or n in funcs[5:9]:
            if any(isinstance(t,ast.Call) and any(u in ast.unparse(t.func) for u in ('write','save','remove','unlink','mkdir','exec','open','copy','replace','system','compile','chdir','loader','eval','import_module')) for t in ast.walk(n)):continue
            subset.append(n)
    exec(compile(ast.Module(subset,type_ignores=[]),'<local>','exec'),ctx)
    return ctx[funcs[6].name](),ctx[funcs[7].name],ctx[funcs[8].name]
def normals():
    points=val(load(6),-1)
    pairs=[load(3),load(4)]
    result=[]
    for d in pairs:
        rays,_,mats=list(records(d))
        assert len(rays)==45 and len(mats)==47
        mk=list(mats[0].keys())
        assert 'normal' in mk[5].lower() and 'rough' in mk[-1].lower()
        assert 'bump' in mk[8].lower()
        frame=[k for k,v in d.items() if type(v) in (int,float) and v in (p[next(iter(p))] for p in points)]
        if len(frame)!=1:raise ValueError
        rows=[p for p in points if val(p,0)==d[frame[0]]]
        seen=collections.Counter()
        for p in rows:
            ray=[r for r in rays if list(r.values())[:2]==val(p,1)]
            if len(ray)!=1 or len(val(ray[0],4))!=1:continue
            hit=val(ray[0],4)[0]
            seen['射线定位']+=1
            assert 'normal' in field(hit,10).lower()
            normal=np.asarray(val(hit,10),float)
            if np.isfinite(normal).all() and abs(np.linalg.norm(normal)-1)<1e-4:seen['命中法线单位长度合格']+=1
            mt=[m for m in mats if m.get(mk[0])==val(hit,3) and m.get(mk[2])==val(hit,1)]
            if len(mt)!=1:continue
            seen['唯一关联材质']+=1
            m=mt[0]
            if m.get(mk[5],0)>0:seen['法线输入有连接']+=1
            if m.get(mk[8]):seen['有凹凸节点记录']+=1
            rough=m.get(mk[-1]) or []
            if len(rough)==1 and type(rough[0]) in (int,float) and math.isfinite(rough[0]) and 0<=rough[0]<=1:
                seen['单一节点粗糙参数']+=1
                old=next((v for k,v in p.items() if '粗糙' in k),None)
                if isinstance(old,(int,float)) and abs(old-rough[0])<=1e-8:seen['原记录与节点数值相等']+=1
            if not rough or all(x is None for x in rough):seen['没有粗糙参数']+=1
            if m.get(mk[5],0)>0 and m.get(mk[8]):seen['法线连接且有凹凸记录']+=1
        result.append({'点数':len(rows),**seen})
    if sum(x['点数'] for x in result)!=len(points):raise ValueError
    return result
def cubic_weights(axis,x,n=4):
    left=np.clip(np.searchsorted(axis,x,side='right')-1,0,len(axis)-2)
    stencil=np.clip(left-(n//2-1),0,len(axis)-n)[:,None]+np.arange(n)
    vals=axis[stencil]
    weights=np.ones_like(vals)
    for i in range(n):
        for j in range(n):
            if i!=j:weights[:,i]*=(x-vals[:,j])/(vals[:,i]-vals[:,j])
    return stencil,weights,left
def tensor(a,b,table,x,y,n=4):
    ii,u,i=cubic_weights(a,x,n)
    jj,v,j=cubic_weights(b,y,n)
    raw=np.einsum('ni,nj,nijc->nc',u,v,table[ii[:,:,None],jj[:,None,:]])
    corners=table[i[:,None]+np.array([0,1,0,1]),j[:,None]+np.array([0,0,1,1])]
    return raw,np.clip(raw,corners.min(1),corners.max(1))
def quality(a,b):
    return np.linalg.norm(a-b,axis=-1)/np.maximum(np.linalg.norm(b,axis=-1),1e-10)
def stats(e):
    return [float(x) for x in np.quantile(e,[.5,.95,1])]
def run():
    ref,grid,linear=data_sources()
    sky=load(5)
    a,b,t=[np.asarray(x,dtype=float) for x in list(sky.values())[1:4]]
    assert t.shape==(97,65,3) and np.all(np.diff(a)>0) and np.all(np.diff(b)>0) and np.all(np.isfinite(t))
    # 近地平线的原表前三个非零高度层须与积分口径一致。只在副本上复算。
    corrected=t.copy()
    corrected[:4]=grid(ref,a[:4],b,112,72)
    anchors=np.meshgrid(a[::8],b[::8],indexing='ij')
    av,bv=(c.ravel() for c in anchors)
    rawcheck,_=tensor(a,b,corrected,av,bv,6)
    assert np.allclose(rawcheck,corrected[::8,::8].reshape(-1,3),atol=1e-12,rtol=1e-12)
    skysets=[]
    for na,nb,sx,sy in [(11,14,.5,.5),(17,19,.37,.61),(17,21,.05,.08),(19,23,.73,.47)]:
        mu=((np.arange(na)+sx)/na)**2
        az=b[0]+(b[-1]-b[0])*((np.arange(nb)+sy)/nb)
        x,y=[v.ravel() for v in np.meshgrid(mu,az,indexing='ij')]
        truth=grid(ref,mu,az,112,72).reshape(-1,3)
        lo=linear(a,b,t,x,y)
        hi,clip=tensor(a,b,t,x,y)
        assert np.isfinite([truth,lo,hi,clip]).all()
        el,eh,ec=[quality(v,truth) for v in (lo,hi,clip)]
        fail=eh>=el
        higher,_=tensor(a,b,t,x,y,6)
        e5=quality(higher,truth)
        # 同时比较独立散射计算和插值误差，保留每个不改善的方向。
        assert np.isfinite(e5).all()
        assert not np.any(higher<0)
        candidate,_=tensor(a,b,corrected,x,y,6)
        et=quality(candidate,truth)
        second=grid(ref,mu,az,128,96).reshape(-1,3)
        assert np.isfinite(second).all()
        echeck=quality(candidate,second)
        hcheck=quality(hi,second)
        lcheck=quality(lo,second)
        assert np.all(candidate>=0) and np.all(np.isfinite(et))
        exc=np.where(fail | (et>=eh) | (et>=el) | (echeck>=hcheck) | (echeck>=lcheck))[0]
        exceptions=[{'高度方向分量':float(x[k]),'方位角弧度':float(y[k]),'线性相对误差':float(el[k]),'三次相对误差':float(eh[k]),'五次相对误差':float(e5[k]),'校正相对误差':float(et[k]),'加密积分三次误差':float(hcheck[k]),'加密积分线性误差':float(lcheck[k]),'加密积分校正误差':float(echeck[k])} for k in exc]
        
        skysets.append({'方向数':len(x),'独立三次未优于线性':int(fail.sum()),'线性':stats(el),'三次':stats(eh),'限幅':stats(ec),'限幅改善原未优方向':int(np.sum(fail&(ec<eh))),'限幅优于线性':int(np.sum(ec<el)),'五次':stats(e5),'五次优于三次':int(np.sum(e5<eh)),'五次改善三次未优方向':int(np.sum(fail&(e5<eh))),'五次优于线性':int(np.sum(e5<el)),'校正五次':stats(et),'校正优于三次':int(np.sum(et<eh)),'校正改善三次未优方向':int(np.sum(fail&(et<eh))),'校正优于线性':int(np.sum(et<el)),'加密积分校正':stats(echeck),'加密积分三次':stats(hcheck),'加密积分线性':stats(lcheck),'加密积分优于三次':int(np.sum(echeck<hcheck)),'加密积分优于线性':int(np.sum(echeck<lcheck)),'加密积分原三次未优方向':int(np.sum(hcheck>=lcheck)),'加密积分改善原未优方向':int(np.sum((hcheck>=lcheck)&(echeck<hcheck))),'未改善方向明细':exceptions})
    return {'来源核对':normals(),'独立方向复算':skysets,'高度层相对偏差上界':np.max(quality(corrected[:4],t[:4]),axis=1).tolist(),'原表未改':bool(np.array_equal(t,np.asarray(val(load(5),3))))}

def verify(out):
    a,b=out['来源核对']
    assert a['点数']==3 and b['点数']==14
    assert all(x['点数']==x['唯一关联材质']==x['射线定位']==x['命中法线单位长度合格'] for x in (a,b))
    assert a['原记录与节点数值相等']==3 and b['没有粗糙参数']==14
    assert out['原表未改']
    assert sum(x['方向数'] for x in out['独立方向复算'])==1271
    out['判定']={'原准入放行':False,'实测着色法线已证实':False,'实测粗糙度已证实':False,'原未改善方向逐一复现':False,'采用候选':False,'允许正片':False}
    out['口径']='独立离线方向组。误差为三通道差向量范数除以参考范数，汇总依次为中位、九十五分位、最大。原记录未包含逐方向坐标，不与独立复算混计。'
    out['边界']='同一散射模型两种积分密度，只检验插值。几何命中单位向量及节点常量不能证明实测着色法线与粗糙度。'
    return out
if __name__=='__main__':
    try:
        obj=verify(run())
        dest=Path(__file__).with_suffix('.json')
        payload=json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
        if dest.exists():
            if json.loads(dest.read_text(encoding='utf-8'))!=obj:raise ValueError
        else:
            with dest.open('x',encoding='utf-8',newline='\n') as stream:stream.write(payload)
    except Exception:
        sys.exit(1)
