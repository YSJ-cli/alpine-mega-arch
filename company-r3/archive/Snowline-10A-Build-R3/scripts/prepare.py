"""R2 data path revised for the measured 09B meshes. No Blender imports."""
from common import *
from scipy.spatial import cKDTree
from scipy.ndimage import maximum_filter,minimum_filter,gaussian_filter
import csv

def sm(x,a,b):
    t=np.clip((x-a)/(b-a),0.,1.)
    return t*t*(3-2*t)

def flight():
    rows=list(csv.DictReader(FC.open(encoding='utf-8-sig')))
    tracks=[]
    for shot,lo,hi in [('03',241,600),('13',1633,2082)]:
        sub=[row for row in rows if int(row['shot'])==int(shot)]
        check([int(row['f']) for row in sub]==list(range(lo,hi+1)), 'camera frames')
        for coords in [('x','y','z'),('bx','by','bz')]:
            tracks.append(np.array([[float(row[k]) for k in coords] for row in sub]))
    check(np.max(abs(tracks[0]-np.load(SRC/'山体07/flight.npy')))<.001,'flight')
    return tracks

def segment_distances(g,tracks,cut=64.):
    # Segment midpoint search includes all points at distance <= cut from each chord.
    # Individual shots and body/eye tracks deliberately never joined.
    xyz=g.reshape(-1,3).astype('d')
    bound=np.minimum.reduce([q.min(axis=0) for q in tracks])-cut
    upper=np.maximum.reduce([q.max(axis=0) for q in tracks])+cut
    ids=np.flatnonzero(((xyz>=bound)&(xyz<=upper)).all(axis=1))
    dst=np.full(len(xyz),cut,dtype='d')
    counts=[]
    if ids.size:
        tree=cKDTree(xyz[ids])
        for q in tracks:
            delta=np.full(len(ids),cut*cut)
            for a,b in zip(q[:-1],q[1:]):
                v=b-a
                reach=np.sqrt(cut*cut+.25*(v@v))
                subset=tree.query_ball_point(.5*(a+b),reach,return_sorted=False)
                if not subset: continue
                rel=xyz[ids[subset]]-a
                f=np.clip(rel@v/max(v@v,1.e-20),0.,1.)
                w=rel-f[:,None]*v
                delta[subset]=np.minimum(delta[subset],np.einsum('ij,ij->i',w,w))
            counts.append(int((delta<=576).sum()))
            dst[ids]=np.minimum(dst[ids],np.sqrt(delta))
    return dst.reshape(g.shape[:2]),counts or [0]*4

def protections(g,key,tracks):
    # Original terrain.py thresholds, including the deck and sightline transition.
    x,y,z=g.transpose(2,0,1)
    center=np.array([-1233.16235,-652.89471])
    v=g[0,-1,:2]-g[0,0,:2]
    v/=np.linalg.norm(v)
    n=np.array([-v[1],v[0]])
    u=(g[0,:,:2]-center)@v
    t=(g[:,0,:2]-center)@n
    route=np.load(SRC/'山体07/flight.npy')
    fx=(route[:,:2]-center)@v
    fy=(route[:,:2]-center)@n
    order=np.argsort(fy)
    cx=np.interp(t,fy[order],fx[order])
    cz=np.interp(t,fy[order],route[order,2])
    u,t=u[None,:].astype('f'),t[:,None].astype('f')
    rim=np.minimum(np.minimum(u-u.min(),u.max()-u),np.minimum(t-t.min(),t.max()-t))
    X=x+1235.31372
    Y=y+654.32281
    clear=np.maximum(np.maximum(-18.538-X,X-23.549),np.maximum(-20.248-Y,Y-23.549))
    sep=np.hypot(u-cx[:,None],z-cz[:,None])
    r=np.hypot(x-center[0],y-center[1])
    deck=sm(abs(z-406),.38,4.9)
    deck+= (1-deck)*sm(r,66,92)
    vis=np.minimum(1,sm(abs(u-np.maximum(0,-t)*.105),9,36)+sm(t,0,28))
    band=sm(clear,1.81,16)*sm(r,23.05,56)*sm(sep,23.08,53)*sm(rim,12.03,52)*deck
    band*=1-sm(z,401.,405.7)*(1-vis)
    nearest=cKDTree(route).query(g.reshape(-1,3),workers=1,distance_upper_bound=58)[0].reshape(z.shape)
    band*=sm(nearest,24,57)
    hard=(clear<=1.8)|(r<=23)|(sep<=23)|(rim<=12)|(nearest<=24)
    if key=='low':
        band=sm(rim,12,30)
    dst,counts=segment_distances(g,tracks)
    # Include faces touching the 24 BU capsules. Distance to any point of
    # a quad is bounded above by its local box diagonal plus the point's distance.
    span=np.zeros_like(z)
    for axis in (x,y,z):
        span+=(maximum_filter(axis,3)-minimum_filter(axis,3))**2
    margin=dst-np.sqrt(span)
    guard=hard|(margin<=24)|(band<=0)
    safety=sm(margin,24,43)
    safety[guard]=0
    mask=np.minimum(safety,band)
    return hard,guard,mask.astype('f'),safety.astype('f'),dst,counts

def slope(g):
    y,x=np.gradient(g,axis=(0,1))
    n=np.cross(x,y)
    check((abs(n[...,2])>1e-12).all(),'degenerate XY')
    dx=-n[...,0]/n[...,2]
    dy=-n[...,1]/n[...,2]
    s=np.rad2deg(np.arctan(np.hypot(dx,dy)))
    return s,(.258819*dx-.965926*dy)/np.sqrt(1+dx*dx+dy*dy)

def stats(z,s,depth,cover,guard):
    result=[]
    for p,q in [(20,40),(20,30),(30,40),(40,60),(60,80)]:
        for lo,hi in [(-600,0),(0,40),(40,150),(150,285),(285,470)]:
            sel=(s>=p)&(s<q)&(z>=lo)&(z<hi)
            if not sel.any():continue
            x=sel&~guard
            result.append(dict(slope=[p,q],z=[lo,hi],n=int(sel.sum()),mean_dz=float(depth[sel].mean()),
                mean_unlocked=float(depth[x].mean()) if x.any() else None,
                mean_cover=float(cover[sel].mean()),bare_lt_half=float((cover[sel]<.5).mean())))
    return result

def prepare(key,tracks):
    g=np.load(DATA/f'base_{key}.npy')
    z=g[...,2]
    check(g.shape==SHAPES[key]+(3,) and np.array_equal(g,np.load(R2/f'source_{key}_actual_xyz.npy')),'R2 source')
    check(np.max(np.abs(g-original(key)[0]))<.0002,'09B coordinates')
    with np.load(R2/f'{key}_10a.npz') as d:
        r2={k:d[k] for k in ['cover','depth','ice','scree','protected','anchor','lee','pocket','slope','delta']}
    with np.load(BASE/f'{key}_pack.npz') as src:
        raw={k:src[k] for k in src.files}
    for field in ['depth','ice','scree']:
        check(np.array_equal(raw[field],r2[field]),'cache '+field)
    cover=r2['cover']
    check(np.array_equal(cover,np.load(BASE/f'{key}_cover.npy')) and np.array_equal(raw['delta'],r2['depth']),'distribution')
    check(np.array_equal(r2['delta'],np.where(r2['anchor']|r2['protected'],0,raw['delta'])),'R2 cache')
    with np.load(BASE/f'{key}_diag.npz') as diag:
        for field in ['lee','pocket','slope']: check(np.array_equal(diag[field],r2[field]),'diagnostic')
    hard,guard,mask,safety,dst,counts=protections(g,key,tracks)
    check(np.array_equal(hard,r2['protected']),'legacy protection')
    if key=='near':
        check(hard.sum()==58707 and r2['anchor'].sum()==1875,'old locks')
    pre_slope,_=slope(g)
    check(np.max(np.abs(pre_slope-r2['slope']))<.01,'slope')
    # One vertical addition only. Reduce mid/low uplift, keep shoulder B and
    # the entire upper cap at full cache depth. Bare cores get no snow lift.
    level=.64+.36*sm(z,100,310)
    depth=(raw['delta']*safety*level*sm(cover,0,.20)).astype('f')
    check((depth<=raw['delta']+.000001).all() and not depth[guard].any(),'thickness')
    post=g.copy()
    post[...,2]+=depth
    real_slope,wind=slope(post)
    # Validate segments again after movement. Compact support of a changed
    # vertex is its incident faces; include both pre/post face spans.
    end,_=segment_distances(post,tracks)
    check(not ((depth>0)&(end<=24)).any(),'path after displacement')
    # Compensate for abrupt microfacets by using the steeper of the measured
    # source and revised slope. The shader separately gates the true face normal.
    steep=np.maximum(pre_slope,real_slope)
    pack=raw['pack']*mask*sm(depth,.04,.45)
    scree=r2['scree']*mask*(1-sm(steep,27,36))*sm(r2['pocket'],-.10,.32)
    ice=r2['ice']*mask*sm(wind,0,.20)*(1-sm(depth,.4,1.10))
    fields=dict(cover=cover,transition=mask,thickness=depth,protected=guard.astype('f'),slope=real_slope,
                pack=pack,scree=scree,ice=ice)
    fields={k:v.astype('f') for k,v in fields.items()}
    for name,v in fields.items():
        check(v.shape==z.shape and np.isfinite(v).all() and v.min()>=0,'field '+name)
    for k in ['pack','scree','ice']:
        a=fields[k]
        check(not a[raw[k]==0].any() and not a[guard].any() and a.max()<=1 and a.max()>.01,'invalid '+k)
    check(not scree[steep>=36].any() and not ice[wind<=0].any(),'zoning')
    check(not mask[guard].any(),'protected shader')
    report=dict(hard=int(hard.sum()),protected=int(guard.sum()),path_24_counts=counts,
        path_24_new=int(((dst<=24)&~hard).sum()),changed=int((depth>0).sum()),
        path_min_before_capped64=float(dst.min()),path_min_after_capped64=float(end.min()),
        moved_min_after_capped64=float(end[depth>0].min()),max_depth=float(depth.max()),
        zones={k:dict(positive=int((a>0).sum()),maximum=float(a.max()),mean_positive=float(a[a>0].mean()))
               for k,a in [('pack',pack*cover),('scree',scree*(1-cover)),('ice',ice*cover)]},
        max_scree_slope=float(steep[scree>0].max()),min_ice_upwind=float(wind[ice>0].min()),
        groups=stats(z,pre_slope,depth,cover,guard),base_sha256=arrhash(g))
    if key=='near':
        points=read(ROOT.parent/'Snowline-10A-Design-R1/terrain/落点.json')['points']
        check([tuple(p['grid_rc']) for p in points]==POINTS,'points')
        check(not ice[r2['anchor']>0].any(),'anchor ice')
        report['anchors']=[dict(rc=p,cover=float(cover[p]),depth=float(depth[p]),ice=float(ice[p]),
            pack=float(pack[p]),scree=float(scree[p])) for p in POINTS]
        report['B_section']=depth[202:206,403].tolist()
        report['C_shoulders']=depth[324,[715,725]].tolist()
        report['former_window_restored']=int(((depth>0)&(r2['anchor']>0)).sum())
        check(np.all(np.diff(depth[202:206,403])>0) and depth[204,403]>1.2 and depth[226,515]==0,'A B')
        check(depth[324,715]>depth[324,725]>0 and not ice[r2['anchor']>0].any(),'C')
        report['window_edge_dz']={}
        for name,a in [('R2',r2['delta']),('R3',depth)]:
            diffs=np.concatenate([abs(np.diff(a,axis=i))[np.diff(r2['anchor'],axis=i)!=0] for i in [0,1]])
            report['window_edge_dz'][name]=[float(diffs.mean()),float(diffs.max())]
    np.savez(DATA/f'{key}_r3.npz',**fields)
    report['file_sha256']=sha(DATA/f'{key}_r3.npz')
    return report

if __name__=='__main__':
    tracks=flight()
    files=[BASE/f'{key}_{name}' for key in ('near','low') for name in ('cover.npy','pack.npz','diag.npz')]
    summary=dict(inputs=validate(files+[SRC/'山体07/flight.npy']),camera_csv=sha(FC))
    for key in ('near','low'):
        summary[key]=prepare(key,tracks)
        print(key,summary[key]['changed'],summary[key]['protected'],flush=True)
    dump('terrain.json',summary)
