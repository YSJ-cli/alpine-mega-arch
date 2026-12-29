"""Shared S03/S13 alpine surface. Call material() once and reuse the result."""
from pathlib import Path

import bpy


def _images():
    # In the assembled project the four images already exist, packed by S02.
    # Do not change their paths, packing flags or colour management.
    found = {}
    for key in ('diff', 'ao', 'disp', 'rough'):
        name = 'rock_face_03_' + key + '_2k.jpg'
        image = bpy.data.images.get(name)
        if image is None:
            path = Path(__file__).resolve().parents[2] / '山体07' / name
            image = bpy.data.images.load(str(path), check_existing=False)
            if key != 'diff':
                image.colorspace_settings.name = 'Non-Color'
            image.pack()
        found[key] = image
    return found


def material():
    images = _images()
    mat = bpy.data.materials.new('03 + 13  /  斜层岩壁与风积雪')
    mat.use_nodes = True
    mat['岩壁'] = 'Rock Face 03 · Dario Barresi & Rico Cilliers / Poly Haven · CC0'
    tree = mat.node_tree
    tree.nodes.clear()

    def node(kind, x, y, title=''):
        n = tree.nodes.new('ShaderNode' + kind)
        n.location = (x, y)
        n.label = title
        return n

    def put(v, socket):
        if isinstance(v, bpy.types.NodeSocket):
            tree.links.new(v, socket)
        else:
            socket.default_value = v

    def calc(op, args, x, y, title='', clip=False):
        n = node('Math', x, y, title)
        n.operation = op
        n.use_clamp = clip
        for i, v in enumerate(args):
            put(v, n.inputs[i])
        return n.outputs[0]

    def mad(a, b, c, x, y, title='', clip=False):
        return calc('MULTIPLY_ADD', (a, b, c), x, y, title, clip)

    def vec(op, a, b, x, y, title=''):
        n = node('VectorMath', x, y, title)
        n.operation = op
        put(a, n.inputs[0])
        put(b, n.inputs['Scale' if op == 'SCALE' else 1])
        return n.outputs['Value' if op == 'DOT_PRODUCT' else 'Vector']

    def mix(f, a, b, x, y, title='', mode='MIX'):
        n = node('MixRGB', x, y, title)
        n.blend_type = mode
        for i, v in enumerate((f, a, b)):
            put(v, n.inputs[i])
        return n.outputs[0]

    def attr(k, x, y):
        n = node('Attribute', x, y, k)
        n.attribute_name = k
        return n.outputs['Fac']

    def noise(p, scale, detail, rough, x, y, title):
        n = node('TexNoise', x, y, title)
        for key, v in [('Vector', p), ('Scale', scale), ('Detail', detail), ('Roughness', rough)]:
            put(v, n.inputs[key])
        return n.outputs

    def photo(k, p, x, y, title):
        n = node('TexImage', x, y, title + ' · ' + k)
        n.image = images[k]
        n.projection = 'BOX'
        n.projection_blend = .67
        n.extension = 'REPEAT'
        n.interpolation = 'Linear'
        put(p, n.inputs['Vector'])
        return n.outputs['Color']

    # All terrain tiles share the same world origin. Offset the bedding plane
    # in Z without rotating the box projection away from the cliff normals.
    geo = node('NewGeometry', -3680, 300, '固定世界坐标')
    p = geo.outputs['Position']
    folds = noise(p, .0085, 3.1, .53, -3450, 680, '百米尺度褶皱')
    warp = vec('SCALE', folds['Color'], 23., -3220, 600)
    q = vec('ADD', p, warp, -3000, 540, '岩层偏折')
    dip = vec('DOT_PRODUCT', q, (.206, -.137, 0.), -2780, 550, '地层倾角约 14°')
    offset = node('CombineXYZ', -2570, 540)
    put(dip, offset.inputs['Z'])
    beds = vec('ADD', q, offset.outputs[0], -2350, 540, '斜层坐标')
    uv = vec('MULTIPLY', beds, (1/213, 1/177, 1/109), -2120, 220, '大岩壁')
    uv2 = vec('MULTIPLY', beds, (-1/28.7, 1/37.1, 1/21.3), -2120, -830, '反向错开岩缝')
    large = photo('diff', uv, -1840, 120, '主岩面')
    cavities = photo('ao', uv, -1840, -250, '裂隙')
    high = photo('disp', uv, -1840, -620, '岩阶')
    grain = photo('diff', uv2, -1840, -990, '碎岩')
    small = photo('disp', uv2, -1840, -1360, '碎岩')
    rough = photo('rough', uv2, -1840, -1730, '碎岩')

    # The DEM already encodes slope, lee, elevation and pocket deposition.
    # Keep the transitions broad so sparse vertex samples cannot draw a grid.
    strata_p = vec('MULTIPLY', beds, (.29, .48, 1.94), -2120, 910)
    strata = noise(strata_p, .043, 3.1, .57, -1840, 930, '沉积薄层')[0]
    wind = node('VectorRotate', -2780, 1430, '顺主风向拉长雪舌')
    wind.rotation_type = 'Z_AXIS'
    put(q, wind.inputs['Vector'])
    wind.inputs['Angle'].default_value = -.262
    fan = vec('MULTIPLY', wind.outputs[0], (1.35, .26, .68), -2520, 1420)
    drift = noise(fan, .077, 3.6, .57, -2290, 1510, '吹蚀槽与积雪带')[0]
    crust = noise(fan, .69, 2.2, .52, -2290, 2030, '近景风纹')[0]
    store = attr('S02_snow', -1800, 1620)
    a = mad(drift, .54, store, -1530, 1620)
    b = mad(strata, .34, a, -1320, 1620)
    c = mad(folds[0], .33, b, -1110, 1620)
    d = mad(high, -.21, c, -900, 1620, '裂隙积雪')
    e = mad(crust, .14, d, -690, 1620)
    snow_node = node('MapRange', -470, 1620, '留雪量 · 中心约 0.48')
    snow_node.interpolation_type = 'SMOOTHSTEP'
    snow_node.clamp = True
    for k, v in [('Value', e), ('From Min', .799), ('From Max', 1.273)]:
        put(v, snow_node.inputs[k])
    snow = snow_node.outputs[0]

    # Prevent near-black overlap from raw, warm photographic colour and
    # multiplicative occlusion. Preserve the source's tonal structure.
    cam = node('CameraData', -1450, -1940, '视距 / 米').outputs['View Distance']
    close = mad(cam, -1/1490., 1.075, -1180, -1910, '远景收细纹', True)
    micro = mad(close, .28, .085, -1150, -950)
    rock = mix(micro, large, grain, -890, 80, '大小岩面')
    gray = node('RGBToBW', -670, -140)
    put(rock, gray.inputs[0])
    muted = mix(.77, rock, gray.outputs[0], -440, 80, '保留少量矿物色')
    base = mix(1., muted, (.78, .89, 1.03, 1.), -210, 80, '冷灰岩', 'MULTIPLY')
    stone = mix(1., base, (.048, .062, .081, 1.), 20, 80, '暗部反照率下限', 'ADD')
    stone = mix(.39, stone, cavities, 250, 80, '局部岩缝', 'MULTIPLY')
    bedtone = mad(strata, .91, .546, -620, 660, '地层明度')
    stone = mix(1., stone, bedtone, 470, 100, '倾斜岩层', 'MULTIPLY')
    lightness = mad(drift, .67, 0., -440, 1060)
    lightness = mad(folds[0], .61, lightness, -220, 1060)
    ice = mix(mad(lightness, 1., -.14, 0, 1060, clip=True),
              (.46, .556, .667, 1.), (.85, .899, .936, 1.), 250, 1070, '风板雪与新雪')
    albedo = mix(snow, stone, ice, 710, 700, '雪线')
    ao = mad(attr('S02_ao', 470, 410), .44, .56, 710, 360, '地形遮蔽 0.80–1.08')
    albedo = mix(1., albedo, ao, 950, 700, '沟脊层次', 'MULTIPLY')

    # One bounded bump operation. Snow suppresses stone relief, never
    # displaces silhouettes and retains the finer wind-carved surface.
    grain_amount = mad(close, .135, .008, -870, -1320)
    h = mix(grain_amount, high, small, -600, -1060, '大岩阶与细劈理')
    h = mad(strata, .21, h, -350, -1060)
    # Match mean rock height (0.569 + 0.21 * 0.5) across the snow mask.
    # A height jump here would outline the interpolated DEM cells in black.
    wind_h = mad(crust, .043, .4825, -350, -690)
    wind_h = mad(drift, .34, wind_h, -130, -690, '风积雪起伏')
    relief = mix(snow, h, wind_h, 130, -930, '积雪填平岩隙')
    strength = mad(snow, -.25, .455, 150, -510)
    bump = node('Bump', 690, -510, '仅局部法线')
    put(strength, bump.inputs['Strength'])
    put(relief, bump.inputs['Height'])
    bump.inputs['Distance'].default_value = 1.42
    gloss = mix(snow, rough, (.774, .774, .774, 1.), 960, -270, '岩雪粗糙度')
    bsdf = node('BsdfPrincipled', 1230, 700, '岩雪共用表面')
    for k, v in [('Base Color', albedo), ('Roughness', gloss), ('Normal', bump.outputs[0]),
                 ('Specular IOR Level', .231)]:
        put(v, bsdf.inputs[k])

    # Camera-only aerial perspective, based on the existing mountain palette.
    # Use continuous optical depth instead of clipping the distant peaks flat.
    path = node('LightPath', 10, 2340, '仅主视线')
    depth = calc('MAXIMUM', (mad(cam, 1., -340., 245, 2370), 0.), 460, 2370)
    tau = calc('MULTIPLY', (depth, -.000156), 680, 2370)
    transmit = calc('EXPONENT', (tau,), 900, 2370)
    air = mad(transmit, -.945, .945, 1120, 2370)
    amount = calc('MULTIPLY', (air, path.outputs['Is Camera Ray']), 1340, 2370, '空气透视')
    hue = mad(cam, 1/7400., -2300/7400., 730, 1880, clip=True)
    blue = mix(hue, (.132, .205, .31, 1.), (.331, .423, .534, 1.), 960, 1880, '远峰冷灰')
    scatter = node('Emission', 1250, 1840, '仅材质内部散射色')
    put(blue, scatter.inputs['Color'])
    scatter.inputs['Strength'].default_value = .82
    surface = node('MixShader', 1620, 1190, '山体视距衰减')
    for i, v in enumerate((amount, bsdf.outputs[0], scatter.outputs[0])):
        put(v, surface.inputs[i])
    out = node('OutputMaterial', 1860, 1190)
    put(surface.outputs[0], out.inputs['Surface'])
    assert all(link.is_valid for link in tree.links)
    return mat
