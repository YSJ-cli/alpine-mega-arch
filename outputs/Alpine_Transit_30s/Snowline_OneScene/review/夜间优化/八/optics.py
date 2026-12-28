"""真实体积截面的低成本光学检查。只计算线透射，不生成画面。"""
import numpy as np
from inspect_scene import Grid, curves, profiles
from patch import PROFILES

def sample(plane,x,z):
    # OpenVDB 的背景为零，边界外不复制最外一层。
    h,w=plane.shape
    x=x+1;z=z+1
    a=np.floor(x).astype(np.int32)
    b=np.floor(z).astype(np.int32)
    dx=x-a;dz=z-b
    p=np.pad(plane,2)
    a+=1;b+=1
    return ((1-dz)*((1-dx)*p[b,a]+dx*p[b,a+1])+
            dz*((1-dx)*p[b+1,a]+dx*p[b+1,a+1]))

def integrate(plane,voxel,angle,center,offset,step,cap,phase,spacing=.6):
    # 平行线段与体积边界求交，按实际路程做中点积分，不把包围盒当实心云。
    direction=np.array([np.cos(angle),np.sin(angle)])
    normal=np.array([-direction[1],direction[0]])
    loc=center[None,:]+offset[None,:]+np.arange(-32,33)[:,None]*spacing*normal
    lo=(-1-loc)/direction
    hi=(np.array(plane.shape[::-1])-loc)/direction
    start=np.minimum(lo,hi).max(axis=1)
    length=np.maximum(0,np.maximum(lo,hi).min(axis=1)-start)
    ns=np.clip(np.ceil(length/step).astype(int),1,cap)
    delta=length/ns
    i,j=np.nonzero(np.arange(ns.max())[None,:]<ns[:,None])
    t=start[i]+(j+phase)*delta[i]
    pos=loc[i]+t[:,None]*direction
    column=np.bincount(i,weights=sample(plane,pos[:,0],pos[:,1]),minlength=len(loc))
    return column*delta*voxel, int(ns.sum())

def position(c,frame):
    # 按真实首尾关键点线性近似，仅用于截面位移，不求解生产动画。
    return np.array([np.interp(frame,*zip(*c['location',i])) for i in range(3)])

def coeff(idx,noise):
    _,_,mult,lo,hi,rate=PROFILES[idx]
    return mult if lo is None else mult*(lo+noise*(hi-lo))

def track(plane,center,angle,offset,motion,voxel,step):
    series=[]
    total=0
    for j in range(3):
        drift=offset+j*motion
        optical,n=integrate(plane,voxel,angle,center,drift,step,72,(.37,.57,.47)[j])
        series.append(optical)
        total+=n
    return np.stack(series),total

def errors(T,R):
    # 只统计比两侧暗的窄谷相对细步参考多出的部分，真实云影不计作黑线。
    def dip(a):
        return np.maximum(0,np.minimum(a[:,:-2],a[:,2:])-a[:,1:-1])
    return (np.maximum(0,dip(T)-dip(R)),np.abs(np.diff(T-R,axis=1)),
            np.abs(np.diff(T-R,axis=0)),np.abs(T-R),np.abs(np.diff(T,axis=1)),
            (T<.015).astype(float),T)
def scan(f,scene,candidates,base_step=4.,angles=(-8,13,34,68)):
    # 三个实测截面，五个时点，四个观察方向。噪声值按映射范围分档。
    frames=(1,360,722,1300,2080)
    rows=[];extents=[];blocks=[];cost=[0,0]
    for idx,(mat,socket,data) in sorted(candidates.items()):
        ob=next(obj.source for obj in scene.objects if obj.data is data and "cloud" in obj.name.lower())
        g=Grid(f,ob)
        c=curves(f,ob)
        sections=profiles(g)
        assert g.high[2]>g.low[2] and len(c)>=3
        width=g.high-g.low+1
        blocks.append([int(g.count),int(width[2]),float(g.voxel)])
        boxes=[]
        for it,frame in enumerate(frames):
            origin=position(c,frame)
            boxes.append((origin+g.voxel*g.low,origin+g.voxel*g.high))
            plane=sections[it%3,2]
            z,x=np.indices(plane.shape)
            center=np.average(np.stack([x.ravel(),z.ravel()],axis=1),weights=plane.ravel(),axis=0)
            move=position(c,frame+1)-origin
            # 相机匀速横移叠加云体的实测运动分量，覆盖关键帧末段与保持段。
            motion=np.array([.11,.045])-move[[0,2]]/g.voxel
            offset=-(origin-position(c,360))[[0,2]]/g.voxel
            for a in angles:
                angle=np.deg2rad(a)
                ref=np.stack([integrate(plane,g.voxel,angle,center,offset+j*motion,.40,4096,.5)[0]
                              for j in range(3)])
                for after,rate in enumerate((1.,mat.cycles.volume_step_rate)):
                    measured,ops=track(plane,center,angle,offset,motion,g.voxel,base_step*rate)
                    cost[after]+=ops
                    for noise in ((.5,) if socket is None else (.20,.55,.90)):
                        strength=coeff(idx,noise)
                        if after and socket is not None:
                            lo=PROFILES[idx][3]
                            assert abs(strength-PROFILES[idx][2]*(lo+noise*(socket.default_value-lo)))<1e-7
                        T=np.exp(-measured*strength)
                        R=np.exp(-ref*strength)
                        rows.append((idx,it,a,after,errors(T,R)))
        extents.append(boxes)
    # 包围盒相交只能说明存在叠加可能，不能证明实际像素同时穿过高密度区域。
    overlap=sum(all(np.all(np.minimum(b,d)>np.maximum(a,c)) for (a,b),(c,d) in zip(first,second))
                for i,first in enumerate(extents) for second in extents[i+1:])
    return rows,blocks,overlap,cost

def summary(rows):
    out=[]
    for phase in (0,1):
        sets=[x[-1] for x in rows if x[3]==phase]
        fields=[np.concatenate([v.ravel() for v in group]) for group in zip(*sets)]
        dip,jump,time,err,gradient,black,T=fields
        out.append([float(np.quantile(dip,.99)),float(np.quantile(jump,.95)),
                    float(np.quantile(time,.95)),float(err.mean()),float(np.quantile(gradient,.95)),
                    float(black.mean()),float(T.mean()),float(T.std()),int((dip>.01).sum())])
    return out

def overlap_stress(f,scene,candidates):
    """相同世界剖面和同一束线穿过两个实测网格，分别统计物理叠加与积分残差。"""
    frame=360
    boxes=[]
    for idx,(mat,_,data) in sorted(candidates.items()):
        ob=next(obj.source for obj in scene.objects if obj.data is data and "cloud" in obj.name.lower())
        g=Grid(f,ob)
        origin=position(curves(f,ob),frame)
        boxes.append((origin+g.voxel*g.low,origin+g.voxel*g.high,origin,mat,idx,ob))
        del g
    series=[]
    for i,first in enumerate(boxes):
        for second in boxes[i+1:]:
            lo=np.maximum(first[0],second[0])
            hi=np.minimum(first[1],second[1])
            if not np.all(hi>lo):continue
            mid=(lo+hi)/2
            y=np.linspace(lo[1],hi[1],5)[1:4]
            spatial=min((hi[2]-lo[2])/80,3.5)
            both=[]
            for _,_,origin,mat,idx,ob in (first,second):
                g=Grid(f,ob)
                centers=np.rint((y-origin[1])/g.voxel).astype(int)
                assert np.min(np.diff(centers))>=5
                slices=profiles(g,centers)
                local=(mid-origin)[[0,2]]/g.voxel
                all_angles=[]
                for j in range(3):
                    drift=(y[j]-origin[1])/g.voxel-centers[j]
                    plane=(1-abs(drift))*slices[j,2]+abs(drift)*slices[j,2+int(np.sign(drift))]
                    for deg in (-8,13,34,68):
                        angle=np.deg2rad(deg)
                        # 令体素坐标中的线间距对应相同的世界距离。
                        paths=[]
                        for step,cap,phase in ((4.,72,.37),(4.*mat.cycles.volume_step_rate,72,.37),(.4,4096,.5)):
                            val,_=integrate(plane,g.voxel,angle,local,np.zeros(2),step,cap,phase,spatial/g.voxel)
                            paths.append(val)
                        all_angles.append(np.array(paths)*coeff(idx,.55))
                both.append(np.array(all_angles))
                del g
            a,b=both
            joint=np.exp(-a-b)
            crossing=(a[:,2]>.01)&(b[:,2]>.01)
            # 两层均有显著密度的线才纳入相交统计。
            if not crossing.any():continue
            actual=joint[:,2][crossing]
            single=np.minimum(np.exp(-a[:,2][crossing]),np.exp(-b[:,2][crossing]))
            residual=[float(np.abs(joint[:,k][crossing]-actual).mean()) for k in (0,1)]
            series.append((int(crossing.sum()),float(np.mean(single-actual)),*residual))
    return series

