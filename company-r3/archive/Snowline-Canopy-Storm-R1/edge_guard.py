"""Refine only facets whose chords approach a curved part of the canopy."""
import numpy as np
from functools import lru_cache
if __package__:
    from .surface import Glass
else:
    from surface import Glass
@lru_cache(maxsize=1)
def shell():return Glass()

def clearance(tri,g):
    # Test centroid, midpoints and the two quarter points of each edge.
    low=g.signed_xy(tri.mean(1))
    for k in range(3):
        u=tri[:,k];v=tri[:,(k+1)%3]
        for f in (.25,.5,.75):
            low=np.fmin(low,g.signed_xy(u*(1-f)+v*f))
    return np.nan_to_num(low,nan=1.)

def refine(v,t,opacity,uid):
    """Subdivide at-risk edges, keeping event roots, opacity and existing corners.
    The new vertices are lifted along the true facet normal. No global shell expansion."""
    g=shell()
    # Faces fully within one original heightfield triangle are already planar.
    tri=v[t]
    lo=tri.min(1);hi=tri.max(1)
    # A conservative broad phase: compare (x,y) against the piecewise-linear cell
    # edges via exact triangle lookup for each corner. Same cell -> convex in XY.
    tags=g.xy_face(v)
    ids=tags[t]
    examine=np.flatnonzero((ids[:,0]!=ids[:,1])|(ids[:,0]!=ids[:,2])|(ids[:,0]<0))
    if not len(examine):return v,t,opacity,uid
    risk=examine[clearance(tri[examine],g)<.00012]
    if not len(risk):return v,t,opacity,uid
    keep=np.ones(len(t),bool);keep[risk]=False
    faces=t[risk]
    # Three deterministic refinement levels, with shared edge vertices inside the patch.
    for level in range(3):
        edges=np.stack([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]],1)
        pairs,index=np.unique(np.sort(edges.reshape(-1,2),axis=1),axis=0,return_inverse=True)
        mids=v[pairs].mean(1)
        gap,n=g.signed_xy(mids,True)
        mids+=np.maximum(0.,.00036-np.nan_to_num(gap,nan=1.))[:,None]*n
        i,j,k=faces.T
        a,b,c=(len(v)+index.reshape(-1,3)).T
        faces=np.vstack([np.stack(q,1) for q in ((i,a,c),(a,j,b),(c,b,k),(a,b,c))])
        v=np.vstack((v,mids))
        opacity=np.r_[opacity,opacity[pairs].mean(1)]
        uid=np.r_[uid,uid[pairs[:,0]]]
    # A sliver spanning a silhouette can lie outside the chart at both ends.
    # Retire just that microfacet if still unsafe, not its parent impact.
    safe=clearance(v[faces],g)>.000015
    return v,np.vstack((t[keep],faces[safe])),opacity,uid
