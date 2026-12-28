"""单时刻光照投影交叉核查。只读候选及量表，不出图、不接触场景及任何媒体。
所有方向均为世界坐标。太阳方位与仰角取自候选，避免把机位或反射方向当作日照方向。画内立体角与真实遮挡分开。
"""
from pathlib import Path
import math, csv, re, json, os, hashlib, ast
from collections import defaultdict
from functools import lru_cache
BASE=Path(__file__).resolve().parents[2]
def load():
    night,=[p for p in BASE.iterdir() if p.is_dir() and '夜间' in p.name and '优化' in p.name]
    query={}
    for p in night.rglob('*.csv'):
        if not 50000<p.stat().st_size<16000000: continue
        with p.open('r',encoding='utf-8-sig',newline='') as fd:
            rr=csv.reader(fd)
            head=next(rr,[])
            if len(head) not in (12,26):continue
            records=list(rr)
            if len(records)!=2082:continue
            if len(head) in query:raise ValueError('来源不唯一')
            query[len(head)]=records
    sun_sources=[]
    for p in night.rglob('*.py'):
        s=p.read_text(encoding='utf-8-sig')
        if 'sun_elevation' not in s or 'sun_rotation' not in s:continue
        tree=ast.parse(s)
        values={}
        for n in tree.body:
            if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Attribute) and n.value.func.attr=='radians' and len(n.value.args)==1 and isinstance(n.value.args[0],ast.Constant):
                values[n.targets[0].id.lower()]=float(n.value.args[0].value)
        if len(values)==2:
            sun_sources.append(tuple(math.radians(x) for x in values.values()))
    (az,el),=sun_sources
    return query[12],(math.cos(el)*math.cos(az),math.cos(el)*math.sin(az),math.sin(el))
def vec(s):
    return tuple(float(q) for q in re.findall(r'[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?',s))
def norm(v):
    a=math.hypot(*v)
    if not a or not math.isfinite(a):raise ValueError('方向无效')
    return tuple(t/a for t in v)
def dot(x,y):
    return math.fsum(a*b for a,b in zip(x,y))
def project(q,solar):
    # 四元数展开为相机基，世界向量与三个相机轴点乘，前方深度取负。
    a,b,c,d=norm(q)
    right=(1-2*(c*c+d*d),2*(b*c+a*d),2*(b*d-a*c))
    up=(2*(b*c-a*d),1-2*(b*b+d*d),2*(c*d+a*b))
    forward=(-2*(b*d+a*c),-2*(c*d-a*b),2*(b*b+c*c)-1)
    return tuple(dot(z,solar) for z in (right,up,forward))
def margins(cam,h,v):
    x,y,z=cam
    return tuple((a*z-b)/math.hypot(1,a) for a,b in ((h,x),(h,-x),(v,y),(v,-y)))
def disc(cam,h,v,diameter=.53,steps=8192):
    # 球面小圆与四个过光心的半空间相交。等立体角径向积分，每圈解析求可见弧。
    cut=math.radians(diameter/2)
    margin=margins(cam,h,v)
    s=math.sin(cut)
    if min(margin)>=s:return 1.
    if min(margin)<=-s:return 0.
    active=[i for i,k in enumerate(margin) if k<s]
    if len(active)==1:
        k=margin[active[0]]
        kl=-k/math.sqrt(max(1.e-30,1-k*k))
        area=2*math.sin(cut/2)**2
        total=0.
        for i in range(steps):
            t=(i+.5)*area/steps
            a=kl*(1-t)/math.sqrt(t*(2-t))
            total+=math.acos(max(-1.,min(1.,a)))/math.pi
        return total/steps
    # 仅在日轮同时切过两个画框边时使用独立二维积分。
    x,y,z=cam
    side=norm((z,0,-x))
    sx,sy,sz=side
    ortho=norm((y*sz-z*sy,z*sx-x*sz,x*sy-y*sx))
    passed=0
    nn=steps*16
    for i in range(nn):
        t=(i+.5)*2*math.sin(cut/2)**2/nn
        a=i*math.pi*(3-math.sqrt(5))
        ca,sa=math.cos(a),math.sin(a)
        ray=tuple((1-t)*u+math.sqrt(t*(2-t))*(ca*b+sa*c) for u,b,c in zip(cam,side,ortho))
        passed+=min(margins(ray,h,v))>=0
    return passed/nn
def run():
    cameras,sun=load()
    unique={sun}
    check={'总数':0,'画内':0,'部分入画':0,'画外':0,'后方':0,'中心画内':0,'方向数':len(unique),'最大深度误差':0.,'最大投影误差':0.,'最大画内投影误差':0.,'对照帧':[],'边缘帧':[],'仰角':math.degrees(math.asin(sun[2])),'未检几何遮挡':True,'直径仅为参考值':True}
    seen=set()
    for c in cameras:
        shot,frame=map(int,c[:2])
        if (shot,frame) in seen:raise ValueError('重复机位')
        seen.add((shot,frame))
        xy=vec(c[9]);rot=vec(c[3])
        assert len(rot)==4
        cam=project(rot,sun)
        x,y,z=cam
        h=float(c[5])/(2*float(c[4]));v=h*9/16
        check['总数']+=1
        check['最大深度误差']=max(check['最大深度误差'],abs(z-float(c[8])))
        if z>0:
            u,w=.5+x/(2*h*z),.5-y/(2*v*z)
            if len(xy)==2:
                err=max(abs(u-xy[0]),abs(w-xy[1]))
                check['最大投影误差']=max(check['最大投影误差'],err)
                if 0<=u<=1 and 0<=w<=1:check['最大画内投影误差']=max(check['最大画内投影误差'],err)
        else:check['后方']+=1
        m=min(margins(cam,h,v))
        check['中心画内']+=int(m>=0)
        frac=disc(cam,h,v)
        check['画内' if frac==1 else '画外' if frac==0 else '部分入画']+=1
        if (shot==4 and frame in (640,659,679,680,681)) or (shot==11 and frame==1498) or (0<frac<1):
            profile=[disc(cam,h,v,d) for d in (.524,.53,.542)]
            sample=dict(镜=shot,帧=frame,画内比例=frac,最小比例=min(profile),最大比例=max(profile),前方=z>0,中心入画=m>=0,单边最小角余量=math.degrees(math.asin(m)),方向与视线夹角=math.degrees(math.acos(max(-1,min(1,z)))))
            if (0<frac<1):check['边缘帧'].append(sample)
            else:check['对照帧'].append(sample)
    assert check['总数']==2082==sum(check[k] for k in ('画内','部分入画','画外'))
    return check
def verify():
    assert project((1,0,0,0),(0,0,-1))==(0.,0.,1.)
    assert abs(disc(norm((1,0,1)),1,1)-.5)<1e-12
    assert disc((0,0,1),1,1)==1 and disc((0,0,-1),1,1)==0
    for y in (.994,.997,1,1.003,1.006):
        x=norm((0,y,1));a=disc(x,1,1)
        assert abs(a-disc(norm((0,-y,1)),1,1))<1e-10
        assert abs(a+disc(norm((0,1/y,1)),1,1)-1)<1e-9
    return True
if __name__=='__main__':
    verify()
    r=run()
    if r['最大深度误差']>2e-5 or r['最大画内投影误差']>2e-5:raise ValueError('摄影机复算不符')
    t=Path(__file__).with_name('太阳边界复算.json')
    if not t.exists():
        with t.open('x',encoding='utf-8') as fd:json.dump(r,fd,ensure_ascii=False,indent=2)
    elif json.loads(t.read_text(encoding='utf-8'))!=r:raise ValueError('原结果有变化')
