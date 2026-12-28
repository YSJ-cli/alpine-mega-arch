"""第十一任隔离试算。只消费分层报告和对应复核，不载入工程，不调用渲染。"""
import json, math, hashlib, os, statistics as st, sys
from pathlib import Path
from collections import Counter
H=Path(__file__).resolve().parent
def at(d,*args):
    for i in args:d=d[i] if isinstance(d,list) else tuple(d.values())[i]
    return d
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dot(a,b):return sum(x*y for x,y in zip(a,b,strict=True))
def norm(a):return math.sqrt(dot(a,a))
def unit(a):
    m=norm(a)
    if m<=1e-9:raise ValueError(1)
    return tuple(x/m for x in a)
def scale(a,f):return tuple(x*f for x in a)
def add(a,b):return tuple(x+y for x,y in zip(a,b,strict=True))
def angle(a,b):return math.degrees(math.acos(min(1,max(-1,dot(unit(a),unit(b))))))
def reflect(i,n):return add(i,scale(n,-2*dot(n,i)))
def summarize(xs):
    xs=sorted(xs)
    if not xs:return []
    def q(a):
        j=(len(xs)-1)*a;i=int(j)
        return round(xs[i]+(xs[min(i+1,len(xs)-1)]-xs[i])*(j-i),7)
    return [q(k) for k in (0,.1,.5,.9,1)]
def fresnel(c,eta):
    c=max(0,min(c,1));t=math.sqrt(max(0,1-(1-c*c)/(eta*eta)))
    return .5*(((c-eta*t)/(c+eta*t))**2+((eta*c-t)/(eta*c+t))**2)
def ggx(theta,r):
    # 各向同性分布相对于同粗糙度峰值的比值。不能当作强度。
    a2=r**4;t=math.radians(theta)
    return (a2/(math.sin(t)**2+a2*math.cos(t)**2))**2
def analyze(d,quant):
    rows=at(d,8);sun=unit(at(d,14));diameter_deg=at(d,15)
    assert abs(diameter_deg-.81)<.0001 and min(len(rows),len(at(d,9)))>0
    assert len({(at(v,0),at(v,1)) for v in rows})==len(rows)
    assert max(abs(x-y) for x,y in zip(sun,at(quant,2)))<1e-5
    surface=[]; kinds=Counter(); back=Counter(); nextstate=Counter()
    for x in rows:
        near=at(x,4)
        if not near:continue
        a=near[0]; raw=unit(at(a,10));p=at(a,9);i=unit(at(x,3));v=scale(i,-1)
        assert abs(norm(at(a,10))-1)<1e-4 and abs(norm(at(x,3))-1)<1e-4
        n=raw if dot(raw,v)>=0 else scale(raw,-1)
        assert bool(dot(raw,v)<0)==at(a,6)
        rv=reflect(i,n)
        assert abs(norm(rv)-1)<1e-7 and abs(dot(rv,n)-dot(v,n))<1e-6
        assert norm(add(reflect(rv,n),v))<1e-6
        ns=dot(n,sun);nv=dot(v,n)
        tilt=angle(n,add(v,sun))
        gap=angle(rv,sun)
        # 反射方向的角变化最多为法线偏转的两倍，所以这是保守下界。
        min_tilt=max(0,(gap-diameter_deg/2)*.5)
        assert min_tilt<=tilt+1e-5
        kinds[at(x,7)]+=1
        if at(a,6):back[at(a,0)]+=1
        row={'grid':[at(x,0),at(x,1)],'back':at(a,6),'depth':at(a,8),'cos_v':nv,'cos_s':ns,
             'glint_gap':gap,'center_half':tilt,'tilt_floor':min_tilt,'sky_direction':rv[2]>0,
             'sun_same_side':ns>0,'cos_abs_s':abs(ns),'ray_z':rv[2]}
        if at(x,9):
            b=at(x,9,0);nextstate[at(b,3)]+=1
            diff=add(at(b,9),scale(p,-1));step=dot(diff,i)
            residual=norm(add(diff,scale(i,-step)))
            row.update(next_distance=step,lateral=residual,next_agrees=step>0 and residual<max(.0001,step*3e-5))
        if len(x)>10:
            assert abs(at(x,12)-ns)<1e-4 and abs(at(x,17)-gap)<.02
            assert sum(at(x,15).values())==37 and sum(at(x,16).values())==32
            row.update(disk=at(x,15),sky=at(x,16),normal_offset_stable=len(set(at(x,14)))==1)
        surface.append(row)
    rear=[r for r in surface if r['back']];valid=[r for r in surface if 'disk' in r]
    assert len(valid)==len(at(quant,6,11))
    glass=[]
    mat=at(d,10,0)
    # 以首层材质的实际节点图筛选。玻璃公式只做均匀介质平界面对照。
    if len(back)==1 and at(mat,5)==0 and at(mat,11)==[.105] and all(at(x,4,0,1)==at(mat,2) for x in rows if at(x,4) and at(x,4,0,6)):
        glass=rear
    sensitivity=[]
    for eta in [1.45,1.5,1.52]:
        vals=[fresnel(r['cos_v'],eta) for r in glass]
        sensitivity.append({'ior':eta,'single':summarize(vals),'flat_parallel_plate':summarize(2*x/(1+x) for x in vals)})
    def metrics(pool):
        return {'n':len(pool),'sun_same_side':sum(r['sun_same_side'] for r in pool),
                'above_horizon':sum(r['sky_direction'] for r in pool),
                'depth':summarize(r['depth'] for r in pool),'cos_v':summarize(r['cos_v'] for r in pool),
                'sun_gap_deg':summarize(r['glint_gap'] for r in pool),
                'sun_tilt_lower_deg':summarize(r['tilt_floor'] for r in pool),
                'next_consistent':sum(r.get('next_agrees',False) for r in pool),
                'next_distance':summarize(r['next_distance'] for r in pool if r.get('next_agrees')),
                'tilt_possible':{str(t):sum(r['tilt_floor']<=t for r in pool) for t in [0,.25,.5,1,2,5]},
                'side_ambiguous':{str(t):sum(abs(r['cos_s'])<=math.sin(math.radians(t+diameter_deg*.5)) for r in pool) for t in [0,.25,.5,1,2,5]}}
    stress=[]
    for rough in [.035,.07,.105,.13,.25,.45,.70]:
        width=math.degrees(math.asin(min(1,math.sqrt((math.sqrt(2)-1)*rough**4/(1-rough**4)))))
        assert abs(ggx(width,rough)-.5)<1e-7
        stress.append({'roughness':rough,'half_peak_deg':width,'relative_peak':[ggx(deg,rough) for deg in [.1,.25,.5,1,2]],
                       'offset_80pct_deg':math.degrees(math.asin(math.sqrt((1/math.sqrt(.8)-1)*rough**4/(1-rough**4))))})
    return {'frame':at(d,1),'sun_elevation':math.degrees(math.asin(sun[2])),'sun_azimuth':math.degrees(math.atan2(sun[1],sun[0]))%360,
      'diameter_deg':diameter_deg,'grid_n':len(rows),'first_kind_counts':sorted(kinds.values()),'behind_kind_counts':sorted(nextstate.values()),
      'opaque':metrics(valid),'glass_proxy':metrics(glass),'rear':metrics(rear),'fresnel':sensitivity,'ggx':stress,'rays':surface,
      'interpretation':['分位为最小、十分位、中位、九十分位、最大。每点等权，不推为逐像素覆盖率。','背面与未决材质保持不确定。下一层只检查几何共线，不穿透代替实际着色。','只分析几何反射方向与遮挡。入射方向、表面偏向和天空朝向都不能替代实际出射亮度。','折射率为假设扫描，平行板忽略吸收。粗糙度响应只取各向同性微表面分布项，偏转上界以峰值保留八成为敏感度参考，不作为项目准入。','未更改太阳、天空、法线、灯或场景。']}
def main():
    source=H/'第十任分层受光报告.json';verify=H/'第十任分层定量.json';out=H/'第十一任座舱反射与法线隔离.json'
    assert read(H/'第十任分层受光退出.json').__class__ is dict and at(read(H/'第十任分层受光退出.json'),0)==0
    q=read(verify);d=read(source);assert sha(source)==at(q,0)
    assert at(d,1)==474 and len(at(d,8))==45 and len(at(d,9))==187
    assert abs(fresnel(1,1.5)-.04)<1e-9 and fresnel(0,1.5)==1 and abs(ggx(0,.1)-1)<1e-9
    result=analyze(d,q)
    assert result['rear']['n']==39 and result['opaque']['n']==3
    result.update(source=sha(source),verification=sha(verify))
    if out.exists():assert read(out)==result
    else:
        with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    return result
if __name__=='__main__':main()
