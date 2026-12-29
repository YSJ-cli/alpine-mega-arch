"""只采集本轮 13 镜各三张原生 2K PNG，不启动整片或长版编码。"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import time
from pathlib import Path

import bpy

BASE = Path(__file__).resolve().parent
CFG = json.loads((BASE / '镜头复验' / '投产配置.json').read_text(encoding='utf-8-sig'))
SOURCE = Path(CFG['src'])
OUT = Path(CFG['out']) / '主片39张静帧PNG'
HEADS = [1, 181, 241, 601, 691, 781, 931, 1081, 1180, 1319, 1393, 1579, 1633, 2083]


def require(value, message):
    if not value:
        raise RuntimeError(message)


def shot_frames(shot):
    start = HEADS[shot - 1]
    end = HEADS[shot] - 1
    span = end - start
    return [int(round(start + span * fraction)) for fraction in (0.2, 0.5, 0.8)]


def png_info(path):
    with path.open('rb') as handle:
        data = handle.read(32)
    require(data[:8] == b'\x89PNG\r\n\x1a\n', 'PNG 签名异常')
    width, height = struct.unpack('>II', data[16:24])
    return width, height


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def active_camera(scene, frame, markers):
    selected = None
    for marker_frame, camera in markers:
        if marker_frame <= frame:
            selected = camera
        else:
            break
    require(selected is not None, '缺少机位切点')
    scene.camera = selected
    return selected.name


def setup(scene):
    require(SOURCE.is_file(), '源工程缺失')
    require(len(bpy.data.scenes) == 1, '场景数量异常')
    markers = sorted(
        [(marker.frame, marker.camera) for marker in scene.timeline_markers if marker.camera],
        key=lambda item: item[0],
    )
    require(len(markers) == 13, '机位数量异常')
    require([frame for frame, _ in markers] == HEADS[:-1], '机位切点异常')
    preferences = bpy.context.preferences.addons['cycles'].preferences
    preferences.compute_device_type = 'OPTIX'
    preferences.refresh_devices()
    for device in preferences.devices:
        device.use = device.type == 'OPTIX'
    require(any(device.use and device.type == 'OPTIX' for device in preferences.devices), 'GPU 不可用')
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU'
    # 收尾独立副本的速度设置，保持 2K、Cycles、OPTIX、PNG 与原工程不变。
    scene.cycles.samples = 8
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.12
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.volume_bounces = 0
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPTIX'
    scene.cycles.denoising_use_gpu = True
    scene.render.resolution_x = 2560
    scene.render.resolution_y = 1440
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.image_settings.compression = 0
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    return markers


def write_index(index_path, records):
    temp = index_path.with_suffix('.tmp')
    temp.write_text(json.dumps({'source': SOURCE.name, 'resolution': [2560, 1440], 'format': 'PNG', 'lossless': True, 'byte_limit_exception': '本轮39张静帧', 'records': records}, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(index_path)


def render_shot(shot):
    OUT.mkdir(parents=True, exist_ok=True)
    index_path = OUT / '静帧索引.json'
    if index_path.is_file():
        index = json.loads(index_path.read_text(encoding='utf-8'))
        records = list(index.get('records', []))
    else:
        records = []
    existing = {(record['shot'], record['sample']): record for record in records}
    scene = bpy.context.scene
    markers = setup(scene)
    for sample, frame in enumerate(shot_frames(shot), 1):
        key = (shot, sample)
        filename = f'镜{shot:02d}_张{sample:02d}_帧{frame:04d}.png'
        destination = OUT / filename
        if key in existing and destination.is_file():
            continue
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        camera_name = active_camera(scene, frame, markers)
        scene.render.filepath = str(destination)
        began = time.time()
        bpy.ops.render.render(write_still=True, scene=scene.name)
        require(destination.is_file(), '静帧未落盘')
        width, height = png_info(destination)
        require((width, height) == (2560, 1440), '静帧尺寸异常')
        size = destination.stat().st_size
        require(size > 0, '静帧为空')
        record = {'shot': shot, 'sample': sample, 'frame': frame, 'camera': camera_name, 'file': filename, 'size': size, 'sha256': sha256(destination), 'width': width, 'height': height, 'format': 'PNG', 'lossless': True, 'seconds': round(time.time() - began, 2)}
        existing[key] = record
        records = [existing[k] for k in sorted(existing)]
        write_index(index_path, records)
        print(f'still_ready shot={shot} sample={sample} frame={frame} bytes={size}', flush=True)
    require(sum(1 for record in records if record['shot'] == shot) == 3, '本镜数量异常')
    print(f'shot_ready shot={shot} count=3', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--shot', type=int, nargs='+', required=True)
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    args = parser.parse_args(argv)
    require(all(1 <= shot <= 13 for shot in args.shot), '镜号异常')
    for shot in args.shot:
        render_shot(shot)


if __name__ == '__main__':
    main()
