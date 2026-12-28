"""只读检查场景数据块。不会导入三维应用，亦不会写出场景数据。"""
import struct, re, math, os
from pathlib import Path
from compression import zstd
from collections import defaultdict
def blocks(file, wanted):
    with zstd.open(file,'rb') as stream:
        if stream.read(17)[:9]!=b'BLENDER17': raise ValueError('场景版本不符')
        while True:
            b=stream.read(32)
            if len(b)!=32:raise ValueError('场景不完整')
            code,dna,addr,size,count=struct.unpack('<4sIQQQ',b)
            code=code.rstrip(b'\0').decode('ascii')
            if code=='ENDB': break
            if size>8*1024**3:raise ValueError('数据长度异常')
            if wanted(code,dna,addr,size,count):
                data=stream.read(size)
                if len(data)!=size:raise ValueError('数据不完整')
                yield code,dna,addr,count,data
            else:
                while size:
                    n=min(1024*1024,size)
                    if len(stream.read(n))!=n:raise ValueError('数据不完整')
                    size-=n
def schema(raw):
    p=0
    def take(n):
        nonlocal p
        p+=n
        return raw[p-n:p]
    def u32():return struct.unpack('<I',take(4))[0]
    def u16():return struct.unpack('<H',take(2))[0]
    def pad():take((-p)%4)
    def strings():
        out=[]
        for _ in range(u32()):
            out.append(take(raw.index(b'\0',p)+1-p)[:-1].decode('utf8'))
        pad()
        return out
    if take(8)!=b'SDNANAME':raise ValueError
    names=strings()
    if take(4)!=b'TYPE':raise ValueError
    types=strings()
    if take(4)!=b'TLEN':raise ValueError
    sizes=[u16() for x in types];pad()
    if take(4)!=b'STRC':raise ValueError
    info={};order=[];diff=[]
    for _ in range(u32()):
        i=u16(); t=types[i]; order.append(t);fields={};offset=0
        for a in range(u16()):
            j=u16();name=names[u16()]
            n=math.prod(map(int,re.findall(r'\[(\d+)\]',name)))
            ptr='*' in name.split('[')[0]
            size=n*(8 if ptr else sizes[j])
            key=re.search(r'[a-zA-Z_]\w*',name)[0]
            fields[key]=(offset,types[j],size,ptr)
            offset+=size
        info[t]=fields
        if offset!=sizes[i]:diff.append(t)
    return info,order,diff
def source(root):
    root=Path(root)
    candidates=[f for f in root.glob('*.blend') if f.stat().st_size>830000000 and any(f.name in s.read_text('utf-8-sig',errors='ignore') for s in root.glob('*/*.py'))]
    if len(candidates)!=1:raise ValueError('无法唯一确认工作场景')
    return candidates[0]

def extract(file,extras=()):
    if os.name=='nt':
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
    records={}
    codes={'LA','OB','SC','MA','CA','WO','NT','GR','AC','ME'}
    mask=set(extras)
    def wanted(code,dna,addr,size,count):
        return code in codes or code=='DNA1' or (code=='DATA' and (dna in mask or (dna==0 and size<=512 and -1 in mask)))
    for code,dna,addr,count,data in blocks(file,wanted):
        if code=='DNA1':info,order,diff=schema(data)
        else: records[addr]=(dna,count,data)
    if diff:raise ValueError('结构未验证')
    return Data(records, info, order)
class Data:
    def __init__(self,records,info,order):
        self.r=records;self.info=info;self.order=order
        self.by=defaultdict(list)
        for addr,(dna,count,data) in records.items():self.by[order[dna]].append(addr)
    def get(self,addr,name,mode=None,at=0):
        if not addr or addr not in self.r:return None
        dna,count,data=self.r[addr];t=self.order[dna];pos=at
        for key in name.split('.'):
            if key not in self.info.get(t,{}):return None
            off,t,n,ptr=self.info[t][key];pos+=off
        if mode=='bytes':return data[pos:pos+n]
        if ptr:mode='Q'
        if mode==None and t=='char' and n>1:return data[pos:pos+n].split(b'\0')[0].decode('utf8','replace')
        fmt=mode or {'float':'f','int':'i','short':'h','char':'b','uchar':'B','int8_t':'b','uint8_t':'B','int16_t':'h','uint16_t':'H','int32_t':'i','uint32_t':'I','unsigned int':'I','uint64_t':'Q','int64_t':'q','double':'d','bool':'?'}.get(t)
        if not fmt:return None
        a=struct.unpack_from('<'+fmt*(n//struct.calcsize('<'+fmt)),data,pos)
        return a[0] if len(a)==1 else a
    def name(self,addr):
        return (self.get(addr,'id.name') or '')[2:]
    def chain(self,addr,field):
        cur=self.get(addr,field+'.first')
        seen=set()
        while cur and cur in self.r and cur not in seen:
            yield cur;seen.add(cur);cur=self.get(cur,'next')

def mesh_data(file,targets,extra=None):
    """同一局部指针可在另一网格的序列化过程中重复使用。仅在所属网格内解引用。"""
    group=None
    selected=set(targets)
    def wanted(code,dna,addr,size,count):
        nonlocal group
        if extra is not None and addr in extra:return True
        if code!='DATA':
            group=addr if code=='ME' and addr in selected else None
        return group is not None and size<3000000
    result={q:{} for q in selected}
    for code,dna,addr,count,data in blocks(file,wanted):
        if extra is not None and addr in extra:
            nxt=struct.unpack_from("<Q",data)[0]
            extra[addr]=(dna,nxt)
            if nxt:extra.setdefault(nxt,None)
        else:result[group][addr]=(dna,count,data)
    return result
