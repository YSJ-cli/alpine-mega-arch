import json
import sys
import time
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
D = Path(__file__).resolve().parent
sys.path.insert(0, str(D))
from stage_gpu import (
    BASE,
    DEPENDENCIES,
    OUTPUT,
    REPORTS,
    bpy,
    check,
    digest,
    guard,
    master,
    put,
    read,
    stage,
)


def configure(scene, row):
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.refresh_devices()
    devices = list(prefs.devices)
    for item in devices:
        item.use = item.type == 'OPTIX'
    enabled = [item.type for item in devices if item.use]
    check(
        enabled
        and all(kind == 'OPTIX' for kind in enabled)
        and not any(item.use for item in devices if item.type == 'CPU'),
        'gpu capability',
    )
    check(
        scene.cycles.device == 'GPU' and sys.argv[-1] == 'OPTIX',
        'GPU only',
    )
    for layer in scene.view_layers:
        layer.samples = 0
    render = scene.render
    cycles = scene.cycles
    render.film_transparent = False
    render.use_persistent_data = False
    render.use_motion_blur = bool(
        row['key'] == 'S01' or row['key'].startswith('T')
    )
    render.motion_blur_shutter = row['shutter']
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = 0.032
    cycles.adaptive_min_samples = 6
    cycles.samples = 48
    cycles.max_bounces = 7 if '九' in row['layers'] else 5
    cycles.diffuse_bounces = 2
    cycles.glossy_bounces = 3
    cycles.transmission_bounces = 6 if '九' in row['layers'] else 3
    cycles.transparent_max_bounces = (
        32
        if row['key'] in ('S03', 'S04', 'S06', 'S02B', 'S02B_V5_LONG')
        else 16
    )
    cycles.volume_bounces = 0
    cycles.volume_step_rate = 4
    cycles.volume_max_steps = 72
    cycles.use_denoising = True
    cycles.denoiser = 'OPTIX'
    cycles.denoising_use_gpu = True
    cycles.denoising_prefilter = 'ACCURATE'
    cycles.denoising_input_passes = next(
        item.identifier
        for item in cycles.bl_rna.properties[
            'denoising_input_passes'
        ].enum_items
        if 'ALBEDO' in item.identifier and 'NORMAL' in item.identifier
    )
    cycles.use_auto_tile = True
    cycles.tile_size = 256
    if hasattr(cycles, 'use_bvh_compact_structure'):
        cycles.use_bvh_compact_structure = True
    if hasattr(cycles, 'texture_limit_render'):
        cycles.texture_limit_render = '2048'
    render.image_settings.file_format = 'JPEG'
    render.image_settings.color_mode = 'RGB'
    render.image_settings.quality = 98
    check(
        (
            render.resolution_x,
            render.resolution_y,
            render.resolution_percentage,
        )
        == (1280, 720, 100)
        and render.threads == 4
        and cycles.device == 'GPU',
        'settings',
    )
    return {
        'backend': prefs.compute_device_type,
        'enabled': enabled,
        'compositor': render.compositor_device,
        'denoiser': cycles.denoiser,
        'gpu_denoise': cycles.denoising_use_gpu,
        'samples': cycles.samples,
        'shutter': render.motion_blur_shutter,
        'threshold': cycles.adaptive_threshold,
        'threads': render.threads,
        'device': cycles.device,
        'engine': render.engine,
        'quality': render.image_settings.quality,
        'blur': render.use_motion_blur,
        'denoise': cycles.use_denoising,
    }


def code_digests():
    files = {
        BASE / '运行配置.json',
        D / 'inspect_scene.py',
        D / 'stage_gpu.py',
        D / 'produce_gpu.py',
        D / 'snow.py',
        D / 'snow_motion_r2.py',
    }
    files.update(path for path in DEPENDENCIES.rglob('*') if path.is_file())
    return {
        path.relative_to(BASE).as_posix(): digest(path)
        for path in sorted(files)
    }


def run(shot, render):
    check(1 <= shot <= 5, 'shot')
    views = OUTPUT / 'images'
    out = views / f'{shot:02d}.jpg'
    proof = REPORTS / f'done{shot}.json'
    ticket = REPORTS / f'start{shot}.json'
    if proof.exists() and out.exists():
        saved = read(proof)
        check(
            digest(out) == saved['sha256']
            and out.stat().st_size == saved['bytes'],
            'prior proof',
        )
        return saved
    check(
        not (out.exists() or proof.exists() or ticket.exists()),
        'duplicate',
    )
    before = master.stat().st_mtime_ns
    started = time.monotonic()
    scene, meta, verify = stage(shot, True)
    meta['config'] = configure(scene, meta['row'])
    meta['code'] = code_digests()
    guard()
    verify()
    quality = meta['snow']
    body = quality['contact']
    check(
        0.7 < quality['flow_agreement'] < 1.0
        and quality['spread'] > 0.005
        and quality['in_view'] > 500
        and quality['approach'] > 0,
        'quality',
    )
    if shot == 1:
        check(
            body['attached'] > 0 and body['rebound'] > 0,
            'body',
        )
    if shot == 3:
        check(
            quality['glass_culled'] > 0
            and quality['min_glass_gap'] > 0.00029,
            'cabin',
        )
    put(REPORTS / f'gate{shot}.json', meta)
    if not render:
        return meta
    views.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    check(not out.exists(), 'duplicate file')
    settings = scene.render
    settings.filepath = str(out)
    settings.use_overwrite = False
    settings.use_placeholder = False
    meta['started'] = time.time()
    with ticket.open('x', encoding='utf8') as file:
        json.dump(meta, file, ensure_ascii=False, indent=1)
    check(
        'FINISHED' in bpy.ops.render.render(write_still=True),
        'engine',
    )
    verify()
    check(
        scene.cycles.device == 'GPU'
        and scene.render.threads == 4
        and all(
            item.type == 'OPTIX'
            for item in bpy.context.preferences.addons[
                'cycles'
            ].preferences.devices
            if item.use
        ),
        'backend',
    )
    check(
        master.stat().st_mtime_ns == before
        and digest(master) == meta['source'],
        'original',
    )
    check(out.is_file() and out.stat().st_size > 0, 'file')
    if out.stat().st_size >= 1000000:
        archive = OUTPUT / '原件'
        archive.mkdir(exist_ok=True)
        retained = archive / out.name
        check(not retained.exists(), 'archive duplicate')
        out.rename(retained)
        for quality_level in (96, 94, 92, 89, 85):
            settings.image_settings.quality = quality_level
            bpy.data.images['Render Result'].save_render(
                filepath=str(out), scene=scene
            )
            if out.stat().st_size < 1000000:
                break
    check(0 < out.stat().st_size < 1000000, 'review size')
    meta.update(
        finished=time.time(),
        elapsed=time.monotonic() - started,
        sha256=digest(out),
        bytes=out.stat().st_size,
        review_quality=settings.image_settings.quality,
    )
    put(proof, meta)
    return meta


def selection(argv):
    check('--' in argv, 'arguments')
    tail = argv[argv.index('--') + 1 :]
    check(len(tail) >= 2, 'arguments')
    mode, numbers = tail[:2]
    check(
        mode in ('produce', 'check')
        and numbers
        and len(set(numbers)) == len(numbers)
        and set(numbers) <= set('12345'),
        'selection',
    )
    return mode, numbers


if __name__ == '__main__':
    mode, numbers = selection(sys.argv)
    REPORTS.mkdir(parents=True, exist_ok=True)
    for number in numbers:
        try:
            run(int(number), mode == 'produce')
        except BaseException:
            (REPORTS / f'failure{number}.txt').write_text(
                traceback.format_exc(), encoding='utf8'
            )
            raise
