"""Far-only sculpt, all distances in BU except control points in km."""
from geometry import *
from scipy.ndimage import map_coordinates, distance_transform_edt, gaussian_filter

# Centreline control stations (east, north, local uplift, transverse scale).
# Chains intentionally cross, fork and terminate inside valleys.
CHAINS=[
 [(7,-11,0,1),(10,-6,145,1.7),(11,-2.5,85,1.2),(10.1,-.4,260,1.1),(11.7,2,190,1.6),(10.9,5.2,285,1.3),(9,9,72,1),(7,12,0,1)],
 [(12,-8,0,1),(13.6,-4.7,220,1.9),(12.9,-1.2,135,1.2),(13,.8,190,1.1),(12.4,4,0,1)],
 [(4,-4,0,1),(7.5,-1,65,1.1),(8.5,2.2,163,1.2),(7.3,6,135,1.4),(7.5,7.7,195,1.1),(10.6,11,0,1)],
 [(-8,8,0,1),(-2,10.2,142,1.7),(1,9,90,1.2),(3.5,7.8,246,1.4),(5.8,9.2,165,1.5),(9.4,8.6,235,1.1),(13.1,6,0,1)],
 [(-11,12,0,1),(-6,13.3,182,1.3),(-2.5,11.9,266,1.8),(.1,12.9,197,1.1),(3,12.1,106,1),(5.1,12.5,266,1.45),(8.1,11.7,200,1.4),(10,8.2,0,1)],
 [(-12,1.5,0,1),(-10.5,6.8,211,1.4),(-7,8.1,125,1.1),(-5.7,11.2,226,1.5),(-6,15,0,1)],
 [(-17,1.1,0,1),(-14,2.6,180,1.25),(-12.8,5,130,1.9),(-10,9,219,1.1),(-8,10,0,1)],
 [(-18,-7,0,1),(-15,-3.5,162,1.6),(-13.5,-.7,252,1.6),(-12,.4,172,1.3),(-10.2,4.6,38,1),(-9,6,0,1)],
 [(-17,-3,0,1),(-13,-5.6,215,1.8),(-9.5,-5,95,1.2),(-6,-8,122,1.1),(-3,-7.7,0,1)],
 [(-13,-6,0,1),(-11,-10.4,243,1.4),(-8,-10.9,94,1),(-5,-13.8,158,1.6),(-1,-14,0,1)],
 [(-8,-8,0,1),(-5,-9.6,220,1.65),(-1.5,-12,169,1.3),(.5,-11.5,255,1.8),(4,-12.3,90,1.3),(8,-10,135,1),(10,-10,0,1)],
 [(-5,-16,0,1),(-1.2,-14.5,186,1.7),(3,-15.3,242,1.25),(5,-14,117,1.6),(9,-12.5,212,1.2),(12,-8,0,1)],
 [(-1,-6,0,1),(3.5,-9,201,1.7),(6,-9.8,91,1.4),(8.8,-8.5,245,1.4),(11,-8.2,106,1.5),(12.5,-6,0,1)]
]

def smooth(x):
    s=np.clip(x,0,1)
    return s*s*(3-2*s)
step=80
axis=np.arange(-21000,21001,step,dtype=float)
U,V=np.meshgrid(axis,axis)
def relief():
    rng=np.random.default_rng(7584)
    def noise(scale):
        n=int(np.ceil(42000/scale))+5
        a=map_coordinates(rng.normal(size=(n,n)),[(V+21000)/scale+2,(U+21000)/scale+2],order=3)
        return a/a.std()
    # Oblique drainage and irregular spurs. All frequencies below far grid Nyquist.
    x=U*.001+.30*noise(1950)+.108*noise(660)
    y=V*.001+.35*noise(1720)+.12*noise(710)
    lift=np.zeros_like(x)
    for line in CHAINS:
        band=np.zeros_like(x)
        for (u,v,h,w),(a,b,k,s) in zip(line,line[1:]):
            r=a-u;t=b-v
            q=np.clip(((x-u)*r+(y-v)*t)/(r*r+t*t),0,1)
            d=((x-u-q*r)**2+(y-v-q*t)**2)/(w+q*(s-w))**2
            band=np.maximum(band,(h+q*(k-h))*np.exp(-1.45*d))
        # Overlapping spurs blend smoothly without stacking all flank heights.
        lift+=band**3
    gain=np.clip(.97+.136*noise(1320)+.081*noise(580),.63,1.37)
    return .64*np.cbrt(lift)*gain

# Protect the central flight corridor as well as the physical boundary.
hi=np.hypot(np.maximum(abs(U+2510),abs(U+634)),np.maximum(abs(V+1356),abs(V+40)))
lo=np.hypot(np.maximum(0,abs(U+1175)-1330),np.maximum(0,abs(V+595)-770))
weight=smooth((lo-6750)/1550)*smooth((17700-hi)/1480)
edit=(np.maximum(abs(Y[:,None]),abs(X[None,:]))>6500)
iy,ix=np.nonzero(edit)
wx,wy=X[ix],Y[iy]
coord=np.stack([(wy+21000)/step,(wx+21000)/step])
def sculpt(lift):
    z=Z.copy()
    z[iy,ix]+=map_coordinates(weight*lift,coord,order=1)
    return z

def critical(p,idx,offset=0.):
    old=p
    late=p[:,:,7]
    keep=old[:,:,1]<np.where(FR[idx,None]<1000,16900,1e6)
    keep &= np.maximum(abs(EYE[idx,0,None]+old[:,:,1]*np.cos(np.radians(AZ+offset))),
                       abs(EYE[idx,1,None]+old[:,:,1]*np.sin(np.radians(AZ+offset))))<19580
    under=np.where(keep,old[:,:,0],-10.)
    return deg(late)-deg(np.maximum(under,p[:,:,5]))

def correction(p,idx,round_no,offset=0.,guard=False):
    gap=critical(p,idx,offset)
    # Use the most promising existing summit, never a constant-height replacement.
    margin=[.076,.069,.06,.052,.055][min(4,round_no)]
    if guard:margin=.064
    need=(gap>-.56*margin)&(p[:,:,6]>0)
    a,b=np.where(need)
    r=p[a,b,6]
    xx=EYE[idx[a],0]+np.cos(np.radians(AZ[b]+offset))*r
    yy=EYE[idx[a],1]+np.sin(np.radians(AZ[b]+offset))*r
    wish=np.deg2rad(gap[a,b]+margin)*r
    # Skip beams already protected by a nearer layer.
    add=np.minimum(np.maximum(wish,0)*[.49,.57,.68,.84,1.04][min(4,round_no)],170)
    if guard:
        add=np.minimum(np.maximum(wish,0)*1.22,180)
    seeds=np.zeros_like(U)
    np.maximum.at(seeds,(np.rint((yy+21000)/step).astype(int),np.rint((xx+21000)/step).astype(int)),add)
    # Join neighbouring deficits into a smooth, anisotropic uplift field. The
    # measured heights and drainage of the source remain in the final surface.
    fix=np.zeros_like(seeds)
    print('targets',len(a),'max gap',round(float(gap.max()),3),'lift',round(float(seeds.max()),1),flush=True)
    for level in np.arange(0,seeds.max(),8):
        anchor=seeds>level
        width=(510+level*1.65)*(.88 if round_no else 1.)
        d=distance_transform_edt(~anchor,sampling=[step*.85,step*1.09])
        fix=np.maximum(fix,(level+5.5)*np.exp(-(d/width)**2))
    return gaussian_filter(fix,1.12)

def brief(p,idx):
    show,guard,rear,depth=views(p,idx)
    change=deg(p[:,:,0])-deg(BASE[idx,:,0])
    loss=deg(p[:,:,0])-deg(p[:,:,2])
    rim=deg(p[:,:,0])-deg(p[:,:,4])
    for k in [3,13]:
        keep=CAMS[idx,0,None]==k
        vis=keep&show
        print('shot',k,'clip',int(((loss>1.e-5)&vis).sum()),'rim km',int(((rim>1.e-5)&vis).sum()),
              'all km',int(((rim>1.e-5)&keep).sum()),'rise',np.percentile(change[vis],[50,90,95,99,100]).round(3),
              'changed',round(float(np.mean(change[vis]>.01)),3),flush=True)
    for i in np.flatnonzero((np.maximum(loss,rim)>1.e-5).sum(1))[:1]:
        j=np.argmax(np.maximum(loss,rim)[i])
        print('example',FR[idx[i]],AZ[j],np.round([loss[i,j],rim[i,j],p[i,j,6]],4))

def interleave(z,offsets,sub=1):
    idx=np.unique(np.r_[0:810:sub,359,809])
    fix=np.zeros_like(U)
    for offset in offsets:
        p=scan(z,idx,baseline=False,offset=offset)
        d=correction(p,idx,6,offset,True)
        fix=np.maximum(d,fix)
    result=z.copy()
    result[iy,ix]+=map_coordinates(weight*fix,coord,order=1)
    return result

def build():
    lift=relief()
    for n,sub in enumerate([14,11,7,5,3,2,1]):
        idx=np.unique(np.r_[0:810:sub,359,809,3,25,322,324,764,770])
        z=sculpt(lift)
        p=scan(z,idx)
        brief(p,idx)
        if n>0 and critical(p,idx).max()<-.015 and sub==1:break
        lift+=correction(p,idx,n)
    z=sculpt(lift)
    return interleave(z,[0.,.125,.25,.375],1)

