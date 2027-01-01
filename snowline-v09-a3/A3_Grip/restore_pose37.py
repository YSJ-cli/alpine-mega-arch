import bpy
import json
import math
import pathlib
import sys
import types
from mathutils import Vector

base = pathlib.Path(__file__).resolve().parent
source = (base.parent / 'Checkpoints' / 'A3' / 'A3.blend').resolve()
manifest = json.loads((base / 'A3_Grip.json').read_bytes())
if not bpy.data.filepath or not pathlib.Path(bpy.data.filepath).samefile(source):
    raise RuntimeError('Open the original Checkpoints/A3/A3.blend before running this script')
if source.stat().st_size != manifest['source_bytes'] or bpy.data.is_dirty:
    raise RuntimeError('Only run on an unmodified, freshly opened A3 copy')

def install_module(name):
    path = base / (name + '.py')
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module

previous = {name: sys.modules.get(name) for name in ['placement','stage37']}
old_path = sys.path.copy()
try:
    layout = install_module('placement')
    pose = install_module('stage37')
    def tower_center():
        position = Vector(manifest['focus']['point'])
        camera = layout.cam
        depth = -(camera.matrix_world.inverted() @ position).z
        assert math.isclose(depth, manifest['focus']['depth'], abs_tol=0.02)
        return dict(manifest['focus'], depth=depth)
    pose.tower = tower_center
    scene = layout.scene
    assert scene.camera.name == manifest['focus']['camera']
    for side, letter, sign in pose.sides:
        assert layout.objects.get('EX | grip origin '+letter) is not None
    keys = layout.rig.animation_data.nla_tracks[0].strips[0].action.layers[0].strips[0].channelbags
    for channels in keys:
        for curve in channels.fcurves:
            if any(('mixamorig:'+side+part) in curve.data_path for side,letter,sign in pose.sides for part in ('Hand','ForeArm','Arm')):
                curve.mute = True
    layout.update()
    for side, letter, sign in pose.sides:
        hand, palm = pose.arm(side,sign)
        result = pose.pole_set(side,letter,sign,hand,palm)
        assert (palm-Vector(manifest[side]['grip'])).length < .002
        assert abs(result['tip_depth']-manifest[side]['tip_depth']) < .002
    focus = pose.focus_for_preview()
    assert scene.frame_current == 37 and abs(scene.camera.data.dof.focus_distance-focus['depth']) < .02
    assert abs(focus['lens']-manifest['focus']['lens']) < .001
    assert abs(focus['fstop']-manifest['focus']['fstop']) < .001
    print('GRIP37_PREPARED',focus,flush=True)
finally:
    sys.path[:] = old_path
    for name, module in previous.items():
        if module is None:
            sys.modules.pop(name,None)
        else:
            sys.modules[name] = module
