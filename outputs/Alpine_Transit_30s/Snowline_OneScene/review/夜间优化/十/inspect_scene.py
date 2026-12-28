"""仅用标准库顺序读取工程数据块。无应用导入，无工程回写。"""
import struct, re
from compression import zstd

def chunks(src):
    with zstd.open(src,'rb') as stream:
        def skip(n):
            while n:
                b=stream.read(min(n,1048576))
                if not b: raise EOFError()
                n-=len(b)
        assert stream.read(17).startswith(b'BLENDER1')
        while True:
            h=stream.read(32)
            if not h:break
            code,index,ptr,size,count,_=struct.unpack('<4siQQii',h)
            code=code.rstrip(b'\0').decode('ascii',errors='ignore')
            if code=='ENDB':break
            if size>512*1024**2:raise ValueError()
            left=size
            def take(n=None):
                nonlocal left
                n=left if n is None else min(n,left)
                left-=n
                return stream.read(n)
            yield code,index,ptr,size,count,take
            skip(left)

class DNA:
    def __init__(self,b):
        pos=0
        def get(n):
            nonlocal pos
            s=b[pos:pos+n];pos+=n
            return s
        def int4():return struct.unpack('<I',get(4))[0]
        def stringset(code):
            nonlocal pos
            assert get(4)==code
            items=[]
            for _ in range(int4()):
                i=b.index(b'\0',pos)
                items.append(get(i-pos+1)[:-1].decode())
            pos=(pos+3)&~3
            return items
        assert get(4)==b'SDNA'
        names=stringset(b'NAME')
        types=stringset(b'TYPE')
        assert get(4)==b'TLEN'
        lengths=struct.unpack('<%dH'%len(types),get(len(types)*2))
        pos=(pos+3)&~3
        assert get(4)==b'STRC'
        self.types=[];self.table={};self.lengths=dict(zip(types,lengths));self.bad=[]
        for _ in range(int4()):
            ty,n=struct.unpack('<HH',get(4))
            name=types[ty];self.types.append(name)
            fields={};offset=0
            for _ in range(n):
                t,k=struct.unpack('<HH',get(4));s=names[k]
                isptr='*' in s
                width=8 if isptr else lengths[t]
                for w in re.findall(r'\[(\d+)\]',s):width*=int(w)
                key=re.search(r'\w+',s).group()
                fields[key]=(offset,types[t],width,isptr)
                offset+=width
            if offset!=lengths[ty]:self.bad.append(name)
            self.table[name]=fields
    def field(self,ty,s):
        start=0
        for k in s.split('.'):
            offset,ty,n,ptr=self.table[ty][k]
            start+=offset
        return start,ty,n,ptr
    def get(self,b,ty,key,fmt=None):
        start,t,n,ptr=self.field(ty,key)
        if fmt=='s' or (not fmt and t=='char' and not ptr and n>1):
            return b[start:start+n].split(b'\0',1)[0].decode('utf-8',errors='replace')
        if fmt is None:
            code='Q' if ptr else {'float':'f','double':'d','int':'i','short':'h','char':'b','uchar':'B','int8_t':'b','uint8_t':'B','int16_t':'h','uint16_t':'H','uint32_t':'I','int32_t':'i','int64_t':'q','uint64_t':'Q','bool':'?' }[t]
            fmt=str(n//struct.calcsize('<'+code))+code
        result=struct.unpack_from('<'+fmt,b,start)
        return result[0] if len(result)==1 else result

def geometry(path,d,blocks,objects):
    wanted={d.get(blocks[o][2],'Object','data') for o in objects}
    local={};geo={};m=None
    def flush(m):
        if m not in wanted:return
        def fetch(p):
            if p in local:return local[p]
            if p in blocks:return blocks[p][2]
            return b''
        b=blocks[m][2]
        def get(k):return d.get(b,'Mesh',k)
        ptr=get('attribute_storage.dna_attributes')
        n=get('attribute_storage.dna_attributes_num')
        raw=fetch(ptr)
        attrs={}
        for i in range(min(n,len(raw)//24)):
            name,ty,domain,storage,addr=struct.unpack_from('<Qhbb4xQ',raw,i*24)
            nm=fetch(name).rstrip(b'\0')
            if nm in (b'position',b'.corner_vert') and not storage:
                header=fetch(addr)
                if len(header)!=32:continue
                address,_,length,_=struct.unpack('<4Q',header)
                attrs[nm]=fetch(address)
        points=attrs.get(b'position',b''); corner=attrs.get(b'.corner_vert',b'')
        offsets=fetch(get('poly_offset_indices'))
        if len(points)!=get('totvert')*12:return
        geo[m]=(points,corner,offsets,fetch(get('mat')))
    for code,index,ptr,size,count,take in chunks(path):
        if code!='DATA':
            flush(m)
            local={};m=ptr if code=='ME' and ptr in wanted else None
        elif m:
            local[ptr]=take()
    flush(m)
    return geo
