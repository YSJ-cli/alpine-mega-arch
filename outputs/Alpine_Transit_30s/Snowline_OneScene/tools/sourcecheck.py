import hashlib, subprocess as sp, json, pathlib, numpy as np, ctypes,os
R=pathlib.Path.cwd()
P=pathlib.Path('D:/alpine-mega-arch/outputs/Alpine_Transit_30s')
W=pathlib.Path('D:/Snowline-Wind-8101583')
ref=(pathlib.Path.home()/'Downloads/s01_4k30_final.mp4')
paths=[P/'MX_assets_r22_1_master_30fps.blend',W/'review/assembly.json',W/'selection/selected.json',W/'selection/wind.json',*sorted((P/'volumes').glob('*.vdb')), *sorted((P/'trailer_r22').rglob('*audit.json')),ref]
def digest(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
d={p.as_posix():dict(sha256=digest(p),bytes=p.stat().st_size,mtime=p.stat().st_mtime_ns) for p in paths}
assert d[paths[0].as_posix()]['sha256']=='082ca01e3ceafeaaebce962099957238f87cd9bbae05030d59ee20f04f4dddee'
probe=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=width,height,nb_frames,r_frame_rate','-of','json',ref]))['streams'][0]
stats=[]
for n in [8,32,61]:
 raw=sp.check_output(['ffmpeg','-nostdin','-hwaccel','none','-v','error','-threads','2','-filter_threads','1','-ss',str(n/30),'-i',ref,'-an','-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'])
 rgb=np.frombuffer(raw,dtype='uint8').reshape(probe['height'],probe['width'],3)[::5,::5].astype(float)
 lum=rgb@np.array([.2126,.7152,.0722])
 stats.append(dict(reference_F=n+1,mean_rgb=rgb.mean((0,1)).round(2).tolist(),p05_50_95_99=np.percentile(lum,[5,50,95,99]).round(2).tolist(),zones=[x.mean((0,1)).round(2).tolist() for x in np.array_split(rgb,3,axis=1)]))
print(probe,stats)
(R/'review/inputs.json').write_text(json.dumps(dict(assets=d,reference=probe,luma=stats),indent=2),'utf8')

