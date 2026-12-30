from pathlib import Path
import sys,os,json,csv,hashlib,importlib.util
sys.dont_write_bytecode=True
D=Path(__file__).resolve().parent
assert D==Path.cwd().resolve() and D.drive=='D:' and D.name=='Snowline-Merge-Approved-R3'
assert all(Path(os.environ[k]).resolve().is_relative_to(D) for k in ('TEMP','TMP','TMPDIR','BLENDER_USER_CONFIG','BLENDER_USER_RESOURCES','USERPROFILE','APPDATA','LOCALAPPDATA'))
def g(name):return D.parent/('Snowline-'+name)
R=g('Receipt')
S=R/'received-99b4618/checkpoint-1229'
B=S/'巨构/山体08/雪线巨拱_联合09B_高低雪线.blend'
A=g('Airflow-Length-R1')
K=A/'贴壁气流_四档长度_R1.blend'
V=S/'巨构/贴壁气流-V7'
P=g('Canopy-Storm-R1')
L=g('Cockpit-Lens-R2')
H=g('Cockpit-Review-01')
F=g('Combined-Review-01')
T=g('Merge-Repair-02')
Y=D/'09B_Approved_R3.blend'
sys.path[:0]=[str(L),str(T),str(F)]
import contract as c
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,v):
    tmp=p.with_suffix(p.suffix+'.tmp')
    tmp.write_text(json.dumps(v,ensure_ascii=False,indent=1,allow_nan=False),encoding='utf8')
    tmp.replace(p)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(2**22),b''):h.update(block)
    return h.hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def preflight():
    with (R/'Control/99b4618/工程接收.csv').open(encoding='utf-8-sig') as f:
        r,=[r for r in csv.DictReader(f) if r['文件名']==B.name]
    need(B.stat().st_size==int(r['字节']) and R/r['路径']==B,'receipt')
    files={B:r['SHA256'].lower(),c.REF:c.C_SHA.lower()}
    need(c.REF.is_relative_to(S),'C location')
    cp=read(P/'manifest.json')
    need(len(cp['files'])==30 and cp['ready']=='numerical_component_only','canopy manifest')
    for name,it in cp['files'].items():
        p=P/name
        need(p.resolve().parent==P and p.stat().st_size==it['bytes'],'canopy length')
        files[p]=it['sha256']
    for line in (A/'交付校验.sha256').read_text(encoding='utf-8-sig').splitlines():
        sig,name=line.split(None,1)
        if name.strip().replace('\\','/') in (K.name,'profile.json','audit/inputs.json','audit/mesh.json','audit/reopen.json'):
            files[A/name.strip()]=sig.lower()
    need(files[K]==read(A/'audit/reopen.json')['sha256'],'flow receipt')
    inp=read(A/'audit/inputs.json')
    for tag,p in [('index',A/'evidence/solid.json'),('solids',A/'evidence/solid.npz'),('routes',V/'routes.npy'),('domains',V/'domains.json'),('profile',A/'profile.json')]:
        files[p]=inp[tag]
    for p in (L/'lens_r2.py',L/'caps.py',L/'bridge.py',L/'aperture.json',L/'verification.json',L/'check_status.json',H/'inspect_host.py',H/'cockpit_review.py',T/'contract.py',T/'light11.py',F/'combined.py',F/'check.py'):
        files[p]=None
    result={}
    for p,expect in files.items():
        actual=sha(p)
        need(expect is None or actual==expect,'input signature '+p.name)
        result[p.relative_to(D.parent).as_posix()]={'sha256':actual,'bytes':p.stat().st_size,'pinned':bool(expect)}
    c.reference()
    out=D/'check/inputs.json'
    if out.exists():need(result==read(out),'changed input')
    else:write(out,result)
    print('verified',len(result),'pinned',sum(x['pinned'] for x in result.values()),'base',B.stat().st_size)
def api():
    spec=importlib.util.spec_from_file_location('r1_packed',P/'__init__.py',submodule_search_locations=[str(P)])
    m=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=m
    spec.loader.exec_module(m)
    return m
if __name__=='__main__':preflight()
