"""R18.3. Always open the unmodified R18.1 blend in Blender 5.3.1.
Run from D:/alpine-mega-arch with TEMP, TMP and Blender/CUDA user paths on D:.
blender -b --factory-startup --python-exit-code 9 outputs/Alpine_Transit_30s/MX_assets_r18_atmo_turb.blend -P work/build_r18_3_clouds_scale.py
"""
from collections import defaultdict
import time
import numpy as np
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

D = bpy.data
S = bpy.context.scene
RAYS = ('camera', 'diffuse', 'glossy', 'transmission', 'volume_scatter', 'shadow')
SAFE = (True, True, True, True, True, False)
LEFT = {  # original, R18.2, world frequency, minimum remapped value
    'Droplets · Updraft': (0.036, 0.028, 0.0032, 0.055),
    'Droplets · Inversion': (0.020, 0.016, 0.0034, 0.070),
    'Droplets · Spindles': (0.0075, 0.0060, 0.0051, 0.050),
    'R8 / Stormlight / Foehn': (0.0055, 0.0044, 0.0031, 0.065),
}
ROOT = Path('D:/alpine-mega-arch')
FOLDER = ROOT / 'outputs/Alpine_Transit_30s'
OUT = FOLDER / 'angles_r18_3'
INPUT = FOLDER / 'MX_assets_r18_atmo_turb.blend'
DEST = FOLDER / 'MX_assets_r18_3_clouds_scale.blend'
BASES = [FOLDER / ('MX_assets_' + tag + '.blend') for tag in
         ('r16', 'r17_p0fix', 'r18_atmo_turb', 'r18_2_clouds')]
AIRCRAFT = ('Atlas', 'Atlas_Freight', 'Kestrel.0', 'Kestrel.1', 'Kestrel.2', 'Pika', 'Pika_Service', 'Tern')
DECK = "Profile / ('box', 'steel', (64, 64, 2), 0.115)"
FRAMES = (286, 422, 548, 666)
FACTOR = 0.70
# The artificial sky return belongs to distant cloud banks. Reduce it smoothly
# at short viewing distances where the hangar can see through the gorge.
FILL_FALLOFF = (800.0, 1070.0, 0.025, 1.0)


def preflight():
    assert bpy.app.version == (5, 3, 1), bpy.app.version_string
    assert Path(D.filepath).resolve() == INPUT and S.frame_current == 666
    assert Path(bpy.app.tempdir).resolve().is_relative_to(ROOT), bpy.app.tempdir
    assert all(p.resolve() == p and p.is_file() for p in BASES)
    assert OUT.resolve() == OUT and DEST.resolve() == DEST
    assert not DEST.exists() or not any(DEST.samefile(p) for p in BASES)
    print('R18.3', bpy.app.version_string, D.filepath, S.frame_current, bpy.app.tempdir, flush=True)


CLOUDS = [
    dict(name='R18.2 / Valley bank', source='Cloud field / Updraft', grid='Rift · Updraft',
         low=(60, -460, -190), high=(560, -40, 44.6), angle=115.5, fill_peak=0.39,
         density=0.0275, anisotropy=0.52, scale=0.0029, limits=(0.25, 0.73, 0.26, 1.36),
         from_min=-184, from_max=5, tint=(1.18, 0.707, 0.414, 1)),
    dict(name='R18.2 / Valley filaments', source='Cloud field / Spindles', grid='Rift · Spindles',
         low=(60, -520, -130), high=(420, -140, 34.8), angle=70.0, fill_peak=0.34,
         density=0.0105, anisotropy=0.50, scale=0.0032, limits=(0.28, 0.76, 0.10, 1.35),
         from_min=-184, from_max=5, tint=(1.18, 0.707, 0.414, 1)),
    dict(name='R18.3 / Pillar wrap', source='Cloud field / Updraft', grid='Rift · Updraft',
         low=(-315, -430, -324), high=(220, 241, -85.01), angle=118.0, fill_peak=0.22,
         density=0.021, anisotropy=0.51, scale=0.0037, limits=(0.25, 0.73, 0.22, 1.18),
         from_min=-280, from_max=-70, tint=(1.05, 0.757, 0.532, 1)),
    dict(name='R18.3 / East gorge pocket', source='Cloud field / Updraft', grid='Rift · Updraft',
         low=(65, -505, -334), high=(459, 68, -30), angle=112.0, fill_peak=0.365,
         density=0.049, anisotropy=0.52, scale=0.0033, limits=(0.25, 0.73, 0.42, 1.42),
         light_shear=(0.95, 0.88, 1.55), light_range=(0.395, 0.623, 0.24, 1.22),
         from_min=-323, from_max=-82, tint=(1.183, 0.738, 0.468, 1)),
    dict(name='R18.3 / East arch ribbon', source='Cloud field / Updraft', grid='Rift · Updraft',
         low=(638, -309, 7), high=(884, 30, 86), angle=111.0, fill_peak=0.36,
         density=0.017, anisotropy=0.50, scale=0.0042, limits=(0.28, 0.74, 0.16, 1.35),
         from_min=-30, from_max=90, tint=(1.295, 0.728, 0.353, 1)),
]

def pv(mat):
    node, = [n for n in mat.node_tree.nodes if n.type == 'PRINCIPLED_VOLUME']
    assert node.inputs['Density Attribute'].default_value == 'density', mat.name
    return node


def tune(mat, density, scale, limits):
    nodes = mat.node_tree.nodes
    noise, remap, mul = (nodes['R18_' + x] for x in ('BreakupNoise', 'NoiseRange', 'MulBase'))
    assert noise.inputs['Vector'].links[0].from_socket == nodes['R18_Geo'].outputs['Position']
    assert remap.inputs['Value'].links[0].from_node == noise and remap.clamp
    assert mul.operation == 'MULTIPLY' and mul.inputs[0].links[0].from_node == remap
    assert pv(mat).inputs['Density'].links[0].from_node == mul and not mul.inputs[1].is_linked
    mul.inputs[1].default_value = density
    noise.inputs['Scale'].default_value = scale
    for key, val in zip(('From Min', 'From Max', 'To Min', 'To Max'), limits):
        remap.inputs[key].default_value = val


def thin_existing():
    report = {}
    for name, (before, after, scale, floor) in LEFT.items():
        mat = D.materials[name]
        nodes = mat.node_tree.nodes
        assert math.isclose(nodes['R18_MulBase'].inputs[1].default_value, before, abs_tol=1e-7)
        ceiling = nodes['R18_NoiseRange'].inputs['To Max'].default_value
        # Let the cores hold their light as the lower tail opens up.
        limits = (0.36, 0.755, floor, round(ceiling, 3))
        tune(mat, after, scale, limits)
        nodes['R18_NoiseRange'].interpolation_type = 'SMOOTHERSTEP'
        report[name] = dict(interpolation='SMOOTHERSTEP', old=before, new=after, scale=scale, limits=limits)
    mat = D.materials['Blowing snow / clearjet']
    mul = mat.node_tree.nodes['Math.014']
    assert mul.operation == 'MULTIPLY' and pv(mat).inputs['Density'].links[0].from_node == mul
    assert not mul.inputs[0].is_linked and mul.inputs[1].is_linked
    old = mul.inputs[0].default_value
    assert math.isclose(old, 0.013, abs_tol=1e-7)
    mul.inputs[0].default_value = old * 0.78
    report[mat.name] = dict(node=mul.name, old=round(old, 7), new=round(old * 0.78, 7))
    return report


def bounds(corners):
    axes = list(zip(*corners))
    return Vector(tuple(map(min, axes))), Vector(tuple(map(max, axes)))


def fit(obj, source, spec):
    # The VDB grid origin is offset. Invert the 2D absolute rotation matrix to
    # fit the rotated WORLD bounds, then transform the actual local box center.
    graph = bpy.context.evaluated_depsgraph_get()
    a, b = bounds(source.evaluated_get(graph).bound_box)
    lo, hi = Vector(spec['low']), Vector(spec['high'])
    w, h, d = hi - lo
    theta = math.radians(spec['angle'])
    c, s = abs(math.cos(theta)), abs(math.sin(theta))
    det = c*c - s*s
    assert abs(det) > 0.01, spec
    extent = ((c*w - s*h)/det, (c*h - s*w)/det, d)
    assert min(extent) > 0 and min(b-a) > 0
    obj.scale = tuple(x/y for x, y in zip(extent, b-a))
    obj.rotation_euler = (0, 0, theta)
    rot_scale = Matrix.Rotation(theta, 3, 'Z') @ Matrix.Diagonal(obj.scale)
    obj.location = (lo + hi) * 0.5 - rot_scale @ ((a+b) * 0.5)


def sky_scatter(mat, strength, from_min, from_max, tint,
                light_shear=(0.95, 0.88, 2.85), light_range=(0.403, 0.623, 0.028, 1.22)):
    assert from_max > from_min
    # The gorge wall occludes the 10 degree sun. Approximate soft skylight
    # scattered back by the real droplets, attenuated with depth in the gorge.
    tree = mat.node_tree
    nodes, links = tree.nodes, tree.links
    shader = pv(mat)
    def new(kind, key, x, y):
        n = nodes.new('ShaderNode' + kind)
        n.name = 'R18_2_' + key
        n.location = (x,y)
        return n
    split = new('SeparateXYZ', 'Elevation', -920, -540)
    links.new(nodes['R18_Geo'].outputs['Position'], split.inputs[0])
    weight = new('MapRange', 'SoftSky', -710, -540)
    weight.clamp = True
    weight.interpolation_type = 'SMOOTHERSTEP'
    for key, v in zip(('From Min','From Max','To Min','To Max'), (from_min, from_max, 0.012, strength)):
        weight.inputs[key].default_value = v
    links.new(split.outputs['Z'], weight.inputs['Value'])
    info = new('VolumeInfo', 'Voxels', -720, -900)
    atten = new('Math', 'LocalOpticalDensity', -460, -550)
    atten.operation = 'MULTIPLY'
    links.new(info.outputs['Density'], atten.inputs[0])
    links.new(nodes['R18_MulBase'].outputs[0], atten.inputs[1])
    glow = new('Math', 'ScatteredSky', -225, -530)
    glow.operation = 'MULTIPLY'
    links.new(atten.outputs[0], glow.inputs[0])
    pockets = new('TexNoise', 'BrokenLight', -950, -1100)
    stretch = new('VectorMath', 'WindShear', -1160, -1120)
    stretch.operation = 'MULTIPLY'
    stretch.inputs[1].default_value = light_shear
    links.new(nodes['R18_Geo'].outputs['Position'], stretch.inputs[0])
    links.new(stretch.outputs[0], pockets.inputs['Vector'])
    pockets.inputs['Scale'].default_value = 0.011
    pockets.inputs['Detail'].default_value = 3.8
    pockets.inputs['Roughness'].default_value = 0.59
    plane = new('MapRange', 'LightVariation', -720, -1150)
    plane.clamp = True
    plane.interpolation_type = 'SMOOTHSTEP'
    for key, v in zip(('From Min', 'From Max', 'To Min', 'To Max'), light_range):
        plane.inputs[key].default_value = v
    links.new(pockets.outputs[0], plane.inputs['Value'])
    factor = new('Math', 'SkyFactor', -460, -940)
    factor.operation = 'MULTIPLY'
    links.new(weight.outputs[0], factor.inputs[0])
    links.new(plane.outputs[0], factor.inputs[1])
    links.new(factor.outputs[0], glow.inputs[1])
    # Set the final multiplier to zero to view unassisted scattering.
    gain = new('Math', 'FillGain', 0, -530)
    gain.operation = 'MULTIPLY'
    gain.label = 'Gorge fill  |  0 = off'
    view = new('CameraData', 'ViewingDistance', -480, -1410)
    fade = new('MapRange', 'DistantSkyReturn', -210, -1360)
    fade.label = 'B07 / sky return vs. distance (m)'
    fade.clamp = True
    fade.interpolation_type = 'SMOOTHERSTEP'
    for key, v in zip(('From Min', 'From Max', 'To Min', 'To Max'), FILL_FALLOFF):
        fade.inputs[key].default_value = v
    links.new(view.outputs['View Distance'], fade.inputs['Value'])
    links.new(fade.outputs['Result'], gain.inputs[1])
    links.new(glow.outputs[0], gain.inputs[0])
    links.new(gain.outputs[0], shader.inputs['Emission Strength'])
    shader.location = (260, 40)
    for n in nodes:
        if n.type == 'OUTPUT_MATERIAL':
            n.location = (610, 40)
    shader.inputs['Emission Color'].default_value = tint


def make_cloud(spec):
    src = D.objects[spec['source']]
    assert src.type == 'VOLUME' and src.data.name == spec['grid'] and not src.data.is_sequence
    assert spec['name'] not in D.objects and len(src.material_slots) == 1
    mat = src.active_material.copy()
    mat.name = spec['name'] + ' / Droplets'
    tune(mat, spec['density'], spec['scale'], spec['limits'])
    pv(mat).inputs['Anisotropy'].default_value = spec['anisotropy']
    # Reduce excess blue skylight on the new droplets without changing the
    # existing field, cameras, exposure or the optical density envelopes.
    albedo = pv(mat).inputs['Color']
    assert not albedo.is_linked, mat.name
    albedo.default_value = (0.904, 0.906, 0.901, 1.0)
    mat.node_tree.nodes['R18_NoiseRange'].interpolation_type = 'LINEAR'
    sky_scatter(mat, spec['fill_peak'], spec['from_min'], spec['from_max'], spec['tint'],
                **{k: spec[k] for k in ('light_shear', 'light_range') if k in spec})
    obj = D.objects.new(spec['name'], src.data)
    D.collections['R18 / Atmosphere'].objects.link(obj)
    obj.material_slots[0].link = 'OBJECT'
    obj.material_slots[0].material = mat
    assert src.active_material != mat and obj.active_material == mat
    for key, flag in zip(RAYS, SAFE):
        setattr(obj, 'visible_' + key, flag)
    fit(obj, src, spec)
    return obj


def check_cloud(spec, obj):
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    pts = [ev.matrix_world @ Vector(p) for p in ev.bound_box]
    lo, hi = bounds(pts)
    assert (lo - Vector(spec['low'])).length < 0.002, (obj.name, lo)
    assert (hi - Vector(spec['high'])).length < 0.002, (obj.name, hi)
    assert obj.data == D.objects[spec['source']].data and obj.material_slots[0].link == 'OBJECT'
    assert tuple(getattr(obj, 'visible_' + k) for k in RAYS) == SAFE
    assert pv(obj.active_material).inputs['Emission Strength'].links[0].from_node.name == 'R18_2_FillGain'
    assert obj.active_material.node_tree.nodes['R18_2_FillGain'].inputs[1].links[0].from_node.name == 'R18_2_DistantSkyReturn'
    assert list(obj.users_collection) == [D.collections['R18 / Atmosphere']]
    assert obj.active_material != D.objects[spec['source']].active_material
    if spec['name'].endswith('Pillar wrap'):
        assert hi.z <= -85 and spec['fill_peak'] <= 0.28, hi.z
    else:
        assert lo.x >= 59.999
    weight = obj.active_material.node_tree.nodes['R18_2_SoftSky']
    for key, field in [('From Min', 'from_min'), ('From Max', 'from_max'), ('To Max', 'fill_peak')]:
        assert math.isclose(weight.inputs[key].default_value, spec[field], abs_tol=1e-6)
    cam = D.objects['M06  /  The crossing']
    x, y, depth = world_to_camera_view(S, cam, (lo+hi)*0.5)
    a, b = bounds(ev.bound_box)
    info = dict(spec, extent=vec((b-a)*obj.scale), visible_shadow=obj.visible_shadow,
                ray_mask=[getattr(obj, 'visible_' + k) for k in RAYS], link=obj.material_slots[0].link,
                tint_rgba=vec(pv(obj.active_material).inputs['Emission Color'].default_value),
                albedo_rgba=vec(pv(obj.active_material).inputs['Color'].default_value),
                camera_z_m=round(depth, 3), material=obj.active_material.name,
                world_bounds=[[round(t, 4) for t in pt] for pt in (lo, hi)],
                center_pixel_M06_960=[round(x*960), round((1-y)*540)])
    print('[R18.3]', obj.name, info['center_pixel_M06_960'], info['camera_z_m'], flush=True)
    return info


def check_volumes():
    mats = {m for m in D.materials if m.node_tree and any(
        n.type == 'OUTPUT_MATERIAL' and n.inputs['Volume'].is_linked for n in m.node_tree.nodes)}
    meshes, volumes = 0, 0
    for obj in D.objects:
        if obj.type == 'VOLUME':
            for slot in obj.material_slots:
                pv(slot.material)
            volumes += 1
        elif obj.type == 'MESH' and any(s.material in mats for s in obj.material_slots):
            assert tuple(getattr(obj, 'visible_' + k) for k in RAYS) == SAFE, obj.name
            meshes += 1
    return dict(vdb_objects=volumes, volume_meshes_checked=meshes, grids=len(D.volumes))


def vec(values):
    return [round(float(v), 6) for v in values]


def root_inventory():
    # Check the whole scene, including duplicated root names and instancers.
    cols = ('11   /   Courier flight', '14   /   Atlas', '14   /   Pika', '14   /   Tern',
            '54 / Aircraft · departures and arrivals')
    top = [o for o in D.objects if not o.parent]
    candidates = {o.name for o in top if o.name.lower().startswith(('atlas', 'pika', 'tern', 'kestrel'))}
    candidates.update(o.name for c in cols for o in D.collections[c].all_objects
                      if not o.parent and o.type == 'EMPTY')
    animated = [o for o in top if o.type == 'EMPTY' and o.animation_data]
    winds = [o.name for o in animated if o.name.startswith('Crosswind ')]
    candidates.update(o.name for o in animated if o.name not in winds)
    candidates.update(o.name for o in top if o.instance_collection and o.instance_collection.name in cols)
    assert candidates == set(AIRCRAFT), candidates.symmetric_difference(AIRCRAFT)
    roots = {}
    for name in AIRCRAFT:
        ob = D.objects[name]
        assert ob.type == 'EMPTY' and ob.parent is None and ob.name in S.objects
        assert all(abs(v-1.0) < 1e-5 for v in ob.scale), (name, ob.scale)
        ad = ob.animation_data
        assert ad and ad.action and ad.action_slot and not ad.nla_tracks and not ob.constraints
        # Blender 5.3 uses layered actions. Only the channel bags bound to this ID apply.
        curves = [fc for layer in ad.action.layers for strip in layer.strips
                  for bag in strip.channelbags if bag.slot_handle == ad.action_slot.handle
                  for fc in bag.fcurves] + list(ad.drivers)
        paths = sorted(set(fc.data_path for fc in curves))
        assert curves and not {'scale', 'delta_scale'}.intersection(paths), (name, paths)
        roots[name] = dict(collections=[c.name for c in ob.users_collection],
                           descendants=len(ob.children_recursive), initial_scale=vec(ob.scale),
                           action=ad.action.name, paths=paths, fcurves_including_drivers=len(curves),
                           keyframes=sum(len(fc.keyframe_points) for fc in curves),
                           scale_fcurves=0, nla_tracks=len(ad.nla_tracks), drivers=len(ad.drivers))
    assert roots['Atlas']['descendants'] == 612
    return dict(roots=roots, root_count=len(candidates), unexpected_roots=[],
                animated_root_empties=len(animated), other_animated_wind_empties=len(winds),
                collection_scan=cols)


def aircraft_groups():
    groups = {}
    for name in AIRCRAFT:
        buckets = defaultdict(list)
        for ob in D.objects[name].children_recursive:
            if ob.type not in {'MESH', 'CURVE', 'VOLUME', 'FONT', 'SURFACE'}:
                continue
            n = ob.name
            if ob.hide_render or n.startswith(('LOD1 /', 'BAKE_')):
                continue
            buckets['all_geometry'].append(ob)
            if ob.type == 'VOLUME':
                buckets['vdb'].append(ob)
            elif n.startswith('Vapour trail'):
                buckets['trails'].append(ob)
                buckets[n].append(ob)
            elif '_R18_' in n:
                buckets['r18_fx'].append(ob)
                buckets[n].append(ob)
                if 'JetPlume' in n:
                    buckets['plumes'].append(ob)
                if 'ShearEddy' in n:
                    buckets['shear'].append(ob)
            else:
                buckets['solid'].append(ob)
                if name == 'Atlas' and n.startswith('Conduit / tread'):
                    buckets['tread'].append(ob)
                if n.startswith('Atlas_Gear_R17_'):
                    buckets['gear_R17'].append(ob)
                if n == 'Atlas / main pressure shell':
                    buckets['pressure_shell'].append(ob)
                if name == 'Atlas' and n.startswith('Duct / bellmouth'):
                    buckets['ducts'].append(ob)
        assert buckets['solid']
        if name.startswith('Kestrel.'):
            i = 2 * int(name[-1])
            expected = {'Vapour trail' + (f'.{j:03}' if j else '') for j in (i, i+1)}
            assert {o.name for o in buckets['trails']} == expected
            assert len(buckets['plumes']) == len(buckets['shear']) == 2
        if name == 'Atlas':
            assert len(buckets['pressure_shell']) == 1 and len(buckets['r18_fx']) == 3
            assert len(buckets['gear_R17']) == sum(o.name.startswith('Atlas_Gear_R17_') for o in D.objects) > 0
        if name == 'Tern':
            assert len(buckets['plumes']) == len(buckets['shear']) == 1
        groups[name] = dict(buckets)
    return groups


def world_box(ev):
    # Use evaluated local bounds (including GN instances and VDB) in world space.
    corners = np.array(ev.bound_box, dtype=np.float64)
    assert corners.shape == (8, 3) and not np.all(corners == -1), ev.name
    m = np.array(ev.matrix_world, dtype=np.float64)
    p = corners @ m[:3,:3].T + m[:3,3]
    return np.array([p.min(axis=0), p.max(axis=0)])


def union_box(objects, boxes):
    a = np.array([boxes[o.name] for o in objects])
    lo, hi = a[:,0].min(axis=0), a[:,1].max(axis=0)
    return dict(count=len(objects), low=vec(lo), high=vec(hi), size=vec(hi-lo),
                lowest=objects[a[:,0,2].argmin()].name)


def b07(graph):
    # In R18.1 the mesh is a prototype at the origin, instanced by this GN holder.
    holder = D.objects['steel · box × 1.019'].evaluated_get(graph)
    if not hasattr(b07, 'corners'):
        for inst in graph.object_instances:
            if inst.object.original == D.objects[DECK] and inst.parent and inst.parent.original == holder.original:
                inv = holder.matrix_world.inverted() @ inst.matrix_world
                b07.corners = [inv @ Vector(pt) for pt in inst.object.bound_box]
                break
        assert hasattr(b07, 'corners') and not holder.original.animation_data
    lo, hi = bounds([holder.matrix_world @ p for p in b07.corners])
    assert abs(hi[2] - 72.5) < 0.01, (holder.name, lo, hi)
    assert D.objects[DECK].active_material.name == 'MX / B07 hangar deck'
    return dict(holder=holder.name, prototype=DECK, low=vec(lo), high=vec(hi), top_z=round(float(hi[2]), 5))


def measure(groups, factor):
    result = {}
    for frame in FRAMES:
        S.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        deck = b07(graph)
        out = result[frame] = dict(deck=deck, aircraft={})
        for name, buckets in groups.items():
            root = D.objects[name].evaluated_get(graph)
            assert all(abs(v-factor) < 0.00001 for v in root.scale), (frame, name, list(root.scale))
            boxes = {o.name: world_box(o.evaluated_get(graph)) for o in buckets['all_geometry']}
            measurements = {k: union_box(members, boxes) for k, members in buckets.items()}
            out['aircraft'][name] = dict(origin=vec(root.matrix_world.translation), scale=vec(root.scale),
                                          groups=measurements)
            if name == 'Atlas':
                out['Atlas_Z'] = {k: dict(z=b['low'][2], clearance=round(b['low'][2]-deck['top_z'], 6),
                                         lowest_object=b['lowest']) for k,b in measurements.items()}
                solid = measurements['solid']
                out['Atlas_inside_deck_xy'] = all(deck['low'][i] <= solid['low'][i] and
                                                  deck['high'][i] >= solid['high'][i] for i in (0,1))
                if frame == 548:
                    print('Atlas f548:', vec(root.matrix_world.translation), solid, deck, flush=True)
                    assert solid['low'][2] >= deck['top_z'], out['Atlas_Z']
                    gear = measurements['gear_R17']
                    out['gear_overlaps_deck_xy'] = all(gear['low'][i] <= deck['high'][i] and
                        gear['high'][i] >= deck['low'][i] for i in (0, 1))
                    assert out['gear_overlaps_deck_xy'] and gear['low'][2] >= deck['top_z']
                    out['gear_aft_overhang_m'] = round(max(0, deck['low'][0]-gear['low'][0]), 6)
            if frame == 666:
                x, y, z = world_to_camera_view(S, D.objects['M06  /  The crossing'], root.matrix_world.translation)
                out['aircraft'][name]['M06_x_y_depth'] = vec((x*960, (1-y)*540, z))
        print('Measured', factor, frame, out['Atlas_Z']['solid'], out['Atlas_Z']['gear_R17'], flush=True)
    return result


def scale_aircraft():
    audit = root_inventory()
    groups = aircraft_groups()
    before = measure(groups, 1.0)
    for name in AIRCRAFT:
        D.objects[name].scale = (FACTOR,) * 3
    bpy.context.view_layer.update()
    after = measure(groups, FACTOR)
    ratios, errors = {}, []
    for frame in FRAMES:
        ratios[frame] = {}
        for name in AIRCRAFT:
            a, b = (sample[frame]['aircraft'][name] for sample in (before, after))
            assert a['origin'] == b['origin']
            ratios[frame][name] = {}
            for key, g in a['groups'].items():
                x, y = np.array(g['size']), np.array(b['groups'][key]['size'])
                assert np.all(x > 0.0), (name, key, x)
                ratio = y/x
                assert np.allclose(ratio, FACTOR, rtol=0, atol=0.001), (frame, name, key, x, y, ratio)
                ratios[frame][name][key] = vec(ratio)
                errors.append(float(np.max(np.abs(ratio-FACTOR))))
    audit.update(factor=FACTOR, before=before, after=after, ratios=ratios, max_abs_ratio_error=max(errors),
                 measurements=len(errors), frames=FRAMES,
                 method='Evaluated child local bounding-box corners transformed to world XYZ (m). '
                        'Solid excludes VDB, trails, R18 FX, hidden render and LOD/bake proxies. '
                        'All geometry includes effects, omits proxies. Clearances use B07 top as datum.')
    return audit


def baseline_stats():
    return {p.name: dict(size=p.stat().st_size, mtime_ns=p.stat().st_mtime_ns) for p in BASES}


def main():
    t0 = time.perf_counter()
    preflight()
    stats = baseline_stats()
    OUT.mkdir(exist_ok=True)
    before_obj, before_mat = set(D.objects.keys()), set(D.materials.keys())
    assert not any(n.startswith(('R18.3 /', 'R18.2 /')) for n in before_obj | before_mat)
    assert len(D.volumes) == 17
    grids = {}
    for volume in D.volumes:
        path = Path(bpy.path.abspath(volume.filepath)).resolve()
        assert path.parent == FOLDER / 'volumes' and path.is_file(), path
        assert volume.grids.load(), volume.name
        names = [g.name for g in volume.grids]
        assert 'density' in names
        grids[volume.name] = dict(path=volume.filepath, grids=names)
    cyc = S.cycles
    assert (cyc.volume_bounces, cyc.volume_step_rate, cyc.volume_max_steps) == (4, 1.25, 1536)
    freight = D.objects['Atlas_Freight']
    targets = set(LEFT) | {'Blowing snow / clearjet'}
    assert not any(s.name in targets for o in [freight,*freight.children_recursive] for s in o.material_slots)
    aircraft = scale_aircraft()
    S.frame_set(666)
    left = thin_existing()
    objs = [make_cloud(spec) for spec in CLOUDS]
    bpy.context.view_layer.update()
    clouds = [check_cloud(s, o) for s, o in zip(CLOUDS, objs)]
    expected = {s['name'] for s in CLOUDS}
    assert len(expected) == 5 and set(D.objects.keys()) == before_obj | expected
    assert set(D.materials.keys()) == before_mat | {n+' / Droplets' for n in expected}
    assert len(D.volumes) == 17 and S.frame_current == 666
    validation = check_volumes()
    validation.update(vdb_loaded=len(grids), density_grids=grids, objects_before=len(before_obj),
                      objects_after=len(D.objects), duplicate_or_residual_objects=[],
                      new_clouds=len(objs), shadow_disabled=sum(not o.visible_shadow for o in objs))
    distances = {}
    for frame, cam in zip(FRAMES, ['M03  /  Overtake', 'M04  /  AX 218', 'M05  /  Apron 07', 'M06  /  The crossing']):
        S.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        eye = D.objects[cam].evaluated_get(graph).matrix_world.translation.copy()
        distances[cam] = dict(frame=frame, camera_world=vec(eye), cloud_distance_m={})
        for ob in objs:
            ev = ob.evaluated_get(graph)
            mat = ev.matrix_world.copy()
            origin = mat.inverted() @ eye
            a,b = bounds(ev.bound_box)
            nearest = Vector(tuple(min(max(c,lo),hi) for c,lo,hi in zip(origin,a,b)))
            farthest = max((mat @ Vector(p)-eye).length for p in ev.bound_box)
            distances[cam]['cloud_distance_m'][ob.name] = vec(((mat @ nearest-eye).length, farthest))
        print('Camera distances', cam, distances[cam], flush=True)
    assert S.frame_current == 666
    report = dict(build='18.3', blender=bpy.app.version_string, source=str(INPUT), output=str(DEST),
                  sky_fill_distance_map=FILL_FALLOFF, sky_fill_only=True, camera_checks=distances,
                  frame=S.frame_current, left=left, right=clouds, validation=validation,
                  volume_bounces=cyc.volume_bounces, volume_step_rate=cyc.volume_step_rate,
                  volume_max_steps=cyc.volume_max_steps, aircraft=aircraft, baseline_before=stats)
    bpy.context.preferences.filepaths.save_version = 0
    result = bpy.ops.wm.save_as_mainfile(filepath=str(DEST), compress=True, relative_remap=False, copy=True)
    assert 'FINISHED' in result and DEST.is_file() and Path(D.filepath).resolve() == INPUT
    assert not Path(str(DEST)+'1').exists()
    report.update(output_bytes=DEST.stat().st_size, baseline_after_build=baseline_stats(),
                  build_seconds=round(time.perf_counter()-t0, 3))
    assert report['baseline_after_build'] == stats
    (OUT / 'r18_3_build_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('[R18.3] Saved', DEST, report['output_bytes'], 'bytes', report['build_seconds'], 's', flush=True)


if __name__ == '__main__':
    main()
