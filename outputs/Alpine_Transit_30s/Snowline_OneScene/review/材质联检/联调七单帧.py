"""独立抽样入口。使用同一单层队列，复核真实场景日照并记录渲染前后状态。"""
from pathlib import Path
import sys,time,os,traceback
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 联调日照组合 import *
def run():
    guard()
    ticket=read(Path(sys.argv[sys.argv.index('--')+1]))
    started=time.monotonic()
    row=ticket['row'];k=row['key'];stage=H/'样片'/ticket['name']
    need(stage.parent.resolve()==(H/'样片').resolve() and not stage.exists(),151)
    stage.mkdir()
    diag={}
    try:
        plan=read(C/'review/plan.json')
        file=Path(plan['source']);before=file.stat().st_mtime_ns
        need(digest(file)==plan['sha256']==ticket['source'],152)
        for name,value in ticket['tools'].items():need(digest(H/name)==value,153)
        need(row in read(H/'静帧清单.json')['rows'] and k!='TR2',154)
        s=prepare(file,row,ticket['tasks'],diag)
        # 每次运行仅核验一个已通过组合联检的计划帧。
        proof=diag['sun_surface']
        if not isinstance(proof,dict) or not proof:
            raise ValueError(181)
        if bpy.context.scene != s or not s.camera or not s.world:
            raise ValueError(182)
        write(stage/'渲染前核验.json',dict(row=row,solar=proof,frame=s.frame_current,subframe=s.frame_subframe,objects=len(s.objects),materials=len(bpy.data.materials),source=ticket['source']))
        r=s.render;c=s.cycles
        need(s.world is not None and r.engine=='CYCLES' and len(bpy.data.materials)>10 and s.view_settings.view_transform=='AgX',155)
        need(abs(s.view_settings.exposure-.08)<.001,156)
        for vl in s.view_layers:vl.samples=0
        r.film_transparent=False;r.use_persistent_data=False
        r.use_motion_blur=k=='S01' or k.startswith('T')
        r.motion_blur_shutter=row['shutter']
        c.use_adaptive_sampling=True;c.adaptive_threshold=.032;c.adaptive_min_samples=6;c.samples=row['samples']
        c.max_bounces=7 if k.startswith('S02B') else 5
        c.diffuse_bounces=2;c.glossy_bounces=3;c.transmission_bounces=6 if k.startswith('S02B') else 3
        c.transparent_max_bounces=32 if k in ('S03','S04','S06','S02B','S02B_V5_LONG') else 16
        c.volume_bounces=0;c.volume_step_rate=4;c.volume_max_steps=72
        c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE';c.denoising_use_gpu=False
        c.denoising_prefilter='ACCURATE'
        c.denoising_input_passes=next(t.identifier for t in c.bl_rna.properties['denoising_input_passes'].enum_items if 'ALBEDO' in t.identifier and 'NORMAL' in t.identifier)
        c.use_auto_tile=True;c.tile_size=256
        if hasattr(c,'use_bvh_compact_structure'):c.use_bvh_compact_structure=True
        if hasattr(c,'texture_limit_render'):c.texture_limit_render='2048'
        need(all(v.material_override is None for v in s.view_layers) and (r.resolution_x,r.resolution_y)==(1024,576),157)
        need(all(not(v.type=='OUTPUT_FILE' and not v.mute) for v in getattr(getattr(s,'compositing_node_group',getattr(s,'compositor_node_group',None)),'nodes',[])),158)
        r.image_settings.file_format='JPEG';r.image_settings.color_mode='RGB';r.image_settings.quality=99
        raw=stage/'原图.jpg';r.filepath=str(raw)
        guard()
        diag['step']='渲染'
        # 使用活动场景。固定当前机位并完成依赖图更新，避免向渲染操作器再次传入复制场景。
        camera_before=s.camera.name
        frame_before=(s.frame_current,s.frame_subframe)
        bpy.context.view_layer.update()
        if s != bpy.context.scene or s.camera.name != camera_before or s.render.threads!=2 or s.cycles.device!='CPU':
            raise ValueError(183)
        if (s.frame_current,s.frame_subframe)!=frame_before:
            raise ValueError(184)
        write(stage/'开渲检查.json',dict(ready=True,frame=frame_before,samples=c.samples,exposure=s.view_settings.exposure,threads=s.render.threads))
        need('FINISHED' in bpy.ops.render.render(write_still=True),159)
        if bpy.context.scene != s or s.camera.name!=camera_before or (s.frame_current,s.frame_subframe)!=frame_before:
            raise ValueError(185)
        need(before==file.stat().st_mtime_ns and raw.is_file() and raw.stat().st_size>0,160)
        view=raw
        if raw.stat().st_size>=1000000:
            view=stage/'预览.jpg'
            for quality in (95,90,85,80):
                r.image_settings.quality=quality
                bpy.data.images['Render Result'].save_render(filepath=str(view),scene=s)
                if view.stat().st_size<1000000:break
        need(0<view.stat().st_size<1000000,161)
        write(stage/'回执.json',dict(row=row,source=plan['sha256'],tasks=ticket['tasks'],tools=ticket['tools'],
            original_bytes=raw.stat().st_size,view=view.name,size=view.stat().st_size,sha256=digest(view),
            exposure=s.view_settings.exposure,color=s.view_settings.view_transform,steps=diag,
            samples=c.samples,seconds=round(time.monotonic()-started,2)))
        write(stage/'返回核验.json',dict(normal=True,source_unchanged=before==file.stat().st_mtime_ns,bytes=raw.stat().st_size))
    except Exception as ex:
        diag.update(error=type(ex).__name__,line=[t.lineno for t in traceback.extract_tb(ex.__traceback__)][-5:])
        write(stage/'待复核.json',diag)
        raise
if __name__=='__main__':run()
