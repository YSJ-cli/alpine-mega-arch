"""第五项。离线数值复测，无三维运行时依赖。"""
import sys
sys.dont_write_bytecode=True
import csv, math, json, runpy
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
ENTRY=next(p for p in HERE.glob('*.py') if p.name=='patch.py')
api=runpy.run_path(str(ENTRY),run_name='第五项离线')
rng=np.random.default_rng(945)
with np.load(HERE/'离线标定.npz',allow_pickle=False) as pack:
    D=dict(pack)
A=api['AXIS']
B=api['RANGES']
W=api['weather']
C=api['coordinate']
P=api['project']
V=api['velocity']
Z=D['shapes'][0,:,1]
camrows=D['cams']
def require(condition,label):
    if not condition:raise AssertionError(label)
def rotation(q):
    w,x,y,z=q/np.linalg.norm(q)
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                    [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                    [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def optics(f):
    q=camrows[f-1]
    return q[:3],rotation(q[3:7]),1024*q[7]/q[8],np.array([512.-1024*q[9],288.+1024*q[10]])
def csvfile(name,fields,rows):
    with (HERE/name).open('w',newline='',encoding='utf-8-sig') as file:
        dest=csv.writer(file);dest.writerow(fields)
        for line in rows:
            dest.writerow([round(float(v),7) if isinstance(v,(float,np.floating)) else v for v in line])

def calibration():
    require(len(B)==13 and B[0][0]==1 and B[-1][1]==len(camrows)==2082,'覆盖不全')
    require(all(b+1==r for (_,b),(r,_) in zip(B,B[1:])),'重叠或缺帧')
    require(np.array_equal(D['bounds'],B),'镜头区间不一致')
    require(np.all(np.isfinite(camrows)) and np.min(camrows[:,7:9])>0,'相机无效')
    ref=D['reference'];look=camrows[D['auth'][:12]-1]
    require(np.max(np.linalg.norm(look[:,:3]-ref[:,:3],axis=1))<.002,'位置偏差')
    require(np.min(abs(np.sum(look[:,3:7]*ref[:,3:7],axis=1)))>.999998,'朝向偏差')
    require(abs(look[:,7]-ref[:,7]).max()<.001,'焦距偏差')
    audit=D['audit'];diff=camrows[audit[:,0].astype(int)-1,:3]-audit[:,1:]
    require(len(diff)==5 and np.linalg.norm(diff,axis=1).max()<.002,'独立段实测位置不符')
    for f,matrix in enumerate(D['independent'],1633):
        p,r,_,_=optics(f)
        require(np.max(abs(p-matrix[:3,3]))<.002 and np.max(abs(r-matrix[:3,:3]))<.0001,'独立段相机不符')
    require(np.allclose(A,np.array([.741797,-.670625,-.15])/np.linalg.norm([.741797,-.670625,-.15])),'方向偏离首镜')
    require(D['oldseed'][0]!=D['oldseed'][1],'旧种子证据无效')
    require(np.allclose(np.diff(D['firstclock']),119/179,atol=1e-5),'开场变速来源不符')
    require(abs(D['secondclock'][-1]-D['secondclock'][0]-48)<.001,'塔镜变速来源不符')
    pred=np.array([W(f,np.array([24.,38.]))[3] for f in range(1,181)])
    err=abs(D['speeds']-pred)
    require(err.max()<.40 and np.sqrt(np.mean(err**2))<.07,'开场速度包络不符')
    return float(err.max()),float(np.sqrt(np.mean(err**2))),float(np.max(np.linalg.norm(diff,axis=1)))

def frame_checks():
    aggregate=[];records=[];max_err=0.;max_dir=0.;actual=0
    # 对每帧每层的中心、四周八个方向分别做解析微分与透视差分。
    for j,(start,end) in enumerate(B):
        angles=[];flows=[];dy=[];dx=[];inside=0
        for f in range(start,end+1):
            cam=optics(f);p,R,F,c=cam
            t,g,d,s=W(f);v=V(f)
            require(api['_shot'](f)==j and abs(t-(f-1)/30.)<1e-11,'全局时钟不符')
            require(v[2]<0 and v@A>0 and abs(np.linalg.norm(v)-s)<1e-10,'逆风或上浮')
            max_dir=max(max_dir,float(np.linalg.norm(v/s-A)))
            h=1e-3
            v_numeric=(C(p,f+h)-C(p,f-h))*30./(2*h)
            require(np.linalg.norm(v_numeric-v)<.00025,'连续积分导数不符')
            local=R.T@v
            angle=math.degrees(math.atan2(-local[1],local[0]))
            angles.append(angle)
            uv=np.array([[x,y] for x in (96.,512.,928.) for y in (54.,288.,522.)])
            pos=np.concatenate([np.column_stack(((uv[:,0]-c[0])*z/F,
                              -(uv[:,1]-c[1])*z/F,np.full(9,-z))) for z in Z])
            q=p+pos@R.T
            z=-pos[:,2]
            # 横向向右，纵向向下。保留视线方向分量引起的透视伸缩。
            exact=np.column_stack((F*(local[0]*z+pos[:,0]*local[2])/z**2,
                                 -F*(local[1]*z+pos[:,1]*local[2])/z**2))/30.
            tiny=1.e-5
            after=P(q+v*(tiny/30.),cam)[0]
            before=P(q-v*(tiny/30.),cam)[0]
            error=float(abs((after-before)/(2*tiny)-exact).max())
            max_err=max(max_err,error)
            require(error<.0002,'透视微分误差超限')
            centre=exact[4::9]
            normalised=centre*Z[:,None]
            require(np.max(abs(normalised-normalised[0]))<1e-7,'层间比例错误')
            require(np.all(np.diff(np.linalg.norm(centre,axis=1))>0),'近远视差倒置')
            # 相机随动的总光流只在同镜相邻帧计算。切镜禁止把两个画面差当作速度。
            track=['',''];visible=0
            if f<end:
                q1=q[13]+A*(W(f+1)[2]-d)
                nextuv,depth=P(q1,optics(f+1))
                if depth>0 and np.all((nextuv>0)&(nextuv<[1024,576])):
                    track=(nextuv-c).tolist();visible=1;inside+=1;actual+=1
            flows.append(centre)
            dx.append(v[0]);dy.append(v[1])
            records.append([j+1,f,t,g,s,*A.tolist(),*v.tolist(),angle,*centre.flatten().tolist(),
                            visible,*track,error])
        a=np.degrees(np.unwrap(np.radians(angles)))
        idx=int(D['auth'][j]-start);f=int(D['auth'][j])
        aggregate.append([j+1,start,end,f,*A.tolist(),float(a.min()),float(a[idx]),float(a.max()),
                          *flows[idx][1],*flows[idx][-1],inside,len(a)*45])
    require(len(records)==2082 and len(aggregate)==13,'投影漏帧')
    require(9.<aggregate[1][8]<12. and aggregate[3][10]<0 and aggregate[7][11]<0,
            '塔镜或反向视角被错误统一')
    csvfile('逐帧投影.csv',['段序','全局帧','环境秒','阵风权重','速度','方向横','方向纵','方向高',
        '速度横','速度纵','速度高','中心投影角度']+
        ['第'+n+'层每帧像素'+k for n in '一二三四五' for k in '右下']+
        ['随动样点有效','含相机位移右','含相机位移下','投影微分最大误差'],records)
    csvfile('各镜方向.csv',['段序','首帧','尾帧','参考帧','方向横','方向纵','方向高','最小角度',
        '参考角度','最大角度','中远层每帧像素右','中远层每帧像素下','最近层每帧像素右',
        '最近层每帧像素下','有效随动对数','透视校验点数'],aggregate)
    return aggregate,max_err,max_dir,actual

def cut_checks():
    rows=[]
    origin=np.array([11.3,-17.1,7.2])
    for k,f in enumerate([b for _,b in B[:-1]]+[1992]):
        ds=[]
        for b in (24.,31.,38.):
            samples=np.array([C(origin,f+i/8.,b) for i in range(-8,17)])
            dv=np.diff(samples,axis=0)
            require(np.min(dv@A)>0 and np.max(dv[:,2])<0,'切点倒退')
            require(np.max(abs(np.cross(dv,A)))<1.e-9,'横风方向跳变')
            dist=float(np.linalg.norm(C(origin,f+1,b)-C(origin,f,b)))
            require(24/30.-1.e-8<=dist<=46/30.+1.e-8,'切点速度超限')
            require(np.linalg.norm(V(f+.5+1.e-6,b)-V(f+.5-1.e-6,b))<1e-4,'切点速度不连续')
            ds.append(dist)
        rows.append([f,f+1,W(f)[0],W(f+1)[0],*ds])
    csvfile('切点实测.csv',['前帧','后帧','前秒','后秒','慢组路程','中组路程','快组路程'],rows)
    # 场景时间跨越完整阵风周期，积分不回卷，任意顺序求值一致。
    for f in range(1,2083,180):
        require(np.linalg.norm(C(origin,f+.00001)-C(origin,f-.00001))<.00004,'周期不连续')
    frames=rng.permutation(2082)+1
    for b in (24.,31.,38.):
        points=np.array([C(origin,int(f),b) for f in frames])[np.argsort(frames)]
        increments=np.diff(points,axis=0)
        require(np.min(increments@A)>.79 and np.max(increments[:,2])<0,'乱序还原错误')
    return len(rows)

def particle_checks():
    total=0;overlap=0;peak=0.;rows=[]
    def cache(frame,cam):
        found={}
        for j,b,keys,o,p,a,w,fade,r in api['world_field'](frame,cam,True):
            require(np.all((r>=.00075)&(r<=.0023)),'雪芯半径越界')
            require(np.max(abs(np.sum(a*w,axis=1)))<1.e-8,'粒子侧向不正交')
            require(np.min(a@A)>0,'粒子逆向')
            for idx,key in enumerate(keys):
                z=(j,b,*key.tolist())
                require(z not in found,'重复世界粒子')
                found[z]=p[idx]
        return found
    for j,f in enumerate(D['auth']):
        c=optics(int(f));v,faces,levels=api['geometry'](int(f),c)
        require(np.isfinite(v).all() and np.min(faces)==0 and np.max(faces)==len(v)-1,'网格越界')
        require(len(faces)==len(levels) and len(v)*3==8*len(faces),'拓扑错误')
        counts=np.bincount(levels,minlength=5)//3
        require(min(counts)>0,'有空层')
        total+=int(counts.sum());rows.append([j+1,int(f),*counts.tolist()])
        if j in (0,1,12):
            v2,faces2,levels2=api['geometry'](int(f),c)
            require(np.array_equal(v,v2) and np.array_equal(faces,faces2) and
                    np.array_equal(levels,levels2),'重入不确定')
    for f in (180,240,600,1632,1992):
        camera=optics(f)
        before=cache(f,camera);after=cache(f+1,camera)
        keys=set(before).intersection(after);overlap+=len(keys)
        require(len(keys)>100,'跨切点追踪样本不足')
        steps=np.array([W(f+1,b)[2]-W(f,b)[2] for b in api['_BASE']])
        error=max(np.linalg.norm(after[k]-before[k]-A*steps[k[1]]) for k in keys)
        peak=max(peak,error)
        require(error<1.e-8,'同一世界粒子切镜重置')
    csvfile('几何抽样.csv',['镜序','参考帧','最远层','中远层','中层','中近层','最近层'],rows)
    return total,overlap,peak

def main():
    mx,rm,pose=calibration();rows,err,direrr,actual=frame_checks()
    cuts=cut_checks();count,same,skip=particle_checks()
    # 明确列出与原始量测的偏差和验收范围。
    result={'正式镜数':12,'独立段帧数':450,'总帧数':2082,'每帧投影样点':45,'校验点数':2082*45,
        '随动有效样本':actual,'切点含独立段内部':cuts,'五层几何粒子数':count,'重合追踪粒子':same,
        '切点最大位置误差':float(skip),'投影最大误差':float(err),'方向误差':float(direrr),
        '开场速度包络最大误差':mx,'开场速度包络均方根误差':rm,'独立段锚点位置最大误差':pose,
        '世界方向':A.tolist(),'场景启动':False,'画面验收':False}
    (HERE/'验证数值.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print('离线数值通过，画面待验收')
if __name__=='__main__':
    main()
