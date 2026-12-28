"""独立环境、相机及屏幕编码对比。只接受三个指定输出，不向源工程保存。"""
import os, sys, json, traceback, time, hashlib, zlib, struct, importlib
from pathlib import Path
M=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(M))
from probe import guard as guard
import truck_display as bridge
import bpy,numpy as np
def need(cond,code):
    if not cond:raise ValueError(code)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def put(p,d):
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(d,ensure_ascii=False,allow_nan=False),encoding='utf8')
    os.replace(tmp,p)
def display_copy(scene,folder):
    r=scene.render
    r.image_settings.file_format='PNG'
    r.image_settings.color_mode='RGB'
    r.image_settings.color_depth='8'
    r.image_settings.compression=95
    base=folder/'独立底图.png'
    rr=bpy.data.images['Render Result']
    rr.save_render(filepath=str(base),scene=scene)
    if base.stat().st_size>=1000000:
        r.image_settings.file_format='JPEG'
        for quality in [99,97,95,90,85]:
            r.image_settings.quality=quality
            base=folder/('底图副本'+str(quality)+'.jpg')
            rr.save_render(filepath=str(base),scene=scene)
            if base.stat().st_size<1000000:break
    need(0<base.stat().st_size<1000000,211)
    im=bpy.data.images.load(str(base),check_existing=False)
    try:
        im.colorspace_settings.name='Non-Color'
        im.reload()
        need(tuple(im.size)==(1024,576) and im.channels==4,212)
        a=np.empty(1024*576*4,np.float32)
        im.pixels.foreach_get(a)
        need(np.isfinite(a).all() and a.min()>=0 and a.max()<=1,213)
        pixels=np.rint(a.reshape(576,1024,4)[::-1,:,:3]*255).astype(np.uint8)
    finally:bpy.data.images.remove(im)
    return base,pixels
def png(pixels):
    def chunk(tag,payload):
        return struct.pack('>I',len(payload))+tag+payload+struct.pack('>I',zlib.crc32(tag+payload))
    assert pixels.shape==(576,1024,3) and pixels.dtype==np.uint8
    raw=b''.join(b'\x01'+np.diff(row,axis=0,prepend=np.zeros((1,3),np.uint8)).tobytes() for row in pixels)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1024,576,8,2,0,0,0))+chunk(b'sRGB',b'\x00')+chunk(b'IDAT',zlib.compress(raw,9))+chunk(b'IEND',b'')
def main():
    guard()
    job=load(Path(sys.argv[sys.argv.index('--')+1]))
    row=job['row']
    need(row in load(M/'静帧清单.json')['rows'] and row['group']=='独立货车' and row['local'] in [21,70,119],201)
    folder=M/'独立样片'/str(row['local'])
    folder.mkdir(parents=True,exist_ok=False)
    t=time.monotonic()
    out=dict(ok=False,stage='来源核查')
    try:
        root=M.parents[1]
        need(all(sha(root/name)==h for name,h in job['code'].items()),202)
        sys.path.insert(0,str(root/'tools'))
        restore=importlib.import_module('truck')
        patch,pl,frames=bridge.mapping()
        doc,asset,cam,ref,_,_=restore._resolve(pl.shot)
        real=Path(doc['source_blend'])
        need(sha(real)==job['source'] and cam['frames'][69]==ref and doc['source']==310,203)
        st=real.stat().st_mtime_ns
        guard()
        out['stage']='恢复独立场景'
        loaded=restore.prepare(pl.shot)
        s=bpy.context.scene
        need(s.name==doc['scene_name']==loaded['scene_name'] and Path(bpy.data.filepath)==real and s.camera.name==pl.camera,204)
        r=s.render
        r.engine='CYCLES'
        r.resolution_x,r.resolution_y,r.resolution_percentage=1024,576,100
        r.pixel_aspect_x=r.pixel_aspect_y=1.
        r.use_border=r.use_crop_to_border=r.use_persistent_data=False
        r.use_motion_blur=True
        r.motion_blur_shutter=.17
        r.threads_mode='FIXED'
        r.threads=2
        c=s.cycles
        c.device='CPU'
        for layer in s.view_layers:layer.samples=0
        c.samples=row['samples']
        c.use_adaptive_sampling=True
        c.adaptive_threshold=.032
        c.adaptive_min_samples=6
        c.use_denoising=True
        c.denoiser='OPENIMAGEDENOISE'
        c.denoising_use_gpu=False
        c.max_bounces=5
        c.transparent_max_bounces=32
        c.use_auto_tile=True
        c.tile_size=256
        s.render.compositor_device='CPU'
        out['stage']='独立机位核查'
        for f in (21,119,70,row['local']):
            hit=next(v for v in load(M/'静帧清单.json')['rows'] if v['group']=='独立货车' and v['local']==f)
            s.frame_set(hit['source'])
            bpy.context.view_layer.update()
            bridge.check_camera(s,doc,hit)
        need(s.world and c.device=='CPU' and r.threads==2 and len(bpy.data.materials)>10,205)
        need(not r.use_compositing and not r.use_sequencer and not r.use_border,206)
        out.update(stage='底图渲染',samples=c.samples,materials=len(bpy.data.materials),source=job['source'],row=row,transform=s.view_settings.view_transform,exposure=s.view_settings.exposure)
        guard()
        need('FINISHED' in bpy.ops.render.render(write_still=False,scene=s.name),207)
        guard()
        base,a=display_copy(s,folder)
        out.update(stage='独立暗部',base=base.name,base_sha=sha(base),pixel_sha=hashlib.sha256(a.tobytes()).hexdigest())
        b,stats=bridge.apply_display(s,doc,row,a)
        need(real.stat().st_mtime_ns==st and not np.array_equal(a,b),208)
        corrected=folder/'暗部候选.png'
        corrected.write_bytes(png(b))
        out.update(stage='待独立校验',ok=True,file=corrected.name,sha=sha(corrected),stats=stats,seconds=round(time.monotonic()-t,2))
    except Exception as e:
        out.update(failure=type(e).__name__,lines=[v.lineno for v in traceback.extract_tb(e.__traceback__)[-5:]],reason=e.args[0] if e.args and type(e.args[0])==int else 0)
        raise
    finally:put(folder/'独立回执.json',out)
if __name__=='__main__':main()
