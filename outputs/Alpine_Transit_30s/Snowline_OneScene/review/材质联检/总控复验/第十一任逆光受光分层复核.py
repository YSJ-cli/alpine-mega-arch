"""分层诊断的可复算统计。双面朝向仅为几何假设，不替代着色法线、折射或曝光验收。"""
import os
for env in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[env]='1'
from pathlib import Path
import hashlib,json,math,numpy as np
from collections import Counter,defaultdict
H=Path(__file__).resolve().parent
source=H/"第十一任逆光分层受光报告.json"
exitfile=H/"第十一任逆光分层受光退出.json"
def read(path):return json.loads(path.read_text('utf-8-sig'))
def verified():
    assert source.is_file() and exitfile.is_file()
    e=read(exitfile)
    assert list(e.values())==[0,True]
    r=read(source)
    assert len(r['samples'])==45 and len(r['lights'])==187
    assert r['projection']=='PERSP' and abs(r['diameter']-.81)<.0001
    assert len(set((s['i'],s['j']) for s in r['samples']))==45
    xyz=np.asarray(r['sun'])
    assert abs(np.linalg.norm(xyz)-1)<1e-6
    return r
def unit(v):
    v=np.array(v,dtype=float)
    assert np.isfinite(v).all() and np.linalg.norm(v)>1.e-9
    return v/np.linalg.norm(v)
def summary(v):
    if not len(v):return None
    return [float(x) for x in np.quantile(v,[0,.25,.5,.75,1])]
def test_lobes(halfangle):
    # 测得的太阳视直径。仅比较正视理想介质在有限日盘内的镜面反射敏感性。
    # 以同一积分辐照的点方向作极限比，用单次散射各向同性遮蔽模型。
    def calc(num,rough,tilt):
        alpha=rough*rough
        u,w=np.polynomial.legendre.leggauss(num)
        z=1-(u+1)*.5*(1-math.cos(halfangle))
        phase=2*np.pi*(np.arange(96)+.5)/96
        x=np.sqrt(1-z*z)[:,None]*np.cos(phase)
        nl=np.maximum(0.,z[:,None]*math.cos(tilt)+x*math.sin(tilt))
        nv=math.cos(tilt)
        nh=(nv+nl)/np.sqrt(2*(1+z[:,None]))
        vh=np.sqrt((1+z[:,None])*.5)
        # 用一减余弦平方的形式提高小角度稳定性。
        d=alpha**2/(np.pi*((1-nh*nh)+nh*nh*alpha**2)**2)
        def g(c):return (2*c)/(c+np.sqrt(alpha**2+(1-alpha**2)*c*c))
        f=.04+.96*(1-vh)**5
        dl=d*f*g(nv)*g(nl)/(4*nv)
        return float(.5*np.dot(w,np.mean(dl,axis=1)))
    out=[]
    for rough in [.035,.07,.13,.25,.45,.7]:
        a=calc(48,rough,0);b=calc(96,rough,0)
        assert abs(a/b-1)<.00001
        response=[calc(48,rough,math.radians(v))/b for v in (0,.1,.25,.5,1.,2.)]
        assert max(response)<=1.00001 and min(response)>=0
        out.append(dict(roughness=rough,tilt_degrees=[0,.1,.25,.5,1.,2.],ratio=response,finite_over_point=b/(.04/(4*math.pi*rough**4))))
    return out
def sample_summary(r):
    samples=r['samples'];sun=unit(r['sun']);eye=np.array(r['eye'])
    result=Counter();reasons=Counter();types=Counter();hits=Counter();materials=Counter()
    distances=[];normal_diff=[];separation=[];disk=[];sky=[];valid=[]
    for s in samples:
        trail=s['layers'];front=trail[0] if trail else {}
        result['near_hit']+=int(bool(s['near_layers']))
        result['initial_back']+=int(front.get('back',False))
        result['initial_hidden']+=int(front.get('enabled') is False)
        result['bypassed']+=int(len(trail)>1)
        result['clear']+=int(s['status']=='clear')
        result['first_material_missing']+=int(bool(front) and not front.get('material'))
        result['next_opaque']+=int(s.get('behind')=='opaque')
        result['ambiguous_then_opaque']+=int(s.get('behind')=='opaque' and s['status']!='opaque')
        types[s['status']]+=1
        if front:
            hits[front['object']]+=1
            distances.append(front['depth'])
        if s['status']!='opaque':continue
        m=s['surface'];v=unit(-np.array(s['view']));n=unit(m['normal'])
        if m['back']:n=-n
        materials[m['material']]+=1
        assert np.dot(n,v)>-1e-6
        assert abs(np.dot(n,sun)-s['facing_sun'])<2e-6
        assert sum(s['disk'].values())==37 and sum(s['sky'].values())==32
        pos=np.array(m['point']);origin=np.array(s['origin'])
        result['view_origin_match']+=int(abs(np.linalg.norm(pos-origin)-m['depth'])<max(.001,m['depth']*1e-5))
        result['oriented_sun']+=int(np.dot(n,sun)>0)
        result['raw_sun']+=int(s['sided_sun']>0)
        result['epsilon_sensitive']+=int(len(set(s['center']))>1)
        result['disk_all_clear']+=int(s['disk'].get('clear',0)==37)
        result['disk_all_opaque']+=int(s['disk'].get('opaque',0)==37)
        result['disk_all_below']+=int(s['disk'].get('below',0)==37)
        result['sky_reachable']+=int(s['sky'].get('clear',0)>0)
        result['geometric_disk_reflection']+=int(s['spec_sep']<=r['diameter']*.5)
        result['glossy_escapes']+=int(s['reflection']=='clear')
        for k,c in s['disk'].items():
            if k not in ('below','clear','opaque'):reasons[k]+=c
        def bounds(o,n):
            return [o.get('clear',0)/n,1-(o.get('below',0)+o.get('opaque',0)+o.get('ground',0))/n]
        bd=bounds(s['disk'],37);bs=bounds(s['sky'],32)
        disk.append(bd);sky.append(bs)
        # 对从表面指向相机的向量和向日向量构造半角向量，仅与命中处实测几何面比较。
        if np.linalg.norm(v+sun)>1.e-6:
            h=unit(v+sun)
            angle=float(np.degrees(np.arccos(np.clip(n@h,-1,1))))
            normal_diff.append(angle)
            separation.append(s['spec_sep'])
            valid.append(dict(grid=[s['i'],s['j']],back=m['back'],face_sun=s['facing_sun'],half_angle=angle,
                center=s['center'][1],disk_bounds=bd,sky_bounds=bs,refl=s['reflection'],refl_angle=s['spec_sep']))
    return dict(counts=dict(result),status=dict(types),unique_first_objects=len(hits),dominant_first_object=max(hits.values(),default=0),depth=summary(distances),
      opaque_materials=len(materials),half_separation=summary(normal_diff),reflection_separation=summary(separation),
      sun_visibility_mean_bounds=np.mean(disk,axis=0).tolist() if disk else None,sky_visibility_mean_bounds=np.mean(sky,axis=0).tolist() if sky else None,
      shadow_uncertain=dict(reasons),grid=valid)
def lamps(r):
    groups=defaultdict(list);hints=Counter();totals=Counter()
    for item in r['lights']:
        kind=item['type'];groups[kind].append(item)
        for key in ('shadow','linked','node_tree','diffuse','glossy','group','through'):totals[key]+=int(item[key])
        totals['active_emission']+=int(item['nodes'].get('EMISSION',0)>0)
        totals['connected_energy_unknown']+=int(any(x is None for x in item['strength']))
        totals['near_geometry']+=int(any(x[0]=='opaque' for x in item['nearby']))
        totals['no_near_hit']+=int(all(x[0]=='clear' for x in item['nearby']))
        totals['no_shadow']+=int(not item['shadow'])
        totals['no_shadow_and_diffuse']+=int(not item['shadow'] and item['diffuse'])
        totals['no_shadow_and_glossy']+=int(not item['shadow'] and item['glossy'])
        for kind in item['hint'] or [-1]:hints[kind]+=1
    return dict(total=len(r['lights']),flags=dict(totals),labels_only=dict(hints),groups={k:dict(n=len(v),shadow=sum(t['shadow'] for t in v),energy=summary([x['power'] for x in v]),
       emission=sum(x['nodes'].get('EMISSION',0)>0 for x in v),shared=len(set(x['data'] for x in v))) for k,v in groups.items()})
def profiles(r):
    p=r['profiles'];flags=Counter()
    for m in p:
        for a in m.get('maps',[]):flags['tangent']+=int(a['space']=='TANGENT')
        for v in m.get('data_inputs',[]):flags['noncolor' if v else 'color_risk' if v is False else 'unconfirmed']+=1
        flags['maps']+=len(m.get('maps',[]));flags['bump_nodes']+=len(m.get('bump',[]))
        flags['shader_normals']+=m.get('linked_normal',0)
    return dict(flags=dict(flags),kind=dict(Counter(x['kind'] for x in p)),normal=dict(Counter(x['normal'] for x in p)),basis='includes auxiliary hits')
def main():
    r=verified()
    out=dict(source_digest=hashlib.sha256(source.read_bytes()).hexdigest(),frame=r['frame'],sun=r['sun'],unit=r['unit'],camera_near=r['near'],camera_far=r['far'],
        evidence=sample_summary(r),lamps=lamps(r),profiles=profiles(r),brdf=test_lobes(math.radians(.5*r['diameter'])),
        guard=dict(no_scene_changes=True,no_render=True,no_photometric_acceptance=True,no_source_assignment=True))
    return out
if __name__=='__main__':
    result=main()
    with (H/'第十一任逆光分层定量.json').open('x',encoding='utf-8') as w:json.dump(result,w,ensure_ascii=False,allow_nan=False,indent=2)
