"""只读解析当前工程的压缩场景。按存储结构取值，不导入三维应用。"""
from pathlib import Path
import compression.zstd as zstd, struct, re, math, ctypes
from collections import Counter, defaultdict
import numpy as np
BASE=Path(__file__).resolve().parents[3]
def priority():
    try:
        kernel=ctypes.windll.kernel32
        kernel.SetPriorityClass(kernel.GetCurrentProcess(),0x4000)
    except Exception:pass
def layout(data):
    p=8
    def code():
        nonlocal p
        n=struct.unpack_from('<I',data,p)[0]
        p+=4
        return n
    def words():
        nonlocal p
        n=code()
        w=data[p:].split(b'\0',n)[:n]
        p=(p+sum(len(x)+1 for x in w)+3)&~3
        p+=4
        return [x.decode() for x in w]
    names=words()
    types=words()
    size=struct.unpack_from('<%dH'%len(types),data,p)
    p=((p+2*len(types)+3)&~3)+4
    defs={}
    for i in range(code()):
        tid,num=struct.unpack_from('<HH',data,p)
        p+=4
        off=0
        d={}
        for _ in range(num):
            ti,ni=struct.unpack_from('<HH',data,p)
            p+=4
            name=names[ni]
            ptr='*' in name
            n=math.prod(map(int,re.findall(r'\[(\d+)\]',name)))
            key=name.split('[')[0].strip('()*')
            d[key]=(off,types[ti],ptr,n)
            off+=n*(8 if ptr else size[ti])
        defs[types[tid]]=(d,size[tid],off)
    return defs
def blocks(path):
    with zstd.open(path,'rb') as f:
        assert f.read(17).startswith(b'BLENDER17')
        while True:
            code,idx,ptr,length,n=struct.unpack('<4sIQQQ',f.read(32))
            code=code.strip(b'\0').decode('ascii')
            if code=='ENDB':break
            yield f,code,idx,ptr,length,n
def skip(f,k):
    while k>0:
        s=f.read(min(k,1048576))
        if not s:raise EOFError
        k-=len(s)
def dna(path):
    with path.open('rb') as f:
        f.seek(-4*1024**2,2)
        b=f.read()
    for m in reversed(list(re.finditer(re.escape(b'\x28\xb5\x2f\xfd'),b))):
        try: raw=zstd.decompress(b[m.start():])
        except Exception: continue
        i=raw.rfind(b'SDNANAME')
        if i>=0:return layout(raw[i:])
        if len(raw)>8*1024**2:break
    for f,c,idx,addr,n,count in blocks(path):
        if c=='DNA1':return layout(f.read(n))
        skip(f,n)
class Record:
    def __init__(self,db,typ,b,offset=0):
        self.db,self.typ,self.b,self.offset=db,typ,b,offset
    def get(self,name,default=None):
        if name not in self.db.defs[self.typ][0]:return default
        return self[name]
    def __getitem__(self,name):
        off,typ,ptr,n=self.db.defs[self.typ][0][name]
        off+=self.offset
        if not ptr and typ in self.db.defs:return Record(self.db,typ,self.b,off)
        kind='Q' if ptr else {'float':'f','double':'d','int':'i','short':'h','char':'b','uchar':'B','int8_t':'b','uint8_t':'B','uint16_t':'H','int16_t':'h','uint':'I','uint32_t':'I','int32_t':'i','int64_t':'q','uint64_t':'Q','bool':'?'}.get(typ,'i')
        if not ptr and typ=='char' and n>1:return self.b[off:off+n].split(b'\0')[0].decode('utf8','replace')
        v=struct.unpack_from('<%d%s'%(n,kind),self.b,off)
        return v if n!=1 else v[0]
    @property
    def name(self):return self['id']['name'][2:]
    def link(self,k):return self.db.mem.get(self[k])
    def chain(self,k):
        lst=self[k]
        current=lst.link('first')
        while current:
            yield current
            current=current.link('next')
class DB:
    def __init__(self,path,only=None):
        self.defs=dna(path)
        self.mem={}
        self.types=defaultdict(list)
        self.counts=Counter()
        self.sizes=Counter()
        keys=list(self.defs)
        for f,c,idx,addr,n,count in blocks(path):
            typ=keys[idx]
            self.counts[typ]+=count
            self.sizes[typ]+=n
            if only is not None and typ in only and n<32*1024**2:
                assert self.defs[typ][1]==self.defs[typ][2],typ
                rec=Record(self,typ,f.read(n))
                self.mem[addr]=rec
                self.types[typ].append(rec)
            else:skip(f,n)

def key(db,t,i):
    return list(db.defs[t][0])[i]
def item(rec,i):
    return rec[key(rec.db,rec.typ,i)]
def arr_at(rec,i):
    return rec.db.raw.get(item(rec,i),b'')
def arrlink(rec,i,n):
    raw=arr_at(rec,i)
    return [rec.db.mem[k] for k in struct.unpack_from('<%dQ'%n,raw)]
def samples(o):
    if not o.get('adt'):return {}
    ad=o.link('adt')
    if ad is None or not item(ad,0):return {}
    act=ad.link(key(o.db,'AnimData',0))
    curves={}
    for ks in arrlink(act,7,item(act,8)):
        for bag in arrlink(ks,0,item(ks,1)):
            if item(bag,0)!=item(ad,1):continue
            for fc in arrlink(bag,5,item(bag,4)):
                path=arr_at(fc,15).split(b'\0')[0].decode('utf8','replace')
                ks0=fc.link('bezt')
                if not ks0:continue
                dt=ks0.db.defs['BezTriple'][1]
                size=fc['totvert']
                pts=np.ndarray((size,3,3),'<f4',ks0.b,0,(dt,12,4)).astype(float)
                ipo=np.ndarray((size,),'<i1',ks0.b,ks0.db.defs['BezTriple'][0]['ipo'][0],(dt,)).copy()
                curves[(path,fc['array_index'])]=(pts,ipo)
    return curves
def interpolate(c,f):
    ps,ip=c
    xs=ps[:,1,0]
    i=xs.searchsorted(f,'right')-1
    if i<0:return ps[0,1,1]
    if i>=len(ps)-1 or xs[i]==f or ip[i]==0:return ps[i,1,1]
    p,a,b,q=ps[i,1,:2],ps[i,2,:2],ps[i+1,0,:2],ps[i+1,1,:2]
    if ip[i]==1:return p[1]+(f-p[0])*(q[1]-p[1])/(q[0]-p[0])
    if ip[i]!=2:raise ValueError('插值类型待检查')
    w=q[0]-p[0]
    if abs(a[0]-p[0])>w:a=p+(a-p)*w/abs(a[0]-p[0])
    if abs(b[0]-q[0])>w:b=q+(b-q)*w/abs(b[0]-q[0])
    lo,hi=0.,1.
    for step in range(32):
        t=(lo+hi)/2
        r=(1-t)**3*p+3*t*(1-t)**2*a+3*t*t*(1-t)*b+t**3*q
        if r[0]<f:lo=t
        else:hi=t
    return r[1]
def prop(o,k,name,frame,cs):
    v=o[k]
    if isinstance(v,tuple):return np.array([interpolate(cs[name,i],frame) if (name,i) in cs else x for i,x in enumerate(v)])
    return interpolate(cs[name,0],frame) if (name,0) in cs else v
def rotation(o,f,cs):
    from scipy.spatial.transform import Rotation
    mode=o['rotmode']
    if mode==0:return Rotation.from_quat(prop(o,'quat','rotation_quaternion',f,cs),scalar_first=True)
    if mode<0:raise ValueError('轴角物体')
    order=['xyz','xzy','yxz','yzx','zxy','zyx'][mode-1]
    v=prop(o,'rot','rotation_euler',f,cs)
    return Rotation.from_euler(order,[v['xyz'.index(k)] for k in order])
class ReadDB(DB):
    def __init__(self,path):
        self.defs=dna(path)
        self.mem={}
        self.raw={}
        self.types=defaultdict(list)
        self.counts=Counter()
        self.sizes=Counter()
        self.geom={}
        self.wants={}
        self.mesh_attrs={}
        self.kind={}
        self.attr_owners={}
        self.attribute_names={}
        self.geo_stats=Counter()
        self.points={}
        self.surface={}
        self.meshbytes=0
        self.skipped=0
        ofs=None
        obj=None
        nextcorner=None
        pending=None
        keys=list(self.defs)
        keep=set('Scene AnimData bAction FCurve BezTriple Object Lamp Camera World NodeTexSky bNode bNodeTree bNodeLink Collection CollectionObject bNodeSocket bNodeSocketValueFloat bNodeSocketValueVector bNodeSocketValueRGBA Material Mesh'.split())
        keep.update(t for t in keys if re.search('^Action.*[bB]ag|^Action.*[kK]eyframe|[tT]ime[Mm]arker',t))
        for f,c,idx,addr,n,count in blocks(path):
            typ=keys[idx]
            self.counts[typ]+=count
            self.sizes[typ]+=n
            if addr and addr==ofs and idx==0 and obj in self.surface:
                self.surface[obj][2]=np.frombuffer(f.read(n),dtype='<i4')
                self.meshbytes+=n
                ofs=None
                continue
            if nextcorner is not None and idx==0:
                if n==nc*4 and nextcorner in self.surface:
                    self.surface[nextcorner][1]=np.frombuffer(f.read(n),dtype='<i4')
                    self.meshbytes+=n
                    nextcorner=None
                    continue
                nextcorner=None
            if pending is not None and idx==0:
                owner,num=pending
                pending=None
                if n==num*12 and num>0:
                    v=np.frombuffer(f.read(n),dtype='<f4').reshape(-1,3)
                    self.geom[owner]=(v.min(0),v.max(0))
                    if num<=240000 and nc<=1200000 and self.meshbytes<330000000:
                        self.surface[owner]=[v,None,None]
                        self.meshbytes+=n
                    else:self.skipped+=1
                    self.points[owner]=v[np.linspace(0,num-1,min(num,48)).astype(int)].copy()
                    continue
            if typ in keep:
                assert self.defs[typ][1]==self.defs[typ][2],typ
                rec=Record(self,typ,f.read(n))
                self.mem[addr]=rec
                self.types[typ].append(rec)
                if typ=='Mesh':
                    obj=addr
                    ofs=item(rec,8)
                    nc=item(rec,7)
                    nextcorner=None
                    self.attr_owners.clear()
                    self.mesh_attrs.clear()
                    pending=None
                    attr=rec['attribute_storage']
                    self.mesh_attrs[item(attr,0)]=(addr,rec['totvert'])
            elif typ=='Attribute' and addr in self.mesh_attrs:
                data=f.read(n)
                for j in range(count):
                    att=Record(self,typ,data,j*self.defs[typ][1])
                    self.attr_owners[item(att,0)]=(item(att,5),self.mesh_attrs[addr])
            elif idx==0 and addr in self.attr_owners:
                name=f.read(n).split(b'\0')[0]
                ptr,own=self.attr_owners[addr]
                if name==b'position':pending=own
                if name==b'.corner_vert':nextcorner=own[0]
            elif idx==0 and n<=8192:
                self.raw[addr]=f.read(n)
            else:skip(f,n)
    def markers(self):
        return sorted((m['frame'],m.link('camera')) for m in self.types['Scene'][0].chain('markers') if m.get('camera'))
    def camera(self,f):
        o=[o for start,o in self.markers() if start<=f][-1]
        assert not o['constraints']['first']
        d=o.link('data')
        cs=samples(o)
        ds=samples(d)
        from scipy.spatial.transform import Rotation
        m=matrix(o,f,{})
        loc=m[:3,3]
        rot=Rotation.from_matrix(m[:3,:3]/np.linalg.norm(m[:3,:3],axis=0))
        lens=prop(d,'lens','lens',f,ds)
        return loc,rot.as_quat(scalar_first=True),lens,d['sensor_x'],d['sensor_y'],d['sensor_fit'],prop(d,'shiftx','shift_x',f,ds),prop(d,'shifty','shift_y',f,ds)

def matrix(o,f,cache):
    if o in cache:return cache[o]
    cs=samples(o)
    loc=prop(o,'loc','location',f,cs)+np.asarray(o['dloc'])
    sc=prop(o,'size','scale',f,cs)*np.asarray(o['dscale'])
    m=np.eye(4)
    m[:3,:3]=rotation(o,f,cs).as_matrix()*sc
    m[:3,3]=loc
    if o['parent']:
        m=matrix(o.link('parent'),f,cache)@np.reshape(o['parentinv'],(4,4)).T@m
    cache[o]=m
    return m
