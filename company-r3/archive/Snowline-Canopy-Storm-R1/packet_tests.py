"""Numerical checks on emitted rig-space primitives and contact lifecycles."""
import inputs
from interface import Cockpit,packed
from flight import *
from shapes import transients
from gauges import area_points
from scipy.spatial import cKDTree
import json

def run(shot,key):
    binder=Cockpit(shot)
    s=binder.component.storm;g=s.glass;fl=s.flight
    args=dict(fps=30,lens_mm=17.8,sensor_mm=36.,aspect=16/9)
    bad=[]
    def fails(fn):
        try:fn()
        except ValueError:return True
        return False
    assert fails(lambda:binder.check_surface(g.vertices[:443],g.faces))
    binder.check_surface(g.vertices,g.faces)
    for f in [78,210,s.first-1,s.last+1]:
        assert binder.evaluate(f,None,None,**args)==()
    def sample(f):
        i=f-s.first
        rig=np.eye(4);cam=np.eye(4)
        rig[:3,:3]=fl.R[i];rig[:3,3]=fl.pos[i]
        cam[:3,:3]=fl.Q[i];cam[:3,3]=fl.eye[i]
        assert fails(lambda:binder.evaluate(f,rig,cam,**args))
        return binder.evaluate(f,rig,rig@cam,**args)
    def validate(packets,f):
        cam=fl.camera(f)
        stats={}
        for m in packed(packets):
            name=m['kind'];p=m['vertices'].astype(float);faces=m['triangles'];opacity=m['opacity']
            assert np.isfinite(p).all() and np.isfinite(opacity).all() and faces.min()>=0 and faces.max()<len(p)
            assert (opacity>=0).all() and (opacity<=1).all()
            assert len(opacity)==len(p)==len(m['event_id'])
            max_d=float(mag(p-cam[0]).max())
            assert max_d<13.
            centers=p[faces].mean(1)
            checks=np.concatenate((p,centers))
            gap=np.concatenate([g.signed_xy(q) for q in np.array_split(checks,1+len(checks)//10000)])
            degenerate=mag(np.cross(p[faces[:,1]]-p[faces[:,0]],p[faces[:,2]]-p[faces[:,0]]))<1e-14
            stats[name]=dict(vertices=len(p),triangles=len(faces),min_normal_gap_mm=float(1000*np.nanmin(gap)),
                     below_1um=int((gap<-.000001).sum()),outside_xy=int(np.isnan(gap).sum()),max_range_m=max_d,
                     zero_area=int(degenerate.sum()))
        return stats
    def overlap(packets,f):
        arrival=packets[1]
        cam=fl.camera(f)
        u,z=project(arrival.vertices.reshape(len(arrival.ids),-1,2,3).mean(2),*cam)
        shown=in_view(u,z).all(1)&(arrival.alpha.max(1)>.10)
        delta=u[:,-1]-u[:,0]
        diag=(delta[:,0]>0)&(delta[:,1]<0)
        return [int(shown.sum()),int((diag&shown).sum())]
    metrics={};totals=np.zeros(2,int)
    for f in sorted(set(list(range(s.first,s.last+1,18))+[key-1,key,key+1,474 if shot=='03' else 1868,s.last])):
        p=transients(s,f)
        nums=overlap(p,f);totals+=nums
        metrics[str(f)]=nums
    before=sample(key-1)
    current=sample(key)
    e=s.events(key)
    b=before[1];a=current[0]
    uv,z=project(b.vertices,*fl.camera(key-1))
    mask=in_view(uv,z).all(1)&(b.alpha.max(1)>.05)
    u,h=project(e.p,*fl.camera(key))
    active=in_view(u,h)&e.wet&np.isin(e.id,b.ids[mask])&np.isin(e.id,a.ids)&np.isin(e.id,current[2].ids)
    survivors={small:large for large,small in binder.component.water.last_pairs}
    bead_id=np.array([survivors.get(int(uid),uid) for uid in e.id])
    active&=np.isin(e.id,current[-1].ids)&np.isin(bead_id,current[-2].ids)
    assert active.any()
    i=np.flatnonzero(active)[np.argmax(e.left[active])]
    uid=e.id[i]
    j=np.where(b.ids==uid)[0][0]
    k=np.where(a.ids==uid)[0][0]
    root=e.p[i]
    drop=binder.component.water.drops
    survivor=bead_id[i]
    pos=g.eval(drop.st[drop.id==survivor])[0][0]
    flight=s.approach(e,np.zeros(len(e)))
    assert np.allclose(flight[i],root,atol=1e-12)
    assert np.max(abs(s.powder(e,np.zeros(len(e)),0)[i]-root))==0
    br=b.vertices[j].reshape(-1,2,3).mean(1)
    ui,z=project(br,*fl.camera(key-1))
    q,elev=project(root,*fl.camera(key-1))
    sample_id=dict(previous_frame=key-1,hit_frame=key,contact_time=float(e.time[i]),id=int(uid),
        face=int(g.index(e.st)[0][i]),root=root.tolist(),normal=e.n[i].tolist(),raw_rel_body=e.wind[i].tolist(),
        local_approach_body=(-e.near[i]*mag(e.wind[i])).tolist(),arrival_start_uv=ui[0].tolist(),arrival_end_uv=ui[-1].tolist(),
        contact_prev_camera_uv=q.tolist(),contact_uv=u[i].tolist(),arrival_alpha=float(b.alpha[j].max()),hit_alpha=float(a.alpha[k].max()),
        powder_arms=sum(int(uid in pk.ids) for pk in current if pk.kind=='powder'),
        impact_error=float(mag(flight[i]-root)),surviving_bead=int(survivor),merged=bool(survivor!=uid),root_to_bead_mm=float(1000*mag(pos-root)),wet_at_impact=bool(uid in current[-1].ids))
    report={str(key):validate(current,key)}
    for f in range(key+1,key+5):
        packets=sample(f)
        if f==key+1:
            d=binder.component.water.drops
            sample_id.update(next_frame_bead=bool(survivor in d.id),next_frame_trace=bool(uid in packets[-1].ids))
            if survivor in d.id:
                p=g.eval(d.st[d.id==survivor])[0][0]
                sample_id.update(next_root_to_bead_mm=float(1000*mag(p-root)))
        if f==key+3:report[str(f)]=validate(packets,f)
    assert sample_id['next_frame_trace']
    return dict(example=sample_id,packets=report,exposure_samples=metrics,exposure_counts=totals.tolist(),
                diagonal_share=float(totals[1]/totals[0]),guards=True)
if __name__=='__main__':
    for shot,key in [('03',474),('13',1865)]:
        r=run(shot,key)
        out=json.dumps(r,indent=2,allow_nan=False)
        with open('exposure_'+shot+'.json','x',encoding='utf8') as fp:fp.write(out)
        print(shot,'bright',r['exposure_counts'],'same ID',r['example']['next_frame_trace'],'gap minima / penetrations / degenerates',
            [(f,{k:(round(v['min_normal_gap_mm'],4),v['below_1um'],v['zero_area']) for k,v in p.items()}) for f,p in r['packets'].items()],flush=True)
