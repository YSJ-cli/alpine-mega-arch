from pathlib import Path
import numpy as np, cv2,json
from prepare import attr
r=Path(__file__).parent; a=r.parent/'山体07';cv2.setNumThreads(3)
def smooth(x,lo,hi):
 t=np.clip((x-lo)/(hi-lo),0,1);return t*t*(3-2*t)
def blur(x,s):return cv2.GaussianBlur(x,(0,0),s)
def smap(d,x,y):return cv2.remap(d,x.astype('f'),y.astype('f'),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT_101)
g=np.load(r/'near_data.npz');x,y,z=g['xyz'].transpose(2,0,1);s=g['snow'];v=1-smooth(np.hypot((x+1590)/270,(y+624)/282),.56,1);v*=smooth(np.hypot(x+1233,y+653),120,193)*(1-smooth(x,-1428,-1320))*smooth(z,42,126)
up=smooth(z,88,315);boost=v*(.046+.132*up)*smooth(s,.01,.28)
sadj=np.clip(s+boost+v*.16*(blur(s,2.1)-s),0,1).astype('f');diff=sadj-s;changed=np.abs(diff)>1e-6
print('HIGH',changed.sum(),'bbox',g['xyz'][changed].min(0),g['xyz'][changed].max(0),'boost',np.percentile(diff[changed],[25,50,95,100]));assert not changed[x>=-1320].any();assert not changed[((x+1233)**2+(y+653)**2)<110**2].any();np.save(r/'high09.npy',sadj)
x,y=np.meshgrid(np.linspace(-2200,-1510,921,dtype='f'),np.linspace(-1110,-445,888,dtype='f'));xx=x+1848;yy=y+749
u=.936*xx-.352*yy;v=.352*xx+.936*yy
h=np.load(a/'alps.npy',mmap_mode='r');src=h[980:2310,960:2460].copy();coarse=blur(src,16.);mid=blur(src,2.4);rel=mid-coarse;fine=src-mid
U=746+1.74*u-.47*v;V=684+.47*u+1.74*v
ribs=smap(rel,U,V);crumb=smap(fine,U,V);ledge=smap(rel,580-.92*u-1.4*v,644+1.4*u-.92*v)
wiggle=3.5*np.sin(.047*u)+5.8*np.sin(.023*u+.7)+.15*ledge
crest=131.+12*np.cos((u+25)*.025)+8*np.sin(.058*(u+9))-0.00118*(u+29)**2+9*np.cos(.013*(u-34))
wall=crest-1.03*np.sqrt((v-wiggle)**2+7.)-.23*(v-wiggle)
spur=116-.61*abs(u+.37*v+75+wiggle)-.46*abs(v+64)-.0019*(v+45)**2
spur2=125-.79*abs(u+.62*v-34+wiggle)-.51*abs(v+39)-.0033*(v+41)**2
spur3=122-.61*abs(u-.74*v-113+wiggle)-.84*abs(v-6)-.0041*(v-2)**2
back=99.-.41*abs(u+37)-.82*abs(v-73+.28*u+wiggle)
Z=np.maximum.reduce([wall,spur,spur2,spur3,back]);Z=blur(Z,1.38)
Z+=.39*ribs+.218*ledge+.46*crumb+.25*smap(fine,800-.75*u+2.36*v,635-2.36*u-.75*v)
Z-=.8*np.maximum(0.,np.abs(u)-177)+.87*np.maximum(0.,np.abs(v)-132)
Z=blur(Z,.7);Z=np.minimum(Z,170);edg=smooth(np.minimum.reduce([x+2200,-1510-x,y+1110,-445-y]),0,66);Z=edg*Z-(1-edg)*485
G=np.stack([x,y,Z],2).astype('f');s,o=attr(G);floor=smooth(Z,34,159)
s=np.clip(s*.665+.044+.065*floor-.07*np.tanh(ribs*.091),0,1);s=.76*s+.24*blur(s,1.85)
o=np.clip(.95*o+.05,.60,1.13)
np.savez(r/'low09.npz',xyz=G,snow=s.astype('f'),ao=o.astype('f'))
flight=np.load(a/'flight.npy');highest=Z.max();clearance=flight[:,2].min()-highest;print('LOW',G.shape,'top',highest,'conservative clearance',clearance,'cover',np.percentile(s[Z>75],[10,25,50,75,90]));fc=flight[(flight[:,0]>=x.min()-25)&(flight[:,0]<=x.max()+25)&(flight[:,1]>=y.min()-25)&(flight[:,1]<=y.max()+25)];print("at ridge",len(fc),fc[:,2].min()-highest);assert clearance>175 and fc[:,2].min()-highest>220 and max(Z[0].max(),Z[-1].max(),Z[:,0].max(),Z[:,-1].max())< -420
p,d,a,b=np.load(r/'view313.npy');xs,ys=np.meshgrid(np.linspace(0,.4,65),np.linspace(.48,1,27));D=d+a*xs[:,:,None]+b*ys[:,:,None];hit=np.zeros(xs.shape,'f');rock=hit.copy()
for z in np.linspace(174,0,175):
 co=p+(z-p[2])/D[:,:,2,None]*D;mx=(co[:,:,0]+2200)/.75;my=(co[:,:,1]+1110)*887/665;f=(hit==0)&(smap(Z,mx,my)>z)&(mx>0)&(my>0)&(mx<920)&(my<887);hit[f]=z;rock[f]=smap(s,mx,my)[f]
for y1,m,t in zip(ys[:,0],hit,rock):print(round(y1,2),''.join(' ' if k<58 else ('.' if k<83 else ('#' if s1<.37 else 'S')) for k,s1 in zip(m,t)))
ro=(xs>=.04)&(xs<=.233)&(ys>=.71)&(ys<.94);print('LOW >75m',np.mean(hit[ro]>75),'snow',np.mean(rock[ro]>.38))
