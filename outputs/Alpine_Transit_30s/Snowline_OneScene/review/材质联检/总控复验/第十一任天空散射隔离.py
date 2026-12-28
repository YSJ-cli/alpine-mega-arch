"""孤立天空散射表。原模型的曲面单次散射，测角插值只供几何联检，不改变世界或实际灯。"""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import numpy as np, math, json, hashlib, runpy, time
from pathlib import Path
D=Path(__file__).resolve().parent
cfg={'control': '边界样本审阅.py', 'source': '第十任分层受光报告.json', 'model': '第十任曲率天空隔离试验.py', 'inputs': {'第十任曲率天空隔离试验.py': 'ce150398da9d0b91ce01c4ce128d9247bb85c75fbd6de7a56a9a12f8f832edf2', '第十任曲率天空隔离试验.json': '7a617bb3cd8a77acd22611afdfeda0bd8329698b6503881b7fd7d371a2f93982', '第十任分层受光报告.json': '0696bbdf3921e970df1aec7abe16ba1d458057d9604b05acf005979322c4514c', '第十任分层定量.json': 'ecf539f726c324d421ba5d5d1453b15d85460e876abc0432c2872ec56ba75b72'}}
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def at(d,i):return list(d.values())[i]
def quant(x):return [float(v) for v in np.quantile(x,[0,.5,.9,.95,.99,1])]
def write(p,d):
    if p.exists():assert read(p)==d
    else:
        with p.open('x',encoding='utf-8') as f:json.dump(d,f,ensure_ascii=False,indent=2,allow_nan=False)
def owner():
    m=runpy.run_path(str(D/cfg['control']),run_name='check')
    def fn(n):return next(v for v in m.values() if getattr(getattr(v,'__code__',None),'co_firstlineno',0)==n)
    assert fn(21)() and not fn(19)()
    for k,h in cfg['inputs'].items():assert sha(D/k)==h
def reference():
    m=runpy.run_path(str(D/cfg['model']),run_name='isolated')
    return next(v for v in m.values() if getattr(getattr(v,'__code__',None),'co_firstlineno',0)==47)
def exact(f,z,azi,n=64,curve=True):
    a=np.stack([f(float(k),azi,curve,n) for k in z])
    assert a.shape==(len(z),len(azi),3) and np.isfinite(a).all() and np.min(a)>=0
    return a
def interp(x,y,v,z,a):
    zz,aa=np.broadcast_arrays(np.asarray(z),np.asarray(a))
    assert zz.min()>=0 and zz.max()<=1.000001 and aa.min()>=0 and aa.max()<=np.pi+.000001
    zz=np.clip(zz,0,1);aa=np.clip(aa,0,np.pi)
    i=np.clip(np.searchsorted(x,zz)-1,0,len(x)-2);j=np.clip(np.searchsorted(y,aa)-1,0,len(y)-2)
    r=((zz-x[i])/(x[i+1]-x[i]))[...,None]
    s=((aa-y[j])/(y[j+1]-y[j]))[...,None]
    return (1-r)*((1-s)*v[i,j]+s*v[i,j+1])+r*((1-s)*v[i+1,j]+s*v[i+1,j+1])
def errors(ref,pred,z=None):
    rel=abs(pred-ref)/np.maximum(1e-9,ref)
    y=np.array([.2126,.7152,.0722])
    lum=abs((pred-ref)@y)/np.maximum(1e-9,ref@y)
    chroma=lambda v:v/v.sum(axis=-1,keepdims=True)
    return {'relative':quant(rel),'luma':quant(lum),'chroma':quant(abs(chroma(pred)-chroma(ref))),
            'channel_bias':list(np.mean((pred-ref)/np.maximum(1e-9,ref),axis=(0,1)))}
def choose(f):
    z=np.unique(np.r_[np.linspace(.0021,.9987,49),np.geomspace(.0001,.1,19),np.linspace(.11,.245,13)])
    a=np.unique(np.r_[np.linspace(.011,np.pi-.007,51),np.geomspace(.00035,.32,15)])
    ref=exact(f,z,a,72)
    candidates=[]
    for kind,ny,nx in [('uniform',32,48),('cluster',32,48),('cluster',48,64),('cluster',64,96),('cluster',96,128)]:
        owner()
        x=np.linspace(0,1,nx+1);y=np.linspace(0,1,ny+1)*np.pi
        if kind=='cluster':
            x=x**2
            y=(y/np.pi)**1.55*np.pi
        lut=exact(f,x,y,72)
        pred=interp(x,y,lut,z[:,None],a[None,:])
        err=errors(ref,pred)
        candidates.append(({'kind':kind,'nx':nx+1,'ny':ny+1,'cells':(nx+1)*(ny+1),**err},x,y,lut))
    # 同一误差准则选择最小表。精度条件仅用于本地插值，不涉及项目验收。
    good=[c for c in candidates if c[0]['relative'][4]<.01 and c[0]['luma'][-1]<.025]
    best=min(good,key=lambda c:c[0]['cells']) if good else min(candidates,key=lambda c:c[0]['relative'][-1])
    return best,[c[0] for c in candidates]
def incident(d,sky,z,a,weights):
    sun=np.array(at(d,14));sun=sun/np.linalg.norm(sun)
    assert abs(np.degrees(np.arcsin(sun[-1]))-10)<.001
    az0=np.arctan2(sun[1],sun[0])
    zz,aa=np.meshgrid(z,a,indexing='ij')
    w=np.repeat(weights[:,None],len(a),axis=1)*np.pi/len(a)
    normals=[]
    for row in at(d,8):
        if len(row)<=10 or not isinstance(at(row,10),dict):continue
        v=-np.array(at(row,3));n=np.array(at(at(row,10),10));n/=np.linalg.norm(n)
        if v@n<0:n=-n
        normals.append(n)
    out=[]
    for n in normals:
        energy=np.zeros(3);clear_angular=0
        for sign in [-1,1]:
            phi=az0+sign*aa
            t=np.sqrt(1-zz**2)
            direction=np.stack((t*np.cos(phi),t*np.sin(phi),zz),axis=-1)
            wt=w*np.maximum(0,direction@n)
            energy+=np.sum(sky*wt[...,None],axis=(0,1))
            clear_angular+=wt.sum()
        out.append({'open_rgb':energy.tolist(),'cosine_fraction':float(clear_angular/np.pi),'analytic_fraction':float(.5*(1+n[2]))})
    return out
def main():
    owner(); f=reference()
    d=read(D/cfg['source']);assert at(d,1)==474 and abs(at(d,15)-.81)<1e-4
    (best,x,y,lut),selection=choose(f)
    owner()
    rng=np.random.default_rng(814)
    z=np.sort(np.r_[rng.uniform(.0001,1,60),rng.uniform(.00001,.036,35),rng.uniform(.127,.22,31)])
    a=np.sort(np.r_[rng.uniform(0,np.pi,63),rng.uniform(0,.35,29)])
    ref=exact(f,z,a,112);coarse=exact(f,z,a,72)
    pred=interp(x,y,lut,z[:,None],a[None,:])
    control=exact(f,z,a,112,False)
    err=errors(ref,pred)
    check=errors(ref,coarse);plane=errors(ref,control)
    assert np.max(abs(interp(x,y,lut,x[:,None],y[None,:])-lut))<1e-9
    assert np.min(pred)>=0
    vals=[]
    for n in [24,48]:
        q,w=np.polynomial.legendre.leggauss(n)
        u=(q+1)*.5;w=w*.5
        phi=(np.arange(3*n)+.5)*np.pi/(3*n)
        r=exact(f,u,phi,96);l=interp(x,y,lut,u[:,None],phi[None,:])
        horizontal=lambda t:np.sum(t.mean(axis=1)*(2*np.pi*u*w)[:,None],axis=0)
        r0=horizontal(r);r1=horizontal(l)
        tilted=incident(d,r,u,phi,w);estimated=incident(d,l,u,phi,w)
        assert len(tilted)==3
        vals.append({'n':n,'horizontal':r0.tolist(),'horizontal_lut':r1.tolist(),'relative':(abs(r0-r1)/r0).tolist(),
            'tilted':tilted,'lut_tilted':estimated,'quadrature':max(abs(t['cosine_fraction']-t['analytic_fraction']) for t in tilted)})
    flow=max(abs(np.array(vals[0]['horizontal'])/np.array(vals[1]['horizontal'])-1))
    tilt=max(abs(a/b-1) for t,q in zip(vals[-1]['tilted'],vals[-1]['lut_tilted']) for a,b in zip(t['open_rgb'],q['open_rgb']))
    assert vals[-1]['quadrature']<.002
    payload={'source':cfg['inputs'],'mu':x.tolist(),'phi':y.tolist(),'rgb':lut.tolist(),'sun_elevation':10.,'angle':.81,
             'scope':'同一太阳高度与同一大气参数，只供本地隔离定量。纵轴为天顶角余弦，横轴为相对太阳方位角的绝对值，弧度。'}
    out=D/'第十一任天空散射隔离表.json'
    report={'type':'曲面单次散射，独立方向验证，未修改场景','chosen':best,'training':selection,'validation':err,
            'reference_convergence':check,'plane_comparison':plane,'n':len(z)*len(a),'open_sky':vals,'flux_convergence':float(flow),
            'inclined_error':float(tilt),'usable':bool(err['relative'][4]<.015 and err['luma'][-1]<.03 and tilt<.005),
            'note':'相对误差分位为最小、中位、九十、九十五、九十九百分位和最大。未遮挡的斜面仅为参照，不估算间接光、地面反弹、云层、雾和多次散射。'}
    owner();write(out,payload)
    report['table']=sha(out);write(D/'第十一任天空散射隔离复验.json',report)
    return report
if __name__=='__main__':main()
