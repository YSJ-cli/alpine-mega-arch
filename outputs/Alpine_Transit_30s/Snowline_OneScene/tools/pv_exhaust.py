"""Short F119 exhaust for the appended Raptor collection, in aircraft metres."""
import math
import re

import bpy


# build_f22_raptor_pbr.effects(): X points forward, +Y is port.
_LIP_X, _OFFSET, _LIP_Z = -9.136, .991, -.119
_START, _END = -.20, 2.65
_CENTER = (_START + _END) / 2
_HALF = ((_END - _START) / 2 + .025, .84, .31)
_STEPS = 8
_TAG = 'pv_f119_short_jet'
_LAYERS = {'shear mixing': 4, 'expansion fan': 3, 'shock cells': 3, 'white hot core': 3}


def _base(name):
    return re.sub(r'\.\d{3,}$', '', name)


def _sources(group):
    if _base(group.name) != 'F22 / Raptor PBR':
        raise ValueError('Expected the appended F22 / Raptor PBR collection')
    fx, = [c for c in group.children if _base(c.name) == 'F22_Afterburner_FX']
    root, = [o for o in group.all_objects if _base(o.name) == 'F22_Raptor_Root']
    expected = {f'{side} | F119 • {layer} {i:02d}' for side in 'LR'
                for layer, count in _LAYERS.items() for i in range(count)}
    old = [o for o in fx.objects if _base(o.name) in expected]
    if len(old) != len(expected) or {_base(o.name) for o in old} != expected:
        raise ValueError('Expected 13 original F119 gas shells per nozzle')
    for ob in old:
        if (ob.type != 'MESH' or ob.parent != root or ob.library or
                not all(k in ob.data.attributes for k in ('Gas column', 'Cell phase', 'Nozzle distance'))):
            raise ValueError('Unexpected gas shell: ' + ob.name)
    return fx, root, old


class _Graph:
    def __init__(self, tree):
        self.tree = tree
        tree.nodes.clear()
        self.rows = {}

    def node(self, kind, inputs=None, **props):
        n = self.tree.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        x = 0
        for key, value in (inputs or {}).items():
            if isinstance(value, bpy.types.NodeSocket):
                self.tree.links.new(value, n.inputs[key])
                x = max(x, int(value.node.location.x) + 235)
            else:
                n.inputs[key].default_value = value
        n.location = (x, self.rows.get(x, 0))
        self.rows[x] = n.location.y - (550 if kind == 'ShaderNodeTexNoise' else 330)
        return n.outputs

    def math(self, op, *values):
        return self.node('ShaderNodeMath', dict(enumerate(values)), operation=op)[0]

    def vec(self, op, a, b):
        return self.node('ShaderNodeVectorMath', {0: a, 'Scale' if op == 'SCALE' else 1: b},
                         operation=op)[0]

    def fade(self, v, low, high, start=1., end=0.):
        return self.node('ShaderNodeMapRange', {0: v, 1: low, 2: high, 3: start, 4: end},
                         interpolation_type='SMOOTHSTEP', clamp=True)[0]


def _field():
    # Radiance per metre. Support vanishes inside all six proxy faces.
    tree = bpy.data.node_groups.new('PV F119 | thermal profile', 'ShaderNodeTree')
    tree.interface.new_socket(name='Metres', in_out='INPUT', socket_type='NodeSocketVector')
    tree.interface.new_socket(name='Radiance', in_out='OUTPUT', socket_type='NodeSocketVector')
    g = _Graph(tree)
    f, vec = g.math, g.vec
    p = g.node('NodeGroupInput')['Metres']
    d, y, z = g.node('ShaderNodeSeparateXYZ', {0: p})
    aft = f('MAXIMUM', d, 0.)
    y = f('MULTIPLY_ADD', aft, -.034, y)
    gate = g.fade(d, _START, -.025, 0., 1.)
    cool = g.fade(d, -.10, _END)
    # Slight axial striation, different for each side, fixed to the engine.
    seed = g.node('ShaderNodeObjectInfo')['Random']
    pos = vec('ADD', vec('MULTIPLY', p, (1.4, 6., 15.)), vec('SCALE', (0., 29., 0.), seed))
    n = g.node('ShaderNodeTexNoise', {'Vector': pos, 'Scale': 1., 'Detail': 2.,
                                     'Roughness': .53, 'Distortion': .12})['Fac']
    z = f('MULTIPLY_ADD', f('SUBTRACT', n, .5), f('MULTIPLY_ADD', aft, .013, .012), z)
    # Flat rectangular fan at the lip, opening vertically as the gas mixes.
    w = f('MULTIPLY_ADD', aft, -.042, .704)
    h = f('MULTIPLY_ADD', aft, .027, .201)
    def sq(a):
        return f('MULTIPLY', a, a)
    u2, v2 = sq(f('DIVIDE', y, w)), sq(f('DIVIDE', z, h))
    fan = g.fade(f('ADD', sq(u2), sq(v2)), 0., 1.)
    core = f('EXPONENT', f('ADD', f('MULTIPLY', u2, -3.4), f('MULTIPLY', v2, -6.8)))
    phase = f('MULTIPLY_ADD', aft, f('MULTIPLY_ADD', aft, .76, 6.1), f('MULTIPLY', n, 1.5))
    ripple = f('MULTIPLY_ADD', f('COSINE', phase), .085, 1.)
    hot = f('MULTIPLY', f('MULTIPLY', core, ripple), cool)
    rgb = vec('ADD', (.215, .281, .365), vec('SCALE', (2.32, 2.27, 2.18), hot))
    gain = f('MULTIPLY', f('MULTIPLY', gate, cool), f('MULTIPLY', fan, f('MULTIPLY_ADD', n, .74, .63)))
    g.node('NodeGroupOutput', {'Radiance': vec('SCALE', rgb, gain)})
    return tree


def _material():
    mat = bpy.data.materials.new('PV F119 | short thermal wake')
    mat.use_nodes = True
    mat.cycles.emission_sampling = 'NONE'
    g = _Graph(mat.node_tree)
    f, vec = g.math, g.vec
    geo = g.node('ShaderNodeNewGeometry')
    p = g.node('ShaderNodeTexCoord')['Object']
    eye = g.node('ShaderNodeVectorTransform', {0: geo['Incoming']}, vector_type='VECTOR',
                 convert_from='WORLD', convert_to='OBJECT')[0]
    # Incoming points to the eye. Intersect the reverse direction with the
    # opposite slab on each axis. Safe division gives 0 for a parallel axis.
    absolute = g.node('ShaderNodeVectorMath', {0: eye}, operation='ABSOLUTE')[0]
    sign = vec('DIVIDE', eye, absolute)
    gap = vec('ADD', _HALF, vec('MULTIPLY', sign, p))
    travel = vec('DIVIDE', gap, vec('MAXIMUM', absolute, (1e-6,) * 3))
    x, y, z = g.node('ShaderNodeSeparateXYZ', {0: travel})
    chord = f('MAXIMUM', 0., f('MINIMUM', x, f('MINIMUM', y, z)))
    origin = vec('ADD', p, (_CENTER, 0., 0.))
    step = f('MULTIPLY', chord, 1. / _STEPS)
    delta = vec('SCALE', eye, f('MULTIPLY', step, -1.))
    field = _field()
    total = None
    for i in range(_STEPS):
        sample = vec('ADD', origin, vec('SCALE', delta, i + .5))
        value = g.node('ShaderNodeGroup', {'Metres': sample}, node_tree=field)['Radiance']
        total = value if total is None else vec('ADD', total, value)
    # Integrate only on entry. Unit transmission on BOTH faces, no tinted
    # absorption or opacity lottery. Two transparent hits per nozzle at most.
    weight = f('MULTIPLY', step, f('SUBTRACT', 1., geo['Backfacing']))
    emit = g.node('ShaderNodeEmission', {'Color': total, 'Strength': weight})[0]
    clear = g.node('ShaderNodeBsdfTransparent', {'Color': (1., 1., 1., 1.)})[0]
    surface = g.node('ShaderNodeAddShader', {0: clear, 1: emit})[0]
    g.node('ShaderNodeOutputMaterial', {'Surface': surface})
    return mat


def _mesh():
    a, b, c = _HALF
    verts = [(x, y, z) for z in (-c, c) for x, y in ((-a, -b), (a, -b), (a, b), (-a, b))]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)]
    for i in range(4):
        j = (i + 1) % 4
        faces.append((i, j, j + 4, i + 4))
    mesh = bpy.data.meshes.new('PV F119 | integration bounds')
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(_material())
    return mesh


def apply(group, shot):
    """Call once per appended collection. All its aircraft instances share the change."""
    if shot not in ('S03', 'S04', 'S06'):
        raise ValueError('Unsupported exterior shot: ' + str(shot))
    fx, root, old = _sources(group)
    jets = [ob for ob in fx.objects if ob.get(_TAG)]
    if jets and (len(jets) != 2 or {ob[_TAG] for ob in jets} != {'L', 'R'}):
        raise RuntimeError('Incomplete F119 replacement in ' + fx.name)
    if not jets:
        mesh = _mesh()
        for side, sign in (('L', 1), ('R', -1)):
            ob = bpy.data.objects.new(side + ' | PV F119 thermal wake', mesh)
            ob.parent = root
            # Local +X aft, +Y outboard. Proper rotations keep normals outward.
            ob.rotation_euler = (math.pi if sign > 0 else 0., 0., math.pi)
            ob.location = (_LIP_X - _CENTER, sign * _OFFSET, _LIP_Z)
            ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
            ob.visible_transmission = ob.visible_volume_scatter = False
            ob[_TAG] = side
            fx.objects.link(ob)
            jets.append(ob)
    for ob in old:
        ob.hide_render = True
        ob.hide_viewport = True
    return dict(shot=shot, collection=fx.name, disabled_shells=len(old),
                nozzles={ob[_TAG]: ob.name for ob in jets}, material=jets[0].data.materials[0].name,
                lip_xyz_m={s: [_LIP_X, sign * _OFFSET, _LIP_Z] for s, sign in [('L', 1), ('R', -1)]},
                fade_end_m=_END, integration_steps=_STEPS, transparent_faces_per_jet=2,
                method='camera-only additive chord integration, neutral transmission')
