import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path.cwd()))
from host import *
s=start(B)
t=s.world.node_tree
def chans(o):
    a=o.animation_data.action
    return [[fc.data_path,fc.array_index,len(fc.keyframe_points)] for la in a.layers for st in la.strips for bag in st.channelbags for fc in bag.fcurves]
def inspect(s):
    sun=s.objects[c.SUN]
    ns=t.nodes
    def conn(sock):return [l.from_node.name for l in sock.links]
    def val(n):
        return [[conn(i) if i.is_linked else (list(i.default_value) if hasattr(i.default_value,'__len__') else i.default_value)] for i in n.inputs if hasattr(i,'default_value')]
    return {'sun':chans(sun),'data':chans(sun.data),'world':chans(t),'known':{k:s.get(k) for k in c.VALUES},
          'nodes':{n.name:[n.type,val(n)] for n in ns if n.name in light.DOT+('迎塔 · 光心右移 12%','低日 · 水平切线','前半球','11 · 迎塔逆光','Background.001','World Output','Sky Texture','透云余晖','冰雾散射') or any(ord(k)>127 for k in n.name)},
          'gain':[[v.name,v.targets[0].data_path] for v in sun.data.animation_data.drivers[0].driver.variables],
          'inst':sum(bool(getattr(x,'library_weak_reference',None)) for x in db.objects),
          'available':{'packed_volumes':sum(bool(x.packed_file) for x in db.volumes),'linked':sum(bool(x.library) for x in db.objects)}}
s.frame_set(1486)
write(D/'check/scene11.json',inspect(s))
stage('survey')
mod=api()
for sh,(lo,hi) in lens.CUTS.items():
    bind=mod.Cockpit(sh)
    with np.load(D/f'check/surface{sh}.npz') as geo:bind.check_surface(geo['v'],geo['t'])
    fl=bind.component.storm.flight
    table=[]
    for f in range(lo,hi+1):
        s.frame_set(f)
        r,w,p=mounts(s,sh,f)
        i=f-lo
        eye,q=fl.camera(f)
        errors=[np.linalg.norm(r[:3,3]-fl.pos[i]),np.abs(r[:3,:3]-fl.R[i]).max(),np.linalg.norm(w[:3,3]-r[:3,3]-r[:3,:3]@eye),np.abs(w[:3,:3]-r[:3,:3]@q).max()]
        need(np.all(np.asarray(errors)<[.035,.002,.005,.002]),'motion mismatch')
        need(np.allclose([p['fps'],p['lens_mm'],p['sensor_mm'],p['aspect'],*p['shift']],[30.,17.8,36,16/9,0,0],rtol=0,atol=.0001),'frustum')
        band=s.objects[hh.SNOW].data.attributes['sl_spin'].data[f].vector
        need(round(band[0])==int(sh) and band[2]==13,'weather band')
        table.append([f,r.tolist(),w.tolist(),p,errors])
        if i%75==0:stage('flight',sh,f)
    write(D/f'check/flight{sh}.json',table)
stage('trajectories OK')
