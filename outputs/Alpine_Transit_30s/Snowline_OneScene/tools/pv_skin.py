"""S03 F-22 surface pass for Blender 5.2.4. Call on the appended PBR collection.

Keep the asset's local RAM fields, conformal paint UVs, and hot-section masks.
Only local copies of allowlisted surface materials are assigned to object slots.
"""
import re


# sRGB pairs for dorsal and ventral faces, followed by nominal dry roughness.
# The builder allocates 01/02 partly by object suffix, including | L and | R.
# Identical profiles on these two slots avoid a paint split on the centreline.
_HULL = ('58626A', '6B757C', '758087', '899298', .775)
_PAINT = {
    '01': _HULL,
    '02': _HULL,
    '03': ('515B62', '606B72', '657178', '798389', .735),  # controls
    '04': ('636B70', '717A7F', '7E878B', '8F979A', .805),  # service doors
    '05': ('4C575F', '606B73', '68747C', '7B858A', .755),  # fins / stabs
    '06': ('646D72', '6E777B', '737C81', '7C8589', .810),  # radome
    '07': ('5C666C', '687279', '6C767D', '768087', .805),  # leading edge
    '08': ('515B62', '5D686E', '5E696F', '68747B', .790),  # serrated foil
    '09': ('49535A', '545E65', '59646B', '646F75', .795),  # dorsal joints
}
# Six stops match the original oxide ramp. Keep the hot lip and soot dark.
# Metallic, low/high roughness, anisotropy, oxide colours (cold to hot).
_HOT = {
    'F119 | refractory vector leaves': (
        .74, .385, .565, .34, ('686D70', '8C8375', '75665B', '565565', '736C60', '413E3D')),
    'F119 | ceramic thermal barrier': (
        .24, .560, .715, .09, ('838585', '938D81', '80776D', '696870', '817B70', '594F49')),
    'F119 | carburised ribs': (
        .63, .480, .655, .22, ('393D42', '575858', '504B47', '3B3C47', '48464A', '2E3034')),
}
# Trim stays recessed against lighter paint. Never select emissives by object name.
_TRIM = {
    'Fluorosilicone seals': ('30383D', .015, .785),
    'Shadow gasket': ('20262A', .010, .815),
    'Graphite panel breaks': ('354047', .075, .740),
    'Cooled slot walls': ('42494F', .565, .535),
    'Unpainted fittings': ('626B70', .645, .480),
}
_FIELDS = ('Two tone', 'Weather', 'Polish', 'Rime', 'Tape', 'Grain', 'Drift', 'Scour')
_MARK = 'pv_skin_s03_v1'


def _rgba(code):
    def linear(byte):
        v = byte / 255.0
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return (*map(linear, bytes.fromhex(code)), 1.0)


def _base(name):
    return re.sub(r'\.\d{3,}$', '', name)


def _role(name):
    if not name.startswith('MX22 | '):
        return None
    key = _base(name[7:]).removesuffix(' | MX-22')
    if key in _HOT or key in _TRIM:
        return key
    code, sep, _ = key.partition(' | ')
    return code if sep and code in _PAINT else None


def _put(socket, value):
    tree = socket.id_data
    for link in list(socket.links):
        tree.links.remove(link)
    if hasattr(value, 'is_output'):
        tree.links.new(value, socket)
    else:
        socket.default_value = value


def _node(tree, kind, label, pos, inputs, **options):
    n = tree.nodes.new('ShaderNode' + kind)
    n.label = label
    n.location = pos
    for name, value in options.items():
        setattr(n, name, value)
    for key, value in inputs.items():
        _put(n.inputs[key], value)
    return n.outputs[0]


def _paint(tree, bs, code):
    top_a, top_b, low_a, low_b, rough = _PAINT[code]
    tape = code in ('07', '08', '09')
    labels = {n.label: n for n in tree.nodes if n.label}
    fields = next(n.outputs for n in tree.nodes if n.type == 'GROUP'
                  and all(n.outputs.get(k) is not None for k in _FIELDS))
    base = labels['Charcoal / blue slate']
    x, y = base.location

    # Local -Z follows each banked instance. No camera-facing or global-up tint.
    geo = tree.nodes.new('ShaderNodeNewGeometry')
    geo.location = (x - 1330, y + 700)
    local = _node(tree, 'VectorTransform', 'Airframe normal', (x - 1100, y + 700),
                  {0: geo.outputs['Normal']}, vector_type='NORMAL',
                  convert_from='WORLD', convert_to='OBJECT')
    xyz = tree.nodes.new('ShaderNodeSeparateXYZ')
    xyz.location = (x - 880, y + 700)
    _put(xyz.inputs[0], local)
    under = _node(tree, 'MapRange', 'Ventral wrap', (x - 680, y + 700),
                  {0: xyz.outputs['Z'], 1: -.82, 2: .10, 3: 1., 4: 0.},
                  interpolation_type='SMOOTHSTEP', clamp=True)
    for i, (a, b) in enumerate(((top_a, low_a), (top_b, low_b)), 1):
        tone = _node(tree, 'MixRGB', 'Upper / belly %d' % i, (x - 350, y + 980 - i * 320),
                     {0: under, 1: _rgba(a), 2: _rgba(b)})
        _put(base.inputs[i], tone)
    base.label = 'Two-tone matte grey RAM'

    def scale(source, amount, pos, label):
        return _node(tree, 'Math', label, pos, {0: source, 1: amount}, operation='MULTIPLY')

    # The original creates both a shader band and separate conformal foil meshes.
    # Limit both, including the ice and primer catches on their windward edges.
    if 'Cool grey edge tape' in labels:
        edge = labels['Cool grey edge tape']
        _put(edge.inputs[0], scale(fields['Tape'], .12 if tape else .36,
                                   (x, y + 390), 'Subdued leading edge'))
        _put(edge.inputs[2], _rgba('717B81'))
    layers = (
        ('Exposed primer', 'Scour', '98958B', .26 if tape else .57),
        ('Rime dust', 'Rime', 'A8B6BF', .16 if tape else .35),
        ('Wind deposited snow', 'Drift', 'BCC8CF', .27 if tape else .61),
    )
    for label, key, colour, amount in layers:
        layer = labels[label]
        lx, ly = layer.location
        _put(layer.inputs[0], scale(fields[key], amount, (lx - 220, ly + 370), key + ' coverage'))
        _put(layer.inputs[2], _rgba(colour))

    # The jet spans only a few hundred pixels. Broad axial wipe marks survive
    # that footprint, while the original fine grain stays mostly in roughness.
    wash = labels['Wind wash']
    wx, wy = wash.location
    tex = tree.nodes.new('ShaderNodeTexCoord')
    tex.location = (wx - 1320, wy + 1680)
    axis = _node(tree, 'VectorMath', 'Flow along local X', (wx - 1090, wy + 1680),
                 {0: tex.outputs['Object'], 1: (.46, 3.2, 3.8)}, operation='MULTIPLY')
    wipe = _node(tree, 'TexNoise', 'Dried runback', (wx - 860, wy + 1680),
                 {'Vector': axis, 'Scale': 1., 'Detail': 2., 'Roughness': .51}, noise_dimensions='3D')
    film = _node(tree, 'MapRange', 'Scattered residue', (wx - 620, wy + 1680),
                 {0: wipe, 1: .515, 2: .705, 3: 1.02, 4: .86 if not tape else .94},
                 interpolation_type='SMOOTHSTEP', clamp=True)
    mottling = _node(tree, 'Math', 'De-icing variation', (wx - 620, wy + 1290),
                     {0: fields['Weather'], 1: .60, 2: .70}, operation='MULTIPLY_ADD')
    _put(wash.inputs[2], _node(tree, 'Math', 'Patina', (wx - 340, wy + 1550),
                               {0: mottling, 1: film}, operation='MULTIPLY'))

    # Drive sockets directly: assigning defaults alone leaves the old metal and
    # gloss links active. Scour smooths the dry paint locally, frost dulls it.
    bx, by = bs.location
    frost = _node(tree, 'Math', 'Frozen coverage', (bx - 1220, by - 1650),
                  {0: fields['Rime'], 1: fields['Drift']}, operation='MAXIMUM')
    dry = _node(tree, 'Math', 'Atomised finish', (bx - 1220, by - 1320),
                {0: fields['Polish'], 1: .34, 2: rough}, operation='MULTIPLY_ADD')
    burnish = _node(tree, 'Math', 'Polished scuffs', (bx - 965, by - 1320),
                    {0: fields['Scour'], 1: -.068, 2: dry}, operation='MULTIPLY_ADD')
    _put(bs.inputs['Roughness'], _node(tree, 'Math', 'Ice over dry finish', (bx - 720, by - 1320),
                                       {0: frost, 1: .062, 2: burnish}, operation='MULTIPLY_ADD', use_clamp=True))
    metal = .015 if code in ('04', '06', '07', '08', '09') else .045
    _put(bs.inputs['Metallic'], _node(tree, 'Math', 'Ferrite under frost', (bx - 720, by - 1650),
                                     {0: frost, 1: -metal, 2: metal}, operation='MULTIPLY_ADD', use_clamp=True))
    _put(bs.inputs['Coat Weight'], 0.)
    _put(bs.inputs['IOR'], 1.44)
    _put(bs.inputs['Specular IOR Level'], .19 if tape else .24)
    bump = bs.inputs['Normal'].links[0].from_node
    _put(bump.inputs['Strength'], .11)
    _put(bump.inputs['Distance'], .0016)
    # Keep the existing Base Color chain through the MX-22 stencil, if present.


def _hot(tree, bs, key):
    metal, lo, hi, anisotropy, colours = _HOT[key]
    ramp = next(n for n in tree.nodes if n.type == 'VALTORGB' and 'titanium' in n.label)
    scratch = next(n for n in tree.nodes if n.label == 'Drawn metal')
    for stop, colour in zip(ramp.color_ramp.elements, colours, strict=True):
        stop.color = _rgba(colour)
    x, y = bs.location
    _put(bs.inputs['Metallic'], metal)
    _put(bs.inputs['Roughness'], _node(tree, 'Math', 'Brushed heat scale', (x - 350, y - 1250),
                                       {0: scratch.outputs['Fac'], 1: hi - lo, 2: lo}, operation='MULTIPLY_ADD'))
    _put(bs.inputs['Specular IOR Level'], .36)
    for name in ('Anisotropic', 'Anisotropic IOR Level'):
        if bs.inputs.get(name) is not None:
            _put(bs.inputs[name], anisotropy)
            break
    _put(bs.inputs['Tangent'], _node(tree, 'VectorTransform', 'Longitudinal brushing', (x - 600, y - 1250),
                                    {0: (1., 0., 0.)}, vector_type='VECTOR',
                                    convert_from='OBJECT', convert_to='WORLD'))


def _finish(mat, key):
    tree = mat.node_tree
    bs = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    if key in _PAINT:
        _paint(tree, bs, key)
        a, _, b, _, rough = _PAINT[key]
        mat.diffuse_color = _rgba(b if key == '02' else a)
        mat.roughness = rough
        mat.metallic = .015 if key in ('04', '06', '07', '08', '09') else .045
    elif key in _HOT:
        _hot(tree, bs, key)
        metal, lo, hi, _, colours = _HOT[key]
        mat.diffuse_color = _rgba(colours[1])
        mat.metallic, mat.roughness = metal, (lo + hi) / 2
    else:
        colour, metal, rough = _TRIM[key]
        mat.diffuse_color = _rgba(colour)
        mat.metallic, mat.roughness = metal, rough
        _put(bs.inputs['Base Color'], _rgba(colour))
        _put(bs.inputs['Metallic'], metal)
        _put(bs.inputs['Roughness'], rough)
        _put(bs.inputs['Specular IOR Level'], .28)
    mat[_MARK] = key


def apply(group, shot):
    """Return JSON-safe counts. No scene lookup, render, frame change or file I/O."""
    if shot != 'S03':
        return {'shot': str(shot), 'applied': False, 'reason': 'S03 only'}
    if _base(group.name) != 'F22 / Raptor PBR' or group.library is not None:
        raise ValueError('Expected the locally appended F22 / Raptor PBR collection')
    excluded = {'F22_Afterburner_FX', 'F22_Vortex_FX', 'F22_Nav_Emissive'}
    blocked = {obj for child in group.children if _base(child.name) in excluded for obj in child.all_objects}
    counts, pending, copies = {}, [], {}
    for obj in group.all_objects:
        if obj.type != 'MESH' or obj in blocked:
            continue
        for i, slot in enumerate(obj.material_slots):
            mat = slot.material
            if mat is None:
                continue
            done = mat.get(_MARK)
            key = done or _role(mat.name)
            if key is None:
                continue
            counts[key] = counts.get(key, 0) + 1
            if not done:
                pending.append((obj, i, mat, key))
    if '02' not in counts or not any(key in counts for key in _HOT):
        raise ValueError('Ventral RAM or F119 heat surfaces missing from the supplied collection')
    # Prepare every material before rebinding any part. Shared source meshes,
    # source node groups and materials outside this collection stay untouched.
    for _, _, original, key in pending:
        if original not in copies:
            mat = original.copy()
            mat.name = 'PV S03 | ' + original.name
            _finish(mat, key)
            copies[original] = mat
    for obj, index, original, _ in pending:
        slot = obj.material_slots[index]
        slot.link = 'OBJECT'
        slot.material = copies[original]
    return {'shot': shot, 'group': group.name, 'applied': True, 'revision': _MARK,
            'new_materials': len(copies), 'slots_changed': len(pending),
            'slots_by_surface': dict(sorted(counts.items())),
            'ventral_srgb': list(_HULL[2:4]), 'hull_dry_roughness': _HULL[4],
            'hull_dry_metallic': .045, 'edge_mask_gain': .36,
            'method': 'Local -Z matte RAM, axial weathering, original scour/ice, conformal foil and F119 oxide masks'}
