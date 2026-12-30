"""Independent non-imaging section checks on the mesh that passed the handoff gate.
Triangulation timings, lighting, foreground occlusion and lens distortion are out of scope.
"""
from common import *
import csv
from prepare import flight,segment_distances,stats,slope

RISKS=[(244,348.),(266,1.5),(563,96.),(580,72.5),(581,71.5),(598,241.),
       (2037,64.),(2066,75.5),(2069,98.5),(2082,73.5),(565,198.5),(2043,198.5),
       (558,173.),(2078,174.)]

def profile(g,row,deg):
    """Find breakpoints of the triangulated height graph in a vertical section.
    Compare inner skyline against the last km or beyond the 1 km clip margin.
    Both triangulations provide conservative cellwise lower/upper envelopes.
    """
    x,y=g[0,:,0].astype('d'),g[:,0,1].astype('d')
    z=g[...,2].astype('d')
    eye=np.array([float(row[c]) for c in 'xyz'])
    fwd=np.array([float(row[c]) for c in ['dx','dy','dz']])
    co,si=np.cos(np.deg2rad(deg)),np.sin(np.deg2rad(deg))
    vx=(x-eye[0])/co if abs(co)>1.e-10 else np.array([np.inf])
    vy=(y-eye[1])/si if abs(si)>1.e-10 else np.array([np.inf])
    end=min(vx.max(),vy.max())
    q=np.unique(np.r_[vx,vy,0.,end])
    q=q[(q>=0)&(q<=end)]
    r=(q[:-1]+q[1:])*.5
    ix=np.clip(np.searchsorted(x,eye[0]+co*r)-1,0,len(x)-2)
    iy=np.clip(np.searchsorted(y,eye[1]+si*r)-1,0,len(y)-2)
    def uv(t):
        return ((eye[0]+co*t-x[ix])/(x[ix+1]-x[ix]),
                (eye[1]+si*t-y[iy])/(y[iy+1]-y[iy]))
    u0,v0=uv(q[:-1]);u1,v1=uv(q[1:])
    lower=[];upper=[]
    for flip in [0,1]:
        c0,c1=(u0+v0-1,u1+v1-1) if flip else (u0-v0,u1-v1)
        ratio=np.clip(np.divide(c0,c0-c1,out=np.zeros_like(c0),where=abs(c0-c1)>1.e-12),0,1)
        middle=q[:-1]+ratio*np.diff(q)
        ts=np.stack([q[:-1],middle,q[1:]])
        u,v=uv(ts)
        a,b,c,d=z[iy,ix],z[iy,ix+1],z[iy+1,ix],z[iy+1,ix+1]
        h=a+(b-a)*u+(c-a)*v+(a-b-c+d)*(np.maximum(0,u+v-1) if flip else np.minimum(u,v))
        axis=ts*(co*fwd[0]+si*fwd[1])+(h-eye[2])*fwd[2]
        rim=np.maximum(abs(eye[0]+co*ts),abs(eye[1]+si*ts))
        near=(axis<=float(row['far_bu'])-1000)&(rim<=20000)&(ts>1)
        elev=np.rad2deg(np.arctan2(h-eye[2],ts))
        responsible=np.any((axis>float(row['far_bu'])-1000)|(rim>20000),axis=0)
        # endpoints of every exposed cell bound all intermediate elevation angles
        upper.append(float(elev[:,responsible].max()))
        # fixed shared grid-edge witnesses are independent of triangulation
        lower.append(float(elev[0][near[0]].max()))
    return dict(inner_min_deg=min(lower),outer_max_deg=max(upper),
                margin_deg=min(lower)-max(upper),outer_limit_BU=float(end))

def main():
    rows={int(r['f']):r for r in csv.DictReader(FC.open(encoding='utf-8-sig'))}
    f,sig=horizon()
    base=original('far')[0]
    check(np.array_equal(base,np.load(DATA/'base_far.npy')),'reference')
    check((f[...,0]==f[0:1,:,0]).all() and (f[...,1]==f[:,0:1,1]).all(),'rectilinear grid')
    check((np.diff(f[0,:,0])>0).all() and (np.diff(f[:,0,1])>0).all(),'order')
    result={'far_sha256':sig,'xyz_sha256':arrhash(f),'directions':[]}
    for frame,angle in RISKS:
        before=profile(base,rows[frame],angle)
        after=profile(f,rows[frame],angle)
        result['directions'].append(dict(frame=frame,azimuth=angle,source=before,R3=after))
        print(frame,angle,round(before['margin_deg'],4),round(after['margin_deg'],4))
    tracks=flight()
    terrain=read(DATA/'terrain.json')
    for k in ['near','low']:
        g=np.load(DATA/f'base_{k}.npy')
        data=np.load(DATA/f'{k}_r3.npz')
        depth=data['thickness']
        mask=data['protected']>0
        old=g.copy()
        # Project the independent world-space reference here. The exact
        # local-coordinate addition is checked by the Blender reopen pass.
        g[...,2]+=depth
        hard=np.load(R2/f'{k}_10a.npz')['protected']>0
        d,_=segment_distances(old,tracks)
        d2,_=segment_distances(g,tracks)
        near=(d<=24)|(d2<=24)
        check(np.array_equal(g[near|hard],old[near|hard]),'dynamic near protection')
        check(np.array_equal(data['cover'],np.load(BASE/f'{k}_cover.npy')),'mask')
        check(not data['ice'][np.load(BASE/f'{k}_pack.npz')['ice']==0].any(),'unsupported ice')
        change=depth>0
        n=int(change.sum())
        check(n==terrain[k]['changed'],'change count')
        result[k]=dict(in_capsule=int(near.sum()),hard=int(hard.sum()),new=int((near&~hard).sum()),n=n,
            max_slope_with_scree=float(data['slope'][data['scree']>0].max()),
            groups_after_displacement=stats(old[...,2],slope(g)[0],depth,data['cover'],mask))
    if (DATA/'verify.json').exists():
        verify=read(DATA/'verify.json')
        check(verify['ok'] and verify['far']['xyz_sha256']==arrhash(f),'reopen')
        result['reopened_hash_verified']=True
    dump('sections.json',result)
    from anchors import anchors
    anchors()
if __name__=='__main__':main()
