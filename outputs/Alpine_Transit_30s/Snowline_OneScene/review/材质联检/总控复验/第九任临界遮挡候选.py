"""对临界阴影采样作隔离对照。建模局限于圆形光源和单直边。保持全部原件不变。"""
import os,math,runpy,json
from pathlib import Path
H=Path(__file__).resolve().parent
b=runpy.run_path(str(H/"第九任太阳盘独立积分.py"),run_name='experiment')
np=b['np'];need=b['need'];rad=b['rad']
s=np.array([0.,0.,1.])
def spiral(n,step,offset,r):
    k=np.arange(n);phi=2*np.pi*(step*k%1)
    t=(k+offset)/(n+2*offset-1)
    co=1-(1-np.cos(r))*t
    sn=np.sqrt(np.maximum(0.,1-co*co))
    return np.column_stack([sn*np.cos(phi),sn*np.sin(phi),co])
def weights(n,r):
    # 以太阳球面等面积为基准。不凭几何点估算物理照度。
    return np.full(n,1/n)
def critical(xs,r):
    d=np.sin(r*xs)
    return np.array([b['clip'](s,np.array([[np.sqrt(1-z*z),0,z]]),r,48) for z in d])
def estimate(trace,offsets,rot,r):
    # 点乘入射平面。按旋转角独立排序并二分，不构造巨型三维中间张量。
    x=trace[:,0]/trace[:,2];y=trace[:,1]/trace[:,2]
    v=-np.cos(rot[:,None])*x[None,:]-np.sin(rot[:,None])*y[None,:]
    order=np.sort(v,axis=1)
    query=np.tan(offsets*r)
    return np.array([np.searchsorted(z,query,side='right') for z in order])/len(x)
def score(points,offsets,rot,r,actual):
    e=estimate(points,offsets,rot,r)-actual
    return np.array([np.max(abs(e)),np.percentile(abs(e),95),np.sqrt(np.mean(e*e)),abs(np.mean(e))])
def fit(n,r):
    offsets=np.linspace(-.997,.997,137)
    rot=(np.arange(32)+.17)*2*np.pi/32
    oracle=critical(offsets,r)
    candidates=[]
    base=(3-np.sqrt(5))/2
    # 在角步长附近搜索，中心和边缘按有限半径分层，不改变太阳角直径。
    for step in np.r_[base, np.linspace(base-.022,base+.022,161)]:
        for delta in (.28,.4,.5,.63,.78):
            x=score(spiral(n,step,delta,r),offsets,rot,r,oracle)
            loss=x[0]+x[1]+x[2]
            candidates.append((loss,step,delta))
    result=min(candidates)
    return result[1:]
def test(n,step,off):
    results=[];base=(3-np.sqrt(5))/2
    for radius in (.225,.265,.30):
        r=radius*rad
        rng=np.random.default_rng(69370+n)
        xs=np.sort(np.r_[rng.uniform(-1,1,307),[-1,0,1]])
        ang=rng.uniform(0,2*np.pi,227)
        a=critical(xs,r)
        b0=spiral(n,base,.50,r);b1=spiral(n,step,off,r)
        need(np.max(abs(np.linalg.norm(b1,axis=1)-1))<1e-10)
        need(np.min(b1[:,2])>=math.cos(r)-1e-11)
        baseline=score(b0,xs,ang,r,a);trial=score(b1,xs,ang,r,a)
        results.append(dict(角直径=radius*2,原采样=baseline,候选=trial))
    return results
def main():
    # 在不同角直径与留出方向上比较同一射线预算。
    records=[]
    for n in [13,37,61,97,151,241]:
        step,off=fit(n,.265*rad)
        stats=test(n,step,off)
        hold0=np.max(np.array([x['原采样'] for x in stats]),axis=0)
        hold1=np.max(np.array([x['候选'] for x in stats]),axis=0)
        accept=bool(np.all(hold1[:3]<=hold0[:3]+1e-10) and hold1[2]<hold0[2])
        records.append(dict(射线数=n,角步长圈数=step,层偏移=off,原采样最差组=hold0,候选最差组=hold1,留出测试改善=accept,留出测试=stats))
    res=dict(验证='三档太阳角直径，留出旋转角与截距。按最大偏差、九五分位、均方根、平均有符号偏差绝对值排序。比较对象均为等面积螺旋。',候选=records,已接入=False,
        限制='单直边不代表复杂楼缘、云层、玻璃或物体背面。任何有限测试都不是最大误差保证。只把原采样和候选同预算比较。')
    out=H/'第九任临界遮挡候选.json'
    if not out.exists():out.write_text(json.dumps(b['tools']['rational'](res),allow_nan=False,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':main()
