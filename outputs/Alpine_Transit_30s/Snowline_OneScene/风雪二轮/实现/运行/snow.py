import snow_motion_r2 as _r2
'Shared world-space field. Operates only in a disposable, read-only-loaded scene.'
import bpy, math, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def unit(x):
    return x / np.maximum(1e-12, np.linalg.norm(x, axis=-1, keepdims=True))

def smooth(x):
    u = np.clip(x, 0.0, 1.0)
    return u * u * (3 - 2 * u)

def basis(axis):
    u = unit(np.cross(axis, [0.0, 0.0, 1.0]))
    return (u, np.cross(axis, u))

def gust(axis, p, sec, seed):
    u, v = basis(axis)
    a = p @ axis
    b = p @ u
    c = p @ v
    env = 0.46 + 0.29 * np.sin(0.71 * b + 0.3 * c) + 0.25 * np.cos(0.53 * c - 0.23 * b)
    rare = smooth((seed - 0.75) / 0.24)
    amp = (0.041 + 0.11 * env) * (0.39 + seed * 0.45) + rare * (0.14 + 0.26 * env)
    q = 1.19 * a + 0.54 * b + 0.82 * c - 2.47 * sec
    r = 0.72 * a + 0.75 * b - 0.425 * c + 1.75 * sec
    g = np.sin(q)[:, None] * u + 0.91 * np.sin(r)[:, None] * v
    offset = amp[:, None] * g
    return (offset, amp, q, r, u, v)

def _round1_trajectory(axis, p, sec, speed, seed):
    off, amp, q, r, u, v = gust(axis, p, sec, seed)
    s = np.broadcast_to(speed, (len(p),))
    speed3 = axis * s[:, None] + amp[:, None] * ((np.cos(q) * (1.19 * s - 2.47))[:, None] * u + (0.91 * np.cos(r) * (0.72 * s + 1.75))[:, None] * v)
    return (p + off, speed3)

def advect(axis, p, sec, speed, seed):
    return _r2.motion(_round1_trajectory, axis, p, sec, speed, seed)

def ambient(w, frame, cam):
    t = w.weather(frame)[0]
    eye, R, fl, c = cam
    stats = []
    parts = []
    for layer, b, cells, origin, p, a, side, fade, radius in w.world_field(frame, cam, True):
        step = 1.0
        _, h = w._origin(cells, step, layer, b)
        vel = w.weather(frame, w._BASE[b])[3]
        displaced, v = advect(w.AXIS, p, t, vel, (_r2key := w._random(h, 11)))
        uv, z = w.project(displaced, cam)
        lo, hi = w._ZONES[layer]
        taper = smooth((z - lo) / (0.14 * (hi - lo))) * smooth((hi - z) / (0.14 * (hi - lo)))
        jitter = w._random(h, 12)
        length = np.linalg.norm(a, axis=1) * (0.68 + 0.54 * jitter) * taper
        thickness = np.linalg.norm(side, axis=1) * (0.79 + 0.33 * w._random(h, 13)) * np.sqrt(taper)
        velocity = unit(v)
        along = velocity * (length * np.linalg.norm(v, axis=1) / vel)[:, None]
        across = unit(np.cross(displaced - eye, velocity)) * thickness[:, None]
        mask = (taper > 0.012) & (fade > 0.01) & (length > 0.0001) & (thickness > 2e-05)
        if layer >= 3:
            mask &= w._random(h, 15) > 0.09
        mask &= (uv[:, 0] > -90) & (uv[:, 0] < 1114) & (uv[:, 1] > -90) & (uv[:, 1] < 666)
        keep = (uv[:, 0] > 0) & (uv[:, 0] < 1024) & (uv[:, 1] > 0) & (uv[:, 1] < 576) & mask
        stats.extend((velocity[keep] @ w.AXIS).tolist())
        parts.append((layer, displaced[mask], along[mask], (across * _r2.grade(layer, _r2key))[mask], False))
    phi = (1 + math.sqrt(5)) / 2
    dirs = unit(np.array([np.roll([0.0, x, phi * y], j) for j in range(3) for x in (-1, 1) for y in (-1, 1)]))
    for i, direction in enumerate(dirs):
        axis = unit(direction + 0.16 * w.AXIS)
        weight = float(smooth((axis @ R[:, 2] - 0.4) / 0.46))
        if weight < 0.01:
            continue
        _, _, distance, speed = w.weather(frame, 29.0 + i % 7)
        step = 1.58
        center = np.floor((eye - distance * axis) / step).astype(np.int32)
        grid = np.indices((15,) * 3, dtype=np.int32).reshape(3, -1).T - 7 + center
        p, h = w._origin(grid, step, 12 + i, i)
        pts, v = advect(axis, p + axis * distance, t, speed, (_r2key := w._random(h, 10)))
        uv, z = w.project(pts, cam)
        approach = -(unit(pts - eye) * unit(v)).sum(axis=1)
        fade = smooth((z - 0.78) / 1.1) * smooth((6.8 - z) / 2.25) * weight * smooth((approach - 0.39) / 0.41)
        keep = (fade > 0.012) & (uv[:, 0] > -85) & (uv[:, 0] < 1109) & (uv[:, 1] > -85) & (uv[:, 1] < 661)
        pts, v, h, fade = (pts[keep], v[keep], h[keep], fade[keep])
        if len(pts) == 0:
            continue
        along = v * ((0.00125 + 0.0026 * w._random(h, 5)) * fade)[:, None]
        across = unit(np.cross(pts - eye, v)) * ((0.0015 + 0.0036 * w._random(h, 6)) * np.sqrt(fade))[:, None]
        parts.append((3, pts, along, across * _r2.grade(3, _r2key[:len(across)], True), True))
    _r2.record_rows(parts, frame)
    return (parts, np.array(stats))

def ribbon(p, a, side):
    return np.stack([p + a * t + side * (f * sign) for t, f in ((-1, 0.08), (-0.4, 0.66), (0.32, 1.0), (1.0, 0.13)) for sign in (-1, 1)], axis=1)

def field(w, frame, cam, glass):
    parts, stats = ambient(w, frame, cam)
    eye, R, f, c = cam
    verts = []
    levels = []
    visible = passing = culled = cleared = 0
    lengths = []
    widths = []
    for layer, p, a, side, near in parts:
        if not len(p):
            continue
        v = ribbon(p, a, side)
        if glass:
            ok = np.linalg.norm(p - eye, axis=1) - np.linalg.norm(a, axis=1) - np.linalg.norm(side, axis=1) > glass + 0.04
            cleared += int((~ok).sum())
            v, p, a, side = (v[ok], p[ok], a[ok], side[ok])
        if not len(v):
            continue
        uv, z = w.project(p, cam)
        seen = (uv[:, 0] >= 0) & (uv[:, 0] < 1024) & (uv[:, 1] >= 0) & (uv[:, 1] < 576)
        pixels = np.linalg.norm(w.project(p + a, cam)[0] - w.project(p - a, cam)[0], axis=1) * 1.25
        widths.extend((2.5 * np.linalg.norm(side[seen], axis=1) * f / z[seen]).tolist())
        lengths.extend(pixels[seen].tolist())
        visible += int(seen.sum())
        if near:
            passing += int((seen & (pixels > 1)).sum())
        levels.extend([layer] * len(v) * 3)
        verts.append(v)
    v = np.concatenate(verts)
    faces = (8 * np.arange(len(v))[:, None, None] + np.array([[0, 1, 3, 2], [2, 3, 5, 4], [4, 5, 7, 6]])).reshape(-1, 4)
    assert len(stats) > 100 and visible > 100 and (passing > 0)
    _r2.record_projected(widths)
    return ((v.reshape(-1, 3), faces, np.array(levels, np.int32)), dict(strokes=len(v), in_view=visible, approach=passing, glass_culled=cleared, flow_agreement=float(np.mean(stats > math.cos(math.radians(12)))), spread=float(np.mean(stats < math.cos(math.radians(15)))), angle_p95=float(np.percentile(np.degrees(np.arccos(np.clip(stats, -1, 1))), 95)), lengths=np.percentile(lengths, [10, 50, 90]).tolist(), widths=np.percentile(widths, [10, 50, 90]).tolist()))

def fabric(s, explorer):
    root = s.objects[explorer['root']]
    family = set(root.children_recursive)
    for name in explorer['scarf']:
        family.add(s.objects[name])
    obsolete = [o for o in family if o.type == 'MESH' and any((q in o.name for q in ('Body Crosswind', 'Body Impact Spray')))]
    layers = [o for o in family if o.type == 'MESH' and (not o.hide_render) and (o.name in explorer['scarf'] or any((q in o.name for q in ('Parka /', 'Hood / wind shell', 'Shoulder / welded yoke', 'Sleeve / articulated shell', 'Trousers / insulated'))))]
    ice = next((o.material_slots[0].material for o in family if 'Ridge frost' in o.name))
    return (sorted(layers, key=lambda o: o.name), obsolete, ice)

def contact(s, w, frame, surfaces, snow_mtl):
    info = dict(cloth=len(surfaces), attached=0, rebound=0, incoming=0, triangles=0)
    if not surfaces:
        return info
    dg = bpy.context.evaluated_depsgraph_get()
    eye = np.array(s.camera.matrix_world.translation)
    points = []
    faces = []
    samples = []
    base = 0
    for ob in surfaces:
        obj = ob.evaluated_get(dg)
        mesh = obj.data
        if not len(mesh.polygons):
            continue
        m = np.asarray(obj.matrix_world)
        co = np.empty((len(mesh.vertices), 3), np.float32)
        mesh.vertices.foreach_get('co', co.ravel())
        xyz = co @ m[:3, :3].T + m[:3, 3]
        if np.linalg.norm(eye - xyz.mean(axis=0)) > 85.0:
            continue
        mesh.calc_loop_triangles()
        ti = np.empty((len(mesh.loop_triangles), 3), np.int32)
        mesh.loop_triangles.foreach_get('vertices', ti.ravel())
        if not len(ti):
            continue
        points.append(xyz)
        faces.append(ti + base)
        base += len(xyz)
        import zlib
        rng = np.random.default_rng(zlib.crc32(ob.name.encode('utf8')) + 47)
        arr = rng.random((1650, 12))
        tri = xyz[ti[(arr[:, 0] * len(ti)).astype(int)]]
        norm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        area = np.linalg.norm(norm, axis=1)
        u = np.sqrt(arr[:, 1])
        v = arr[:, 2]
        anchor = (tri * np.stack([1 - u, u * (1 - v), u * v], axis=1)[:, :, None]).sum(axis=1)
        ok = (arr[:, 3] < np.minimum(1.0, area * len(ti) * 1.05)) & (area > 1e-10)
        samples.append((anchor[ok], unit(norm[ok]), arr[ok]))
    if not samples:
        return info
    verts = np.concatenate(points)
    polys = np.concatenate(faces)
    info['triangles'] = len(polys)
    bvh = BVHTree.FromPolygons(verts.tolist(), polys.tolist(), all_triangles=True)
    _r2.garment_flurry(s, verts, bvh, w.AXIS, snow_mtl, frame, _round1_trajectory)
    p, n, r = [np.concatenate(x) for x in zip(*samples)]
    t = w.weather(frame)[0]
    age = np.mod(t - 2.8 * r[:, 4] + 0.028, 2.8) - 0.028
    life = 0.3 + 1.48 * r[:, 5]
    stuck = r[:, 6] < 0.46
    speed = w.weather(frame, 24.0 + 14 * r[:, 9])[3]
    _, wind = advect(w.AXIS, p, t, speed, r[:, 10])
    mu = -(unit(wind) * n).sum(axis=1)
    chosen = (mu > 0.1) & (r[:, 7] < mu ** 0.77) & (age < np.where(stuck, life, 0.053)) & (age > -0.01)
    ixs = np.flatnonzero(chosen)
    attachment = []
    shards = []
    for i in ixs:
        q = p[i]
        normal = n[i]
        v = wind[i]
        a = age[i]
        if bvh.ray_cast(Vector(q + normal * 0.00048), Vector(-unit(v)), 1.9)[0] is not None:
            continue
        radius = 0.0014 + 0.00355 * r[i, 8] ** 1.65
        if a < 0:
            b = q + normal * 0.001 + v * a
            along = v * min(-a * 0.9, 0.00145)
            shards.append((b, along, radius * 0.54))
            info['incoming'] += 1
        elif stuck[i]:
            radius *= float(smooth((life[i] - a) / 0.2)) * (0.72 + 0.28 * float(smooth(a / 0.014)))
            if radius < 0.00022:
                continue
            tangent = unit(np.cross(normal, [0.41, -0.21, 0.887]))
            bitangent = np.cross(normal, tangent)
            rot = 6.283 * r[i, 11]
            x = radius * (math.cos(rot) * tangent + math.sin(rot) * bitangent)
            y = radius * (-math.sin(rot) * tangent + math.cos(rot) * bitangent)
            core = q + normal * 0.00052
            attachment.append([core - x, core + y * 0.69, core + x * 0.78, core - y * 0.85, core + normal * radius * 0.75, core - normal * radius * 0.46])
            info['attached'] += 1
        else:
            tangent = v - normal * np.dot(v, normal)
            kick = normal * (2.8 + 5.1 * r[i, 5]) + tangent * 0.13 + np.cross(normal, unit(tangent)) * (r[i, 11] - 0.5) * 6.5
            tau = 0.066
            delta = tau * (1 - math.exp(-a / tau))
            b = q + normal * 0.001 + v * a + (kick - v) * delta
            vel = v + (kick - v) * math.exp(-a / tau)
            if np.dot(b - q, normal) < 0.0003 or bvh.ray_cast(Vector(q + normal * 0.0004), Vector(unit(b - q)), max(0.0, np.linalg.norm(b - q) - 0.0007))[0] is not None:
                continue
            shards.append((b, vel * min(0.00145, a * 0.85), radius * 0.51 * (1 - a / 0.055)))
            info['rebound'] += 1

    def add(name, v, faces, material):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(v.tolist(), [], faces.tolist())
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        s.collection.objects.link(obj)
        mesh.materials.append(material)
        if hasattr(obj.cycles, 'use_motion_blur'):
            obj.cycles.use_motion_blur = False
    if attachment:
        ix = np.array([[a, b, 4] for a, b in [(1, 0), (2, 1), (3, 2), (0, 3)]] + [[a, b, 5] for a, b in [(0, 1), (1, 2), (2, 3), (3, 0)]])
        faces = (6 * np.arange(len(attachment))[:, None, None] + ix).reshape(-1, 3)
        add('迎风面附雪', np.asarray(attachment).reshape(-1, 3), faces, snow_mtl)
    if shards:
        p, a, r = map(np.asarray, zip(*shards))
        v = ribbon(p, a, unit(np.cross(p - eye, a)) * r[:, None])
        faces = (8 * np.arange(len(v))[:, None, None] + np.array([[0, 1, 3, 2], [2, 3, 5, 4], [4, 5, 7, 6]])).reshape(-1, 4)
        add('衣物表面入射与弹散', v.reshape(-1, 3), faces, w._mat(bpy, 0))
    return info

def apply(s, w, ice, explorer, verify):
    f = s.frame_current + s.frame_subframe
    cam = w._cam(s)
    surfaces, obsolete, mtl = fabric(s, explorer)
    retired = list(w._old(s))
    assert len(retired) == len(w._OLD)
    glass = 0.0
    if ice:
        _, rig, _, active = ice.pose(s)
        eye = (np.linalg.inv(np.array(rig.matrix_world)) @ np.array(s.camera.matrix_world))[:3, 3]
        glass = float(np.linalg.norm(active.b['glass'] - eye, axis=1).max())
    geometry, metrics = field(w, f, cam, glass)
    assert np.isfinite(geometry[0]).all()
    w.geometry = lambda frame, camera: geometry
    w.apply(s)
    state = w._state(s)
    state.cloud.visible_transmission = True
    assert w.verify(s)
    metrics.update(old_global=len(retired), old_local=len(obsolete), glass_radius=glass)
    if ice:

        def airflow(frames, bands):
            bands = np.asarray(bands, int)
            speeds = np.array([w.weather(x, w._BASE[b])[3] for x, b in zip(frames, bands)])
            pos = np.stack([np.interp(frames - active.start, np.arange(len(active.b['pos'])), series) for series in active.b['pos'].T], axis=-1)
            return advect(w.AXIS, pos, ((frames - 1) / 30.0)[:, None].reshape(-1), speeds, (bands + 0.5) / 8.0)[1]
        ice.wind = airflow
        previous = ice.dedup

        def checked(result, points):
            v = result['verts'].reshape(-1, 12, 3)
            normals = active.b['normal'][result['face']]
            separation = (v * normals[:, None, :]).sum(axis=2) - active.b['support'][result['face']][:, None]
            metrics['min_glass_gap'] = float(np.min(separation))
            assert metrics['min_glass_gap'] > 0.00029
            return previous(result, points)
        ice.dedup = checked
        metrics['glass_contact'] = ice.apply(s)
        assert metrics['glass_contact']['verified']
        for cb in ice.handlers(s):
            bpy.app.handlers.frame_change_post.remove(cb)
    w._handlers().remove(state)
    for ob in set(retired + obsolete):
        bpy.data.objects.remove(ob, do_unlink=True)
    bpy.context.view_layer.update()
    metrics['contact'] = contact(s, w, f, surfaces, mtl)
    bpy.context.view_layer.update()
    verify()
    return metrics
