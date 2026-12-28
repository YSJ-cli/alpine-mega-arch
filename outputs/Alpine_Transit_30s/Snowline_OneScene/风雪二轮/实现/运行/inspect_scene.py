from pathlib import Path
import sys, json

sys.dont_write_bytecode = True
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
BASE = HERE.parent


def read(path):
    return json.loads(Path(path).read_text('utf-8-sig'))


def resolve(value):
    path = Path(value)
    return path if path.is_absolute() else (BASE / path).resolve()


e = read(BASE / '运行配置.json')
master = resolve(e['master'])
review = resolve(e['review'])
sceneinfo = read(resolve(e['scene_info']))
explorer = read(resolve(e['explorer']))
M = resolve(e['material_dir'])
N = resolve(e['night_dir'])
OUTPUT = resolve(e['output_dir'])
REPORTS = OUTPUT / '报告'


def put(path, data):
    target = Path(path)
    if not target.is_absolute():
        target = OUTPUT / target
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix + '.part')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=1), 'utf8')
    temp.replace(target)


def snapshot():
    bpy.ops.wm.open_mainfile(
        filepath=str(master), load_ui=False, use_scripts=False
    )
    scene = bpy.context.scene
    scene.frame_set(78)
    bpy.context.view_layer.update()
    root = bpy.data.objects.get(explorer['root'])
    problems = []
    for kind in ('images', 'volumes', 'libraries', 'movieclips', 'fonts', 'sounds'):
        for item in getattr(bpy.data, kind):
            if (
                not item.filepath
                or getattr(item, 'packed_file', None)
                or item.filepath == '<builtin>'
                or getattr(item, 'source', '') in ('GENERATED', 'VIEWER')
            ):
                continue
            if not Path(
                bpy.path.abspath(item.filepath, library=item.library)
            ).is_file():
                problems.append((kind, item.name, item.users, item.filepath))
    info = {
        'version': bpy.app.version_string,
        'scenes': len(bpy.data.scenes),
        'frames': scene.frame_end,
        'cameras': len([m for m in scene.timeline_markers if m.camera]),
        'objects': len(scene.objects),
        'materials': len(bpy.data.materials),
        'engine': scene.render.engine,
        'fps': scene.render.fps,
        'exposure': scene.view_settings.exposure,
        'view': scene.view_settings.view_transform,
        'deps': problems,
        'totals': [
            len(bpy.data.images),
            len(bpy.data.volumes),
            len(bpy.data.libraries),
        ],
        'clip': [scene.camera.data.clip_start, scene.camera.data.clip_end],
        'found': bool(root),
        'children': [],
        'nearby': [],
        'snow': [],
    }
    position = scene.camera.matrix_world.translation
    for obj in scene.objects:
        if obj.type not in ('MESH', 'EMPTY', 'CURVE', 'VOLUME', 'ARMATURE'):
            continue
        pos = (
            obj.matrix_world
            @ (sum((Vector(x) for x in obj.bound_box), Vector()) / 8)
            if obj.type not in ('EMPTY', 'ARMATURE')
            else obj.matrix_world.translation
        )
        distance = (pos - position).length
        row = [
            obj.name,
            obj.type,
            round(distance, 3),
            obj.hide_render,
            [round(x, 3) for x in obj.dimensions],
            len(getattr(obj.data, 'vertices', [])),
            [x.name for x in obj.material_slots],
            obj.parent.name if obj.parent else '',
            [m.type for m in obj.modifiers],
        ]
        if root and (
            obj == root
            or obj in root.children_recursive
            or obj.name in explorer['scarf']
        ):
            info['children'].append(row)
        if distance < 30 and not obj.hide_render:
            info['nearby'].append(row)
        if any(
            key in obj.name.lower()
            for key in (
                'snow',
                '雪',
                '霰',
                'ice',
                'squall',
                'storm',
                'wind',
                '粒',
                '晶',
                'flake',
                '风',
                'streak',
            )
        ):
            info['snow'].append(row)
    put('inventory.json', info)


if __name__ == '__main__':
    snapshot()
