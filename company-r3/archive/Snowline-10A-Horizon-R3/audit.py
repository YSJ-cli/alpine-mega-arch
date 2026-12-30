"""Quantitative handoff checks. No scene imports, no images."""
from geometry import *
import hashlib,csv

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def table(a,ix):
    s,g,r,d=views(a,ix)
    full,dist,cut,rc,inner=(a[:,:,k] for k in range(5))
    far=CAMS[ix,22,None]
    reach=dist*np.hypot(full,1)
    clip=deg(full)-deg(cut)
    outer=deg(full)-deg(inner)
    border=BASE[ix,:,5:]
    rim=(abs(dist-border[:,:,0])<.01)&(abs(full-border[:,:,1])<1.e-8)
    xy=np.maximum(abs(EYE[ix,0,None]+XY[0]*dist),abs(EYE[ix,1,None]+XY[1]*dist))
    last=xy>=19999.99999
    stable=d<=far+1.e-5
    masks=dict(frame_clip=s&(clip>1.e-5),frame_rim=s&rim&stable,frame_last_km=s&last&stable,
        frame_outer_loss=s&stable&(outer>1.e-5),guard_rim=g&rim,guard_last_km=g&last,
        rear_rim=r&rim,rear_last_km=r&last,all_rim=rim,all_last_km=last,
        all_outer_loss=outer>1.e-5,all_clip=clip>1.e-5,guard_over_distance=g&(reach>far),
        rear_over_distance=r&(reach>far),all_over_distance=reach>far)
    return masks,dict(visible=s,guard=g,rear=r,depth=d,clip=clip,outer=outer,
                      distance=reach,elevation=deg(full),cut_deg=deg(cut))
def tally(mask):
    return {'frames':int(mask.any(axis=1).sum()),'samples':int(mask.sum())}

def profile_report(p):
    check={}
    rows=[]
    issues=[]
    examples=[]
    for shot,ix in CUTS.items():
        bm,b=table(BASE[ix],ix)
        am,a=table(p[ix],ix)
        old=json.loads((OLD/f'risks{shot}.json').read_text(encoding='utf8'))
        for k in set(old)&set(bm):
            assert tally(bm[k])=={f:old[k][f] for f in ['frames','samples']},k
        s=a['visible']
        both=s|b['visible']
        rise=a['elevation']-b['elevation']
        peak=np.where(both,rise,-1)
        i,j=np.unravel_index(np.argmax(peak),peak.shape)
        assert (rise>=-1.e-7).all()
        stats={'before':{k:tally(v) for k,v in bm.items()},'after':{k:tally(v) for k,v in am.items()},
            'elevation_change_median_p95_max_deg':np.percentile(rise[both],[50,95,100]).tolist(),
            'max_rise_frame_az':[int(FR[ix][i]),float(AZ[j])],
            'max_depth_in_frame':float(a['depth'][s].max()),
            'max_all_distance':float(a['distance'].max()),
            'peak_clip_deg':[float(m['clip'][m['visible']].max()) for m in [b,a]],
            'peak_outer_km_deg':[float(m['outer'][m['visible']&(m['depth']<CAMS[ix,22,None]+1.e-5)].max()) for m in [b,a]],
            'all_margin_km_deg':float((a['elevation']-deg(p[ix,:,8])).min()),
            'radius_p10_p50_p90_far':np.percentile(p[ix,:,1][s&(p[ix,:,1]>6800)],[10,50,90]).tolist(),
            'radius_before_angles_no_longer_in_frame':int((b['visible']&~s).sum())}
        check[shot]=stats
        for f,az in [(563,96),(244,348),(266,1.5),(565,198.5),(2037,64),(2043,198.5),
                     (580,72.5),(2066,75.5),(2082,73.5),(2069,98.5),(2078,174),(598,241)]:
            if f not in FR[ix]:continue
            i=int(f-FR[ix][0]);j=int(2*az)
            examples.append(dict(frame=f,az=az,group='画内' if b['visible'][i,j] else '余量' if b['guard'][i,j] else '回望' if b['rear'][i,j] else '侧向',
                before_deg=float(b['elevation'][i,j]),before_cut_deg=float(b['cut_deg'][i,j]),before_km_deg=float(b['outer'][i,j]),
                after_deg=float(a['elevation'][i,j]),after_cut_deg=float(a['cut_deg'][i,j]),after_km_deg=float(a['outer'][i,j]),
                peak_xy_radius=float(p[ix][i,j,1]),depth=float(a['depth'][i,j])))
        for i,f in enumerate(FR[ix]):
            row={'frame':int(f)}
            for label,ms in [('before',bm),('after',am)]:
                for k,mask in ms.items():
                    row[label+'_'+k]=int(mask[i].sum())
            for label,v in [('before',b),('after',a)]:
                row[label+'_visible']=int(v['visible'][i].sum())
                row[label+'_max_loss']=float(v['clip'][i][v['visible'][i]].max(initial=0))
                row[label+'_max_outer']=float(v['outer'][i][v['visible'][i]].max(initial=0))
            row['max_rise']=float(rise[i][both[i]].max(initial=0))
            rows.append(row)
            for k in ['all_rim','all_last_km','all_clip','all_over_distance']:
                for j in np.flatnonzero(am[k][i]):
                    issues.append({'frame':int(f),'az':float(AZ[j]),'metric':k})
    return check,rows,examples,issues

def grid_report(xyz):
    assert xyz.dtype==GRID.dtype and xyz.shape==GRID.shape and np.isfinite(xyz).all()
    assert np.array_equal(xyz[:,:,:2].view('u4'),GRID[:,:,:2].view('u4'))
    z=xyz[:,:,2]
    dz=z-Z
    assert dz.min()==0 and dz.max()>0
    changed=dz>0
    assert not (changed&(np.maximum(abs(X),abs(Y[:,None]))<=6500)).any()
    assert not (changed&(np.maximum(abs(X),abs(Y[:,None]))>=18500)).any()
    # Conservative distance from each touched face to a rectangle containing all
    # eyes, body origins and their connecting chords, also covering camp/near/low.
    env=np.vstack([EYE[:,:2],CAMS[:,17:19],[[-2201,-1371],[-593,44]]])
    l,t=env.min(0);r,b=env.max(0)
    touched=changed[:-1,:-1]|changed[1:,:-1]|changed[:-1,1:]|changed[1:,1:]
    dx=np.maximum(0,np.maximum(l-X[1:],X[:-1]-r))
    dy=np.maximum(0,np.maximum(t-Y[1:],Y[:-1]-b))
    gap=float(np.hypot(dx,dy[:,None])[touched].min())
    assert gap>6000
    grad=np.hypot(*np.gradient(dz,Y,X))
    return dict(vertices=int(Z.size),changed=int(changed.sum()),max_uplift=float(dz.max()),
        original_minmax=[float(Z.min()),float(Z.max())],new_minmax=[float(z.min()),float(z.max())],
        xy_bitwise_equal=True,outer_2500_identical=True,central_13000_identical=True,
        affected_face_to_flight_rectangle_lower_bound=gap,
        gradient_uplift_p50_p95_p99_max=np.percentile(grad[changed],[50,95,99,100]).tolist())

def savecsv(name,rows):
    with (HERE/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def check(z,p,save=False):
    xyz=GRID.copy();xyz[:,:,2]=z
    stats=grid_report(xyz)
    report,rows,cases,issues=profile_report(p)
    assert len(rows)==810 and not issues
    if save:
        savecsv('frames.csv',rows);savecsv('directions.csv',cases)
    return dict(grid=stats,shots=report,uncovered=issues),cases
