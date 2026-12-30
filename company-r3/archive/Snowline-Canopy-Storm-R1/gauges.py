"""Non-raster area tests. No pixels, masks, images, camera rasters or scene access."""
import numpy as np
from scipy.spatial import cKDTree
from flight import mag,dot,project,in_view,FPS

def area_points(g,count=135000,seed=7654):
    rng=np.random.default_rng(seed)
    a,b,c=rng.random((3,count))
    return g.eval(g.sample((np.arange(count)+a)/count,b,c))[0]
def zone(p,eye,Q):
    uv,z=project(p,eye,Q)
    ok=in_view(uv,z)
    cols=np.clip((uv[:,0]*4).astype(int),0,3)
    rows=np.clip((uv[:,1]*3).astype(int),0,2)
    return np.where(ok,4*rows+cols,12)
def countzone(z,weight=None):return np.bincount(z,weights=weight,minlength=13)[:12].reshape(3,4)
def halves(a):
    v=np.asarray(a).reshape(-1,2,2).sum((0,2))
    return v
def rates(x,y):
    return halves(x)/np.maximum(halves(y),1.e-12)
def lr(v):return [float(v[0]),float(v[1]),float(v[0]/max(v[1],1e-12))]
def wet_points(w,probe,tree):
    """Union of round-ended strips and bead footprint discs on the sampled shell.
    Segments are at 1/120 s spacing. This measures geometry, not optical transmission."""
    g=w.glass
    d=w.drops;t=w.traces()
    a=g.eval(t.a)[0];b=g.eval(t.b)[0]
    mid=(a+b)*.5;vec=b-a
    seen=np.zeros(len(probe),bool)
    def candidates(centers,radius):
        lists=tree.query_ball_point(centers,radius,workers=1)
        sizes=np.fromiter(map(len,lists),int,len(lists))
        if not sizes.any():return np.empty(0,int),np.empty(0,int)
        return np.repeat(np.arange(len(centers)),sizes),np.concatenate(lists[sizes>0]).astype(int)
    i,j=candidates(mid,mag(vec)*.5+t.width)
    c=vec[i]
    u=np.clip(dot(probe[j]-a[i],c)/np.maximum(dot(c,c),1e-16),0,1)
    valid=mag(probe[j]-a[i]-u[:,None]*c)<=t.width[i]
    seen[j[valid]]=True
    trails=seen.copy()
    _,j=candidates(g.eval(d.st)[0],d.radius)
    seen[j]=True
    return trails,seen
