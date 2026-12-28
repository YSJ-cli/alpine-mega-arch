"""隔离光学候选。所有估算使用当前时刻唯一太阳和源相机，不读取或写入场景。"""
import os,sys,math,runpy,re,json,csv,ctypes
from pathlib import Path
if os.name=='nt':
    k=ctypes.windll.kernel32
    k.SetPriorityClass(k.GetCurrentProcess(),0x40)
    k.SetProcessAffinityMask(k.GetCurrentProcess(),3)
for name9 in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name9]='1'
import numpy as np
from PIL import Image
H=Path(__file__).resolve().parent
LOADER=H/"太阳边界复算.py"
TABLE=H/"..\\..\\夜间优化\\六\\遮挡筛查.csv"
PROOF=H/"..\\样片\\S02B_234\\渲染前核验.json"
IMAGE=H/"..\\样片\\S02B_234\\原图.jpg"
OUTPUT=H/'第九任散射对照.json'
DEG=np.pi/180
def need(ok):
    if not ok:raise ValueError('光学数据不一致')
def vec(t):
    return np.array([float(s) for s in re.findall(r'[-+]?(?:\d*\.\d+|\d+)(?:[Ee][+-]?\d+)?',t)])
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-12)
def angle(v,w):return np.arccos(np.clip((v*w).sum(axis=-1),-1.,1.))/DEG
def camera(q):
    w,x,y,z=unit(np.array(q)).T
    return np.stack((1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y),2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x),2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)),axis=-1).reshape(-1,3,3)
def saturation(gamma,z,g=.76):
    # 无量纲相函数，积分为一。只用于角分布，不增加可见太阳盘或直射光。
    mu=np.cos(gamma*DEG)
    r=3*(1+mu*mu)/(16*np.pi)
    h=(1-g*g)/(4*np.pi*(1+g*g-2*g*mu)**1.5)
    # 候选的气溶胶取向采用归一化的科内特与尚克斯相函数。
    c=1.5*(1+mu*mu)*h/(2+g*g)
    return r,h,c
def airmass(z):
    a=np.maximum(0.,np.arcsin(np.clip(z,-1,1))/DEG)
    return 1/(np.sin(a*DEG)+0.50572*(a+6.07995)**(-1.6364))
def reference(gamma,z,sun_z,g=.76,rayleigh=.10,aerosol=.035):
    # 平行分层单散射的方向积分。无云，无多次散射，不当作绝对亮度。
    v=airmass(z);s=airmass(sun_z);tau=rayleigh+aerosol
    d=tau*(v-s)
    f=np.where(abs(d)<1e-6,1-d/2+d*d/6,-np.expm1(-d)/np.where(abs(d)<1e-6,1.,d))
    path=np.exp(-tau*s)*v*f
    r,h,c=saturation(gamma,z,g)
    return np.where(z>=0,path*(rayleigh*r+aerosol*h),0.),np.where(z>=0,path*(rayleigh*r+aerosol*c),0.)
def rational(x):
    if isinstance(x,dict):return {str(k):rational(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [rational(v) for v in x]
    if isinstance(x,np.ndarray):return rational(x.tolist())
    if isinstance(x,(float,np.floating)):return round(float(x),8)
    if isinstance(x,np.integer):return int(x)
    if isinstance(x,np.bool_):return bool(x)
    return x
def check_phase(sun):
    mu=(np.arange(200000)+.5)/100000-1
    err=[]
    for g in (.60,.76,.85):
        for ph in saturation(np.arccos(mu)/DEG,0,g):
            err.append(abs(float(ph.mean()*4*np.pi)-1))
    need(max(err)<2e-7)
    # 逐层求积与闭式解交叉验证，包含同一高度的极限。
    heights=np.array([.5,1,5,10,30,60,80])*DEG
    z=np.sin(heights);dist=abs(heights/DEG-10)
    v=airmass(z);s=airmass(sun[2]);layers=(np.arange(8192)+.5)/8192
    p=np.exp(-.135*(v[:,None]*(1-layers)+s*layers)).mean(axis=1)*v
    r,h,c=saturation(dist,z)
    ca=reference(dist,z,sun[2])[1]
    residual=np.max(abs(p*(.1*r+.035*c)-ca))
    need(residual<1e-7)
    return dict(相函数积分最大误差=max(err),分层积分最大偏差=residual,日向空气质量=s,近地平空气质量=airmass(0))
def fresnel(ci,eta):
    ci=np.clip(ci,0,1)
    ct=np.sqrt(1-(1-ci*ci)/(eta*eta))
    return .5*(((ci-eta*ct)/(ci+eta*ct))**2+((eta*ci-ct)/(eta*ci+ct))**2)
def reflectance(rows,sun):
    samples=[]
    with TABLE.open(encoding='utf-8-sig') as f:
        for row in list(csv.reader(f))[1:]:
            p=vec(row[8]);n=vec(row[9]);ids=vec(row[10])
            if len(p)!=3 or len(n)!=3:continue
            need(abs(np.linalg.norm(n)-1)<1e-3)
            n=unit(n);fr=int(row[1]);cam=vec(rows[fr-1][2])
            v=unit(cam-p);nv=n@v;nl=n@sun
            ri=unit(2*nl*n-sun);rv=unit(2*nv*n-v)
            mis=angle(ri,v);rec=angle(rv,sun)
            need(abs(mis-rec)<1e-5)
            half=unit(v+sun);delta=angle(n,half)
            # 只有视线与日光都在正面才可能直接反光。几何记录不代表透射可见性。
            front=bool(nv>0 and nl>0)
            samples.append(dict(源帧=fr,类别=row[2] if row[2] in ('地面','建筑','车辆','飞机') else '其他',视向余弦=nv,日向余弦=nl,反射夹角=mis,互易残差=abs(mis-rec),半向量差=delta,双正面=front,介质示意反射率=fresnel(nv,1.5) if front else None,几何相交计数=ids))
    front=[x for x in samples if x['双正面']]
    return dict(取样=len(samples),双正面=len(front),几何最小夹角=min((x['反射夹角'] for x in front),default=None),互易最大误差=max(x['互易残差'] for x in samples),双正面中五度内=sum(x['反射夹角']<5 for x in front),代表点=samples)
def sky(rows,sun):
    qr=camera([vec(x[3]) for x in rows]);fl=np.array([float(x[4]) for x in rows]);sw=np.array([float(x[5]) for x in rows])
    c=np.einsum('nji,j->ni',qr,sun);depth=-c[:,2]
    need(max(abs(depth-np.array([float(x[8]) for x in rows])))<1e-5)
    ix=depth>.005;uv=np.column_stack((.5+fl/sw*c[:,0]/depth,.5-(16/9)*fl/sw*c[:,1]/depth))
    ref=np.full((len(rows),2),np.nan)
    for i,a in enumerate(rows):
        p9=vec(a[9])
        if len(p9)==2:ref[i]=p9
    need(np.isfinite(ref[ix]).all())
    # 近视平面之外的投影会放大相机四元数的量化误差。保留全样本像素偏差并独立核对方向。
    valid=(depth>0)&np.isfinite(ref).all(axis=1)
    inside=valid&((ref>=0)&(ref<=1)).all(axis=1)
    reproj=unit(np.stack([(ref[valid,0]-.5)*sw[valid]/fl[valid],(.5-ref[valid,1])*sw[valid]/fl[valid]*9/16,-np.ones(int(valid.sum()))],axis=-1))
    aerr=angle(reproj,c[valid])
    allres=np.max(np.abs((uv[valid]-ref[valid])*[1280,720]))
    residual=np.max(np.abs((uv[inside]-ref[inside])*[1280,720]))
    need(int(inside.sum())==1201 and residual<.01 and np.max(aerr)<.001)
    need(np.all((depth<0)==(~np.isfinite(ref[:,0]))))
    # 同一太阳在各镜头的世界方向必须一致，换镜不能改变大气。
    err=np.max(np.linalg.norm(np.einsum('nij,nj->ni',qr,c)-sun,axis=-1))
    need(err<1e-6)
    a=np.linspace(-.5,.5,17);b=np.linspace(.5,-.5,9)
    x,y=np.meshgrid(a,b);grid=np.array([x.ravel(),y.ravel()*9/16]).T
    u=np.repeat(grid[None,:,:],len(rows),axis=0)*(sw/fl)[:,None,None]
    dirs=np.einsum('nij,nkj->nki',qr,unit(np.concatenate([u,-np.ones(u.shape[:2]+(1,))],axis=-1)))
    gamma=angle(dirs,sun);z=dirs[:,:,2];mask=z>=0
    # 两种相函数都以唯一太阳为轴。全世界天顶半球的辐照度归一防止额外补光。
    zz=(np.arange(192)+.5)/192;aa=(np.arange(720)+.5)*2*np.pi/720
    az,el=np.meshgrid(aa,zz);h=np.sqrt(1-el*el)
    hemi=np.stack([np.cos(az)*h,np.sin(az)*h,el],axis=-1)
    summary=[]
    for g in (.60,.76,.85):
        r,cand=reference(angle(hemi,sun),el,sun[2],g)
        scale=np.sum(r*el)/np.sum(cand*el)
        dr,dc=reference(gamma,z,sun[2],g);dc=dc*scale
        delta=dc-dr
        valid=mask&(dr>1e-12)
        ratio=dc[valid]/dr[valid]; rel=abs(np.sum((r-cand*scale)*el))/np.sum(r*el)
        need(rel<1e-10 and np.isfinite(dc).all() and np.min(dc)>=0)
        summary.append(dict(非对称因子=g,能量配平系数=scale,水平辐照残差=rel,候选相对参照分位=np.percentile(ratio,[1,50,99]),日向二十度内点数=int(np.sum(valid&(gamma<20))),日向中值比=np.median(dc[valid&(gamma<20)]/dr[valid&(gamma<20)]),背向中值比=np.median(dc[valid&(gamma>90)]/dr[valid&(gamma>90)])))
    cand_rows=[]
    for i in (473,533,658,678,679,680,1497):
        cand_rows.append(dict(帧=i+1,太阳左上原点投影=uv[i],最近天空夹角=gamma[i][mask[i]].min() if mask[i].any() else None,天穹格点=int(mask[i].sum())))
    return dict(帧数=len(rows),相机射线数=int(gamma.size),地平线上方射线数=int(mask.sum()),太阳轴回算误差=err,画内最大像素偏差=residual,画内帧数=int(inside.sum()),有效正深度帧=int(valid.sum()),正深度最远画外误差像素=allres,全方向误差角度上限=np.max(aerr),参照测试=summary,重点帧=cand_rows),uv
def plate(uv):
    proof=list(json.loads(PROOF.read_text(encoding='utf-8-sig')).values())
    f=int(proof[2]);proj=list(proof[1].values())[3];left=np.array([proj[0],1-proj[1]])
    residual=np.linalg.norm((left-uv[f-1])*[1024,576])
    need(residual<.05)
    need(0<IMAGE.stat().st_size<1000000)
    with Image.open(IMAGE) as im:
        need(im.size==(1024,576));rgb=np.asarray(im.convert('RGB'),float)/255
    y=rgb@np.array([.2126,.7152,.0722])
    return dict(源帧=f,正确投影误差像素=residual,画内=bool(np.all((left>=0)&(left<=1))),显示亮度百分位=np.percentile(y,[1,10,50,90,99]),暗部比例=np.mean(y<.02),高亮比例=np.mean(y>.98),注意='显示编码下的像素统计，不能反推辐射或镜面质量。')
def main():
    lib=runpy.run_path(str(LOADER),run_name='probe')
    rows,sun=lib["load"]()
    sun=unit(np.array(sun))
    need(len(rows)==2082 and abs(np.arcsin(sun[2])/DEG-10)<1e-5)
    m=check_phase(sun);a=reflectance(rows,sun);r,uv=sky(rows,sun);platecheck=plate(uv)
    result=dict(校验=m,视线=r,反射=a,代表图=platecheck,边界='无云分层单散射的相函数对照，不代替场景遮挡、表面着色、真实亮度或用户验收。折射率仅作敏感度示意。',写入场景=False)
    return rational(result)
if __name__=='__main__':
    report=main()
    if not OUTPUT.exists():OUTPUT.write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
