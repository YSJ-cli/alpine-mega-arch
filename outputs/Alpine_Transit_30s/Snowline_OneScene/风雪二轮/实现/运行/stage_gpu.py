import sys, os, math, hashlib
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(HERE))
from inspect_scene import (
    read,
    put,
    e,
    master,
    review,
    sceneinfo,
    explorer,
    M,
    N,
    OUTPUT,
    REPORTS,
    resolve,
)
import bpy
import numpy as np

DEPENDENCIES = BASE / '依赖'
DEPENDENCY_MANIFEST = BASE / '依赖摘要.json'


def check(test, reason):
    if not test:
        raise RuntimeError(reason)


def digest(path):
    with Path(path).open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def verify_dependencies():
    manifest = read(DEPENDENCY_MANIFEST)
    for relative, expected in manifest.items():
        path = DEPENDENCIES / Path(relative)
        check(
            path.is_file() and digest(path) == expected,
            'dependency digest: ' + relative,
        )
    return manifest


def guard():
    check(sys.argv[-2:] == ['--cycles-device', 'OPTIX'], 'device')
    check(
        bpy.app.background
        and not bpy.context.preferences.filepaths.use_scripts_auto_execute,
        'background',
    )


sys.path.insert(0, str(M))
from plan import loadmod
from 八实测适配 import install
from adapter import install_sky

plan = read(resolve(e['still_plan']))
local_frames = [78, 61, 234, 62, 62]
track_keys = list(plan['tracks'])[:5]
check(len(track_keys) == 5, 'plan tracks')
rows = []
for key, local_frame in zip(track_keys, local_frames):
    matches = [
        row
        for row in plan['rows']
        if row['key'] == key and row['local'] == local_frame
    ]
    check(len(matches) == 1, 'plan row')
    row = matches[0]
    check(
        key in sceneinfo['shots']
        and sceneinfo['shots'][key]['start']
        <= row['source']
        <= sceneinfo['shots'][key]['end'],
        'plan scene range',
    )
    rows.append(row)


def stage(shot, live=False):
    guard()
    check(1 <= shot <= 5, 'shot')
    verify_dependencies()
    row = rows[shot - 1]
    frame = row['source']
    base = math.floor(frame)
    context = bpy.context
    note = {}
    modules = {}
    hashes = {}

    def module(slot):
        path = N / slot / 'patch.py'
        hashes[slot] = digest(path)
        mod = loadmod(path, 'material_patch_' + slot)
        modules[slot] = install(mod, slot, scene, note)
        return modules[slot]

    check(
        'FINISHED'
        in bpy.ops.wm.open_mainfile(
            filepath=str(master), load_ui=False, use_scripts=False
        ),
        'open',
    )
    scene = context.scene
    check(
        len(bpy.data.scenes) == 1
        and sum(bool(marker.camera) for marker in scene.timeline_markers) == 13
        and scene.frame_end == 2082,
        'scene',
    )
    scene.frame_set(base)
    context.view_layer.update()
    check(
        scene.camera.name == sceneinfo['shots'][row['key']]['camera'],
        'camera',
    )
    original = scene.camera.name
    layers = row['layers']
    if '一' in layers:
        arc = module('一')
        temp = arc.apply(scene)
        check(arc.verify(temp), 'arc')
        camera = arc.seek(temp, row['local'])
        scene.collection.objects.link(camera)
        marker, = [
            item
            for item in scene.timeline_markers
            if item.camera and item.frame == arc.START
        ]
        marker.camera = camera
        bpy.data.scenes.remove(temp)
        scene.frame_set(base, subframe=frame - base)
        context.view_layer.update()
        check(
            scene.camera == camera
            and abs(
                abs(
                    scene.camera.matrix_world.to_quaternion().dot(
                        __import__('mathutils').Quaternion(
                            arc.sample(row['local'])['quaternion']
                        )
                    )
                )
                - 1
            )
            < 1e-5,
            'arc transform',
        )
    render = scene.render
    render.engine = 'CYCLES'
    render.threads_mode = 'FIXED'
    render.threads = 4
    scene.cycles.device = 'GPU'
    render.compositor_device = 'GPU'
    render.resolution_percentage = 100
    render.resolution_x = 1280
    render.resolution_y = 720
    render.pixel_aspect_x = render.pixel_aspect_y = 1.0
    render.use_border = False
    render.use_multiview = False
    render.use_sequencer = False

    def verify():
        check(
            scene == context.scene
            and len(bpy.data.scenes) == 1
            and abs(scene.frame_current + scene.frame_subframe - frame) < 1e-4,
            'time',
        )
        check(
            math.dist(scene.camera.matrix_world.translation, row['eye']) < 0.006,
            'eye',
        )
        check(
            scene.world
            and len(bpy.data.materials) >= 491
            and all(layer.material_override is None for layer in scene.view_layers),
            'materials',
        )
        check(
            scene.view_settings.view_transform == 'AgX'
            and abs(scene.view_settings.exposure - 0.08) < 0.001,
            'grade',
        )
        check(
            not any(
                node.type == 'OUTPUT_FILE' and not node.mute
                for node in getattr(
                    getattr(
                        scene,
                        'compositing_node_group',
                        getattr(scene, 'compositor_node_group', None),
                    ),
                    'nodes',
                    [],
                )
            ),
            'outputs',
        )

    verify()
    if '七' in layers:
        sky = module('七')
        sky.locate(scene.world.node_tree)
    weather = module('五')
    solar = module('六')
    solar.apply(scene)
    cloud = module('八')
    cloud.apply(scene)
    if '七' in layers:
        install_sky(scene, sky, solar)
    guard_info = {}
    if '九' in layers:
        ice = module('九')
        state = ice.pose(scene)
        check(state, 'cabin pose')
        ice.geometry_guard(scene, state[2])
        glass = state[-1].b['glass']
        rig = np.array(state[1].matrix_world)
        local = (np.linalg.inv(rig) @ np.array(scene.camera.matrix_world))[:3, 3]
        distance = np.linalg.norm(glass - local, axis=1)
        guard_info = {
            'glass': len(glass),
            'range': [float(distance.min()), float(distance.max())],
        }
    if '十' in layers:
        wear = module('十')
        wear.apply(scene)
        status = wear.verify(scene)
        check(status['全部通过'], 'material wear')
        guard_info['wear'] = status['已隔离']
    context.view_layer.update()
    verify()
    check(set(layers) == set(modules), 'layers')
    check(solar.verify(scene), 'sun')
    meta = {
        'shot': shot,
        'row': row,
        'source': digest(master),
        'camera': scene.camera.name,
        'native': original,
        'view': [list(value) for value in scene.camera.matrix_world],
        'materials': len(bpy.data.materials),
        'scenes': len(bpy.data.scenes),
        'layers': hashes,
        'asset': guard_info,
        'exposure': scene.view_settings.exposure,
        'color': scene.view_settings.view_transform,
        'lens': scene.camera.data.lens,
        'clip': scene.camera.data.clip_start,
        'legacy': len(list(weather._old(scene))),
        'dof': scene.camera.data.dof.use_dof,
        'material_overrides': sum(
            layer.material_override is not None for layer in scene.view_layers
        ),
    }
    check(meta['source'] == sceneinfo['sha256'] == plan['source'], 'source')
    if live:
        REPORTS.mkdir(parents=True, exist_ok=True)
        os.environ['RSCOPE'] = str(REPORTS)
        os.environ['SNOW_SHOT'] = str(shot)
        os.environ['SNOW_PHASE'] = 'render'
        import snow
        import snow_motion_r2 as motion

        motion.ROOT = REPORTS.resolve()
        motion.SHOT = shot
        motion.MODE = 'render'
        motion.REPORT = motion.ROOT / f'风雪实测_{shot:02d}_render.json'
        motion.LOG = {
            'shot': shot,
            'stage': 'render',
            'gain': 1.21,
            'wind_rule': 'Rotate each original transverse orbit about its own unchanged axial component. Its derivative undergoes the same transform.',
        }
        meta['snow'] = snow.apply(
            scene, weather, modules.get('九'), explorer, verify
        )
        verify()
    return scene, meta, verify


if __name__ == '__main__':
    guard()
    verify_dependencies()
    for index in range(1, 6):
        scene, info, _ = stage(index)
        put(OUTPUT / 'probes' / f'probe{index}.json', info)
