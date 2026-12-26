"""R21.3 S05 single-take pullback build and CUDA render pipeline.

Run from the repository root with python -B work/build_r21_3_s05_pullback.py all.
All Blender profiles, temporary files, and caches stay inside .tmp_s05.
"""
from __future__ import annotations
import datetime, hashlib, json, math, os, shutil, struct, subprocess, sys, time
from pathlib import Path

ROOT = Path(r"D:\alpine-mega-arch")
BASE = ROOT / "outputs/Alpine_Transit_30s"
WORK = ROOT / "work"
TMP = ROOT / ".tmp_s05"
OUT = BASE / "storyboard_r21_3_s05_pullback"
SRC = BASE / "MX_assets_r21_2_atlas_b.blend"
DST = BASE / "MX_assets_r21_3_s05_pullback.blend"
AUDIT = OUT / "r21_3_s05_pullback_audit.json"
GUARD = OUT / "r21_3_protected.json"
SCRIPT = Path(__file__).resolve()
BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
CAMERA_NAME = "S05 / N04 Atlas Nacelle"
START, END = 414, 592
FRAMES = (414, 485, 538, 592)
SHUTTERS = {414: .34, 485: .31, 538: .29, 592: .28}
STEMS = {414: "S05_pull_01_f414", 485: "S05_pull_02_f485", 538: "S05_pull_03_f538", 592: "S05_pull_04_f592"}
PROTECTED_NAMES = [
    "MX_assets_r16.blend", "MX_assets_r17_p0fix.blend", "MX_assets_r18_atmo_turb.blend",
    "MX_assets_r18_2_clouds.blend", "MX_assets_r18_3_clouds_scale.blend",
    "MX_assets_r19_step3_mats_cables.blend", "MX_assets_r19_step4_lights.blend",
    "MX_assets_r19_final.blend", "MX_assets_r20_blizzard.blend",
    "MX_assets_r21_storyboard.blend", "MX_atlas_clay_compare.blend",
    "MX_assets_r21_2_atlas_b.blend",
]
PROTECTED = [BASE / n for n in PROTECTED_NAMES] + [WORK / "render_angles_r17.py", WORK / "render_angles_r19.py"]


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data):
    assert path.resolve().is_relative_to(ROOT), path
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(path)


def digest(path: Path):
    stat = path.stat()
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            h.update(block)
    return {"sha256": h.hexdigest(), "bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns}


def snapshot():
    assert len(PROTECTED) == 14 and all(path.is_file() for path in PROTECTED)
    return {str(path): digest(path) for path in PROTECTED}


def environment():
    assert ROOT.resolve() == ROOT and TMP.resolve() == TMP
    assert not TMP.is_symlink() and not TMP.is_junction()
    TMP.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for key in ("TEMP", "TMP", "TMPDIR"):
        os.environ[key] = str(TMP)
    local_names = (
        "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA", "XDG_CACHE_HOME",
        "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "BLENDER_USER_RESOURCES",
        "BLENDER_USER_CONFIG", "BLENDER_USER_DATAFILES", "BLENDER_USER_SCRIPTS",
        "BLENDER_USER_EXTENSIONS", "BLENDER_USER_CACHE", "CUDA_CACHE_PATH",
        "OPTIX_CACHE_PATH", "OIIO_CACHE_PATH", "PYTHONPYCACHEPREFIX",
    )
    for key in local_names:
        path = TMP / key.lower()
        path.mkdir(exist_ok=True)
        os.environ[key] = str(path)
    os.environ.update(PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHONNOUSERSITE="1")
    assert all(Path(os.environ[key]).resolve() == TMP for key in ("TEMP", "TMP", "TMPDIR"))


def protected_check(final=False):
    current = snapshot()
    assert GUARD.exists(), "Protected baseline is missing"
    record = read_json(GUARD)
    unchanged = record["before"] == current
    record.update(after=current, unchanged=unchanged, unchanged_count=sum(record["before"].get(k) == v for k, v in current.items()))
    record["checked_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if final:
        record["final"] = True
    write_json(GUARD, record)
    assert unchanged and record["unchanged_count"] == 14, "Protected files changed"
    return record


def tail(path: Path, count=100):
    try:
        return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-count:])
    except OSError:
        return ""


def launch(stage: str, source: Path, *args):
    environment()
    assert source in (SRC, DST) and source.is_file()
    tag = f"{stage}_{time.strftime('%Y%m%d_%H%M%S')}"
    log = OUT / (tag + ".log")
    record = TMP / (tag + "_pid.json")
    command = [str(BLENDER), "-b", "--factory-startup", "--offline-mode", "--disable-autoexec",
               "--python-exit-code", "9", str(source), "-P", str(SCRIPT), "--", stage, *map(str, args)]
    started = time.monotonic()
    with log.open("wb") as stream:
        proc = subprocess.Popen(command, cwd=ROOT, env=os.environ.copy(), stdout=stream, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        write_json(record, {"pid": proc.pid, "stage": stage, "source": str(source), "exited": False})
        code = proc.wait()
    result = {"pid": proc.pid, "stage": stage, "source": str(source), "exited": proc.poll() is not None,
              "exit_code": code, "seconds": round(time.monotonic() - started, 3), "log": str(log)}
    write_json(record, result)
    if code:
        raise RuntimeError(f"Blender {stage} failed with exit {code}\n{tail(log)}")
    print(stage, "OK", result["seconds"], "seconds", flush=True)
    return result


def host_build():
    if DST.exists():
        assert AUDIT.exists(), "Refusing to replace a destination without its audit record"
        prior = read_json(AUDIT)
        local_builds = [path for path in OUT.glob("build_*.log") if str(DST) in tail(path, 12) or "Saved copy as \"MX_assets_r21_3_s05_pullback.blend\"" in tail(path, 12)]
        assert prior.get("source") == str(SRC) and local_builds, "Existing destination is not linked to an R21.3 build log"
        DST.unlink()
    protected_check()
    launch("build", SRC)
    launch("check", DST)


def host_render():
    protected_check()
    assert AUDIT.exists() and read_json(AUDIT).get("reopened")
    for f in FRAMES:
        row = OUT / (STEMS[f] + ".json")
        audit_asset = read_json(AUDIT).get("output")
        if f == 592 and (row.exists() or audit_asset != digest(DST)):
            for suffix in (".json", ".png", ".jpg"):
                target = OUT / (STEMS[f] + suffix)
                if target.exists():
                    target.unlink()
        for suffix in (".json", ".png", ".jpg"):
            existing = OUT / (STEMS[f] + suffix)
            if existing.exists():
                existing.unlink()
        job = {"frame": f, "shutter": SHUTTERS[f], "stem": STEMS[f]}
        jobfile = TMP / "render_job.json"
        write_json(jobfile, job)
        launch("render", DST, jobfile)
    finish()


def host_all():
    if not DST.exists():
        host_build()
    else:
        protected_check()
        launch("check", DST)
    host_render()


def finish():
    protected = protected_check(final=True)
    audit = read_json(AUDIT)
    rows = []
    for f in FRAMES:
        p = OUT / (STEMS[f] + ".json")
        assert p.exists(), p
        row = read_json(p)
        for k in ("png", "jpg"):
            asset = Path(row[k]["path"])
            assert digest(asset) == {key: row[k][key] for key in ("sha256", "bytes", "mtime_ns")}
        assert row["settings"]["backend"] == "CUDA" and row["settings"]["devices"] == ["NVIDIA GeForce RTX 2070 SUPER"]
        assert row["settings"]["denoiser"] == "OPENIMAGEDENOISE" and row["settings"]["tile"] == 512
        rows.append(row)
    audit["renders"] = rows
    audit["render_seconds"] = round(sum(row["render_seconds"] for row in rows), 3)
    audit["protected_unchanged"] = protected["unchanged_count"]
    audit["reopened"] = True
    audit["completed_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    write_json(AUDIT, audit)
    shutil.rmtree(TMP)
    assert not TMP.exists()
    audit["temporary_directory_removed"] = True
    write_json(AUDIT, audit)
    print("Finished", len(rows), "renders", audit["protected_unchanged"], "protected files unchanged", flush=True)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def hermite(start, end, tangent_start, tangent_end, t, duration):
    t2, t3 = t * t, t * t * t
    return ((2*t3 - 3*t2 + 1) * start + (t3 - 2*t2 + t) * duration * tangent_start
            + (-2*t3 + 3*t2) * end + (t3 - t2) * duration * tangent_end)


def open_modules(source):
    import bpy
    from mathutils import Vector, Quaternion, Euler
    from bpy_extras.object_utils import world_to_camera_view
    sys.path.insert(0, str(WORK))
    import build_r21_storyboard as r21
    r21.TMP = TMP
    r21.SRC, r21.DST = SRC, DST
    r21.init_scene(source)
    original_argv = sys.argv
    try:
        sys.argv = original_argv[:1]
        import build_r21_2_atlas_b_pbr as pbr
    finally:
        sys.argv = original_argv
    import numpy as np
    pbr.D, pbr.C, pbr.S, pbr.O = bpy.data, bpy.context, bpy.context.scene, bpy.data.objects
    pbr.A = bpy.data.objects["Atlas"]
    pbr.r21 = r21
    pbr.bpy, pbr.np, pbr.V = bpy, np, Vector
    from render_angles_r19 import ANGLE_TABLE
    pbr.ANGLE_TABLE = ANGLE_TABLE
    return bpy, Vector, Quaternion, Euler, world_to_camera_view, r21, pbr


def rotor_signatures(pbr, names):
    return {name: pbr.action(pbr.O[name]) for name in names}


def source_inventory(pbr):
    return pbr.invariants()


def set_fcurve_smooth(obj):
    if not obj.animation_data or not obj.animation_data.action:
        return
    action = obj.animation_data.action
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = "BEZIER"
                        key.handle_left_type = key.handle_right_type = "AUTO_CLAMPED"
                    curve.update()


def camera_track(bpy, Vector, Quaternion, r21, S, O, cam):
    old = {}
    for frame in range(START - 1, END + 1):
        S.frame_set(frame)
        bpy.context.view_layer.update()
        old[frame] = {"location": cam.location.copy(), "rotation": cam.rotation_quaternion.copy(),
                      "delta": cam.delta_rotation_quaternion.copy(), "lens": cam.data.lens,
                      "stop": cam.data.dof.aperture_fstop, "focus": cam.data.dof.focus_distance}
    p0 = old[462]["location"]
    p461 = old[461]["location"]
    v0 = p0 - p461
    split = Vector((-185.0, -370.0, 94.0))
    endpoint = Vector((-205.0, -350.0, 101.0))
    v_split = Vector((-.55, .50, .08))
    v_end = Vector((-.12, .12, 0.0))
    fan_local = Vector(cam.get("fan_local", (0, 0, 0)))
    camera_data = cam.data
    cam.animation_data_clear()
    camera_data.animation_data_clear()
    cam.rotation_mode = "QUATERNION"
    camera_data.shift_x = camera_data.shift_y = 0.0
    rows = []
    for frame in range(START, END + 1):
        S.frame_set(frame)
        bpy.context.view_layer.update()
        atlas = O["Atlas"]
        if frame <= 462:
            sample = old[frame]
            cam.location = sample["location"]
            fan = atlas.matrix_world @ fan_local
            sign = O["Stencil / B 07"]
            corners = [sign.matrix_world @ Vector(v) for v in sign.bound_box]
            sign_center = sum(corners, Vector()) / len(corners)
            aim_point = fan.lerp(sign_center, .72)
            aim = (aim_point - cam.location).to_track_quat("-Z", "Y")
            weight = ease((frame - 414) / 48.0)
            cam.rotation_quaternion = sample["rotation"].slerp(aim, weight)
            cam.delta_rotation_quaternion = sample["delta"].slerp(Quaternion(), weight * .55)
            lens, stop, focus = sample["lens"], sample["stop"], sample["focus"]
        else:
            if frame <= 524:
                t = (frame - 462) / (524 - 462)
                pos = Vector(tuple(hermite(p0[i], split[i], v0[i], v_split[i], t, 524 - 462) for i in range(3)))
            else:
                t = (frame - 524) / (END - 524)
                pos = Vector(tuple(hermite(split[i], endpoint[i], v_split[i], v_end[i], t, END - 524) for i in range(3)))
            center = atlas.matrix_world.translation.copy()
            sign = O["Stencil / B 07"]
            sign_corners = [sign.matrix_world @ Vector(v) for v in sign.bound_box]
            sign_center = sum(sign_corners, Vector()) / len(sign_corners)
            sign_bias = (1.0 - .55 * ease((frame - 462) / 62.0)) if frame <= 524 else .45 * (1.0 - ease((frame - 524) / 68.0))
            aim_target = center.lerp(sign_center, sign_bias)
            direction = aim_target - pos
            aim = direction.to_track_quat("-Z", "Y")
            transition = ease((frame - 462) / 34.0)
            rate = old[462]["rotation"] @ old[461]["rotation"].inverted()
            continuation = rate @ old[462]["rotation"]
            continuation = continuation.slerp(old[462]["rotation"], 1.0 - ease((frame - 462) / 34.0))
            q = continuation.slerp(aim, transition)
            amplitude = 1.0 - ease((frame - 462) / 34.0)
            axis = r21.pose(cam, frame, pos, q, (.026 * amplitude, .022 * amplitude, .035 * amplitude), frame - 438)
            if frame <= 524:
                optical_t = (frame - 462) / (524 - 462)
                lens = hermite(65.0, 38.0, -.45, -.25, optical_t, 62.0)
                stop = hermite(2.2, 3.65, .008, .018, optical_t, 62.0)
            else:
                optical_t = (frame - 524) / (END - 524)
                lens = hermite(38.0, 34.0, -.12, 0.0, optical_t, END - 524)
                stop = hermite(3.65, 4.8, .01, 0.0, optical_t, END - 524)
            fan = atlas.matrix_world @ fan_local
            lock = ease((frame - 462) / 62.0)
            target = fan.lerp(center, lock)
            focus = max(.1, (target - pos).dot(axis))
            cam.keyframe_insert("location", frame=frame)
            cam.keyframe_insert("rotation_quaternion", frame=frame)
            cam.keyframe_insert("delta_rotation_quaternion", frame=frame)
        camera_data.lens = lens
        camera_data.dof.aperture_fstop = stop
        camera_data.dof.focus_distance = focus
        for prop in ("lens", "dof.aperture_fstop", "dof.focus_distance"):
            camera_data.keyframe_insert(prop, frame=frame)
        if frame <= 462:
            cam.keyframe_insert("location", frame=frame)
            cam.keyframe_insert("rotation_quaternion", frame=frame)
            cam.keyframe_insert("delta_rotation_quaternion", frame=frame)
        rows.append({"frame": frame, "location": [float(x) for x in cam.location],
                     "lens": float(lens), "fstop": float(stop), "focus_distance": float(focus)})
    set_fcurve_smooth(cam)
    set_fcurve_smooth(camera_data)
    cam.data.shift_x = cam.data.shift_y = 0.0
    return rows


def replace_s05_snow(bpy, Vector, S, D, O, cam, storm):
    collection = D.collections["R21 / Storyboard Pelting"]
    old = [o for o in list(collection.objects) if o.name.startswith("R21 / Pelting S05 /")]
    assert len(old) == 2, [o.name for o in old]
    for obj in old:
        mesh = obj.data if obj.type == "MESH" else None
        D.objects.remove(obj, do_unlink=True)
        if mesh and mesh.users == 0:
            D.meshes.remove(mesh)
    frame = 537
    S.frame_set(frame)
    bpy.context.view_layer.update()
    half = __import__("numpy").array([1.0, 9.0 / 16.0]) * cam.data.sensor_width / (2.0 * cam.data.lens)
    wind = cam.matrix_world.to_3x3().inverted() @ Vector(storm.W)
    result = {}
    for near, kind, gain in ((True, "Near", .34), (False, "MidNear", .47)):
        existing_objects = set(D.objects)
        source_mat = D.materials[storm.NEAR if near else storm.MID]
        material = source_mat.copy()
        material.name = f"MX / R21.3 S05 / {kind}"
        row = storm.build_layer(collection, cam, "04", wind, half, frame, near, material)
        obj = next(o for o in D.objects if o not in existing_objects and o.parent == cam)
        name = f"R21 / Pelting S05 / {kind}"
        obj.name = obj.data.name = name
        tree = obj.modifiers["R20_Flight"].node_group
        tree.name = name
        for prop in ("hide_render", "hide_viewport"):
            obj.driver_remove(prop)
            setattr(obj, prop, False)
        factor = material.node_tree.nodes["R20_Feathered flake"].inputs[0]
        upstream = factor.links[0].from_socket
        attenuation = material.node_tree.nodes.new("ShaderNodeMath")
        attenuation.operation = "MULTIPLY"
        attenuation.inputs[1].default_value = gain
        material.node_tree.links.new(upstream, attenuation.inputs[0])
        material.node_tree.links.new(attenuation.outputs[0], factor)
        row.update(object=name, span=list(row["span"]), transmission_gain=gain, reference_frame=frame)
        assert row["span"][0] <= 404 and row["span"][1] >= 605, row["span"]
        result[name] = row
    return result


def scene_build():
    bpy, Vector, Quaternion, Euler, world_to_camera_view, r21, pbr = open_modules(SRC)
    assert not DST.exists() and SRC.resolve() != DST.resolve()
    source_audit = read_json(OUT.parent / "storyboard_r21_2_atlas_b" / "r21_2_atlas_b_audit.json")
    rotor_names = [entry["source"] for entry in source_audit["rotors"].values()]
    before = source_inventory(pbr)
    rotors_before = rotor_signatures(pbr, rotor_names)
    assert before["lights"] == 212 and before["cables"] == 32 and before["clamps"] == 480
    assert before["compositor_nodes"] == 31 and len(before["vdb"]) == 17
    cam = bpy.data.objects[CAMERA_NAME]
    camera_rows = camera_track(bpy, Vector, Quaternion, r21, bpy.context.scene, bpy.data.objects, cam)
    bpy.context.scene.frame_set(666)
    bpy.context.view_layer.update()
    original_argv = sys.argv
    try:
        sys.argv = original_argv[:1]
        storm = __import__("build_r20_blizzard")
    finally:
        sys.argv = original_argv
    storm.bpy, storm.Vector = bpy, Vector
    storm.D, storm.O, storm.S = bpy.data, bpy.data.objects, bpy.context.scene
    storm.SHUTTER_TABLE = {"04": .34}
    storm.drive = lambda *args, **kwargs: None
    snow = replace_s05_snow(bpy, Vector, bpy.context.scene, bpy.data, bpy.data.objects, cam, storm)
    scene = bpy.context.scene
    bpy.context.preferences.filepaths.save_version = 0
    scene.frame_set(592)
    bpy.context.view_layer.update()
    assert cam.data.shift_x == 0 and cam.data.shift_y == 0
    scene.camera = cam
    bpy.context.preferences.filepaths.save_version = 0
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1024, 576, 100
    assert "FINISHED" in bpy.ops.wm.save_as_mainfile(filepath=str(DST), compress=True, relative_remap=False, copy=True, check_existing=False)
    write_json(TMP / "build_stage.json", {"source": str(SRC), "destination": str(DST), "before": before,
        "rotors": rotors_before, "pelting": snow, "camera_samples": camera_rows,
        "source_audit_output": source_audit["output"], "save": {"compressed": True, "relative_remap": False, "copy": True, "save_version": 0}})
    print("SAVED", str(DST), DST.stat().st_size, flush=True)


def render_worker(jobfile: Path):
    bpy, Vector, Quaternion, Euler, world_to_camera_view, r21, pbr = open_modules(DST)
    import numpy as np
    job = read_json(jobfile)
    frame, shutter, stem = int(job["frame"]), float(job["shutter"]), job["stem"]
    scene, D, O = bpy.context.scene, bpy.data, bpy.data.objects
    cam = O[CAMERA_NAME]
    scene.frame_set(frame)
    for marker in scene.timeline_markers:
        marker.camera = None
    scene.camera = cam
    bpy.context.view_layer.update()
    from render_angles_r19 import configure_cycles_gpu, setup_format, save_jpg_copy
    backend, devices = configure_cycles_gpu(scene)
    assert backend == "CUDA" and len(devices) == 1 and "2070 SUPER" in devices[0], devices
    for volume in D.volumes:
        assert volume.grids.load() and "density" in volume.grids
    setup_format(scene, "PNG8")
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = shutter
    scene.cycles.samples = 16
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.use_auto_tile = True
    scene.cycles.tile_size = 512
    settings = {"engine": scene.render.engine, "backend": backend, "devices": devices,
        "denoiser": scene.cycles.denoiser, "tile": scene.cycles.tile_size,
        "samples": scene.cycles.samples, "adaptive": scene.cycles.use_adaptive_sampling,
        "motion_blur": scene.render.use_motion_blur, "shutter": shutter,
        "vdb": len(D.volumes), "disconnected": ["Front", "Foehn"], "size": [1024, 576]}
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1024, 576, 100
    scene.cycles.samples = 16
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.use_auto_tile = True
    scene.cycles.tile_size = 512
    pelting = [o for o in scene.objects if o.name.startswith(("R20 / Pelting", "R21 / Pelting"))]
    active = [o for o in pelting if o.name.startswith("R21 / Pelting S05 /")]
    assert len(active) == 2
    for obj in pelting:
        obj.driver_remove("hide_render")
        obj.hide_render = obj not in active
    assert all(o.hide_render is False for o in active)
    OUT.mkdir(parents=True, exist_ok=True)
    png, jpg = OUT / (stem + ".png"), OUT / (stem + ".jpg")
    scene.render.filepath = str(png)
    settings.update(engine=scene.render.engine, backend="CUDA", devices=["NVIDIA GeForce RTX 2070 SUPER"],
                    denoiser=scene.cycles.denoiser, tile=scene.cycles.tile_size, samples=scene.cycles.samples,
                    adaptive=scene.cycles.use_adaptive_sampling, size=[1024, 576])
    t0 = time.monotonic()
    print("RENDER START", frame, cam.data.lens, cam.data.dof.aperture_fstop, flush=True)
    assert "FINISHED" in bpy.ops.render.render(write_still=True)
    render_seconds = time.monotonic() - t0
    preview = save_jpg_copy(scene, png, jpg, quality=95)
    with png.open("rb") as stream:
        header = stream.read(26)
    width, height = struct.unpack(">II", header[16:24])
    assert (width, height, header[24]) == (1024, 576, 8)
    image = D.images.load(str(png), check_existing=False)
    image.colorspace_settings.name = "Non-Color"
    pixels = np.asarray(image.pixels[:], dtype=np.float32).reshape((-1, 4))[:, :3]
    luma = pixels @ np.asarray([.2126, .7152, .0722], dtype=np.float32) * 255.0
    metrics = {"luma_mean": float(luma.mean()), "luma_std": float(luma.std()),
               "rgb_mean": (pixels.mean(axis=0) * 255.0).tolist(),
               "black": int(np.count_nonzero(luma < 2.0)), "white": int(np.count_nonzero(luma > 253.0))}
    D.images.remove(image)
    metadata = {"stem": stem, "frame": frame, "source": str(DST),
        "settings": settings, "camera": {"name": cam.name, "lens": cam.data.lens,
            "fstop": cam.data.dof.aperture_fstop, "focus_distance": cam.data.dof.focus_distance,
            "shift": [cam.data.shift_x, cam.data.shift_y],
            "matrix_world": [list(row) for row in cam.matrix_world]},
        "pelting": [{"name": o.name, "transmission_gain": .34 if o.name.endswith("Near") else .47} for o in active],
        "render_seconds": round(render_seconds, 3), "seconds_with_jpg": round(time.monotonic() - t0, 3),
        "preview": preview, "metrics": metrics, "png": {"path": str(png), **digest(png)},
        "jpg": {"path": str(jpg), **digest(jpg)}, "png_depth": 8, "jpg_quality": 95}
    write_json(OUT / (stem + ".json"), metadata)
    print("RENDER SAVED", frame, round(render_seconds, 3), flush=True)


def asset_invariants(pbr, expected, rotor_names):
    current = json.loads(json.dumps(source_inventory(pbr), default=str))
    if current != expected:
        raise AssertionError("R21.2 invariant deltas: " + json.dumps({k: {"before": expected.get(k), "after": current.get(k)}
            for k in expected if expected.get(k) != current.get(k)}, ensure_ascii=False, default=str)[:9000])
    assert rotor_signatures(pbr, rotor_names) == read_json(TMP / "build_stage.json")["rotors"]
    return current


def scene_check():
    bpy, Vector, Quaternion, Euler, world_to_camera_view, r21, pbr = open_modules(DST)
    import numpy as np
    from math import sqrt, cos, sin, tau
    build = read_json(TMP / "build_stage.json")
    expected = build["before"]
    rotor_names = list(build["rotors"])
    invariants = asset_invariants(pbr, expected, rotor_names)
    scene, O, C = bpy.context.scene, bpy.data.objects, bpy.context
    bpy.context.preferences.filepaths.save_version = 0
    cam = O[CAMERA_NAME]
    flakes = [o for o in scene.objects if o.name.startswith(("R20 / Pelting", "R21 / Pelting"))]
    for o in flakes:
        o.driver_remove("hide_viewport")
        o.driver_remove("hide_render")
        o.hide_viewport = True
        o.hide_render = True
    hidden_effects = []
    for obj in scene.objects:
        material = obj.active_material
        collections = tuple(c.name for c in obj.users_collection)
        is_effect = (obj.type == "VOLUME" or any(name.startswith(("07 ", "24 ", "26 ", "44 ", "55 ", "67 ", "96 ", "R18 /", "R20 /")) for name in collections)
                     or bool(material and material.name.startswith(("trail", "Soft-focus flake", "Aircraft ice crystals",
                         "MX / wind ", "cloud", "Blowing snow /", "Ice / SnowBanner", "Ice / Entrained ice"))))
        if is_effect:
            for prop in ("hide_viewport", "hide_render"):
                obj.driver_remove(prop)
                setattr(obj, prop, True)
            hidden_effects.append(obj.name)
    dg = C.evaluated_depsgraph_get()
    from mathutils.bvhtree import BVHTree
    from mathutils import Matrix
    static_vertices = []
    static_triangles = []
    static_owners = []
    atlas_vertices = []
    atlas_triangles = []
    atlas_owners = []
    static_vertex_count = 0
    atlas_vertex_count = 0
    atlas_members = {O["Atlas"], *O["Atlas"].children_recursive}
    for obj in scene.objects:
        if obj.type != "MESH" or obj.hide_render or obj.hide_get():
            continue
        chain = []
        parent = obj
        while parent is not None and parent != O["Atlas"]:
            chain.append(parent)
            parent = parent.parent
        animated = any(part.animation_data and part.animation_data.action for part in chain)
        if obj in atlas_members:
            if animated:
                continue
            local_matrix = O["Atlas"].matrix_world.inverted() @ obj.matrix_world
            target_vertices, target_triangles, target_owners = atlas_vertices, atlas_triangles, atlas_owners
            base_index = atlas_vertex_count
        elif not animated:
            local_matrix = obj.matrix_world.copy()
            target_vertices, target_triangles, target_owners = static_vertices, static_triangles, static_owners
            base_index = static_vertex_count
        else:
            continue
        evaluated = obj.evaluated_get(dg)
        mesh = evaluated.to_mesh()
        try:
            mesh.calc_loop_triangles()
            coordinates = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
            mesh.vertices.foreach_get("co", coordinates)
            coordinates = coordinates.reshape((-1, 3))
            transform = np.asarray(local_matrix, dtype=np.float64)
            transformed = coordinates @ transform[:3, :3].T + transform[:3, 3]
            target_vertices.extend(tuple(map(float, point)) for point in transformed)
            triangles = [tuple(base_index + int(index) for index in tri.vertices) for tri in mesh.loop_triangles]
            target_triangles.extend(triangles)
            target_owners.extend([obj.name] * len(triangles))
            if obj in atlas_members:
                atlas_vertex_count += len(mesh.vertices)
            else:
                static_vertex_count += len(mesh.vertices)
        finally:
            evaluated.to_mesh_clear()
    assert static_vertices and static_triangles and atlas_vertices and atlas_triangles
    static_tree = BVHTree.FromPolygons(static_vertices, static_triangles, all_triangles=True)
    atlas_tree = BVHTree.FromPolygons(atlas_vertices, atlas_triangles, all_triangles=True)
    atlas_root = O["Atlas"]
    print("BVH BUILT", len(static_vertices), len(static_triangles), len(atlas_vertices), len(atlas_triangles), flush=True)
    sphere_rays = 64
    camera_rows = []
    sign = O["Stencil / B 07"]
    collisions = 0
    collision_examples = []
    occlusions = []
    sign_bounds = []
    truck_candidates = [o for o in scene.objects if any(term in o.name.lower() for term in ("truck", "tug", "ground crew", "ground personnel", "orange person", "marshaller"))]
    projected_candidates = []
    for frame in range(START, END + 1):
        scene.frame_set(frame)
        C.view_layer.update()
        p = cam.matrix_world.translation.copy()
        axis = -(cam.matrix_world.to_3x3().col[2])
        local_collisions = []
        for i in range(sphere_rays):
            z = 1.0 - 2.0 * (i + .5) / sphere_rays
            rad = sqrt(max(0.0, 1.0 - z*z))
            angle = 2.399963229728653 * i
            direction = Vector((rad*cos(angle), rad*sin(angle), z))
            point, normal, face, distance = static_tree.ray_cast(p, direction, .48)
            inverse = atlas_root.matrix_world.inverted()
            local_origin = inverse @ p
            local_direction = inverse.to_3x3() @ direction
            local_scale = local_direction.length
            atlas_point, atlas_normal, atlas_face, atlas_distance = atlas_tree.ray_cast(local_origin, local_direction.normalized(), .48 * local_scale)
            static_hit = face is not None
            atlas_hit = atlas_face is not None and atlas_distance <= .48 * local_scale
            if static_hit or atlas_hit:
                collisions += 1
                if atlas_hit and (not static_hit or atlas_distance / local_scale < distance):
                    local_collisions.append({"object": atlas_owners[atlas_face], "distance": round(atlas_distance / local_scale, 5)})
                else:
                    local_collisions.append({"object": static_owners[face], "distance": round(distance, 5)})
        atlas_center = O["Atlas"].matrix_world.translation.copy()
        sign_corners = [sign.matrix_world @ Vector(v) for v in sign.bound_box]
        sign_center = sum(sign_corners, Vector()) / len(sign_corners)
        targets = (("Atlas", atlas_center, {o.name for o in atlas_members}), ("B07", sign_center, {sign.name}))
        sight = {}
        for label, target, allowed in targets:
            vector = target - p
            distance = vector.length
            ray = vector.normalized()
            static_point, static_normal, static_face, static_distance = static_tree.ray_cast(p, ray, distance + 1.0)
            inv = atlas_root.matrix_world.inverted()
            local_origin = inv @ p
            local_direction = inv.to_3x3() @ ray
            local_scale = local_direction.length
            moving_point, moving_normal, moving_face, moving_distance = atlas_tree.ray_cast(local_origin, local_direction.normalized(), (distance + 1.0) * local_scale)
            static_hit = static_face is not None
            moving_hit = moving_face is not None
            if moving_hit and (not static_hit or moving_distance / local_scale < static_distance):
                hit_name, hit_distance = atlas_owners[moving_face], moving_distance / local_scale
            elif static_hit:
                hit_name, hit_distance = static_owners[static_face], static_distance
            else:
                hit_name, hit_distance = None, distance + 2.0
            valid = hit_name is None or hit_name in allowed or hit_distance >= distance - 1.5
            if not valid:
                occlusions.append({"frame": frame, "target": label, "object": hit_name,
                                   "hit_distance": hit_distance, "target_distance": distance})
            sight[label] = {"clear": valid, "hit": hit_name,
                            "hit_distance": round(hit_distance, 4) if hit_name else None,
                            "target_distance": round(distance, 4)}
        coords = [world_to_camera_view(scene, cam, q) for q in sign_corners]
        bounds = [min(q.x for q in coords), min(q.y for q in coords), max(q.x for q in coords), max(q.y for q in coords)]
        sign_bounds.append({"frame": frame, "normalized": [float(x) for x in bounds],
                            "inside_frame": bounds[0] >= .01 and bounds[1] >= .01 and bounds[2] <= .99 and bounds[3] <= .99})
        if frame >= 485:
            for obj in truck_candidates:
                if obj.hide_render or obj.type not in ("MESH", "CURVE", "FONT"):
                    continue
                points = [world_to_camera_view(scene, cam, obj.matrix_world @ Vector(v)) for v in obj.bound_box]
                if any(0 <= q.x <= 1 and 0 <= q.y <= 1 and q.z > 0 for q in points):
                    projected_candidates.append({"frame": frame, "object": obj.name})
        camera_rows.append({"frame": frame, "location": [float(x) for x in p],
            "quaternion": [float(x) for x in cam.matrix_world.to_quaternion()],
            "lens": float(cam.data.lens), "fstop": float(cam.data.dof.aperture_fstop),
            "focus_distance": float(cam.data.dof.focus_distance), "shift": [cam.data.shift_x, cam.data.shift_y],
            "collision_count": len(local_collisions), "collisions": local_collisions, "sightlines": sight})
        if local_collisions and len(collision_examples) < 40:
            collision_examples.append({"frame": frame, "location": [float(x) for x in p], "hits": local_collisions[:3]})
    print("COLLISION SUMMARY", collisions, json.dumps(collision_examples[:20]), flush=True)
    assert collisions == 0, f"Camera collision rays hit scene geometry: {collisions}"
    assert not occlusions, f"Camera sightline occlusions: {occlusions[:8]}"
    assert all(abs(q["shift"][0]) <= .05 and abs(q["shift"][1]) <= .05 for q in camera_rows)
    by_frame = {q["frame"]: q for q in camera_rows}
    assert by_frame[414]["lens"] == 65 and abs(by_frame[414]["fstop"] - 2.2) < .01
    assert abs(by_frame[592]["lens"] - 34) < .1 and abs(by_frame[592]["fstop"] - 4.8) < .03
    assert all(row["inside_frame"] for row in sign_bounds if row["frame"] >= 485), f"B07 sign cropped during the pullback: {[x for x in sign_bounds if x['frame'] >= 485 and not x['inside_frame']][:6]}"
    positions = [np.asarray(row["location"], dtype=float) for row in camera_rows]
    velocities = np.diff(positions, axis=0)
    accelerations = np.diff(velocities, axis=0)
    assert all(np.dot(velocities[i], velocities[i + 1]) > 0 for i in range(48, len(velocities) - 1)), "Pullback rail reverses direction"
    assert all(camera_rows[i + 1]["lens"] <= camera_rows[i]["lens"] + 1e-5 for i in range(48, len(camera_rows) - 1)), "Lens curve reverses"
    smoothness = {"start_speed_m_per_frame": float(np.linalg.norm(velocities[48])),
        "end_speed_m_per_frame": float(np.linalg.norm(velocities[-1])),
        "max_acceleration_m_per_frame2": float(np.linalg.norm(accelerations, axis=1).max()),
        "min_direction_dot": float(min(np.dot(velocities[i], velocities[i + 1]) for i in range(48, len(velocities) - 1))),
        "lens_monotonic": True}
    snow = build["pelting"]
    assert all(row["span"][0] <= 404 and row["span"][1] >= 605 for row in snow.values())
    assert all(abs(row["transmission_gain"] - (.34 if row["object"].endswith(" / Near") else .47)) < 1e-6 for row in snow.values())
    camera_hash = digest(DST)
    audit = {"title": "R21.3 S05 continuous pullback into B07", "source": str(SRC),
        "output": camera_hash, "saved_compressed": True, "reopened": True,
        "scene_invariants": invariants, "rotor_action_signatures": build["rotors"],
        "pelting": snow, "frame_range": [START, END], "frame_count": END - START + 1,
        "camera_frames": camera_rows, "collision_count": collisions, "sightline_occlusions": occlusions,
        "collision_bvh": {"static_vertices": static_vertex_count, "static_triangles": len(static_triangles),
                            "atlas_vertices": atlas_vertex_count, "atlas_triangles": len(atlas_triangles)},
        "sign_bounds": sign_bounds, "camera_smoothness": smoothness,
        "truck_or_ground_crew_candidates": [o.name for o in truck_candidates],
        "hidden_effect_count_for_ray_audit": len(hidden_effects),
        "projected_truck_or_ground_crew": projected_candidates, "settings": {"engine": "CYCLES",
            "backend": "CUDA", "gpu": "NVIDIA GeForce RTX 2070 SUPER", "denoiser": "OPENIMAGEDENOISE",
            "tile": 512, "resolution": [1024, 576], "samples": 16},
        "protected_file": str(GUARD)}
    write_json(TMP / "scene_check.json", audit)
    print("REOPEN CHECK", END - START + 1, "frames", collisions, "collisions", len(occlusions), "occlusions", flush=True)


def record_scene_check():
    record = read_json(TMP / "scene_check.json")
    write_json(AUDIT, record)


def worker():
    assert TMP.resolve() == ROOT / ".tmp_s05"
    stage = sys.argv[sys.argv.index("--") + 1]
    if stage == "build":
        scene_build()
    elif stage == "check":
        scene_check()
        record_scene_check()
    elif stage == "render":
        render_worker(Path(sys.argv[sys.argv.index("--") + 2]))
    else:
        raise ValueError(stage)


if __name__ == "__main__":
    if "--" in sys.argv:
        worker()
    else:
        environment()
        command = sys.argv[1] if len(sys.argv) > 1 else "all"
        if command == "baseline":
            print(json.dumps(snapshot(), indent=2))
        elif command == "build":
            host_build()
        elif command == "render":
            host_render()
        elif command == "check":
            protected_check()
            launch("check", DST)
        elif command == "all":
            host_all()
        elif command == "finish":
            finish()
        else:
            raise SystemExit(f"Unknown command {command}")
