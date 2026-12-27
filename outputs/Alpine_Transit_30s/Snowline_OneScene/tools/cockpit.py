"""S02B | 带材质定稿候选，未定稿。只在主控的单层 CPU 队列中调用。

Blender: meta = prepare("S02B")
Host Python after rendering: rgb8, audit = postprocess(rgb8, meta)
The caller owns render, encoding, hashes and publication. This module writes no files.
"""
import ast
import hashlib
import json
import math
from pathlib import Path

ROOT = Path("D:/Snowline-Final-1K-8101583")
HANDOFF = Path("D:/Snowline-Centre-8101583/review/HANDOFF_1K.json")
WIND = Path("D:/Snowline-Wind-8101583")
POSE = Path("D:/Snowline-S02B-8101583/placement.json")
BACKUP = Path("D:/alpine-mega-arch-backup-20261227-023304")
BASE = BACKUP / "outputs/Alpine_Transit_30s"
V5 = BASE / "S01B_Cockpit/V5"
BLEND = V5 / "S01B_05_Patina.blend"
WORK = V5 / "_work"
STORM = WORK / "storm"
F, G, WIDTH, HEIGHT = 234, 474, 1024, 576
PILOT = "P  /  Pilot   /   summit pass"
RIG = "S01B  /  Raptor datum"
PANE = "MX  /  Single piece smoke canopy"
CLIP = "23153c97ee74862c9fa0fb3196512612ff59cf0c76eef83d921257e98550663c"


def _check(ok, message):
    if not ok:
        raise RuntimeError("S02B | " + message)


def _read(path):
    return Path(path).read_text(encoding="utf-8-sig")


def _json(path):
    return json.loads(_read(path))


def _mapping():
    h = _json(HANDOFF)
    scope = h["scope"]
    _check(h["revision"] == "8101583" and scope["per_shot"] == 1
           and scope["requested_size"] == [WIDTH, HEIGHT]
           and scope["limit_bytes_exclusive"] == 1000000, "交接版本或输出规格变化")
    shot, = (q for q in h["shots"] if q["id"] == "S02B")
    cut, = (q for q in _json(h["source"]["main"])["cuts"] if q["shot"] == "S02B")
    _check(shot["range_F_inclusive"] == [1, 360] and cut["frames"] == 360
           and cut["start"] + F == G and cut["metadata"]["r_frame_rate"] == "30/1"
           and cut["sha"] == shot["clip_sha256"] == CLIP
           and Path(shot["reference"]) == WIND / cut["file"], "Wind 与交接镜内范围或参考标识不一致")
    row = _json(WORK / "route.json")[F - 1]
    _check(row["frame"] == F and abs(row["yaw"] - 52.42974113) < 1e-5, "V5 帧号或偏航不符")
    return dict(shot="S02B", F=F, G=G, source=F, fps=30, seconds=(F-1)/30,
                assembly_seconds=(G-1)/30, source_blend=BLEND.as_posix(), handoff=HANDOFF.as_posix(),
                reference_sha256=CLIP, focus=shot["focus"], yaw_deg=row["yaw"],
                range_m=row["range_m"], hero_uv_bottom_left=row["hero"][:2],
                route=str(WORK / "route.json"), shutter=0.0)


def prepare(shot):
    """Open the packed Patina scene at its native V5 key. Never reparent the Raptor."""
    if shot != "S02B":
        raise ValueError("cockpit.prepare accepts only 'S02B'")
    import bpy
    from mathutils import Matrix, Vector
    from bpy_extras.object_utils import world_to_camera_view

    meta = _mapping()
    reg = _json(POSE)
    _check(reg["camera"] == PILOT and reg["airframe"] == RIG, "错误的配准机位")
    _check(bpy.app.background and BLEND.stat().st_size == 121556447, "需要后台 Blender 和已交接的 V5 Patina")
    _check("FINISHED" in bpy.ops.wm.open_mainfile(filepath=str(BLEND), load_ui=False,
                                                 use_scripts=False), "无法打开 Patina")
    s = bpy.context.scene
    r = s.render
    r.filepath = str(ROOT / "stage/S02B.jpg")
    r.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.denoising_use_gpu = False
    r.threads_mode, r.threads = "FIXED", 2
    if hasattr(r, "compositor_device"):
        r.compositor_device = "CPU"
    r.use_sequencer = r.use_compositing = r.use_border = r.use_crop_to_border = False
    r.use_motion_blur = r.film_transparent = False
    r.resolution_x, r.resolution_y, r.resolution_percentage = WIDTH, HEIGHT, 100
    r.pixel_aspect_x = r.pixel_aspect_y = 1.0
    _check((s.frame_start, s.frame_end, r.fps, r.fps_base) == (1, 360, 30, 1.0)
           and all(l.material_override is None for l in s.view_layers), "时间轴或材质覆盖异常")
    cam, rig, pane = (s.objects[k] for k in (PILOT, RIG, PANE))
    s.camera = cam
    s.frame_set(F, subframe=0.0)
    bpy.context.view_layer.update()
    lens = cam.data
    _check(s.camera == cam and cam.parent == rig and pane.parent == rig
           and lens.type == "PERSP" and lens.sensor_fit != "VERTICAL"
           and abs(lens.lens-17.8) < 1e-4 and abs(lens.sensor_width-36) < 1e-4
           and max(abs(lens.shift_x), abs(lens.shift_y)) < 1e-6
           and abs(s.frame_current_final-F) < 1e-5, "相机、舱盖或采样时间偏离原 V5")
    # placement.json stores world-registered poses. Patina still uses cockpit-local coordinates.
    world = Matrix(reg["world_from_cockpit"])
    targets = reg["poses"][F-1]
    errors = {}
    for obj, target in zip((rig, cam), targets):
        registered = world @ obj.matrix_world
        delta = max(abs(registered[i][j]-target[i][j]) for i in range(4) for j in range(4))
        _check(delta < .001, obj.name + " 配准矩阵不符")
        errors[obj.name] = delta
    expected = world.inverted() @ Matrix(targets[1])
    scarf = [o for o in s.objects if "S01 Explorer Scarf" in o.name]
    hero = s.objects["Explorer · 1.75 m"]
    goggles = s.objects["OTS · Panoramic goggles.001"]
    _check(len(scarf) == 3 and all(not o.hide_render for o in [*scarf, goggles, pane, hero])
           and all(s.objects[k].hide_render for k in ("Climber", "Trims", "Structure"))
           and "S01B | Cabin wear amount" in bpy.data.node_groups, "探险者、围巾或舱内材质版本不符")
    _check(any(m and m.name == "Optics  /  clear canopy" and m.node_tree for m in pane.data.materials)
           and lens.dof.use_dof and abs(lens.dof.focus_distance-24) < .01, "舱盖光学或焦点不符")
    center = sum((Vector(v) for v in goggles.bound_box), Vector((0, 0, 0))) / 8
    uv = world_to_camera_view(s, cam, goggles.matrix_world @ center)
    _check(uv.z > 0 and abs(uv.x-.4675) < .012 and abs(uv.y-.6255) < .012, "护目镜投影偏离原侧望")
    meta.update(expected=dict(camera_location=list(expected.translation),
                              rotation_wxyz=list(expected.to_quaternion()), lens_mm=17.8),
                registered_max_abs=errors, goggles_uvz=list(uv), scarf=[o.name for o in scarf],
                focus_m=lens.dof.focus_distance, fstop=lens.dof.aperture_fstop,
                sensor_mm=lens.sensor_width, packed_images=sum(bool(i.packed_file) for i in bpy.data.images),
                material="V5 Patina / R22 Field / optical canopy + combiner / cockpit contact wear",
                lighting=dict(sun=s.objects["Sun"].data.energy, bounce=s.objects["Instrument bounce"].data.energy,
                              world=s.world.name, exposure=s.view_settings.exposure, look=s.view_settings.look),
                explorer="Patina 服装与围巾，探险者望向巨拱。驾驶员使用 V5 原侧望。",
                postprocess=dict(required=True, function="cockpit.postprocess", frame=F,
                                 input="fresh 576x1024 RGB uint8, top-left, display referred",
                                 state="pending", add_other_snow=False))
    return meta


def _functions(env, path, digest, names):
    # The source scripts have top-level media jobs and writes. Never import or run their modules.
    raw = path.read_bytes()
    _check(hashlib.sha256(raw).hexdigest() == digest, f"源算法发生变化 {path}")
    tree = ast.parse(raw.decode("utf-8-sig"), filename=str(path))
    wanted = set(names.split())
    body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in wanted]
    _check(len(body) == len(wanted), f"缺少所需算法 {path}")
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), "exec"), env)


def _weather(np, blur, map_coordinates, zoom, Image, wind_report):
    """Only event parameters and effect fields. No prior image, movie or scene output."""
    env = dict(np=np, math=math, W=1280, H=720, blur=blur, map_coordinates=map_coordinates,
               zoom=zoom, Image=Image, L={"S02B": G-F}, smooth=lambda u: np.clip(u, 0, 1)**2 *
               (3-2*np.clip(u, 0, 1)), maximum=45.83555603027344)
    _functions(env, BACKUP/"work/s01b_v5/storm.py",
               "18e97a0a0e6e4e4dd30947ed7bd0faf525cac890476358759a89bc16f78c8049",
               "surface norm unit project vis events melt slide stamps lines zeros contacts")
    _functions(env, BACKUP/"work/s01b_squall.py",
               "daa406cae851bc3e2101b265aeb6cb2c7ac3c39e841f24b2d13396d36f857702",
               "gust pulse airspeed deflection")
    _functions(env, WIND/"tools/steady.py",
               "72fde37f2ac09d8b289b33b5f806446442896875ccbb40aa517e9637af93bbdd",
               "stream movement deposit field")
    _functions(env, WIND/"tools/cockpit.py",
               "b9dc2c10dcff982453c0928fd6e5396f757c19716230540c43e56625b64b4ec5",
               "fog incoming")
    with np.load(STORM/"canopy.npz", allow_pickle=False) as gl:
        g = gl["pts"].reshape(67, 53, 3)
        env.update(cam=gl["cam"].astype(float), focal=float(gl["lens"])*1280, g=g, xs=g[:, 0, 0])
        att = gl["att"]
    with np.load(STORM/"impacts.npz", allow_pickle=False) as rec:
        keys = "time contact normal tangent uvflow radius lifetime travel seed thaw release featured".split()
        names = "t0 hit nrm tangent uvflow radius life slip seed thaw release featured".split()
        env.update({name: rec[key] for name, key in zip(names, keys)})
    with np.load(BASE/"PV_Flypast_R12/canopy/fields.npz", allow_pickle=False) as rec:
        env.update(x0=rec["x"], v0=rec["v"], strength=rec["strength"], rime=rec["rime"], rsize=rec["rsize"])
    _check(len(env["t0"]) == 15584 and abs(env["focal"]/1280-17.8/36) < 1e-6, "事件或投影不符")
    _check(np.max(np.abs(env["surface"](env["x0"], env["v0"])-env["hit"])) < 1e-5, "接触点脱离舱盖")
    route = _json(WORK/"route.json")
    speed = np.array([row["speed"] for row in route])
    wind = np.array([.741797, -.670625, -.15])  # R22 S01 body_pelting.wind_world
    wind /= np.linalg.norm(wind)
    flow = np.einsum("ni,nij->nj", env["airspeed"](np.arange(1, 361))[:, None]*wind, att)
    env.update(speed=speed, flow=flow-speed[:, None]*[1, 0, 0])
    # Only the short pre-hit streaks need velocities absent from impacts.npz.
    # F234 and the 1.55-frame approach lie wholly in the inherited <=256 event stream.
    with np.load(V5.parent/"V4/_work/storm/canopy.npz", allow_pickle=False) as old:
        v4 = env["events"](old["cam"], np.random.default_rng(220388))
    keep = v4[0] <= 256
    n = int(keep.sum())
    _check(np.array_equal(v4[0][keep], env["t0"][:n])
           and np.allclose(v4[3][keep], env["hit"][:n], rtol=0, atol=1.e-6)
           and env["t0"][n:].min() > F + 1.55, "撞击前速度与 V5 事件不匹配")
    env["velocity"] = v4[6][keep]
    # Wind's integrated, cut-spanning clock. The velocity array is distinct from aircraft speed.
    zero = wind_report["heading_S01"]
    sec = np.arange(-1, 1084)/30
    pulse = sum(np.exp(-.5*((sec-j-k)/.302)**2) for j in (.85, 2.25, 3.75, 5.15) for k in range(0, 37, 6))
    heading = np.deg2rad(zero+.82*np.sin(2.1*sec+.64)+.41*np.cos(3.17*sec-.13))
    pressure = 1+.102*pulse+.028*np.sin(1.27*sec+.4)
    vx, vy = np.cos(heading)*pressure, np.sin(heading)*pressure
    my, mx = np.mgrid[:144, :256].astype("f")*5+2
    c, s = np.cos(np.deg2rad(zero)), np.sin(np.deg2rad(zero))
    env.update(vx=vx, vy=vy, sx=np.cumsum(.5*(vx[1:]+vx[:-1])), sy=np.cumsum(.5*(vy[1:]+vy[:-1])),
               uu=(mx-640)*c+(my-360)*s, vv=(my-360)*c-(mx-640)*s,
               press=np.cumsum(np.r_[np.repeat(31./30, 31), pressure[241:601]*31./30]),
               noise=np.random.default_rng(625834).normal(size=(4, 85, 155)).astype("f"))
    return env, route[F-1]


def postprocess(rgb, meta=None):
    """Host python -B, inside the existing slot. Return (new uint8 RGB, JSON-safe checks)."""
    import numpy as np
    from PIL import Image
    from scipy.ndimage import gaussian_filter as blur, gaussian_filter1d, map_coordinates, zoom

    _mapping()
    if meta is not None:
        _check((meta["shot"], meta["F"], meta["G"]) == ("S02B", F, G)
               and meta["postprocess"]["state"] == "pending", "帧号不符或重复合成")
    original = np.asarray(rgb)
    _check(original.shape == (HEIGHT, WIDTH, 3) and original.dtype == np.uint8, "只接受新渲的 1024×576 RGB8")
    wind = _json(WIND/"review/S02B.json")
    wr = wind["frames"][F-1]
    records = _json(STORM/"storm.json")
    ref = records[F-1]
    _check(wind["sha"] == CLIP and wr["f"] == ref["f"] == F, "风雪清单帧号不符")
    fx, route = _weather(np, blur, map_coordinates, zoom, Image, wind)
    z = np.fromfile(STORM/"masks/Z0234.bin", dtype="<u2").reshape(720, 1280)
    depth = (z & 16383).astype("f")*.001
    visible = depth > 0
    _check(abs(visible.mean()-ref["glass_area"]) < .000011, "风挡面积不符")
    gate = blur(visible.astype("f"), .78)*visible
    gate[(z & 32768) != 0] *= .73
    airgate = gate*((z & 49152) == 0)
    ice, wet, spray, count, flashes = fx["contacts"](F, depth)
    relief = float(fx["deflection"](F))
    height = blur(1-np.exp(-wet*1.65), .58+1.08*relief)
    native_water = int(((height*gate) > .1).sum())
    _check(count == ref["contacts"] == wr["contacts"] == 294 and flashes == wr["bursts"] == 12
           and abs(native_water-wr["water"]) < 10, "V5 撞雪、碎溅或融水复算不符")
    cloud = fx["fog"](F)
    gust = fx["gust"](F)
    bank = 1-.43*relief
    haze = np.clip(.086+.21*cloud+.092*gust-.038*np.arange(720, dtype="f")[:, None]/720, .09, .47)*bank
    mist = 1-(1-haze)*np.exp(-fx["incoming"](F)*(1.29+.41*gust)*bank)
    target = gaussian_filter1d(np.array([.0036*r["cross_pct"]+.0042*r["air_pct"] for r in records]), 3.1)
    snow, info = fx["field"]("S02B", F-1, route, fx["stream"](220301), .355, target[F-1], airgate)
    _check(info["min_dx"] > 0 and abs(info["angle"]-wr["angle"]) < .001, "Wind 雪线方向不符")
    snow *= np.clip(.83+.29*cloud, .77, 1.14)

    # Only computed scalar layers are resampled. Keep every pixel of the new plate at native 1K.
    def layer(a):
        return np.asarray(Image.fromarray(a.astype("f")).resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR))
    # A 1K pixel overlaps exactly 3x3 native samples of the 2.5x Patina depth pass.
    hi = np.fromfile(WORK/"look/masks/Z0234.bin", dtype="<u2").reshape(1440, 2560)
    _check(abs(((hi & 16383) > 0).mean()-.83702) < .00002, "高精度风挡面积不符")
    iy = np.arange(HEIGHT)*5//2
    ix = np.arange(WIDTH)*5//2
    def touches(mask):
        return np.logical_or.reduce([mask[np.ix_(iy+j, ix+i)] for j in range(3) for i in range(3)])
    hud = touches((hi & 32768) != 0)
    solid = touches((hi & 16384) != 0)
    pane = ~touches((hi & 16383) == 0) & ~hud
    air = pane & ~solid
    soft = blur(pane.astype("f"), .62)*pane
    sky = layer(airgate*mist)*air
    sweep = layer(snow)*air
    dry = original.astype("f")
    dry += (np.array([204, 222, 236], "f")-dry)*sky[..., None]
    dry += (np.array([242, 248, 255], "f")-dry)*sweep[..., None]
    # Keep the source-pixel gradient and scale only the ray displacement to the destination gate.
    dy, dx = map(layer, np.gradient(height))
    h = layer(height)
    weight = np.minimum(1, h*6)*soft*(1-.66*relief)
    y, x = np.mgrid[:HEIGHT, :WIDTH].astype("f")
    sy = y+.8*np.clip(dy*34, -5.5, 5.5)*weight
    sx = x+.8*np.clip(dx*34, -5.5, 5.5)*weight
    # Reject a bilinear footprint touching protected pixels or crossing the air/solid boundary.
    m = pane.astype("f")
    def sample(a):
        return map_coordinates(a, [sy, sx], order=1, mode="nearest", prefilter=False)
    safe = (sample(m) >= 1) & (sample(solid.astype("f")) == solid)
    sy[~safe], sx[~safe] = y[~safe], x[~safe]
    result = np.stack([sample(ch) for ch in dry.transpose(2, 0, 1)], axis=2)
    result *= 1-.072*(soft*np.minimum(1, h*1.8))[..., None]
    result += (soft*np.clip((-dy*.81-dx*.57)*355., -73., 83.))[..., None]
    glint = soft*np.clip((-dy*.86+dx*.36)*6.5, 0, 1)**3.2
    result += (np.array([238, 249, 255], "f")-result)*(.65*glint)[..., None]
    coat = soft*layer(-np.expm1(-np.maximum(0, ice*2.6+spray*1.75)))
    result += (np.array([242, 248, 251], "f")-result)*coat[..., None]
    out = np.clip(result+.5, 0, 255).astype("u1")
    out[~pane] = original[~pane]
    changed = np.any(out != original, axis=2)
    audit = dict(state="applied", F=F, G=G, events=len(fx["t0"]), contacts=int(count), bursts=int(flashes),
                 water_px_1280=native_water, water_px_1024=int(((h*soft) > .1).sum()),
                 ice_px_1024=int((coat > .1).sum()), refraction_px=int(((sy != y) | (sx != x)).sum()),
                 hud_leak=int((changed & hud).sum()), protected_leak=int((changed & ~pane).sum()),
                 air_leak=int((((sky > 0) | (sweep > 0)) & ~air).sum()),
                 wind_deg=float(info["angle"]), min_dx_1280=float(info["min_dx"]),
                 changed_before_encoding=int(changed.sum()))
    _check(audit["hud_leak"] == audit["protected_leak"] == audit["air_leak"] == 0
           and min(audit["water_px_1024"], audit["ice_px_1024"], audit["refraction_px"]) > 0,
           "舱盖分区或折射检查失败")
    if meta is not None:
        meta["postprocess"].update(state="applied", audit=audit)
    return out, audit


compose = postprocess
