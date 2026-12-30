"""Read only the two tracks, triangle indices, and the declared world axis."""
import os, ctypes, json
from pathlib import Path
if os.name == 'nt':
    k=ctypes.windll.kernel32
    me=ctypes.c_void_p(-1)
    a,b=ctypes.c_size_t(),ctypes.c_size_t()
    assert k.GetProcessAffinityMask(me,ctypes.byref(a),ctypes.byref(b))
    avail=a.value
    mask=avail & -avail
    other=avail-mask
    assert k.SetProcessAffinityMask(me,ctypes.c_size_t(mask|(other & -other)))
    k.SetPriorityClass(me,0x4000)
import numpy as np

def prepare():
    base=Path(os.environ['NINE'])
    old=Path(os.environ['OLD'])
    wind=Path(os.environ['SNOWDIR']).parent/'wind'/'axis.json'
    h=np.array(json.loads(wind.read_text('utf-8-sig'))['axis'])
    assert np.allclose(h,[np.cos(np.deg2rad(75)),-np.sin(np.deg2rad(75)),0])
    with np.load(old/'glass.npz',allow_pickle=False) as g,np.load(base/'basis.npz',allow_pickle=False) as d,np.load(base/'formal.npz',allow_pickle=False) as s:
        v,t=d['glass'],g['t']
        assert v.shape==(3551,3) and np.array_equal(g['v'][:,:3],v)
        assert t.shape==(6864,3) and set(map(tuple,t[:,1:]-t[:,:1]))=={(53,54),(54,1)}
        out=dict(v=v,t=t,h=h)
        for name,source,n in [('03',s,360),('13',d,450)]:
            for key,w in (('pos',3),('quat',4),('eye',3),('view',4)):
                a=source[key]
                assert a.shape==(n,w) and np.isfinite(a).all()
                out[key+name]=a
    with Path(__file__).with_name('canopy.npz').open('xb') as fp: np.savez_compressed(fp,**out)
if __name__=='__main__': prepare()
