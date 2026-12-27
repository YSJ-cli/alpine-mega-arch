from pathlib import Path
import sys,os,msvcrt,hashlib,json,datetime as dt,subprocess as sp
R=Path.cwd();assert R==Path('D:/Snowline-Final-1K-8101583');V=R/'review';I=R/'stage'
lock=(R/'tmp/resume.lock').open('a+b');lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
def read(p):return json.loads(p.read_text('utf-8-sig'))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
scope=read(V/'scope.json');a=read(V/'acceptance.json');order=scope['order'];kept=list(scope['retained']);held=scope['held']
assert set(held).issubset({'S02B'}) and len(set(order+held+kept))==len(order+held+kept)==12 and set(order+held+kept)==set(a['checks'])
assert digest(Path(a['handoff']))==a['handoff_sha256']
assert digest(R/'S/S01_F078_1K.jpg')==digest(I/'S01.jpg')==read(I/'S01.json')['sha256']==scope['retained']['S01']
def valid(k):
 p=I/(k+'.jpg');j=I/(k+'.json');d=read(j) if j.is_file() else {}
 return (k in kept or d.get('build')==scope['revision']) and p.is_file() and bool(d.get('finished')) and p.stat().st_size==d['bytes']<1000000 and digest(p)==d['sha256']
finished=[k for k in kept+order if valid(k)];errors={};pending=[k for k in order if k not in finished]
def status(active=None):
 record=dict(updated=dt.datetime.now().isoformat(timespec='seconds'),controller=os.getpid(),retained=kept,finished=finished,submitted=active,pending=pending,held=held,errors=errors)
 t=V/'queue.tmp';t.write_text(json.dumps(record,indent=2),'utf8');t.replace(V/'queue.json');print(record,flush=True)
def launch(job):
 with (R/'logs/resume.log').open('a',encoding='utf8') as out:
  return sp.call([sys.executable,'-B','tools/run.py',job],stdout=out,stderr=sp.STDOUT)
if len(sys.argv)>1 and sys.argv[1]=='--adopt-T09' and 'T09' in pending:
 import ctypes as ct
 k32=ct.WinDLL('kernel32');k32.OpenProcess.restype=ct.c_void_p
 handle=k32.OpenProcess(0x100000|0x1000,False,int(sys.argv[2]))
 if handle:
  h=ct.c_void_p(handle);t=(ct.c_ulonglong*4)();assert k32.GetProcessTimes(h,*(ct.byref(t,8*i) for i in range(4)))
  assert dt.datetime.fromtimestamp(t[0]/1e7-11644473600).strftime('%Y-%m-%d %H:%M')=='2026-12-27 07:10'
  pending.remove('T09');status('T09')
  while k32.WaitForSingleObject(h,15000)==258:pass
  k32.CloseHandle(h)
  if valid('T09'):finished.append('T09')
  else:errors['T09']='interrupted, see log'
while pending:
 k=pending.pop(0)
 if k in read(V/'scope.json')['held']:continue
 if valid(k):finished.append(k);continue
 status(k);rc=launch(k)
 if valid(k):finished.append(k)
 else:errors[k]=rc
 status()
status()
for task in ('review','webcheck','verify'):
 rc=launch(task);print(task,rc,flush=True)
 if rc:errors[task]=rc
status();sys.exit(int(bool(errors)))
