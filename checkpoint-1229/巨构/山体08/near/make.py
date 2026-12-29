"""S03 Traverse. Preserve the source knots, densify long intervals, change Z only."""
from pathlib import Path
import numpy as np
import cv2

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / '山体07'
HOOD = np.array([-1233.16235, -652.89471])
cv2.setNumThreads(1)


def smooth(v, a, b):
    f = np.clip((v-a)/(b-a),0,1)
    return f*f*(3-2*f)


def split(t, levels):
    # Keep each source knot, including the complete perimeter and the camp mesh.
    n = np.maximum(1,np.ceil(np.diff(t)/np.interp((t[1:]+t[:-1])*.5,*levels)).astype(int))
    old = np.r_[0,n.cumsum()]
    f = np.interp(np.arange(old[-1]+1),old,np.arange(len(t)))
    ii = np.minimum(f.astype(int),len(t)-2)
    return old, ii, (f-ii).astype('f')


def mix(a,b,t):
    return a*(1-t)+b*t


def build():
    p = np.load(SRC/'traverse.npy')
    assert p.shape == (440,478,3)
    p[:,:,2] += 95
    flight = np.load(SRC/'flight.npy')
    side = p[0,-1,:2].astype(float)-p[0,0,:2]
    side /= np.linalg.norm(side)
    along = np.array([-side[1],side[0]])
    tx,ty = (p[0,:,:2]-HOOD)@side, (p[:,0,:2]-HOOD)@along
    fx,fy = (flight[:,:2]-HOOD)@side, (flight[:,:2]-HOOD)@along
    # Closest approach and the visible headwall get the finer step.
    ox,i,wx = split(tx, ([-565,-420,-270,-125,-44,60,125,240,560], [3,1.85,1.18,.81,.65,.82,1.4,2.65,4.7]))
    oy,j,wy = split(ty, ([-480,-375,-275,-165,-60,65,130,240,430], [2.6,1.48,1.1,.86,.72,1.15,1.9,3.2,4.2]))
    x1 = mix(tx[i],tx[i+1],wx).astype('f')
    y1 = mix(ty[j],ty[j+1],wy).astype('f')
    h,w = len(y1),len(x1)
    print('size',h,w,h*w,flush=True)
    assert h*w <= 1200000
    src = mix(p[:,i],p[:,i+1],wx[None,:,None])
    out = np.empty((h,w,3),'f')
    dz = np.zeros((h,w),'f')
    assert (np.diff(fy[fy<440])>0).all()
    order = np.argsort(fy)
    cx = np.interp(y1,fy[order],fx[order]).astype('f')
    cz = np.interp(y1,fy[order],flight[order,2]).astype('f')
    table = np.random.default_rng(37143).normal(size=(384,384)).astype('f')
    def field(s,t,k):
        return cv2.remap(table,s+31.7*k+180,t+19.9*k+192,cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)

    for start in range(0,h,64):
        rows = slice(start,min(start+64,h))
        block = out[rows]
        block[:] = mix(src[j[rows]],src[j[rows]+1],wy[rows,None,None])
        x,y = x1[None,:],y1[rows,None]
        z = block[:,:,2]
        rim = np.minimum(np.minimum(x-x1[0],x1[-1]-x),np.minimum(y-y1[0],y1[-1]-y))
        # R21 bounds in world XY, survey camp and hard snow platform.
        X,Y = block[:,:,0]+1235.31372,block[:,:,1]+654.32281
        clear = np.maximum(np.maximum(-18.538-X,X-23.549),np.maximum(-20.248-Y,Y-23.549))
        radius = np.hypot(x,y)
        camp = smooth(clear,1.8,15)*smooth(radius,23,52)
        deck = smooth(np.abs(z-406),.38,4.9)
        camp *= mix(deck,1,smooth(radius,66,92))
        # No displacement in the 3-D flight tube. A gentle falloff below it
        # leaves room to cut the wall below the aircraft at the last instant.
        dist = np.hypot(x-cx[rows,None],z-cz[rows,None])
        mask = camp*smooth(dist,23,53)*smooth(rim,12,70)
        big = smooth(radius,38,154)
        head = smooth(-y,-60,128)*(1-.68*smooth(x,87,285))
        strength = (.21+.79*big)*(.54+.46*head)

        # Oblique drainage across the approaching face. The main divides
        # turn outward from the saddle and split into asymmetric subsidiary ribs.
        s = .835*x+.55*y
        t = .55*x-.835*y
        bend = field(s/72,t/94,1)
        fracture = field((s+.24*t)/17,(t-.24*s)/30,2)
        sw = s + 8.6*bend + 2.1*fracture + .73*field(s/6,t/12,3)
        tw = t + 9*field(s/60,t/61,4) + 1.7*fracture
        land = np.zeros_like(z)
        for pos,run,lean,span,amp in [(-429,91,.19,28,14),(-350,71,-.18,23,17),(-294,103,.17,19,13),(-223,64,-.10,32,21),(-147,37,.12,26,19),(-87,39,-.16,16,15),(-34,43,.21,24,16),(45,62,.04,24,11)]:
            u = tw-run
            v = (sw-pos-lean*u)/span
            spur = np.maximum(0,1-np.abs(v)*.79)**1.44
            trough = np.exp(-((v-1.07)/.49)**2)
            tongue = np.maximum(0,1-np.abs(v+.92-.005*u)*1.87)
            land += amp*(spur-.61*trough+.39*tongue)*smooth(u,-38,48)*(1-smooth(u,174,372))
        # Smaller incisions run off the same warped watersheds. Offset rock
        # ledges follow a dipping bed rather than equal screen-space bands.
        ribs = field((sw+.092*tw)/13,tw/39,5)
        cuts = field((sw-.17*tw)/6.9,tw/19,6)
        strata = field((s-.33*t)/22,(z+.32*s+2.3*fracture)/9.4,7)
        outcrop = smooth(strata+.39*ribs+.13*bend,-.72,.53)
        facet = field((sw+.24*t)/3.9,(tw-.24*s)/9,8)
        chips = field((s+.17*t)/2.25,(z+.29*s)/3.7,9)
        channels = 5.3*(.57-np.abs(ribs)) + 2.55*(.55-np.abs(cuts))
        rock = 3.45*(outcrop-.5) + (.41+.59*outcrop)*(.96*facet+.48*chips)
        delta = strength*(land+channels+rock+2.12*bend)
        # A separate, finer scale at the lip avoids metre-scale steps in close-up.
        lip = field((s+.19*t)/1.28,(t-.24*s)/3.1,10)
        delta += (1-big)*(.205*lip+.32*facet)
        bound = (.82+22*big)*(.68+.32*head)
        delta = mask*bound*np.tanh(delta/bound)
        # Keep existing sight lines to the explorer open under the nose.
        line = np.abs(x - np.maximum(0,-y)*.105)
        allow = smooth(line,9,36) + smooth(y,0,28)
        delta = np.minimum(delta,np.maximum(0,405.8-z)+np.minimum(1,allow)*bound)
        before = z.copy()
        z += delta
        dz[rows] = z-before
        assert np.all(dz[rows][(clear<=1.8)|(radius<=23)|(dist<=23)|(rim<=12)]==0)
    # Original knots on every edge remain bit-for-bit identical.
    original = out[oy[:,None],ox]
    assert np.array_equal(original[:,:,:2],p[:,:,:2])
    assert np.array_equal(original[[0,-1]],p[[0,-1]]) and np.array_equal(original[:,[0,-1]],p[:,[0,-1]])
    assert np.isfinite(out).all()
    for start in range(0,h-1,80):
        g = out[start:start+81,:,:2]
        a = np.diff(g,axis=1); b = np.diff(g,axis=0)
        for u in [a[:-1],a[1:]]:
            for v in [b[:,:-1],b[:,1:]]:
                assert (u[:,:,0]*v[:,:,1]-u[:,:,1]*v[:,:,0]>0).all()
    print('dz',np.percentile(dz,[0,5,50,95,100]),'points changed',np.count_nonzero(dz))
    tmp = HERE/'near.tmp.npz'
    np.savez(tmp,xyz=out)
    with np.load(tmp) as check:
        assert check.files==['xyz'] and np.array_equal(check['xyz'],out)
    tmp.replace(HERE/'near.npz')
    msg = f'''# READY · Traverse / wind cornice

可合并文件为同目录 near.npz。仅读取 xyz，float32，形状 ({h}, {w}, 3)，{h*w:,} 点，{(h-1)*(w-1):,} 四边面。已转世界坐标，Z 已加 95，挂在单位变换对象上。按 (i, i+1, i+1+W, i+W) 绕序，替换原 Traverse，保留 R21 和营地。无材质或额外属性。

沿原格子加密，横向和纵向步长可变。左前坡加入偏斜分支岩脊、冲蚀沟和倾斜岩阶。Z 实际改变量 {dz.min():.2f} 至 {dz.max():+.2f} 米。原边界节点完全一致。R21 世界包围框外扩 1.8 米、人物水平半径 23 米、航迹同纵向剖面半径 23 米及外缘 12 米均无位移。

已检查存档回读、数值有限、四角沿宽叉沿高朝上、保护区和边界。未加载主工程，未渲染。请总控合并后检查 313、420、474 帧。
'''
    (HERE/'READY.md').write_text(msg,encoding='utf8')
    print(msg)

if __name__=='__main__':
    build()
