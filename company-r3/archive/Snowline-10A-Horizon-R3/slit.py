"""Resolve the early +X case independently of the original 0.5 degree sweep."""
from handoff import *

def run():
    verify()
    with np.load(HERE/'far_r3.npz',allow_pickle=False) as f:
        z=f['xyz'][:,:,2].copy()
    idx=np.arange(360)
    az=(np.arange(720)-360)/1000
    p=scan(z,idx,False,bearings=az)
    gap=deg(p[:,:,0])-deg(p[:,:,2])
    active=np.flatnonzero(np.any(gap>1e-5,axis=1))
    assert np.array_equal(FR[active],[241,242,243])
    # Include the centre of the original far grid. All ten smaller meshes lie
    # below the clipped line by a conservative bounding-box comparison.
    a=scan(z,active,False,bearings=az,centre=True)
    b=scan(Z,active,False,bearings=az,centre=True)
    info=json.loads((OLD/'geometry.json').read_text('utf8'))['grid']
    boxes=[v for k,v in info.items() if k!='far']
    maxz=max(v['max'][2] for v in boxes)
    maxr=max(np.linalg.norm(EYE[active,:2]-[v[h][0],v[k][1]],axis=1).max()
             for v in boxes for h in ['min','max'] for k in ['min','max'])
    highest=(maxz-EYE[active,2].min())/maxr
    assert highest<min(a[:,:,2].min(),b[:,:,2].min())<0.
    def project(m):
        v=np.stack([np.broadcast_to(f(np.radians(az)),m.shape) for f in (np.cos,np.sin)]+[m],axis=2)
        view=v@ROT[active]
        return inview(view),view[:,:,:2]*(-2560*17.8/36/view[:,:,2:3])
    visible,full=project(a[:,:,0])
    clipped,cut=project(a[:,:,2])
    pixels=np.linalg.norm(full-cut,axis=2)
    diff=deg(a[:,:,0])-deg(a[:,:,2])
    old=deg(b[:,:,0])-deg(b[:,:,2])
    affected=gap[active]>1e-5
    assert (visible[affected]&clipped[affected]).all()
    assert not (diff>1e-5).any()
    assert (a[:,:,1][affected]<8500).all()
    summary=[]
    for k,i in enumerate(active):
        mask=affected[k]
        j=gap[i].argmax()
        margin=deg(a[k,mask,0])-deg(p[i,mask,0])
        assert margin.min()>0
        summary.append(dict(frame=int(FR[i]),samples=int(mask.sum()),
            az_min=float(az[mask].min()%360),az_max=float(az[mask].max()%360),
            peak_az=float(az[j]%360),outer_only_loss_deg=float(gap[i,j]),actual_max_loss_deg=float(diff[k].max()),
            full_deg=float(deg(a[k,j,0])),cut_deg=float(deg(a[k,j,2])),
            max_delta_px_at_2560=float(pixels[k,mask].max()),
            before_loss_at_peak=float(old[k,j]),before_loss_in_window=float(old[k].max()),
            radius_full=float(a[k,j,1]),radius_cut=float(a[k,j,3]),
            min_margin_deg=float(margin.min()),min_near_radius=float(a[k,mask,1].min()),
            max_near_radius=float(a[k,mask,1].max())))
        print(int(FR[i]),int(mask.sum()),np.round(list(summary[-1].values())[2:],6))
    atomic_json('slit.json',dict(step_deg=.001,frames=360,samples=int(p.shape[0]*p.shape[1]),
          az_start=359.640,az_end=.359,near_upper_bound_deg=float(deg(highest)),cases=summary))
if __name__=='__main__':run()
