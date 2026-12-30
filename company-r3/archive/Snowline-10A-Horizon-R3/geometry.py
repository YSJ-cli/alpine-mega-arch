"""Independent numerical profile overlay. Only the old camera and profile tables are read."""
from pathlib import Path
import os
HERE = Path(__file__).resolve().parent
RECEIPT = HERE.parent / 'Snowline-Receipt'
TEMP = RECEIPT / 'Control/Temp'
if os.name != 'nt' or HERE.drive.upper() != 'D:' or Path.cwd().resolve() != RECEIPT.resolve():
    raise RuntimeError('Run from the D receipt directory')
for k in ('TEMP','TMP','TMPDIR','XDG_CACHE_HOME','PSModuleAnalysisCachePath','DOTNET_CLI_HOME','MPLCONFIGDIR','XDG_CONFIG_HOME'):
    os.environ[k] = str(TEMP if k!='PSModuleAnalysisCachePath' else TEMP/'FarModuleCache')
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS','DOTNET_PROCESSOR_COUNT'):
    os.environ[k] = '2'
os.environ.update(POWERSHELL_TELEMETRY_OPTOUT='1',POWERSHELL_UPDATECHECK='Off',
                  DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_EnableDiagnostics='0',
                  DOTNET_TieredCompilation='0',PYTHONDONTWRITEBYTECODE='1')
import subprocess, io, struct, json, shutil
import numpy as np
from scipy.spatial.transform import Rotation

OLD=HERE.parent/'Snowline-10A-FlightCheck-R2'
FAR=RECEIPT/'received-99b4618/checkpoint-1229/巨构/山体08/far_data.npz'
AZ=np.arange(720)*.5
XY=np.array([np.cos(np.radians(AZ)),np.sin(np.radians(AZ))])
CAMS=np.loadtxt(OLD/'cameras.csv',skiprows=1,delimiter=',')
FR=CAMS[:,1].astype(int)
assert np.array_equal(FR,np.r_[241:601,1633:2083])
assert np.all(CAMS[:,20]==17.8) and np.all(CAMS[:,22]==np.where(FR<1000,18000,68000))
EYE=CAMS[:,2:5]
ROT=np.stack((CAMS[:,8:11],CAMS[:,11:14],-CAMS[:,5:8]),axis=2)
assert np.max(abs(ROT.transpose(0,2,1)@ROT-np.eye(3))) < 1.e-12
CUTS={'03':slice(0,360),'13':slice(360,810)}
def old_profiles(k):
    with np.load(OLD/f'profile{k}.npz',allow_pickle=False) as f:
        assert np.array_equal(f['frames'], FR[CUTS[k]])
        return f['samples']
BASE=np.concatenate([old_profiles(k) for k in CUTS])
with np.load(FAR,allow_pickle=False) as src:
    GRID=src['xyz']
X,Y,Z=GRID[0,:,0].astype(float),GRID[:,0,1].astype(float),GRID[:,:,2]
assert GRID.shape==(1499,1492,3) and GRID.dtype==np.float32 and np.isfinite(GRID).all()
assert np.all(X==GRID[:,:,0]) and np.all(Y[:,None]==GRID[:,:,1])
assert all(a[0]==-21000 and a[-1]==21000 and np.all(np.diff(a)>0) for a in [X,Y])

def scan(z,idx=None,baseline=True,offset=0.,bearings=None,centre=False):
    """Run one serial traversal. A second CPU is available for data conversion."""
    if idx is None: idx=np.arange(len(FR))
    w=io.BytesIO()
    def emit(data,kind='<f8'):w.write(np.ascontiguousarray(data,dtype=kind).tobytes())
    assert not offset or not baseline
    dirs=XY if not offset else np.array([np.cos(np.radians(AZ+offset)),np.sin(np.radians(AZ+offset))])
    if bearings is not None:
        assert not baseline and bearings.shape==AZ.shape
        dirs=np.array([np.cos(np.radians(bearings)),np.sin(np.radians(bearings))])
    emit([len(X),len(Y)],'<i4');emit(X);emit(Y);emit([len(AZ)],'<i4');emit(dirs)
    emit([len(idx)],'<i4');emit(z,'<f4')
    for i in idx:
        emit(CAMS[i,[2,3,4,5,6,7,22]])
        emit(BASE[i,:,:5] if baseline else np.full((len(AZ),5),-1.e6))
    emit([0],'<i4')
    cmd="$ErrorActionPreference='Stop';Add-Type -Path $env:FAR_CS -CompilerOptions '/optimize+'; [FarProfile]::Run()"
    q=subprocess.run([shutil.which('pwsh'),'-NoProfile','-NonInteractive','-NoLogo','-Command',cmd],
        input=w.getvalue(),capture_output=True,env=dict(os.environ,FAR_CS=str(HERE/'Profile.cs'),
            FAR_CENTRE=str(int(centre))),timeout=240)
    if q.returncode:
        import re
        raise RuntimeError('Profile worker failed '+str(q.returncode)+' '+str(re.findall(rb'CS[0-9]{4}',q.stderr)[:4]))
    out=np.frombuffer(q.stdout,'<f8').reshape(len(idx),len(AZ),9)
    assert np.isfinite(out).all()
    return out

def deg(slope):return np.degrees(np.arctan(slope))
def inview(v):
    a,b,d=v.transpose(2,0,1)
    return (d<0)&(abs(a)<=-d*18/17.8+1e-8)&(abs(b)<=-d*10.125/17.8+1e-8)

def views(p,idx):
    local=np.stack([np.broadcast_to(q,p.shape[:2]) for q in XY]+[p[:,:,0]],axis=2)@ROT[idx]
    visible=inview(local)
    extra=np.zeros_like(visible)
    for yaw in [-30,0,30]:
        for pitch in [-20,0,10]:
            extra |= inview(local@Rotation.from_euler('YX',[yaw,pitch],degrees=True).as_matrix())
    rear=abs((AZ[None,:]-CAMS[idx,16,None]+180)%360-180)>=120
    return visible,extra&~visible,rear,-local[:,:,2]*p[:,:,1]

if __name__=='__main__':
    idx=np.arange(0,810,12)
    old=BASE[idx]
    new=scan(Z,idx,False)
    # Independent scan starts well beyond all non-far surfaces.
    for c in [0,2,4]:
        print(c,float(np.max(new[:,:,c]-old[:,:,c])))
    for c in [0,2]:
        keep=old[:,:,c+1]>10000
        print('recovered',int(keep.sum()),float(np.max(abs(new[:,:,c]-old[:,:,c])[keep])))
    for k,b in CUTS.items():
        v,u,r,d=views(BASE[b],b)
        p=BASE[b]
        print(k,(v&(deg(p[:,:,0])-deg(p[:,:,2])>1e-5)).sum(),(v&(d<CAMS[b,22,None]+1e-5)&(abs(p[:,:,1]-p[:,:,5])<.01)&(abs(p[:,:,0]-p[:,:,6])<1e-8)).sum())
