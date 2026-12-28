"""在现用天空的参数与唯一向日向量下，对比平面与球面指数大气。只供隔离、相对方向及近地平线误差分析。"""
import os
for _key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[_key]='1'
import math,json,numpy as np
from pathlib import Path
from functools import lru_cache
H=Path(__file__).resolve().parent
scene=json.loads((H/"第九任受光核算.json").read_text('utf-8-sig'))
at=scene["天空核算"]["直接可追溯天空"][0]
sun=np.array(list(scene.values())[2],float)
sun/=np.linalg.norm(sun)
mu0=sun[2];elev=math.degrees(math.asin(mu0))
air=float(at["空气"]);aerosol=float(at["气溶胶"]);ozone=float(at["臭氧"])
assert abs(elev-10)<.001 and abs(air-1.32)<1e-5 and abs(aerosol-1.68)<1e-5 and abs(ozone-1.44)<1e-5
# 海平面相对灵敏度，非本片气象实测，非天空节点的逐位复现。
radius,top=6371.,100.
wave=np.array([.65,.55,.45])
rayleigh=air*.008735*wave**(-4.08)
mie=aerosol*.06*(.55/wave)**1.3
absorb=ozone*np.array([.015,.03,.002])
optics=np.stack([rayleigh,mie,absorb])
weights=np.array([.2126,.7152,.0722])
anisotropy=.70
@lru_cache(None)
def quadrature(n):
    a,b=np.polynomial.legendre.leggauss(n)
    return (a+1)*.5,b*.5
def density(h):
    # 各项对高度积分为一。吸收分量不作散射。
    z=math.sqrt(2)*7
    norm=7*math.sqrt(math.pi/2)*(math.erf((top-25)/z)+math.erf(25/z))
    return np.stack([np.exp(-h/8)/(8*(1-np.exp(-top/8))),np.exp(-h/1.2)/(1.2*(1-np.exp(-top/1.2))),np.exp(-.5*((h-25)/7)**2)/norm],axis=-1)
def height(h0,cosine,distance,curved):
    if not curved:return h0+cosine*distance
    start=radius+h0
    step=distance*(2*start*cosine+distance)
    return h0+step/(np.sqrt(start*start+step)+start)
def boundary(h0,cosine,h1,curved):
    if not curved:return (h1-h0)/cosine
    start=radius+h0
    span=(h1-h0)*(2*radius+h0+h1)
    return span/(np.sqrt((start*cosine)**2+span)+start*cosine)
def mass(h0,mu,d,curved,n):
    u,w=quadrature(n)
    h=height(np.asarray(h0)[...,None],np.asarray(mu)[...,None],np.asarray(d)[...,None]*u,curved)
    return np.sum(density(h)*w[:,None],axis=-2)*np.asarray(d)[...,None]
def scatter(mu,azimuth,curved,n):
    # 利用视线与太阳的真实夹角，保持太阳方向与相机无关，绝不加入第二日盘。
    u,w=quadrature(n)
    h=top*u*u
    distance=boundary(0.,mu,h,curved)
    local_mu=((radius*mu+distance)/(radius+h)) if curved else mu+0*h
    ds=2*top*u*w/local_mu
    tm=mass(0.,mu,distance,curved,n)
    direct=mu0*mu+np.sqrt((1-mu0**2)*(1-mu**2))*np.cos(azimuth)
    local_sun=(radius*mu0+direct[:,None]*distance)/(radius+h) if curved else np.full((len(azimuth),n),mu0)
    # 高空远侧的局部仰角可能略负，按最近距离判断是否确被地球遮住。
    impact=(radius+h)*np.sqrt(np.maximum(0.,1-local_sun**2))
    visible=(local_sun>=0.)|(impact>radius)
    trace=np.where(visible,local_sun,1.)
    d=boundary(h,trace,top,curved)
    sm=mass(h,trace,d,curved,n)
    extinction=np.exp(-((sm+tm)@optics))*visible[:,:,None]
    phase=3*(1+direct**2)/(16*np.pi)
    g=anisotropy
    ratio=2*(1-g*g)/((2+g*g)*(1+g*g-2*g*direct)**1.5)
    thick=density(h)
    coeff=thick[None,:,0,None]*rayleigh+ratio[:,None,None]*thick[None,:,1,None]*(.92*mie)
    return np.sum(extinction*ds[None,:,None]*phase[:,None,None]*coeff,axis=1)
def irradiance(curved,n,az_count=40):
    u,w=quadrature(18)
    az=np.pi*(np.arange(az_count)+.5)/az_count
    sky=np.stack([scatter(v,az,curved,n).mean(axis=0) for v in u])
    return 2*np.pi*((w*u)@sky)
def angles(curved,n):
    h=[.02,.05,.1,.2,.5,1,2,5,10,15,30,60,89]
    az=np.radians([0,15,30,60,90,120,150,180])
    return np.array(h),np.stack([scatter(np.sin(np.deg2rad(a)),az,curved,n) for a in h])
def main():
    v=mass(0,1.,top,True,72)
    assert np.max(abs(v-1))<2e-10
    metrics=[];values=[];err=0.
    for curved in (False,True):
        degrees,ref=angles(curved,64)
        _,test=angles(curved,40)
        assert np.isfinite(ref).all() and np.min(ref)>0
        rel=np.max(abs(test/ref-1))
        _,high=angles(curved,96)
        upper=float(np.max(abs(ref/high-1)))
        err=max(err,upper)
        e=irradiance(curved,40);ec=irradiance(curved,48,64)
        z=mass(0.,mu0,boundary(0.,mu0,top,curved),curved,72)
        solar=np.exp(-(z@optics))
        metrics.append(dict(curved=curved,error40=float(rel),error64=upper,hemisphere=e.tolist(),hemisphere_difference=float(np.max(abs(e/ec-1))),
          direct_transmission=solar.tolist(),masses=z.tolist()))
        values.append(high)
    flat,curved=values
    scale=float((np.array(metrics[0]['hemisphere'])@weights)/(np.array(metrics[1]['hemisphere'])@weights))
    ratio=(curved@weights)*scale/(flat@weights)
    # 极小仰角的平面大气视线项趋于病态，按逐方向复算稳定性剔除。
    rows=[]
    for i,a in enumerate(degrees):
        test=np.stack([scatter(math.sin(math.radians(a)),np.radians([0,15,30,60,90,120,150,180]),m,128) for m in (False,True)])
        d=float(np.max(abs(np.stack([flat[i],curved[i]])/test-1)))
        rows.append(dict(elevation=float(a),stable=bool(d<.001),error=d,mid=float(np.median(ratio[i])),range=[float(ratio[i].min()),float(ratio[i].max())],rgb=(curved[i]*scale).tolist()))
    assert all(r['stable'] for r in rows if r['elevation']>=.1)
    assert max(r['hemisphere_difference'] for r in metrics)<.002
    return dict(sun_elevation=elev,normalized_sun=sun.tolist(),assumed_surface_km=0.,assumed_tau550=.06,optical_scales=[air,aerosol,ozone],
        spectral_um=wave.tolist(),control=metrics,g=anisotropy,scale=scale,gap64=err,grid=rows,
        restrictions='isolated single scattering; not renderer, site measurement or geometry visibility',scene_changed=False)
if __name__=='__main__':
    result=main()
    with (H/'第十任曲率天空隔离试验.json').open('x',encoding='utf-8') as f:json.dump(result,f,allow_nan=False,indent=2)
