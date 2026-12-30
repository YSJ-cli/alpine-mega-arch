import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path.cwd()))
from audit3 import *
from ctypes import windll,create_string_buffer,c_uint64
def freegb():
    m=create_string_buffer(64);m[0]=64
    windll.kernel32.GlobalMemoryStatusEx(m)
    return round(c_uint64.from_buffer(m,16).value/2**30,2)
need(not Y.exists(),'never overwrite')
preflight()
s=start(B)
pre=read(D/'check/baseline.json')
need(ids()==pre['ids'] and assets()==pre['assets'],'09B unchanged')
stage('before flow',freegb())
times(s,1006)
air,pics=flow.add_flow(s)
b.context.view_layer.update()
stage('flow',confirm_flow(s,pre))
tw.install(s)
for z in pre['frames']:
    if z['frame'] in (1392,1393,1486,1578,1579,1006,313):
        times(s,z['frame']);tw.check(s,z['frame'],z['sun'])
stage('light OK')
col,tree,pr=factory(s)
stage('lenses')
sigs={};samples=[]
for sh,(lo,hi) in lens.CUTS.items():
    rig=s.objects[cp.SHOTS[sh][3]]
    frames=read(D/f'check/frames{sh}.json')
    table=read(D/f'check/flight{sh}.json')
    need(len(table)==len(frames)==hi-lo+1,'calibration')
    for f in range(lo,hi+1):
        path=D/f'data/{f:04}.npz'
        need(table[f-lo][0]==f and sha(path)==frames[str(f)]['sha'],'data content')
        o=new_packet(f,col,rig,tree,pr)
        sigs[str(f)]=rawhash(*arrays(f))
        if f in (313,1858):
            times(s,f)
            samples.append(compare_mesh(o,f))
        if (f-lo)%60==0:
            stage('packet',f,freegb())
            need(freegb()>1.,'memory guard')
stage('registered',len(sigs),freegb())
sigs['lens']={sh:lens_sig(db.objects[LENS+sh]) for sh in lens.CUTS}
write(D/'check/packet_signatures.json',sigs)
times(s,313)
check=inventory(s,pre['ids'])
check['original_flow']=[False,False]
compare_records(pre['inventory'],check,'memory')
need(s.camera.name==cp.SHOTS['03'][2],'return 313')
stage('save start',freegb())
need(not Y.exists() and str(Y.parent)==str(D),'exclusive save')
need('FINISHED' in b.ops.wm.save_as_mainfile(filepath=str(Y),check_existing=True,compress=True,relative_remap=False),'save')
stage('save finished',Y.stat().st_size,freegb())
write(D/'check/saved.json',dict(sha256=sha(Y),bytes=Y.stat().st_size,frames=810,samples=samples,verified=False))
stage('receipt')


