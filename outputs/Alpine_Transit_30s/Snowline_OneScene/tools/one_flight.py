"""Shared exterior flight for the unified scene. Only build(s) mutates Blender data."""
import json
import math
from pathlib import Path
import sys


_BASE = Path('D:/alpine-mega-arch/outputs/Alpine_Transit_30s')
_GROUP = 'F22 / Raptor PBR'
_FLEET = 'F22 / Flight controls'
_SOURCE = 'F22 / Edit prototype here'
_RAIL = 'R22.3 / RedBox Edge Rail'
_CUTS = {'S03': (601, 690), 'S04': (691, 780), 'S06': (931, 1080)}
_JETS = ('F22_S06_WE_Arch', 'F22_S06_EW_Deck', 'F22_S06_Diag_SW_NE', 'F22_S06_Diag_NW_SE')
_LEGACY = ('Atlas_Freight', 'Kestrel.0', 'Kestrel.1', 'Kestrel.2', 'Pika', 'Pika_Service', 'Tern')
_HIDE = ('hide_viewport', 'hide_render')


def _tracks(trailer, lookup):
    """Audit frame indices are local cut frames, never resample by source_frame."""
    tracks = {key: [] for key in _JETS}
    audits = {}
    for shot, (start, end) in _CUTS.items():
        path, = trailer.glob('*/' + lookup[shot] + '*audit.json')
        audit = json.loads(path.read_text(encoding='utf-8-sig'))
        rows = audit['frames']
        if not audit['passed'] or len(rows) != end - start + 1:
            raise ValueError(f'{shot}: invalid audit or frame count in {path}')
        source = 'source' if shot == 'S03' else 'source_frame'
        audits[shot] = dict(path=path.as_posix(), frames=len(rows), global_range=[start, end],
                            source_range=[rows[0][source], rows[-1][source]])
        for i, row in enumerate(rows, 1):
            jets = row['jets'] if shot == 'S06' else {_JETS[0]: row['jet'] if shot == 'S03' else row}
            if row['frame'] != i or (shot == 'S06' and jets.keys() != tracks.keys()):
                raise ValueError(f'{shot} F{i}: unexpected frame index or formation')
            for key, jet in jets.items():
                p, q = jet['position'], jet['rotation_wxyz']
                if (jet['frame'] != i or not jet.get('active', True) or len(p) != 3 or len(q) != 4
                        or not all(map(math.isfinite, p + q)) or not math.isclose(math.hypot(*q), 1., abs_tol=1e-5)):
                    raise ValueError(f'{shot} F{i}: invalid aircraft pose for {key}')
                track = tracks[key]
                # Keep the same rotation hemisphere inside each take for subframes.
                if i > 1 and sum(a*b for a, b in zip(track[-1][2], q)) < 0:
                    q = [-v for v in q]
                track.append((start + i - 1, p, q))
    return tracks, audits


def _curves(ob):
    ad = ob.animation_data
    if ad and ad.action:
        for layer in ad.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    if bag.slot_handle == ad.action_slot_handle:
                        yield from bag.fcurves


def _animate(ob, spans, track=()):
    """Use explicit keys on new objects only. Hold across edits and off-screen gaps."""
    if track:
        ob.rotation_mode = 'QUATERNION'
        for frame, pos, quat in track:
            ob.location, ob.rotation_quaternion = pos, quat
            for path in ('location', 'rotation_quaternion'):
                if not ob.keyframe_insert(data_path=path, frame=frame, group='Audited flight'):
                    raise RuntimeError(f'{ob.name} {path} G{frame} failed')
    switches = {1: True, 241: True, 600: True}
    for start, end in spans:
        switches[start] = False
        switches[end + 1] = True
    for frame, hidden in sorted(switches.items()):
        for path in _HIDE:
            setattr(ob, path, hidden)
            if not ob.keyframe_insert(data_path=path, frame=frame, group='Shot visibility'):
                raise RuntimeError(f'{ob.name} {path} G{frame} failed')
    boundaries = {end for start, end in spans}
    curves = list(_curves(ob))
    if len(curves) != (9 if track else 2):
        raise RuntimeError('Incomplete action on ' + ob.name)
    for fc in curves:
        visible_curve = fc.data_path in _HIDE
        fc.extrapolation = 'CONSTANT'
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT' if visible_curve or kp.co.x in boundaries else 'LINEAR'
        fc.update()
        if visible_curve:
            for f in (1, 241, 600, 601, 690, 691, 780, 781, 930, 931, 1080, 1081, 1632):
                if bool(fc.evaluate(f)) != (not any(a <= f <= b for a, b in spans)):
                    raise RuntimeError(f'{ob.name} {fc.data_path} visibility at G{f}')
        elif len(fc.keyframe_points) != len(track):
            raise RuntimeError('Missing pose keys on ' + ob.name)


def _hide_legacy(s):
    # Atlas and its subtree are owned by the master, including their visibility.
    atlas = s.objects.get('Atlas')
    keep = {atlas, *atlas.children_recursive} if atlas else set()
    roots = [s.objects[n] for n in _LEGACY if n in s.objects]
    old = {ob for root in roots for ob in (root, *root.children_recursive)} - keep
    count = 0
    for ob in old:
        if ob.type in {'LIGHT', 'CAMERA'}:
            continue
        if any(fc.data_path in _HIDE for fc in _curves(ob)):
            ad = ob.animation_data
            if ad.action.users > 1:
                slot = ad.action_slot_handle
                ad.action = ad.action.copy()
                ad.action_slot_handle = slot
            for fc in _curves(ob):
                if fc.data_path in _HIDE:
                    fc.mute = True
        for path in _HIDE:
            ob.driver_remove(path)
            setattr(ob, path, True)
        count += 1
    return dict(roots=[root.name for root in roots], hidden=count, atlas_present=bool(atlas))


def _prototype(data, s, asset):
    # The holder hides the editable original at the origin. Instance the child,
    # never the disabled holder, so all four controls share a single local tree.
    group = data.collections.get(_GROUP)
    if group is None:
        with data.libraries.load(str(asset), link=False) as (src, dst):
            if _GROUP not in src.collections:
                raise ValueError(f'{asset} does not contain {_GROUP}')
            dst.collections = [_GROUP]
        group = dst.collections[0]
    if group.library or group.name in s.collection.children or group.instance_offset.length > .0001:
        raise ValueError('Expected a local, unplaced F22 prototype with zero offset')
    root, = [o for o in group.all_objects if o.name.startswith('F22_Raptor_Root')]
    if root.location.length >= .001 or len(group.all_objects) <= 900:
        raise ValueError('Incomplete or displaced F22 prototype')
    holder = data.collections.new(_SOURCE)
    holder.hide_render = holder.hide_viewport = True
    holder.children.link(group)
    s.collection.children.link(holder)
    group.hide_render = group.hide_viewport = False
    return holder, group, root


def build(s):
    """Build once in the loaded master. The caller owns evaluation, time and save."""
    import bpy
    paths = [str(Path(__file__).resolve().parent), str(_BASE.parents[1] / 'work')]
    old_path = sys.path[:]
    sys.path[:0] = paths
    try:
        import exterior
        import pv_skin
        import pv_exhaust
    finally:
        sys.path[:] = old_path

    data = bpy.data
    existing = s.collection.children.get(_FLEET)
    if existing and existing.get('flight_report'):
        return json.loads(existing['flight_report'])
    if existing or s.collection.children.get(_SOURCE) or s.collection.children.get(_RAIL):
        raise RuntimeError('Partial or conflicting flight collection in the loaded scene')
    tracks, audits = _tracks(exterior.trailer, exterior.lookup)
    asset = exterior.BASE / 'MX_f22_raptor_pbr.blend'
    holder, group, root = _prototype(data, s, asset)
    parts = len(group.all_objects)
    skin = pv_skin.apply(group, 'S03')
    exhaust = pv_exhaust.apply(group, 'S03')
    legacy = _hide_legacy(s)
    fleet = data.collections.new(_FLEET)
    s.collection.children.link(fleet)
    controls = []
    for i, key in enumerate(_JETS):
        shots = list(_CUTS) if i == 0 else ['S06']
        name = 'F22 / 01 Main / S03 S04 S06 WE Arch' if i == 0 else f'F22 / {i+1:02d} / {key[4:]}'
        ob = data.objects.new(name, None)
        fleet.objects.link(ob)
        ob.instance_type = 'COLLECTION'
        ob.instance_collection = group
        ob.empty_display_size = 3.
        ob['S06_track'] = key
        ob['shots'] = ' '.join(shots)
        spans = [_CUTS[sh] for sh in shots]
        _animate(ob, spans, tracks[key])
        controls.append(dict(name=ob.name, s06_track=key, poses=len(tracks[key]), shots=shots,
                             visible=[list(span) for span in spans]))

    before = set(s.collection.children)
    rail_count = exterior.apply_rail(s)
    rail, = set(s.collection.children) - before
    if not rail.name.startswith(_RAIL) or not rail_count or len(rail.objects) != rail_count:
        raise RuntimeError('Unexpected S03 rail collection')
    for ob in rail.objects:
        _animate(ob, [_CUTS['S03']])

    names = [entry['name'] for entry in controls]
    materials = {slot.material for ob in group.all_objects for slot in ob.material_slots if slot.material}
    report = dict(group=group.name, asset=asset.as_posix(), collection=fleet.name,
                  main=names[0], others=names[1:], instances=controls, audits=audits,
                  prototype=dict(holder=holder.name, root=root.name, local=True, source_parts=parts,
                                 parts=len(group.all_objects), materials=len(materials),
                                 meshes=sum(ob.type == 'MESH' for ob in group.all_objects),
                                 instances=len(controls)), skin=skin, exhaust=exhaust,
                  legacy=legacy, rail=dict(collection=rail.name, objects=rail_count, visible=list(_CUTS['S03'])))
    fleet['flight_report'] = json.dumps(report, ensure_ascii=False, allow_nan=False)
    return report
