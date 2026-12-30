from source import *
import numpy as np,time
def run(shot):
    started=time.time()
    module=api()
    bind=module.Cockpit(shot,left_extra=.25,oblique=1.,right_rate=138.)
    with np.load(D/f'check/surface{shot}.npz') as surf:bind.check_surface(surf['v'],surf['t'])
    fl=bind.component.storm.flight
    report={}
    for i,f in enumerate(range(fl.first,fl.last+1)):
        rw=np.eye(4);rw[:3,3]=fl.pos[i];rw[:3,:3]=fl.R[i]
        eye,ori=fl.camera(f)
        local=np.eye(4);local[:3,3]=eye;local[:3,:3]=ori
        cw=rw@local
        parts=list(module.packed(bind.evaluate(f,rw,cw,fps=30.,lens_mm=17.8,sensor_mm=36.,aspect=16/9)))
        need([q['kind'] for q in parts]==list(module.FINISH),'empty part')
        arrays={}; sizes=[]
        for p in parts:
            sizes.append([len(p['vertices']),len(p['triangles'])])
            for key,short in zip(('vertices','triangles','opacity','event_id'),'vtae'):
                q=p[key]
                need(np.isfinite(q).all(),'numeric')
                arrays[p['kind']+'_'+short]=q
        dest=D/f'data/{f:04}.npz'
        if not dest.exists():
            np.savez(dest,**arrays)
        else:
            with np.load(dest) as old:need(all(np.array_equal(a,old[k]) for k,a in arrays.items()),'repeat mismatch')
        report[str(f)]={'sha':sha(dest),'sizes':sizes,'bytes':dest.stat().st_size}
        if i%25==0 or f==fl.last:
            write(D/f'check/frames{shot}.json',report)
            print(shot,f,sizes,round(time.time()-started,1),flush=True)
    need(not bind.evaluate(fl.last+1,rw,cw,fps=30,lens_mm=17.8,sensor_mm=36,aspect=16/9),'cut')
if __name__=='__main__':run(sys.argv[1])
