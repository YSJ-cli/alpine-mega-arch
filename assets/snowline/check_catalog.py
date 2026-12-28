"""From this directory: blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P check_catalog.py"""
from pathlib import Path
from collections import Counter
import json
import bpy

root = Path(__file__).resolve().parent
entries = json.loads((root / 'scenes.json').read_text(encoding='utf-8'))
files = {e['file']: e['images'] for e in entries}
for path in [*files, 'Snowline_Catalog.blend']:
    if (root / path).stat().st_size < 1024:
        raise ValueError(f'{path} 缺少完整数据，请先运行 git lfs pull')

bpy.ops.wm.open_mainfile(filepath=str(root / 'Snowline_Catalog.blend'), use_scripts=False, load_ui=True)
data = bpy.data
assert len(data.libraries) == len(files)
for lib in data.libraries:
    assert lib.filepath.startswith('//') and not lib.is_missing, lib.filepath
    assert Path(lib.filepath[2:]).as_posix() in files, lib.filepath
    assert Path(bpy.path.abspath(lib.filepath)).resolve().is_relative_to(root)
assert len(data.scenes) == len(entries), list(data.scenes.keys())
assert bpy.context.scene.name == entries[0]['scene']
images = Counter()
for img in data.images:
    if img.source in {'GENERATED', 'VIEWER'}:
        continue
    assert img.packed_file and img.packed_file.size > 0, img.name
    images[Path(img.library.filepath[2:]).as_posix()] += 1
assert all(images[k] == count for k, count in files.items()), images
for item in entries:
    scene = data.scenes[item['scene']]
    bpy.context.window.scene = scene
    assert len(scene.objects) == item['objects'], scene.name
    assert scene.camera and scene.camera.name == item['camera'] and scene.camera.name in scene.objects
    assert [scene.frame_start, scene.frame_current, scene.frame_end, scene.render.fps] == item['frames']
    assert all(o.library and Path(o.library.filepath[2:]).as_posix() == item['file'] and not o.is_missing for o in scene.objects)
    for frame in {scene.frame_start, item['frames'][1], scene.frame_end}:
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        assert all(not o.data or not o.data.is_missing for o in scene.objects)
    scene.frame_set(item['frames'][1])
    print('OK', scene.name, len(scene.objects), scene.camera.name, flush=True)
print('CHECKED', len(files), 'files,', len(entries), 'scenes,', sum(images.values()), 'packed images')
