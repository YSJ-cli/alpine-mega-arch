"""Sparse ray/triangle checks. No image or screen grid, one numeric mesh at a time."""
import inputs
from flight import *
import json,os
def segment_hits(p,tri,a,b):
    direction=b-a
    hits=0
    for ids in np.array_split(tri,1+len(tri)//45000):
        q=p[ids].astype(float)
        intersects=(np.max(q,axis=1)>=np.minimum(a,b)).all(1)&(np.min(q,axis=1)<=np.maximum(a,b)).all(1)
        if not intersects.any():continue
        v,x,y=q[intersects].transpose(1,0,2)
        u=x-v;w=y-v
        h=np.cross(direction,w);d=dot(u,h)
        inv=1./np.where(abs(d)>1.e-13,d,1.)
        t=a-v;r=np.cross(t,u)
        alpha=dot(t,h)*inv;beta=dot(direction,r)*inv;depth=dot(w,r)*inv
        ok=(abs(d)>1.e-13)&(alpha>=0)&(beta>=0)&(alpha+beta<=1.)&(depth>1.e-6)&(depth<.99999)
        hits+=int(ok.sum())
    return hits
out={}
for name in ('hud','body'):
    with np.load(Path(os.environ['OLD'])/(name+'.npz'),allow_pickle=False) as d:
        v=d['v'][:,:3];t=d['t']
    for shot in ('03','13'):
        item=json.load(open('exposure_'+shot+'.json'))['example']
        fl=Flight(shot)
        f=item['hit_frame']
        eye,Q=fl.camera(f)
        root=np.array(item['root'])
        count=segment_hits(v,t,eye,root)
        out.setdefault(shot,{})[name]=dict(triangles=len(t),intersections=count,frame=f)
        print(shot,name,count)
    del v,t
with open('sightlines.json','x',encoding='utf8') as fp:json.dump(out,fp,indent=2)
