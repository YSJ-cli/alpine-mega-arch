"""Run on a copy of Snowline 06–08 in Blender. Changes only the T09 backlight."""
import bpy

CONTROL = '11 · 塔后暮光倍率'
ORIGINAL = '暮光 · 太阳直射倍率'
EMISSION = {'透云余晖': (5.2, 2.74, 1.29), '冰雾散射': (1.14, .68, .36)}

def bind(driver, scene):
    var = driver.variables.new()
    var.name = 'tower'
    var.type = 'SINGLE_PROP'
    t = var.targets[0]
    t.id_type = 'SCENE'
    t.id = scene
    t.data_path = '["' + CONTROL + '"]'

def install(scene):
    nodes = scene.world.node_tree.nodes
    sun = next(o for o in scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and o.data.animation_data and o.data.animation_data.drivers.find('energy'))
    driver = sun.data.animation_data.drivers.find('energy').driver
    if CONTROL in scene:
        assert 'tower' in driver.expression
        return sun
    assert abs(scene[ORIGINAL]-1.30) < .0001
    assert driver.expression == '0.72*gain if 1180 <= frame < 1579 else 4.8', driver.expression
    for name, base in EMISSION.items():
        q = nodes[name]
        assert not q.inputs[2].is_linked and q.blend_type == 'ADD'
        assert all(abs(a-b)<.0001 for a,b in zip(q.inputs[2].default_value,base))
    scene[CONTROL] = 1.0
    scene.id_properties_ui(CONTROL).update(min=1., max=10., soft_min=1., soft_max=10., description='仅第11镜 / 直射、透云余晖和冰雾散射同步调整。1 为原版，试灯可选 2、3、5、8、10。')
    bind(driver,scene)
    driver.expression = '0.72*gain*tower if 1393 <= frame < 1579 else (' + driver.expression + ')'
    for name, base in EMISSION.items():
        for i, val in enumerate(base):
            d = nodes[name].inputs[2].driver_add('default_value',i).driver
            bind(d,scene)
            d.expression = f'{val}*tower if 1393 <= frame < 1579 else {val}'
    return sun

def select_gain(scene, gain, frame=1486):
    assert 1.0 <= gain <= 10.0
    scene[CONTROL] = float(gain)
    scene.update_tag()
    scene.frame_set(frame)
    bpy.context.view_layer.update()

if __name__ == '__main__':
    s = bpy.context.scene
    install(s)
    select_gain(s, 1.0, s.frame_current)
