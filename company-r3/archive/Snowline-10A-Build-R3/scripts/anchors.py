"""Check three R1 contact locations using only the local terrain geometry."""
from common import *

def hits(grid,cover,eye,point):
    direction=point-eye
    direction/=np.linalg.norm(direction)
    # Only quads crossing the vertical plane of the sightline can contribute.
    split=(grid[...,0].astype('d')-eye[0])*direction[1]-(grid[...,1].astype('d')-eye[1])*direction[0]
    sign=split>=0
    touch=(sign[1:,1:]!=sign[:-1,:-1])|(sign[1:,:-1]!=sign[:-1,:-1])|(sign[:-1,1:]!=sign[:-1,:-1])
    r,c=np.where(touch)
    ij=(np.stack([r,r,r+1,r+1],1),np.stack([c,c+1,c+1,c],1))
    coords=grid[ij].astype('d')
    values=cover[ij]
    out=[]
    for pair in [((0,1,2),(0,2,3)),((0,1,3),(1,2,3))]:
        best=(np.inf,0)
        for i,j,k in pair:
            origin=coords[:,i]
            e1,e2=coords[:,j]-origin,coords[:,k]-origin
            p=np.cross(direction,e2)
            det=np.einsum('ij,ij->i',e1,p)
            inv=np.divide(1.,det,out=np.zeros_like(det),where=abs(det)>1e-12)
            s=eye-origin
            u=inv*np.einsum('ij,ij->i',s,p)
            tvec=np.cross(s,e1)
            v=inv*(tvec@direction)
            d=inv*np.einsum('ij,ij->i',tvec,e2)
            valid=(u>=0)&(v>=0)&(u+v<=1)&(d>0)
            if valid.any():
                m=np.argmin(np.where(valid,d,np.inf))
                val=values[m,i]*(1-u[m]-v[m])+values[m,j]*u[m]+values[m,k]*v[m]
                if d[m]<best[0]:best=(float(d[m]),float(val))
        check(np.isfinite(best[0]),'first hit missing')
        out.append(best)
    return out

def anchors():
    data=read(ROOT.parent/'Snowline-10A-Design-R1/terrain/落点.json')['points']
    base=np.load(DATA/'base_near.npy')
    fields=np.load(DATA/'near_r3.npz')
    post=base.copy()
    post[...,2]+=fields['thickness']
    cams=read(DATA/'baseline.json')['samples']
    result={}
    for frame in [313,418,420,422,1723,1812]:
        eye=np.array(cams[str(frame)]['mw'])[:3,3]
        out={}
        for n,pt in zip('ABC',data):
            p=np.asarray(pt['world_xyz'])
            before=hits(base,fields['cover'],eye,p)
            after=hits(post,fields['cover'],eye,p)
            same=all((v[1]>=.5)==(n=='B') for v in before+after)
            out[n]=dict(source=before,R3=after,retained=same)
        result[str(frame)]=out
        print(frame,[(k,round(v['R3'][0][1],4),v['retained']) for k,v in out.items()])
    dump('anchors.json',result)

if __name__=='__main__':anchors()
