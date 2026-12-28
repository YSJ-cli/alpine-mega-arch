"""离线核验和可复现交件。只向本目录写数值表和简短结果，不调用三维程序。"""
from pathlib import Path
import runpy,types,json,math,csv,itertools,sys
import numpy as np
BASE=Path(__file__).resolve().parent
def load(name):return types.SimpleNamespace(**runpy.run_path(str(BASE/name)))
P=load('patch.py')
M=load('measure.py')
def check(ok):
    if not ok:raise AssertionError('离线核验未通过')
def basis(q):
    w,x,y,z=q
    r=np.array([1-2*(y*y+z*z),2*(x*y+w*z),2*(x*z-w*y)])
    u=np.array([2*(x*y-w*z),1-2*(x*x+z*z),2*(y*z+w*x)])
    f=np.array([-2*(x*z+w*y),-2*(y*z-w*x),-1+2*(x*x+y*y)])
    return np.array([r,u,f])
def uv(points,e,B,asp=16/9):
    v=(points-e)@B.T
    check(v[:,2].min()>P.NEAR and v[:,2].max()<P.FAR)
    return .5+(v[:,:2]/v[:,2:])*np.array([1.,-asp])*(P.LENS/P.WIDTH)
def boxdist(eye,lo,hi):
    return np.linalg.norm(np.maximum(0,np.maximum(lo-eye,eye-hi)),axis=1)
def ray(tri,eye,tar):
 d=tar-eye
 r=tri[:,0];u=tri[:,1]-r;v=tri[:,2]-r
 p=np.cross(d,v);q=np.cross(eye-r,u)
 dot=lambda x,y:np.einsum('...i,...i->...',x,y)
 det=dot(u,p)
 with np.errstate(divide='ignore',invalid='ignore'):
  a=dot(eye-r,p)/det;b=dot(q,d)/det;t=dot(q,v)/det
 ok=(np.abs(det)>1e-10)&(a>=-1e-8)&(b>=-1e-8)&(a+b<=1+1e-8)&(t>1e-6)&(t<1.000001)
 return np.min(t[ok],initial=2.)

def hitboxes(b,eye,tar):
 d=tar-eye
 with np.errstate(divide='ignore',invalid='ignore'):
  z=(b-eye)/np.where(abs(d)<1e-12,1e-12,d)
 h0=z.min(1).max(1);h1=z.max(1).min(1)
 return np.where((h0<h1)&(h0>0)&(h0<1.000001),h0,2.)

def save_csv(name,rows):
    with (BASE/name).open('w',newline='',encoding='utf-8-sig') as f:
        csv.writer(f).writerows(rows)
def metrics(boxes,faces,meta,save=True):
    b=boxes[:,4:].reshape(-1,2,3)
    tri=faces[:,4:].reshape(-1,3,3)
    lo,hi=b[:,0],b[:,1]
    tube=np.array([0.,-P.RADIUS,P.EYE])
    a,bhi=tri.min(1),tri.max(1)
    dm=boxdist(tube,a,bhi)<20
    check(dm.any())
    deck=(boxes[:,0]==29)&(boxes[:,1]==124)&(lo[:,1]<-P.RADIUS)&(hi[:,1]>-P.RADIUS)
    check(deck.sum()==1)
    left,right,top=lo[deck,0][0],hi[deck,0][0],hi[deck,2][0]
    y0,y1=lo[deck,1][0],hi[deck,1][0]
    check(1.65<P.EYE-top<1.75 and abs(left+right)<.01)
    ix=np.isin(boxes[:,0],[19,20,22,69,68,32,14])
    C=np.array(list(itertools.product([0,1],repeat=3)))
    corners=(lo[ix,None,:]+C[None,:,:]*(hi[ix,None,:]-lo[ix,None,:])).reshape(-1,3)
    shell=np.r_[corners,tri[np.isin(faces[:,0],[19,20,79])].reshape(-1,3)]
    shell=shell[(shell[:,2]>=180)&(shell[:,1]>-180)]
    # 对中心轴取相同三个深度层的投影下沿。下部是有意出画的近景，单独计。
    basepts=np.array([[0,-110,z] for z in (120.,138.,160.)])
    pts=[]
    for ix,point in [(21,[-35.17,-144.125,260.2584]),(69,[-21.62,-63.395,422.49])]:
        xyz=b[boxes[:,0]==ix].mean(1)
        nearest=xyz[np.linalg.norm(xyz-point,axis=1).argmin()]
        check(np.linalg.norm(nearest-point)<.01)
        pts.append(nearest)
    pts=np.array(pts)
    aim=np.array([0.,0.,P.AIM])
    refs=np.vstack([aim,pts,basepts])
    margins=np.full(4,1.);alts=np.full(4,1.)
    bound=[];checks=[];tracking=[];path=[];roll=[];floor=[];reserve=[]
    curve=[];times=[];motion=[];front=[];eye_positions=[]
    coords=[];w,h=P.SIZE
    shotrows=[['局部帧','局部秒','源场景帧','源整数帧','源子帧','新剪辑帧','方位角度','角速度度每秒','线速度单位每秒','横','纵','高','四元标量','四元横','四元纵','四元高','毫米','近层横像素','近层纵像素','远层横像素','远层纵像素','瞄点像素偏差','实例净距','三角包围盒净距']]
    edges=[['局部帧','左余量百分比','右余量百分比','上余量百分比','下余量百分比','下层一百二十纵向百分比','中线首实例距离','近层首拦比','远层首拦比','中线外部抢挡','近层面片抢挡','远层面片抢挡']]
    # 全路径每半帧一次，额外对每个动作键之间的四元数线性插值作复算。
    angles=[];interr=[];armarg=[]
    for half in range(2*P.COUNT-1):
        frame=1+half/2
        sample=P.sample(frame)
        eye=np.array(sample['location']);q=np.array(sample['quaternion'])
        check(abs(np.dot(q,q)-1)<1e-10)
        if half%2:
            end=P.sample(frame+.5);start=P.sample(frame-.5)
            actual=(np.array(start['location'])+np.array(end['location']))*.5
            aq=np.array(start['quaternion'])+np.array(end['quaternion'])
            aq=aq/np.linalg.norm(aq)
            interr.append(np.linalg.norm(actual-eye))
            eye,q=actual,aq
        B=basis(q)
        check(np.linalg.norm(B@B.T-np.eye(3))<1e-8)
        roll.append(abs(math.degrees(math.asin(B[0,2]))))
        vals=uv(refs,eye,B)
        tracking.append(np.linalg.norm((vals[0]-.5)*P.SIZE))
        armarg.append(min(eye[0]-left,right-eye[0],eye[1]-y0,y1-eye[1]))
        floor.append(eye[2]-top)
        db=boxdist(eye,lo,hi).min()
        df=min(20-np.linalg.norm(eye-tube),boxdist(eye,a[dm],bhi[dm]).min())
        reserve.append([db,df])
        eye_positions.append(eye)
        if half%2:continue
        frame=int(frame)
        times.append(sample['source']);angles.append(sample['angle'])
        curve.append(sample['omega']);motion.append(sample['speed'])
        check(abs(sample['lens']-17.8)<1e-9)
        check(P.source_for_edit(sample['edit'])==sample['source'])
        screen=uv(shell,eye,B)
        e=np.r_[screen[:,0].min(),1-screen[:,0].max(),screen[:,1].min(),1-screen[:,1].max()]
        margins=np.minimum(margins,e)
        # 另一生产规格仅略改纵横比，横向感光宽相同。
        v=(screen[:,1]-.5)*((854/480)/(16/9))+.5
        alts=np.minimum(alts,[e[0],e[1],v.min(),1-v.max()])
        coords.append((vals[1:3]*P.SIZE).reshape(-1));bound.append(vals[3:,1])
        hits=[]
        for j,point in enumerate(refs[:3]):
            frac=hitboxes(b,eye,point)
            k=frac.argmin()
            hits.append((int(boxes[k,0]),frac[k]))
        check(hits[0][0]==20 and hits[1][0]==21 and hits[2][0]==69)
        front.append([hits[0][1]*np.linalg.norm(aim-eye),hits[1][1],hits[2][1]])
        src=sample['source'];whole=int(src)
        data=[frame,(frame-1)/P.FPS,src,whole,src-whole,int(sample['edit']),angles[-1],curve[-1],motion[-1],*eye,*q,P.LENS,*coords[-1],tracking[-1],db,df]
        shotrows.append([round(float(z),10) if not isinstance(z,int) else z for z in data])
        if frame in (1,2,15,30,45,60,61,75,90,106,119,120):
            samplehits=[ray(tri,eye,p) for p in refs[:3]]
            # 中线应先达塔体代理。近远点位于各自构件中心，末端允许被本构件表面包住。
            flags=[int(samplehits[z]+1e-6<hits[z][1]) for z in range(3)]
            checks.append(flags)
            edges.append([frame,*[round(float(v),6) for v in [*(100*e),100*vals[3,1],*front[-1]]],*flags])
    speed=np.array(curve)
    coords=np.array(coords);bound=np.array(bound);front=np.array(front)
    delta=coords[-1]-coords[0]
    peakstep=np.linalg.norm(np.diff(np.array(eye_positions)[::2],axis=0),axis=1).max()
    # 相邻两次采样之间使用位移的半步长作连续路径保守扣减，近裁面用外接球包住四角。
    inflation=P.NEAR*math.sqrt(1+(P.WIDTH/(2*P.LENS))**2*(1+(h/w)**2))
    clearance=np.min(reserve,axis=0)-peakstep/4-inflation
    check(min(clearance)>1 and min(armarg)>.5 and max(roll)<1e-7)
    check(max(tracking)<.001 and max(interr)<.001)
    check(min(margins)>.06 and min(alts)>.06 and bound[:,0].min()>1 and bound[:,1].max()<1)
    check(not np.any(checks) and front[:,1:].min()>.98)
    check((times[0],times[-1])==(181.,240.) and np.max(abs(np.diff(times)-59/119))<1e-10)
    check(np.min(np.diff(angles))>0 and speed[0]==speed[-1]==0 and max(abs(speed-speed[::-1]))<1e-8)
    check(max(speed)<1 and abs(delta[0]-delta[2])>10)
    check([P.source_for_edit(i) for i in (1,180,181,300,301,1692,1693,2142)]==[1,180,181,240,241,1632,1633,2082])
    for v in (0,-1,121,float('nan'),math.inf):
        try:P.sample(v)
        except ValueError:continue
        raise AssertionError('局部帧越界未拒绝')
    # 同一竖直平面上的平行立边。透视上收用于检验竖向尺度，避免强制矫正为平行线。
    mid=P.sample(60.5)
    lines=uv(np.array([[-34.,-44.,160.],[34.,-44.,160.],[-34.,-44.,412.],[34.,-44.,412.]]),np.array(mid['location']),basis(mid['quaternion']))
    widths=[(lines[j+1,0]-lines[j,0])*w for j in (0,2)]
    check(0<widths[1]<widths[0] and np.max(abs(lines[[0,2],1]-lines[[1,3],1]))<1e-9)
    # 以单精度模拟动作键存储，另算关键帧位置与瞄点误差。
    fp_err=[]
    for i in range(1,P.COUNT+1):
        v=P.sample(i)
        fq=np.array(v['quaternion'],dtype=np.float32).astype(float)
        fe=np.array(v['location'],dtype=np.float32).astype(float)
        fp_err.append(np.linalg.norm((uv(aim[None],fe,basis(fq/np.linalg.norm(fq)))[0]-.5)*P.SIZE))
    check(max(fp_err)<.001)
    report={'场景复核':meta,
            '时间':{'局部帧数':P.COUNT,'秒':P.COUNT/P.FPS,'首尾源帧':[times[0],times[-1]],'延长帧':P.SHIFT,'采样步长':59/119,'原场景未写入':True},
            '机位':{'水平半径':P.RADIUS,'眼位高':P.EYE,'实例顶面估算':top,'眼位离面':min(floor),'甲板边缘余量':min(armarg),
                    '瞄高':P.AIM,'俯仰角度':math.degrees(P.PITCH),'焦距毫米':P.LENS,'水平垂直视角':[math.degrees(2*math.atan(x/(2*P.LENS))) for x in (36,20.25)],
                    '首尾机位':[eye_positions[0].tolist(),eye_positions[-1].tolist()],'总角度':2*P.HALF,'弧长':math.radians(2*P.HALF)*P.RADIUS},
            '运动':{'首中尾角速度':[speed[0],speed[59],speed[60],speed[-1]],'理论峰值角速度':P.sample(60.5)['omega'],
                    '线速度峰值':P.sample(60.5)['speed'],'离散最大角加速度':abs(np.diff(speed)).max()*P.FPS,
                    '最大整步位移':peakstep,'半帧最大位置误差':max(interr),'最大横滚角':max(roll),'瞄点最大像素误差':max(tracking)},
            '构图':{'竖线下上端宽度像素':widths,'单精度瞄点最大像素误差':max(fp_err),'上部采样点':len(shell),'左右上下余量百分比':(100*margins).tolist(),'另一规格余量百分比':(100*alts).tolist(),
                    '下部三层纵坐标百分比':(bound[59]*100).tolist(),'近远参考点':pts.tolist(),
                    '近远首帧像素':coords[0].tolist(),'近远末帧像素':coords[-1].tolist(),
                    '近远横纵位移像素':delta.tolist(),'水平差动像素':abs(delta[0]-delta[2]),
                    '近远横向最大帧步长像素':np.max(abs(np.diff(coords[:,[0,2]],axis=0)),axis=0).tolist()},
            '遮挡与净距':{'轨迹采样数':len(reserve),'近裁面外接半径':inflation,'实例与三角盒最小距离':np.min(reserve,axis=0).tolist(),
                    '扣减近裁及步间余量后':clearance.tolist(),'中线最前塔柱距离范围':[front[:,0].min(),front[:,0].max()],
                    '近远首拦最小路程比':front[:,1:].min(0).tolist(),'实例射线数':3*P.COUNT,
                    '面片抽测射线数':len(checks)*3,'先于目标代理的面片命中数':np.sum(checks).item()},
            '结论':'数值检查通过。静态代理不等同求值网格，未在三维软件内运行，未过画面验收。'}
    if save:
        save_csv('逐帧.csv',shotrows);save_csv('边界.csv',edges)
        (BASE/'核验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False,default=float)+'\n',encoding='utf-8')
    return report
def main():
    check(__debug__)
    return metrics(*M.measure(P))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('请启用正常断言')
    main()
    print('离线计算通过，尚未完成画面验收。')
