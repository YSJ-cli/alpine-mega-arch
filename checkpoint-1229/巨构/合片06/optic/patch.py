"""雪线巨拱 · 03 / 13 共用的 HUD 合像镜。只在调用 apply(scene) 时编辑材质。"""

_GLASS = 'HUD • sapphire combiner'
_MATERIAL = 'D / HUD / 微凸增透玻璃'
_BRANCH = 'HUD06 / 相机透射'
_PORTAL = 'HUD06 / 双界面'
_STEP = 0.00085  # metres along the refracted ray, well below the 5.33 mm minimum thickness


def apply(scene):
    """Keep the two curved interfaces, but keep the viewing path camera-visible in Cycles."""
    # The cockpit mesh is in an instanced collection, outside scene.objects.
    mounts = []
    glass = None
    for obj in scene.objects:
        if obj.instance_type != 'COLLECTION' or not obj.instance_collection:
            continue
        candidate = obj.instance_collection.all_objects.get(_GLASS)
        if candidate is not None:
            mounts.append(obj.name)
            glass = candidate
    if glass is None or not glass.material_slots:
        raise ValueError('找不到座舱实例中的 HUD 合像镜')
    mat = glass.material_slots[0].material
    if mat is None or mat.name != _MATERIAL or mat.users != 1 or not mat.node_tree:
        raise ValueError('HUD 玻璃材质或共享范围已改变，未修改')
    nt = mat.node_tree
    nodes = nt.nodes
    ref = nodes['Refraction BSDF']
    coat = nodes['Mix Shader']
    path = nodes['Light Path']
    ior = ref.inputs['IOR'].default_value
    color = tuple(ref.inputs['Color'].default_value)
    summary = dict(object=glass.name, material=mat.name, instances=sorted(mounts),
                   ior=ior, surface_rgb=list(color[:3]), transparent_steps=2, ray_step_mm=_STEP * 1000,
                   method='Cycles / Snell ray portal at each camera interface')
    socket = coat.inputs[1]
    source = socket.links[0].from_node if socket.is_linked else None
    if source == nodes.get(_BRANCH) and source is not None:
        if (source.inputs[2].is_linked and source.inputs[2].links[0].from_node == nodes.get(_PORTAL)
                and source.inputs[1].is_linked and source.inputs[1].links[0].from_node == ref):
            return dict(summary, changed=False)
        raise ValueError('HUD 相机透射分支不完整')
    if (source != ref or nodes.get(_BRANCH) or nodes.get(_PORTAL) or ior <= 1.0
            or any(ref.inputs[key].is_linked for key in ('Color', 'IOR', 'Normal', 'Roughness'))
            or ref.inputs['Roughness'].default_value > 1e-5):
        raise ValueError('HUD 原始双界面材质已改变，未修改')

    made = []
    link = nt.links.new

    def add(kind, name, label, x, y):
        n = nodes.new('ShaderNode' + kind)
        made.append(n)
        n.name = name
        n.label = label
        n.location = (x, y)
        n.width = 178
        n.select = False
        return n

    # The normal already faces the incoming side (Cycles flips it on backfaces).
    # Geometry.Incoming points towards the previous vertex, hence the minus sign.
    try:
        geo = add('NewGeometry', 'HUD06 / 几何', '微凸面 · 实际交点和法线', -1430, -350)
        travel = add('VectorMath', 'HUD06 / 入射', '传播方向 · −Incoming', -1180, -330)
        travel.operation = 'SCALE'
        travel.inputs['Scale'].default_value = -1.0
        link(geo.outputs['Incoming'], travel.inputs[0])
        ratio = add('Math', 'HUD06 / 相对折射率', '入射 1/n · 出射 n', -1180, -635)
        ratio.operation = 'MULTIPLY_ADD'
        link(geo.outputs['Backfacing'], ratio.inputs[0])
        ratio.inputs[1].default_value = ior - 1.0 / ior
        ratio.inputs[2].default_value = 1.0 / ior
        bend = add('VectorMath', 'HUD06 / Snell', '按双面曲率折射', -940, -370)
        bend.operation = 'REFRACT'
        link(travel.outputs['Vector'], bend.inputs[0])
        link(geo.outputs['Normal'], bend.inputs[1])
        link(ratio.outputs[0], bend.inputs['Scale'])
        # At kilometre-scale coordinates the float32 hit can round back onto the
        # first surface. Advance along the same optical line, not along the normal.
        start = add('VectorMath', 'HUD06 / 起点', '沿光路前进 0.85 mm', -700, -720)
        start.operation = 'MULTIPLY_ADD'
        link(bend.outputs['Vector'], start.inputs[0])
        start.inputs[1].default_value = (_STEP,) * 3
        link(geo.outputs['Position'], start.inputs[2])
        portal = add('BsdfRayPortal', _PORTAL, '沿折射方向延续相机视线', -405, -650)
        link(start.outputs['Vector'], portal.inputs['Position'])
        portal.inputs['Color'].default_value = color
        link(bend.outputs['Vector'], portal.inputs['Direction'])
        # Only the viewing lobe changes. Keep the original indirect refraction,
        # coating Fresnel/Glossy pair, transparent shadow path and edge material.
        branch = add('MixShader', _BRANCH, '间接折射 / 相机成像', -115, -333)
        link(path.outputs['Is Camera Ray'], branch.inputs[0])
        link(ref.outputs[0], branch.inputs[1])
        link(portal.outputs[0], branch.inputs[2])
        link(branch.outputs[0], socket)
    except Exception:
        for n in reversed(made):
            nodes.remove(n)
        if not socket.is_linked:
            link(ref.outputs[0], socket)
        raise
    ref.location = (-405, -312)
    return dict(summary, changed=True)
