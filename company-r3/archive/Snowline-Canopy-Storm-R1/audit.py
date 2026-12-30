"""Run once per named output. No Blender or previous job entrypoints."""
import inputs
from shapes import *
from gauges import *
import time,json,sys
from pathlib import Path
from storm import Events
from water import make_drops,slip

def summary(v):
    return np.percentile(v,[0,10,50,90,100]).round(6).tolist()
def bins(p):
    body=np.clip(((p[:,0]-2.08)/5.021*6).astype(int),0,5)
    return body*2+(p[:,1]<0)
def lr_zone(a,b):return lr(rates(a,b))
def direction(s,e,dist):
    sec=dist/mag(e.wind)
    p=s.approach(e,sec)
    before,z=project(p,*s.flight.camera(e.time-sec*FPS))
    after,j=project(e.p,*s.flight.camera(e.time))
    ok=in_view(before,z)&in_view(after,j)&(s.extent(e)>dist)&(e.time-sec*FPS>=s.first)
    delta=after-before
    return np.array([ok.sum(),np.sum(ok&(delta[:,0]>0)),np.sum(ok&(delta[:,0]>0)&(delta[:,1]<0))])
def verify_surface(g,st):
    p,n,k=g.eval(st)
    # Independent triangle lookup and barycentric containment.
    tri=g.vertices[g.faces[k]]
    a,b,c=tri.transpose(1,0,2)
    e1=b-a;e2=c-a;d=p-a
    det=dot(e1,e1)*dot(e2,e2)-dot(e1,e2)**2
    u=(dot(e2,e2)*dot(d,e1)-dot(e1,e2)*dot(d,e2))/det
    v=(dot(e1,e1)*dot(d,e2)-dot(e1,e2)*dot(d,e1))/det
    assert min(u.min(),v.min(),(1-u-v).min())>-1e-8
    return max(float(np.max(mag(d-e1*u[:,None]-e2*v[:,None]))),float(np.max(abs(g.signed_xy(p)))))
def flight_controls(s,key):
    # Keep the same impacts, same normals and same absolute world wind. Change translation only.
    e=Events.join([s.events(i) for i in range(key-12,key+12)])
    e=e.select(e.wet)
    fl=s.flight
    rows=[]
    for scale in (.65,1.,1.35):
        d=make_drops(e,fl,scale)
        U,omega,G=fl.air(e.time,scale=scale)
        wind=U-np.cross(omega,e.p)
        v,shear=slip(wind,G,e.n,d.radius,d.pin,d.count,np.full(len(e),.16))
        dry=np.clip((.146+.050*d.pin+.019*np.log(d.count))/(.62+.37*shear+.22*mag(v)),.055,.38)
        rows.append(dict(flight_scale=scale,origins=len(e),speed_mps=float(scale*mag(fl.velocity[key-s.first])),relative_mps=np.median(mag(wind)),slip_mps=np.median(mag(v)),lifetime_s=np.median((d.end-e.time)/FPS),trail_s=np.median(dry)))
    assert all(rows[i]['slip_mps']<rows[i+1]['slip_mps'] and rows[i]['trail_s']>rows[i+1]['trail_s'] and rows[i]['lifetime_s']>rows[i+1]['lifetime_s'] for i in (0,1))
    return rows
def finish(s,key):
    g=s.glass;w=Water(s)
    probe=area_points(g,175000)
    tree=cKDTree(probe)
    tri=g.vertices[g.faces]
    # 4 equal-area subtriangle centroids. A count per m² per absolute frame.
    quadrature=np.concatenate([g.centers]+[(v+g.centers)*.5 for v in tri.transpose(1,0,2)])
    weights=np.tile(g.area*.25,4)
    count,area,total,wet,trail=np.zeros((5,3,4))
    body=np.zeros(12)
    faces=np.zeros(len(g.area),int)
    frames=0;errors=[];events=0;pairs=0;visits=0;merges=0;deposited=0;spread=0
    checks={};snapshots={};skin=0;worst=0.;wet_times=[]
    raw=0;impact_fractions=[];wet_body=np.zeros(2);wet_body_total=np.zeros(2)
    dir_total=np.zeros((3,3),int)
    zmeasure=0
    for f in range(s.first,s.last+1):
        frames+=1
        cam=s.flight.camera(f)
        e=s.events(f)
        events+=len(e)
        raw+=int((dot(e.n,e.wind)>=0).sum())
        local=countzone(zone(e.p,*cam))
        count+=local
        body+=np.bincount(bins(e.p),minlength=12)
        faces+=np.bincount(g.index(e.st)[0],minlength=len(faces))
        ar=countzone(zone(quadrature,*cam),weights)
        area+=ar
        impact_fractions.append((halves(local)/halves(ar)).tolist())
        if f in (s.first,key-4,key,s.last):checks[str(f)]={'hits':local.tolist(),'area':ar.tolist(),'rates':lr_zone(local,ar)}
        d=w.advance(f)
        assert len(np.unique(d.id))==len(d)
        deposited+=int(e.wet.sum())
        errors.extend([verify_surface(g,e.st),verify_surface(g,d.st)])
        skin+=len(e)+len(d)
        if f>s.first:
            mask=s.extent(e)>((e.time-f+1)/FPS*mag(e.wind))
            pairs+=int(mask.sum())
            a=e.select(mask)
            prev=s.approach(a,(a.time-f+1)/FPS)
            uv,z=project(prev,*s.flight.camera(f-1))
            u,j=project(a.p,*cam)
            visits+=int((in_view(uv,z)&in_view(u,j)).sum())
        if (f-s.first)%6==0 or f in (key,key-4,s.last):
            dirs=np.stack([direction(s,e,x) for x in (.1,.23,1.5)])
            dir_total+=dirs
            if str(f) in checks:checks[str(f)]['directions']=dirs.tolist()
        if (f-s.first)%12==0 or f in (key-4,key,s.last):
            z=zone(probe,*cam)
            zmeasure+=1
            t,all_wet=wet_points(w,probe,tree)
            a=countzone(z)
            b=countzone(z,t)
            c=countzone(z,all_wet)
            total+=a;trail+=b;wet+=c
            wet_times.append((f,*lr_zone(b,a)))
            wet_body+=np.bincount((probe[all_wet,1]<0).astype(int),minlength=2)
            wet_body_total+=np.bincount((probe[:,1]<0).astype(int),minlength=2)
            tr=w.traces()
            errors.extend([verify_surface(g,tr.a),verify_surface(g,tr.b)])
            skin+=len(tr.id)*2
            if str(f) in checks:
                checks[str(f)].update(trail=lr_zone(b,a),wet=lr_zone(c,a),water_speed_mps=summary(mag(d.v)),duration_s=summary((tr.end-tr.start)/FPS))
            if f in (key-4,key,s.first,s.last):
                tracks=mag(g.eval(tr.a)[0]-g.eval(tr.b)[0])
                snapshots[str(f)]={'moving_beads':len(d),'segments':len(tr.id),'largest_step_mm':float(1000*tracks.max()),'max_merge_count':int(d.count.max())}
            if f==key:
                # Independently test immobility of deposited coordinates through motion.
                prior=tr.take(tr.end>f+1)
                anchor=prior.a.copy()
                world=s.flight.pos[f-s.first]+g.eval(anchor)[0]@s.flight.R[f-s.first].T
        if f==key+1:
            tr=w.traces()
            m=tr.start<=key
            assert np.array_equal(tr.id[m],prior.id) and np.array_equal(tr.a[m],anchor)
            new_world=s.flight.pos[f-s.first]+g.eval(tr.a[m])[0]@s.flight.R[f-s.first].T
            drift=dict(retained=int(m.sum()),rig_drift_m=float(np.max(mag(g.eval(tr.a[m])[0]-g.eval(anchor)[0]))),world_motion_m=summary(mag(new_world-world)))
    arbody=np.bincount(bins(quadrature),weights=weights,minlength=12)
    summary_body=lr(body.reshape(6,2).sum(0)/arbody.reshape(6,2).sum(0)/frames)
    report=dict(shot=s.flight.shot,frames=frames,events=events,art_leeward_events=raw,triangles_covered=int((faces>0).sum()),area_m2=g.total,
        body_rates=summary_body,body_zones=(body/arbody/frames).reshape(6,2).tolist(),view_rates=lr_zone(count,area),
        zone_rates=(count/area).tolist(),view_counts=count.tolist(),view_m2_frames=area.tolist(),probe_count=len(probe),wet_frames=zmeasure,
        trail=lr_zone(trail,total),wet=lr_zone(wet,total),wet_body=lr(wet_body/wet_body_total),trail_zones=(trail/total).tolist(),wet_zones=(wet/total).tolist(),
        trail_samples=wet_times,directions=dir_total.tolist(),arrival_previous_frame=pairs,arrival_previous_and_hit_in_view=visits,
        deposits=deposited,merges=w.merges,exit_count=w.exits,volume_relative_error=w.mass_error,surface_positions=skin,surface_error_m=max(errors),
        drift=drift,frame_checks=checks,water_snapshots=snapshots,controls=flight_controls(s,key))
    report['tests']={'all_faces':report['triangles_covered']==6812,'zones':bool(np.min(count/area)>100 and np.min(trail/total)>.025),
        'contact_ratio':1.2<=report['view_rates'][2]<=1.3,'trail_ratio':1.2<=report['trail'][2]<=1.3,'wet_ratio':1.2<=report['wet'][2]<=1.3,
        'anchored':max(errors)<1e-8 and drift['rig_drift_m']==0,'merge':bool(w.merges>0 and w.mass_error<1e-12),
        'near_diagonal':bool(dir_total[0,2]>.9*dir_total[0,0])}
    return report
if __name__=='__main__':
    start=time.monotonic()
    for shot in sys.argv[1:] or ('03','13'):
        key={'03':474,'13':1868}[shot]
        r=finish(Storm(shot),key)
        serialized=json.dumps(r,indent=2,allow_nan=False)
        with Path('results_'+shot+'.json').open('x',encoding='utf8') as fp:fp.write(serialized)
        print(shot,{k:r[k] for k in ('events','view_rates','trail','wet','tests')},round(time.monotonic()-start,1),flush=True)
