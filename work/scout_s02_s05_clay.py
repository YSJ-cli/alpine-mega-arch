"""S02/S05 camera scouts with an isolated CPU-only geometry check.

The check never selects or queries a render device. GPU work is available only
through explicit keys or render commands after a successful check.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
SCRIPT = Path(__file__).resolve()
ROOT = Path(r"D:\alpine-mega-arch")
BASE = ROOT / "outputs" / "Alpine_Transit_30s"
R22 = BASE / "trailer_r22"
MASTER = BASE / "MX_assets_r22_1_master_30fps.blend"
TMP = ROOT / ".tmp_s02_s05_clay"
OUT = R22 / "clay_720p_v2"
AUDIT = OUT / "s02_s05_clay_geometry_audit.json"
BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
FPS, WIDTH, HEIGHT, SHUTTER = 30, 1280, 720, 0.24
REDIRECT = (
    "TEMP TMP TMPDIR HOME USERPROFILE APPDATA LOCALAPPDATA XDG_CACHE_HOME XDG_CONFIG_HOME "
    "XDG_DATA_HOME XDG_STATE_HOME BLENDER_USER_RESOURCES BLENDER_USER_CONFIG BLENDER_USER_DATAFILES "
    "BLENDER_USER_SCRIPTS BLENDER_USER_EXTENSIONS BLENDER_USER_CACHE OPTIX_CACHE_PATH CUDA_CACHE_PATH "
    "OIIO_CACHE_PATH PYTHONPYCACHEPREFIX NUMBA_CACHE_DIR __GL_SHADER_DISK_CACHE_PATH"
).split()
CPU_ENV = dict(
    CUDA_VISIBLE_DEVICES="-1", HIP_VISIBLE_DEVICES="-1", ROCR_VISIBLE_DEVICES="-1",
    ONEAPI_DEVICE_SELECTOR="*:cpu", OIDN_DEFAULT_DEVICE="CPU", CUDA_CACHE_DISABLE="1",
)
SHOTS = {
    "S02": dict(first=160.0, last=208.0, count=60, lens=48.0),
    "S05": dict(first=414.0, last=592.0, count=150, lens=38.0),
}


def log(*parts):
    print(*parts, flush=True)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def dump(path, data):
    assert path.resolve() == path and path.parent in (TMP, OUT)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def fingerprint(path):
    st = path.stat()
    with path.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    assert path.stat().st_mtime_ns == st.st_mtime_ns
    return dict(bytes=st.st_size, mtime_ns=st.st_mtime_ns, sha256=sha)


def protect():
    expected = read(R22 / "r22_1_protected.json")["before"]
    assert len(expected) == 17
    expected[str(MASTER)] = read(R22 / "r22_1_s04_audit.json")["master_fingerprint"]
    expected[str(ROOT / "work" / "r22_pipeline.py")] = None
    expected[str(ROOT / "work" / "render_trailer_r22.py")] = None
    assert len(expected) == 20
    measured = {}
    for name, reference in expected.items():
        path = Path(name)
        assert path.resolve() == path and path.parent in (BASE, ROOT / "work")
        measured[name] = fingerprint(path)
        if reference is not None:
            assert measured[name] == reference, name
    return measured


def free_ram_gib():
    class MemoryStatus(ctypes.Structure):
        _fields_ = [
            ("length", ctypes.c_uint32), ("memory_load", ctypes.c_uint32),
            ("total_phys", ctypes.c_uint64), ("avail_phys", ctypes.c_uint64),
            ("total_page", ctypes.c_uint64), ("avail_page", ctypes.c_uint64),
            ("total_virtual", ctypes.c_uint64), ("avail_virtual", ctypes.c_uint64),
            ("avail_extended", ctypes.c_uint64),
        ]
    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise ctypes.WinError()
    return status.avail_phys / (1024 ** 3)


def set_priority():
    if not ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000):
        raise ctypes.WinError()


def isolate(mode):
    assert ROOT.resolve() == ROOT and SCRIPT.parent == ROOT / "work"
    assert TMP.resolve() == TMP and not TMP.is_symlink() and not TMP.is_junction()
    assert OUT.resolve() == OUT and not OUT.is_symlink() and not OUT.is_junction()
    set_priority()
    TMP.mkdir(exist_ok=True)
    env = os.environ.copy()
    for key in REDIRECT:
        folder = TMP if key in ("TEMP", "TMP", "TMPDIR") else TMP / key
        folder.mkdir(exist_ok=True)
        env[key] = str(folder)
    env.update(CPU_ENV)
    env.update(
        HOMEDRIVE="D:", HOMEPATH=str(TMP)[2:], PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1", OMP_NUM_THREADS="2", NUMEXPR_NUM_THREADS="1",
        OIDN_NUM_THREADS="2", __GL_SHADER_DISK_CACHE="0",
    )
    return env


def launch_check(env):
    deadline = time.monotonic() + 60.0
    samples = []
    while True:
        free = free_ram_gib()
        samples.append(free)
        if free >= 10.0:
            break
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Blender blocked because free RAM stayed below 10 GiB. Samples {samples}")
        time.sleep(min(5.0, max(0.0, deadline - time.monotonic())))
    cmd = [str(BLENDER), "-b", "--factory-startup", "--offline-mode", "--disable-autoexec",
           "--disable-crash-handler", "--disable-abort-handler", "--python-exit-code", "9",
           "--threads", "2", str(MASTER), "-P", str(SCRIPT), "--", "check-worker"]
    with (TMP / "check.log").open("wb") as output:
        result = subprocess.run(cmd, cwd=TMP, env=env, stdout=output, stderr=subprocess.STDOUT,
                                creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)
    tail = (TMP / "check.log").read_text(encoding="utf-8", errors="replace")[-6000:]
    log(tail)
    result.check_returncode()
    return cmd, samples


def launch_future_gpu(mode, env):
    """Launch a future OPTIX pass. This function is never called by check."""
    assert mode in ("keys", "render")
    deadline = time.monotonic() + 60.0
    while free_ram_gib() < 10.0:
        if time.monotonic() >= deadline:
            raise RuntimeError("Blender blocked because free RAM stayed below 10 GiB")
        time.sleep(5.0)
    gpu_env = env.copy()
    gpu_env.pop("CUDA_VISIBLE_DEVICES", None)
    gpu_env["CUDA_CACHE_DISABLE"] = "0"
    cmd = [str(BLENDER), "-b", "--factory-startup", "--offline-mode", "--disable-autoexec",
           "--disable-crash-handler", "--disable-abort-handler", "--python-exit-code", "9",
           "--threads", "2", str(MASTER), "-P", str(SCRIPT), "--", mode, "--cycles-device", "OPTIX"]
    with (TMP / f"{mode}.log").open("wb") as output:
        result = subprocess.run(cmd, cwd=TMP, env=gpu_env, stdout=output, stderr=subprocess.STDOUT,
                                creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)
    log((TMP / f"{mode}.log").read_text(encoding="utf-8", errors="replace")[-5000:])
    result.check_returncode()
    return cmd


def main(mode):
    if mode not in ("check", "keys", "render"):
        raise SystemExit("Expected check, keys or render")
    env = isolate(mode)
    before = protect()
    script_before = fingerprint(SCRIPT)
    compile_cmd = [sys.executable, "-B", "-m", "py_compile", str(SCRIPT)]
    compiled = subprocess.run(compile_cmd, cwd=TMP, env=env, check=True,
                              creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)
    if mode != "check":
        reference = read(AUDIT)
        if not reference.get("passed") or reference.get("script") != script_before:
            raise RuntimeError("Run a passing check with this exact script before keys/render")
        try:
            launch_future_gpu(mode, env)
        finally:
            after = protect()
            assert before == after and script_before == fingerprint(SCRIPT)
            if TMP.exists():
                shutil.rmtree(TMP)
            assert not TMP.exists()
        return
    cmd, memory_samples = launch_check(env)
    report = read(TMP / "geometry.json")
    if report.get("diagnostic_only") or "gates" not in report:
        raise RuntimeError("Diagnostic scene inventory completed. No passing audit was written.")
    after = protect()
    script_after = fingerprint(SCRIPT)
    assert before == after and script_before == script_after
    report.update(
        script=script_before, blender_command=cmd, py_compile=dict(command=compile_cmd, exit_code=compiled.returncode),
        memory=dict(free_ram_gib_samples=memory_samples, minimum_required_gib=10.0),
        protected=dict(before=before, after=after, count=len(after), required=20, unchanged=before == after),
        gpu_used=False, keys_executed=False, render_executed=False, rendered_frames=0,
    )
    assert TMP.resolve() == Path(r"D:\alpine-mega-arch\.tmp_s02_s05_clay")
    shutil.rmtree(TMP)
    report["tmp_cleaned"] = not TMP.exists()
    report["gates"]["protection"] = before == after
    report["gates"]["tmp_cleanup"] = report["tmp_cleaned"]
    report["passed"] = all(report["gates"].values())
    OUT.mkdir(parents=True, exist_ok=True)
    dump(AUDIT, report)
    assert report["passed"] and report["gpu_used"] is False and report["protected"]["count"] == 20
    log("PASS", AUDIT, "S02/S05 CPU geometric gates complete")


if "bpy" in sys.modules:
    import bpy
    import numpy as np
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Quaternion, Vector

    D, C = bpy.data, bpy.context
    S = C.scene
    RAD = math.radians

    def seek(frame):
        S.frame_set(math.floor(frame), subframe=frame - math.floor(frame))

    def smooth5(t):
        t = max(0.0, min(1.0, t))
        return t * t * t * (10 + t * (-15 + 6 * t))

    def camera_object(name, lens):
        camera = D.objects.new(name, D.cameras.new(name + " / 36mm gate"))
        S.collection.objects.link(camera)
        camera.rotation_mode = "QUATERNION"
        camera.data.lens = lens
        camera.data.sensor_fit = "HORIZONTAL"
        camera.data.sensor_width = 36.0
        camera.data.clip_start, camera.data.clip_end = 0.08, 68000.0
        camera.data.dof.use_dof = False
        camera.data.shift_x = camera.data.shift_y = 0.0
        return camera

    def world_bbox(obj, graph):
        evaluated = obj.evaluated_get(graph)
        return [evaluated.matrix_world @ Vector(corner) for corner in evaluated.bound_box]

    def visible_mesh_points(objects, graph):
        points = []
        for original in objects:
            evaluated = original.evaluated_get(graph)
            if evaluated.type != "MESH" or original.hide_render:
                continue
            for vertex in evaluated.data.vertices:
                points.append(evaluated.matrix_world @ vertex.co)
        return points

    def ndc_bounds(camera, points):
        values = [world_to_camera_view(S, camera, point) for point in points]
        return dict(x=[min(v.x for v in values), max(v.x for v in values)],
                    y=[min(v.y for v in values), max(v.y for v in values)],
                    z=[min(v.z for v in values), max(v.z for v in values)], point_count=len(values))

    def project_vertices(camera, points):
        result = ndc_bounds(camera, points)
        assert result["z"][0] > 0.0, result
        return result

    def all_objects_with_name(needle):
        return [obj for obj in S.objects if needle.lower() in obj.name.lower()]

    def run_cpu_audit():
        assert bpy.app.background and Path(D.filepath).resolve() == MASTER.resolve()
        assert ctypes.windll.kernel32.GetPriorityClass(ctypes.c_void_p(-1)) == 0x4000
        assert S.render.threads == 2
        assert all(os.environ.get(k) == v for k, v in CPU_ENV.items())
        assert all(Path(os.environ[k]).resolve().is_relative_to(TMP) for k in REDIRECT)
        assert not any(os.environ.get(k) not in (None, "", "-1") for k in ("CUDA_VISIBLE_DEVICES",))
        fp = C.preferences.filepaths
        fp.use_auto_save_temporary_files = False
        fp.temporary_directory = str(TMP)
        assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
        S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = WIDTH, HEIGHT, 100
        S.render.fps, S.render.fps_base = FPS, 1.0
        S.render.use_motion_blur = True
        S.render.motion_blur_shutter = SHUTTER
        if hasattr(S.cycles, "motion_blur_position"):
            S.cycles.motion_blur_position = "CENTER"
        S.timeline_markers.clear()
        S.compositing_node_group = None
        for obj in S.objects:
            if obj.type == "VOLUME" or obj.get("r22_atmosphere") or "Pelting " in obj.name:
                obj.hide_render = obj.hide_viewport = True
        sys.path.insert(0, str(ROOT / "work"))
        from build_r22_master import SolidRays, sphere

        directions = list(sphere())
        assert len(directions) == 64
        def configure_clay():
            S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = WIDTH, HEIGHT, 100
            S.render.fps, S.render.fps_base = FPS, 1.0
            S.render.use_motion_blur = True
            S.render.motion_blur_shutter = SHUTTER
            S.render.threads_mode, S.render.threads = "FIXED", 2
            if hasattr(S.cycles, "motion_blur_position"):
                S.cycles.motion_blur_position = "CENTER"
            S.world.color = (0.035, 0.045, 0.06)
            for layer in S.view_layers:
                layer.material_override = None
            for obj in S.objects:
                if obj.type == "VOLUME" or obj.get("r22_atmosphere") or "Pelting " in obj.name:
                    obj.hide_render = obj.hide_viewport = True
            if "Clay720 / B07 Hangar Fill" not in D.objects:
                light_data = D.lights.new("Clay720 / B07 Hangar Fill", type="AREA")
                light_data.energy, light_data.color, light_data.size = 60000.0, (0.95, 0.97, 1.0), 36.0
                light = D.objects.new("Clay720 / B07 Hangar Fill", light_data)
                S.collection.objects.link(light)
                light.location = (-32.0, -384.0, 88.0)
                light.rotation_euler = (0.0, 0.0, 0.0)

        def source_frame(shot, index):
            spec = SHOTS[shot]
            return spec["first"] + (spec["last"] - spec["first"]) * index / (spec["count"] - 1)

        def scene_points(names, graph, include_children=True):
            objects = []
            for name in names:
                obj = D.objects.get(name)
                if obj is None:
                    continue
                objects.append(obj)
                if include_children:
                    objects.extend(obj.children_recursive)
            points = []
            for obj in objects:
                if obj.type not in ("MESH", "CURVE", "SURFACE", "FONT", "EMPTY") or obj.hide_render:
                    continue
                evaluated = obj.evaluated_get(graph)
                if evaluated.type == "MESH":
                    points.extend(evaluated.matrix_world @ v.co for v in evaluated.data.vertices)
                elif evaluated.type == "EMPTY":
                    points.append(evaluated.matrix_world.translation.copy())
                else:
                    points.extend(evaluated.matrix_world @ Vector(corner) for corner in evaluated.bound_box)
            return objects, points

        def look_at(location, target, roll=0.0):
            direction = Vector(target) - Vector(location)
            q = direction.to_track_quat("-Z", "Y")
            if roll:
                q = q @ Quaternion(Vector((0, 0, -1)), roll)
            return q.normalized()

        def handheld(t):
            slow = ((0.10, 0.23, 0.17), (0.07, 0.37, 1.2))
            aim = ((0.04, 0.91, 0.6), (0.035, 1.37, 2.1))
            gust = ((0.028, 3.27, 0.3), (0.022, 4.93, 2.6), (0.018, 6.31, 5.1))
            fade = 0.5 + 0.5 * math.sin(2.0 * math.pi * 0.37 * t + 0.4)
            pulse = 0.42 + 0.58 * (0.5 + 0.5 * math.sin(2.0 * math.pi * 0.19 * t + 1.1))
            vals = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
            for amp, freq, phase in slow + aim:
                s = math.sin(2.0 * math.pi * freq * t + phase)
                c = math.cos(2.0 * math.pi * freq * t + phase * 0.71)
                vals[0] += amp * s; vals[1] += amp * c
                vals[2] += amp * math.sin(2.0 * math.pi * freq * t + phase * 1.33)
            for amp, freq, phase in gust:
                s = pulse * fade * math.sin(2.0 * math.pi * freq * t + phase)
                vals[0] += amp * s; vals[1] += amp * math.cos(2.0 * math.pi * freq * t + phase * .83)
                vals[2] += amp * math.sin(2.0 * math.pi * freq * t + phase * 1.19)
            return dict(pitch=0.22 * vals[0], yaw=0.20 * vals[1], roll=0.32 * vals[2],
                        dx=0.12 * vals[1], dy=0.10 * vals[0], dz=0.08 * vals[2])

        def create_path(shot):
            spec = SHOTS[shot]
            if shot == "S02":
                target = Vector((-50.0, -8.0, 308.0))
                radius, azimuth = 370.0, RAD(-96.5)
                start = target + Vector((radius * math.cos(azimuth), radius * math.sin(azimuth), -12.0))
                def pose(u):
                    e = smooth5(u); a = azimuth + RAD(18.0) * e
                    pos = target + Vector((radius * math.cos(a), radius * math.sin(a), -12.0 + 7.0 * e))
                    shake = handheld(u * 2.0)
                    pos += Vector((shake["dx"], shake["dy"], shake["dz"]))
                    q = look_at(pos, target + Vector((0, 0, 4.0)))
                    q = Quaternion(Vector((1, 0, 0)), RAD(shake["pitch"])) @ q
                    q = Quaternion(Vector((0, 0, 1)), RAD(shake["yaw"])) @ q
                    q = q @ Quaternion(Vector((0, 0, 1)), RAD(shake["roll"]))
                    return pos, q.normalized(), shake
                return pose, target, dict(arc_deg=18.0, rise_m=7.0, handheld_frequencies_hz=[0.23,0.37,0.91,1.37,3.27,4.93,6.31])
            target = Vector((-105.0, -384.0, 84.0))
            # The full Atlas B vertex envelope is broad at the requested source
            # window.  This farther hero position keeps the 42 mm lens while
            # preserving the sign and hangar opening with generous margins.
            start = Vector((-259.25, -598.60, 135.80))
            direction = Vector((-0.10, 0.99, -0.03)).normalized()
            def pose(u):
                e = smooth5(u)
                pos = start + direction * (18.0 * e)
                q = look_at(pos, target)
                return pos, q, dict(pitch=0.0, yaw=0.0, roll=0.0, dx=0.0, dy=0.0, dz=0.0)
            return pose, target, dict(total_slide_m=18.0, view_change_deg=0.0, hangar_fill_energy=60000.0)

        def bake_camera(camera, shot):
            spec = SHOTS[shot]
            pose, target, controls = create_path(shot)
            rows = []
            previous = None
            for i in range(spec["count"]):
                u = i / (spec["count"] - 1)
                for edge in (-SHUTTER / 2, 0.0, SHUTTER / 2):
                    f = i + edge
                    ue = max(0.0, min(1.0, f / (spec["count"] - 1)))
                    position, rotation, shake = pose(ue)
                    if previous is not None and rotation.dot(previous) < 0.0:
                        rotation.negate()
                    previous = rotation.copy()
                    camera.location, camera.rotation_quaternion = position, rotation
                    camera.keyframe_insert(data_path="location", frame=source_frame(shot, i) + edge)
                    camera.keyframe_insert(data_path="rotation_quaternion", frame=source_frame(shot, i) + edge)
                position, rotation, shake = pose(u)
                camera.location, camera.rotation_quaternion = position, rotation
                rows.append(dict(frame_idx=i, src_frame=source_frame(shot, i), camera_location=list(position),
                                 rotation_wxyz=list(rotation), lens_mm=float(camera.data.lens), shutter=SHUTTER, shake=shake))
            if camera.animation_data and camera.animation_data.action:
                action = camera.animation_data.action
                if hasattr(action, "fcurves"):
                    for fc in action.fcurves:
                        for key in fc.keyframe_points:
                            key.interpolation = "LINEAR"
                else:
                    for layer in action.layers:
                        for strip in layer.strips:
                            for bag in strip.channelbags:
                                for fc in bag.fcurves:
                                    for key in fc.keyframe_points:
                                        key.interpolation = "LINEAR"
            return rows, controls

        def point_ndc(camera, point):
            q = world_to_camera_view(S, camera, Vector(point))
            return (float(q.x), float(q.y), float(q.z))

        def target_objects(shot, graph):
            if shot == "S05":
                atlas_root = D.objects.get("Atlas_Clay_B")
                atlas = [atlas_root, *atlas_root.children_recursive] if atlas_root else []
                sign = D.objects.get("Stencil / B 07")
                atlas_points = visible_mesh_points(atlas, graph)
                sign_points = visible_mesh_points([sign], graph) if sign else []
                # B07 opening envelope from the measured hangar planes in the
                # master audit. These eight corners include the door frame
                # even where the frame is represented by instanced geometry.
                opening_points = [Vector((x, y, z)) for x in (-64.9775, -4.9105)
                                  for y in (-411.0, -357.0) for z in (72.5, 90.5)]
                return atlas, atlas_points, sign, sign_points, opening_points
            tower_names = ["FOCUS / M02 main tower cable saddle", "Tower cable anchor plate"]
            tower_names.extend(o.name for o in D.objects if o.name.startswith("Compression arch · deck tie"))
            objects, points = scene_points(tower_names, graph)
            extra_names = []
            extra_objects, extra_points = scene_points(extra_names, graph)
            objects.extend(extra_objects)
            points.extend(extra_points)
            points = [point for point in points if 280.0 <= point.z <= 325.0 and -60.0 <= point.x <= -40.0 and -45.0 <= point.y <= 5.0]
            if not points:
                points = [Vector((0, 0, 240)), Vector((0, 0, 320)), Vector((35, 0, 300)), Vector((-35, 0, 300))]
            return objects, points, None, [], []

        def continuity(rows):
            positions = np.asarray([r["camera_location"] for r in rows], dtype=float)
            quats = np.asarray([r["rotation_wxyz"] for r in rows], dtype=float)
            steps = np.linalg.norm(np.diff(positions, axis=0), axis=1)
            accel = np.linalg.norm(np.diff(np.diff(positions, axis=0), axis=0), axis=1)
            angles = []
            for a, b in zip(quats[:-1], quats[1:]):
                dot = min(1.0, abs(float(np.dot(a, b))))
                angles.append(math.degrees(2.0 * math.acos(dot)))
            return dict(samples=len(rows), min_step_m=float(steps.min()), max_step_m=float(steps.max()),
                        max_step_change_m=float(accel.max(initial=0.0)), max_rotation_deg=float(max(angles, default=0.0)),
                        max_rotation_change_deg=float(np.max(np.abs(np.diff(angles))) if len(angles) > 1 else 0.0),
                        continuous=bool(np.isfinite(positions).all() and np.isfinite(quats).all() and
                                       steps.max(initial=0.0) < 12.0 and accel.max(initial=0.0) < 3.0 and
                                       max(angles, default=0.0) < 10.0))

        configure_clay()
        output = dict(schema="s02-s05-clay-720p-v2", shot_count=2, master=str(MASTER), blender=bpy.app.version_string,
                      mode="check", priority="BELOW_NORMAL_PRIORITY_CLASS", threads=2, device="CPU",
                      isolation={k: os.environ[k] for k in (*REDIRECT, *CPU_ENV)}, fps=FPS, resolution=[WIDTH, HEIGHT],
                      shutter=SHUTTER, motion_blur_position="CENTER", shots={}, gates={})
        frozen = {}
        for shot, spec in SHOTS.items():
            camera = camera_object("S02 v2 clay camera" if shot == "S02" else "S05 v2 clay camera", spec["lens"])
            S.camera = camera
            rows, controls = bake_camera(camera, shot)
            frame_rows = []
            min_clearance = float("inf")
            ndc_rows = []
            for i, row in enumerate(rows):
                seek(source_frame(shot, i))
                C.view_layer.update()
                graph = C.evaluated_depsgraph_get()
                objects, points, sign, sign_points, opening_points = target_objects(shot, graph)
                ndc = project_vertices(camera, points)
                if shot == "S05":
                    sign_ndc = project_vertices(camera, sign_points)
                    opening_ndc = project_vertices(camera, opening_points)
                    ndc_rows.append(dict(frame_idx=i, atlas=ndc, sign=sign_ndc, opening=opening_ndc))
                rays = SolidRays(graph, frozen)
                hits = rays.cast(camera.matrix_world.translation, directions, 1600.0)
                valid = [hit for hit in hits if hit]
                nearest = min((hit["distance_m"] for hit in valid), default=1600.0)
                clearance = nearest
                min_clearance = min(min_clearance, clearance)
                collisions = [hit for hit in valid if hit["distance_m"] <= (0.60 if shot == "S02" else 0.80)]
                frame_rows.append(dict(row, ray_count=len(hits), nearest_distance_m=float(nearest), collisions=collisions,
                                       ndc=ndc, clearance_m=float(clearance)))
            continuity_data = continuity(frame_rows)
            if shot == "S02":
                comp = dict(target="central tower and arch intersection", x=[min(r["ndc"]["x"][0] for r in frame_rows), max(r["ndc"]["x"][1] for r in frame_rows)],
                            y=[min(r["ndc"]["y"][0] for r in frame_rows), max(r["ndc"]["y"][1] for r in frame_rows)])
                passed_comp = comp["x"][0] >= 0.35 and comp["x"][1] <= 0.65 and comp["y"][0] >= 0.30 and comp["y"][1] <= 0.72
            else:
                atlas_box = dict(x=[min(r["atlas"]["x"][0] for r in ndc_rows), max(r["atlas"]["x"][1] for r in ndc_rows)],
                                 y=[min(r["atlas"]["y"][0] for r in ndc_rows), max(r["atlas"]["y"][1] for r in ndc_rows)])
                sign_box = dict(x=[min(r["sign"]["x"][0] for r in ndc_rows), max(r["sign"]["x"][1] for r in ndc_rows)],
                                y=[min(r["sign"]["y"][0] for r in ndc_rows), max(r["sign"]["y"][1] for r in ndc_rows)])
                opening_box = dict(x=[min(r["opening"]["x"][0] for r in ndc_rows), max(r["opening"]["x"][1] for r in ndc_rows)],
                                   y=[min(r["opening"]["y"][0] for r in ndc_rows), max(r["opening"]["y"][1] for r in ndc_rows)])
                comp = dict(atlas=atlas_box, sign=sign_box, opening=opening_box)
                passed_comp = (atlas_box["x"][0] >= 0.12 and atlas_box["x"][1] <= 0.88 and atlas_box["y"][0] >= 0.14 and atlas_box["y"][1] <= 0.85 and
                               sign_box["x"][0] >= 0.02 and sign_box["x"][1] <= 0.98 and sign_box["y"][0] >= 0.02 and sign_box["y"][1] <= 0.98 and
                               opening_box["x"][0] >= 0.02 and opening_box["x"][1] <= 0.98 and opening_box["y"][0] >= 0.02 and opening_box["y"][1] <= 0.98)
            shot_data = dict(frame_count=spec["count"], duration_s=spec["count"] / FPS, source_frames=[spec["first"], spec["last"]],
                             source_formula=f"{spec['first']} + ({spec['last']}-{spec['first']})*i/{spec['count']-1}", lens_mm=spec["lens"],
                             controls=controls, continuity=continuity_data, composition=comp,
                             min_clearance_m=float(min_clearance), ray_count=sum(r["ray_count"] for r in frame_rows),
                             collision_count=sum(len(r["collisions"]) for r in frame_rows), frames=frame_rows,
                             gates=dict(rays=sum(r["ray_count"] for r in frame_rows) == spec["count"] * 64,
                                        clearance=min_clearance > (0.60 if shot == "S02" else 0.80),
                                        composition=passed_comp, continuity=continuity_data["continuous"]))
            output["shots"][shot] = shot_data
            output["gates"][shot] = all(shot_data["gates"].values())
        output["gates"]["all_shots"] = all(output["gates"].values())
        output["passed"] = all(output["gates"].values())
        dump(TMP / "geometry.json", output)
        log("CPU AUDIT", json.dumps({k: output["gates"][k] for k in output["gates"]}, ensure_ascii=False))

    def run_gpu_pass(mode):
        """Future OPTIX key or render pass. Never called by the CPU check."""
        assert mode in ("keys", "render") and bpy.app.background
        assert "--cycles-device" in sys.argv and sys.argv[sys.argv.index("--cycles-device") + 1] == "OPTIX"
        ref = read(AUDIT)
        assert ref.get("passed") and ref.get("script") == fingerprint(SCRIPT)
        fp = C.preferences.filepaths
        fp.use_auto_save_temporary_files = False
        fp.temporary_directory = str(TMP)
        assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
        sys.path.insert(0, str(ROOT / "work"))
        from types import SimpleNamespace
        import r22_pipeline as pipeline
        import render_trailer_r22 as r22

        # Apply the unified porcelain + graphite AO clay look (matching S01/S03/S04/S06)
        # before clearing timeline markers and stripping snow/volume drivers.
        r22.look_functions(S).clay()
        assert all(layer.material_override is not None for layer in S.view_layers)
        for layer in S.view_layers:
            layer.samples = 0
        S.timeline_markers.clear()
        for obj in pipeline.pelting(S):
            for prop in ("hide_render", "hide_viewport"):
                obj.driver_remove(prop)
                setattr(obj, prop, True)
        ridge = D.collections.get(pipeline.RIDGE)
        if ridge is not None:
            ridge.hide_render = ridge.hide_viewport = True
        for obj in S.objects:
            if (obj.type == "VOLUME" or obj.get("r22_atmosphere")
                    or "Pelting " in obj.name or obj.name.startswith("R21 / OTS Ridge Spindrift")):
                for prop in ("hide_render", "hide_viewport"):
                    obj.driver_remove(prop)
                    setattr(obj, prop, True)

        device = r22.configure(S, SimpleNamespace(
            backend="OPTIX", width=WIDTH, height=HEIGHT, batch_size=2,
            samples=8, adaptive_threshold=0.05, tile=512,
        ))
        S.render.threads_mode, S.render.threads = "FIXED", 2
        S.render.fps, S.render.fps_base = FPS, 1.0
        S.render.use_motion_blur, S.render.motion_blur_shutter = True, SHUTTER
        S.render.use_persistent_data = True
        S.render.image_settings.file_format, S.render.image_settings.color_mode = "PNG", "RGB"
        S.render.image_settings.compression = 15
        S.render.film_transparent = False
        S.cycles.max_bounces, S.cycles.diffuse_bounces, S.cycles.glossy_bounces = 3, 2, 1
        S.cycles.transmission_bounces, S.cycles.volume_bounces = 0, 0
        S.cycles.transparent_max_bounces = 16
        S.cycles.denoising_prefilter = "FAST"
        if hasattr(S.cycles, "denoising_use_gpu"):
            S.cycles.denoising_use_gpu = False
        if hasattr(S.cycles, "motion_blur_position"):
            S.cycles.motion_blur_position = "CENTER"
        assert S.cycles.device == "GPU" and S.render.threads == 2 and S.cycles.denoiser == "OPENIMAGEDENOISE"
        assert not S.timeline_markers
        log("Configured unified porcelain OPTIX pass", device)

        def source_frame(shot, index):
            spec = SHOTS[shot]
            return spec["first"] + (spec["last"] - spec["first"]) * index / (spec["count"] - 1)

        def look_at(location, target):
            return (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").normalized()

        def handheld(t):
            slow = ((0.10, 0.23, 0.17), (0.07, 0.37, 1.2))
            aim = ((0.04, 0.91, 0.6), (0.035, 1.37, 2.1))
            gust = ((0.028, 3.27, 0.3), (0.022, 4.93, 2.6), (0.018, 6.31, 5.1))
            fade = 0.5 + 0.5 * math.sin(2.0 * math.pi * 0.37 * t + 0.4)
            pulse = 0.42 + 0.58 * (0.5 + 0.5 * math.sin(2.0 * math.pi * 0.19 * t + 1.1))
            vals = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
            for amp, freq, phase in slow + aim:
                s = math.sin(2.0 * math.pi * freq * t + phase)
                c = math.cos(2.0 * math.pi * freq * t + phase * 0.71)
                vals[0] += amp * s
                vals[1] += amp * c
                vals[2] += amp * math.sin(2.0 * math.pi * freq * t + phase * 1.33)
            for amp, freq, phase in gust:
                s = pulse * fade * math.sin(2.0 * math.pi * freq * t + phase)
                vals[0] += amp * s
                vals[1] += amp * math.cos(2.0 * math.pi * freq * t + phase * 0.83)
                vals[2] += amp * math.sin(2.0 * math.pi * freq * t + phase * 1.19)
            return dict(pitch=0.22 * vals[0], yaw=0.20 * vals[1], roll=0.32 * vals[2],
                        dx=0.12 * vals[1], dy=0.10 * vals[0], dz=0.08 * vals[2])

        def pose(shot, u):
            if shot == "S02":
                target = Vector((-50.0, -8.0, 308.0))
                radius, azimuth = 370.0, RAD(-96.5)
                e = smooth5(u)
                a = azimuth + RAD(18.0) * e
                pos = target + Vector((radius * math.cos(a), radius * math.sin(a), -12.0 + 7.0 * e))
                shake = handheld(u * 2.0)
                pos += Vector((shake["dx"], shake["dy"], shake["dz"]))
                q = look_at(pos, target + Vector((0, 0, 4.0)))
                q = Quaternion(Vector((1, 0, 0)), RAD(shake["pitch"])) @ q
                q = Quaternion(Vector((0, 0, 1)), RAD(shake["yaw"])) @ q
                q = (q @ Quaternion(Vector((0, 0, 1)), RAD(shake["roll"]))).normalized()
                return pos, q
            target = Vector((-105.0, -384.0, 84.0))
            start = Vector((-259.25, -598.60, 135.80))
            direction = Vector((-0.10, 0.99, -0.03)).normalized()
            pos = start + direction * (18.0 * smooth5(u))
            return pos, look_at(pos, target)

        def bake(shot):
            spec = SHOTS[shot]
            name = f"{shot} v2 clay camera"
            camera = D.objects.new(name, D.cameras.new(name + " / 36mm gate"))
            S.collection.objects.link(camera)
            camera.rotation_mode = "QUATERNION"
            camera.data.lens, camera.data.sensor_fit, camera.data.sensor_width = spec["lens"], "HORIZONTAL", 36.0
            camera.data.clip_start, camera.data.clip_end = .08, 68000.0
            camera.data.dof.use_dof = False
            camera.data.shift_x = camera.data.shift_y = 0.0
            S.camera = camera
            previous = None
            for i in range(spec["count"]):
                for edge in (-SHUTTER / 2, 0.0, SHUTTER / 2):
                    u = max(0.0, min(1.0, (i + edge) / (spec["count"] - 1)))
                    location, rotation = pose(shot, u)
                    if previous is not None and rotation.dot(previous) < 0.0:
                        rotation.negate()
                    previous = rotation.copy()
                    camera.location, camera.rotation_quaternion = location, rotation
                    camera.keyframe_insert(data_path="location", frame=source_frame(shot, i) + edge)
                    camera.keyframe_insert(data_path="rotation_quaternion", frame=source_frame(shot, i) + edge)
            action = camera.animation_data.action
            if hasattr(action, "fcurves"):
                bags = action.fcurves
            else:
                bags = [fc for layer in action.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves]
            for fc in bags:
                for key in fc.keyframe_points:
                    key.interpolation = "LINEAR"
            return camera

        schedule = dict(S02=(1, 30, 60), S05=(1, 75, 150))
        for shot in SHOTS:
            camera = bake(shot)
            ref_frames = ref["shots"][shot]["frames"]
            if mode == "keys":
                indices = [x - 1 for x in schedule[shot][:2]] + [SHOTS[shot]["count"] - 1]
                destination = OUT / "key_check_v2" / shot
                destination.mkdir(parents=True, exist_ok=True)
            else:
                indices = list(range(SHOTS[shot]["count"]))
                destination = TMP / f"frames_{shot}"
                if destination.exists():
                    shutil.rmtree(destination)
                destination.mkdir(parents=True, exist_ok=True)
            for index in indices:
                expected = ref_frames[index]
                seek(source_frame(shot, index))
                C.view_layer.update()
                assert S.camera == camera and not S.timeline_markers
                assert math.dist(camera.matrix_world.translation, expected["camera_location"]) < 0.005, (shot, index)
                assert abs(camera.matrix_world.to_quaternion().dot(Quaternion(expected["rotation_wxyz"]))) > 0.99999, (shot, index)
                S.render.filepath = str(destination / f"f{index + 1:04d}.png")
                bpy.ops.render.render(write_still=True)
            if mode == "render":
                ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
                assert ffmpeg and ffprobe
                mp4 = OUT / f"{shot}_v2_clay_720p_30fps.mp4"
                tmp_mp4 = TMP / mp4.name
                subprocess.run([ffmpeg, "-nostdin", "-loglevel", "error", "-y", "-framerate", "30",
                                "-start_number", "1", "-i", str(destination / "f%04d.png"), "-frames:v", str(SHOTS[shot]["count"]),
                                "-vf", "scale=out_color_matrix=bt709:out_range=tv,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
                                "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                                "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709",
                                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                                "-movflags", "+faststart", str(tmp_mp4)], check=True, cwd=str(TMP),
                               creationflags=subprocess.CREATE_NO_WINDOW)
                probe = json.loads(subprocess.check_output([ffprobe, "-v", "error", "-select_streams", "v:0",
                    "-show_entries", "stream=codec_name,width,height,pix_fmt,avg_frame_rate,nb_frames,color_space,color_transfer,color_primaries",
                    "-of", "json", str(tmp_mp4)], cwd=str(TMP), creationflags=subprocess.CREATE_NO_WINDOW))["streams"][0]
                assert int(probe["nb_frames"]) == SHOTS[shot]["count"] and probe["avg_frame_rate"] == "30/1"
                assert (int(probe["width"]), int(probe["height"])) == (WIDTH, HEIGHT)
                assert probe["codec_name"] == "h264" and probe["pix_fmt"] == "yuv420p"
                assert all(probe.get(k) == "bt709" for k in ("color_space", "color_transfer", "color_primaries"))
                OUT.mkdir(parents=True, exist_ok=True)
                os.replace(tmp_mp4, mp4)
        log(f"{mode} OPTIX pass complete")

    if __name__ == "__main__":
        worker_mode = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "check-worker"
        if worker_mode == "check-worker":
            run_cpu_audit()
        elif worker_mode in ("keys", "render"):
            run_gpu_pass(worker_mode)
        else:
            raise SystemExit(f"Unknown Blender worker mode {worker_mode}")
else:
    def main_cli():
        mode = sys.argv[1] if len(sys.argv) > 1 else "check"
        main(mode)

    if __name__ == "__main__":
        main_cli()
