"""隔离候选。对太阳圆盘跨过视锥边缘做球面面积积分。仅估计画幅裁切，不计场景遮挡。"""
from pathlib import Path
import os, math, json, runpy
H=Path(__file__).resolve().parent
tools=runpy.run_path(str(H/"第九任天空及反射对照.py"),run_name='single_sun')
np=tools['np'];unit=tools['unit'];need=tools['need'];rad=math.pi/180
def axes(s):
    e=np.array([0.,0.,1.]) if abs(s[2])<.9 else np.array([1.,0.,0.])
    a=unit(np.cross(s,e))
    return a,np.cross(s,a)
def ring_fraction(planes,s,cosine):
    # 环上对每个半空间求准确弧段。多边角落取所有弧段交集。
    pr=planes@s;sn=np.sqrt(np.maximum(0.,1-cosine**2))
    a,b=axes(s)
    r=np.sqrt(np.maximum(0.,1-pr*pr))
    if len(pr)==1:
        return np.arccos(np.clip(-pr[0]*cosine/np.maximum(1e-16,r[0]*sn),-1,1))/np.pi
    mid=np.arctan2(planes@b,planes@a)
    theta=np.arccos(np.clip(-pr[:,None]*cosine[None,:]/np.maximum(1e-16,r[:,None]*sn[None,:]),-1,1))
    ends=np.sort(np.mod(np.vstack([mid[:,None]+theta,mid[:,None]-theta]),2*np.pi),axis=0)
    edges=np.vstack([np.zeros_like(cosine),ends,np.full_like(cosine,2*np.pi)])
    phi=(edges[1:]+edges[:-1])/2
    ok=np.ones_like(phi,dtype=bool)
    for cc,rr,mm in zip(pr,r,mid):
        ok&=(cc*cosine+rr*sn*np.cos(phi-mm)>=0)
    return np.sum(np.diff(edges,axis=0)*ok,axis=0)/(2*np.pi)
def profile(x):
    # 连续测试的明暗参数。零表示等亮，另设边缘较暗的敏感度对照。
    return np.sqrt(np.maximum(0.,1.-x*x))
nodes={}
def clip(s,planes,radius,count=48,u=0.):
    d=planes@s
    if d.min()>=math.sin(radius):return 1.
    if d.min()<=-math.sin(radius):return 0.
    planes=planes[d<math.sin(radius)];z=abs(planes@s)
    edge=1-math.cos(radius)
    cuts=np.unique(np.clip(np.r_[0.,(1-np.sqrt(1-z*z))/edge,1.],0,1))
    if count not in nodes:nodes[count]=np.polynomial.legendre.leggauss(count)
    q,w=nodes[count];weighted=base=0.
    for lo,hi in zip(cuts,cuts[1:]):
        # 正弦换元消除弧端的根号奇异性。
        t=(lo+hi)/2+(hi-lo)*np.sin(q*np.pi/2)/2
        weight=w*(hi-lo)*np.cos(q*np.pi/2)*np.pi/4
        co=1-t*edge;beta=np.sqrt(np.maximum(0.,1-co*co))/math.sin(radius)
        weight*=1-u+u*profile(beta)
        weighted+=np.dot(weight,ring_fraction(planes,s,co));base+=np.sum(weight)
    return float(weighted/base)
def disk_rule(s,radius,count,rot=0.):
    u,v=axes(s);idx=np.arange(count)
    cosine=1-(1-np.cos(radius))*(idx+.5)/count
    phi=idx*np.pi*(3-np.sqrt(5))+rot
    dirs=s[None,:]*cosine[:,None]+np.sqrt(1-cosine**2)[:,None]*(np.cos(phi)[:,None]*u[None,:]+np.sin(phi)[:,None]*v[None,:])
    return dirs
def edge_error(radius):
    # 可重复旋转测试逐点均匀采样对窄遮挡的偏置。此处为单条直边，非场景阴影。
    s=np.array([0.,0.,1.]);sweep=np.linspace(-1.,1.,161);mu=np.sin(radius*sweep)
    planes=np.stack([np.sqrt(1-mu*mu),np.zeros_like(mu),mu],axis=1)
    ref=np.array([clip(s,p[None,:],radius) for p in planes])
    need(np.all(np.diff(ref)>=-1e-10) and np.max(abs(ref+ref[::-1]-1))<1e-9)
    result=[]
    for count in (13,37,61,97,151,241,385):
        arr=[]
        for phase in np.arange(32)*np.pi/16:
            d=disk_rule(s,radius,count,phase)
            arr.append(np.mean(planes@d.T>=0,axis=1)-ref)
        x=np.array(arr)
        result.append(dict(采样点=count,绝对偏差九五分位=np.percentile(abs(x),95),最大绝对偏差=np.max(abs(x)),均方根=np.sqrt(np.mean(x*x))))
    return result
def prove():
    s=np.array([0.,0.,1.]);r=.265*rad
    plane=np.array([[1.,0.,0.],[0.,1.,0.]])
    need(abs(clip(s,plane,r)-.25)<1e-10)
    need(abs(clip(s,plane[:1],r)-.5)<1e-10)
    need(abs(clip(s,plane,r,u=.6)-.25)<1e-10)
    need(abs(clip(s,np.array([[0.,0.,1.]]),r)-1)<1e-10)
    need(abs(clip(s,np.array([[0.,0.,-1.]]),r))<1e-10)
    return True
def main():
    prove()
    q=runpy.run_path(str(tools['LOADER']),run_name='probe')
    rows,sun=q["load"]()
    mats=tools['camera']([tools['vec'](r[3]) for r in rows])
    v=np.einsum('nji,j->ni',mats,unit(np.array(sun)));v[:,2]*=-1
    tang=np.array([float(r[5])/(2*float(r[4])) for r in rows])
    thresh=[];cases=[];errors=[]
    diameters=[.45,.53,.60]
    audit=H/'第九任受光核算.json'
    if audit.is_file():
        physical=json.loads(audit.read_text('utf-8-sig'))['太阳角直径']
        if 0<physical<5 and all(abs(physical-d)>1e-7 for d in diameters):diameters.append(physical)
    else:physical=None
    for diameter in diameters:
        radius=diameter*rad/2;records=[];full=none=0
        for i,(s,t) in enumerate(zip(v,tang)):
            p=unit(np.array([[1.,0.,t],[-1.,0.,t],[0.,1.,t*9/16],[0.,-1.,t*9/16]]))
            d=p@s
            if d.min()>=math.sin(radius):full+=1;continue
            if d.min()<=-math.sin(radius):none+=1;continue
            frac=clip(s,p,radius);control=clip(s,p,radius,96)
            errors.append(abs(control-frac))
            darker=clip(s,p,radius,64,.6)
            point=float(d.min()>0)
            records.append(dict(帧=i+1,面积=frac,边缘暗化敏感度=darker,点采样偏差=point-frac,几何方向余量度=math.asin(d.min())/rad))
        need(full+none+len(records)==2082)
        cases.append(dict(角直径度=diameter,全盘画内=full,全盘画外=none,部分画内数=len(records),部分画内=records,日心判定最大偏差=max([abs(r['点采样偏差']) for r in records]+[0.])))
    need(max(errors,default=0.)<1e-7)
    refcase=next(x for x in cases if x['角直径度']==.53)
    f={r['帧']:r['面积'] for r in refcase['部分画内']}
    need(.96<f[679]<.98 and .32<f[680]<.35 and 681 not in f)
    sensitivity=edge_error(.265*rad)
    choice=next((x['采样点'] for x in sensitivity if x['最大绝对偏差']<=.02),None)
    return tools['rational'](dict(检查通过=True,实际灯光角直径=physical,重积分最大差=max(errors,default=0),画幅裁切=cases,孤立单边采样误差=sensitivity,单边两百分点内首个候选=choice,边界='仅对画幅或局部直边成立。未验证的灯光角直径不写回场景。遮挡物、透射和复杂轮廓仍需实测。'))
if __name__=='__main__':
    result=main()
    name='第九任太阳盘定量复核' + ('实测' if result['实际灯光角直径'] else '参照') + '.json'
    dst=H/name
    if not dst.exists():dst.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf-8')
