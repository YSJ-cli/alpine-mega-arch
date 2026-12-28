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
SOURCES={"52": ["第十一任天空散射隔离表.json", "9a9fc42a6f0a724977b93436dd3dc9ae1dc9f2a231294c034a2fd254abc09e3d"], "69": ["第十一任逆光分层受光报告.json", "f223c3a4a65300ecf71c4d2fa4269a1b01e78f69bb4ec98d4038c71aa1a1ffb1"], "101": ["第十任分层受光报告.json", "0696bbdf3921e970df1aec7abe16ba1d458057d9604b05acf005979322c4514c"], "83": ["第十二任双帧光学隔离量化.json", "b19081a0829c246df7daeed168167bc44a081f521ae443c6ebcc077886347ff8"]}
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

def counted_sky(sky,n,stat,F):
    # 只有分组数时，在天穹方向中按线性亮度排序，以最暗和最亮的分配产生严格的离散外包络。
    d=rays(n)
    pot=np.sort(sky.sample(d)[d[:,2]>=0])
    check(len(pot)==32-stat.get('ground',0))
    if not len(pot):
        check(F<1e-9)
        return [0.,0.]
    lo=stat.get('clear',0)
    hi=len(pot)-stat.get('opaque',0)
    check(0<=lo<=hi<=len(pot))
    return [F*pot[:lo].sum()/pot.sum(),F*pot[::-1][:hi].sum()/pot.sum()]
class Sky:
    def __init__(self,table,sun):
        self.z=np.array(at(table,1),float)
        self.phi=np.array(at(table,2),float)
        self.rad=np.array(at(table,3),float)
        self.Y=self.rad@np.array([.2126,.7152,.0722])
        self.sun=sun
        self.az=math.atan2(sun[1],sun[0])
        check(self.rad.shape==(97,65,3) and np.min(self.rad)>=0 and np.isfinite(self.rad).all())
        check(np.all(np.diff(self.z)>0) and np.all(np.diff(self.phi)>0))
        check(abs(math.degrees(math.asin(sun[2]))-at(table,4))<.001)
    @staticmethod
    def weights(x,grid):
        v=np.clip(x,grid[0],grid[-1])
        k=np.clip(np.searchsorted(grid,v,side='right')-1,0,len(grid)-2)
        return k,(v-grid[k])/(grid[k+1]-grid[k])
    def sample(self,d):
        z=d[...,2]
        a=np.abs((np.arctan2(d[...,1],d[...,0])-self.az+math.pi)%(2*math.pi)-math.pi)
        i,u=self.weights(z,self.z)
        j,v=self.weights(a,self.phi)
        l=self.Y
        return np.where(z>=0,((1-u)*l[i,j]+u*l[i+1,j])*(1-v)+((1-u)*l[i,j+1]+u*l[i+1,j+1])*v,0.)
    def grid(self,size):
        z=(np.arange(size)+.5)/size
        az=2*math.pi*(np.arange(size*3)+.5)/(size*3)+self.az
        z,a=np.meshgrid(z,az,indexing='ij')
        rr=np.sqrt(1-z*z)
        d=np.stack((rr*np.cos(a),rr*np.sin(a),z),axis=-1).reshape(-1,3)
        return d,self.sample(d)*(2*math.pi/len(d))
    def direct_sky(self,n,directions,states,fine,coarse):
        # 世界上半球散射，辐亮度对投影立体角积分。这里不含日盘，也不代替间接反弹。
        normal_flux=lambda g:np.maximum(g[0]@n,0.)@g[1]/math.pi
        F=normal_flux(fine)
        C=normal_flux(coarse)
        projected=(1+n[2])/2
        info={'无遮挡散射基准':F,'两档积分差':abs(F-C),'无遮挡投影份额':projected}
        if directions is None:
            info.update({'方法':'仅有方向计数，保留上下界','散射估计':None,'保守物理区间':[0,F]})
            return info
        # 已留方向服从余弦采样。先用配对方向求遮挡前后的比，再用高分辨率积分校准。
        d=unit(directions)
        check(len(d)==32 and np.min(d@n)>-1e-6)
        open_=np.array([s=='clear' for s in states])
        unknown=np.array([s not in ('clear','ground','opaque') for s in states])
        ground=np.array([s=='ground' for s in states])
        check(np.all(d[ground,2]<=1.e-5) and np.all(d[open_,2]>=-1.e-5))
        lum=self.sample(d)
        total=lum.sum()
        info.update({'已确认通畅':int(open_.sum()),'不确定方向':int(unknown.sum()),'地表方向':int(ground.sum()),'不透明遮挡':states.count('opaque')})
        if total<1e-12:
            info.update({'方法':'上半球未命中','散射估计':None,'保守物理区间':[0,F]})
            return info
        lo,hi=lum[open_].sum()/total,lum[open_|unknown].sum()/total
        # 只在未判定方向开关间给出离散估计范围。方向采样误差另用逐条剔除检验。
        spread=0.
        for mask,base in [(open_,lo),(open_|unknown,hi)]:
            v=total-lum
            if (v<=1e-12).any():spread=1.
            else:spread=max(spread,np.max(abs((lum[mask].sum()-lum*mask)/v-base)))
        check(-1e-9<=lo<=hi+1e-9<=1.000001)
        info.update({'方法':'逐方向线性亮度加权','遮挡后相对份额':[lo,hi],'散射估计':[F*lo,F*hi],
                     '保守物理区间':[0,F],'采样与积分基准差':abs(lum.mean()-F),
                     '有效方向数':total**2/(lum@lum),'删一方向最大份额差':spread,
                     '等权与亮度权最大差':max(abs(lo-open_.sum()/max(1,(~ground).sum())),abs(hi-(open_|unknown).sum()/max(1,(~ground).sum()))),
                     '建议加密':bool(hi-lo>.1 or spread>.1 or total**2/(lum@lum)<8)})
        return info
def evaluate():
    table=data(52)
    baseline=at(data(83),1)
    samples=[];sun0=None
    for ix in (101,69):
        src=data(ix)
        sun=unit(at(src,14))
        if sun0 is None:
            sun0=sun
            sky=Sky(table,sun)
            fine=sky.grid(320)
            coarse=sky.grid(160)
        check(np.max(abs(sun-sun0))<1e-7)
        frame=at(src,1)
        source=next(z for z in baseline if at(z,0)==frame)
        check(np.max(abs(sun-unit(at(source,1))))<.00001)
        radius=at(src,15)/2
        check(abs(at(table,5)/2-radius)<1e-6)
        refs={tuple(at(z,0)):z for z in at(source,10)}
        check(len(at(src,8))==45)
        for p in at(src,8):
            if len(p)<21:continue
            r,c=at(p,0),at(p,1)
            ref=refs.pop((r,c))
            geom=at(p,10)
            n=unit(at(geom,10));v=unit(at(p,3))
            dot=float(n@sun)
            check(abs(dot-at(p,12))<2e-5 and abs(dot-at(ref,2))<2e-5)
            check(v@n<=.00001)
            view=-v
            reflected=unit(v-2*(v@n)*n)
            offset=angle(reflected,sun)
            check(abs(offset-at(p,17))<.001)
            disc=at(p,15)
            check(sum(disc.values())==37 and sum(at(p,16).values())==32)
            lit=disc.get('clear',0)
            opaque=disc.get('opaque',0)
            solar_alt=math.degrees(math.asin(np.clip(dot,-1.,1.)))
            if solar_alt < -radius:
                state='太阳在表面背侧'
                check(lit==opaque==0)
            elif lit==37:state='日盘通畅'
            elif opaque==37:state='日盘被挡'
            else:state='日盘混合或待定'
            direction=states=None
            if len(p)>21:
                trace=at(p,21)
                sray=at(trace,0);kray=at(trace,1)
                check(Counter(z[1] for z in sray)==disc and Counter(z[1] for z in kray)==at(p,16))
                direction=np.array([x[0] for x in kray])
                states=[x[1] for x in kray]
                ds=unit([x[0] for x in sray])
                check(np.max(angle(ds,sun))<=radius+.001)
                check(np.max(abs(ds-rays(sun,37,radius)))<.00001 and np.max(abs(unit(direction)-rays(n)))<.00001)
                proj=np.maximum(ds@n,0.)
                known=[t[1]=='clear' for t in sray]
                unknown=[t[1] not in ('clear','opaque') for t in sray]
                maxproj=np.where(unknown,proj,0.).sum()
                direct=[proj[known].sum()/37,(proj[known].sum()+maxproj)/37]
            else:
                direct=[0.,0.] if state in ('太阳在表面背侧','日盘被挡') else None
            scatter=sky.direct_sky(n,direction,states,fine,coarse)
            F=scatter['无遮挡散射基准']
            scatter['计数约束下的离散范围']=envelope=counted_sky(sky,n,at(p,16),F)
            if direction is None:
                scatter['方法']='方向由同源采样规则复算，遮挡只使用原计数边界'
                scatter['散射估计']=envelope
                scatter['建议加密']=True
            elif F<1.e-9:
                scatter['方法']='整个法线半球背离天空'
                scatter['散射估计']=[0.,0.]
                scatter['建议加密']=False
            else:
                pair=scatter['散射估计']
                check(envelope[0]-1.e-7<=pair[0]<=pair[1]<=envelope[1]+1.e-7)
            reference=at(at(ref,9),9)[2]
            scatter['对原无遮挡辐照度绝对差']=abs(F*math.pi-reference)
            check(abs(F*math.pi-reference)<.0001)
            mat=[t for t in at(src,10) if at(geom,1) in t.values()]
            check(len(mat)==1)
            rough=at(mat[0],11)
            # 几何法线反射绕法线转动的角速度最多为二，阈值是必要下界。
            bound=max(0.,(offset-radius)*.5)
            horizon=max(0.,abs(solar_alt)-radius)
            halfv=unit(view+sun)
            tilt=angle(halfv,n)
            check(tilt+.001>=bound)
            samples.append({'帧':frame,'采样格':[r,c],'局部材质组':at(ref,1),'受光判定':state,
                '日盘通畅方向':lit,'日盘不透明方向':opaque,'太阳余弦':dot,
                '日盘直射投影系数':direct,'天空':scatter,'法线与视向余弦':-v@n,
                '镜面中心偏角':offset,'镜面命中日盘所需法线偏转下界':bound,
                '日心半向量偏角':tilt,'受光跨界法线偏转下界':horizon,'世界法线':n,
                '相机入射向量':v,'太阳方向':sun,'反射方向':reflected,'法线连接数':at(mat[0],5),'常数粗糙度':rough[0] if len(rough)==1 else None})
        check(not refs)
    check(len(samples)==17)
    return safe({'测量范围':'两帧已登记几何层与天空表，保留未定方向，不含间接光和真实材质成片验收。',
                 '投影口径':'直射按日盘离散采样均值，天空为单位反照率的朗伯散射估计。区间只描述方向状态不明，不是误差保证。',
                 '总采样点':90,'可复核表面点':len(samples),'非完整表面点':90-len(samples),'逐点':samples})

def encode(report):
    return json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
if __name__=='__main__':
    try:
        payload=encode(evaluate())
        dest=Path(__file__).with_suffix('.json')
        if dest.exists():check(dest.read_text(encoding='utf-8')==payload)
        elif sys.argv[1:]==['保存核验']:
            with dest.open('x',encoding='utf-8',newline='\n') as out:out.write(payload)
        print('双向复测通过')
    except Exception:
        print('双向复测未通过')
        sys.exit(1)
