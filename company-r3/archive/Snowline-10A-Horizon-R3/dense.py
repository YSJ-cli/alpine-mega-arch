"""Extra interleaved far-only sections. Omission of nearer terrain is conservative."""
from ranges import *

def test(z):
    worst=[]
    for offset in [0,.125,.25,.375]:
        p=scan(z,baseline=False,offset=offset)
        loss=deg(p[:,:,0])-deg(p[:,:,2])
        edge=deg(p[:,:,0])-deg(p[:,:,4])
        d=p[:,:,1]*np.sqrt(1+p[:,:,0]**2)
        for name,s in CUTS.items():
            danger=(loss[s]>1e-5)|(edge[s]>1e-5)|(d[s]>=CAMS[s,22,None])
            i,j=np.where(danger)
            for a,b in zip(i,j):
                worst.append([int(FR[s][a]),float(AZ[b]+offset),float(loss[s][a,b]),
                              float(edge[s][a,b]),float(d[s][a,b])])
            print(name,offset,len(i),np.round([loss[s].max(),edge[s].max(),d[s].max(),(deg(p[s,:,0])-deg(p[s,:,7])).min()],5),flush=True)
    return worst

