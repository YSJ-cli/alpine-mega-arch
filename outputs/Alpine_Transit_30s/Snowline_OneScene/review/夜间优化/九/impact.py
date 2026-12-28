"""只处理迎面撞击。长度均为米，采用正式帧号和连续秒。"""
import math
from pathlib import Path
import numpy as np

START=1633
END=2082
FPS=30.
FOCAL=17.8/36
ASPECT=16/9
MAX_PATH=10.8
SHUTTER=.21/30
MAX_STROKES=1500
MAX_VERTS=MAX_STROKES*12
MAX_FACES=MAX_STROKES*10
SEED=915703
BASE=Path(__file__).resolve().parent
def dot(a,b):return np.sum(a*b,axis=-1)
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-12)
def smooth(x):
    t=np.clip(x,0.,1.)
    return t*t*(3-2*t)
def rot(q):
    w,x,y,z=np.moveaxis(unit(q),-1,0)
    return np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),
                     2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),
                     2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],-1).reshape(q.shape[:-1]+(3,3))
def interp(a,t):
    x=np.clip(t,0,len(a)-1)
    i=np.minimum(np.floor(x).astype(int),len(a)-2)
    w=(x-i)[(...,)+(None,)*(a.ndim-1)]
    return a[i]+(a[i+1]-a[i])*w
def coherent(q):
    q=q.copy()
    q[1:]*=np.cumprod(np.where(dot(q[:-1],q[1:])<0,-1.,1.))[:,None]
    return q
def flux(relative,normal):
    """粒子浓度另乘。背风面通量为零，斜擦的粘附概率较小。"""
    vn=np.maximum(0.,-dot(relative,normal))
    mu=np.clip(vn/np.maximum(np.linalg.norm(relative,axis=-1),1e-9),0.,1.)
    return vn*(.48+.52*np.sqrt(mu))
def project(p,eye,view):
    d=(p-eye)@view
    z=-d[...,2]
    return .5+d[...,:2]*np.array([FOCAL,FOCAL*ASPECT])/np.maximum(z[...,None],.00001),z
def protect(uv,target):
    d=uv-[.50,.535]
    c=dot(d/[.195,.235],d/[.195,.235])
    d=uv-target
    h=dot(d/[.104,.151],d/[.104,.151])
    return (.14+.86*smooth(c))*(.09+.91*smooth(h))
def load(short=False):
    with np.load(BASE/'basis.npz',allow_pickle=False) as b:
        d={k:b[k] for k in b.files}
    if d['glass'].shape!=(3551,3) or d['pos'].shape!=(450,3) or not np.isfinite(d['tri']).all():
        raise ValueError('依据不符')
    if short:
        with np.load(BASE/'formal.npz',allow_pickle=False) as b:
            d.update({k:b[k] for k in ('pos','quat','eye','view','target')})
        if d['pos'].shape!=(360,3):raise ValueError('正式轨迹不匹配')
    return d

class Field:
    def __init__(self,basis):
        self.b=basis
        self.start=241 if len(basis['pos'])==360 else 1633
        self.end=self.start+len(basis['pos'])-1
        self.shutter=.255/30 if self.start==241 else SHUTTER
        self.q=coherent(basis['quat'])
        self.qcam=coherent(basis['view'])
        self.v=np.gradient(basis['pos'],1/FPS,axis=0)
        self.area=basis['area'].sum()
        self.cdf=np.cumsum(basis['area'])/self.area
        # 每秒每平方米的提议上界，拒绝采样按真实通量进行。
        self.rate=904*FPS
        self.density=68.
        
    def camera(self,index):
        b=self.b
        eye=interp(b['eye'],index)
        view=rot(interp(self.qcam,index))
        j=min(len(b['pos'])-1,max(0,int(round(index))))
        return eye,view,b['target'][j]
    def flow(self,idx,wind):
        return np.einsum('...j,...jk->...k',wind-interp(self.v,idx),rot(interp(self.q,idx)))
    def events(self,index,wind_at):
        # 无逐帧重播或历史缓冲。相邻帧对同一碰撞取同一生成时刻和随机序列。
        first=math.floor(index)-3
        rnd=np.vstack([np.random.Generator(np.random.PCG64(SEED+self.start+q)).random((904,28))
                       for q in range(first,first+8)])
        ti=first+(np.arange(len(rnd))+rnd[:,0])/904
        age=(index-ti)/FPS
        mask=(age>=-.096)&(age<=.061)
        ti=ti[mask];rnd=rnd[mask];age=age[mask]
        wind=np.asarray(wind_at(ti+self.start,(rnd[:,26]*8).astype(int)),float)
        if wind.shape not in ((3,), (len(ti),3)) or not np.isfinite(wind).all() or np.max(np.linalg.norm(wind,axis=-1))>65:
            raise ValueError('风雪基准无效')
        incoming=self.flow(ti,wind)
        b=self.b
        k=np.searchsorted(self.cdf,rnd[:,1])
        n=b['normal'][k]
        impact=flux(incoming,n)
        prob=self.density*self.area*impact/self.rate
        if np.max(prob)>1.00001:raise ValueError('超出通量包络')
        choose=(rnd[:,2]<prob)&(impact>0)
        k=k[choose];ti=ti[choose];rnd=rnd[choose];vel=incoming[choose];n=n[choose]
        selected=b['tri'][k]
        root=np.sqrt(rnd[:,3])
        w=np.stack([1-root,root*(1-rnd[:,4]),root*rnd[:,4]],axis=1)
        point=np.einsum('ij,ijk->ik',w,selected)
        return ti,k,point,n,vel,rnd
    def frame(self,frame,wind_at,shutter=SHUTTER):
        if not self.start<=frame<=self.end or not .001<=shutter<=.012:raise ValueError('范围不符')
        index=frame-self.start
        eye,view,target=self.camera(index)
        ti,k,contact,n,vel,r=self.events(index,wind_at)
        age=(index-ti)/FPS
        speed=np.linalg.norm(vel,axis=1)
        tangent=unit(vel-dot(vel,n)[:,None]*n)
        perp=np.cross(n,tangent)
        support=self.b['support'][k]
        mu=np.clip(-dot(vel,n)/speed,0.,1.)
        # 全部形状在同一曝光内按连续时间积分。用随粒径变化的亮面转动时间限制可见段。
        size=np.clip(.00225*np.exp(.50*np.log(-np.log(np.maximum(1.e-8,r[:,5])))),.00079,.0052)
        brightness=.18+.165*r[:,6]**1.35
        stats={'candidates':len(k),'contacts':int(np.count_nonzero(np.abs(age)<=shutter*.5))}
        pieces=[]
        def append(j,p,a,width,kind,phase):
            if not len(j):return
            pieces.append((j,p,a,width,np.full(len(j),kind),phase))
        def sample(j,lo,hi,phase):
            u=np.array([0.,.155,.33,.60,.81,1.])[None,:]
            u=u+.057*np.sin(phase[:,None]+u*7.13)*np.sin(u*np.pi)
            return lo[:,None]+(hi-lo)[:,None]*u
        gate=shutter*(.22+.61*r[:,7]**1.4)
        center=age+(shutter-gate)*(r[:,8]-.5)
        lo=np.maximum(center-.5*gate,-MAX_PATH/speed)
        hi=np.minimum(center+.5*gate,0.)
        j=np.flatnonzero(hi>lo)
        phase=r[j,9]*math.tau
        t=sample(j,lo[j],hi[j],phase)
        d=-t*speed[j,None]
        # 远段按相对来流掠入，最后约二十厘米受曲面阻滞和侧向涡流影响。
        curl=d*np.exp(-d/(.11+.21*r[j,10,None]))
        slip=(.043+.11*r[j,11])[:,None]*curl
        sway=(r[j,12,None]-.5)*(.148*curl+.0018*np.sin(d*6+phase[:,None])*np.minimum(d,1.))
        p=contact[j,None]+t[...,None]*vel[j,None]+slip[...,None]*n[j,None]+sway[...,None]*perp[j,None]
        travel=d.mean(1)
        alpha=brightness[j]*smooth((MAX_PATH-travel)/2.15)*smooth((hi[j]-lo[j])/gate[j]*1.22)
        alpha*=.94-.29*travel/MAX_PATH
        append(j,p,alpha,size[j]*(.65+.49*r[j,13]),0,phase)
        # 敲击后沿切面掠走，按入射角分出大小不一的碎冰和短寿命粉雾。
        for mode in (1,2,3,4):
            chance=(1.,.76,.25+.55*mu,.13+.43*mu)[mode-1]
            life=(.021+.035*r[:,14] if mode==1 else (.006+.016*r[:,14+mode])*(1.2-.1*mode))
            lo=np.maximum(0.,age-shutter*.5)
            hi=np.minimum(life,age+shutter*.5)
            j=np.flatnonzero((hi>lo)&(r[:,19+mode]<chance))
            if not len(j):continue
            phase=(r[j,18]+mode*.382)*math.tau
            t=sample(j,lo[j],hi[j],phase)
            u=t/life[j,None]
            damp=1.-np.exp(-2.9*u)
            turn=(r[j,23+mode]-.5)[:,None]
            if mode==1:
                along=damp*(.016+.047*r[j,15,None])*(1.1-.52*mu[j,None])
                across=turn*(.74*along)+.0027*u*u*np.sin(phase[:,None]+3*u)
                height=(.00045+.0023*r[j,19,None])*u
            else:
                # 不对称喷散，迎风侧先破裂，随后被切向流带走。
                side=np.sin(phase[:,None]+.73*mode)
                along=(.004+.023*r[j,16,None])*damp+(.011+.006*mode)*u*u
                across=(.016+.037*r[j,17,None])*side*damp+.018*turn*u*u
                height=(.004+.016*mu[j,None]+.018*r[j,19,None])*damp*(1.-.49*u)
            p=contact[j,None]+along[...,None]*tangent[j,None]+across[...,None]*perp[j,None]+height[...,None]*n[j,None]
            fade=(1.-smooth(u.mean(1)))**1.15
            frac=smooth((hi[j]-lo[j])/shutter*1.4)
            alpha=brightness[j]*fade*frac*(.97,.79,.58,.30)[mode-1]
            width=size[j]*(.69,.61,.83,1.32)[mode-1]*(.66+r[j,19]*.74)
            append(j,p,alpha,width,mode,phase)
        j,p,a,width,kind,phase=[np.concatenate(col) for col in zip(*pieces)]
        uv,depth=project(p,eye,view)
        # 玻璃之外的几何才可以见光，避免贴着相机或穿越低位机身。
        keep=(np.min(depth,axis=1)>.078)&(np.min(p[:,:,2],axis=1)>.908)
        keep&=np.all((uv.max(1)>-.007)&(uv.min(1)<1.007),axis=1)&(a>.0008)
        j,p,a,width,kind,phase,uv,depth=[v[keep] for v in (j,p,a,width,kind,phase,uv,depth)]
        # 控制视中心和叙事目标附近的整条轨迹，包含跨过目标的长划痕。
        protection=protect(uv,target).min(1)
        a*=protection
        steps=np.diff(uv,axis=1)*[1024,576]
        length=np.linalg.norm(steps,axis=2).sum(1)
        a*=smooth(length/.80)*np.minimum(1.,np.sqrt(19./np.maximum(1.,length)))
        a*=1.-smooth((length-112.)/70.)
        z=depth.mean(1)
        px=width*FOCAL*1024/z
        a*=np.minimum(1.,px/.69)
        width=np.clip(px,.69,2.55)*z/(1024*FOCAL)
        use=(a>.001)&(length>np.maximum(.39,.63*width*FOCAL*1024/z))
        j,p,a,width,kind,phase,length,protection,z=[v[use] for v in (j,p,a,width,kind,phase,length,protection,z)]
        if len(j)>MAX_STROKES:raise ValueError('超出几何预算')
        # 朝向视线的非矩形断面。两端收尖，峰值与扭动因子来自独立连续分布。
        line=unit(np.gradient(p,axis=1))
        side=unit(np.cross(line,p-eye))
        u=np.linspace(0.,1.,6)[None,:]
        skew=.75+.25*np.sin(phase[:,None]+5.1*u)
        profile=np.sin(np.pi*u)**(.32+.70*r[j,12,None])
        profile[:,[0,-1]]=.036
        wid=width[:,None]*skew*profile
        asym=.48+.16*np.sin(phase[:,None]+u*8.0)
        verts=np.stack([p-side*(wid*asym)[...,None],p+side*(wid*(1.-asym))[...,None]],axis=2)
        # 每片每个顶点都在同一外向支撑半空间，整片三角面也必定在外侧。
        normals=n[j,None,None,:]
        sep=dot(verts,normals)-support[j,None,None]
        push=np.maximum(.00033-sep,0.)
        verts+=push[...,None]*normals
        if np.any(verts[...,2]<=.90) or not np.isfinite(verts).all():raise ValueError('边界异常')
        alphas=a[:,None]*(.085+.90*profile)*(.92+.08*np.cos(phase[:,None]+u*8.3))
        opacity=np.repeat(alphas,2,axis=1)
        face=np.array([[2*i,2*i+1,2*i+2] if s==0 else [2*i+2,2*i+1,2*i+3] for i in range(5) for s in range(2)])
        faces=(np.arange(len(j))[:,None,None]*12+face).reshape(-1,3)
        stats.update(layers=np.bincount(np.where(kind>0,3,np.digitize(z,[2.6,6.])),minlength=4),
                     count=len(j),maxalpha=opacity.max(initial=0.))
        return dict(verts=verts.reshape(-1,3),faces=faces,alpha=opacity.reshape(-1),stats=stats,
                    mode=kind,ids=ti[j],face=k[j],length=length,width=width,depth=z,
                    center=protection,contact=contact[j],lift=push,age=age[j])
