"""Independent control checks. No job, scene or image interfaces."""
import inputs,json
from storm import *
from gauges import *
from water import slip,make_drops
from flight import mag,unit
def run(shot,key):
    g=Storm(shot).glass
    phases=range(241 if shot=='03' else 1633,601 if shot=='03' else 2083,5)
    areas=np.zeros((3,4))
    tri=g.vertices[g.faces]
    sample=np.concatenate([g.centers]+[(v+g.centers)*.5 for v in tri.transpose(1,0,2)])
    s=Storm(shot)
    for f in phases:
        areas+=countzone(zone(sample,*s.flight.camera(f)),np.tile(g.area/4,4))
    values={}
    for bias in (0.,.20,.25,.30):
        hits=np.zeros_like(areas)
        s=Storm(shot,Settings(left_extra=bias))
        for f in phases:
            e=s.events(f)
            hits+=countzone(zone(e.p,*s.flight.camera(f)))
        values[str(bias)]=lr(rates(hits,areas))
    diffs=np.diff([x[2] for x in values.values()])
    assert (diffs>0).all()
    art=Storm(shot);off=Storm(shot,Settings(oblique=0))
    a=art.events(key);b=off.events(key)
    assert np.array_equal(a.id,b.id) and np.array_equal(a.wind,b.wind) and np.array_equal(a.st,b.st)
    assert np.array_equal(art.flight.R,off.flight.R) and np.array_equal(art.flight.pos,off.flight.pos)
    def fixed_motion():
        fl=art.flight
        d=make_drops(a,fl,1.)
        v,w,G=fl.air(a.time)
        u=v-np.cross(w,a.p)
        return slip(u,G,a.n,d.radius,d.pin,d.count,np.full(len(d),.16))[0]
    original=fixed_motion()
    # Perturb a private in-memory copy only. Fixed origins and identical wind.
    art.flight.eye=art.flight.eye+np.sin(np.arange(len(art.flight.eye))[:,None])*5
    art.flight.view=np.roll(art.flight.view,15,axis=0)
    after=fixed_motion()
    assert np.array_equal(original,after)
    return dict(bias_sweep=values,frames=len(phases),raw_wind_and_trajectory_preserved=True,
                max_fixed_slip_change_mps=float(mag(original-after).max()),
                near_direction_median_angle_deg=float(np.degrees(np.median(np.arccos(np.clip(dot(a.near,b.near),-1,1))))))
r={shot:run(shot,k) for shot,k in [('03',474),('13',1868)]}
with open('controls.json','x',encoding='utf8') as fp:json.dump(r,fp,indent=2)
print(r)
