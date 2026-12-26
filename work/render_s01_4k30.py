"""S01 scheduler and background worker. Preview, benchmark and final have separate namespaces.
The default is a dry run. --start and --end are inclusive, zero-based output indices.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import s01_pipeline as p

PREVIEW = [0,37,74]
LOG = p.OUT / 'render_progress.jsonl'
PID = p.OUT / 'render.pid'


def args_parser(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if '--' in argv:
        argv = argv[argv.index('--')+1:]
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--preview-3',action='store_true')
    mode.add_argument('--single-bench',action='store_true')
    mode.add_argument('--mode',choices=('full30fps',))
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--render',action='store_true')
    action.add_argument('--dry-run',action='store_true')
    parser.add_argument('--start',type=int,default=0)
    parser.add_argument('--end',type=int,default=p.TOTAL-1)
    parser.add_argument('--samples',type=int)
    parser.add_argument('--tile','--tile-size',type=int,choices=(256,512),default=512)
    parser.add_argument('--backend',choices=('CUDA','OPTIX'),default='CUDA')
    parser.add_argument('--width',type=int)
    parser.add_argument('--height',type=int)
    parser.add_argument('--batch-size',type=int,default=5)
    parser.add_argument('--redo',action='store_true')
    parser.add_argument('--pack-video',action='store_true')
    parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    a = parser.parse_args(argv)
    a.mode = 'preview_1k' if a.preview_3 else 'bench_4k' if a.single_bench else 'full30fps'
    a.out = p.OUT if a.mode=='full30fps' else p.OUT/a.mode
    size = (1024,576) if a.preview_3 else (3840,2160)
    if a.width is None: a.width = size[0]
    if a.height is None: a.height = size[1]
    if a.samples is None: a.samples = 16 if a.preview_3 else 24
    if (a.width,a.height) != size: parser.error(f'{a.mode} requires {size[0]}x{size[1]}')
    if a.batch_size<1 or a.samples<1: parser.error('batch size and samples must be positive')
    if a.pack_video and a.out != p.OUT: parser.error('--pack-video requires full30fps')
    if not 0<=a.start<=a.end<p.TOTAL: parser.error('require 0 <= start <= end <= 74')
    if a.preview_3 and (a.start,a.end)!=(0,74): parser.error('preview selects three fixed frames')
    a.frames = PREVIEW if a.preview_3 else [a.start] if a.single_bench else list(range(a.start,a.end+1))
    return a


def png(a,i):
    if a.preview_3:
        return a.out / f'S01_new_{PREVIEW.index(i)+1:02}_f{i+1:04}_src{int(p.source_frame(i))}.png'
    return a.out/f'frame_{i+1:04}.png'


def header(path):
    with path.open('rb') as f:
        h = f.read(33)
        f.seek(-12,2)
        end = f.read()
    if len(h)<33 or h[:16]!=b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR' or end!=b'\0\0\0\0IEND\xaeB\x60\x82':
        raise ValueError(f'invalid PNG {path}')
    return struct.unpack('>IIB',h[16:25])


def luma(path):
    # Read the saved display-referred image, bypassing a second color transform.
    import bpy
    import numpy as np
    img = bpy.data.images.load(str(path),check_existing=False)
    try:
        img.colorspace_settings.name = 'Non-Color'
        pixels = np.empty(len(img.pixels),dtype=np.float32)
        img.pixels.foreach_get(pixels)
        rgb = pixels.reshape(-1,img.channels)[:,:3]
        values = (rgb @ np.array([.2126,.7152,.0722],dtype=np.float32))*255
        low,med,high = np.percentile(values,[10,50,95])
        return dict(mean_luma=float(values.mean(dtype=np.float64)),p10=float(low),p50=float(med),p95=float(high),
                    std_luma=float(values.std()),clip_high_pct=float((values>=254.5).mean()*100))
    finally:
        bpy.data.images.remove(img)


def validate_blend():
    info = p.read(p.AUDIT)
    st = p.BLEND.stat()
    assert info['schema']=='s01-camera-design-audit-v2' and info['reopened']
    assert info['blend_mtime_ns']==st.st_mtime_ns and info['blend_bytes']==st.st_size
    assert info['reopen_collision_count']==0 and len(info['samples_30fps'])==p.TOTAL
    return info['samples_30fps']


def configure(scene,a):
    import bpy
    from render_angles_r19 import configure_cycles_gpu, setup_format
    backend,gpu = configure_cycles_gpu(scene, preferred_backend=a.backend)
    assert backend==a.backend and len(gpu)==1 and '2070 SUPER' in gpu[0]
    cy,r = scene.cycles,scene.render
    r.resolution_x,r.resolution_y,r.resolution_percentage = a.width,a.height,100
    r.use_motion_blur,r.motion_blur_shutter = True,.21
    r.use_persistent_data = (a.batch_size > 1)
    r.film_transparent = False
    cy.samples = a.samples
    cy.use_adaptive_sampling,cy.adaptive_threshold = True,.025
    cy.use_auto_tile,cy.tile_size = True,a.tile
    cy.use_denoising,cy.denoiser = True,'OPENIMAGEDENOISE'
    cy.denoising_prefilter = 'FAST'
    if hasattr(cy,'denoising_use_gpu'): cy.denoising_use_gpu = False
    cy.denoising_input_passes = next(item.identifier for item in cy.bl_rna.properties['denoising_input_passes'].enum_items
                                     if 'ALBEDO' in item.identifier and 'NORMAL' in item.identifier)
    setup_format(scene,'PNG8')
    return dict(backend=backend,gpu=gpu,version=bpy.app.version_string,denoiser=cy.denoiser,
                resolution=[a.width,a.height],spp=a.samples,tile=cy.tile_size,use_auto_tile=cy.use_auto_tile,
                shutter=.21,denoising_prefilter=cy.denoising_prefilter,use_persistent_data=r.use_persistent_data,
                pelting=list(p.SNOW),hidden_pelting=16,ridge=p.RIDGE,markers=0,**p.grids())


def progress_rows():
    rows = {}
    if LOG.exists():
        for line in LOG.read_text(encoding='utf-8').splitlines():
            row = json.loads(line)
            rows[row['frame_idx']] = row
    return rows


def append_progress(row):
    # One scheduler holds the PID for the whole run. Atomic replacement keeps readers
    # from ever seeing a truncated final row, including across worker restarts.
    data = LOG.read_bytes() if LOG.exists() else b''
    tmp = p.TMP / LOG.name
    tmp.write_bytes(data + (json.dumps(row, allow_nan=False)+'\n').encode())
    os.replace(tmp,LOG)


def valid(a,i,rows):
    path = png(a,i)
    try:
        if header(path)!=(a.width,a.height,8): return False
        if a.out==p.OUT:
            row = rows[i]
        else:
            row = p.read(path.with_suffix('.json'))
        if a.preview_3 and row['jpg_bytes']!=path.with_suffix('.jpg').stat().st_size: return False
        return (row['status']=='done' and row['frame_idx']==i and row['src_frame']==p.source_frame(i)
                and row['png_bytes']==path.stat().st_size and row['samples']==a.samples
                and row['blend_mtime_ns']==p.BLEND.stat().st_mtime_ns and row['mean_luma'] is not None)
    except (ValueError,OSError,KeyError,TypeError):
        return False


def worker(a):
    import bpy
    from render_angles_r19 import save_jpg_copy
    assert a.worker and a.render and bpy.app.background
    job = p.read(p.TMP/'job.json')
    indices = job['indices']
    assert set(indices)<=set(a.frames) and 1<=len(indices)<=a.batch_size
    samples = validate_blend()
    scene = p.check_blender(p.BLEND)
    cam,rigs = p.isolate(scene)
    settings = configure(scene,a)
    for j,i in enumerate(indices):
        src = p.source_frame(i)
        scene.frame_set(int(src),subframe=src-int(src))
        bpy.context.view_layer.update()
        p.verify_rigs(scene,rigs)
        assert cam.data.shift_x==cam.data.shift_y==0.
        assert abs(scene.frame_current_final-src)<.0001
        assert abs(cam.data.dof.focus_distance-samples[i]['focus_m'])<.001
        path = png(a,i)
        tmp = p.TMP / path.name
        scene.render.filepath = str(tmp)
        start = time.monotonic()
        print('S01 rendering',path.name,src,settings['gpu'],flush=True)
        result = bpy.ops.render.render(write_still=True)
        elapsed = time.monotonic()-start
        assert 'FINISHED' in result and header(tmp)==(a.width,a.height,8)
        p.verify_rigs(scene,rigs)
        assert abs(scene.frame_current_final-src)<.0001
        stats = luma(tmp)
        if stats['std_luma']<=0: raise ValueError('Empty image')
        row = dict(frame_idx=i,total_frames=p.TOTAL,src_frame=src,png_path=str(path),png_bytes=tmp.stat().st_size,
                   width=a.width,height=a.height,bit_depth=8,samples=a.samples,blend_mtime_ns=p.BLEND.stat().st_mtime_ns,
                   render_seconds=round(elapsed,3),cuda_retries=job['attempt'] if j==0 else 0,
                   status='done',utc=p.utc(),**stats)
        if a.preview_3:
            jpg = path.with_suffix('.jpg')
            save_jpg_copy(scene,tmp,tmp.with_suffix('.jpg'),quality=95)
            tmp.with_suffix('.jpg').replace(jpg)
            row.update(jpg=str(jpg),jpg_bytes=jpg.stat().st_size)
        tmp.replace(path)
        seconds = time.monotonic()-job['started']
        done = job['completed']+j+1
        row.update(elapsed_total_s=round(seconds,3),eta_seconds=round(seconds*(job['count']-done)/done,2))
        if a.out==p.OUT:
            append_progress(row)
        else:
            row.update(camera=p.CAM,settings=settings,source=str(p.BLEND),optics=samples[i],png=str(path))
            p.write(path.with_suffix('.json'),row)
        print('S01 saved',path.name,elapsed,stats,flush=True)


def pack_video(a):
    rows = progress_rows()
    if not all(valid(a,i,rows) for i in range(p.TOTAL)):
        raise RuntimeError('Packing requires 75 validated 4K frames')
    exe = shutil.which('ffmpeg')
    if not exe: raise FileNotFoundError('ffmpeg not found')
    tmp = p.TMP/'s01_4k30_final.mp4'
    cmd = [exe,'-nostdin','-y','-framerate','30','-start_number','1','-i',str(p.OUT/'frame_%04d.png'),
           '-frames:v','75','-an','-c:v','libx264','-crf','16','-pix_fmt','yuv420p',
           '-vf','scale=out_color_matrix=bt709','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
           '-movflags','+faststart',str(tmp)]
    subprocess.run(cmd,cwd=p.TMP,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    tmp.replace(p.OUT/tmp.name)


def schedule(a):
    validate_blend()
    assert a.out.resolve()==a.out
    a.out.mkdir(exist_ok=True)
    rows = progress_rows() if a.out==p.OUT else {}
    todo = [i for i in a.frames if a.redo or not valid(a,i,rows)]
    started = time.monotonic()
    flags = ['--render','--worker','--backend',a.backend,'--width',str(a.width),'--samples',str(a.samples),'--tile',str(a.tile),
             '--batch-size',str(a.batch_size),'--start',str(a.start),'--end',str(a.end)]
    flags += ['--preview-3'] if a.preview_3 else ['--single-bench'] if a.single_bench else ['--mode',a.mode]
    for base in range(0,len(todo),a.batch_size):
        batch = todo[base:base+a.batch_size]
        attempt = 0
        while batch:
            (p.TMP/'cuda_failure').unlink(missing_ok=True)
            job = dict(indices=batch,attempt=attempt,started=started,completed=todo.index(batch[0]),count=len(todo))
            p.write(p.TMP/'job.json',job)
            before = time.time_ns()
            crashed = False
            try:
                p.launch(p.BLEND,__file__,*flags)
            except subprocess.CalledProcessError as exc:
                crashed = True
                is_cuda = (p.TMP/'cuda_failure').exists()
                if exc.returncode==9 and not is_cuda: raise
                rows = progress_rows() if a.out==p.OUT else {}
                left = [i for i in batch if not valid(a,i,rows) or (a.redo and png(a,i).stat().st_mtime_ns<before)]
                if len(left) < len(batch):
                    attempt = 0
                elif attempt >= 14:
                    raise RuntimeError(f'Frame batch failed after {attempt} retries: {left}') from exc
                else:
                    attempt += 1
                time.sleep(5)
                batch = left
                continue
            rows = progress_rows() if a.out==p.OUT else {}
            left = [i for i in batch if not valid(a,i,rows) or (a.redo and png(a,i).stat().st_mtime_ns<before)]
            if left: raise RuntimeError(f'Incomplete worker output: {left}')
            attempt = 0
            batch = left
    if a.pack_video: pack_video(a)


def main():
    a = args_parser()
    if a.worker:
        if 'bpy' not in sys.modules: raise SystemExit('Worker requires Blender')
        try:
            worker(a)
        except RuntimeError as exc:
            if any(k in str(exc).lower() for k in ('cuda','optix','out of memory','device lost','illegal address')):
                (p.TMP/'cuda_failure').write_text(str(exc),encoding='utf-8')
            raise
        return
    if not a.render and (not a.pack_video or a.dry_run):
        print(json.dumps(dict(status='DRY_RUN',mode=a.mode,selected_count=len(a.frames),fps=30,
                              batches=[a.frames[i:i+a.batch_size] for i in range(0,len(a.frames),a.batch_size)],
                              samples=a.samples,width=a.width,height=a.height,tile=a.tile,backend=a.backend,
                              first=str(png(a,a.frames[0])),last=str(png(a,a.frames[-1]))),indent=2))
        return
    if 'bpy' in sys.modules: raise SystemExit('Run scheduler with python -B')
    p.environment()
    final = a.out==p.OUT
    if final:
        with PID.open('x',encoding='ascii') as f: f.write(str(os.getpid()))
    try:
        p.protect('before_'+a.mode)
        if a.render: schedule(a)
        elif a.pack_video: pack_video(a)
    finally:
        try:
            p.protect('after_'+a.mode)
        finally:
            if final: PID.unlink(missing_ok=True)
            p.cleanup()


if __name__=='__main__':
    main()
