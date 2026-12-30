"""Always invoke from Receipt via run.ps1. No operator or file arguments accepted."""
import sys,os,subprocess
from common import *

exe=Path(__import__('os').environ.get('SNOWLINE_BLENDER', 'D:/Apps/Blender/blender.exe'))
mode=sys.argv[1]
check(Path.cwd().samefile(WD) and ROOT.drive=='D:', 'wrong working folder')
for k in ['TMP','TEMP','TMPDIR','APPDATA','LOCALAPPDATA','BLENDER_USER_CONFIG','BLENDER_USER_CACHE','HOME']:
    check(Path(os.environ[k]).resolve().is_relative_to(ROOT/'Control'), 'isolation')
check(mode in ('inspect','baseline','test','build','verify','diagnose'),'mode')
if mode=='build':
    check(not OUT.exists(),'candidate exists')
    horizon()
check(subprocess.check_output([exe,'--version']).splitlines()[0]==b'Blender 5.3.1','version')
inputs=validate([BLEND,M/'far_data.npz',M/'low09.npz',M/'near_data.npz',M/'high09.npy',*PICS.values()])
dump(mode+'_inputs.json',inputs)
cmd=[exe,'-b','--factory-startup','--disable-autoexec','--offline-mode','-noaudio','-t','4','--python-exit-code','11',
     '--python', ROOT/'scripts/entry.py','--',mode]
p=ROOT/'logs'/(mode+'.log')
with p.open('wb') as out:
    rc=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,cwd=WD,
                      creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS).returncode
s=p.read_text(encoding='utf-8',errors='replace')
print(mode,'exit',rc,'warnings',s.lower().count('warning'),'newer version', 'newer' in s.lower(),flush=True)
if rc:
    raise SystemExit(rc)
if mode=='verify':
    check(validate([BLEND])=={k:v for k,v in inputs.items() if k.endswith('.blend')},'source hash')
    check(read(DATA/'verify.json')['ok'] and read(DATA/'build.json')['candidate_sha256']==sha(OUT),'verify')
    dump('receipt.json',dict(bytes=OUT.stat().st_size,sha256=sha(OUT),source=inputs,version='5.3.1',verified=True))
