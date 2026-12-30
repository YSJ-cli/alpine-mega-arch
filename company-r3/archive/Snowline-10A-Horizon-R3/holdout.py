"""Independent azimuth holdout between the construction bearings. No scene data is written."""
from audit import *
from handoff import verify,atomic_json

def holdout(z):
    issues=[]
    checks=[]
    for off in [.0625,.1875,.3125,.4375]:
        p=scan(z,baseline=False,offset=off)
        full,r,clipped,_,inner=(p[:,:,j] for j in range(5))
        reach=r*np.hypot(1,full)
        direction=np.stack((np.broadcast_to(np.cos(np.radians(AZ+off)),r.shape),
                            np.broadcast_to(np.sin(np.radians(AZ+off)),r.shape),full),axis=-1)
        local=direction@ROT
        visible=inview(local)
        extra=np.zeros_like(visible)
        for yaw in [-30,0,30]:
            for pitch in [-20,0,10]:
                extra |= inview(local@Rotation.from_euler('YX',[yaw,pitch],degrees=True).as_matrix())
        rear=abs((AZ[None,:]+off-CAMS[:,16,None]+180)%360-180)>=120
        loss=deg(full)-deg(clipped)
        outer=deg(full)-deg(inner)
        mask=(loss>1.e-5)|(outer>1.e-5)|(reach>CAMS[:,22,None])
        for i,j in zip(*np.where(mask)):
            issues.append(dict(frame=int(FR[i]),az=float(AZ[j]+off),visible=bool(visible[i,j]),
                guard=bool(extra[i,j] and not visible[i,j]),rear=bool(rear[i,j]),distance_bu=float(reach[i,j]),
                loss_deg=float(loss[i,j]),outer_deg=float(outer[i,j])))
        for k,s in CUTS.items():
            checks.append(dict(shot=k,offset=off,failures=int(mask[s].sum()),max_distance=float(reach[s].max()),
                        peak_clip_deg=float(loss[s].max()),peak_outer_deg=float(outer[s].max()),
                        min_margin_deg=float((deg(full[s])-deg(p[s,:,8])).min())))
            print(k,off,int(mask[s].sum()),np.round([reach[s].max(),loss[s].max(),outer[s].max(),
                  (deg(full[s])-deg(p[s,:,8])).min()],6),flush=True)
    return {'samples':810*2880,'checks':checks,'issues':issues}

if __name__=='__main__':
    verify()
    with np.load(HERE/'far_r3.npz',allow_pickle=False) as item:
        z=item['xyz'][:,:,2].copy()
    report=holdout(z)
    atomic_json('holdout.json',report)
    print('issues',len(report['issues']))
    for v in report['issues'][:10]:
        print(v['frame'],v['az'],v['visible'],v['guard'],v['rear'],round(v['loss_deg'],5),round(v['outer_deg'],5))
