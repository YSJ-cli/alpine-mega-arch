"""Build one world-space XY grid. Detail from swissALTI3D 2025, © swisstopo."""
from pathlib import Path
import numpy as np
import cv2

cv2.setNumThreads(2)
root=Path(__file__).resolve().parent
src=root.parents[1]/'山体07'
g=np.load(src/'xyz.npy',mmap_mode='r')
assert g.shape==(1007,1007,3) and np.all(g[0,:,0]==g[:,0,1])
ax=g[0,:,0]

def subdiv(ranges):
    mid=(ax[1:]+ax[:-1])*.5
    count=np.ones(len(mid),dtype='i')
    for lo,hi,n in ranges: count[(mid>=lo)&(mid<hi)]=n
    keep=np.r_[0,np.cumsum(count)]
    t=np.interp(np.arange(keep[-1]+1),keep,np.arange(len(ax)))
    v=np.interp(t,np.arange(len(ax)),ax).astype('f')
    assert (np.diff(v)>0).all() and (v[keep]==ax).all()
    return v,keep

xx,ix=subdiv([(-3200,-450,2),(1050,4800,2)])
yy,iy=subdiv([(-2210,-1370,2),(95,2250,2),(2250,3500,4)])
# Linear subdivision keeps the original unmodified edges and control points exact.
def expand(z,k):
    b=np.empty((len(z),k[-1]+1),'f'); b[:,k]=z
    for n in (2,4):
        j=np.where(np.diff(k)==n)[0]
        for i in range(1,n): b[:,k[j]+i]=z[:,j]*(1-i/n)+z[:,j+1]*(i/n)
    return b
base=expand(expand(g[:,:,2],ix).T,iy).T.copy()
print('Shape',base.shape,base.size,flush=True)
assert 1800000<=base.size<=2300000

def ramp(t):
    t=np.clip(t,0,1);return t*t*(3-2*t)

def blur(z,s):return cv2.GaussianBlur(z,(0,0),s)
# A pyramid of measured ridges. Remove the regional slope before transferring
# relief, keeping both the base skyline and the existing valley drainage.
dem=np.load(src/'alps.npy',mmap_mode='r')
d4=cv2.resize(dem,(1750,1500),interpolation=cv2.INTER_AREA)
d16=cv2.resize(d4,(437,375),interpolation=cv2.INTER_AREA)
low=cv2.resize(blur(d16,5.6),(1750,1500),interpolation=cv2.INTER_CUBIC)
mid=blur(d4,4.5)
fine=blur(d4,.68)-mid
broad=mid-low
del low,mid,d16,d4

def sample(h,u,v):return cv2.remap(h,u,v,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
# World summit, horizontal radii, DEM source in 2m cells, angle, xy scale, strength.
# Summit-normal directions face SW along the incoming view, then turn west
# around the far side of the bridge. Cosine-like falloffs avoid rectangular seams.
patches=[
 (-1580,1015,830,950,1718,1686,-37,.55,1.0),
 (-1970,1990,1000,940,2825,890,-14,.71,.94),
 (-924,1715,700,870,2360,1330,-42,.56,.93),
 (-798,2220,820,850,1470,2690,-28,.76,1.0),
 (-385,2752,1200,1150,1718,1686,-48,.97,1.06),
 (990,3048,1440,1300,1470,2690,-12,1.13,.96),
 (535,1760,1150,950,1718,1686,-66,.70,.87),
 (2030,2368,1050,1200,2600,1180,10,1.04,.99),
 (2150,-370,980,1410,1752,1605,-91,.73,.91),
 (1734,-1547,1040,1090,1450,2670,-102,.71,.95),
 (3280,630,1640,1810,1650,1780,-106,1.22,.87),
 (4270,-1750,1770,1760,1718,1686,-84,1.45,1.02),
 (5250,2525,1800,1750,1460,2690,-75,1.38,.91),
 (-2860,-152,1150,980,1724,1677,102,1.02,.86),
 (-2850,3950,1920,1430,1620,1730,10,1.5,.89),
 (20,4760,1840,1670,2320,1285,-49,1.5,.94),
 (3630,4200,1660,1500,1750,1650,-23,1.49,.87),
]
acc=np.zeros_like(base); weights=acc.copy()
for x0,y0,rx,ry,u0,v0,ang,s,gain in patches:
    i,j=np.searchsorted(xx,[x0-rx,x0+rx]);k,l=np.searchsorted(yy,[y0-ry,y0+ry]); sl=np.s_[k:l,i:j]
    x=xx[None,i:j]-x0;y=yy[k:l,None]-y0
    w=ramp((1-(x/rx)**2-(y/ry)**2)/.83)
    C,S=np.cos(np.deg2rad(ang)).item(),np.sin(np.deg2rad(ang)).item()
    u=(C*x-S*y)/(4*s)+u0*.5-.25; v=(S*x+C*y)/(4*s)+v0*.5-.25
    # Fade at survey margins. Suppress aliased fine relief on coarse cells.
    w*=ramp(np.minimum(np.minimum(u,1749-u),np.minimum(v,1499-v))/66)
    step=np.maximum(np.gradient(xx)[None,i:j],np.gradient(yy)[k:l,None])
    relief=sample(broad,u,v)*.84+sample(fine,u,v)*(1.20-.80*ramp((step/s-6)/16))
    acc[sl]+=w*(gain*s*79)*np.tanh(relief/79)
    weights[sl]+=w
acc/=np.maximum(1,weights)
del weights,fine,broad
# Suppress lone spikes in the old surface and bring out continuous crests.
# Only affect the detail region, never the protected bridge and aircraft strip.
x=xx[None,:];y=yy[:,None];flight=np.load(src/'flight.npy');camp=np.load(src/'traverse.npy',mmap_mode='r')
bridge=ramp(np.maximum((abs(x)-1100)/420,(abs(y)-870)/420))
path_y=np.interp(xx,flight[:,0],flight[:,1]).astype('f')[None,:]
dx=np.maximum(np.maximum(flight[0,0]-x,x-flight[-1,0]),0).astype('f')
path=ramp((np.hypot(dx,y-path_y)-300)/370)
x1,y1=camp[:,:,:2].min((0,1));x2,y2=camp[:,:,:2].max((0,1))
protect=ramp((np.maximum(np.maximum(x1-x,x-x2),np.maximum(y1-y,y-y2))-55)/300)*bridge*path
protect*=ramp((6250-np.maximum(abs(x),abs(y)))/1180)*ramp((base+250)/350)
protect*=ramp((np.maximum(x*.66,y)-130)/750)+ramp((-x-2250)/650)*ramp((130-np.maximum(x*.66,y))/750)
del bridge,path
smooth=blur(base,1.04); local=blur(base,5.1)
# Limit old isolated apexes against the second-highest neighbouring sample.
ring=np.ones((3,3),'uint8');ring[1,1]=0
step=np.maximum(np.gradient(xx)[None,:],np.gradient(yy)[:,None])
def trim(z):
    return np.minimum(np.maximum(z,cv2.erode(z,ring)-step*.45),cv2.dilate(z,ring)+step*.45)
core=.65*trim(base)+.35*smooth
crest=core-local
shape=core+9*np.tanh(crest/41)+acc*(.50+.50*ramp((base+100)/410))
shape=trim(.81*shape+.19*blur(shape,.78))
z=base+protect*(shape-base)
xyz=np.empty((*base.shape,3),'f');xyz[:,:,0]=x;xyz[:,:,1]=y;xyz[:,:,2]=z
assert np.isfinite(xyz).all() and xyz.flags.c_contiguous
for edge in (np.s_[0,:],np.s_[-1,:],np.s_[:,0],np.s_[:,-1]):
    assert np.array_equal(z[edge],base[edge])
assert np.array_equal(xyz[iy[:,None],ix[None,:],:2],g[:,:,:2])
for points in (flight, np.array([[-1233.16235,-652.89471,407.81418]])):
    m=np.searchsorted(xx,points[:,0]);n=np.searchsorted(yy,points[:,1]);
    for k in (-1,0):
        for j in (-1,0):assert np.all(protect[n+k,m+j]==0)
assert not np.any(protect[np.ix_(abs(yy)<=870,abs(xx)<=1100)])
change=np.abs(z-base); stats=np.percentile(change[change>0],[50,95,100]);print('changed',np.count_nonzero(change),'abs delta',stats,flush=True)
for a,b in [(-1580,1015),(-385,2752),(990,3048),(1734,-1547),(-798,2220)]:
    sl=np.ix_(abs(yy-b)<180,abs(xx-a)<180);print(a,b,base[sl].max(),z[sl].max(),change[sl].mean())
np.savez(root/'far.tmp.npz',xyz=xyz)
with np.load(root/'far.tmp.npz',allow_pickle=False) as f:
    assert f.files==['xyz'] and np.array_equal(f['xyz'],xyz)
(root/'far.tmp.npz').replace(root/'far.npz')
h,w=z.shape
note=f'''# READY · Snow range  /  42 km

far.npz 已可合并，唯一键 xyz，世界坐标 float32，C 连续，形状 ({h}, {w}, 3)，共 {h*w:,} 顶点、{(h-1)*(w-1):,} 四边形。沿列 +X、沿行 +Y，面序 [i, i+1, i+1+W, i+W]，法线 +Z。原对象位置为原点。请保留原切镜显隐，02 仍使用联合 07 北壁。

保留 ±21000 m 外框及全部原始 XY 采样点。重点加密北偏西主峰、北侧远山与东侧群峰，叠加 © swisstopo 2025 swissALTI3D 艾格峰区域的多尺度高程差。新增细节在山脚与原网格边缘渐退。变化点的高程绝对差中位数 {stats[0]:.2f} m，95 分位 {stats[1]:.2f} m，最大 {stats[2]:.2f} m。

已回读核对数据及四边界、坐标单调、有限性。桥区、Traverse 包围范围、人物及 360 个航线采样点周围保留原高程插值。仅网格，无材质，无渲染。脚本可由 python -B make.py 重建。
'''
(root/'READY.tmp').write_text(note,encoding='utf8');(root/'READY.tmp').replace(root/'READY.md')
print(note)
