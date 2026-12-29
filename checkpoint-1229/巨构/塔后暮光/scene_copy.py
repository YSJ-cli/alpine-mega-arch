"""Build a separate editable scene, and verify the saved drivers with autoexec off."""
import bpy, hashlib, json, runpy, sys
from pathlib import Path

root = Path(__file__).resolve().parent
rig = runpy.run_path(str(root / 'bridge_light.py'))
ctrl = rig['CONTROL']
out = root / '雪线巨拱_联合08_塔后暮光_1至10倍.blend'
mode = sys.argv[-1]
s = bpy.context.scene
if mode == 'build':
    assert Path(bpy.data.filepath).resolve()!=out.resolve() and not out.exists()
    sun = rig['install'](s)
    rig['select_gain'](s, 3)
    assert abs(sun.data.energy-2.808)<.0001 and s.camera.name.startswith('T09 ')
    note = bpy.data.texts.new('11 / 迎塔暮光试灯')
    note.write('以联合08为底，打开时位于第1486帧。\n场景属性 → 自定义属性 → '+ctrl+'。\n1 为原版，2、3、5、8、10 为试灯档位，当前 3。\n仅1393–1578帧同时调整太阳直射、透云余晖、冰雾散射。\n保留原暮光直射倍率 1.30、镜头曝光、世界背景、光心、车后门遮罩和尾灯。\n')
    bpy.context.preferences.filepaths.save_version=0
    assert bpy.ops.wm.save_as_mainfile(filepath=str(out), copy=True, compress=True,relative_remap=True)=={'FINISHED'}
    print('BUILT',out,flush=True)
elif mode=='check':
    assert Path(bpy.data.filepath).resolve()==out.resolve() and not bpy.data.libraries
    assert s.frame_current==1486 and s[ctrl]==3. and s.camera.name.startswith('T09 ')
    sun = next(o for o in s.objects if o.type=='LIGHT' and o.data.type=='SUN' and o.data.animation_data and o.data.animation_data.drivers.find('energy'))
    assert abs(sun.data.energy-2.808)<.0001
    checks=[]
    assert s.id_properties_ui(ctrl).as_dict()['max']==10.
    for gain, frame in [(3,1486),(10,1179),(10,1180),(10,1392),(10,1393),(10,1578),(10,1579),(1,1486),(2,1486),(5,1486),(8,1486),(10,1486),(3,1486)]:
        rig['select_gain'](s, gain, frame)
        k = gain if 1393<=frame<=1578 else 1
        expect = .936*k if 1180<=frame<=1578 else 4.8
        assert abs(sun.data.energy-expect)<.0001
        assert abs(s.view_settings.exposure-.08)<.0001
        n=s.world.node_tree.nodes
        for key, base in rig['EMISSION'].items():
            rgb=n[key].inputs[2].default_value[:3]
            assert all(abs(x-k*y)<.0001 for x,y in zip(rgb,base))
        assert n['11 · 迎塔逆光'].inputs[0].default_value==float(1393<=frame<=1578)
        checks.append([gain,frame,s.camera.name,round(sun.data.energy,5),round(n['透云余晖'].inputs[2].default_value[0],5),round(n['冰雾散射'].inputs[2].default_value[0],5)])
    (root/'reopened-10x.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')
    print('VERIFIED',checks,flush=True)
else:
    raise ValueError(mode)
