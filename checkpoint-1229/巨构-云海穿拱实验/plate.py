"""Blender 5.3.1 | Cycles stills for 07. Changes are temporary, not saved."""
import bpy as b, time, json, sys, hashlib, os
from pathlib import Path
P=Path(__file__).resolve().parent
s=b.context.scene
def preview(name,w,n,device='CPU',threads=4):
    if not s.frame_current==1006:s.frame_set(1006)
    b.context.view_layer.update()
    assert s.camera.name.startswith('S06') and abs(s.view_settings.exposure-.08)<1e-5
    output=P/(name+'.png')
    c=s.cycles;r=s.render
    assert r.engine=='CYCLES'
    if device=='OPTIX':
        prefs=b.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type='OPTIX';prefs.refresh_devices()
        for d in prefs.devices:d.use=(d.type=='OPTIX')
        assert any(d.use and d.type=='OPTIX' for d in prefs.devices)
        c.device='GPU'
    else:c.device='CPU'
    r.resolution_x=w;r.resolution_y=w*9//16;r.resolution_percentage=100
    r.threads_mode='FIXED';r.threads=threads
    r.use_border=False;r.use_sequencer=False;r.use_compositing=True
    r.compositor_device='CPU';r.use_persistent_data=True
    # Match still settings for both states. Keep the original lens, sun, grade and frame.
    r.use_motion_blur=False
    c.samples=n;c.use_adaptive_sampling=False;c.use_denoising=True
    c.denoiser='OPENIMAGEDENOISE';c.denoising_use_gpu=False
    c.use_light_tree=False;c.volume_max_steps=384;c.volume_step_rate=1.6
    c.max_bounces=3;c.diffuse_bounces=1;c.glossy_bounces=2
    s.world.cycles.sampling_method='MANUAL';s.world.cycles.sample_map_resolution=128
    r.use_simplify=True;r.simplify_subdivision_render=1;c.texture_limit_render='1024'
    r.image_settings.file_format='PNG';r.image_settings.color_mode='RGB';r.image_settings.color_depth='8'
    r.image_settings.compression=20
    r.filepath=str(output)
    start=time.time()
    print('START',name,w,n,device,threads,'bias',getattr(c,'volume_biased',None),'step',c.volume_step_rate,flush=True)
    assert 'FINISHED' in b.ops.render.render(write_still=True)
    data=dict(file=output.name,blender=b.app.version_string,origin=b.data.filepath,frame=s.frame_current,
              camera=s.camera.name,lens=s.camera.data.lens,cam_matrix=[list(j) for j in s.camera.matrix_world],
              world=s.world.name,sun=s.objects['Stormlight · 10°'].data.energy,exp=s.view_settings.exposure,
              size=[w,r.resolution_y],samples=n,device=device,threads=r.threads,seed=c.seed,
              seconds=round(time.time()-start,2),sha256=hashlib.sha256(output.read_bytes()).hexdigest())
    output.with_suffix('.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print("STILL OK",name,data['seconds'],flush=True)

def state(on):
    ctrl=s.objects.get('07 云海 | 总控')
    if ctrl:
        ctrl['启用']=bool(on);ctrl.update_tag()
        s.frame_set(1006);b.context.view_layer.update()
    elif on:raise ValueError("Open the experiment file first")

if __name__=='__main__':
    arg=sys.argv[sys.argv.index('--')+1:]
    for tag in arg[3:]:
        state(tag!='原版')
        preview(tag,int(arg[0]),int(arg[1]),arg[2])
