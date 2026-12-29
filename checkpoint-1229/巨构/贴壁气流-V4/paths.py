"""3-D spindrift seed distribution on the surveyed Snowline geometry. Metres, world XYZ."""
import json,math,numpy as np
from pathlib import Path
P=Path(__file__).resolve().parent
spec=json.loads((P/'axis.json').read_text('utf-8-sig'))
D=np.array(spec['axis']); D=D/np.linalg.norm(D)
C=np.array([-D[1],D[0],0.]);Z=np.array([0.,0.,1.])
v3=json.loads((P.parent/'贴壁气流-5857916/kit-air.json').read_text('utf-8-sig'))['items']
def smooth(x):
 u=np.clip(x,0,1);return u*u*(3.-2*u)
def arch(x):
 # The two steel box chords run on the chords of the sampled parabola.
 xx=np.arange(-40,41)*25.625
 return np.interp(x,xx,410-310*abs(xx/1025)**2.33)
def seeds():
 r=np.random.default_rng(731107);u=r.uniform; I=r.integers
 V=[]
 def add(part,kind,ref,p,L,amp,up,swirl,side=0,rad=0,ang=0):
  V.append(dict(no=len(V)+1,part=part,kind=kind,ref=ref,origin=np.array(p).tolist(),length=round(L,2),gain=amp,rise=up,yaw=swirl,side=side,R=rad,theta=ang,v3=v3[ref-1]['mps']))
 # Discrete sources at several heights, on both ribs, under the bottom chord and inside the bracing.
 for j,x in enumerate([-842,-777,-756,-613,-548,-480,-452,-391,-375,-306,-257,-236,-142,-94,96,136,229,315,334,417,528,549,666,726,807]):
  x+=u(-9.,9.)
  ref=min(range(1,10),key=lambda i:abs(v3[i-1]['xyz'][0]-x))
  typ=[0,3,1,2,0,1,3,0,4,2,1,2,3,0,2,4,0,1,2,0,4,1,3,0,2][j]
  y,dz,label=[(-49,16.4,'脊沿'),(-51,-16,'下弦'),(49,17,'迎风唇'),(23,-16.8,'底缘'),(-52,1,'腹板')][typ]
  L=u(82,249) if j%4!=2 else u(55,107)
  if typ in (2,3):L+=83
  add('拱肋',label,ref,[x,y+u(-1,1),arch(x)+dz],L,u(.68,1.3),[u(4,22),u(-22,-7),u(9,20),u(-19,-7),u(-12,14)][typ],u(-.42,.43))
 # The +Y flow separates at shoulders. Angle measured from upstream, positive to either flank.
 for part,side,heights in [('塔腰',-1,[134,176,208,234,249,296,324]),('塔腰',1,[147,185,223,238,270,305,313]),
                          ('塔冠',-1,[346,370,383,414,438]),('塔冠',1,[336,361,397,424,439])]:
  for j,h in enumerate(heights):
   z=h+u(-3.,3.)
   R=(u(59,67) if h>=354 else u(49,57) if h>=192 else u(60,70))
   a=u(.48,1.72); a= u(1.4,2.15) if j%3==1 else a
   p=R*(-math.cos(a)*D+side*math.sin(a)*C)+z*Z
   seq=[16,17,14,13,15,14,13] if part=='塔腰' else [11,10,12,11,10]
   ref=seq[(j+int(side>0))%len(seq)]
   L= u(121,265) if j%3!=1 else u(62,135)
   add(part,'西侧' if side<0 else '东侧',ref,p,L,u(.85,1.36),u(-22,20),u(-.29,.29),side,R,a)
 for x,y,z,L,up in [(-27,48,439,231,14),(29,-52,438,161,19),(-29,-55,425,104,-24),(16,44,432,154,21),(0,-52,366,111,-14),(-14,-45,192,144,-17),(16,-43,300,157,11)]:
  add('塔冠' if z>330 else '塔腰','上翻' if up>0 else '檐下',int(I(10,13) if z>330 else I(13,16)),[x,y,z],L,u(.6,1.),up,u(-.31,.35))
 # Scrape at the actual slab edges, both arms and the octagon. Gaps between short impacts are intentional.
 for x,y,z,L in [(-388,-54,90,154),(-259,-40,81,88),(-158,-60,94,137),(-121,-88,91,219),(-72,-126,73,84),(18,-131,98,155),(98,-105,94,230),(126,67,98,211),(195,-43,82,81),(371,-63,85,181),(-50,-323,88,116),(51,-252,74,161),(47,258,92,129)]:
  add('承台','边梁',int(I(18,22)),[x,y,z],L,u(.66,1.16),u(-20,19),u(-.44,.34))
 return V
def generate(e):
 r=np.random.default_rng(e['no']*31719+715)
 u=r.uniform; normal=r.normal
 p=np.array(e['origin']); L=e['length']; ref=e['v3'];R=e['R'];side=e['side']
 def base(s):
  # Acceleration around the shoulder, gradual release into the wake.
  a=e['theta']
  edge=1.78 if a<1.78 else a
  track=(edge-a)*R
  t=np.minimum(s,track)/max(1.,R)+a
  v=np.maximum(0,s-track)
  if R:
   x=-R*np.cos(t)+v
   y=side*R*np.sin(t)+side*(.22*v*np.exp(-v/66)-.16*v*smooth(v/155))
   xy=x[:,None]*D+y[:,None]*C+p[2]*Z
  else:xy=p+v[:,None]*D
  return xy,v
 # deliberately nonperiodic lengths, local side slip, inflected wake and roll
 s0=np.linspace(0,L,361); basep,v=base(s0); z0=e['rise']
 yaw=e['yaw']
 phi=u(0,6.28); co=u(45,114);turn=u(-.36,.36)
 slide=(v*yaw*np.exp(-v/169)+turn*v*smooth((v-24)/155)+np.sin(v/co*3.2+phi)*8*smooth(v/63))
 slide-={'拱肋':.018055,'塔腰':-.114618,'塔冠':-.052316,'承台':-.08141}[e['part']]*v
 fall= z0*(1-np.exp(-s0/39)) + u(-.29,.20)*v*smooth(v/106)+np.sin(s0/u(18,36)+phi)*6*smooth(s0/54)
 if e['part']=='拱肋' and p[1]>0:
  above=1 if p[2]>arch(p[0]) else -1
  k=1.-smooth((v-p[1]-49)/54)
  fall+=k*(arch(basep[:,0]+slide*C[0])-arch(p[0])+above*3.5*smooth(s0/12))
  fall=above*np.maximum(above*fall,k*(above*(arch(basep[:,0]+slide*C[0])-arch(p[0]))+3*smooth(s0/10))-100*(1-k))
 center=basep+slide[:,None]*C+fall[:,None]*Z
 arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(center,axis=0),axis=1))]
 e['arc']=round(arc[-1],2);e['end']=center[-1].round(4).tolist()
 out=[];faces=[];offset=0
 num= int(r.integers(2,5)); phase=u(1,290)
 for branch in range(num):
  bphase=phase+branch*u(1.,3.2); f=u(.64,1.1) if branch else 1.
  split=u(.06,.55)*L; by=u(-.46,.46) if branch else 0.; bz=u(-.34,.34) if branch else 0.
  bend=u(-8,8); climb=u(-6,6);stret=u(.82,1.47)
  # Spray halo, long opaque fibres, torn wisps and fine needles.
  for layer,(cnt,w0,w1,op,range_y,range_z) in enumerate([(4,6.,15.,.061,5.3,3.95),(6,1.18,4.25,.17,3.55,2.37),(9,.38,1.03,.25,4.8,3.12),(4,.16,.48,.29,7.4,4.25)]):
   for i in range(cnt):
    length=arc[-1]*f*u(.55,1.10)
    if i==0:length=arc[-1]*f
    start=u(0,.36)*length if i>=2 else u(0,.085)*length
    n=max(17,round((length-start)/2.6))
    s=np.linspace(start,length,n);a=s/length
    def interp(arr):return np.interp(s,arc,arr)
    spine=np.array([interp(q) for q in center.T]).T
    v1=interp(v);s1=interp(s0);x=np.maximum(0,v1-split)*smooth((v1-split)/42)
    amp=smooth(s1/53); sh=smooth(s1/96)
    rough=u(.09,.45); q=u(-6,6);w=u(w0,w1)
    sy=(normal(0,range_y)+bend)*(.52+sh)+by*x+amp*(np.sin(s*.059+bphase)*2.74+np.sin(s*.15+q)*rough)
    sz=(normal(0,range_z)+climb)*(.41+sh)+bz*x+amp*(np.cos(s*.074+bphase)*2.8+np.cos(s*.108+q)*rough*3.)
    centerline=spine+sy[:,None]*C+sz[:,None]*Z
    T=np.gradient(centerline,axis=0);T/=np.maximum(1.e-6,np.linalg.norm(T,axis=1,keepdims=True))
    sidevec=np.cross(Z,T);sidevec/=np.maximum(1.e-6,np.linalg.norm(sidevec,axis=1,keepdims=True))
    up=np.cross(T,sidevec)
    rot=u(-3.14,3.14)+.47*np.sin(.044*s+q)+u(-.008,.008)*s
    shift=(np.cos(rot)[:,None]*sidevec+np.sin(rot)[:,None]*up)*(w*(.47+.65*sh)*(.96+.16*np.cos(.082*s+q)) )[:,None]
    cloud=np.stack((centerline-shift,centerline+shift),1).reshape(-1,3)-p
    strength=op*({"塔腰":1.17,"塔冠":.86,"承台":1.05,"拱肋":1.0}[e["part"]])*u(.72,1.5)*e['gain']*1.36/num**.56
    density=strength*smooth((s-start)/min(13.,length*.22))*smooth((length-s)/(length*u(.24,.68)))*(.95+.23*np.sin(s*.14+q))
    # Component scale is the V3 transit rate; all three widths use the same advected clock.
    attrs=np.stack([s, np.full(n,ref), np.full(n,phase),np.full(n,bphase),np.full(n,q),np.full(n,stret),amp,density,np.full(n,layer),s1],1)
    out.append(np.column_stack([cloud,attrs.repeat(2,0),np.tile([-1.,1.],n)]))
    faces.append(np.array([0,1,3,2])[None,:]+(offset+2*np.arange(n-1))[:,None])
    offset+=n*2
 return np.vstack(out).astype('f'),np.vstack(faces).astype('i')
if __name__=='__main__':
 es=seeds();vs=0
 for e in es:
  a,f=generate(e);vs+=len(a)
 print(len(es),vs,'verts')
 print('directions',[(p,np.round(np.mean([np.array(e['end'])-e['origin'] for e in es if e['part']==p],0),1))for p in sorted(set(e['part']for e in es))])
 (P/'seeds.json').write_text(json.dumps(es,ensure_ascii=False,indent=1),encoding='utf8')

