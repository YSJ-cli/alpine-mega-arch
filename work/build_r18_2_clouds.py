"""Alpine Transit R18.2. Run with Blender 5.3.1 from D:/alpine-mega-arch in PowerShell.

$bl = 'C:/Program Files/Blender Foundation/Blender 5.3/blender.exe'
$p = 'outputs/Alpine_Transit_30s'
& $bl -b --factory-startup --python-exit-code 9 "$p/MX_assets_r18_atmo_turb.blend" -P work/build_r18_2_clouds.py
& $bl -b --factory-startup --python-exit-code 9 "$p/MX_assets_r18_2_clouds.blend" -P work/render_angles_r17.py -- --angles 04,06 --width 960 --height 540 --samples 16 --adaptive-threshold 0.02 --shutter 0.28 --backend CUDA --denoiser OPENIMAGEDENOISE --tile-size 512 --out-dir "$p/angles_r18_2" --suffix _r18_2

An optional --out-dir after -- must already contain the same volumes/ files.
Open the R18.1 input each time. The only blend written is MX_assets_r18_2_clouds.blend.
"""
import argparse
import json
import math
import sys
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
CLOUDS = [
    dict(name='R18.2 / Valley bank', source='Cloud field / Updraft', grid='Rift · Updraft',
         low=(60, -460, -190), high=(560, -40, 44.6), angle=115.5, fill_peak=0.39,
         density=0.0275, anisotropy=0.52, scale=0.0029, limits=(0.25, 0.73, 0.26, 1.36)),
    dict(name='R18.2 / Valley filaments', source='Cloud field / Spindles', grid='Rift · Spindles',
         low=(-100, -520, -130), high=(420, -140, 34.8), angle=70.0, fill_peak=0.55,
         density=0.0105, anisotropy=0.50, scale=0.0032, limits=(0.28, 0.76, 0.10, 1.35)),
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
    extent = ((c*w - s*h)/det, (c*h - s*w)/det, d)
    assert min(extent) > 0 and min(b-a) > 0
    obj.scale = tuple(x/y for x, y in zip(extent, b-a))
    obj.rotation_euler = (0, 0, theta)
    rot_scale = Matrix.Rotation(theta, 3, 'Z') @ Matrix.Diagonal(obj.scale)
    obj.location = (lo + hi) * 0.5 - rot_scale @ ((a+b) * 0.5)


def sky_scatter(mat, strength):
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
    for key, v in zip(('From Min','From Max','To Min','To Max'), (-184, 5, 0.012, strength)):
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
    stretch.inputs[1].default_value = (0.95, 0.88, 2.85)
    links.new(nodes['R18_Geo'].outputs['Position'], stretch.inputs[0])
    links.new(stretch.outputs[0], pockets.inputs['Vector'])
    pockets.inputs['Scale'].default_value = 0.011
    pockets.inputs['Detail'].default_value = 3.8
    pockets.inputs['Roughness'].default_value = 0.59
    plane = new('MapRange', 'LightVariation', -720, -1150)
    plane.clamp = True
    plane.interpolation_type = 'SMOOTHSTEP'
    for key, v in zip(('From Min', 'From Max', 'To Min', 'To Max'), (0.403, 0.623, 0.028, 1.22)):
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
    gain.inputs[1].default_value = 1.0
    links.new(glow.outputs[0], gain.inputs[0])
    links.new(gain.outputs[0], shader.inputs['Emission Strength'])
    shader.location = (260, 40)
    for n in nodes:
        if n.type == 'OUTPUT_MATERIAL':
            n.location = (610, 40)
    shader.inputs['Emission Color'].default_value = (1.0, 0.715, 0.55, 1.0)


def make_cloud(spec):
    src = D.objects[spec['source']]
    assert src.type == 'VOLUME' and src.data.name == spec['grid'] and not src.data.is_sequence
    assert spec['name'] not in D.objects and len(src.material_slots) == 1
    mat = src.active_material.copy()
    mat.name = spec['name'] + ' / Droplets'
    tune(mat, spec['density'], spec['scale'], spec['limits'])
    pv(mat).inputs['Anisotropy'].default_value = spec['anisotropy']
    mat.node_tree.nodes['R18_NoiseRange'].interpolation_type = 'LINEAR'
    sky_scatter(mat, spec['fill_peak'])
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
    assert (hi - Vector(spec['high'])).length < 0.002 and hi.z <= 45, (obj.name, hi)
    assert obj.data == D.objects[spec['source']].data and obj.material_slots[0].link == 'OBJECT'
    assert tuple(getattr(obj, 'visible_' + k) for k in RAYS) == SAFE
    assert pv(obj.active_material).inputs['Emission Strength'].links[0].from_node.name == 'R18_2_FillGain'
    cam = D.objects['M06  /  The crossing']
    x,y,_ = world_to_camera_view(S, cam, (lo+hi)*0.5)
    info = dict(spec, material=obj.active_material.name,
                world_bounds=[[round(t, 4) for t in pt] for pt in (lo, hi)],
                center_pixel_M06_960=[round(x*960), round((1-y)*540)])
    print('[R18.2]', info, flush=True)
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


def main():
    assert bpy.app.version == (5, 3, 1), bpy.app.version_string
    source = Path(D.filepath).resolve()
    assert source.name == 'MX_assets_r18_atmo_turb.blend' and S.frame_current == 666
    parser = argparse.ArgumentParser()
    parser.add_argument('--out-dir', type=Path, default=source.parent)
    folder = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []).out_dir.resolve()
    dest = folder / 'MX_assets_r18_2_clouds.blend'
    if dest.exists():
        assert not dest.is_symlink() and not any(dest.samefile(source.parent / n) for n in
            ('MX_assets_r16.blend', 'MX_assets_r17_p0fix.blend', source.name) if (source.parent / n).exists())
    assert len(D.volumes) == 17
    for v in D.volumes:
        assert v.filepath.replace(chr(92), '/').startswith('//volumes/')
        assert (folder / v.filepath[2:]).is_file(), v.filepath
        assert v.grids.load() and 'density' in [g.name for g in v.grids], v.name
    cyc = S.cycles
    assert (cyc.volume_bounces, cyc.volume_step_rate, cyc.volume_max_steps) == (4, 1.25, 1536)
    freight = D.objects['Atlas_Freight']
    targets = set(LEFT) | {'Blowing snow / clearjet'}
    assert not any(s.name in targets for o in [freight,*freight.children_recursive] for s in o.material_slots)
    left = thin_existing()
    objs = [make_cloud(spec) for spec in CLOUDS]
    bpy.context.view_layer.update()
    report = dict(build='18.2', blender=bpy.app.version_string, source=str(source), output=dest.name,
                  left=left, right=[check_cloud(s, o) for s, o in zip(CLOUDS, objs)],
                  validation=check_volumes(), volume_bounces=cyc.volume_bounces,
                  volume_step_rate=cyc.volume_step_rate, volume_max_steps=cyc.volume_max_steps)
    assert len(D.volumes) == 17
    bpy.context.preferences.filepaths.save_version = 0
    result = bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True, relative_remap=False, copy=True)
    assert 'FINISHED' in result and dest.is_file()
    audit = folder / 'angles_r18_2' / 'r18_2_build_audit.json'
    audit.parent.mkdir(exist_ok=True)
    audit.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('[R18.2]', report['validation'], dest, flush=True)


if __name__ == '__main__':
    main()

