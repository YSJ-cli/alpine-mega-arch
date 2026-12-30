"""Final numeric interface, geometry and transient-area checks. Writes one JSON only."""
import inputs
import json,importlib.util,sys
from pathlib import Path
from flight import *
from gauges import area_points
from scipy.spatial import cKDTree
root=Path(__file__).parent.resolve()
spec=importlib.util.spec_from_file_location('canopy_r1',root/'__init__.py',submodule_search_locations=[str(root)])
pkg=importlib.util.module_from_spec(spec);sys.modules[spec.name]=pkg;spec.loader.exec_module(pkg)
from canopy_r1.shapes import transients

def footprints(pk,p,tree):
    # Project each probe onto the local plane of each of the seven actual fan facets.
    # A footprint is counted once even where two splats overlap. This is not optical alpha.
    center=pk.vertices[:,0]
    rim=pk.vertices[:,1:]-center[:,None]
    lists=tree.query_ball_point(center,mag(rim).max(1)+.003,workers=1)
    sizes=np.fromiter(map(len,lists),int,len(lists))
    ids=np.repeat(np.arange(len(center)),sizes)
    j=np.concatenate(lists[sizes>0]).astype(int)
    delta=p[j]-center[ids]
    a=rim[ids];b=np.roll(a,-1,axis=1)
    aa=dot(a,a);ab=dot(a,b);bb=dot(b,b)
    q=dot(delta[:,None],a);r=dot(delta[:,None],b)
    det=aa*bb-ab**2
    u=(q*bb-r*ab)/np.maximum(det,1e-19)
    v=(r*aa-q*ab)/np.maximum(det,1e-19)
    ok=(u>=0)&(v>=0)&(u+v<=1)&(det>1.e-19)
    covered=np.zeros(len(p),bool)
    covered[j[ok.any(1)]]=True
    return covered

def inspect(binder,f):
    component=binder.component
    s=component.storm;fl=s.flight;g=s.glass
    i=f-s.first
    rig=np.eye(4);cam=np.eye(4)
    rig[:3,:3]=fl.R[i];rig[:3,3]=fl.pos[i]
    cam[:3,:3]=fl.Q[i];cam[:3,3]=fl.eye[i]
    args=dict(fps=30,lens_mm=17.8,sensor_mm=36.,aspect=16/9)
    packets=binder.evaluate(f,rig,rig@cam,**args)
    stats={};buf=0
    for d in pkg.packed(packets):
        p=d['vertices'].astype(float);t=d['triangles'];a=d['opacity'];ids=d['event_id']
        buf+=sum(v.nbytes for v in d.values() if isinstance(v,np.ndarray))
        assert np.isfinite(p).all() and np.isfinite(a).all() and a.min()>=0 and a.max()<=1 and len(p)==len(a)==len(ids)
        assert len(np.unique(t))==len(p) and t.min()>=0 and t.max()<len(p)
        assert np.all(ids[t]==ids[t[:,:1]])
        tri=p[t]
        zero=int((mag(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]))<=1e-14).sum())
        # Mesh vertices, face centroids and all edge midpoints, including across diagonals.
        test=np.vstack((p,tri.mean(1),.5*(tri[:,0]+tri[:,1]),.5*(tri[:,1]+tri[:,2]),.5*(tri[:,2]+tri[:,0])))
        gap=np.concatenate([g.signed_xy(q) for q in np.array_split(test,len(test)//12000+1)])
        stats[d['kind']]=dict(vertices=len(p),triangles=len(t),zero_area=zero,
            tested=len(test),outside_xy=int(np.isnan(gap).sum()),below_1um=int((gap<-.000001).sum()),
            min_normal_gap_mm=float(np.nanmin(gap)*1000),range_m=float(mag(p-fl.eye[i]).max()))
    return dict(groups=stats,array_bytes=buf)
def run(shot,key):
    b=pkg.Cockpit(shot)
    s=b.component.storm;fl=s.flight;g=s.glass
    b.check_surface(g.vertices,g.faces)
    report={}
    p=area_points(g,225000);tree=cKDTree(p)
    # Body-local 16 cm cells. Only cells with at least 0.01 m² inside the frustum.
    cell=np.floor((p-[2.,-1.,.5])/.16).astype(int)
    index=np.unique(cell,axis=0,return_inverse=True)[1].ravel()
    covered=None;series=[]
    for f in (s.first,key-6,key-5,key-4,key-3,key-2,key-1,key,key+1,key+2,key+3,key+4,s.last):
        pk=transients(s,f)[0]
        next_cover=footprints(pk,p,tree)
        ok=in_view(*project(p,*fl.camera(f)))
        total=np.bincount(index[ok],minlength=int(index.max())+1)
        active=np.bincount(index[ok&next_cover],minlength=len(total))
        allow=total*g.total/len(p)>.01
        local=active[allow]/total[allow]
        record=dict(frame=f,area=float(next_cover[ok].mean()),peak=float(local.max()),p90=float(np.percentile(local,90)))
        if covered is not None and f==series[-1]['frame']+1:
            record['changed_share']=float(np.mean((next_cover^covered)[ok]))
        series.append(record);covered=next_cover
    report['snow_footprint']=series
    report['mesh']={str(f):inspect(b,f) for f in (key-3,key,key+1)}
    assert b.evaluate(78,None,None,fps=30,lens_mm=17.8,sensor_mm=36.,aspect=16/9)==()
    fl=s.flight
    speeds=np.arange(24,40,2)
    point=np.array([5.35,0.,1.48]);raw=fl.at(key,point,speeds)
    report['right_by_band']={'body':(-raw[:,1]).tolist(),'camera':(raw@fl.Q[key-fl.first,:,0]).tolist()}
    report['ok']=all(t['zero_area']==t['below_1um']==0 and t['range_m']<13 for m in report['mesh'].values() for t in m['groups'].values())
    return report
out={}
for shot,key in [('03',474),('13',1868)]:
    r=run(shot,key)
    out[shot]=r
    print(shot,r['ok'],'peak',max(t['peak'] for t in r['snow_footprint']),
      'min gap',min(t['min_normal_gap_mm'] for m in r['mesh'].values() for t in m['groups'].values()),
      'issues',[(k,n,t['zero_area'],t['below_1um']) for k,m in r['mesh'].items() for n,t in m['groups'].items() if t['zero_area'] or t['below_1um']],flush=True)
serialized=json.dumps(out,indent=2,allow_nan=False)
with open('final_geometry.json','x',encoding='utf8') as fp:fp.write(serialized)
