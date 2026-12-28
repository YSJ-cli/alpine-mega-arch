"""离线复算工程时间线与几何。只读取同工作根下的独立生产副本。"""
import csv,sys,math,os
from pathlib import Path
sys.dont_write_bytecode=True
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from extract import *
from test_patch import validate
from scipy.spatial.transform import Rotation
HERE=Path(__file__).resolve().parent
FRAMES=(78,211,474,640,723,855,1002,1130,1249,1356,1498,1632,1868)
START=(1,181,241,601,691,781,931,1081,1180,1319,1393,1579,1633)
GROUP=('地面','建筑','车辆','飞机')
PATTERNS=(
    r'ground|snow|terrain|asphalt|tarmac|runway|road|pavement|concrete|floor|[._ ]ice|landscape|地面|路面|公路|路基|雪地|积雪|机场道|跑道|雪原|地形|山体|冰面',
    r'build|bld|architec|facade|wall|roof|hall|house|tower|window|warehouse|infrastr|hangar|terminal|foundat|factory|dorm|station|基地|场站|塔台|建筑|仓库|窗|站房|外墙|玻璃|办公楼|厂房|楼体|门洞|钢架|机库|围墙|屋顶|大楼|廊桥|厂区',
    r'truck|convoy|lorry|vehicle|motorcar|sedan|suv|wheel|tyre|tire|trail(er)?|car[._ ]|van[._ ]|车队|卡车|货车|汽车|车头|车厢|车体|车辆|轮胎|越野|运输车|车身|车轮|车灯|驾驶室|皮卡',
    r'aircraft|airframe|airplane|airliner|aeroplane|boeing|jet[._ ]|fuselage|turbine|wingtip|airbus|cockpit|nacelle|飞机|机身|机翼|机舱|机尾|客机|货机|飞行器|起落架|发动机|襟翼|航机|翼尖|驾驶舱|尾翼')
def writecsv(name,header,rows):
    with (HERE/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
def fmt(v,n=6):return '，'.join(f'{x:.{n}f}' for x in v)
def intr(cam):
    loc,q,lens,sx,sy,fit,dx,dy=cam
    assert fit in (0,1,2)
    span=sx if fit!=2 else sy*16/9
    return np.asarray(loc),Rotation.from_quat(q,scalar_first=True).as_matrix(),lens/span,.5-dx*(9/16 if fit==2 else 1),.5+dy*(1 if fit==2 else 16/9)
def proj(c,v):
    _,R,k,cx,cy=c
    x,y,z=v@R
    dep=-z
    if dep<=1e-8:return '后方',None,dep
    uv=np.array([cx+k*x/dep,cy-k*y/dep*16/9])
    return ('画内' if np.all((uv>=0)&(uv<=1)) else '画外'),uv,dep
def unproj(c,u):
    _,R,k,cx,cy=c
    d=R@np.array([(u[0]-cx)/k,(cy-u[1])*9/(16*k),-1.])
    return d/np.linalg.norm(d)
def uvtext(p):
    label,u,d=p
    return label if u is None else label+' '+fmt(u,5)
def shot_data(db,s):
    ms=db.markers()
    assert tuple(f for f,o in ms)==START and db.types['Scene'][0]['r']['efra']==2082
    assert re.search(r'(?<!\d)0?9(?!\d)',ms[10][1].name)
    assert ms[10][0]==1393 and ms[11][0]-1==1578 and FRAMES[10]==1498
    # 只读解析基础关键帧，不使用渲染数据。每个机位逐帧重建一次。
    cams={}
    result=[]
    samples_out=[]
    reflected=s*np.array([1.,1.,-1.])
    shadow=-s/s[2]
    shadow[2]=0.
    max_err=0.
    direct_cnt=0
    for i,(start,cam) in enumerate(ms):
        end=START[i+1]-1 if i<12 else 2082
        counts=Counter()
        for f in range(start,end+1):
            raw=db.camera(f)
            c=intr(raw)
            ds=proj(c,s)
            rs=proj(c,reflected)
            for p,d in [(ds,s),(rs,reflected)]:
                if p[1] is not None:max_err=max(max_err,np.linalg.norm(unproj(c,p[1])-d))
            counts[ds[0]]+=1
            direct_cnt+=ds[0]=='画内'
            # 相机主点前方十个场景单位，过该点作水平面，用于方向比较。
            p=-10*c[1][:,2]
            a=proj(c,p)[1]
            b=proj(c,p+shadow)[1]
            shift=(b-a)*[1024,576] if b is not None else None
            result.append([i+1,f,fmt(c[0],4),fmt(raw[1],8),round(raw[2],6),round(raw[3],5),
                           round(raw[6],6),round(raw[7],6),round(ds[2],7),uvtext(ds),uvtext(rs),fmt(shift,2) if shift is not None else '端点在后方'])
            if f==FRAMES[i]:
                cams[f]=c
                row=result[-1].copy()
                row.extend([start,end])
        samples_out.append(row+[counts['画内'],counts['画外'],counts['后方']])
    assert max_err<1e-8 and len(result)==2082 and len(cams)==13
    assert samples_out[10][9].startswith('画内')
    cols=['切镜顺位','主帧','机位世界位置','旋转四元数标量在前','焦距毫米','传感器宽毫米','横移轴','纵移轴','朝向深度','太阳横纵','水平镜像横纵','标准投影阴影增量像素']
    writecsv('逐帧投影.csv',cols,result)
    writecsv('逐镜复测.csv',cols+['始帧','终帧','太阳画内帧数','太阳画外帧数','太阳后方帧数'],samples_out)
    return cams,samples_out,max_err,shadow
def categories(db):
    groups=defaultdict(list)
    for g in db.types['Collection']:
        for x in g.chain('gobject'):
            if x.get('ob'):groups[x.link('ob')].append(g)
    objs=[]
    attr=[]
    masks=Counter()
    for o in db.types['Object']:
        if o['type']!=1 or o['data'] not in db.geom or o['restrictflag']&4:continue
        if item(o.link('data'),6)==0:continue
        if not groups[o] or all(g['flag']&8 for g in groups[o]):continue
        text=[o.name,o.link('data').name]
        par=o
        while par:
            text += [par.name]+[g.name for g in groups[par]]
            par=par.link('parent') if par['parent'] else None
        st=' '.join(text)
        label=next((i for i in [3,2,1,0] if re.search(PATTERNS[i],st,re.I)),-1)
        objs.append(o);attr.append(label)
        masks[label]+=1
    return objs,np.array(attr),masks
def bounds(db,objs,frame,prev):
    mats=[]
    prev0,static=prev
    cache=prev0.copy()
    for o in objs:
        mats.append(matrix(o,frame,cache))
    if not prev0:
        for o in cache:
            p=o
            while p:
                if p['adt']:break
                p=p.link('parent') if p['parent'] else None
            if p is None:prev0[o]=cache[o]
    mats=np.array(mats)
    local=np.array([db.geom[o['data']] for o in objs],float)
    cen=np.einsum('ijk,ik->ij',mats[:,:3,:3],local.mean(1))+mats[:,:3,3]
    rad=np.einsum('ijk,ik->ij',abs(mats[:,:3,:3]),(local[:,1]-local[:,0])*.5)
    assert np.isfinite(cen).all() and np.isfinite(rad).all()
    return cen,rad,mats
def boxray(a,b,origin,ray,dist=np.inf,ignore=None):
    u=(a-origin)/np.where(np.abs(ray)>1e-10,ray,1e-10)
    v=(b-origin)/np.where(np.abs(ray)>1e-10,ray,1e-10)
    front=np.minimum(u,v).max(1)
    back=np.maximum(u,v).min(1)
    mask=(back>=np.maximum(front,.003))&(front<dist)&(front>.003)
    if ignore is not None:mask[ignore]=False
    return np.flatnonzero(mask)
def site(db,cams,s):
    objs,labels,masks=categories(db)
    rows=[]
    sunrays=[]
    prev=({},None)
    reflected=s*np.array([1.,1.,-1.])
    for i,(f,c) in enumerate(cams.items()):
        cen,rad,mats=bounds(db,objs,f,prev)
        lo,hi=cen-rad,cen+rad
        loc,R,k,cx,cy=c
        d=cen-loc
        local=d@R
        dep=-local[:,2]
        extent=rad@abs(R)
        z=dep+extent[:,2]
        mask=(z>0)&(local[:,0]-extent[:,0]<z*(1-cx)/k)&(local[:,0]+extent[:,0]>-z*cx/k)&(local[:,1]-extent[:,1]<z*cy*9/(16*k))&(local[:,1]+extent[:,1]>-z*(1-cy)*9/(16*k))
        sunrays.append([i+1,f,raytest(db,objs,mats,lo,hi,loc,s),raytest(db,objs,mats,lo,hi,loc,reflected)])
        for idx,word in enumerate(GROUP):
            cand=np.flatnonzero((labels==idx)&mask)
            rank=cand[np.argsort(np.linalg.norm(d[cand],axis=1))]
            points=[]
            for n in rank[:80]:
                mesh=objs[n]['data']
                pts=db.points[mesh]@mats[n,:3,:3].T+mats[n,:3,3]
                p=(pts-loc)@R
                depth=-p[:,2]
                uv=p[:,:2]*[k,-k*16/9]/np.maximum(depth[:,None],1.e-9)+[cx,cy]
                ok=(depth>0)&np.all((uv>=0)&(uv<=1),axis=1)
                if not np.any(ok):continue
                j=np.flatnonzero(ok)[np.argmin(np.linalg.norm(pts[ok]-loc,axis=1))]
                points.append((n,pts[j]))
                if len(points)>=8:break
            shadowed,blocked=0,0
            best=None
            for n,pt in points:
                vec=pt-loc
                distance=np.linalg.norm(vec)
                if distance<.003:continue
                ray=vec/distance
                sun_hit=boxray(lo,hi,pt+s*.005,s,ignore=n)
                view_hit=boxray(lo,hi,loc,ray,distance-.003,n)
                shadowed+=int(bool(len(sun_hit)))
                blocked+=int(bool(len(view_hit)))
                if best is None or (len(view_hit),len(sun_hit))<best[0]:
                    # 若该点是一面镜子，要看到太阳所需的法向。
                    normal=s-ray
                    if np.linalg.norm(normal)<1e-9:continue
                    normal/=np.linalg.norm(normal)
                    assert np.linalg.norm(ray-2*normal*np.dot(normal,ray)-s)<1e-7
                    best=((len(view_hit),len(sun_hit)),pt,normal)
            face=['无','无']
            if best:
                x=best[1]
                towards=loc-x
                norm=np.linalg.norm(towards)
                face=[raytest(db,objs,mats,lo,hi,x,towards/norm,norm),raytest(db,objs,mats,lo,hi,x,s)]
            rows.append([i+1,f,word,masks[idx],len(cand),len(points),blocked,shadowed,
                         fmt(best[1],4) if best else '无画内采样点',fmt(best[2],6) if best else '无',
                         fmt(best[0],0) if best else '无',*face])
    writecsv('遮挡筛查.csv',['切镜顺位','主帧','类别','归类网格数','视锥候选数','画内顶点样本数','视线疑似遮挡数','日光疑似遮挡数','代表点世界坐标','所需镜面法向','代表点视线与日光相交盒数','点到相机基础面','点到太阳基础面'],rows)
    writecsv('中心射线.csv',['切镜顺位','主帧','相机向太阳基础面','相机向水平倒影基础面'],sunrays)
    return masks,rows

def triangles(db,ref):
    detail=db.surface.get(ref)
    if item(db.mem[ref],6)==0:return np.empty((0,3,3))
    if detail is None or any(x is None for x in detail):return None
    v,vi,offset=detail
    if len(offset)<2 or offset[0]!=0 or offset[-1]!=len(vi):return None
    if not len(vi) or vi.min()<0 or vi.max()>=len(v):return None
    size=np.diff(offset)
    if np.any(size<3):return None
    if np.all(size==3):return v[vi.reshape(-1,3)]
    # 按原多边形顺序作扇形剖分，凹多边形及修改器需在求值场景再检。
    lengths=size-2
    first=np.repeat(offset[:-1],lengths)
    nxt=np.arange(len(first))+2*np.repeat(np.arange(len(lengths)),lengths)+1
    return v[np.stack([vi[first],vi[nxt],vi[nxt+1]],axis=1)]
def triangle_hit(tris,o,d,limit):
    # 双面求交，局部光线不归一，距离参数保持世界单位。
    if tris is None:return None
    if not len(tris):return False
    for start in range(0,len(tris),40000):
        t=tris[start:start+40000]
        a=t[:,0]
        b=t[:,1]-a
        c=t[:,2]-a
        p=np.cross(d,c)
        det=np.einsum('ij,ij->i',b,p)
        inv=np.divide(1.,det,out=np.zeros_like(det),where=np.abs(det)>1.e-11)
        s=o-a
        u=np.einsum('ij,ij->i',s,p)*inv
        q=np.cross(s,b)
        v=(q@d)*inv
        r=np.einsum('ij,ij->i',c,q)*inv
        if np.any((u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7)&(r>.01)&(r<limit-.01)):return True
    return False
def raytest(db,objs,mats,lo,hi,origin,ray,limit=np.inf):
    inv=1/np.where(np.abs(ray)>1.e-10,ray,1.e-10)
    u=(lo-origin)*inv
    v=(hi-origin)*inv
    t0=np.minimum(u,v).max(axis=1)
    t1=np.maximum(u,v).min(axis=1)
    cand=np.flatnonzero((t1>=np.maximum(t0,0.))&(t0<limit)&(t1>.01))
    uncertain=0
    for n in cand[np.argsort(np.maximum(t0[cand],0))]:
        mat=mats[n]
        if abs(np.linalg.det(mat[:3,:3]))<1.e-12:continue
        mi=np.linalg.inv(mat)
        o=mi[:3,:3]@origin+mi[:3,3]
        d=mi[:3,:3]@ray
        t=triangles(db,objs[n]['data'])
        hit=triangle_hit(t,o,d,limit)
        if hit is True:return '交面'
        if hit is None:uncertain+=1
    return '缺面待验' if uncertain else '未交面'
def selftest():
    tris=np.array([[[0.,0.,1.],[1.,0.,1.],[0.,1.,1.]]])
    d=np.array([0.,0.,1.])
    assert triangle_hit(tris,np.array([.2,.2,0]),d,2)
    assert not triangle_hit(tris,np.array([.85,.85,0]),d,2)
    assert not triangle_hit(tris,np.array([.2,.2,0]),d,.5)
    assert not triangle_hit(tris,np.array([.2,.2,0]),-d,2)
    assert triangle_hit(tris,np.array([.2,.2,2]),-d,2)

def run():
    priority()
    selftest()
    paths=[p for p in BASE.glob('*/*/*/*/*.blend') if 700000000<p.stat().st_size<990000000]
    if len(paths)!=1:raise RuntimeError('请在原工作根中复算，未找到唯一生产副本')
    db=ReadDB(paths[0])
    info=validate(db)
    s=np.array(info['世界方向'])
    cams,rows,err,shadow=shot_data(db,s)
    masks,geo=site(db,cams,s)
    assert len(geo)==52 and all(masks[i]>0 for i in range(4))
    assert all(len(r)==13 for r in geo)
    return info,db,rows,geo,masks,err
if __name__=='__main__':run()
