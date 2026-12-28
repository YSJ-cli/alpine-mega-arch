"""只读解析本工程的分块压缩数据。只提取静态几何，完全不执行工程脚本。"""
import struct, bisect, re, os, functools, math
from compression import zstd
import numpy as np
class Archive:
    def __init__(self,path):
        self.file=open(path,'rb')
        self.file.seek(-9,2)
        n,flags,magic=struct.unpack('<IBI',self.file.read(9))
        assert magic==0x8f92eab1 and 0<n<20000
        stride=12 if flags&128 else 8
        self.file.seek(-9-n*stride,2)
        table=np.frombuffer(self.file.read(n*stride),dtype='<u4').reshape(n,-1)
        self.src,self.dst=(np.insert(v.cumsum(),0,0).tolist() for v in table[:,:2].T)
        self.chunk=functools.lru_cache(10)(self._chunk)
        assert self.read(0,17).startswith(b'BLENDER17')
        tail=self.read(self.dst[-1]-1024*1024,1024*1024)
        idx=tail.rfind(b'SDNANAME')
        assert idx>0
        self.dna(tail[idx:])
    def close(self):
        self.chunk.cache_clear()
        self.file.close()
    def _chunk(self,i):
        self.file.seek(self.src[i])
        return zstd.decompress(self.file.read(self.src[i+1]-self.src[i]))
    def read(self,pos,size):
        if not size:return b''
        i=bisect.bisect_right(self.dst,pos)-1
        if pos+size<=self.dst[i+1]:
            a=pos-self.dst[i]
            return self.chunk(i)[a:a+size]
        return b''.join(self.chunk(j)[max(0,pos-self.dst[j]):pos+size-self.dst[j]] for j in range(i,bisect.bisect_left(self.dst,pos+size)))
    def dna(self,b):
        def names(p,tag):
            assert b[p:p+4]==tag
            n=struct.unpack_from('<I',b,p+4)[0]
            a=b[p+8:].split(b'\0',n)[:n]
            return [x.decode('utf-8') for x in a],(p+8+sum(len(x)+1 for x in a)+3)&~3
        names_,p=names(4,b'NAME')
        types,p=names(p,b'TYPE')
        assert b[p:p+4]==b'TLEN'
        sizes=struct.unpack_from('<%dH'%len(types),b,p+4)
        self.sizes=dict(zip(types,sizes))
        p=(p+4+len(types)*2+3)&~3
        assert b[p:p+4]==b'STRC'
        n=struct.unpack_from('<I',b,p+4)[0];p+=8
        self.fields={};self.types=[]
        for _ in range(n):
            k,count=struct.unpack_from('<HH',b,p);p+=4
            name=types[k];self.types.append(name)
            fields={};off=0
            for j in range(count):
                i,m=struct.unpack_from('<HH',b,p);p+=4
                field=names_[m]
                sz=(8 if '*' in field else sizes[i])*math.prod(int(v) for v in re.findall(r'\[(\d+)\]',field))
                fields[field.split('[')[0].lstrip('*')]=(off,sz,types[i])
                off+=sz
            self.fields[name]=fields
    def blocks(self):
        pos=17
        while pos+32<=self.dst[-1]:
            k,sd,ptr,size,num=struct.unpack('<4sIQQQ',self.read(pos,32))
            assert pos+32+size<=self.dst[-1] and sd<len(self.types)
            yield k, self.types[sd],ptr,pos+32,size,num
            pos+=32+size
            if k==b'ENDB':break
    def field(self,t,f,b):
        off,n,typ=self.fields[t][f]
        return b[off:off+n]
    def v(self,t,f,b,fmt='Q'):
        return struct.unpack_from('<'+fmt,self.field(t,f,b))[0]
    def name(self,b):
        return self.field('ID','name',b)[2:].split(b'\0',1)[0].decode('utf-8','replace')

def scan(ar):
    from collections import defaultdict
    objs={};cams={};meshes={}; nodes=defaultdict(list); deps=defaultdict(list)
    owner=None
    for k,t,ptr,pos,size,num in ar.blocks():
        if k!=b'DATA':owner=(t,ptr)
        if t=='Object' and k.startswith(b'OB'):
            b=ar.read(pos,size)
            objs[ar.name(b)]=(ptr,b)
        elif t=='Camera' and k.startswith(b'CA'):
            cams[ptr]=ar.read(pos,size)
        elif t=='Mesh' and k.startswith(b'ME'):
            meshes[ptr]=(pos,size)
        elif t=='NodesModifierData':
            nodes[owner[1]].append(ar.v(t,'node_group',ar.read(pos,size)))
        elif owner and owner[0] in ('bNodeTree','Object') and t in ('bNode','bNodeSocketValueObject','bNodeSocketValueCollection','IDProperty'):
            b=ar.read(pos,size)
            key=ar.v('IDPropertyData','pointer',ar.field(t,'data',b)) if t=='IDProperty' else ar.v(t,'id' if t=='bNode' else 'value',b)
            if key:deps[owner[1]].append(key)
    ar.refs={}
    ix={ptr:b for k,(ptr,b) in objs.items()}
    for name,(ptr,b) in objs.items():
        origin=set([*deps[ptr],*(r for n in nodes[ptr] for r in deps[n])]) & ix.keys()
        ar.refs[ptr]=[ix[r] for r in origin if ar.v('Object','data',ix[r]) in meshes]
    return objs,cams,meshes
def mesh(ar,base):
    pos,size=base
    b=ar.read(pos,size)
    v,f,c=[ar.v('Mesh',w,b,'i') for w in ('totvert','totpoly','totloop')]
    p,n=struct.unpack_from('<Qi',ar.field('Mesh',list(ar.fields['Mesh'])[9],b))
    q=ar.v('Mesh','poly_offset_indices',b)
    pos+=size
    blocks={}
    while pos+32<ar.dst[-1]:
        k,sd,ptr,size,num=struct.unpack('<4sIQQQ',ar.read(pos,32))
        if k!=b'DATA':break
        pos+=32
        blocks[ptr]=(pos,size)
        pos+=size
    def grab(key):
        return ar.read(*blocks[key])
    attrs={}
    if not v or p not in blocks:return None,None,None
    aa=grab(p)
    for j in range(n):
        nptr,dt,dom,store,dp=struct.unpack_from('<QhBB4xQ',aa,j*24)
        w=grab(nptr).split(b'\0')[0]
        if (w not in (b'position',b'.corner_vert') and not (dt==7 and dom==0 and f==0)) or store!=0:continue
        key=struct.unpack_from('<Q',grab(dp))[0]
        if key in blocks:attrs[w]=grab(key)
    if b'position' not in attrs:return None,None,None
    xyz=np.frombuffer(attrs[b'position'],dtype='<f4').reshape(v,3)
    if not f or b'.corner_vert' not in attrs:
        params=[np.frombuffer(val,dtype='<f4').reshape(-1,3) for key,val in attrs.items() if key!=b'position']
        return xyz,params,None
    ind=np.frombuffer(attrs[b'.corner_vert'],dtype='<i4',count=c)
    if q in blocks:offset=np.frombuffer(grab(q),dtype='<i4',count=f+1)
    elif c%f==0:offset=np.arange(f+1,dtype=np.int32)*(c//f)
    else:return xyz,None,None
    assert offset[-1]==len(ind) and np.min(ind)>=0 and np.max(ind)<v
    return xyz,ind,offset
def mat(ar,b):
    from scipy.spatial.transform import Rotation
    def vec(k):return np.frombuffer(ar.field('Object',k,b),dtype='<f4').astype(float)
    mode=ar.v('Object','rotmode',b,'h')
    if mode==0:
        R=Rotation.from_quat(np.roll(vec('quat'),-1))
    elif 1<=mode<=6:
        order=['','xyz','xzy','yxz','yzx','zxy','zyx'][mode]
        R=Rotation.from_euler(order,[vec('rot')['xyz'.index(k)] for k in order])
    else:raise ValueError()
    assert np.max(abs(vec('drot')))<1e-5 and np.max(abs(vec('dquat')[1:]))<1e-5
    return R.as_matrix()*(vec('size')*vec('dscale')),vec('loc')+vec('dloc')

def instances(ar,refs,meshes,xyz,params,R,t,cache):
    from scipy.spatial.transform import Rotation
    if len(refs)!=1 or len(params)!=2:return
    ptr=ar.v('Object','data',refs[0])
    if ptr not in cache:
        co,faces,off=mesh(ar,meshes[ptr])
        if co is None or off is None:return
        lo=co.min(0);hi=co.max(0)
        cache[ptr]=(lo,hi)
    lo,hi=cache[ptr]
    euler,scale=params
    if len(scale)!=len(xyz) or len(euler)!=len(xyz):return
    M=R@Rotation.from_euler('xyz',euler).as_matrix()*scale[:,None,:]
    half=abs(M)@((hi-lo)/2.)
    ctr=xyz@R.T+t+M@((hi+lo)/2.)
    return np.stack((ctr-half,ctr+half),axis=1)

def triangles(pts,ind,o):
    n=np.diff(o)-2
    assert np.all(n>=1)
    starts=np.repeat(o[:-1],n)
    vi=np.arange(len(starts),dtype=np.int32)-np.repeat(n.cumsum()-n,n)
    return pts[ind[np.stack((starts,starts+1+vi,starts+2+vi),axis=-1)]]
def collect(ar,groups,objs,meshes):
    from collections import Counter
    cache={};cnt=Counter(); records=[]; queue=[]
    lower=np.array([-160,-335,89]);upper=np.array([160,30,470])
    for i,a in enumerate(groups):
        for j,(k,v) in enumerate(a):
            if v[4] or np.any(v[1]>upper) or np.any(v[2]<lower):continue
            cnt['范围内']+=1
            if k not in objs:cnt['缺失']+=1;continue
            b=objs[k][1]
            ptr=ar.v('Object','data',b)
            if ptr not in meshes:cnt['非网格']+=1;continue
            if ar.v('Object','parent',b) or ar.v('Object','constraints',b):
                cnt['约束或父级']+=1;continue
            queue.append((meshes[ptr],i,j,b,v))
    for base,i,j,b,v in sorted(queue,key=lambda x:x[0]):
        try:
            xyz,ind,o=mesh(ar,base)
            if xyz is None:cnt['无顶点']+=1;continue
            R,t=mat(ar,b)
        except (ValueError,KeyError,AssertionError,IndexError):
            cnt['未解析']+=1;continue
        pts=xyz.astype(float)@R.T+t
        delta=max(abs(pts.min(0)-v[1]).max(),abs(pts.max(0)-v[2]).max())
        anim=bool(ar.v('Object','adt',b))
        mod=bool(ar.v('Object','modifiers',b))
        if o is None:
            cells=instances(ar,ar.refs[objs[groups[i][j][0]][0]],meshes,xyz,ind,R,t,cache)
            if cells is None:cnt['未还原布点']+=1;continue
            cnt['实例对象']+=1
        else:
            if len(ind)>80000:
                cmin=np.minimum.reduceat(pts[ind],o[:-1],axis=0)
                cmax=np.maximum.reduceat(pts[ind],o[:-1],axis=0)
                mask=((cmin<=upper)&(cmax>=lower)).all(axis=1)
                counts=np.diff(o)
                ind=ind[np.repeat(mask,counts)];o=np.r_[0,counts[mask].cumsum()]
            if not len(ind):cnt['远处面']+=1;continue
            cells=triangles(pts,ind,o);cnt['面对象']+=1
        keep=np.all((cells.min(1)<=upper)&(cells.max(1)>=lower),axis=1)
        if not keep.any():continue
        records.append((i,j,cells[keep],delta,anim,mod))
    return records,cnt

def pack(rows):
 return np.concatenate([np.c_[np.full(len(b),i),np.full(len(b),j),np.full(len(b),int(an)),np.full(len(b),int(m)),b.reshape(len(b),-1)] for i,j,b,d,an,m in rows])

from pathlib import Path
import json,collections
BASE=Path(__file__).resolve().parent
REVIEW=BASE.parents[1]
ROOT=REVIEW.parent
def _read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def _at(d,*idx):
    for i in idx:d=list(d.values())[i] if isinstance(d,dict) else d[i]
    return d

def measure(P):
    # 全部引用均相对当前交件目录。生产清单内仅采用文件名，在此工程根下解析。
    profile=_read(ROOT.joinpath(*('clay_motion', 'review', 'plan.json')))
    aux=_read(ROOT.joinpath(*('clay_motion_480', 'review', 'plan.json')))
    record=_read(REVIEW/'inventory_master.json')
    audit=_read(REVIEW/'S02B_V5_LONG_before.json')
    src=ROOT/Path(_at(profile,2)).name
    assert src.parent==ROOT and src.suffix=='.blend' and src.is_file() and not src.is_symlink()
    assert _at(profile,5)==list(P.SIZE) and _at(profile,4)==P.FPS and _at(profile,9)==2082
    assert _at(aux,4)==P.FPS and _at(aux,5)==[854,480] and _at(aux,2)==_at(profile,2)
    assert _at(profile,10)==1632
    assert [(_at(profile,7,i,1),_at(profile,7,i,2)) for i in (0,1,2)]==[(1,180),(181,240),(241,600)]
    assert tuple(_at(profile,7,i,3) for i in (0,1,2))==P.CAMERAS
    assert _at(profile,7,1,5)==_at(aux,7,1,5)
    old=_at(audit,2,1)
    assert _at(old,1)==P.CAMERAS[1] and _at(old,2)==48 and _at(old,3)[2][3]>299
    catalog=_at(record,3)
    groups=collections.defaultdict(list)
    for k,v in catalog.items():
        if len(v)>2 and v[1] and v[2]:groups[str(v[0])].append((k,v))
    g=list(groups.values())
    assert (g[19][1][0],g[29][124][0])==P.ANCHORS
    core=np.asarray(g[19][1][1][1:3],float)
    base=np.asarray(g[19][0][1][1:3],float)
    skin=np.asarray(g[69][3][1][1:3],float)
    assert np.allclose(core,[[-73.96,-73.96,93],[73.96,73.96,428]],atol=.001)
    assert np.max(abs(np.array([b.mean(0)[:2] for b in (base,core,skin)])))<.001
    ar=Archive(src)
    try:
        objs,cams,meshes=scan(ar)
        assert all(k in objs for k in catalog)
        cam=cams[ar.v('Object','data',objs[P.CAMERAS[1]][1])]
        sensor=[ar.v('Camera',w,cam,'f') for w in ('lens','sensor_x','shiftx','shifty','clipsta','clipend')]
        assert np.allclose(sensor,[48.,36.,0.,0.,.08,68000.])
        assert ar.v('Camera','sensor_fit',cam,'B')==1
        # 独立读取工程本身的渲染参数和相机标记，和已有生产清单交叉核对。
        markers={};scene_count=0
        for k,t,ptr,pos,size,num in ar.blocks():
            if t=='Scene':
                scene_count+=1
                r=ar.field('Scene','r',ar.read(pos,size))
                settings=[ar.v('RenderData',f,r,fmt) for f,fmt in (('sfra','i'),('efra','i'),('xsch','i'),('ysch','i'),('xasp','f'),('yasp','f'),('frs_sec','h'),('frs_sec_base','f'))]
            if t=='TimeMarker':
                b=ar.read(pos,size)
                if ar.v(t,'camera',b):
                    f=ar.v(t,'frame',b,'i')
                    assert f not in markers
                    markers[f]=ar.v(t,'camera',b)
        assert scene_count==1 and settings==[1,2082,1024,576,1,1,30,1]
        assert sorted(markers)[:3]==[1,181,241] and tuple(markers[i] for i in (1,181,241))==tuple(objs[k][0] for k in P.CAMERAS)
        rows,cnt=collect(ar,g,objs,meshes)
    finally:
        ar.close()
    boxes=pack([r for r in rows if r[2].shape[1]==2])
    faces=pack([r for r in rows if r[2].shape[1]==3])
    assert len(boxes)>=10000 and len(faces)>=160000
    meta={'底轴':base.mean(0)[:2].tolist(),'芯轴':core.mean(0)[:2].tolist(),'外皮轴':skin.mean(0)[:2].tolist(),
          '芯体范围':core.tolist(),'外皮范围':skin.tolist(),'源总帧':settings[1],'源尺寸':settings[2:4],
          '主白模尺寸':_at(profile,5),'另一白模尺寸':_at(aux,5),'源第二镜感光宽':sensor[1],
          '源第二镜焦距':sensor[0],'源中部机位高度':_at(old,3)[2][3],
          '源中部仰角':math.degrees(math.asin(-_at(old,3)[2][2])),
          '目录对象命中':len(catalog),'筛选统计':dict(cnt),'三角形':len(faces),'实例包围盒':len(boxes),
          '动态对象原姿态三角形':int(faces[:,2].sum()),'动态实例盒':int(boxes[:,2].sum()),
          '修改器前面片':int(faces[:,3].sum()),'包围偏差超半单位的面对象':sum(int(b.shape[1]==3 and d>.5) for _,_,b,d,_,_ in rows)}
    return boxes,faces,meta
