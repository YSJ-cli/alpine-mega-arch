import bpy, hashlib, json, runpy, sys, time
from pathlib import Path

root = Path(__file__).resolve().parent
rig = runpy.run_path(str(root/'bridge_light.py'))
s = bpy.context.scene
c, r = s.cycles, s.render
device, width, spp, gains = sys.argv[sys.argv.index('--')+1:][:4]
outdir = root / (width + '-' + spp)
outdir.mkdir(exist_ok=True)
assert not bpy.data.libraries
sun = rig['install'](s)
print('RIG',sun.name,s[rig['ORIGINAL']],s.view_settings.view_transform,s.view_settings.look,flush=True)
if device != 'CPU':
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = device
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use = d.type == device
    assert any(d.use for d in prefs.devices)
    print('DEVICE', [d.name for d in prefs.devices if d.use], flush=True)
    c.device = 'GPU'
else:
    c.device = 'CPU'
r.engine = 'CYCLES'
r.resolution_percentage = 100
r.resolution_x, r.resolution_y = int(width), int(width)*9//16
r.use_border = r.use_sequencer = False
r.use_persistent_data = True
r.compositor_device = 'CPU'
r.threads_mode = 'FIXED'
r.threads = 10 if device=='CPU' else 6
c.samples = int(spp)
c.use_adaptive_sampling = False
c.use_light_tree = False
c.use_denoising = True
c.denoiser = 'OPENIMAGEDENOISE'
c.denoising_use_gpu = False
im = r.image_settings
im.file_format, im.color_mode, im.color_depth, im.compression = 'PNG','RGB','8',25
assert r.use_motion_blur and r.use_compositing and s.compositing_node_group
for gain in map(int, gains.split(',')):
    f = outdir/f'T09-1486-{gain}x.png'
    if f.exists() and f.with_suffix('.json').exists(): continue
    rig['select_gain'](s, gain)
    ns = s.world.node_tree.nodes
    emission = {n: list(ns[n].inputs[2].default_value[:3]) for n in rig['EMISSION']}
    info = dict(source=bpy.data.filepath, frame=s.frame_current, gain=gain, camera=s.camera.name,
                lens=s.camera.data.lens, matrix=list(map(list,s.camera.matrix_world)),
                sun=sun.data.energy, glow=emission, exposure=s.view_settings.exposure,
                transform=s.view_settings.view_transform, look=s.view_settings.look,
                seed=c.seed, motion_blur=r.use_motion_blur, shutter=r.motion_blur_shutter,
                samples=c.samples, width=r.resolution_x, height=r.resolution_y, device=device)
    print('START',info,flush=True)
    assert s.camera.name.startswith('T09 ') and abs(s.view_settings.exposure-.08)<.0001
    assert abs(sun.data.energy-.936*gain)<.0001 and abs(ns['11 · 迎塔逆光'].inputs[0].default_value-1)<.0001
    for name, values in emission.items():
        assert all(abs(a-b*gain)<.0001 for a,b in zip(values,rig['EMISSION'][name]))
    r.filepath = str(f)
    t = time.monotonic()
    assert bpy.ops.render.render(write_still=True)=={'FINISHED'}
    info.update(seconds=round(time.monotonic()-t,2), sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    f.with_suffix('.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
    print('SAVED',f,info['seconds'],flush=True)
print('COMPLETE',flush=True)
