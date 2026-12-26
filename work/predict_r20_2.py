"""Frustum and exposure preflight for R20.2, before starting Blender."""
import build_r20_blizzard as b
import numpy as np
import math

a=b.read(b.OUT/'review_r20_1'/b.AUDIT.name)

def smooth(x):
    f=np.clip(x,0.,1.)
    return f*f*(3.-2.*f)


def inspect(code,near):
    cam=a['rigs'][code]
    half=np.array(cam['half_frustum'])
    rng,first,last,pivot,tracks=b.tracks(code,cam['local_wind'],half,a['shots'][code]['frame'],near)
    n=len(tracks)
    phase=rng.uniform(0,math.tau,n)
    priority=rng.random(n)
    atref=(tracks[:,2]>-37)&(tracks[:,2]<0.)
    phase,priority=phase[atref],priority[atref]
    t=tracks[atref]
    band=t[:,6]<5.
    def frame(dt):
        cycle=phase+dt*(5.5 if code=='05' else 3.2)
        p=t[:,:3]+t[:,3:6]*dt+np.cos(phase*5.34+cycle)[:,None]*[.093,-.155,.013]+np.sin(cycle)[:,None]*([-.067,.086,.021] if code=='05' else [.080,.114,.015])
        d=-p[:,2]
        shift=np.where(band,pivot,b.REG_PIVOT[int(code)-1])[:,None] if near else 0.
        xy=p[:,:2]/(half*(d[:,None]+shift))
        ok=(np.abs(xy)<1.).all(1)&(d<t[:,6]-.05)&(d>(np.where(band,1.97,2.33) if near else 6.05))
        if near:
            r=np.linalg.norm(xy,axis=1)
            bias=np.where(band,.76*smooth((r-.36)/.10)+.24*smooth((r-.75)/.38),b.CENTER_WEIGHT+(1.-b.CENTER_WEIGHT)*smooth((r-.30)/.18))
            ok&=priority<bias+.016
        return xy,ok
    dt=a['render'][code]['shutter']/48.
    _,ok=frame(0.)
    x0,m0=frame(-dt)
    x1,m1=frame(dt)
    motion=np.linalg.norm((x1-x0)*[480,270],axis=1)
    return [(int((ok&mask).sum()),round(float(np.median(motion[mask&m0&m1])),2)) for mask in ([~band,band,t[:,7]>0] if near else [~band])]

if __name__=='__main__':
    for code in a['shots']:
        print(code,inspect(code,True),inspect(code,False),flush=True)
