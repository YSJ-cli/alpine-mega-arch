"""Rebuild numerically, validate, then publish one immutable handoff pair."""
from audit import *
from ranges import build
from dense import test

def atomic_json(name,v):
    path=HERE/name
    tmp=HERE/(name+'.next')
    with tmp.open('w',encoding='utf8',newline='\n') as f:
        json.dump(v,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.flush();os.fsync(f.fileno())
    assert json.loads(tmp.read_text('utf8'))==v
    os.replace(tmp,path)

def numerical_check(z):
    # Make sure the original optical/inset cuts and diagonal convention agree.
    idx=np.unique(np.r_[0:810:11,359,809])
    raw=scan(Z,idx,False)
    errors=[]
    for c in [0,2]:
        use=BASE[idx,:,c+1]>10000
        e=abs(raw[:,:,c]-BASE[idx,:,c])[use]
        assert e.max()<1.e-9
        errors.append(float(e.max()))
    p=scan(z)
    report,cases=check(z,p,save=True)
    residual=test(z)
    assert not residual
    report.update(far_only_dense={'increment_deg':.125,'samples':810*2880,'failures':residual},
                  baseline_slope_errors=errors,
                  inputs_sha256={f.name:sha(f) for f in [FAR,OLD/'cameras.csv',OLD/'profile03.npz',OLD/'profile13.npz']})
    return report

def publish(z):
    dst=HERE/'far_r3.npz'
    ready=HERE/'ready.json'
    if dst.exists() or ready.exists():
        raise FileExistsError('Existing handoff is immutable')
    m=numerical_check(z)
    a=GRID.copy()
    a[:,:,2]=z
    tmp=HERE/'far_r3.next'
    with tmp.open('wb') as f:
        np.savez(f,xyz=a)
        f.flush();os.fsync(f.fileno())
    with np.load(tmp,allow_pickle=False) as d:
        assert d.files==['xyz'] and np.array_equal(a.view('u4'),d['xyz'].view('u4'))
        assert grid_report(d['xyz'])==m['grid']
    m['sha256']=sha(tmp)
    atomic_json('metrics.json',m)
    signature={'file':dst.name,'sha256':m['sha256'],'key':'xyz',
        'shape':list(a.shape),'dtype':'float32','space':'world','frames':810,'status':'ready',
        'bytes':tmp.stat().st_size,'only_z':True,'rendered':False,'audit':'metrics.json'}
    if dst.exists() or ready.exists():raise FileExistsError('Unexpected parallel handoff')
    os.rename(tmp,dst)
    assert sha(dst)==signature['sha256']
    atomic_json(ready.name,signature)
    print('released',signature['bytes'],len(signature['sha256']),signature['shape'],flush=True)

def verify(rebuild=False):
    ready=HERE/'ready.json'
    dst=HERE/'far_r3.npz'
    sig=json.loads(ready.read_text('utf8'))
    assert sha(dst)==sig['sha256'] and dst.stat().st_size==sig['bytes']
    with np.load(dst,allow_pickle=False) as item:
        assert item.files==['xyz']
        a=item['xyz']
    assert grid_report(a)==json.loads((HERE/'metrics.json').read_text('utf8'))['grid']
    if rebuild:
        z=build()
        assert np.array_equal(z.view('u4'),a[:,:,2].view('u4'))
        r,cases=check(z,scan(z))
        assert r['shots']==json.loads((HERE/'metrics.json').read_text('utf8'))['shots']
        assert not test(z)
    print('verified',a.shape,a.dtype,'rebuild',rebuild)

if __name__=='__main__':
    import argparse
    args=argparse.ArgumentParser()
    args.add_argument('mode',choices=['publish','verify','rebuild'])
    mode=args.parse_args().mode
    if mode=='publish':publish(build())
    else:verify(mode=='rebuild')
