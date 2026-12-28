"""只读抽取本工程压缩块内的节点、时间线、相机曲线和日光。无需三维应用。"""
import collections,json,math,pathlib,re
P=pathlib.Path
d=P(__file__).resolve().parent
rev=d.parent.parent
root=rev.parent
def read(p):
 return p.read_text(encoding="utf-8-sig")
import compression.zstd as z,struct,bisect,functools
class Reader:
 def __init__(self,p):
  self.f=p.open('rb');f=self.f
  f.seek(-9,2);n,flags,magic=struct.unpack('<IBI',f.read(9));assert magic==0x8F92EAB1
  fmt='<II'+('I' if flags&128 else '')
  f.seek(-9-n*struct.calcsize(fmt),2)
  self.c=[0];self.u=[0];self.bytes=0;self.calls=0
  for a,b,*_ in struct.iter_unpack(fmt,f.read(n*struct.calcsize(fmt))):
   self.c.append(self.c[-1]+a);self.u.append(self.u[-1]+b)
 @functools.lru_cache(maxsize=16)
 def chunk(self,i):
  self.f.seek(self.c[i]);self.bytes+=self.c[i+1]-self.c[i];self.calls+=1
  return z.decompress(self.f.read(self.c[i+1]-self.c[i]))
 def get(self,o,n):
  i=bisect.bisect_right(self.u,o)-1
  if self.u[i+1]>=o+n:return self.chunk(i)[o-self.u[i]:o-self.u[i]+n]
  return self.chunk(i)[o-self.u[i]:]+self.get(self.u[i+1],o+n-self.u[i+1])
fs=sorted(root.glob('*.blend'),key=lambda p:p.stat().st_size)
class Blend(Reader):
 def __init__(self,p):
  super().__init__(p)
  tail=self.get(self.u[-1]-400000,400000);self.dna(tail[tail.rfind(b'SDNANAME'):])
  self.blocks={}; self.bytype=collections.defaultdict(list)
  o=17
  while o<self.u[-1]:
   head=self.get(o,32); code,sd,addr,n,count=struct.unpack('<4sIQqq',head)
   assert 0<=n<=self.u[-1]-o-32 and 0<=sd<len(self.types)
   tp=self.types[sd]; self.blocks[addr]=(tp,o+32,n,count)
   if tp in ('World','Scene','bNodeTree','Object','Light','Lamp','Camera','Image','Material','bNode','Collection'):self.bytype[tp].append(addr)
   o+=32+n
  assert o==self.u[-1]
 def dna(self,b):
  def i(o):return struct.unpack_from('<I',b,o)[0]
  def h(o):return struct.unpack_from('<H',b,o)[0]
  def strings(o):
   n=i(o+4);q=o+8;out=[]
   for x in range(n):
    e=b.index(b'\0',q);out.append(b[q:e].decode());q=e+1
   return out,(q+3)&~3
  names,q=strings(4);types,q=strings(q);assert b[q:q+4]==b'TLEN';q+=4
  sizes=[h(q+i*2) for i in range(len(types))];q=(q+2*len(types)+3)&~3
  assert b[q:q+4]==b'STRC'
  self.types=[];self.layout={};self.size=dict(zip(types,sizes));self.bad=set()
  n=i(q+4);q+=8
  for _ in range(n):
   t=types[h(q)];nf=h(q+2);q+=4;off=0;self.types.append(t);self.layout[t]={}
   for j in range(nf):
    ty=types[h(q)];name=names[h(q+2)];q+=4
    ptr='*' in name;count=math.prod(int(k) for k in re.findall(r'\[(\d+)\]',name))
    key=name.split('[')[0].lstrip('*')
    self.layout[t][key]=(off,ty,ptr,count)
    off+=(8 if ptr else self.size[ty])*count
   if off!=self.size[t]:self.bad.add(t)
 def val(self,a,key,t=None,base=None):
  if base is None:t,base,_,_=self.blocks[a]
  assert t not in self.bad
  k,_,rest=key.partition('.');o,ty,ptr,n=self.layout[t][k];pos=base+o
  if rest:return self.val(a,rest,ty,pos)
  if ty=='char' and not ptr and n>1:return self.get(pos,n).split(b'\0')[0].decode(errors='ignore')
  fmt='Q' if ptr else {'float':'f','double':'d','int8_t':'b','int16_t':'h','int':'i','short':'h','int32_t':'i','char':'b'}.get(ty,{1:'B',2:'H',4:'I',8:'Q'}.get(self.size[ty]))
  if not fmt:return ty
  v=struct.unpack('<'+str(n)+fmt,self.get(pos,n*struct.calcsize('<'+fmt)))
  return v[0] if n==1 else list(v)
 def name(self,a):return self.val(a,'id.name')[2:]
 def chain(self,a,key):
  q=self.val(a,key+'.first');seen=set()
  while q and q not in seen:
   seen.add(q);yield q;q=self.val(q,'next')
assert len(fs)==2
b=Blend(fs[-1]);world=b.bytype['World'][0];nt=b.val(world,'nodetree');ns=list(b.chain(nt,'nodes'))
ins={i:list(b.chain(n,'inputs')) for i,n in enumerate(ns)}
outs={i:list(b.chain(n,'outputs')) for i,n in enumerate(ns)}
links={}
for q in b.chain(nt,'links'):
 a,c=(ns.index(b.val(q,k)) for k in ('fromnode','tonode'))
 links[c,ins[c].index(b.val(q,'tosock'))]=(a,outs[a].index(b.val(q,'fromsock')))
def default(q):
 x=b.val(q,'default_value')
 if x and x in b.blocks and 'value' in b.layout[b.blocks[x][0]]:return b.val(x,'value')
def out(i):return b.val(ns[i],'idname').replace('ShaderNode','')
def op(i):return b.val(ns[i],'custom1')
sc=b.bytype['Scene'][0];markers=list(b.chain(sc,'markers'))
def cam(idx):return b.val(markers[idx],'camera')
def arr(ptr):
 tp,o,n,count=b.blocks[ptr]
 assert 0<n<1000000 and n%8==0
 return struct.unpack('<%dQ'%(n//8),b.get(o,n))
def ptrs(a,k):return arr(b.val(a,k))
def act(a):return b.val(b.val(a,'adt'),'action')
def curves(c):
 action=act(c);adt=b.val(c,'adt');assert b.val(action,'layer_array_num')==1
 ks=ptrs(action,'strip_keyframe_data_array');assert len(ks)==1
 bag,=[bag for bag in ptrs(ks[0],'channelbag_array') if b.val(bag,'slot_handle')==b.val(adt,'slot_handle')]
 fcs=ptrs(bag,'fcurve_array');out={}
 for fc in fcs:
  key=b.val(fc,'rna_path');t,offset,n,_=b.blocks[key];name=b.get(offset,n).split(b'\0')[0].decode()
  if name not in ('rotation_quaternion','lens','shift_x','shift_y','sensor_width','sensor_height'):continue
  q=b.val(fc,'bezt');m=b.val(fc,'totvert');t,o,n,count=b.blocks[q]
  assert all(b.val(q,'ipo',t,o+b.size[t]*i)==1 for i in range(m-1))
  vs=[b.val(q,'vec',t,o+b.size[t]*i) for i in range(m)]
  out[name,b.val(fc,'array_index')]={int(v[3]):v[4] for v in vs}
 return out
def sample(idx):
 c=cam(idx);cd=b.val(c,'data');cs=curves(c);lens=curves(cd);start=b.val(markers[idx],'frame');end=b.val(markers[idx+1],'frame')
 assert all(x[0]=='lens' or all(v==0 for v in lens[x].values()) for x in lens)
 assert all(set(range(start,end))==set(cs['rotation_quaternion',i]) for i in range(4))
 assert set(range(start,end))==set(lens['lens',0])
 return [[k,*[cs['rotation_quaternion',i][k] for i in range(4)],lens.get(('lens',0),{}).get(k,b.val(cd,'lens'))] for k in range(start,end)]
def unit(v):
 m=math.hypot(*v);return [x/m for x in v]
def basis(q):
 w,x,y,z=unit(q)
 return [[1-2*y*y-2*z*z,2*(x*y+w*z),2*(x*z-w*y)],[2*(x*y-w*z),1-2*x*x-2*z*z,2*(y*z+w*x)],[-2*(x*z+w*y),-2*(y*z-w*x),-1+2*x*x+2*y*y]]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def project(row,d):
 f,*q,l=row;r,u,v=basis(q)
 x,y,z=[dot(w,d) for w in (r,u,v)]
 t=18/l;s=t*9/16
 return [x/t/z,y/s/z,z,math.degrees(math.acos(min(1,max(-1,z))))]
def ray(row,x,y):
 f,*q,l=row;r,u,v=basis(q)
 return unit([c+18/l*(x*a+y*9/16*b) for a,b,c in zip(r,u,v)])
def direction(i):return unit(default(ins[i][1])[:3])
def sunlight():
 lamp,=[ob for ob in b.bytype['Object'] if b.val(ob,'type')==10 and b.val(b.val(ob,'data'),'type')==1]
 assert not b.val(lamp,'parent') and not b.val(lamp,'adt') and not list(b.chain(lamp,'constraints'))
 x,y,z=b.val(lamp,'rot');assert abs(y)<1e-5
 return [math.sin(x)*math.sin(z),-math.sin(x)*math.cos(z),math.cos(x)]

def recorded():
 # 只读审阅数据，按采样结构定位，不依赖文件排序或对象名。
 tables=[]
 for p in rev.glob("*.json"):
  if not (15000<p.stat().st_size<120000): continue
  a=json.loads(read(p))
  if isinstance(a,dict):
   s=a.get("samples")
   if isinstance(s,dict) and all(isinstance(s.get(str(k)),dict) and 'view' in s[str(k)] for k in (601,640,1498,1578)):
    tables.append(s)
 assert len(tables)==1
 return tables[0]

def measured(rows):
 table=recorded()
 errors=[]
 for f in (601,640,1498,1578):
  x=table[str(f)]
  row=rows[f]
  assert x['camera']==b.name(cam(3 if f<=690 else 10))
  assert abs(x['lens']-row[-1])<.0001
  right,up,forward=basis(row[1:-1])
  mat=x['view']
  errors.append(max(abs(mat[i][j]-v) for j,col in enumerate((right,up,[-a for a in forward])) for i,v in enumerate(col)))
 assert max(errors)<.00001
 return max(errors)

def inspect():
 assert len(ns)==168 and len(links)==209
 assert b.val(sc,'world')==world and not b.val(nt,'adt')
 assert b.val(sc,'r.xsch')/b.val(sc,'r.ysch')==16/9
 for which in (3,10):
  c=cam(which)
  cd=b.val(c,'data')
  assert b.val(cd,'type')==0 and b.val(cd,'sensor_fit')==1 and b.val(cd,'sensor_x')==36
  assert not b.val(c,'parent') and not list(b.chain(c,'constraints')) and b.val(c,'rotmode')==0
  assert b.val(c,'dquat')==[1,0,0,0] and b.val(c,'size')==[1,1,1]
 assert b.val(outs[2][0],'name')=='Generated'
 assert b.val(outs[32][0],'name')=='Is Camera Ray'
 assert all(b.val(ns[j],'custom2')==1 for j in (36,43,81,153,156))
 assert all(not (b.val(ns[i],'flag') & (1<<9)) for i in (34,39,41,59,79,97,103,124,158,162))
 assert all(links[i,0]==(2,0) for i in (34,41,79,124))
 assert links[33,0]==(32,0) and links[33,1]==(28,0) and links[33,2]==(29,0)
 assert links[163,1]==(162,0) and links[163,2]==(105,0)
 assert abs(default(ins[163][0])-.06)<1e-5
 assert links[0,0]==(33,0)
 assert all(b.val(ns[i],'custom1')==1 for i in (39,103,158,162))
 return sample(3),sample(10),sunlight()
