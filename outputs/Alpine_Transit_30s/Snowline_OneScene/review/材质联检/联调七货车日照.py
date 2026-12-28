"""独立机位日照只读检查。沿用原有场景、镜头、源帧映射，不输出图像。"""
import os, sys, json, traceback, time, hashlib, zlib, struct, importlib
from pathlib import Path
M = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(M))
from probe import guard as guard
import truck_display as bridge
import bpy, numpy as np

def need(cond, code):
    if not cond:
        raise ValueError(code)

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def load(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def put(p, d):
    tmp = p.with_suffix('.tmp')
    tmp.write_text(json.dumps(d, ensure_ascii=False, allow_nan=False), encoding='utf8')
    os.replace(tmp, p)

def png(pixels):

    def chunk(tag, payload):
        return struct.pack('>I', len(payload)) + tag + payload + struct.pack('>I', zlib.crc32(tag + payload))
    assert pixels.shape == (576, 1024, 3) and pixels.dtype == np.uint8
    raw = b''.join((b'\x01' + np.diff(row, axis=0, prepend=np.zeros((1, 3), np.uint8)).tobytes() for row in pixels))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1024, 576, 8, 2, 0, 0, 0)) + chunk(b'sRGB', b'\x00') + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')

def inspect_world(sc):
    import bpy, math, collections
    from mathutils import Vector
    from math import sin, cos, radians, degrees, acos, pi

    def vector(az, el):
        return Vector((cos(el) * cos(az), cos(el) * sin(az), sin(el))).normalized()

    def deviation(a, b):
        return round(degrees(acos(min(1.0, max(-1.0, a.normalized().dot(b.normalized()))))), 4)
    reference = vector(radians(15.0), radians(10.0))
    graph = bpy.context.evaluated_depsgraph_get()
    graph.update()
    suns = []
    lights = collections.Counter()
    mats = {}
    geom = collections.Counter()
    for x in graph.object_instances:
        ob = x.object
        if ob.hide_render or (x.is_instance and x.parent and x.parent.hide_render):
            continue
        if ob.type == 'LIGHT' and ob.data.energy > 0:
            lights[ob.data.type] += 1
            if ob.data.type == 'SUN':
                d = (x.matrix_world.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
                suns.append((d, bool(ob.data.use_shadow), float(ob.data.energy), float(ob.data.angle), float(getattr(ob.data, 'specular_factor', 1.0))))
        if ob.type not in {'MESH', 'CURVE', 'SURFACE', 'FONT', 'VOLUME'}:
            continue
        geom['objects'] += 1
        if not getattr(ob, 'visible_shadow', True):
            geom['no_shadow'] += 1
        if not getattr(ob, 'visible_glossy', True):
            geom['no_glossy'] += 1
        if not getattr(ob, 'visible_camera', True):
            geom['hidden_camera'] += 1
        for slot in ob.material_slots:
            if slot.material:
                mats[slot.material.as_pointer()] = slot.material

    def nodes(tree, kind):
        if not tree:
            return []
        q = [n for n in tree.nodes if n.type == kind and n.is_active_output]
        seen = set()
        out = []
        while q:
            n = q.pop()
            if n.as_pointer() in seen:
                continue
            seen.add(n.as_pointer())
            out.append(n)
            q.extend((l.from_node for p in n.inputs for l in p.links if l.is_valid))
            if n.type == 'GROUP' and n.node_tree:
                q.extend((m for m in n.node_tree.nodes if m.type == 'GROUP_OUTPUT' and m.is_active_output))
        return [n for n in out if not n.mute]
    sky = collections.Counter()
    disks = []
    angles = []
    for n in nodes(sc.world.node_tree, 'OUTPUT_WORLD'):
        sky[n.type] += 1
        if n.type == 'TEX_SKY':
            if n.inputs and n.inputs[0].is_linked:
                sky['mapping_review'] += 1
            if getattr(n, 'sky_type', '') in ('PREETHAM', 'HOSEK_WILKIE'):
                sd = Vector(n.sun_direction)
            else:
                sd = vector(n.sun_rotation + pi / 2, n.sun_elevation)
            disks.append(bool(getattr(n, 'sun_disc', False)))
            if suns:
                angles.append(deviation(sd, suns[0][0]))
    normal = collections.Counter()
    for mat in mats.values():
        for node in nodes(mat.node_tree, 'OUTPUT_MATERIAL'):
            if node.type == 'BUMP':
                normal['bump'] += 1
            if node.type == 'NORMAL_MAP':
                normal['normal'] += 1
                pin = node.inputs.get('Color')
                if not pin or not pin.is_linked:
                    normal['unlinked'] += 1
                    continue
                prev = pin.links[0].from_node
                if prev.type != 'TEX_IMAGE':
                    normal['indirect'] += 1
                    continue
                if not prev.image or not prev.image.colorspace_settings.is_data:
                    normal['color_error'] += 1
                if node.space != 'TANGENT':
                    normal['space_review'] += 1
    result = dict(frame=sc.frame_current, lights=dict(lights), sun_count=len(suns), geometry=dict(geom), materials=len(mats), world=dict(sky), disks=sum(disks), sky_errors=angles, normal=dict(normal), reference_only=True, accepted=False)
    if len(suns) != 1:
        return result
    sun, shadow, energy, size, specular = suns[0]
    result.update(shadows=shadow, solar_deviation=deviation(sun, reference), diameter=round(degrees(size), 4), energy=round(energy, 4), reflection=round(specular, 4), vector=[round(x, 6) for x in sun])
    cam = sc.camera.evaluated_get(graph)
    origin = cam.matrix_world.translation.copy()
    matrix = cam.matrix_world.normalized().to_3x3()
    corners = cam.data.view_frame(scene=sc)
    if cam.data.type != 'PERSP':
        return result
    rays = collections.Counter()
    for j in range(5):
        for i in range(9):
            u = (i + 0.5) / 9
            v = (j + 0.5) / 5
            p = corners[2].lerp(corners[1], u).lerp(corners[3].lerp(corners[0], u), v)
            view = (matrix @ p).normalized()
            hit, loc, nrm, _, obj, _ = sc.ray_cast(graph, origin + view * cam.data.clip_start, view, distance=cam.data.clip_end)
            if not hit:
                rays['miss'] += 1
                continue
            if not obj or obj.hide_render or (not getattr(obj, 'visible_camera', True)) or (nrm.length < 0.5):
                rays['review'] += 1
                continue
            nrm.normalize()
            if nrm.dot(view) > 0:
                nrm.negate()
            eps = max(0.0002, max((abs(q) for q in loc)) * 2e-06)
            point = loc + nrm * eps
            reflected = view.reflect(nrm).normalized()
            reflected_hit = sc.ray_cast(graph, point, reflected, distance=cam.data.clip_end)
            rays['reflection_hit' if reflected_hit[0] else 'reflection_sky'] += 1
            if nrm.dot(sun) <= 0:
                rays['back'] += 1
                continue
            h, _, _, _, blocker, _ = sc.ray_cast(graph, point, sun, distance=max(10000.0, cam.data.clip_end))
            if h and (not blocker or blocker.hide_render or (not getattr(blocker, 'visible_shadow', True))):
                rays['review'] += 1
            else:
                rays['blocked' if h else 'exposed'] += 1
    if sum((rays[k] for k in ('miss', 'back', 'review', 'exposed', 'blocked'))) != 45:
        raise ValueError(209)
    result['rays'] = dict(rays)
    return result

def main():
    guard()
    job = load(Path(sys.argv[sys.argv.index('--') + 1]))
    row = job['row']
    need(row in load(M / '静帧清单.json')['rows'] and row['group'] == '独立货车' and (row['local'] in [21, 70, 119]), 201)
    folder = Path(__file__).resolve().parent / '总控复验' / '货车日照'
    folder.mkdir(parents=True, exist_ok=False)
    t = time.monotonic()
    out = dict(ok=False, stage='来源核查')
    try:
        root = M.parents[1]
        need(all((sha(root / name) == h for name, h in job['code'].items())), 202)
        sys.path.insert(0, str(root / 'tools'))
        restore = importlib.import_module('truck')
        patch, pl, frames = bridge.mapping()
        doc, asset, cam, ref, _, _ = restore._resolve(pl.shot)
        real = Path(doc['source_blend'])
        need(sha(real) == job['source'] and cam['frames'][69] == ref and (doc['source'] == 310), 203)
        st = real.stat().st_mtime_ns
        guard()
        out['stage'] = '恢复独立场景'
        loaded = restore.prepare(pl.shot)
        s = bpy.context.scene
        need(s.name == doc['scene_name'] == loaded['scene_name'] and Path(bpy.data.filepath) == real and (s.camera.name == pl.camera), 204)
        r = s.render
        r.engine = 'CYCLES'
        r.resolution_x, r.resolution_y, r.resolution_percentage = (1024, 576, 100)
        r.pixel_aspect_x = r.pixel_aspect_y = 1.0
        r.use_border = r.use_crop_to_border = r.use_persistent_data = False
        r.use_motion_blur = True
        r.motion_blur_shutter = 0.17
        r.threads_mode = 'FIXED'
        r.threads = 2
        c = s.cycles
        c.device = 'CPU'
        for layer in s.view_layers:
            layer.samples = 0
        c.samples = row['samples']
        c.use_adaptive_sampling = True
        c.adaptive_threshold = 0.032
        c.adaptive_min_samples = 6
        c.use_denoising = True
        c.denoiser = 'OPENIMAGEDENOISE'
        c.denoising_use_gpu = False
        c.max_bounces = 5
        c.transparent_max_bounces = 32
        c.use_auto_tile = True
        c.tile_size = 256
        s.render.compositor_device = 'CPU'
        out['stage'] = '独立机位核查'
        out['probes'] = []
        for f in (21, 70, 119):
            hit = next((v for v in load(M / '静帧清单.json')['rows'] if v['group'] == '独立货车' and v['local'] == f))
            s.frame_set(hit['source'])
            bpy.context.view_layer.update()
            bridge.check_camera(s, doc, hit)
            out['probes'].append(inspect_world(s))
        need(s.world and c.device == 'CPU' and (r.threads == 2) and (len(bpy.data.materials) > 10), 205)
        need(not r.use_compositing and (not r.use_sequencer) and (not r.use_border), 206)
        out.update(phase='独立日照诊断', source=job['source'], row=row)
        guard()
        if not real.stat().st_mtime_ns == st:
            raise ValueError(210)
        out.update(ok=True, unchanged=True, accepted=False)
    except Exception as e:
        out.update(failure=type(e).__name__, lines=[v.lineno for v in traceback.extract_tb(e.__traceback__)[-5:]], reason=e.args[0] if e.args and type(e.args[0]) == int else 0)
        raise
    finally:
        put(folder / '独立回执.json', out)
if __name__ == '__main__':
    main()
