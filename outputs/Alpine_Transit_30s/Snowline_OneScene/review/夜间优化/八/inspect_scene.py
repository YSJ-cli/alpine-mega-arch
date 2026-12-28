"""只读抽取场景结构。只解压包含目录和目标数据的分块。"""
from compression import zstd
import struct, os, bisect, itertools
from pathlib import Path
from functools import lru_cache

class Index:
    def __init__(self, path):
        self.stream = path.open('rb')
        file = self.stream
        file.seek(-9,2)
        count, flags, magic = struct.unpack('<IBI',file.read(9))
        if magic != 0x8F92EAB1 or count>100000:
            raise ValueError("缺少可定位的分块表")
        stride = 12 if flags&128 else 8
        file.seek(-9-count*stride,2)
        rows = list(struct.iter_unpack('<II4x' if stride==12 else '<II',file.read(count*stride)))
        self.compressed = list(itertools.accumulate((row[0] for row in rows), initial=0))
        self.start = list(itertools.accumulate((row[1] for row in rows), initial=0))
        self.blocks = []
        self.table = {}
        if self.read(0,9) != b'BLENDER17':
            raise ValueError("场景版本不符")
        pos=17
        while pos+32<=self.start[-1]:
            tag,sdna,addr,size,num=struct.unpack('<4siQQQ',self.read(pos,32))
            pos+=32
            if tag==b'ENDB':break
            if pos+size>self.start[-1]:raise ValueError("数据块长度异常")
            row=(tag.rstrip(b'\0'),sdna,addr,pos,size,num)
            self.blocks.append(row)
            if addr:self.table[addr]=row
            pos+=size
    @lru_cache(8)
    def chunk(self,i):
        self.stream.seek(self.compressed[i])
        return zstd.decompress(self.stream.read(self.compressed[i+1]-self.compressed[i]))
    def read(self,pos,n):
        buf=bytearray()
        while n:
            i=bisect.bisect_right(self.start,pos)-1
            length=min(n,self.start[i+1]-pos)
            offset=pos-self.start[i]
            buf.extend(self.chunk(i)[offset:offset+length])
            pos+=length
            n-=length
        return bytes(buf)
    def data(self,row):
        return self.read(row[3],row[4])
    def close(self):
        self.chunk.cache_clear()
        self.name.cache_clear()
        self.volume_objects.cache_clear()
        self.cloud_objects.cache_clear()
        self.stream.close()

class Scene(Index):
    def __init__(self,path):
        super().__init__(path)
        dna=self.data(next(r for r in self.blocks if r[0]==b'DNA1'))
        pos=4
        def take(fmt):
            nonlocal pos
            t=struct.unpack_from('<'+fmt,dna,pos)
            pos+=struct.calcsize('<'+fmt)
            return t[0] if len(t)==1 else t
        def section(tag):
            nonlocal pos
            pos=(pos+3)&~3
            if take('4s')!=tag:raise ValueError("结构段不符")
        def strings(tag):
            nonlocal pos
            section(tag)
            values=[]
            for _ in range(take('I')):
                end=dna.index(b'\0',pos)
                values.append(dna[pos:end].decode())
                pos=end+1
            return values
        import re
        names=strings(b'NAME')
        types=strings(b'TYPE')
        section(b'TLEN')
        sizes=take(str(len(types))+'H')
        section(b'STRC')
        self.structs={}
        self.types=[]
        for i in range(take('I')):
            kind,count=take('HH')
            fields={}
            offset=0
            for _ in range(count):
                ty,n=take('HH')
                name=names[n]
                length=8 if '*' in name else sizes[ty]
                for dimension in re.findall(r'\[(\d+)\]',name):
                    length*=int(dimension)
                key=name.lstrip('(*').split(')')[0].split('[')[0]
                fields[key]=(offset,length,types[ty], '*' in name)
                offset+=length
            self.types.append(types[kind])
            self.structs[types[kind]]=fields
    def field(self,row,key):
        kind=self.types[row[1]]
        at=row[3]
        for k in key.split('.'):
            off,size,kind,ptr=self.structs[kind][k]
            at+=off
        return self.read(at,size)
    def num(self,row,key,fmt=None):
        bs=self.field(row,key)
        t=struct.unpack('<'+(fmt or {8:'Q',4:'i',2:'h',1:'b'}[len(bs)]),bs)
        return t[0] if len(t)==1 else t
    def ptr(self,row,key):
        return self.table.get(self.num(row,key))
    def string(self,row,key):
        return self.field(row,key).split(b'\0',1)[0].decode(errors="replace")
    @lru_cache(30000)
    def name(self,r):
        return self.string(r,'id.name')[2:]
    def rows(self,tag):
        return [r for r in self.blocks if r[0]==tag]
    def linked(self,r,key):
        item=self.ptr(r,key+'.first')
        while item:
            yield item
            item=self.ptr(item,'next')
    def mats(self,r):
        ptr=self.ptr(r,'mat')
        if ptr:
            for a, in struct.iter_unpack('<Q',self.data(ptr)):
                if a in self.table:yield self.table[a]

    def text(self,r,key):
        if self.structs[self.types[r[1]]][key][3]:
            ref=self.ptr(r,key)
            return self.data(ref).split(b'\0',1)[0].decode(errors='replace') if ref else ''
        return self.string(r,key)
    def nodes(self,tree):return list(self.linked(tree,'nodes'))
    def kind(self,r):return self.text(r,'idname')
    def graph(self,tree):
        nodes=self.nodes(tree)
        links=list(self.linked(tree,'links'))
        return nodes,links
    @lru_cache(1)
    def cloud_objects(self):
        return [r for r in self.rows(b'OB') if 'cloud' in self.name(r).lower()]
    @lru_cache(1)
    def volume_objects(self):
        return [r for r in self.rows(b'OB') if self.ptr(r,'data') and self.ptr(r,'data')[0]==b'VO']

    def sockets(self,node,side="inputs"):
        return list(self.linked(node,side))
    def socket(self,node,key):
        return next(x for x in self.sockets(node) if self.text(x,"name")==key)
    def default(self,node,key):
        s=self.socket(node,key)
        d=self.ptr(s,"default_value")
        k=self.types[d[1]]
        if 'Float' in k:return self.num(d,'value','f')
        if 'RGBA' in k:return self.num(d,'value','4f')
        if 'String' in k:return self.text(d,'value')
        return None
    def material_table(self):
        result={}
        for ob in self.volume_objects():
            d=self.ptr(ob,'data')
            mat=next(self.mats(d))
            result.setdefault(mat,[]).append(ob)
        return result

import numpy as np
import struct
def coords(mask,n):
    indices=np.flatnonzero(np.unpackbits(np.frombuffer(mask,dtype=np.uint8),bitorder="little"))
    return np.stack((indices//(n*n), indices//n%n, indices%n),axis=-1).astype(np.int32)
def metadata(h,key,ty,fmt):
    k=h.index(key)+len(key)
    assert h[k+4:k+4+len(ty)]==ty
    return struct.unpack_from('<'+fmt,h,k+8+len(ty))
class Grid:
    def __init__(self,f,o):
        self.f=f
        self.ob=o
        self.vol=f.ptr(o,"data")
        raw=f.ptr(f.ptr(self.vol,"packedfile"),"data")
        self.base=raw[3]
        h=f.read(self.base,min(200000,raw[4]))
        assert h[69:76]==b'density' and b'Tree_float_5_4_3_Half' in h[:130]
        _,self.buf,self.end=struct.unpack_from('<qqq',h,84+struct.unpack_from("<I",h,76)[0])
        self.low=np.array(metadata(h,b'file_bbox_min',b'vec3i','3i'))
        self.high=np.array(metadata(h,b'file_bbox_max',b'vec3i','3i'))
        self.count=metadata(h,b'file_voxel_count',b'int64','q')[0]
        k=h.index(b'Map')+3
        self.voxel=struct.unpack_from('<d',h,k)[0]
        k+=15*8
        if struct.unpack_from('<7I',h,k)!=(1,0,0,1,0,0,0):raise ValueError('根结构不符')
        k+=28
        tree=f.read(self.base,self.buf)
        roots=coords(tree[k:k+4096],32)
        k+=8192
        assert tree[k]==0
        k+=1
        leaves=[];masks=[];self.tiles=[]
        for root in roots:
            origins=coords(tree[k:k+512],16)*8+root*128
            active=coords(tree[k+512:k+1024],16)*8+root*128
            k+=1024
            assert tree[k]==0
            k+=1
            if len(active):
                size=struct.unpack_from("<q",tree,k)[0]
                assert size==16+2*len(active) and tree[k+10]&2
                values=np.frombuffer(tree,dtype='<f2',count=len(active),offset=k+24)
                self.tiles.extend(zip(active,values))
                k+=8+size
            leaves.append(origins)
            masks.append(tree[k:k+64*len(origins)])
            k+=64*len(origins)
        assert k==self.buf
        self.origins=np.concatenate(leaves)
        self.masks=b"".join(masks)
        self.bits=np.unpackbits(np.frombuffer(self.masks,dtype=np.uint8),bitorder='little').reshape(-1,8,8,8)
        assert int(self.bits.sum())+512*len(self.tiles)==self.count
    def payload(self):
        return self.f.read(self.base+self.buf,self.end-self.buf)

def unpack_lz4(raw,want):
    if len(raw)==want:return raw
    out=bytearray()
    i=0
    def size(x):
        nonlocal i
        if x==15:
            b=255
            while b==255:
                b=raw[i]
                i+=1
                x+=b
        return x
    while i<len(raw):
        token=raw[i];i+=1
        n=size(token>>4)
        out.extend(raw[i:i+n]);i+=n
        if i==len(raw):break
        offset=raw[i]+256*raw[i+1];i+=2
        n=size(token&15)+4
        if not 0<offset<=len(out) or n+len(out)>want:raise ValueError('压缩数据不符')
        if offset>=n:
            j=len(out)-offset
            out.extend(out[j:j+n])
        else:
            out.extend((out[-offset:] * ((n+offset-1)//offset))[:n])
    if len(out)!=want:raise ValueError('解码长度不符')
    return out
def values(h,pos):
    size=struct.unpack_from("<q",h,pos+65)[0]
    if h[pos+64] or size<0: raise ValueError('非标准叶块')
    if not size:return np.empty(0,dtype=np.float16)
    flags,w,n,block,total=struct.unpack_from("<BBIII",h,pos+75)
    assert total==size and block<=n and w==4 and 0<n<=1024
    if flags&2:return np.frombuffer(h,offset=pos+89,dtype='<f2',count=n//2)
    assert flags in (33,49)
    output=bytearray()
    blocks=(n+block-1)//block
    for k in range(blocks):
        target=min(block,n-k*block)
        groups=1 if flags&16 or target<block else w
        index=pos+73+struct.unpack_from("<I",h,pos+89+4*k)[0]
        tmp=bytearray()
        for _ in range(groups):
            size=struct.unpack_from("<I",h,index)[0];index+=4
            tmp.extend(unpack_lz4(h[index:index+size],target//groups))
            index+=size
        if target<4:output.extend(tmp);continue
        part=bytearray(target)
        s=target//4
        for c in range(4):part[c:s*4:4]=tmp[c*s:(c+1)*s]
        output.extend(part)
    assert index==pos+73+total and len(output)==n
    return np.frombuffer(output,dtype="<f2")

def curves(f,ob):
    ad=f.ptr(ob,"adt")
    if ad is None:return {}
    act=f.ptr(ad,"action")
    if act is None:return {}
    result={}
    for c in f.linked(act,"curves"):
        path=f.text(c,'rna_path')
        idx=f.num(c,"array_index")
        keys=f.ptr(c,"bezt")
        if keys:
            count=f.num(c,'totvert')
            stride=keys[4]//count
            start=keys[3]+f.structs["BezTriple"]["vec"][0]
            keypoints=[struct.unpack("<2f",f.read(start+i*stride+12,8)) for i in range(count)]
            result[path,idx]=keypoints
    return result

def profiles(g,centers=None):
    # Choose a populated cross section and two flanking slices by occupied area.
    ys=np.bincount((g.origins[:,1,None]+np.arange(8)).ravel(),
                   g.bits.sum(axis=(1,3)).ravel().astype(float))
    if centers is None:centers=np.searchsorted(np.cumsum(ys),np.array([.24,.50,.76])*ys.sum())
    offsets=np.array([-2,-1,0,1,2])
    rows=(centers[:,None]+offsets).ravel()
    targets={int(y):j for j,y in enumerate(rows)}
    shape=(len(targets),int(g.high[2]//8+1)*8,int(g.high[0]//8+1)*8)
    slices=np.zeros(shape,dtype=np.float32)
    for (x,y,z),value in g.tiles:
        for a in range(8):
            if y+a in targets:slices[targets[y+a],z:z+8,x:x+8]=value
    candidates=np.flatnonzero(np.isin(g.origins[:,1],np.unique(rows//8)*8))
    # One pass over the block headers. Decode only the selected rows of leaves.
    h=g.payload()
    positions=np.zeros(len(g.origins),dtype=np.int64)
    pos=0
    for j in range(len(positions)):
        positions[j]=pos
        size=struct.unpack_from("<q",h,pos+65)[0]
        if size<0 or size>1300:raise ValueError("压缩块长度不符")
        pos+=73+size
    if pos!=len(h):raise ValueError("体积边界不符")
    for j in candidates:
        x,y,z=g.origins[j]
        k=int(positions[j])
        if h[k:k+64]!=g.masks[j*64:j*64+64]: raise ValueError("叶块掩码不符")
        v=values(h,k)
        if not np.isfinite(v).all() or v.min(initial=0)<0:raise ValueError('无效密度')
        leaf=np.zeros((8,8,8),dtype=np.float32)
        leaf[g.bits[j].astype(bool)]=v
        for a in range(8):
            if y+a in targets:slices[targets[y+a],z:z+8,x:x+8]=leaf[:,a,:].T
    return slices.reshape(3,5,*shape[1:])

from types import SimpleNamespace as Row

class Slots(list):
    def __getitem__(self,key):
        if isinstance(key,str):
            return next(s for s in self if s.name==key)
        return super().__getitem__(key)
class Data:
    pass

def fake_material(f,m):
    result=Data()
    result.cycles=Row(volume_step_rate=1.)
    t=f.ptr(m,"nodetree")
    nodes,links=f.graph(t)
    pending={}
    sockets={}
    for n in nodes:
        node=Data()
        node.bl_idname=f.kind(n)
        node.is_active_output=bool(f.num(n,"flag") & 64)
        node.mute=bool(f.num(n,"flag") & 512)
        if node.bl_idname=="ShaderNodeMath":
            node.operation="MULTIPLY" if f.num(n,"custom1")==2 else "OTHER"
        node.inputs=Slots()
        for s in f.sockets(n):
            key=f.text(s,"name")
            val=None
            d=f.ptr(s,"default_value")
            if d and 'Float' in f.types[d[1]]:val=f.num(d,'value','f')
            elif d and 'RGBA' in f.types[d[1]]:val=f.num(d,'value','4f')
            elif d and 'String' in f.types[d[1]]:val=f.text(d,'value')
            sock=Row(name=key,default_value=val,is_linked=False,links=[])
            sockets[s]=sock
            node.inputs.append(sock)
        pending[n]=node
    for link in links:
        sock=sockets[f.ptr(link,"tosock")]
        sock.links.append(Row(from_node=pending[f.ptr(link,"fromnode")]))
        sock.is_linked=True
    result.node_tree=Row(nodes=list(pending.values()),animation_data=f.ptr(t,"adt"))
    result.animation_data=f.ptr(m,"adt")
    return result

def proxy(f):
    materials={}
    volumes={}
    objects=[]
    for ob in f.volume_objects():
        d=f.ptr(ob,"data")
        m=next(f.mats(d))
        if m not in materials:materials[m]=fake_material(f,m)
        if d not in volumes:
            data=Data()
            data.materials=[materials[m]]
            volumes[d]=data
        obj=Row(type="VOLUME",name=f.name(ob),data=volumes[d],source=ob)
        objects.append(obj)
    return Row(objects=objects),materials

def snapshot(m):
    return (m.cycles.volume_step_rate,tuple((n.bl_idname,tuple(s.default_value for s in n.inputs)) for n in m.node_tree.nodes))

