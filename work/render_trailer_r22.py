"""R22 scheduler. Default is a dry run. Explicit --render is required for GPU work.
Indices are zero-based, inclusive and local to the shot. ALL schedules only S02 through S06.
Packing uses the selected mode, width and samples. Only --pack-master reads completed S01 PNGs.
"""
import argparse
import ast
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time
from types import SimpleNamespace
import zlib
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import r22_pipeline as p

ERRORS = ('optix','cuda','illegal address','illegal memory access','out of memory','device lost','launch failed')
STATS = ('mean_luma','std_luma','p10','p50','p95','clip_high_pct')
RETRIES = 14


def options(parser):
    parser.add_argument('--shot',choices=(*p.PRODUCTION,'ALL'),default='ALL')
    parser.add_argument('--mode',choices=('preview_1k','preview_480p','full30fps'),default='full30fps')
    parser.add_argument('--width',type=int,choices=(864,1024,1920,2560,3840))
    parser.add_argument('--samples',type=int)
    parser.add_argument('--verify-all',action='store_true')


def resolve(parser,a):
    preview = a.mode in ('preview_1k','preview_480p')
    if a.width is None:
        a.width = {'preview_1k':1024,'preview_480p':864}.get(a.mode,3840)
    if a.width==1024 and a.mode!='preview_1k':
        parser.error('1024 requires --mode preview_1k')
    if a.width==864 and a.mode!='preview_480p':
        parser.error('864 requires --mode preview_480p')
    if a.samples is None:
        a.samples = 10 if a.mode=='preview_480p' else 16 if a.mode=='preview_1k' else 24
    if a.samples<1:
        parser.error('samples must be positive')
    a.height = a.width*9//16
    a.adaptive_threshold = .04 if a.mode=='preview_480p' else .025
    a.out = p.safe(p.OUT/a.mode/f'{a.width}x{a.height}_{a.samples}spp')
    a.shots = p.PRODUCTION if a.shot=='ALL' else (a.shot,)
    return a


def parse(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    options(parser)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--render',action='store_true')
    action.add_argument('--pack-shot',choices=p.PRODUCTION)
    action.add_argument('--pack-master',action='store_true')
    parser.add_argument('--dry-run',action='store_true')
    parser.add_argument('--backend',choices=('OPTIX','CUDA'),default='OPTIX')
    parser.add_argument('--tile',type=int,choices=(256,512),default=512)
    parser.add_argument('--batch-size',type=int,default=1)
    parser.add_argument('--start',type=int,default=0)
    parser.add_argument('--end',type=int)
    parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    a = parser.parse_args(argv)
    if a.pack_shot:
        a.shot = a.pack_shot
    if a.pack_master:
        a.shot = 'ALL'
    resolve(parser,a)
    if a.batch_size<1:
        parser.error('batch-size must be positive')
    last = max(p.SHOTS[s].count for s in a.shots)-1
    if not 0<=a.start<=(last if a.end is None else a.end)<=last:
        parser.error(f'require 0 <= start <= end <= {last}')
    if (a.pack_master or a.pack_shot or a.verify_all) and (a.start or a.end is not None):
        parser.error('packing and --verify-all require complete shots')
    if a.render and a.dry_run:
        parser.error('--render and --dry-run are mutually exclusive')
    a.jobs = [job for s in a.shots for job in p.jobs(s,a.start,a.end)]
    return a


def png(a,job):
    shot,layer,i = job
    return p.safe(a.out/shot/layer/f'frame_{i+1:04d}.png')


def log(a):
    return p.safe(a.out/'render_progress.jsonl')


def rows(a):
    path = log(a)
    result = {}
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            row = json.loads(line)
            result[(row['shot'],row['layer'],row['frame_idx'])] = row
    return result


def append(a,row):
    path = log(a)
    data = path.read_bytes() if path.exists() else b''
    p.atomic(path,data+(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n').encode('utf-8'))


def check_png(path,width,height,full=True):
    with path.open('rb') as f:
        first = f.read(33)
        if (len(first)!=33 or first[:16]!=b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR' or
            struct.unpack('>IIB',first[16:25])!=(width,height,8) or first[25]!=2 or
            zlib.crc32(first[12:29])!=int.from_bytes(first[29:33],'big')):
            raise ValueError('Invalid PNG8 RGB header: '+str(path))
        f.seek(-12,2)
        if f.read()!=b'\0\0\0\0IEND\xaeB\x60\x82':
            raise ValueError('Invalid IEND: '+str(path))
        if not full:
            return None
        end = f.tell()
        f.seek(33)
        crc = zlib.crc32(first)
        pixels = 0
        while f.tell()<end:
            header = f.read(8)
            length,tag = struct.unpack('>I4s',header)
            if length>end-f.tell()-4 or tag==b'IHDR':
                raise ValueError('Bad PNG chunk size or duplicate header')
            body = f.read(length)
            stored = f.read(4)
            if zlib.crc32(body,zlib.crc32(tag))!=int.from_bytes(stored,'big'):
                raise ValueError(f'PNG CRC mismatch {tag!r} {path}')
            crc = zlib.crc32(stored,zlib.crc32(body,zlib.crc32(header,crc)))
            if tag==b'IDAT':
                pixels += length
            if tag==b'IEND' and f.tell()!=end:
                raise ValueError('Premature IEND')
        if not pixels or tag!=b'IEND':
            raise ValueError('Missing PNG image data')
        return f'{crc:08x}'


def valid(a,job,records,full=True):
    try:
        r = records[job]
        shot,layer,i = job
        spec = p.SHOTS[shot]
        path = png(a,job)
        source = p.source_for(layer)
        return (r['status']=='done' and r['samples']==a.samples and r['src_frame']==spec.source(i)
                and r['shutter']==spec.shutter(i) and r['source']==str(source)
                and source.stat().st_mtime_ns==r['blend_mtime_ns'] and path.stat().st_size==r['png_bytes']
                and r['master_mtime_ns']==p.MASTER.stat().st_mtime_ns
                and (r['width'],r['height'],r['bit_depth'])==(a.width,a.height,8)
                and all(math.isfinite(r[k]) for k in STATS) and r['std_luma']>0
                and check_png(path,a.width,a.height,full)==(r['crc32'] if full else None))
    except (KeyError,TypeError,ValueError,OSError,struct.error):
        return False


def check_master():
    audit = p.read(p.AUDIT)
    assert audit['schema']=='r22-1-s04-v1' and audit['reopened'] and audit['zero_gpu'] and audit['zero_render']
    assert p.MASTER.exists() and audit['master']==str(p.MASTER)
    assert audit['edit']==json.loads(json.dumps(p.edit()))
    stat = p.MASTER.stat()
    assert (stat.st_size,stat.st_mtime_ns)==tuple(audit['master_fingerprint'][k] for k in ('bytes','mtime_ns'))


def plan(a):
    edit = p.edit()
    groups = []
    for shot in a.shots:
        spec = p.SHOTS[shot]
        for layer in p.layers(shot):
            indices = [i for s,l,i in a.jobs if (s,l)==(shot,layer)]
            if not indices:
                continue
            ends = [indices[0],indices[-1]]
            groups.append(dict(shot=shot,layer=layer,indices=ends,count=len(indices),camera=spec.camera,
                source_frames=[spec.source(i) for i in ends],shutter=[spec.shutter(i) for i in ends],
                blend=p.source_for(layer).name,ridge=spec.ridge,
                extra_surface=p.RIDGE_MESH if layer==p.L3 else None,
                pelting=spec.snow if layer==p.L4 else [],vdb=layer in (p.L3,p.L4),
                batches=math.ceil(len(indices)/a.batch_size)))
    assert sum(g['count'] for g in groups)==len(set(a.jobs))==len(a.jobs)
    packed_output = None
    if a.pack_shot:
        filename = (f'{a.pack_shot}_preview_480p_30fps.mp4' if a.mode=='preview_480p' else
                    f'Alpine_Transit_{a.pack_shot}_30fps.mp4')
        packed_output = str(a.out/filename)
    return dict(status='DRY_RUN',mode=a.mode,shot=a.shot,fps=p.FPS,width=a.width,height=a.height,
                samples=a.samples,adaptive_threshold=a.adaptive_threshold,tile=a.tile,batch_size=a.batch_size,backend=a.backend,oidn='CPU',
                persistent_data=a.batch_size>1,selected_render_frames=len(a.jobs),
                selected_output_frames=len({(s,i) for s,l,i in a.jobs}),external_s01_frames=75,
                trailer_render_frames=edit['render_frames'],trailer_output_frames=edit['output_frames'],
                out=str(a.out),pack_shot=a.pack_shot,pack_master=a.pack_master,
                packed_output=packed_output,packed_format=(dict(codec='h264',crf=18,pix_fmt='yuv420p',
                    color='bt709',faststart=True) if a.mode=='preview_480p' and a.pack_shot else None),
                packed_frames=563 if a.pack_master else p.SHOTS[a.pack_shot].count if a.pack_shot else None,
                groups=groups)


def look_functions(scene):
    # Both legacy files have CLI startup hooks, and the scout checks its own scratch
    # path at import. Load only the original look functions into a private namespace.
    import bpy
    from mathutils import Vector
    ns = dict(bpy=bpy,S=scene,D=bpy.data,C=bpy.context,O=bpy.data.objects,V=Vector,math=math,
              b=SimpleNamespace(S=scene,D=bpy.data))
    for name,select in [('scout_storyboard_angles.py',{'clay','fx','hide_effects'}),
                        ('render_storyboard_r21.py',{'clean_blue'})]:
        source = p.WORK/name
        code = source.read_text(encoding='utf-8-sig')
        if 'clay' in select:
            # The disposable L1 scene hides all the originals. Reuse its solar key
            # for the scout lighting instead of allocating a 213th light datablock.
            start = code.index("key=D.lights.new('Scout / Broad neutral key','SUN')")
            end = code.index('sun.rotation_euler=',start)
            code = (code[:start] + "sun=O['Stormlight · 10°']\n    key=sun.data\n"
                    "    assert key.type=='SUN'\n    sun.hide_render=sun.hide_viewport=False\n"
                    "    key.energy=3.45\n    key.color=(1,.985,.965)\n    key.angle=math.radians(14)\n    " + code[end:])
        tree = ast.parse(code,str(source))
        tree.body = [n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in select]
        assert {n.name for n in tree.body}==select
        exec(compile(tree,str(source),'exec'),ns)
    return SimpleNamespace(**ns)


def prepare(scene,shot,layer):
    import bpy
    rigs = p.visibility(scene,shot,layer)
    if layer in (p.L1,p.L2):
        scout = look_functions(scene)
        if layer==p.L1:
            scout.clay()
            assert all(v.material_override for v in scene.view_layers)
        else:
            scout.clean_blue(scout)
            assert len(bpy.data.lights)==212
        for obj in scene.objects:
            if (obj.type=='VOLUME' or obj.name.startswith('R21 / OTS Ridge Spindrift')
                    or obj.get('r22_atmosphere')):
                obj.hide_viewport = obj.hide_render = True
    else:
        import build_r21_storyboard as legacy
        old = {k:getattr(legacy,k,None) for k in ('D','S','O')}
        try:
            legacy.D,legacy.S,legacy.O = bpy.data,scene,bpy.data.objects
            assert len(legacy.grids())==17
        finally:
            for k,v in old.items():
                setattr(legacy,k,v)
    bpy.context.view_layer.update()
    assert len(bpy.data.lights)==212
    p.check_visibility(scene,shot,layer,rigs)
    return rigs


def configure(scene,a):
    from render_angles_r19 import configure_cycles_gpu,setup_format
    backend,gpu = configure_cycles_gpu(scene,preferred_backend=a.backend)
    assert backend==a.backend and len(gpu)==1 and '2070 SUPER' in gpu[0]
    r,cy = scene.render,scene.cycles
    r.resolution_x,r.resolution_y,r.resolution_percentage = a.width,a.height,100
    r.use_motion_blur,r.film_transparent = True,False
    r.use_persistent_data = a.batch_size>1
    cy.samples = a.samples
    cy.use_adaptive_sampling,cy.adaptive_threshold = True,a.adaptive_threshold
    cy.use_auto_tile,cy.tile_size = True,a.tile
    cy.use_denoising,cy.denoiser = True,'OPENIMAGEDENOISE'
    cy.denoising_prefilter = 'FAST'
    if hasattr(cy,'denoising_use_gpu'):
        cy.denoising_use_gpu = False
    cy.denoising_input_passes = next(t.identifier for t in cy.bl_rna.properties['denoising_input_passes'].enum_items
                                     if 'ALBEDO' in t.identifier and 'NORMAL' in t.identifier)
    setup_format(scene,'PNG8')
    return gpu[0]


def worker(a):
    import bpy
    from render_s01_4k30 import luma
    assert bpy.app.background and a.render and a.worker and os.environ['R22_RENDER']=='explicit'
    task = p.read(p.TMP/'job.json')
    batch = list(map(tuple,task['batch']))
    assert 1<=len(batch)<=a.batch_size and set(batch)<=set(a.jobs)
    shot,layer,_ = batch[0]
    assert all((s,l)==(shot,layer) for s,l,i in batch)
    source = p.source_for(layer)
    scene = p.check_blender(source)
    rigs = prepare(scene,shot,layer)
    device = configure(scene,a)
    for j,job in enumerate(batch):
        i = job[2]
        src = p.set_time(scene,shot,i)
        p.check_visibility(scene,shot,layer,rigs)
        if layer in (p.L1,p.L2):
            assert all(o.hide_render for o in scene.objects if o.type=='VOLUME')
        dst = png(a,job)
        dst.parent.mkdir(parents=True,exist_ok=True)
        tmp = p.TMP/'frame.png'
        tmp.unlink(missing_ok=True)
        scene.render.filepath = str(tmp)
        start = time.monotonic()
        print('Rendering',job,src,device,flush=True)
        result = bpy.ops.render.render(write_still=True)
        elapsed = time.monotonic()-start
        assert 'FINISHED' in result and abs(scene.frame_current_final-src)<1e-4
        p.check_visibility(scene,shot,layer,rigs)
        crc = check_png(tmp,a.width,a.height)
        stats = luma(tmp)
        if not all(math.isfinite(stats[k]) for k in STATS) or stats['std_luma']<=0:
            raise ValueError('Empty or invalid image')
        total_s = time.monotonic()-task['started']
        done = task['completed']+j+1
        row = dict(status='done',shot=shot,layer=layer,frame_idx=i,src_frame=src,
                   shutter=p.SHOTS[shot].shutter(i),samples=a.samples,source=str(source),
                   blend_mtime_ns=source.stat().st_mtime_ns,master_mtime_ns=p.MASTER.stat().st_mtime_ns,
                   png_bytes=tmp.stat().st_size,crc32=crc,
                   width=a.width,height=a.height,bit_depth=8,backend=a.backend,device=device,tile=a.tile,
                   retries=task['attempt'] if not j else 0,render_seconds=round(elapsed,3),utc=p.utc(),
                   elapsed_total_s=round(total_s,2),eta_seconds=round(total_s*(task['count']-done)/done,2),**stats)
        os.replace(tmp,dst)
        append(a,row)
        print('Saved',dst,elapsed,stats,flush=True)


def batches(todo,size):
    batch = []
    for job in todo:
        if batch and (job[:2]!=batch[0][:2] or len(batch)==size):
            yield batch
            batch = []
        batch.append(job)
    if batch:
        yield batch


def schedule(a):
    a.out.mkdir(parents=True,exist_ok=True)
    records = rows(a)
    todo = [job for job in a.jobs if not valid(a,job,records)]
    started = time.monotonic()
    completed = 0
    started_utc = p.utc()
    os.environ['R22_RENDER'] = 'explicit'
    flags = ['--render','--worker','--mode',a.mode,'--backend',a.backend,'--width',str(a.width),
             '--samples',str(a.samples),'--tile',str(a.tile),'--batch-size',str(a.batch_size)]
    fail = p.TMP/'device_failure'
    active = a.out/'active.json'
    try:
        for batch in batches(todo,a.batch_size):
            attempt = 0
            while batch:
                shot,layer,i = batch[0]
                fail.unlink(missing_ok=True)
                p.write(active,dict(shot=shot,layer=layer,frame_idx=i,utc=p.utc(),started_utc=started_utc,
                                    attempt=attempt,host_pid=os.getpid()))
                p.write(p.TMP/'job.json',dict(batch=batch,started=started,completed=completed,
                                                attempt=attempt,count=len(todo)))
                failure = None
                try:
                    p.launch(p.source_for(layer),__file__,*flags,'--shot',shot,gpu=True)
                except subprocess.CalledProcessError as exc:
                    failure = exc
                    if exc.returncode==9 and not fail.exists():
                        raise
                records = rows(a)
                left = [job for job in batch if not valid(a,job,records)]
                if not failure and left:
                    raise RuntimeError(f'Worker failed to publish validated frames {left}')
                if len(left)<len(batch):
                    completed += len(batch)-len(left)
                    attempt = 0
                elif attempt>=RETRIES:
                    raise RuntimeError(f'Frame {left[0]} exhausted {RETRIES} retries') from failure
                else:
                    attempt += 1
                if failure:
                    time.sleep(5)
                batch = left
    finally:
        active.unlink(missing_ok=True)
        os.environ.pop('R22_RENDER',None)


def inputs(shot,i):
    return [(shot,layer,i) for layer,(start,end) in p.layers(shot).items() if start<=i<=end]


def wipe_position(i,first,last):
    t = (i-first)/(last-first)
    assert 0<=t<=1
    return t*t*(3-2*t)


def wipe(left,right,i,previous,new):
    from PIL import Image,ImageDraw
    t = wipe_position(i,p.WIPE[new][0],p.WIPE[previous][1])
    if t==0:
        return left
    if t==1:
        return right
    w,h = left.size
    x = round(t*w)
    left.paste(right.crop((0,0,x,h)),(0,0))
    # Cold white 3-pixel core with an ice-blue, Gaussian falloff on either side.
    draw = ImageDraw.Draw(left,'RGBA')
    for dx in range(-16,17):
        if abs(dx)>1:
            draw.line((x+dx,0,x+dx,h-1),fill=(148,222,255,round(104*math.exp(-.5*(dx/5)**2))))
    draw.line((x,0,x,h-1),fill=(224,248,255,250),width=3)
    return left


def packed_frame(a,shot,i):
    from PIL import Image
    if shot=='S01':
        assert a.pack_master and not a.dry_run
        path = p.BASE/'s01_4k30'/f'frame_{i+1:04d}.png'
        check_png(path,3840,2160)
        with Image.open(path) as image:
            frame = image.convert('RGB')
        if frame.size!=(a.width,a.height):
            frame = frame.resize((a.width,a.height),Image.Resampling.LANCZOS)
        return frame
    jobs = inputs(shot,i)
    images = []
    for job in jobs:
        with Image.open(png(a,job)) as image:
            images.append(image.convert('RGB'))
    assert 1<=len(images)<=2
    if len(images)==1:
        return images[0]
    return wipe(*images,i,jobs[0][1],jobs[1][1])


def verify_all(a):
    records = rows(a)
    invalid = [job for job in a.jobs if not valid(a,job,records)]
    return dict(valid=len(a.jobs)-len(invalid),total=len(a.jobs),invalid=invalid)


def pack(a):
    checked = verify_all(a)
    if checked['invalid']:
        raise RuntimeError(f"{len(checked['invalid'])} missing or invalid inputs, first {checked['invalid'][0]}")
    ffmpeg,probe = shutil.which('ffmpeg'),shutil.which('ffprobe')
    if not ffmpeg or not probe:
        raise FileNotFoundError('ffmpeg and ffprobe are required')
    sequence = tuple(p.SHOTS) if a.pack_master else a.shots
    count = sum(p.SHOTS[s].count for s in sequence)
    filename = (f'{a.pack_shot}_preview_480p_30fps.mp4' if a.mode=='preview_480p' else
                f'Alpine_Transit_{a.pack_shot}_30fps.mp4')
    dest = (p.OUT/'Alpine_Transit_Trailer_Master_30fps.mp4' if a.pack_master else a.out/filename)
    crf = 18 if a.mode=='preview_480p' else 16
    tmp = p.TMP/dest.name
    cmd = [ffmpeg,'-nostdin','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24',
           '-s:v',f'{a.width}x{a.height}','-framerate','30','-i','pipe:0','-frames:v',str(count),
           '-an','-vf','scale=out_color_matrix=bt709:out_range=tv,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv','-c:v','libx264','-crf',str(crf),
           '-pix_fmt','yuv420p','-x264-params','colorprim=bt709:transfer=bt709:colormatrix=bt709','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
           '-movflags','+faststart',str(tmp)]
    kwargs = dict(cwd=p.TMP,creationflags=subprocess.CREATE_NO_WINDOW)
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,**kwargs) as proc:
        with proc.stdin:
            for shot in sequence:
                for i in range(p.SHOTS[shot].count):
                    image = packed_frame(a,shot,i)
                    assert image.size==(a.width,a.height) and image.mode=='RGB'
                    proc.stdin.write(image.tobytes())
        if proc.wait()!=0:
            raise RuntimeError('H.264 encoding failed')
    info = json.loads(subprocess.check_output([probe,'-v','error','-select_streams','v:0','-show_streams',
                                              '-of','json',str(tmp)],**kwargs))['streams'][0]
    assert int(info['nb_frames'])==count and info['avg_frame_rate']=='30/1' and info['codec_name']=='h264'
    assert info['pix_fmt']=='yuv420p' and (info['width'],info['height'])==(a.width,a.height)
    assert all(info[k]=='bt709' for k in ('color_space','color_transfer','color_primaries'))
    os.replace(tmp,p.safe(dest))
    print(dest,count,'frames')


def main():
    embedded = 'bpy' in sys.modules
    a = parse(sys.argv[sys.argv.index('--')+1:] if embedded else None)
    if a.worker:
        if not embedded or not a.render or a.dry_run or not __debug__:
            raise SystemExit('Worker requires explicit render scheduler')
        try:
            worker(a)
        except Exception as exc:
            if any(token in str(exc).lower() for token in ERRORS):
                (p.TMP/'device_failure').write_text(str(exc),encoding='utf-8')
            raise
        return
    if embedded:
        raise SystemExit('Use python -B for the R22 scheduler')
    if a.dry_run or not (a.render or a.pack_shot or a.pack_master or a.verify_all):
        print(json.dumps(plan(a),indent=2))
        return
    if a.verify_all and not (a.render or a.pack_shot or a.pack_master):
        result = verify_all(a)
        print(json.dumps(result))
        return int(bool(result['invalid']))
    with p.isolated('render' if a.render else 'pack',gpu=a.render):
        check_master()
        if a.render:
            schedule(a)
            if a.verify_all and verify_all(a)['invalid']:
                raise RuntimeError('Final validation failed')
        else:
            pack(a)


if __name__=='__main__':
    code = main()
    if code:
        raise SystemExit(code)
