"""专项九。只读解析五版分块场景，跳过媒体、图像和其他无关数据。"""
import os,sys,re,struct,json,ctypes,itertools
from pathlib import Path
from compression import zstd
import numpy as np
HERE=Path(__file__).resolve().parent
REVIEW=HERE.parents[1]
ROOT=REVIEW.parent
def light():
    if os.name=='nt':
        k=ctypes.windll.kernel32
        k.SetPriorityClass(-1,0x40)
        a,b=ctypes.c_size_t(),ctypes.c_size_t()
        if k.GetProcessAffinityMask(-1,ctypes.byref(a),ctypes.byref(b)):
            mask=a.value
            low=mask & -mask
            k.SetProcessAffinityMask(-1,ctypes.c_size_t(low|((mask-low)&-(mask-low))))
light()
def db(f):return json.loads(f.read_text(encoding='utf-8-sig'))
def pick():
    candidates=[f for f in ROOT.glob('*.blend') if 'snow' in f.name.lower()]
    src,=candidates
    return src
def blocks():
    with zstd.open(pick(),'rb') as f:
        assert f.read(17).startswith(b'BLENDER')
        while True:
            h=f.read(32)
            if not h:break
            code,idx,addr,size,count=struct.unpack('<4sIQQQ',h)
            code=code.rstrip(b'\0')
            if code==b'ENDB':break
            yield code,idx,addr,size,count,f

def skip(f,n):
    while n:
        b=f.read(min(n,1048576))
        if not b:raise EOFError()
        n-=len(b)
U=lambda x,i=0:struct.unpack_from('<Q',x,i)[0]
I=lambda x,i=0:struct.unpack_from('<i',x,i)[0]
S=lambda x,i=0:struct.unpack_from('<H',x,i)[0]
def string(b,i=0):return b[i:b.index(b'\0',i)].decode(errors='ignore')
def schema(b):
    assert b[:8]==b'SDNANAME'
    def strings(off):
        n=I(b,off);off+=4;arr=[]
        for _ in range(n):
            end=b.index(b'\0',off);arr.append(b[off:end].decode());off=end+1
        return arr,(off+3)&~3
    names,pos=strings(8)
    types,pos=strings(pos+4)
    lens=struct.unpack_from('<%dH'%len(types),b,pos+4)
    pos=(pos+4+len(types)*2+3)&~3
    assert b[pos:pos+4]==b'STRC'
    n=I(b,pos+4);pos+=8;table={}
    for j in range(n):
        t,m=struct.unpack_from('<HH',b,pos);pos+=4;fields={};offset=0
        for a in range(m):
            ti,ni=struct.unpack_from('<HH',b,pos);pos+=4
            raw=names[ni]
            size=8 if '*' in raw else lens[ti]
            for dim in re.findall(r'\[(\d+)\]',raw):size*=int(dim)
            fields[raw.split('[')[0].strip('()*')]=(offset,size,types[ti])
            offset+=size
        table[types[t]]=(fields,lens[t],j,offset)
    return table
def manifests():
    pages=[db(p) for p in REVIEW.glob('*.json') if 11500<p.stat().st_size<54000 and 'local' not in p.name.lower()]
    candidates=[v for d in pages if isinstance(d,dict) for v in d.values() if isinstance(v,dict) and len(v)==1 for v in v.values() if isinstance(v,dict) and set((1633,2082,1993)).issubset([w for w in v.values() if type(w)==int])]
    row,=candidates
    return list(row.values())
def directory():
    row=manifests()
    obs={}; cams={}; cols={};members={}; meshes={};last=False
    for c,i,a,n,ct,f in blocks():
        if c!=b'DATA':last=c==b'GR'
        if c in (b'OB',b'CA',b'GR',b'ME'):
            dest={b'OB':obs,b'CA':cams,b'GR':cols,b'ME':meshes}[c]
            dest[a]=f.read(n)
        elif c==b'DATA' and last and n in (24,32,40,48):
            members[a]=f.read(n)
        elif c==b'DNA1':
            table=schema(f.read(n));break
        else:skip(f,n)
    assert table['Object'][1]==1296 and table['Mesh'][1]==1960 and table['ID'][0]['name'][0]==40
    def nm(d):return string(d,42)
    def arr(d,off,n=3):return np.frombuffer(d,'<f4',n,off).astype(float).round(7).tolist()
    def follow(a):
        while a:
            d=members[a]; yield U(d,16);a=U(d)
    def sub(c):
        entry=cols[c]
        yield from follow(U(entry,416))
        for child in follow(U(entry,432)):yield from sub(child)
    names={nm(b):a for a,b in obs.items()}
    assert all(k in names for k in row[10:14])
    body,reference,pivot,eye=(names[k] for k in row[10:14])
    def report(a):
        d=obs[a];g=U(d,1160);m=U(d,560)
        res=dict(parent=nm(obs[U(d,496)]) if U(d,496) in obs else '',loc=arr(d,744),scale=arr(d,768),rot=arr(d,804),quat=arr(d,828,4),mode=S(d,1048),pinv=arr(d,892,16))
        if g:
            res.update(group=nm(cols[g]),off=arr(cols[g],492),children=[nm(obs[o]) for o in sub(g)])
        if m in cams:
            ca=cams[m]
            res.update(lens=arr(ca,436,1),clip=arr(ca,428,2),sens=arr(ca,448,4),dof=arr(ca,1768,2),flags=S(ca,1788),target=bool(U(ca,1696)))
        if m in meshes:
            me=meshes[m]
            res.update(mesh=nm(me),nv=I(me,432),nf=I(me,440),nl=I(me,444))
        return res
    main=[body,reference,pivot,eye]
    more=[a for a,b in obs.items() if U(b,496) in main or (re.search('canopy|windsh|windscreen',nm(b),re.I) and U(b,1160))]
    todo=set(main+more)
    for a in list(todo):
        g=U(obs[a],1160)
        if g:todo.update(sub(g))
    return [nm(obs[a]) for a in main],{nm(obs[a]):report(a) for a in obs if a in todo}

def geometry(objects):
    wanted={v['mesh'] for v in objects.values() if 'mesh' in v}
    meshes={};current=None;attr=None
    for c,i,a,n,ct,f in blocks():
        if c==b'ME':
            b=f.read(n);name=string(b,42);current=None;attr=None
            if name not in wanted:continue
            nv,nf,nl=I(b,432),I(b,440),I(b,444)
            if not nf:continue
            current=meshes[name]={'nv':nv,'nf':nf,'nl':nl}
            off=U(b,448)
        elif c==b'DATA' and current is not None:
            if a==off:
                assert n==(nf+1)*4
                current['offset']=np.frombuffer(f.read(n),'<i4')
            elif attr is not None:
                assert n==(nv*12 if attr=='position' else nl*4)
                current[attr]=np.frombuffer(f.read(n),'<f4' if attr=='position' else '<i4')
                attr=None
            elif n in (9,13):
                b=f.read(n)
                if b in (b'position\0',b'.corner_vert\0'):attr=string(b)
            else:skip(f,n)
        elif c==b'DNA1':break
        else:current=None;skip(f,n)
    return meshes
def transforms(o):
    from scipy.spatial.transform import Rotation
    if o['mode']==0:return Rotation.from_quat(np.roll(o['quat'],-1)).as_matrix()
    assert o['mode']==1
    return Rotation.from_euler('xyz',o['rot']).as_matrix()
def surface(o,m):
    assert np.allclose(o['pinv'],np.eye(4).ravel())
    p=m['position'].reshape(-1,3)*o['scale']@transforms(o).T+o['loc']
    a=m['offset'];ix=m['.corner_vert']
    assert a[0]==0 and a[-1]==len(ix) and len(p)==m['nv']
    fs=[]
    for delta in range(2,int(np.diff(a).max())+1):
        b=a[:-1][np.diff(a)>delta]
        fs.append(np.stack([ix[b],ix[b+delta-1],ix[b+delta]],axis=1))
    return p,np.concatenate(fs)
def subset(main,objects):
    mesh=geometry(objects)
    stats=[];verts=[];faces=[];owner=[];base=0
    for j,(k,v) in enumerate(objects.items()):
        if v.get('mesh') not in mesh:continue
        p,fs=surface(v,mesh[v['mesh']])
        lo=p.min(0);hi=p.max(0)
        if hi[0]<3.6 or lo[0]>12 or hi[2]<.05 or lo[2]>4 or lo[1]>3 or hi[1]<-3:continue
        verts.append(p);faces.append(fs+base);owner.append(np.full(len(fs),j));base+=len(p)
        stats.append((j,len(p),len(fs)))
    return dict(v=np.vstack(verts),f=np.vstack(faces),g=np.concatenate(owner),counts=np.array(stats))

def read_route(short=False):
    pairs=[]
    for p in ROOT.glob('*/*/*/*2[Bb]*.json'):
        if not 500000<p.stat().st_size<950000:continue
        data=db(p)
        if isinstance(data,list) and len(data)==(360 if short else 450) and len(data[0])==22:pairs.append(data)
    data,=pairs
    rows=[list(v.values()) for v in data]
    def col(i):return np.array([r[i] for r in rows])
    assert np.array_equal(col(0),(np.arange(241,601) if short else np.arange(1633,2083))) and np.allclose(col(6),17.8) and np.allclose(col(7),36)
    assert np.max(np.abs(col(8)))<1e-6
    target=np.array([r[20] if r[21] and r[20] is not None else [-2,-2] for r in rows])
    return dict(pos=col(9),quat=col(10),eye=col(13),view=col(14),target=target)

def manifest_check(main,ob):
    cam=ob[main[3]]
    assert cam['parent']==main[2] and ob[main[2]]['parent']==main[0]
    assert not cam['flags'] and not cam['target'] and np.allclose(cam['dof'],[10,2.8])
    assert np.allclose(cam['lens'],17.8) and np.isclose(cam['sens'][0],36)
    assert np.allclose(cam['clip'],[.012,68000])
def prepare(main,ob,data):
    manifest_check(main,ob)
    points,faces,groups,counts=(data[k] for k in ('v','f','g','counts'))
    glass,=[int(j) for j,n,m in counts if n==3551 and m==6864 and 'canopy' in list(ob)[j].lower()]
    key=list(ob)[glass]
    assert ob[key]['parent']==main[1] and any(key in d.get('children',[]) for d in ob.values())
    gf=faces[groups==glass];g=points[np.unique(gf)]
    assert np.ptp(g[:,0].reshape(67,53),axis=1).max()<1e-6
    assert np.allclose(g.reshape(67,53,3)[:,26,1],0,atol=1e-4)
    gf=gf-gf.min()
    tri=g[gf];mid=tri.mean(1)
    cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    size=np.linalg.norm(cross,axis=1);normal=cross/size[:,None]
    normal*=np.where(normal[:,2]<0,-1,1)[:,None]
    window=(mid[:,0]>4.70)&(mid[:,0]<6.35)&(mid[:,2]>.966)&(normal[:,0]>.025)
    tri=tri[window];normal=normal[window];area=size[window]/2
    # 所有可能高于安全切面的三角形均保留完整三个顶点。
    high=faces[points[:,2][faces].max(axis=1)>.90]
    guard=np.vstack([points[np.unique(high)],g])
    from scipy.spatial import ConvexHull
    guard=guard[ConvexHull(guard).vertices]
    support=np.concatenate([(ns@guard.T).max(axis=1) for ns in np.array_split(normal,24)])
    margin=support-np.einsum('ij,ij->i',tri[:,0],normal)
    ok=(margin<.00115)
    assert ok.sum()>950
    # 仅保存真实曲面、支撑函数、轨迹与可复核的几何证据。
    return dict(glass=g,tri=tri[ok],normal=normal[ok],area=area[ok],support=support[ok],
                witness=guard,**read_route())
def validate_short(names,objects,short):
    row=short_manifest()
    eye=objects[row[13]]
    assert eye['parent']==names[1] and not eye['flags'] and not eye['target']
    assert np.isclose(eye['lens'][0],17.8) and np.isclose(eye['sens'][0],36)
    assert np.allclose(eye['clip'],[.009,18000])
    assert np.allclose(short['eye'][233],[4.551921,.084332,1.249984],atol=.0001)
    assert np.linalg.norm(short['pos'][-1]-read_route()['pos'][359])>300
    assert row[3]==474 and row[4]==234 and row[7]==.255 and not row[10]
def short_manifest():
    docs=[db(p) for p in REVIEW.glob('*scene*.json') if 11500<p.stat().st_size<54000]
    row,=[list(v.values()) for d in docs for sub in d.values() if isinstance(sub,dict) and len(sub)==12
        for v in sub.values() if isinstance(v,dict) and list(v.values())[1:3]==[241,600]]
    return row
def main():
    names,objects=directory()
    basis=prepare(names,objects,subset(names,objects))
    np.savez_compressed(HERE/'basis.npz',**basis)
    short=read_route(True)
    validate_short(names,objects,short)
    np.savez_compressed(HERE/'formal.npz',**short)
if __name__=='__main__':main()
