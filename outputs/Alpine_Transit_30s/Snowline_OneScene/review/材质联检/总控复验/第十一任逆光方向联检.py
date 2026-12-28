"""在新一轮方向数据上独立复核。输出仅限几何直射和散射相对量，不推断最终画面。"""
import os,sys,json,math,runpy,hashlib
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import numpy as np
from pathlib import Path
from collections import Counter
D=Path(__file__).resolve().parent
CFG={'model': '第十一任天空散射隔离.py', 'lut': '第十一任天空散射隔离表.json', 'valid': '第十一任天空散射隔离复验.json', 'src': '第十一任逆光分层受光报告.json', 'rc': '第十一任逆光分层受光退出.json', 'check': '第十一任逆光分层定量.json'}
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def at(d,i):return list(d.values())[i] if isinstance(d,dict) else d[i]
def loaded():
    m=runpy.run_path(str(D/CFG['model']),run_name='isolate')
    m['owner']()
    lut=read(D/CFG['lut']);rep=read(D/CFG['valid'])
    assert rep['usable'] and sha(D/CFG['lut'])==rep['table']
    return m,tuple(np.array(lut[k]) for k in ('mu','phi','rgb'))
def unit(v):
    a=np.array(v,dtype=float);n=np.linalg.norm(a,axis=-1)
    assert np.max(abs(n-1))<.0001
    return a/n[...,None]
def bounds(v,states,excluded):
    good=np.array([s=='clear' for s in states],dtype=bool)
    maybe=np.array([s not in excluded for s in states],dtype=bool)
    assert not np.any(good&~maybe) and np.min(v)>=0
    return np.stack([v[good].sum(axis=0),v[maybe].sum(axis=0)])
def probe(x,sun,diam,fn,lut):
    si=at(x,10);n=unit(at(si,10));vi=-unit(at(x,3))
    if n@vi<0:n=-n
    assert abs(n@sun-at(x,12))<.0001
    records=x['directional11']
    rays=unit([r[0] for r in records['sun11']])
    ds=[r[1] for r in records['sun11']]
    sky=unit([r[0] for r in records['sky11']]);ss=[r[1] for r in records['sky11']]
    assert len(ds)==37 and len(ss)==32 and Counter(ds)==at(x,15) and Counter(ss)==at(x,16)
    assert np.min(rays@sun)>=math.cos(math.radians(diam*.5+.002))
    # 相对单位法向直射；背面余弦为零，未知材质只进上限。
    w=np.maximum(0,rays@n)
    solar=bounds(w,ds,{'opaque','ground'})/len(ds)
    assert solar[0]<=solar[1]+1e-8 and solar[1]<=w.mean()+1e-8
    cosine=sky@n
    assert np.min(cosine)>-1e-5
    expected=(np.arange(len(ss))+.5)/len(ss)
    err0=np.max(abs(np.sort(cosine**2)-expected));err1=np.max(abs(np.sort(cosine)-expected))
    assert min(err0,err1)<.001
    # 余弦加权半球分布按常数权重，均匀半球分布使用两倍法向余弦。
    sw=np.ones(len(ss)) if err0<err1 else 2*np.maximum(0,cosine)
    sw[sky[:,2]<=0]=0.
    az=np.arctan2(sky[:,1],sky[:,0])-math.atan2(sun[1],sun[0])
    phi=np.arccos(np.clip(np.cos(az),-1,1))
    rgb=fn(*lut,np.maximum(0,sky[:,2]),phi)
    weights=rgb*(sw*np.pi/len(ss))[:,None]
    flux=bounds(weights,ss,{'opaque','ground'})
    pre=weights.sum(axis=0);wY=np.array([.2126,.7152,.0722])
    assert np.all(flux[0]<=flux[1]+1e-10) and np.all(flux[1]<=pre+1e-10)
    rel=(flux@wY)/(pre@wY) if pre@wY>1e-10 else None
    direction=2*(vi@n)*n-vi
    gap=math.degrees(math.acos(float(np.clip(direction@sun,-1,1))))
    assert abs(gap-at(x,17))<.02
    tilt=max(0,(gap-diam*.5)/2)
    # 对比两组交错的方向估计，报告采样敏感性，不声称统计置信区间。
    split=[2*bounds(weights[j::2],ss[j::2],{'opaque','ground'})@wY for j in (0,1)]
    return {'grid':[at(x,0),at(x,1)],'cos':float(n@sun),'solar':solar.tolist(),'incidence':float(w.mean()),
       'open_ref':pre.tolist(),'sky_rgb':flux.tolist(),'sky_ratio':None if rel is None else rel.tolist(),
       'split_spread':float(np.max(abs(split[1]-split[0]))/max(1e-10,pre@wY)),
       'angular_sampling':'余弦' if err0<err1 else '均匀','reflection_above':bool(direction[2]>0),'reflection_gap':gap,'min_tilt':tilt,
       'reflection_clear':at(x,18)=='clear','offset_stable':len(set(at(x,14)))==1}
def summarize(rows):
    def avg(k):return np.mean([r[k] for r in rows],axis=0).tolist() if rows else None
    def pct(k):return np.quantile([r[k] for r in rows],[0,.1,.5,.9,1]).tolist() if rows else []
    total=np.sum([r['open_ref'] for r in rows],axis=0) if rows else np.zeros(3)
    y=np.array([.2126,.7152,.0722])
    ratio=(np.sum([r['sky_rgb'] for r in rows],axis=0)@y/(total@y)).tolist() if total@y>1e-10 else None
    return {'n':len(rows),'positive':sum(r['cos']>0 for r in rows),'disk_clear_some':sum(r['solar'][0]>0 for r in rows),
      'blocked_lit':sum(r['cos']>0 and r['solar'][1]<1e-8 for r in rows),'solar':avg('solar'),'sky':ratio,
      'tilt':pct('min_tilt'),'possible_at_2deg':sum(r['min_tilt']<=2 for r in rows),
      'stable':sum(r['offset_stable'] for r in rows),'sky_reflections':sum(r['reflection_above'] and r['reflection_clear'] for r in rows),
      'split':pct('split_spread')}
def test():
    m,lut=loaded()
    # 构造理想接收面，仅校验代数与上下界，禁止写入项目实测结果。
    sun=np.array([math.cos(math.radians(10)),0.,math.sin(math.radians(10))])
    for mode in ('clear','opaque','unknown'):
        for cosine in (True,False):
            x=[None]*21;x[0]=0;x[1]=0;x[3]=[0,0,-1];x[10]=[None]*10+[[0,0,1]];x[12]=sun[2]
            x[14]=[mode]*3;x[15]={mode:37};x[16]={mode:32};x[17]=80.;x[18]=mode
            rays=[]
            for i in range(32):
                z=((i+.5)/32)**(.5 if cosine else 1);r=math.sqrt(1-z*z)
                rays.append(([r*math.cos(i*2.4),r*math.sin(i*2.4),z],mode))
            x=dict(enumerate(x));x['directional11']={'sun11':[(sun,mode)]*37,'sky11':rays}
            r=probe(x,sun,.81,m['interp'],lut);s=summarize([r])
            expected={'clear':[1,1],'opaque':[0,0],'unknown':[0,1]}[mode]
            assert np.allclose(s['sky'],expected) and np.allclose(s['solar'],np.array(expected)*sun[2])
    return True
def main():
    m,lut=loaded()
    src=D/CFG['src'];exit=D/CFG['rc'];check=D/CFG['check']
    assert at(read(exit),0)==0 and at(read(check),0)==sha(src)
    d=read(src);sun=unit(at(d,14));diam=at(d,15)
    assert at(d,1)==1498 and len(at(d,8))==45 and abs(diam-.81)<1e-4
    assert abs(math.degrees(math.asin(sun[-1]))-10)<.001
    sample=[x for x in at(d,8) if 'directional11' in x]
    assert len(sample)==len(at(at(read(check),6),11))
    rows=[probe(x,sun,diam,m['interp'],lut) for x in sample]
    result={'source':sha(src),'frame':1498,'grid':45,'eligible':len(rows),'summary':summarize(rows),'rows':rows,
      'note':'仅限已确认不透明接收面。太阳盘每点三十七向，天空每点三十二向。上下界只针对既有采样中材质未决的方向，不是连续光场的严格边界。散射比例以同一斜面未遮挡天空为分母。分半差异衡量方向集敏感性。未修改场景和原图，未推断美术验收。'}
    m['owner']()
    out=D/'第十一任逆光方向联检.json'
    m['write'](out,result)
    return result
if __name__=='__main__':main()
