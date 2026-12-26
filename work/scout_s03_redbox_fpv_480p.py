"""S03 Red-Box protruding cantilever platform FPV 480p OPTIX clay scout (probe | render, read-only)."""
from collections import Counter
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

ROOT = Path(r"D:\alpine-mega-arch")
TMP = ROOT / ".tmp_s03_redbox_scout"
SCRIPT = Path(__file__).resolve()
BASE = ROOT / "outputs" / "Alpine_Transit_30s"
OUT = BASE / "trailer_r22" / "s03_redbox_fpv_scout"
MASTER = BASE / "MX_assets_r22_1_master_30fps.blend"
RAPTOR = BASE / "MX_f22_raptor_clay.blend"
F22_SHA = "fe951ee562adbec98012a03b4e8c0daa624b0202d3c15e4ce3ec964bde3041a9"
BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
REDIRECT = (
    "TEMP TMP TMPDIR HOME USERPROFILE APPDATA LOCALAPPDATA XDG_CACHE_HOME XDG_CONFIG_HOME "
    "XDG_DATA_HOME XDG_STATE_HOME BLENDER_USER_RESOURCES BLENDER_USER_CONFIG BLENDER_USER_DATAFILES "
    "BLENDER_USER_SCRIPTS BLENDER_USER_EXTENSIONS BLENDER_USER_CACHE OPTIX_CACHE_PATH CUDA_CACHE_PATH "
    "OIIO_CACHE_PATH PYTHONPYCACHEPREFIX NUMBA_CACHE_DIR __GL_SHADER_DISK_CACHE_PATH"
).split()
CPU_ENV = {
    "CUDA_VISIBLE_DEVICES": "-1",
    "HIP_VISIBLE_DEVICES": "-1",
    "ROCR_VISIBLE_DEVICES": "-1",
    "ONEAPI_DEVICE_SELECTOR": "*:cpu",
    "OIDN_DEFAULT_DEVICE": "CPU",
    "CUDA_CACHE_DISABLE": "1",
}
OLD_AIRCRAFT = ("Atlas", "Atlas_Freight", "Kestrel.0", "Kestrel.1", "Kestrel.2", "Pika", "Pika_Service", "Tern")
GEOMETRY = {"MESH", "CURVE", "FONT", "SURFACE"}
RES_W, RES_H = 854, 480
ASPECT = RES_W / RES_H
LENS_MM = 20.0
SENSOR_W = 36.0
# User red box measured on s03_planA_01_panorama.png (M06 @ f680), bottom-up Blender camera space
REDBOX_U = (0.5003, 0.6031)
REDBOX_V = (0.2271, 0.3812)


def log(*args):
    print(*args, flush=True)


def fp(p: Path) -> dict:
    s = p.stat()
    with p.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    return {"sha256": sha, "bytes": s.st_size, "mtime_ns": s.st_mtime_ns}


def protect() -> dict:
    ref = json.loads((BASE / "trailer_r22" / "r22_1_protected.json").read_text(encoding="utf-8-sig"))["before"]
    assert len(ref) == 17
    refs = dict(ref)
    refs[str(MASTER)] = json.loads((BASE / "trailer_r22" / "r22_1_s04_audit.json").read_text(encoding="utf-8-sig"))["master_fingerprint"]
    refs[str(RAPTOR)] = {"sha256": F22_SHA}
    for n in ("r22_pipeline.py", "render_trailer_r22.py"):
        refs[str(ROOT / "work" / n)] = None
    assert len(refs) == 21
    got = {k: fp(Path(k)) for k in refs}
    for k, v in refs.items():
        if v:
            assert all(got[k][x] == v[x] for x in v), (k, v, got[k])
    return got


def free_ram_gib() -> float:
    class Mem(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    m = Mem()
    m.dwLength = ctypes.sizeof(m)
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullAvailPhys / (1024 ** 3)


def png_luma_stats(path: Path) -> dict:
    from PIL import Image
    import numpy as np

    with Image.open(path) as im:
        assert im.size == (RES_W, RES_H), im.size
        arr = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0
    y = arr @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    p10, p50, p95 = np.percentile(y, [10, 50, 95])
    return {
        "width": RES_W,
        "height": RES_H,
        "bytes": path.stat().st_size,
        "luma_mean": round(float(y.mean()), 4),
        "luma_p10": round(float(p10), 4),
        "luma_p50": round(float(p50), 4),
        "luma_p95": round(float(p95), 4),
    }


def host_main(mode: str) -> None:
    assert mode in ("probe", "render"), f"Expected probe or render, got {mode!r}"
    assert ROOT == Path(r"D:\alpine-mega-arch") and SCRIPT.is_file() and BLENDER.is_file()
    assert not TMP.is_symlink() and not TMP.is_junction()
    if TMP.exists():
        shutil.rmtree(TMP)
    before = protect()
    TMP.mkdir(parents=True)
    for k in REDIRECT:
        p = TMP if k in ("TEMP", "TMP", "TMPDIR") else TMP / k
        p.mkdir(parents=True, exist_ok=True)
        os.environ[k] = str(p)
    os.environ.update(
        HOMEDRIVE="D:",
        HOMEPATH=str(TMP)[2:],
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="2",
        OIDN_NUM_THREADS="2",
        __GL_SHADER_DISK_CACHE="0",
    )
    if mode == "probe":
        os.environ.update(CPU_ENV)
    else:
        os.environ["CUDA_CACHE_DISABLE"] = "0"
        os.environ.pop("CUDA_VISIBLE_DEVICES", None)

    deadline = time.monotonic() + 180.0
    while True:
        free = free_ram_gib()
        if free >= 9.0:
            break
        if time.monotonic() > deadline:
            shutil.rmtree(TMP, ignore_errors=True)
            raise RuntimeError(f"free RAM stayed below 9.0 GiB: {free:.2f}")
        time.sleep(5.0)

    log(f"Starting RedBox {mode.upper()} (free RAM {free:.2f} GiB)...")
    flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW
    cmd = [
        str(BLENDER), "-b", "--factory-startup", "--offline-mode", "--disable-autoexec",
        "--disable-crash-handler", "--disable-abort-handler", "--python-exit-code", "9",
        "--threads", "2", str(MASTER), "-P", str(SCRIPT), "--", mode,
    ]
    if mode == "render":
        cmd += ["--cycles-device", "OPTIX"]
    logfile = TMP / "blender.log"
    rc = -1
    report = None
    try:
        with logfile.open("wb") as f:
            proc = subprocess.run(cmd, cwd=TMP, env=os.environ, stdout=f, stderr=subprocess.STDOUT, creationflags=flags)
        rc = proc.returncode
        tail = logfile.read_text(encoding="utf-8", errors="replace")[-16000:] if logfile.exists() else "<no log>"
        log(f"=== BLENDER LOG TAIL (rc={rc}) ===\n{tail}")
        if rc != 0:
            raise RuntimeError(f"Blender failed with exit code {rc}")
        report = json.loads((TMP / "report_partial.json").read_text(encoding="utf-8"))
    finally:
        if TMP.exists():
            shutil.rmtree(TMP)

    tmp_cleaned = not TMP.exists()
    assert tmp_cleaned, f"Failed to remove {TMP}"
    after = protect()
    assert before == after, "Protected baseline changed!"
    log(f"Protected files unchanged: {len(after)}/21 | tmp_cleaned={tmp_cleaned}")

    if mode == "probe":
        log("REDBOX_PROBE_OK", json.dumps({
            "platform": report["platform"],
            "f22_arc": report["f22_arc"],
            "cam1_frustum": report["cameras"][0]["frustum"],
            "cam2_frustum": report["cameras"][1]["frustum"],
            "tmp_cleaned": tmp_cleaned,
            "protected_unchanged": len(after),
        }, ensure_ascii=False))
        return

    images = {}
    for name in ("RedBox_fpv_01_platform_vista.png", "RedBox_fpv_02_f22_arc_pullup.png"):
        p = OUT / name
        assert p.is_file() and p.stat().st_size > 1000, p
        images[name] = {"path": str(p), **png_luma_stats(p)}

    report["images"] = images
    report["free_ram_gib_at_start"] = round(free, 2)
    report["protected"] = {"count": 21, "unchanged": before == after, "before": before, "after": after}
    report["tmp_cleaned"] = tmp_cleaned
    out_json = OUT / "s03_redbox_fpv_scout_report.json"
    OUT.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log("REDBOX_SCOUT_OK", str(out_json), json.dumps(images, ensure_ascii=False))


def worker_main(mode: str) -> None:
    import bpy
    import numpy as np
    from mathutils import Vector as V, Quaternion as Q
    from bpy_extras.object_utils import world_to_camera_view

    sys.path.insert(0, str(ROOT / "work"))
    from build_r22_master import SolidRays, sphere
    from render_angles_r19 import configure_cycles_gpu

    C, D, S = bpy.context, bpy.data, bpy.context.scene
    assert bpy.app.background and Path(D.filepath).resolve() == MASTER.resolve()
    assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP.resolve())
    C.preferences.filepaths.use_auto_save_temporary_files = False
    C.preferences.filepaths.temporary_directory = str(TMP)

    S.timeline_markers.clear()
    S.compositing_node_group = None
    S.render.resolution_x = RES_W
    S.render.resolution_y = RES_H
    S.render.resolution_percentage = 100
    S.render.pixel_aspect_x = S.render.pixel_aspect_y = 1.0

    def hide_obj(obj):
        for k in ("hide_render", "hide_viewport"):
            obj.driver_remove(k)
            setattr(obj, k, True)

    old_objs = {o for name in OLD_AIRCRAFT if name in D.objects for o in (D.objects[name], *D.objects[name].children_recursive)}
    for o in list(S.objects):
        mat = o.active_material
        if (
            o in old_objs
            or o.type in ("VOLUME", "LIGHT")
            or "Pelting " in o.name
            or o.get("r22_atmosphere")
            or o.name.startswith(("R21 / OTS Ridge Spindrift", "Vapour trail", "Crystalline wake", "Kestrel_R18_", "Atlas_R18_"))
            or any(col.name.startswith(("07 ", "24 ", "26 ", "44 ", "55 ", "67 ", "96 ", "R18 /", "R20 /")) for col in o.users_collection)
            or (mat and mat.name.startswith(("trail", "Soft-focus flake", "Aircraft ice crystals", "MX / wind ", "cloud", "Blowing snow /", "Ice / SnowBanner", "Ice / Entrained ice")))
        ):
            hide_obj(o)

    if "R21 / OTS Foreground Ridge" in D.collections:
        ridge = D.collections["R21 / OTS Foreground Ridge"]
        ridge.hide_render = True
        ridge.hide_viewport = True

    # 1. Exact M06 @ f680 unprojection of user's red box
    S.frame_set(680)
    C.view_layer.update()
    cam_m06 = D.objects["M06  /  The crossing"]
    S.camera = cam_m06
    vf = list(cam_m06.data.view_frame(scene=S))
    corners = {}
    for pt in vf:
        key = ("t" if pt.y >= 0.0 else "b") + ("r" if pt.x >= 0.0 else "l")
        corners[key] = pt
    assert set(corners.keys()) == {"bl", "br", "tl", "tr"}, f"Unexpected view_frame signs: {vf}"
    bl, br, tl, tr = corners["bl"], corners["br"], corners["tl"], corners["tr"]
    m06_mw = cam_m06.matrix_world.copy()
    m06_org = m06_mw.translation.copy()
    rays_680 = SolidRays(C.evaluated_depsgraph_get(), {})

    unproj_dirs = []
    u_grid = np.linspace(REDBOX_U[0] + 0.0047, REDBOX_U[1] - 0.0051, 15)
    v_grid = np.linspace(REDBOX_V[0] + 0.0049, REDBOX_V[1] - 0.0062, 15)
    for vv in v_grid:
        for uu in u_grid:
            p_loc = bl.lerp(br, float(uu)).lerp(tl.lerp(tr, float(uu)), float(vv))
            p_w = m06_mw @ p_loc
            unproj_dirs.append((p_w - m06_org).normalized())
    unproj_res = rays_680.cast(m06_org, unproj_dirs, limit=1600.0)
    unproj_hits = []
    for dvec, hit in zip(unproj_dirs, unproj_res):
        if not hit:
            continue
        dist = float(hit["distance_m"])
        hp = m06_org + dvec * dist
        if 50.0 < dist < 1600.0 and 55.0 <= hp.z <= 125.0:
            unproj_hits.append((dist, hp, hit["object"]))
    del rays_680

    assert unproj_hits, "Red-box unprojection produced zero valid hits in dist=(50,1600), Z=[55,125]!"
    obj_counts = Counter(h[2] for h in unproj_hits)
    dists_sorted = sorted(h[0] for h in unproj_hits)
    log(f"M06@f680 unprojected valid hits: {len(unproj_hits)}/225 | dist min/med/max={dists_sorted[0]:.1f}/{dists_sorted[len(dists_sorted)//2]:.1f}/{dists_sorted[-1]:.1f}m")
    log("Top unprojected objects:", json.dumps(obj_counts.most_common(12), ensure_ascii=False))
    # Compute full valid bbox and foreground cluster (within +120m of nearest hit) to report clearly
    xs = [h[1].x for h in unproj_hits]
    ys = [h[1].y for h in unproj_hits]
    zs = [h[1].z for h in unproj_hits]
    full_bbox = {"x": [round(min(xs), 2), round(max(xs), 2)], "y": [round(min(ys), 2), round(max(ys), 2)], "z": [round(min(zs), 2), round(max(zs), 2)]}
    log("Full unprojected hit bbox:", json.dumps(full_bbox))

    # Isolate main nearest red-box cluster if background spans far behind it
    d_first = dists_sorted[0]
    cluster_hits = [h for h in unproj_hits if h[0] <= d_first + 120.0]
    if len(cluster_hits) < 12:
        cluster_hits = unproj_hits
    cx = [h[1].x for h in cluster_hits]
    cy = [h[1].y for h in cluster_hits]
    cz = [h[1].z for h in cluster_hits]
    x_min, x_max = min(cx), max(cx)
    y_min, y_max = min(cy), max(cy)
    z_min, z_max = min(cz), max(cz)
    cluster_bbox = {"x": [round(x_min, 2), round(x_max, 2)], "y": [round(y_min, 2), round(y_max, 2)], "z": [round(z_min, 2), round(z_max, 2)]}
    log(f"Cluster hits ({len(cluster_hits)}, dist<={d_first+120.0:.1f}m) bbox:", json.dumps(cluster_bbox))
    log("Cluster top objects:", json.dumps(Counter(h[2] for h in cluster_hits).most_common(12), ensure_ascii=False))

    # Switch back to f286 for platform scan, rails, and F-22 shot
    S.frame_set(286)
    C.view_layer.update()
    rays = SolidRays(C.evaluated_depsgraph_get(), {})
    dirs64 = list(sphere())

    # Exact local subset of SolidRays covering the entire scan + 125m radius (identical results, much faster)
    sx0 = int(math.floor(x_min - 10.0))
    sx1 = int(math.ceil(x_max + 10.0))
    sy0 = int(math.floor(y_min - 14.0))
    sy1 = int(math.ceil(y_max + 10.0))
    z_cast = z_max + 20.0
    z_lo = max(65.0, z_min - 2.0)
    z_hi = z_max + 6.0

    class LocalRays:
        def __init__(self, base, bmin, bmax):
            self.graph = base.graph
            self.cache = base.cache
            mask = np.flatnonzero((base.hi >= bmin).all(axis=1) & (base.lo <= bmax).all(axis=1))
            self.idx = mask
            self.items = base.items
            self.lo = base.lo[mask]
            self.hi = base.hi[mask]

        def cast(self, origin, directions, limit=120.0):
            from mathutils.bvhtree import BVHTree
            lo, hi = self.lo - origin, self.hi - origin
            subset = np.flatnonzero((lo <= limit).all(axis=1) & (hi >= -limit).all(axis=1))
            lo, hi = lo[subset], hi[subset]
            result = []
            for direction in directions:
                inv = [1.0 / d if abs(d) > 1e-20 else 1e25 for d in direction]
                x, y, z = [(lo[:, i] * k, hi[:, i] * k) if k > 0 else (hi[:, i] * k, lo[:, i] * k) for i, k in enumerate(inv)]
                near = np.maximum(np.maximum(x[0], y[0]), z[0])
                far = np.minimum(np.minimum(x[1], y[1]), z[1])
                candidates = np.flatnonzero((near <= far) & (far >= 0.0) & (near <= limit))
                best = limit
                name = None
                for j in candidates[np.argsort(near[candidates])]:
                    if near[j] > best:
                        break
                    idx = int(self.idx[subset[j]])
                    original, m = self.items[idx]
                    obj = original.evaluated_get(self.graph)
                    if idx not in self.cache:
                        tree = None if obj.type == "MESH" else BVHTree.FromObject(obj, self.graph)
                        self.cache[idx] = m.inverted_safe(), tree
                    inverse, tree = self.cache[idx]
                    local = inverse @ origin
                    ray = inverse.to_3x3() @ direction
                    scale = ray.length
                    if scale == 0.0:
                        continue
                    ray.normalize()
                    if tree is None:
                        hit, pt, _, _ = obj.ray_cast(local, ray, distance=(best + 0.002) * scale, depsgraph=self.graph)
                        distance = (pt - local).length / scale if hit else None
                    else:
                        hit = tree.ray_cast(local, ray, (best + 0.002) * scale)[3]
                        distance = hit / scale if hit is not None else None
                    if distance is not None and distance <= best:
                        best, name = distance, obj.name
                result.append(dict(distance_m=best, object=name) if name else None)
            return result

    local_min = np.array([sx0 - 150.0, sy0 - 150.0, z_lo - 150.0])
    local_max = np.array([sx1 + 150.0, sy1 + 150.0, max(z_cast, z_hi) + 150.0])
    lrays = LocalRays(rays, local_min, local_max)
    log(f"LocalRays subset: {len(lrays.idx)}/{len(rays.items)} boxes")

    def ray_dist(origin: V, direction: V, limit: float, use_local: bool = False) -> float:
        eng = lrays if use_local else rays
        hit = eng.cast(origin, [direction.normalized()], limit=limit)[0]
        return float(hit["distance_m"]) if hit else math.inf

    us_grid = np.linspace(0.05, 0.95, 13)
    vs_grid = np.linspace(0.18, 0.95, 7)

    def frustum_check(cam_loc: V, aim_pt: V, lens_mm: float = LENS_MM):
        rot = (aim_pt - cam_loc).to_track_quat("-Z", "Y").to_matrix()
        fwd = rot @ V((0.0, 0.0, -1.0))
        right = rot @ V((1.0, 0.0, 0.0))
        up = rot @ V((0.0, 1.0, 0.0))
        half_w = (SENSOR_W * 0.5) / lens_mm
        half_h = half_w / ASPECT
        rdirs = []
        meta = []
        for vv in vs_grid:
            sy = (2.0 * float(vv) - 1.0) * half_h
            for uu in us_grid:
                sx = (2.0 * float(uu) - 1.0) * half_w
                rdirs.append((fwd + right * sx + up * sy).normalized())
                meta.append((float(uu), float(vv)))
        hits = lrays.cast(cam_loc, rdirs, limit=120.0)
        upper_lt30 = 0
        lower_lt15 = 0
        upper_min = 120.0
        worst = []
        for (uu, vv), hit in zip(meta, hits):
            d = float(hit["distance_m"]) if hit else 120.0
            if vv >= 0.25:
                if d < upper_min:
                    upper_min = d
                if d < 30.0:
                    upper_lt30 += 1
                    worst.append([round(uu, 2), round(vv, 2), round(d, 2), hit["object"]])
            else:
                if d < 15.0:
                    lower_lt15 += 1
                    worst.append([round(uu, 2), round(vv, 2), round(d, 2), hit["object"]])
        passed = (upper_lt30 == 0 and lower_lt15 <= 2)
        return {
            "passed": passed,
            "upper_hits_lt30": upper_lt30,
            "lower_hits_lt15": lower_lt15,
            "upper_min_dist_m": round(upper_min, 2),
            "worst_hits": worst[:6],
        }

    # 2. Fine 2m downward-ray scan inside the unprojected red-box cluster bbox
    log(f"Scanning 2m grid: X=[{sx0},{sx1}] Y=[{sy0},{sy1}] Z_cast={z_cast:.1f} accept_Z=[{z_lo:.1f},{z_hi:.1f}]")

    sight_targets = (
        ("tower_crown", V((0.0, 0.0, 308.0)), 260.0),
        ("tower_mid", V((0.0, 0.0, 220.0)), 260.0),
        ("south_b07", V((-65.0, -384.0, 90.0)), 260.0),
        ("pullup_sky", V((40.0, -160.0, 240.0)), 260.0),
    )
    overhang_offsets = ((0.0, -3.5), (3.5, 0.0), (3.0, -3.0), (0.0, -5.5), (5.5, 0.0), (4.5, -4.5))
    # Lower the vista aim so the tower crown holds near the upper frame while
    # the Ochre deck lip and its fine rail remain visible as a human-scale
    # anchor in the bottom band.
    aim1_target = V((0.0, -30.0, 160.0))

    raw_hits = 0
    reject_counts = Counter()
    passing = []
    # Pre-filter candidate columns where at least one local box overlaps (x, y)
    for x in range(sx0, sx1 + 1, 2):
        for y in range(sy0, sy1 + 1, 2):
            hit = lrays.cast(V((float(x), float(y), z_cast)), [V((0.0, 0.0, -1.0))], limit=65.0)[0]
            if not hit:
                continue
            hz = z_cast - float(hit["distance_m"])
            if not (z_lo <= hz <= z_hi):
                reject_counts["z_range"] += 1
                continue
            if "Filament" in hit["object"] or "rod10" in hit["object"]:
                reject_counts["fixture"] += 1
                continue
            raw_hits += 1
            top = V((float(x), float(y), hz))
            sky_d = ray_dist(top + V((0.0, 0.0, 0.5)), V((0.0, 0.0, 1.0)), 40.0, use_local=True)
            if sky_d < 35.0:
                reject_counts["overhead"] += 1
                continue
            eye = top + V((0.0, 0.0, 1.65))
            hits64 = lrays.cast(eye, dirs64, limit=25.0)
            min64 = min((float(h["distance_m"]) for h in hits64 if h), default=25.0)
            if min64 < 1.60:
                reject_counts["sphere64"] += 1
                continue
            # Ensure real standable platform footprint (>= 1.5m span around feet within +-0.35m height)
            foot_pts = [top + V((ox, oy, 1.0)) for ox, oy in ((1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0))]
            foot_ok = 0
            for fp_pt in foot_pts:
                fh = lrays.cast(fp_pt, [V((0.0, 0.0, -1.0))], limit=2.0)[0]
                if fh and abs((fp_pt.z - float(fh["distance_m"])) - hz) <= 0.35:
                    foot_ok += 1
            if foot_ok < 2:
                reject_counts["narrow_perch"] += 1
                continue
            # Batched sightlines on full rays
            s_dvecs = [stgt - eye for _, stgt, _ in sight_targets]
            s_reqs = [min(sreq, max(1.0, dv.length - 1.0)) for dv, (_, _, sreq) in zip(s_dvecs, sight_targets)]
            s_hits = rays.cast(eye, [dv.normalized() for dv in s_dvecs], limit=265.0)
            ok_sight = True
            s_dists = {}
            for (sname, _, _), dv, req, sh in zip(sight_targets, s_dvecs, s_reqs, s_hits):
                sd = float(sh["distance_m"]) if sh else 265.0
                s_dists[sname] = round(min(sd, dv.length), 1)
                if sd < req:
                    ok_sight = False
                    break
            if not ok_sight:
                reject_counts["sightline"] += 1
                continue
            aim2_probe = eye + V((140.0, -65.0, 60.0))
            fc1 = frustum_check(eye, aim1_target, LENS_MM)
            if not fc1["passed"]:
                reject_counts["frustum1"] += 1
                continue
            fc2 = frustum_check(eye, aim2_probe, LENS_MM)
            if not fc2["passed"]:
                reject_counts["frustum2"] += 1
                continue
            eye2_try = eye + V((-0.15, 0.10, -0.02))
            fc1b = frustum_check(eye2_try, aim1_target, LENS_MM)
            fc2b = frustum_check(eye2_try, aim2_probe, LENS_MM)
            if not (fc1b["passed"] and fc2b["passed"]):
                reject_counts["frustum_eye2"] += 1
                continue
            drop_m = max(min(ray_dist(top + V((ox, oy, 0.5)), V((0.0, 0.0, -1.0)), 30.0, use_local=True), 30.0) for ox, oy in overhang_offsets)
            upper_min = min(fc1["upper_min_dist_m"], fc2["upper_min_dist_m"])
            score = (-60.0 if drop_m >= 12.0 else 0.0) - 2.5 * hz + 0.4 * y - 0.3 * x - 0.15 * min(upper_min, 120.0)
            passing.append((score, top, hit["object"], eye, min64, drop_m, s_dists, fc1, fc2))

    log(f"Scan hits in Z-band: {raw_hits} | passing all gates: {len(passing)} | rejects: {dict(reject_counts)}")
    if not passing:
        raise RuntimeError(
            f"NO_CLEAR_PLATFORM in unprojected bbox {cluster_bbox} (full={full_bbox}); rejects={dict(reject_counts)}"
        )
    passing.sort(key=lambda item: item[0])
    log("TOP 8 PASSING:", json.dumps([
        {
            "score": round(p[0], 2),
            "top": [round(v, 2) for v in p[1]],
            "obj": p[2],
            "min64": round(p[4], 2),
            "drop_m": round(p[5], 1),
            "fc1_min": p[7]["upper_min_dist_m"],
            "fc2_min": p[8]["upper_min_dist_m"],
        }
        for p in passing[:8]
    ], ensure_ascii=False))

    # Use the adjacent broad Ochre cantilever deck, whose outer edge can hold a
    # fine-scale handrail in the lower image without putting structure in the vista.
    chosen = next((p for p in passing if "Ochre" in p[2] and abs(p[1].x + 296.0) < 0.01 and abs(p[1].y + 136.0) < 0.01), passing[0])
    _, top, top_obj, eye1, min64, drop_m, s_dists, fc1_scan, fc2_scan = chosen
    eye2 = eye1 + V((-0.15, 0.10, -0.02))
    log(f"CHOSEN RedBox top={[round(v, 3) for v in top]} obj={top_obj} min64={min64:.2f} drop_m={drop_m:.1f} sight={s_dists}")

    # 3. Probe real deck lips from `top` in 0.25m steps (stop when vertical drop > 0.35m)
    def probe_lip(origin: V, direction: V, max_d: float = 6.0, step: float = 0.25) -> float:
        last = 0.0
        d = step
        while d <= max_d + 1e-6:
            probe_pt = origin + direction * d + V((0.0, 0.0, 1.0))
            h = rays.cast(probe_pt, [V((0.0, 0.0, -1.0))], limit=2.5)[0]
            if not h:
                break
            hz = probe_pt.z - float(h["distance_m"])
            if abs(hz - origin.z) > 0.35:
                break
            last = d
            d += step
        return last

    d_south = probe_lip(top, V((0.0, -1.0, 0.0)))
    d_east = probe_lip(top, V((1.0, 0.0, 0.0)))
    d_north = probe_lip(top, V((0.0, 1.0, 0.0)))
    d_west = probe_lip(top, V((-1.0, 0.0, 0.0)))
    log(f"Real deck lips (drop<=0.35m) from top: -Y={d_south:.2f} +X={d_east:.2f} +Y={d_north:.2f} -X={d_west:.2f}")

    # Build ultra-slim waist-high L-shaped handrail ONLY on real lips lying 1.2..4.5m from top
    rail_segments = []
    if 1.2 <= d_south <= 4.5:
        ry = top.y - d_south + 0.06
        anchor_s = V((top.x, ry, top.z))
        ext_w = min(4.2, probe_lip(anchor_s, V((-1.0, 0.0, 0.0)), max_d=4.2))
        ext_e = min(d_east if 1.2 <= d_east <= 4.5 else 4.2, probe_lip(anchor_s, V((1.0, 0.0, 0.0)), max_d=4.2))
        if ext_w + ext_e >= 1.2:
            rail_segments.append(("S", V((top.x - ext_w, ry, top.z)), V((top.x + ext_e, ry, top.z))))
    if 1.2 <= d_east <= 4.5:
        rx = top.x + d_east - 0.06
        anchor_e = V((rx, top.y, top.z))
        ext_s = min(d_south if 1.2 <= d_south <= 4.5 else 4.2, probe_lip(anchor_e, V((0.0, -1.0, 0.0)), max_d=4.2))
        ext_n = min(4.2, probe_lip(anchor_e, V((0.0, 1.0, 0.0)), max_d=4.2))
        if ext_s + ext_n >= 1.2:
            rail_segments.append(("E", V((rx, top.y - ext_s, top.z)), V((rx, top.y + ext_n, top.z))))
    log("Slim rail segments:", [(lbl, [round(v, 2) for v in p0], [round(v, 2) for v in p1]) for lbl, p0, p1 in rail_segments])

    # 4. Append 1.0x F-22 Raptor Clay and solve close dramatic circular pull-up arc
    with D.libraries.load(str(RAPTOR), link=False) as (src, dst):
        assert "F22 / Raptor Clay" in src.collections
        dst.collections = ["F22 / Raptor Clay"]
    jet_col = dst.collections[0]
    S.collection.children.link(jet_col)
    jet = D.objects["F22_Raptor_Root"]
    jet.rotation_mode = "QUATERNION"
    jet.scale = (1.0, 1.0, 1.0)
    jet_parts = set(jet.children_recursive)
    C.view_layer.update()

    # Measure exact local F-22 mesh vertices and wingtips at 1.0x scale
    graph = C.evaluated_depsgraph_get()
    all_local_pts = []
    for part in sorted(jet_parts, key=lambda o: o.name):
        if part.type != "MESH":
            continue
        ev = part.evaluated_get(graph)
        me = ev.data
        xyz = np.empty(3 * len(me.vertices), dtype=np.float32)
        me.vertices.foreach_get("co", xyz)
        a = np.asarray(ev.matrix_world, dtype=np.float64)
        wp = xyz.reshape(-1, 3) @ a[:3, :3].T + a[:3, 3]
        all_local_pts.append(wp)
    jet_local_pts = np.vstack(all_local_pts)
    jet_size = np.ptp(jet_local_pts, axis=0)
    assert np.max(np.abs(jet_size - np.array([18.92, 13.56, 5.08]))) < 0.05, jet_size
    # Wingtip anchors from real vertices (left +Y, right -Y trailing edge)
    wing_local_offsets = []
    for side in (1, -1):
        tip_pts = jet_local_pts[side * jet_local_pts[:, 1] > 6.70]
        tip_pt = tip_pts[tip_pts[:, 0].argmin()]
        wing_local_offsets.append(V((float(tip_pt[0]), float(tip_pt[1]), float(tip_pt[2]))))
    # Extremity sample points for clearance check (subsampled + extrema)
    ext_probes = [
        V((0.0, 0.0, 0.0)),
        V((float(jet_local_pts[:, 0].max()), 0.0, 0.0)),
        V((float(jet_local_pts[:, 0].min()), 0.0, 0.0)),
        V((0.0, 0.0, float(jet_local_pts[:, 2].max()))),
        V((0.0, 0.0, float(jet_local_pts[:, 2].min()))),
        *wing_local_offsets,
    ]
    log(f"F-22 1.0x size={[round(float(v), 3) for v in jet_size]} wingtips={[[round(c, 3) for c in w] for w in wing_local_offsets]}")

    horiz = V((0.86, -0.51, 0.0)).normalized()
    up_w = V((0.0, 0.0, 1.0))
    arc_R = 260.0
    outboard = V((0.50, -0.866, 0.0)).normalized()

    def make_cam(name: str, loc: V, target: V, lens_mm: float = LENS_MM):
        cd = D.cameras.new(name + " data")
        cd.lens = lens_mm
        cd.sensor_fit = "HORIZONTAL"
        cd.sensor_width = SENSOR_W
        cd.clip_start = 0.08
        cd.clip_end = 68000.0
        cd.shift_x = cd.shift_y = 0.0
        cd.dof.use_dof = False
        co = D.objects.new(name, cd)
        S.collection.objects.link(co)
        co.location = loc
        co.rotation_mode = "QUATERNION"
        co.rotation_quaternion = (target - loc).to_track_quat("-Z", "Y")
        return co

    def projected_bbox_width(cam_loc: V, aim_pt: V, pts_world: np.ndarray, lens_mm: float = LENS_MM):
        rot = (aim_pt - cam_loc).to_track_quat("-Z", "Y").to_matrix()
        inv_rot = np.asarray(rot.transposed(), dtype=np.float64)
        rel = (pts_world - np.asarray(cam_loc, dtype=np.float64)) @ inv_rot.T
        z_cam = -rel[:, 2]
        assert np.all(z_cam > 0.5), f"Vertex behind camera: min z={z_cam.min()}"
        half_w = (SENSOR_W * 0.5) / lens_mm
        half_h = half_w / ASPECT
        u = 0.5 + 0.5 * (rel[:, 0] / (z_cam * half_w))
        v = 0.5 + 0.5 * (rel[:, 1] / (z_cam * half_h))
        return float(u.max() - u.min()), float(v.max() - v.min()), [float(u.min()), float(u.max())], [float(v.min()), float(v.max())]

    def project_pt(cam_loc: V, aim_pt: V, pt: V, lens_mm: float = LENS_MM):
        rot = (aim_pt - cam_loc).to_track_quat("-Z", "Y").to_matrix()
        rel = rot.transposed() @ (pt - cam_loc)
        zc = -rel.z
        half_w = (SENSOR_W * 0.5) / lens_mm
        half_h = half_w / ASPECT
        u = 0.5 + 0.5 * (rel.x / (zc * half_w))
        v = 0.5 + 0.5 * (rel.y / (zc * half_h))
        return float(u), float(v), float(zc)

    # Search compact close-pass circular pull-up arc in [62m, 95m] with clear >= 12m, width in [12%, 32%]
    best_arc = None
    arc_rejects = Counter()
    for theta_deg in (-26.0, -28.0, -24.0, -30.0, 26.0, 28.0, 24.0, 30.0, 34.0, 36.0, 38.0):
        th_rad = math.radians(theta_deg)
        for dl in (-130.0, -118.0, -106.0, -94.0, -82.0, -70.0, -58.0, -46.0, -34.0, -22.0):
            for sh in (12.0, 20.0, 28.0, 36.0, 44.0, 52.0, 60.0):
                for dz in (-4.0, 0.0, 4.0, 8.0, 14.0):
                    arc_low = eye1 + V((22.0, -34.0, dz)) + horiz * dl + outboard * sh
                    arc_center = arc_low + up_w * arc_R
                    pos = arc_center + arc_R * (math.sin(th_rad) * horiz - math.cos(th_rad) * up_w)
                    tan = (math.cos(th_rad) * horiz + math.sin(th_rad) * up_w).normalized()
                    rng = (pos - eye2).length
                    if not (62.0 <= rng <= 95.0):
                        arc_rejects["range"] += 1
                        continue
                    # Reject aircraft below eye level or behind platform
                    if pos.z <= eye2.z + 10.0:
                        arc_rejects["low_z"] += 1
                        continue
                    # Ensure unobstructed line of sight from eye2 to jet center
                    dv = pos - eye2
                    los_hit = lrays.cast(eye2, [dv.normalized()], limit=dv.length - 1.0)[0]
                    if los_hit:
                        arc_rejects["los"] += 1
                        continue
                    # The imported clay mesh has its visual nose along local
                    # +X.  Use the opposite path tangent so the nose climbs
                    # toward screen upper-right from this camera side.
                    nose_tan = (-tan).normalized()
                    bank_q = (nose_tan.to_track_quat("X", "Z") @ Q(V((1.0, 0.0, 0.0)), math.radians(-32.0))).normalized()
                    rm = np.asarray(bank_q.to_matrix(), dtype=np.float64)
                    # Min env clearance across extremities
                    min_clear = 40.0
                    for lp in ext_probes:
                        wp = pos + bank_q @ lp
                        hits = lrays.cast(wp, dirs64, limit=40.0)
                        valid = [float(h["distance_m"]) for h in hits if h]
                        if valid:
                            min_clear = min(min_clear, min(valid))
                        if min_clear < 12.0:
                            break
                    if min_clear < 12.0:
                        arc_rejects["clear"] += 1
                        continue
                    pts_w = jet_local_pts @ rm.T + np.asarray(pos, dtype=np.float64)
                    # Aim from the opposite side of the tangent.  The model's
                    # local +X is the nose and local -X is the exhaust, so this
                    # camera side makes +tangent project screen-right/up and
                    # the plume trail screen-left/down.
                    for ahead_m in (4.0, 8.0, 12.0):
                        for side_m in (-60.0, -40.0, -20.0, 0.0, 20.0, 40.0, 60.0):
                            for below_m in (8.0, 12.0, 16.0, 20.0):
                                aim2 = pos + nose_tan * ahead_m + outboard * side_m + V((0.0, 0.0, -below_m))
                            cam_fwd = (aim2 - eye2).normalized()
                            cam_right = cam_fwd.cross(up_w).normalized()
                            cam_up = cam_right.cross(cam_fwd).normalized()
                            if nose_tan.dot(cam_right) <= 0.30 or nose_tan.dot(cam_up) <= 0.25:
                                arc_rejects["tangent"] += 1
                                continue
                            cu, cv, cz = project_pt(eye2, aim2, pos, LENS_MM)
                            if not (0.42 <= cu <= 0.68 and 0.50 <= cv <= 0.75):
                                arc_rejects["uv"] += 1
                                continue
                            nose_uv = project_pt(eye2, aim2, pos + nose_tan * 12.0, LENS_MM)
                            tail_uv = project_pt(eye2, aim2, pos - nose_tan * 12.0, LENS_MM)
                            w_frac, h_frac, ub, vb = projected_bbox_width(eye2, aim2, pts_w, LENS_MM)
                            if not (0.12 <= w_frac <= 0.32):
                                arc_rejects["width"] += 1
                                continue
                            fc2 = frustum_check(eye2, aim2, LENS_MM)
                            if not fc2["passed"]:
                                arc_rejects["frustum2"] += 1
                                continue
                            # Prefer range ~74m, high sky v~0.63, crisp width ~0.20, larger clearance
                            arc_score = (
                                abs(rng - 74.0) * 0.4
                                + abs(w_frac - 0.20) * 80.0
                                + abs(cv - 0.63) * 40.0
                                + abs(cu - 0.55) * 20.0
                                + max(0.0, 0.30 - (nose_uv[0] - cu)) * 18.0
                                + max(0.0, 0.25 - (nose_uv[1] - cv)) * 18.0
                                + max(0.0, 0.18 + (tail_uv[0] - cu)) * 12.0
                                + max(0.0, 0.18 + (tail_uv[1] - cv)) * 12.0
                                - min(min_clear, 30.0) * 0.5
                            )
                            if best_arc is None or arc_score < best_arc[0]:
                                best_arc = (
                                    arc_score, theta_deg, arc_low, arc_center, pos, tan, bank_q,
                                    aim2, rng, min_clear, w_frac, h_frac, ub, vb, (cu, cv), fc2,
                                )
                    if best_arc is not None and best_arc[0] < 6.0:
                        break
                if best_arc is not None and best_arc[0] < 6.0:
                    break
            if best_arc is not None and best_arc[0] < 6.0:
                break
        if best_arc is not None and best_arc[0] < 6.0:
            break

    log("Arc search rejects:", dict(arc_rejects))
    assert best_arc is not None, f"Could not place 1.0x F-22 circular pull-up arc meeting range/clearance/width/frustum gates! rejects={dict(arc_rejects)}"
    (
        _, theta_deg, arc_low, arc_center, jet_pos, jet_tan, bank_q,
        aim2, jet_rng, min_clear, w_frac, h_frac, ub, vb, (cu, cv), fc2_final,
    ) = best_arc
    # `jet_tan` is the actual nose direction.  The stored search tangent is
    # the derivative of the path, which points toward the trailing arc.
    jet_tan = (-jet_tan).normalized()
    fc1_final = frustum_check(eye1, aim1_target, LENS_MM)
    assert fc1_final["passed"] and fc2_final["passed"]
    log(
        f"CHOSEN F-22 arc: theta={theta_deg}deg R={arc_R}m range={jet_rng:.2f}m min_clear={min_clear:.2f}m "
        f"center_uv=({cu:.3f},{cv:.3f}) bbox_wh=({w_frac*100:.1f}%,{h_frac*100:.1f}%) "
        f"pos={[round(v, 2) for v in jet_pos]} tan={[round(v, 4) for v in jet_tan]}"
    )

    def arc_pose(theta_rad: float):
        p = arc_center + arc_R * (math.sin(theta_rad) * horiz - math.cos(theta_rad) * up_w)
        tn = (math.cos(theta_rad) * horiz + math.sin(theta_rad) * up_w).normalized()
        return p, tn

    arc_len = 84.0
    th_hero = math.radians(theta_deg)
    tail_pos, _ = arc_pose(th_hero + arc_len / arc_R)

    cam1_probes_raw = {
        "tower_crown": project_pt(eye1, aim1_target, V((0.0, 0.0, 308.0))),
        "tower_mid": project_pt(eye1, aim1_target, V((0.0, 0.0, 220.0))),
        "b07_south": project_pt(eye1, aim1_target, V((-65.0, -384.0, 90.0))),
    }
    cam2_probes_raw = {
        "f22_center": (cu, cv, jet_rng),
        "f22_trail_tail": project_pt(eye2, aim2, tail_pos),
        "tower_crown": project_pt(eye2, aim2, V((0.0, 0.0, 308.0))),
    }
    cam1_probes = {k: [round(x, 3) for x in val[:2]] + [round(val[2], 2)] for k, val in cam1_probes_raw.items()}
    cam2_probes = {k: [round(x, 3) for x in val[:2]] + [round(val[2], 2)] for k, val in cam2_probes_raw.items()}
    cam2_fwd = (aim2 - eye2).normalized()
    cam2_right = cam2_fwd.cross(up_w).normalized()
    cam2_up = cam2_right.cross(cam2_fwd).normalized()
    tangent_screen = {
        "cam_right_dot": round(float(jet_tan.dot(cam2_right)), 4),
        "cam_up_dot": round(float(jet_tan.dot(cam2_up)), 4),
        "passes_required": bool(jet_tan.dot(cam2_right) > 0.30 and jet_tan.dot(cam2_up) > 0.25),
    }
    log("Cam1 frustum:", json.dumps(fc1_final, ensure_ascii=False))
    log("Cam2 frustum:", json.dumps(fc2_final, ensure_ascii=False))
    log("Cam1 NDC:", json.dumps(cam1_probes))
    log("Cam2 NDC:", json.dumps(cam2_probes))

    report = {
        "mode": mode,
        "frame": 286,
        "unprojection_m06_f680": {
            "redbox_u": list(REDBOX_U),
            "redbox_v": list(REDBOX_V),
            "valid_hits": len(unproj_hits),
            "full_bbox_m": full_bbox,
            "cluster_hits": len(cluster_hits),
            "cluster_bbox_m": cluster_bbox,
            "top_objects": Counter(h[2] for h in cluster_hits).most_common(12),
        },
        "platform": {
            "object": top_obj,
            "probed_top_m": [round(float(v), 3) for v in top],
            "canyon_drop_m": round(float(drop_m), 1),
            "lip_distances_m": {"-Y": d_south, "+X": d_east, "+Y": d_north, "-X": d_west},
            "rail_segments_m": [
                {"leg": lbl, "start": [round(v, 3) for v in p0], "end": [round(v, 3) for v in p1]}
                for lbl, p0, p1 in rail_segments
            ],
            "min64_clearance_m": round(float(min64), 2),
            "sightlines_m": s_dists,
            "passing_candidates": len(passing),
        },
        "cameras": [
            {
                "name": "RedBox FPV / 01 vista",
                "position_m": [round(float(v), 3) for v in eye1],
                "target_m": [round(float(v), 3) for v in aim1_target],
                "lens_mm": LENS_MM,
                "eye_height_m": 1.65,
                "frustum": fc1_final,
                "ndc_probes": cam1_probes,
            },
            {
                "name": "RedBox FPV / 02 arc pullup",
                "position_m": [round(float(v), 3) for v in eye2],
                "target_m": [round(float(v), 3) for v in aim2],
                "lens_mm": LENS_MM,
                "frustum": fc2_final,
                "ndc_probes": cam2_probes,
            },
        ],
        "f22_arc": {
            "scale": 1.0,
            "dimensions_m": [round(float(v), 3) for v in jet_size],
            "arc_radius_m": arc_R,
            "arc_low_m": [round(float(v), 3) for v in arc_low],
            "arc_center_m": [round(float(v), 3) for v in arc_center],
            "hero_theta_deg": theta_deg,
            "hero_pos_m": [round(float(v), 3) for v in jet_pos],
            "hero_tan": [round(float(v), 4) for v in jet_tan],
            "trail_length_m": arc_len,
            "range_from_cam2_m": round(float(jet_rng), 2),
            "min_env_clearance_m": round(float(min_clear), 2),
            "projected_bbox_width_frac": round(w_frac, 4),
            "projected_bbox_height_frac": round(h_frac, 4),
            "projected_u_bounds": [round(x, 4) for x in ub],
            "projected_v_bounds": [round(x, 4) for x in vb],
            "screen_tangent": tangent_screen,
            "tail_ndc_topdown": [round(float(cam2_probes["f22_trail_tail"][0]), 3), round(float(1.0 - cam2_probes["f22_trail_tail"][1]), 3)],
        },
    }

    if mode == "probe":
        report["render"] = {"skipped": True, "device": "CPU"}
        (TMP / "report_partial.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return

    # 5. Build clay materials, ultra-slim rail, 1.0x F-22 plumes & 48m wingtip ribbons
    def srgb(rgb):
        return tuple(((v / 255.0 + 0.055) / 1.055) ** 2.4 for v in rgb)

    def make_clay(name: str, rgb, rough: float = 0.55, ao_dist: float = 4.0):
        m = D.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 1
        ao.inputs["Distance"].default_value = ao_dist
        ao.inputs["Color"].default_value = (*rgb, 1.0)
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        b.inputs["Roughness"].default_value = rough
        nt.links.new(ao.outputs[0], b.inputs["Base Color"])
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(b.outputs[0], out.inputs[0])
        return m

    def make_emissive(name: str, rgb, strength: float, alpha_mix: float = 1.0):
        m = D.materials.new(name)
        m.use_nodes = True
        m.cycles.emission_sampling = "NONE"
        nt = m.node_tree
        nt.nodes.clear()
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs[0].default_value = (*rgb, 1.0)
        em.inputs[1].default_value = strength
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        if alpha_mix < 1.0:
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            mix = nt.nodes.new("ShaderNodeMixShader")
            mix.inputs[0].default_value = alpha_mix
            nt.links.new(tr.outputs[0], mix.inputs[1])
            nt.links.new(em.outputs[0], mix.inputs[2])
            nt.links.new(mix.outputs[0], out.inputs[0])
        else:
            nt.links.new(em.outputs[0], out.inputs[0])
        return m

    m_env = make_clay("RB / frost clay", (0.68, 0.71, 0.75))
    m_rail = make_clay("RB / slim steel rail", (0.30, 0.35, 0.42), rough=0.45, ao_dist=1.4)
    m_slate = make_clay("RB / F22 slate", srgb((45, 54, 68)), rough=0.46, ao_dist=3.0)
    m_plume = make_emissive("RB / F22 cyan plume", srgb((102, 184, 255)), 5.8)
    m_vortex = make_emissive("RB / F22 arc vortex", (0.72, 0.90, 1.0), 3.6, alpha_mix=0.62)

    rail_col = D.collections.new("R22.3 / RedBox Edge Rail")
    S.collection.children.link(rail_col)
    rail_objs = []

    def add_tube(name: str, p0: V, p1: V, radius: float, mat, segs: int = 10):
        vec = p1 - p0
        if vec.length < 1e-4:
            return None
        rot = vec.to_track_quat("Z", "Y").to_matrix()
        verts = []
        for end in (p0, p1):
            for i in range(segs):
                a = math.tau * i / segs
                verts.append(tuple(end + rot @ V((math.cos(a) * radius, math.sin(a) * radius, 0.0))))
        faces = [(i, (i + 1) % segs, segs + (i + 1) % segs, segs + i) for i in range(segs)]
        faces.append(tuple(reversed(range(segs))))
        faces.append(tuple(range(segs, 2 * segs)))
        me = D.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.update()
        me.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
        me.materials.append(mat)
        ob = D.objects.new(name, me)
        rail_col.objects.link(ob)
        rail_objs.append(ob)
        return ob

    for label, p_start, p_end in rail_segments:
        span = (p_end - p_start).length
        n_posts = max(2, int(math.ceil(span / 1.5)) + 1)
        for i in range(n_posts):
            bp = p_start.lerp(p_end, i / (n_posts - 1))
            add_tube(f"RB / post {label}", bp, bp + V((0.0, 0.0, 1.00)), 0.013, m_rail)
        add_tube(f"RB / top {label}", p_start + V((0.0, 0.0, 1.00)), p_end + V((0.0, 0.0, 1.00)), 0.013, m_rail)
        add_tube(f"RB / mid {label}", p_start + V((0.0, 0.0, 0.50)), p_end + V((0.0, 0.0, 0.50)), 0.011, m_rail)

    # Override scene materials with frost clay
    rail_set = set(rail_objs)
    skip_env = rail_set | jet_parts
    for o in list(D.objects):
        if o in skip_env or o.type not in GEOMETRY:
            continue
        if not o.material_slots:
            o.data.materials.append(m_env)
        for slot in o.material_slots:
            slot.link = "OBJECT"
            slot.material = m_env

    for part in jet_parts:
        if part.type not in GEOMETRY:
            continue
        if not part.material_slots:
            part.data.materials.append(m_slate)
        for slot in part.material_slots:
            slot.link = "OBJECT"
            slot.material = m_slate

    jet.location = jet_pos
    jet.rotation_quaternion = bank_q
    C.view_layer.update()

    plumes = []
    for side in (-1, 1):
        verts = []
        faces = [(0, 1, 2, 3)]
        for j, (px, wy, hz) in enumerate((
            (-8.96, 0.705, 0.196), (-9.55, 0.662, 0.191), (-11.10, 0.42, 0.134),
            (-12.3, 0.456, 0.138), (-14.8, 0.175, 0.059), (-16.2, 0.018, 0.012),
        )):
            for k, (sy, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
                verts.append((px, side * 0.991 + sy * wy, -0.119 + sz * hz))
                if j:
                    a = j * 4 + k
                    b = j * 4 + (k + 1) % 4
                    faces.append((a - 4, a, b, b - 4))
        faces.append((23, 22, 21, 20))
        me = D.meshes.new(f"RB / F22 plume {side}")
        me.from_pydata(verts, [], faces)
        me.update()
        me.materials.append(m_plume)
        ob = D.objects.new(me.name, me)
        S.collection.objects.link(ob)
        ob.parent = jet
        ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
        plumes.append(ob)

    ribbons = []
    n_seg = 48
    for idx, woff in enumerate(wing_local_offsets):
        world_off = (jet.matrix_world @ woff) - jet_pos
        verts = []
        faces = []
        for k in range(n_seg + 1):
            t = k / n_seg
            # The rear of the jet is on the increasing-theta side of this
            # circular path.  Keep both cold-vortex ribbons behind the exhaust.
            th = th_hero + (t * arc_len) / arc_R
            p, tn = arc_pose(th)
            side_vec = tn.cross(up_w).normalized()
            center_pt = p + world_off * (1.0 - 0.12 * t)
            half_w = 0.10 + 0.36 * t
            verts.append(tuple(center_pt - side_vec * half_w))
            verts.append(tuple(center_pt + side_vec * half_w))
            if k:
                a = (k - 1) * 2
                faces.append((a, a + 1, a + 3, a + 2))
        me = D.meshes.new(f"RB / F22 arc ribbon {idx}")
        me.from_pydata(verts, [], faces)
        me.update()
        me.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
        me.materials.append(m_vortex)
        ob = D.objects.new(me.name, me)
        S.collection.objects.link(ob)
        ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
        ribbons.append(ob)

    jet_group = [jet, *jet_parts, *plumes, *ribbons]
    cam1 = make_cam("RedBox FPV / 01 vista", eye1, aim1_target, LENS_MM)
    cam2 = make_cam("RedBox FPV / 02 arc pullup", eye2, aim2, LENS_MM)
    report["cameras"][0]["quaternion_wxyz"] = [round(float(v), 6) for v in cam1.rotation_quaternion]
    report["cameras"][1]["quaternion_wxyz"] = [round(float(v), 6) for v in cam2.rotation_quaternion]

    backend, devices = configure_cycles_gpu(S, preferred_backend="OPTIX")
    assert backend == "OPTIX" and len(devices) == 1 and "2070 SUPER" in devices[0], (backend, devices)
    r, cy = S.render, S.cycles
    r.threads_mode = "FIXED"
    r.threads = 2
    r.resolution_x, r.resolution_y, r.resolution_percentage = RES_W, RES_H, 100
    r.use_motion_blur = False
    r.use_persistent_data = True
    r.film_transparent = False
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.image_settings.compression = 15
    cy.samples = 8
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.05
    cy.use_auto_tile = True
    cy.tile_size = 512
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.volume_bounces = 3, 2, 1, 0, 0
    cy.transparent_max_bounces = max(8, cy.transparent_max_bounces)
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_use_gpu = False
    cy.denoising_prefilter = "FAST"
    if hasattr(cy, "denoising_quality"):
        cy.denoising_quality = "FAST"
    S.view_settings.view_transform = "AgX"
    S.view_settings.look = "AgX - Medium High Contrast"
    S.view_settings.exposure = 0.22
    S.view_settings.gamma = 1.0
    for vl in S.view_layers:
        vl.material_override = None
        vl.samples = 0

    S.world = D.worlds.new("RedBox cool skylight")
    S.world.use_nodes = True
    bg = next(n for n in S.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.68, 0.79, 0.96, 1.0)
    bg.inputs[1].default_value = 0.72
    sun = D.lights.new("RedBox key sun", "SUN")
    sun.energy = 3.25
    sun.angle = math.radians(7.0)
    sun.color = (1.0, 0.966, 0.90)
    sun_ob = D.objects.new(sun.name, sun)
    S.collection.objects.link(sun_ob)
    sun_ob.rotation_euler = V((0.78, 0.36, -0.88)).to_track_quat("-Z", "Y").to_euler()
    assert sum(o.type == "LIGHT" and not o.hide_render for o in S.objects) == 1

    OUT.mkdir(parents=True, exist_ok=True)
    for o in jet_group:
        o.hide_render = True
    S.camera = cam1
    p1 = OUT / "RedBox_fpv_01_platform_vista.png"
    r.filepath = str(p1)
    t0 = time.monotonic()
    bpy.ops.render.render(write_still=True)
    log(f"Rendered {p1.name} in {time.monotonic() - t0:.2f}s ({p1.stat().st_size} B)")

    for o in jet_group:
        o.hide_render = False
    S.camera = cam2
    p2 = OUT / "RedBox_fpv_02_f22_arc_pullup.png"
    r.filepath = str(p2)
    t1 = time.monotonic()
    bpy.ops.render.render(write_still=True)
    log(f"Rendered {p2.name} in {time.monotonic() - t1:.2f}s ({p2.stat().st_size} B)")

    report["render"] = {
        "backend": backend,
        "devices": devices,
        "resolution": [RES_W, RES_H],
        "samples": 8,
        "adaptive_threshold": 0.05,
        "denoiser": "OPENIMAGEDENOISE FAST CPU",
        "threads": 2,
        "motion_blur": False,
    }
    (TMP / "report_partial.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if "bpy" in sys.modules:
        args = sys.argv[sys.argv.index("--") + 1:]
        worker_main(args[0] if args else "render")
    else:
        host_main(sys.argv[1] if len(sys.argv) > 1 else "render")
