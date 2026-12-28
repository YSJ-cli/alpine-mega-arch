"""离线几何视线与双轨迹交叉检查。只统计射线和数值，不生成媒体。"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
import json
import extract as x
import patch as p
from patch import ice
D=x.HERE

def count_hits(field,j,mesh):
    # 非光栅化的稀疏确定性测线，保守地把所有其他机件视为不透明。
    eye,R,target=field.camera(j)
    points=(mesh['v']-eye)@R
    f=mesh['f'];g=mesh['g']
    glass,=[i for i,n,m in mesh['counts'] if n==3551 and m==6864]
    tri=points[f]
    fwd=-tri[:,:,2]
    relevant=fwd.max(1)>.012
    tri=tri[relevant];group=g[relevant]
    depth=-tri[:,:,2]
    xy=tri[:,:,:2]/np.maximum(.0001,depth[:,:,None])
    lo=xy.min(1);hi=xy.max(1)
    mixed=depth.min(1)<.012
    lo[mixed]=-1000;hi[mixed]=1000
    a,b,c=tri.transpose(1,0,2)
    e1=b-a;e2=c-a
    total=glass_hit=unoccluded=0;lengths=[]
    for xray in np.linspace(-.96,.96,17):
        sel=np.flatnonzero((lo[:,0]<=xray)&(hi[:,0]>=xray))
        for yray in np.linspace(-.53,.53,11):
            s=sel[(lo[sel,1]<=yray)&(hi[sel,1]>=yray)]
            ray=np.array([xray,yray,-1.])
            q=np.cross(ray,e2[s])
            det=ice.dot(q,e1[s]);ok=np.abs(det)>1.e-11
            denom=np.where(ok,det,1.)
            tv=-a[s]
            u=ice.dot(tv,q)/denom
            h=np.cross(tv,e1[s])
            v=ice.dot(ray,h)/denom
            z=ice.dot(e2[s],h)/denom
            ok&=(u>=-1.e-7)&(v>=-1.e-7)&(u+v<=1.0000001)&(z>.012)
            glass_s=ok&(group[s]==glass)
            total+=1
            if np.any(glass_s):
                glass_hit+=1
                t=z[glass_s].min()
                if t<=np.min(z[ok])+.00001:
                    unoccluded+=1;lengths.append(t)
    assert unoccluded>10
    return [int(j+field.start),total,glass_hit,unoccluded,round(float(min(lengths)),5),round(float(max(lengths)),5)]

def inspect(mesh):
    upstream,=[f for f in D.parent.glob('五*/*.npz') if 90000<f.stat().st_size<150000]
    with np.load(upstream,allow_pickle=False) as b:
        ref,=[b[k] for k in b.files if b[k].shape==(2082,11)]
    output={}
    for short,label in [(True,'正式'),(False,'独立')]:
        field=p.field(short);data=field.b
        target=ref[field.start-1:field.end]
        T=ice.rot(field.q);world=T@ice.rot(field.qcam)
        eye=data['pos']+np.einsum('ijk,ik->ij',T,data['eye'])
        shift=np.linalg.norm(eye-target[:,:3],axis=1)
        angle=np.max(np.abs(world-ice.rot(target[:,3:7])))
        assert shift.max()<.00001 and angle<.000001
        assert np.allclose(target[:,7],17.8) and np.allclose(target[:,8],36)
        rays=[count_hits(field,j,mesh) for j in ([0,233,359] if short else [0,235,449])]
        output[label]={'视线抽样':rays,'位置最大误差米':float(shift.max()),'旋转元素最大误差':float(angle),
                       '帧数':len(eye)}
    gap=np.linalg.norm(p.field(True).b['pos']-p.field(False).b['pos'][:360],axis=1)
    assert gap[-1]>300
    output['同序末帧机身差米']=float(gap[-1])
    (D/'视线验收.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
    return output
if __name__=='__main__':
    inspect(x.subset(*x.directory()))
    print('机位与视线数值核验通过')
