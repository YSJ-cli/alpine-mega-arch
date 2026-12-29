"""Use Blender's evaluated transforms for a small structural reference model."""
from pathlib import Path
import json, numpy as np, base64, collections,shutil,hashlib
here=Path(__file__).parent
get=lambda p: json.loads((here/p).read_text(encoding='utf8'))
templates,batches=get('instances.json')
_,raw=get('bridge-data.json')
data=get('scene-air.json')
assert data==get('kit-air.json')
verts=[];faces=[];lines=[]; offset=0
def add(points,idx):
    global offset
    verts.append(points);faces.append(idx+offset);offset+=len(points)
idx=np.array([[0,1,2],[0,2,3],[4,7,6],[4,6,5],[0,4,5],[0,5,1],[2,6,7],[2,7,3],[0,3,7],[0,7,4],[1,5,6],[1,6,2]])
counts=collections.Counter()
for c,n,m,b in batches:
    if c.startswith('61 '):continue
    mat=np.array(b)
    bb=np.array(templates[m])
    dims=np.linalg.norm(mat[:,:,:3],axis=1)*np.ptp(bb,axis=0)
    r=mat[:,:,3]
    sort=np.sort(dims,axis=1)
    keep=((sort[:,2]>=7)&(sort[:,1]>=0.68) | (sort[:,1]>=2.1)) & (abs(r[:,0])<990)&(abs(r[:,1])<740)&(r[:,2]>-180)&(r[:,2]<520)
    if not keep.any():continue
    P=(bb@mat[keep,:,:3].transpose(0,2,1))+r[keep,None,:]
    counts[c[:2]]+=len(P)
    add(P.reshape(-1,3),(idx[None,:,:]+(8*np.arange(len(P)))[:,None,None]).reshape(-1,3))
    for box,dim in zip(P,dims[keep]):
        axis=dim.argmax()
        if dim[axis]<18:continue
        hexa=[[0,1,2,3],[0,1,4,5],[0,3,4,7]][axis]
        lines.append([box[hexa].mean(axis=0),box[list(set(range(8))-set(hexa))].mean(axis=0)])
for n,v,f in raw:
    if len(v)<2 or max(abs(t) for t in v[0][:2])>1030: continue
    p=np.array(v); dim=np.ptp(p,axis=0)
    if max(dim)<6:continue
    if type(f)==list:
        if not f:continue
        add(p,np.array(f))
        if max(dim)>70:
            for i,j,k in f:lines.append([p[i],p[j]])
    elif max(dim)>27:
        k=4 if len(p)>90 else 2 if len(p)>20 else 1
        q=p[list(range(0,len(p)-1,k))+[len(p)-1]]
        lines.extend(list(zip(q[:-1],q[1:])))
def encode(a,typ):
    return base64.b64encode(np.asarray(a,dtype=typ).tobytes()).decode()
v=np.concatenate(verts);t=np.concatenate(faces);l=np.array(lines)
print('counts',counts,'vertices',v.shape,'faces',t.shape,'lines',l.shape,'range',v.min(axis=0),v.max(axis=0))
assert np.abs(v).max()<2047 and np.abs(l).max()<2047 and t.max()<len(v)
out=here/'viewer';out.mkdir(exist_ok=True)
content='const AIR='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';\nconst MODEL='+json.dumps([encode((v*16).round(),'<i2'),encode(t,'<u4'),encode((l*16).round(),'<i2')])+';'
(out/'model.js').write_text(content,encoding='utf8')
r=Path('D:/巨构查阅/制作交接-5857916/outputs')
source=r/'雪线巨拱_贴壁气流/03_多镜头实验/雪线巨拱_贴壁流雾_双镜联看.mp4'
assert hashlib.sha256(source.read_bytes()).hexdigest()==get('video-check.json')[2]['sha256']
shutil.copyfile(source,out/'air.mp4')
for i in [1,2]:
    f=here/f'shot-{i}.jpg'
    assert 0<f.stat().st_size<1_000_000
    shutil.copyfile(f,out/f.name)

