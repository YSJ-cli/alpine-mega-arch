"""Bind R6 freight to the controller's existing scene. No operators or file saves."""
import json
import math
import re
from pathlib import Path


REVIEW = Path(__file__).resolve().parents[1] / 'review'
# Inclusive timeline, source scene, first native frame. Main keeps the West clock.
CUTS = (('Main', 1, 1080, '01', 1), ('T05', 1081, 1179, '01', 142),
        ('T06', 1180, 1318, '01', 241), ('T08', 1319, 1392, '01', 407),
        ('T09', 1393, 1578, '01', 481), ('T12', 1579, 1632, '02', 601))
SHARED = {'241', '313', '632'}
EAST = CUTS[-1][1]
ROT = {'QUATERNION': 'rotation_quaternion', 'AXIS_ANGLE': 'rotation_axis_angle'}


def _check(test, msg):
    if not test:
        raise RuntimeError('one_traffic: ' + str(msg))


def _read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def _references(plan):
    table = _read(Path(plan['root']) / plan['camera_table'])
    picks = {}
    for shot, first, last, zone, src in CUTS[1:]:
        spec = plan['shots'][shot]
        rows = {r['rec']: r for r in table[shot[1:]]['frames']}
        g0 = spec['G'] - spec['F'] + 1
        frame = first + spec['F'] - 1
        _check(spec['scene'] == zone and first <= frame <= last and
               spec['outputF'] == frame - 1080 and spec['source'] == src + frame - first,
               shot + ' clock')
        _check(all(rows[g0 + i]['f'] == src + i for i in range(last - first + 1)),
               shot + ' source sequence')
        picks[shot] = (frame, rows[spec['G']])
    return picks


def _inventory(plan):
    west = _read(REVIEW / 'inventory_west.json')['objects']
    east = _read(REVIEW / 'inventory_east.json')
    traffic, = [v for k, v in east['collections'].items() if k.startswith('12    /    T237 traffic')]
    groups = {name: name[-3:] for name in traffic['children']}
    w = {n[-3:] for n in west if re.fullmatch(r'Unit [0-9]{3}', n)}
    e = set(groups.values())
    _check(len(w) == plan['assets']['01']['count'] == 15 and
           len(e) == plan['assets']['02']['count'] == 23 and w & e == SHARED, 'fleet IDs')
    # Inventory rows: collections, bounds min/max, slots, hide_render, type, parent, polygons.
    # The existing West kit is also the complete R6 Junction kit. Match its mounts
    # explicitly so no duplicate axle meshes or body parts are appended.
    kit, load = {}, {}
    for name, row in east['objects'].items():
        col = row[0][0]
        if col.startswith('R6  /  313'):
            parent = row[6].removeprefix('J313  /  ').replace('Junction ', 'Unit ')
            _check(west[name][5:] == ['MESH', parent, row[7]], 'kit ' + name)
            kit[name] = parent
        elif col in groups:
            num = groups[col]
            if num in SHARED and row[5] != 'EMPTY':
                continue  # Includes the two 313-mounted D cameras.
            _check(row[5] in ('EMPTY', 'MESH', 'FONT'), name)
            load[name] = (num, row)
    _check(len(kit) == 30 and all(row[6] is None or row[6] in load for _, row in load.values()),
           'incomplete R6 hierarchy')
    return w, e, kit, load


def _rigs(objects, ids, prefix):
    rigs = {}
    for num in sorted(ids):
        root = objects[prefix + ' ' + num]
        _check(root.parent is None and root.type == 'EMPTY', root.name)
        axles = [o for o in root.children if o.type == 'EMPTY' and 'Axle ' in o.name]
        _check(len(axles) == 4, root.name + ' axle count')
        rigs[num] = (root, *sorted(axles, key=lambda o: -o.location.x))
    return rigs


def _west_parts(s, west):
    # Restrict visibility edits to the vehicle collections, excluding contact FX,
    # camera children, crosswind and all scene-level objects.
    cols = [c for c in s.collection.children_recursive if c.name.startswith(
        ('05    /    Convoy', 'R4  /  Unit 313', 'R4  /  oncoming tankers'))]
    parts = {n: set() for n in west}
    owner = {o: n for n, rig in west.items() for o in rig}
    for c in cols:
        for o in c.all_objects:
            if o.type == 'CAMERA':
                continue
            p = o
            while p is not None and p not in owner:
                p = p.parent
            _check(p is not None, 'unbound West part ' + o.name)
            parts[owner[p]].add(o)
    _check(all(set(west[n]) <= obs and any(o.type == 'MESH' for o in obs)
               for n, obs in parts.items()), 'West hierarchy')
    return parts


def _import_east(data, path, kit, load, parts):
    # Request individual objects by their original library names. dst.objects may
    # have Blender suffixes on return, so associate them by the requested order.
    names = list(load)
    with data.libraries.load(str(path), link=False) as (src, dst):
        _check(set(names) | set(kit) <= set(src.objects), 'Junction library manifest')
        dst.objects = names.copy()
    objects = dict(zip(names, dst.objects, strict=True))
    steel = {'clay': 'Steel / Weathering plate', 'clay2': 'Steel / Zinc and blasted steel',
             'clay4': 'Steel / Gunmetal saddles'}
    for name, (num, row) in load.items():
        o = objects[name]
        _check(o and o.type == row[5] and o.parent == objects.get(row[6]), 'append ' + name)
        if num in SHARED:
            continue
        parts.setdefault(num, set()).add(o)
        for slot, mat in zip(o.material_slots, row[3]):
            if mat and (mat in steel or mat.startswith(('R4 | ', 'R6 / '))):
                target = data.materials.get(steel.get(mat, mat))
                if target and slot.material != target:
                    slot.link = 'OBJECT'
                    slot.material = target
    return objects


def _clock(zone):
    # Fan out a native sample to all timeline occurrences. Keep subframe motion
    # up to each edit and use a step across the discontinuity, including T06/T08.
    times = {}
    for _, start, end, side, src in CUTS:
        if side != zone:
            continue
        for f in range(start, end + 1):
            times.setdefault(src + f - start, []).append(f)
        for t in (start - .49, end + .49):
            times.setdefault(round(src + t - start, 2), []).append(t)
    return times


def _link_controls(tmp, rigs):
    for rig in rigs.values():
        for o in rig:
            tmp.collection.objects.link(o)


def _sample(tmp, rigs, zone, picks):
    # Only root and axle empties enter the scratch depsgraph. This handles action
    # slots, drivers and unwrapped wheel turns without evaluating the master scene.
    _link_controls(tmp, rigs)
    tracks = {o: {} for rig in rigs.values() for o in rig}
    rotations = {o: ROT.get(o.rotation_mode, 'rotation_euler') for o in tracks}
    selected = {f: r for f, r in picks.values()}
    view = tmp.view_layers[0]
    for src, frames in sorted(_clock(zone).items()):
        tmp.frame_set(int(src), subframe=src - int(src))
        dg = view.depsgraph
        for o, values in tracks.items():
            ev = o.evaluated_get(dg)
            pose = tuple(ev.location) + tuple(getattr(ev, rotations[o])) + tuple(ev.scale)
            for frame in frames:
                values[frame] = pose
        for f in frames:
            if f in selected:
                xyz = rigs['313'][0].evaluated_get(dg).matrix_world.translation
                _check(math.dist(xyz, selected[f]['car']) < .001, f'source 313 at {f}: {list(xyz)}')
    for o in tracks:
        tmp.collection.objects.unlink(o)
    return tracks



def _action(data, obj):
    action = data.actions.new('Traffic / ' + obj.name)
    slot = action.slots.new(id_type='OBJECT', name=obj.name)
    strip = action.layers.new('Freight').strips.new(type='KEYFRAME')
    bag = strip.channelbag(slot, ensure=True)
    _assign(obj, action, slot)
    return action, slot, bag


def _assign(obj, action, slot):
    ad = obj.animation_data_create()
    ad.action = action
    ad.action_slot = slot


def _curve(bag, path, index, times, values, step=False):
    fc = bag.fcurves.new(path, index=index)
    points = fc.keyframe_points
    points.add(len(times))
    points.foreach_set('co', [a for pair in zip(times, values) for a in pair])
    cuts = {round(end + .49, 2) for _, _, end, _, _ in CUTS}
    for p, f in zip(points, times):
        p.interpolation = 'CONSTANT' if step or round(f, 2) in cuts else 'LINEAR'
    fc.update()
    return fc


def _bind(data, obj, track):
    # Replace the sampled control action, leaving all meshes and their slots intact.
    obj.animation_data_clear()
    bundle = _action(data, obj)
    times = sorted(track)
    columns = iter(zip(*(track[t] for t in times)))
    for path in ('location', ROT.get(obj.rotation_mode, 'rotation_euler'), 'scale'):
        vec = getattr(obj, path)
        for i in range(len(vec)):
            values = next(columns)
            if min(values) == max(values):
                vec[i] = values[0]
            else:
                _curve(bundle[2], path, i, times, values)
    return bundle


def _visibility(data, parts, west_ids, bundles):
    # Children do not inherit the parent's hide_render flag. Give all static
    # parts on one side a single shared visibility action, including lettering.
    shared_actions = {}
    counts = {'west_only': 0, 'east_only': 0}
    for n, objects in parts.items():
        if n in SHARED:
            continue
        west = n in west_ids
        values = (float(not west), float(west))
        for obj in sorted(objects, key=lambda x: x.name):
            paths = tuple(p for p in ('hide_render', 'hide_viewport') if not getattr(obj, p))
            if not paths:
                continue
            counts['west_only' if west else 'east_only'] += 1
            key = west, paths
            if obj in bundles:
                bundle = bundles[obj]
            elif obj.animation_data and (obj.animation_data.action or obj.animation_data.drivers
                                         or obj.animation_data.nla_tracks):
                # Keep any independent part animation in place.
                for path in paths:
                    driver = obj.driver_add(path).driver
                    driver.expression = 'frame >= 1578.5' if west else 'frame < 1578.5'
                continue
            elif key in shared_actions:
                _assign(obj, *shared_actions[key])
                continue
            else:
                bundle = _action(data, obj)
                shared_actions[key] = bundle[:2]
            for path in paths:
                fc = _curve(bundle[2], path, 0, (1, EAST - .5), values, step=True)
                _check((fc.evaluate(EAST - 1), fc.evaluate(EAST)) == values, obj.name + ' visibility')
    return counts


def _verify(tmp, rigs, tracks, picks, w, e):
    # Re-evaluate the actual bound controls, including parent transforms, before
    # installing visibility. No change to the caller's frame or active camera.
    _link_controls(tmp, rigs)
    result = {}
    for shot, (f, ref) in picks.items():
        tmp.frame_set(f)
        dg = tmp.view_layers[0].depsgraph
        active = w if f < EAST else e
        errors = []
        for n in active:
            for o in rigs[n]:
                ev = o.evaluated_get(dg)
                rot = ROT.get(o.rotation_mode, 'rotation_euler')
                pose = tuple(ev.location) + tuple(getattr(ev, rot)) + tuple(ev.scale)
                errors.append(max(abs(a-b) for a, b in zip(pose, tracks[o][f], strict=True)))
        car, *axles = [o.evaluated_get(dg) for o in rigs['313']]
        xyz = list(car.matrix_world.translation)
        err = math.dist(xyz, ref['car'])
        _check(err < .001 and max(errors) < .0001, f'bound fleet {shot}: {err}, {max(errors)}')
        entry = dict(frame=f, G=ref['rec'], source=ref['f'], expected=ref['car'], xyz=xyz,
                     error_m=err, vehicles=len(active), max_channel_error=max(errors),
                     axle_y_rad=[a.rotation_euler.y for a in axles])
        if 'axles' in ref:
            entry['axle_error_m'] = max(math.dist(a.matrix_world.translation, p)
                                        for a, p in zip(axles, ref['axles'], strict=True))
            _check(entry['axle_error_m'] < .001, shot + ' axle mounts')
        if 'spin' in ref:
            q = axles[0].matrix_world.to_quaternion()
            entry['spin_abs_dot'] = abs(sum(a*b for a, b in zip(q, ref['spin'])))
            _check(entry['spin_abs_dot'] > .999999, shot + ' wheel phase')
        result[shot] = entry
    return result


def build(s):
    """Bind one physical vehicle per ID and return a JSON-compatible audit."""
    import bpy
    data = bpy.data
    plan = _read(REVIEW / 'truck_plan.json')
    _check(plan['revision'] == '8101583' and s.render.fps / s.render.fps_base == 30, 'revision/fps')
    picks = _references(plan)
    w, e, kit, load = _inventory(plan)
    west = _rigs(s.objects, w, 'Unit')
    _check(not any(s.objects.get('Junction ' + n) for n in e), 'Junction already present')
    parts = _west_parts(s, west)
    for name, mount in kit.items():
        o = s.objects[name]
        _check(o in parts['313'] and o.parent == s.objects[mount], 'West kit ' + name)
    asset = plan['assets']['02']
    path = Path(plan['root']) / asset['file']
    _check(path.stat().st_size == asset['bytes'], 'Junction file size')
    donor = _import_east(data, path, kit, load, parts)
    east = _rigs(donor, e, 'Junction')
    rigs = {**east, **west}
    meshes = {o: o.data.as_pointer() for obs in parts.values() for o in obs if o.type == 'MESH'}
    _check(len(parts) == len(rigs) == 35 and all(any(o in meshes for o in obs)
                                                 for obs in parts.values()), 'body count')
    tmp = data.scenes.new('Traffic / controls only')
    tmp.render.fps = 30
    tmp.render.fps_base = 1.0
    tmp.render.threads_mode = 'FIXED'
    tmp.render.threads = 2
    try:
        tracks = _sample(tmp, west, '01', picks)
        incoming = _sample(tmp, east, '02', picks)
        for num, src_rig in east.items():
            for src, dst in zip(src_rig, rigs[num], strict=True):
                _check(src.rotation_mode == dst.rotation_mode, src.name + ' rotation mode')
                tracks.setdefault(dst, {}).update(incoming[src])
        bundles = {o: _bind(data, o, values) for o, values in tracks.items()}
        checks = _verify(tmp, rigs, tracks, picks, w, e)
    finally:
        data.scenes.remove(tmp)
        # The 15 temporary east controls never entered the master scene.
        for num in SHARED:
            for obj in reversed(east[num]):
                data.objects.remove(obj, do_unlink=True)
    visibility = _visibility(data, parts, w, bundles)
    group = data.collections.new('12    /    T237 traffic')
    for num in sorted(e - w):
        child = data.collections.new('T237  /  ' + num)
        group.children.link(child)
        for o in sorted(parts[num], key=lambda ob: ob.name):
            child.objects.link(o)
    s.collection.children.link(group)
    _check(all(o.data.as_pointer() == pointer for o, pointer in meshes.items()), 'mesh identity')
    _check(all(s.objects.get(rig[0].name) == rig[0] for rig in rigs.values()) and
           all(s.objects.get('Junction ' + n) is None for n in SHARED), 'duplicate/missing vehicle')
    fleet = {n: dict(root=rig[0].name, axles=[a.name for a in rig[1:]],
                     mesh_count=sum(o in meshes for o in parts[n])) for n, rig in sorted(rigs.items())}
    return dict(fps=30, cuts=list(CUTS), west=sorted(w), east=sorted(e), shared=sorted(SHARED),
                unique=len(rigs), fleet=fleet, checks_313=checks, mesh_identity=True,
                kit_reused=len(kit), visibility_objects=visibility, east_start=EAST,
                source=path.as_posix(), collection=group.name, visual='not reviewed')
