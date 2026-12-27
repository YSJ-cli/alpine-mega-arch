from pathlib import Path
import datetime as dt,hashlib,json,os,ctypes as ct,subprocess as sp,shutil
R=Path.cwd();assert R==Path('D:/Snowline-Final-1K-8101583');V=R/'review'
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):
 with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def write(p,obj):
 t=p.with_suffix('.v5writing');t.write_text(obj if isinstance(obj,str) else json.dumps(obj,ensure_ascii=False,indent=2),'utf8');t.replace(p)
K=ct.windll.kernel32;pm=ct.c_size_t();sm=ct.c_size_t();h=ct.c_void_p(-1)
assert K.GetProcessAffinityMask(h,ct.byref(pm),ct.byref(sm)) and pm.value.bit_count()==2 and K.GetPriorityClass(h)==64
q=read(V/'S02B_V5_LONG_checked.json');intake=read(V/'S02B_V5_LONG_input.json');original=R/'Snowline_OneScene.blend';candidate=R/'Snowline_OneScene_V5_candidate.blend';backup=Path(q['backup']);ready=V/'one_ready.json';record=V/'one_scene.json';guide=V/'one_scene.md';receipt=V/'S02B_V5_LONG_receipt.json';assert not receipt.exists()
assert q['reopened'] and q['passed'] and q['frames_checked']==450 and q['optional_camera_swap_test'] and q['cuts_within_alternate']==0 and q['original_shots']==12 and q['scene_count']==1 and not q['rendered'] and q['alternate']['held']
assert q['base_sha256']==intake['initial_sha256']==sha(backup) and backup.parent.parent==R/'archive'
assert q['sha256']==sha(candidate) and q['bytes']==candidate.stat().st_size
assert all(sha(Path(a['path']))==a['sha256'] for a in q['source_files'].values())
meta=read(record);gate=read(ready);assert len(meta['shots'])==len(gate['shots'])==12 and 'S02B' in read(V/'scope.json')['held']
old=guide.read_text('utf8');assert 'S02B_V5_LONG' not in old
for p in (guide,ready,record):
 dest=backup.parent/p.name
 if not dest.exists():shutil.copy2(p,dest)
 assert sha(p)==sha(dest)
checks=dict(unmodified=sha(original)==q['base_sha256']==gate['validated_sha256']==meta['sha256'] and original.stat().st_mtime_ns==intake['initial_mtime_ns'] and intake['same_as_delivered'])
process=sp.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',r"$ErrorActionPreference='Stop'"+chr(10)+r"Get-CimInstance Win32_Process | Where-Object { ($_.Name -eq 'blender.exe' -and ($_.CommandLine -notmatch ' -b ' -or $_.CommandLine -match 'Snowline-Final|OneScene|scene.py')) -or ($_.Name -in @('python.exe','pythonw.exe') -and $_.CommandLine -match 'resume.py|tools[/\\]run.py|follow.py|OneScene.blend') } | Select-Object -ExpandProperty ProcessId"],capture_output=True,text=True,creationflags=sp.CREATE_NO_WINDOW)
checks['no_editor_or_project_job']=process.returncode==0 and not process.stdout.strip()
K.CreateFileW.restype=ct.c_void_p;handle=K.CreateFileW(ct.c_wchar_p(str(original)),ct.c_ulong(0x80000000),0,None,3,128,None);checks['exclusive_file_check']=handle not in (None,ct.c_void_p(-1).value)
if checks['exclusive_file_check']:K.CloseHandle(ct.c_void_p(handle))
checks['same_mtime']=original.stat().st_mtime_ns==intake['initial_mtime_ns']
active=all(checks.values());project=original if active else candidate
if active:
 candidate.replace(original)
 assert sha(original)==q['sha256']
 meta.update(sha256=q['sha256'],bytes=q['bytes'],timeline_frames=2082,camera_markers=13,production_camera_markers=12,one_alternates={q['id']:q['alternate']},base_validation_sha256=q['base_sha256'],alternate_receipt=receipt.as_posix(),v5_checked_at=q['verified_at'])
 gate.update(validated_sha256=q['sha256'],alternate_receipt=receipt.as_posix(),last_verified=q['verified_at'])
 write(record,meta);write(ready,gate)
write(receipt,dict(q,project=project.as_posix(),status='master_integrated' if active else 'safe_copy_only',candidate_at_verification=q['candidate'],candidate=project.as_posix(),safety_checks=checks,delivered_at=dt.datetime.now().isoformat(),original_queue_changed=False))
guide_text='''# V5 加长备选 · S02B_V5_LONG

白模动作稿，未定稿。原 S02B 与本备选均停渲。

打开 [单场景工程](../'''+project.name+''')，当前帧为 1868，按数字小键盘 0 可查看相机。主片和货车沿用第 1–1632 帧，正式清单仍为 12 镜。加长段全程使用同一架飞机和原场景。

|工程帧|V5 源帧|动作|
|---|---|---|
|1633–1992|1–360|早期 V5 原动作|
|1868|236|侧望探险者参考点|
|1993–2082|361–450|新增 3 秒爬升飞远|

在大纲视图搜索 V5L。机位本身没有动画关键帧，父级保存源动作。选中「V5L | 01 座舱」后可移动、旋转或修改焦距。关闭自动插帧时，Alt+G 和 Alt+R 可将位置和旋转恢复到源眼位。原焦距为 17.8 毫米。

如需整条换成「V5L | 02 机外」，在大纲视图选中机外相机，时间线仅选第 1633 帧的 S02B_V5_LONG 标记，将鼠标移到时间线上，使用标记菜单的「绑定相机到标记」。切回座舱时对同一标记重新绑定座舱相机。机外原焦距为 36 毫米。

本段使用原有机身与座舱部件。车辆延续 T12 末态，本次未新增车流动作或专用暴雪、撞雪、融水和风挡光学。技术检查已完成，未出图，视觉待验。

[交接与实测](S02B_V5_LONG_receipt.json) · [原始文件校验](S02B_V5_LONG_input.json)
'''
write(V/'S02B_V5_LONG.md',guide_text)
if active:
 write(guide,old.replace('后 552 帧为货车保留片段','1081–1632 帧为货车保留片段')+'\n## 可换机位的白模动作备选\n\n[S02B_V5_LONG](S02B_V5_LONG.md) 在第 1633–2082 帧，默认连续座舱视角，侧望参考帧 1868，新增爬升从 1993 帧开始。正式 12 镜时序保留，原 S02B 和本备选均停渲。\n')
 assert read(ready)['validated_sha256']==read(record)['sha256']==q['sha256']
print(json.dumps(dict(active=active,project=str(project),bytes=project.stat().st_size,checks=checks,errors=q['max_errors_position_m_and_rotation_component'],swap=q['optional_camera_swap_test'],frames=q['frames_checked'],meshes=[v['single_instance_meshes'] for v in q['samples'].values()],vehicles=q['vehicles'],sha=q['sha256'],receipt=receipt.is_file()),ensure_ascii=True))

