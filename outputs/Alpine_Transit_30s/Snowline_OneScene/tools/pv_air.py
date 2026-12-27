"""S03/S04: one camera-only, depth-tested shutter mesh for a locked still.

Call once after exterior.prepare and aircraft lookdev, in place of squall.scatter.
The host sets the final 16:9 raster later. All distances below are in metres or
pixels of that final raster, independent of the open project's render settings.
"""
from array import array
import json
import math
from pathlib import Path
import random

import bpy
from mathutils import Vector


_W, _H = 1024, 576
_WIND = Path('D:/Snowline-Wind-8101583/review')
# Far to near: proposal count, axial depth limits, median footprint width,
# central optical weight, chance of a slow tumbling grain rather than a trail.
_BANDS = (
    (4010, 31.0, 78.0, 1.45, .355, .31),
    (2160, 13.0, 31.0, 1.95, .325, .23),
    ( 892,  5.6, 13.0, 2.75, .276, .17),
    ( 273,  2.3,  5.6, 4.48, .206, .13),
    (  89,   .9,  2.3, 7.95, .135, .10),
)


def _clamp(v, lo=0., hi=1.):
    return min(hi, max(lo, v))


def _projection(cam, meta):
    # exterior.py uses horizontal fit. Carry shifts through both projections.
    lens = cam.data
    if lens.type != 'PERSP' or lens.sensor_fit == 'VERTICAL':
        raise ValueError('pv_air requires the exterior perspective camera')
    focal = _W * lens.lens / lens.sensor_width
    cx, cy = _W * (.5 - lens.shift_x), _H * .5 + _W * lens.shift_y
    view = cam.matrix_world.normalized().inverted()
    hull, plume = [], []
    for inst in meta['aircraft']['instances']:
        jet = bpy.data.objects[inst['name']]
        local = view @ jet.matrix_world
        origin = jet.instance_collection.instance_offset if jet.instance_collection else Vector((0, 0, 0))

        def project(point):
            x, y, z = local @ (Vector(point) - origin)
            if -z < lens.clip_start:
                raise ValueError('Invalid aircraft depth for pv_air')
            return cx - focal*x/z, cy + focal*y/z, -z

        def capsule(dst, p, q, radius):
            x, y, z = project(p)
            X, Y, Z = project(q)
            dx, dy = X-x, Y-y
            dst.append((x, y, dx, dy, 1/max(.001, dx*dx + dy*dy),
                        focal*radius/min(z, Z), max(z, Z)+radius))

        # MX-22 axes: nose +X, port +Y, up +Z. Protect the nozzle pair even
        # behind the jet, where a snow hit would still cost a transparent bounce.
        capsule(hull, (-8.7, 0, 0), (3.4, 0, 0), 2.28)
        capsule(hull, (3.4, 0, .38), (9.45, 0, 0), 1.12)
        for side in (-1, 1):
            capsule(hull, (-1.74, 2.1*side, 0), (-2.8, 6.62*side, 0), 1.9)
            capsule(hull, (-7, 1.8*side, 0), (-7.6, 4.5*side, 0), 1.33)
            capsule(hull, (-5.2, 2*side, .1), (-6.75, 3.96*side, 3.68), 1.26)
            capsule(plume, (-8.4, side, 0), (-16.6, side, -.12), 1.26)
    if not hull:
        raise ValueError('No aircraft instance to protect')
    return focal, cx, cy, hull, plume


def _gap(segments, x, y, depth):
    gap = 1.e5
    for u, v, dx, dy, inv, radius, far in segments:
        if depth > far:
            continue
        a, b = x-u, y-v
        t = _clamp((a*dx+b*dy)*inv)
        gap = min(gap, math.hypot(a-t*dx, b-t*dy)-radius)
    return gap


def _material(name):
    # A single surface per grain. Interpolated shutter coverage also tapers
    # across the grain, so no stack of translucent halo cards is needed.
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.cycles.emission_sampling = 'NONE'
    tree = mat.node_tree
    tree.nodes.clear()
    attr = tree.nodes.new('ShaderNodeAttribute')
    attr.attribute_name = 'pv_frost'
    attr.location = (-510, 40)
    clear = tree.nodes.new('ShaderNodeBsdfTransparent')
    clear.location = (-260, 40)
    ice = tree.nodes.new('ShaderNodeEmission')
    ice.location = (-260, -120)
    mix = tree.nodes.new('ShaderNodeMixShader')
    mix.location = (0, 80)
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    out.location = (220, 80)
    tree.links.new(attr.outputs['Color'], ice.inputs['Color'])
    tree.links.new(attr.outputs['Alpha'], mix.inputs[0])
    tree.links.new(clear.outputs[0], mix.inputs[1])
    tree.links.new(ice.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], out.inputs['Surface'])
    return mat


# Position in the shutter, relative diameter, exposure. Wider defocused grains
# get additional longitudinal and transverse samples for soft shoulders.
_SHORT = ((0, .4, 0), (.23, .91, .78), (.58, 1, 1), (.84, .88, .74), (1, .38, 0))
_LONG = ((0, .31, 0), (.1, .71, .42), (.28, .96, .87), (.53, 1, 1),
         (.75, .98, .93), (.92, .73, .52), (1, .35, 0))
_FINE = ((-1, 0), (0, 1), (1, 0))
_SOFT = ((-1, 0), (-.49, .48), (0, 1), (.49, .48), (1, 0))


def _ribbon(buffers, rng, focal, cx, cy, x, y, d, a, length, width, bend, rgb, peak):
    verts, faces, colors = buffers
    run, cross = (_SHORT, _FINE) if width < 2.4 else (_LONG, _SOFT)
    co, si = math.cos(a), math.sin(a)
    scale = d/focal
    skew = rng.uniform(-.42, .61)
    for row, (t, diameter, weight) in enumerate(run):
        k = len(verts)
        along = (t-.5)*length
        arc = 4*t*(1-t)*bend
        alpha = peak * min(1., weight * (1+skew*(t-.5)) * rng.uniform(.88, 1.08))
        for column, (q, falloff) in enumerate(cross):
            across = arc + .5*q*width*diameter
            px = x + co*along - si*across
            py = y + si*along + co*across
            verts.append(((px-cx)*scale, (cy-py)*scale, -d))
            colors.extend((*rgb, alpha*falloff))
            if row and column:
                j = k + column
                faces.append((j-len(cross)-1, j-len(cross), j, j-1))


def _reserve(cells, x, y, a, length, width, bend, peak):
    # Conservative screen bounds. Budget both transparent hits and combined
    # peak weight. Near streaks are placed first, avoiding a bias to short ones.
    pad = .5*width + abs(bend) + .1
    rx = .5*length*math.cos(a) + pad
    ry = .5*length*math.sin(a) + pad
    if x+rx < 0 or x-rx > _W or y+ry < 0 or y-ry > _H:
        return False
    keys = [(i, j) for i in range(math.floor((x-rx)/4), math.floor((x+rx)/4)+1)
            for j in range(math.floor((y-ry)/4), math.floor((y+ry)/4)+1)]
    for key in keys:
        hits, value = cells.get(key, (0, 0.))
        if hits >= 2 or value + peak > .57:
            return False
    for key in keys:
        hits, value = cells.get(key, (0, 0.))
        cells[key] = hits+1, value+peak
    return True


def apply(scene, shot, meta):
    """Return a JSON-safe replacement for meta['snow_exposure']."""
    if shot not in ('S03', 'S04') or meta.get('shot', shot) != shot:
        raise ValueError('pv_air is for S03/S04 only')
    name = 'PV / Spindrift / ' + shot
    if scene.objects.get(name) or scene.objects.get('Wind / snow exposure '+shot):
        raise RuntimeError('Snow already present in ' + shot)
    cam = scene.camera
    frame = int(meta['F'])
    path = _WIND / (shot+'.json')
    ref = json.loads(path.read_text(encoding='utf-8-sig'))['frames'][frame-1]
    angle = float(ref['angle'])
    if int(ref['f']) != frame or not 0 < angle < 28:
        raise ValueError('Mismatched snow direction or frame')
    seconds = float(meta['shutter'])*scene.render.fps_base/scene.render.fps
    if not 0 < seconds <= .1:
        raise ValueError('Invalid shutter duration')
    bpy.context.view_layer.update()
    focal, cx, cy, hull, plume = _projection(cam, meta)
    seed = 8101583 + 1000*int(shot[-1]) + frame
    rng = random.Random(seed)
    phase = rng.uniform(0., math.tau)
    slope = math.tan(math.radians(angle))
    cells = {}
    buffers = [], [], array('f')
    counts = [0]*len(_BANDS)
    skipped = {'aircraft': 0, 'exhaust': 0, 'bounds_or_overlap': 0}
    for band in reversed(range(len(_BANDS))):
        n, near, far, diameter, opacity, slow = _BANDS[band]
        for _ in range(n):
            d = near*(far/near)**rng.random()
            if not cam.data.clip_start < d < cam.data.clip_end:
                continue
            x = rng.uniform(-38, _W+38)
            y = rng.uniform(-14, _H+14)
            # Wind-aligned gusts shear with depth. The same gust changes
            # speed and bearing gently, leaving irregular, quieter pockets.
            h = y - slope*x + 18*math.sin(.008*x + phase)
            z = math.log(d)
            gust = (.53*math.sin(h/57 + .004*x + phase + .54*z)
                    + .31*math.sin(h/23 - .006*x + 1.23*z)
                    + .16*math.sin(h/9 + .012*x - z + phase))
            if rng.random() > .69 + .33*gust:
                continue
            wobble = 1.75*math.sin(h/64 + .005*x + z) + 1.15*gust
            a = math.radians(_clamp(angle + wobble + rng.gauss(0, 1.35+.32*band), 1., 21.))
            size = rng.uniform(.72, 1.34)
            width = diameter * size * (math.sqrt(near*far)/d)**.32
            speed = 34 * (1+.2*gust) * _clamp(rng.lognormvariate(0., .29), .53, 1.77)
            if rng.random() < slow:
                speed *= rng.uniform(.12, .41)
            travel = focal*seconds*speed/(d+1.45)
            length = min(84., .96*width + travel)
            bend = rng.uniform(-1., 1.) * min(.029*length, .33*width)
            # A capsule encloses the entire trail including tips and curvature.
            extent = .5*length + .5*width + abs(bend)
            if _gap(plume, x, y, 0.) < extent + 2:
                skipped['exhaust'] += 1
                continue
            gap = _gap(hull, x, y, d) - extent
            t = _clamp(gap/(23+6*band))
            fade = t*t*(3-2*t)
            keep = (.16, .10, .04, 0., 0.)[band]
            if rng.random() > keep + (1-keep)*fade:
                skipped['aircraft'] += 1
                continue
            peak = opacity * rng.uniform(.70, 1.31) * (.36+.64*fade)
            peak *= _clamp((size*34/speed)**.31, .68, 1.19)
            peak = min(.425, peak)
            if not _reserve(cells, x, y, a, length, width, bend, peak):
                skipped['bounds_or_overlap'] += 1
                continue
            warmth = _clamp(rng.gauss(.36, .22) + .09*gust)
            energy = rng.uniform(.68, 1.04) * (.95+.07*gust)
            rgb = (energy*(.65+.32*warmth), energy*(.81+.12*warmth), energy*(1.-.12*warmth))
            _ribbon(buffers, rng, focal, cx, cy, x, y, d, a, length, width, bend, rgb, peak)
            counts[band] += 1

    if not all(counts):
        raise RuntimeError('Missing snow depth band: %r' % counts)
    verts, faces, colors = buffers
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    attr = mesh.color_attributes.new(name='pv_frost', type='FLOAT_COLOR', domain='POINT')
    attr.data.foreach_set('color', colors)
    mesh.materials.append(_material(name))
    obj = bpy.data.objects.new(name, mesh)
    obj.parent = cam
    obj.visible_shadow = obj.visible_diffuse = obj.visible_glossy = False
    obj.visible_transmission = obj.visible_volume_scatter = False
    scene.collection.objects.link(obj)
    return dict(method='pv_air / camera-only shutter mesh, tapered point RGBA',
                object=obj.name, seed=seed, wind_source=str(path), frame=frame,
                angle_down_right_deg=angle, shutter_s=seconds, raster_px=[_W, _H],
                depth_groups=counts, depth_ranges_m=[[b[1], b[2]] for b in _BANDS],
                bounds_max_snow_layers=max(v[0] for v in cells.values()),
                bounds_max_peak_sum=round(max(v[1] for v in cells.values()), 5),
                vertices=len(verts), quads=len(faces), rejected=skipped)
