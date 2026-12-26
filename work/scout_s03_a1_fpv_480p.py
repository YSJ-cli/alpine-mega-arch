"""S03 Plan A1 human first-person 480p OPTIX clay scout (2 stills, read-only against baselines)."""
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
TMP = ROOT / ".tmp_s03_a1_scout"
SCRIPT = Path(__file__).resolve()
BASE = ROOT / "outputs" / "Alpine_Transit_30s"
OUT = BASE / "trailer_r22" / "s03_a1_fpv_scout"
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
OLD_AIRCRAFT = ("Atlas", "Atlas_Freight", "Kestrel.0", "Kestrel.1", "Kestrel.2", "Pika", "Pika_Service", "Tern")
GEOMETRY = {"MESH", "CURVE", "FONT", "SURFACE"}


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
        assert im.size == (854, 480), im.size
        arr = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0
    y = arr @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    p10, p50, p95 = np.percentile(y, [10, 50, 95])
    return {
        "width": 854,
        "height": 480,
        "bytes": path.stat().st_size,
        "luma_mean": round(float(y.mean()), 4),
        "luma_p10": round(float(p10), 4),
        "luma_p50": round(float(p50), 4),
        "luma_p95": round(float(p95), 4),
    }


def host_main() -> None:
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
        CUDA_CACHE_DISABLE="0",
        __GL_SHADER_DISK_CACHE="0",
    )
    os.environ.pop("CUDA_VISIBLE_DEVICES", None)

    deadline = time.monotonic() + 120.0
    while True:
        free = free_ram_gib()
        if free >= 10.0:
            break
        if time.monotonic() > deadline:
            shutil.rmtree(TMP, ignore_errors=True)
            raise RuntimeError(f"free RAM stayed below 10 GiB: {free:.2f}")
        time.sleep(5.0)

    log(f"Starting Blender OPTIX scout (free RAM {free:.2f} GiB)...")
    flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW
    cmd = [
        str(BLENDER), "-b", "--factory-startup", "--offline-mode", "--disable-autoexec",
        "--disable-crash-handler", "--disable-abort-handler", "--python-exit-code", "9",
        "--threads", "2", str(MASTER), "-P", str(SCRIPT), "--", "render", "--cycles-device", "OPTIX",
    ]
    logfile = TMP / "blender.log"
    rc = -1
    report = None
    try:
        with logfile.open("wb") as f:
            proc = subprocess.run(cmd, cwd=TMP, env=os.environ, stdout=f, stderr=subprocess.STDOUT, creationflags=flags)
        rc = proc.returncode
        tail = logfile.read_text(encoding="utf-8", errors="replace")[-6000:] if logfile.exists() else "<no log>"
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

    images = {}
    for name in ("A1_fpv_01_look_up_tower.png", "A1_fpv_02_whip_chase_abyss.png"):
        p = OUT / name
        assert p.is_file() and p.stat().st_size > 1000, p
        images[name] = {"path": str(p), **png_luma_stats(p)}

    report["images"] = images
    report["free_ram_gib_at_start"] = round(free, 2)
    report["protected"] = {"count": 21, "unchanged": before == after, "before": before, "after": after}
    report["tmp_cleaned"] = tmp_cleaned
    out_json = OUT / "s03_a1_fpv_scout_report.json"
    OUT.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log("SCOUT_OK", str(out_json), json.dumps(images, ensure_ascii=False))


def worker_main() -> None:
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
    S.frame_set(286)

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

    C.view_layer.update()
    rays = SolidRays(C.evaluated_depsgraph_get(), {})
    dirs64 = list(sphere())

    # Helper to test ray distance to nearest solid (return inf if unobstructed)
    def ray_dist(origin: V, direction: V, limit: float) -> float:
        hit = rays.cast(origin, [direction.normalized()], limit=limit)[0]
        return float(hit["distance_m"]) if hit else math.inf

    # Probe underside steel surfaces around B07 / south bridge arm west flank
    target_pref = V((-84.0, -395.0, 72.0))
    tower_targets = (V((0.0, 0.0, 308.0)), V((0.0, 0.0, 220.0)), V((0.0, 0.0, 150.0)))
    abyss_aim_world = V((55.0, -140.0, -35.0))
    probed = []
    passing = []

    for x in range(-118, -57, 3):
        for y in range(-445, -344, 5):
            origin = V((float(x), float(y), 48.0))
            hit = rays.cast(origin, [V((0.0, 0.0, 1.0))], limit=48.0)[0]
            if not hit:
                continue
            hz = 48.0 + hit["distance_m"]
            if not (62.0 <= hz <= 86.0):
                continue
            anchor = V((float(x), float(y), hz))
            for out_x in (1.4, 3.2, 5.0):
                for drop_z in (3.6, 5.5, 7.2):
                    deck = V((anchor.x - out_x, anchor.y, anchor.z - drop_z))
                    eye1 = deck + V((-0.25, -2.0, 1.65))
                    eye2 = eye1 + V((-0.25, -0.45, -0.05))
                    hits64 = rays.cast(eye1, dirs64, limit=25.0)
                    min64 = min((h["distance_m"] for h in hits64 if h), default=25.0)
                    if min64 < 0.85:
                        continue
                    tower_dists = [ray_dist(eye1, t - eye1, 320.0) for t in tower_targets]
                    if tower_dists[0] < 260.0 or tower_dists[1] < 260.0:
                        continue
                    overhang_origin = deck + V((0.8, 0.0, 0.2))
                    overhang_vec = (anchor - overhang_origin).normalized()
                    overhang = ray_dist(overhang_origin, overhang_vec, 14.0)
                    if overhang > 12.0:
                        continue
                    chase_dirs = [
                        (abyss_aim_world - eye2).normalized(),
                        V((0.55, 0.78, -0.28)).normalized(),
                        V((0.68, 0.66, -0.32)).normalized(),
                        V((0.32, 0.89, -0.32)).normalized(),
                        V((-0.28, 0.90, -0.32)).normalized(),
                    ]
                    best_chase_d, best_chase_v = max(((ray_dist(eye2, dv, 180.0), dv) for dv in chase_dirs), key=lambda pair: pair[0])
                    entry = {
                        "anchor": [anchor.x, anchor.y, anchor.z],
                        "object": hit["object"],
                        "out_x": out_x,
                        "drop_z": drop_z,
                        "deck": [deck.x, deck.y, deck.z],
                        "min64_m": round(min64, 2),
                        "tower_dists_m": [round(min(d, 320.0), 1) for d in tower_dists],
                        "overhang_m": round(min(overhang, 14.0), 2),
                        "best_chase_m": round(min(best_chase_d, 180.0), 1),
                    }
                    probed.append(entry)
                    if best_chase_d >= 140.0:
                        score = (
                            (anchor - target_pref).length
                            + (0.0 if min64 >= 2.0 else 18.0 * (2.0 - min64))
                            + 1.5 * out_x
                            - 0.08 * min(tower_dists[2], 220.0)
                        )
                        passing.append((score, anchor, hit["object"], deck, eye1, eye2, best_chase_v, min64, tower_dists, overhang, best_chase_d))

    log(f"Probed underside hits: {len(probed)}, passing all sightline gates: {len(passing)}")
    if not passing:
        sample = sorted(probed, key=lambda e: (V(e["anchor"]) - target_pref).length)[:20]
        log("TOP 20 NEAREST HITS:", json.dumps(sample, indent=2, ensure_ascii=False))
        raise RuntimeError("No unobstructed A1 anchor found under B07/south arm")

    passing.sort(key=lambda item: item[0])
    _, anchor, anchor_obj, deck, eye1, eye2, chase_dir, min64, tower_dists, overhang, best_chase_d = passing[0]
    log(f"CHOSEN A1 anchor={list(anchor)} obj={anchor_obj} deck={list(deck)} eye1={list(eye1)} min64={min64:.2f} overhang={overhang:.2f} chase={best_chase_d:.1f}")

    # Pure-Python procedural AO clay shaders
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

    def make_emissive(name: str, rgb, strength: float):
        m = D.materials.new(name)
        m.use_nodes = True
        m.cycles.emission_sampling = "NONE"
        nt = m.node_tree
        nt.nodes.clear()
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs[0].default_value = (*rgb, 1.0)
        em.inputs[1].default_value = strength
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(em.outputs[0], out.inputs[0])
        return m

    m_env = make_clay("A1 / frost clay", (0.68, 0.71, 0.75))
    m_steel = make_clay("A1 / catwalk steel", (0.30, 0.35, 0.42), rough=0.48, ao_dist=2.2)
    m_grate = make_clay("A1 / catwalk grating", (0.52, 0.56, 0.62), rough=0.52, ao_dist=1.8)
    m_beacon = make_emissive("A1 / amber beacon", (1.0, 0.48, 0.12), 3.8)
    m_slate = make_clay("A1 / F22 slate", srgb((45, 54, 68)), rough=0.48, ao_dist=3.0)
    m_plume = make_emissive("A1 / F22 cyan plume", srgb((102, 184, 255)), 4.6)

    # Pure D.meshes.new geometry helpers (zero bpy.ops)
    cat_col = D.collections.new("R22.3 / A1 Under-B07 Catwalk")
    S.collection.children.link(cat_col)
    cat_objs = []

    def add_box(name: str, center: V, size, mat):
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        verts = [
            (center.x + sx * hx, center.y + sy * hy, center.z + sz * hz)
            for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)
        ]
        faces = [
            (0, 2, 3, 1), (4, 5, 7, 6),
            (0, 1, 5, 4), (2, 6, 7, 3),
            (0, 4, 6, 2), (1, 3, 7, 5),
        ]
        me = D.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.update()
        me.materials.append(mat)
        ob = D.objects.new(name, me)
        cat_col.objects.link(ob)
        cat_objs.append(ob)
        return ob

    def add_tube(name: str, p0: V, p1: V, radius: float, mat, segs: int = 10):
        vec = p1 - p0
        length = vec.length
        assert length > 1e-4
        rot = vec.to_track_quat("Z", "Y").to_matrix()
        verts = []
        for end in (p0, p1):
            for i in range(segs):
                a = math.tau * i / segs
                verts.append(tuple(end + rot @ V((math.cos(a) * radius, math.sin(a) * radius, 0.0))))
        faces = [
            (i, (i + 1) % segs, segs + (i + 1) % segs, segs + i)
            for i in range(segs)
        ]
        faces.append(tuple(reversed(range(segs))))
        faces.append(tuple(range(segs, 2 * segs)))
        me = D.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.update()
        me.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
        me.materials.append(mat)
        ob = D.objects.new(name, me)
        cat_col.objects.link(ob)
        cat_objs.append(ob)
        return ob

    # Catwalk: 2.2 m wide (X) x 10.0 m long (Y), hangers anchored straight up into soffit at anchor.x
    # Deck base & side stringers
    add_box("A1 / deck subplate", deck + V((0.0, 0.0, -0.07)), (2.2, 10.0, 0.08), m_steel)
    for sx in (-1.04, 1.04):
        add_box(f"A1 / stringer {sx:+.1f}", deck + V((sx, 0.0, -0.18)), (0.14, 10.1, 0.24), m_steel)
    for sy in (-4.9, 4.9):
        add_box(f"A1 / end beam {sy:+.1f}", deck + V((0.0, sy, -0.18)), (2.24, 0.16, 0.24), m_steel)
    # Cross ribs & dense anti-slip grating slats (0.22 m pitch)
    for yoff in np.arange(-4.84, 4.85, 0.22):
        add_box("A1 / grating slat", deck + V((0.0, float(yoff), 0.0)), (1.98, 0.09, 0.035), m_grate)
    # Open edges: west (-X), north (+Y), south (-Y), east (+X)
    posts_y = np.linspace(-4.85, 4.85, 8)
    for sx in (-1.06, 1.06):
        add_box(f"A1 / kick plate {sx:+.1f}", deck + V((sx, 0.0, 0.09)), (0.04, 9.75, 0.18), m_steel)
        add_tube(f"A1 / top rail {sx:+.1f}", deck + V((sx, -4.85, 1.12)), deck + V((sx, 4.85, 1.12)), 0.038, m_steel)
        add_tube(f"A1 / mid rail {sx:+.1f}", deck + V((sx, -4.85, 0.56)), deck + V((sx, 4.85, 0.56)), 0.026, m_steel)
        for py in posts_y:
            add_tube("A1 / stanchion", deck + V((sx, float(py), 0.0)), deck + V((sx, float(py), 1.14)), 0.034, m_steel)
    for sy in (-4.85, 4.85):
        add_box(f"A1 / end kick {sy:+.1f}", deck + V((0.0, sy, 0.09)), (2.14, 0.04, 0.18), m_steel)
        add_tube(f"A1 / end top {sy:+.1f}", deck + V((-1.06, sy, 1.12)), deck + V((1.06, sy, 1.12)), 0.038, m_steel)
        add_tube(f"A1 / end mid {sy:+.1f}", deck + V((-1.06, sy, 0.56)), deck + V((1.06, sy, 0.56)), 0.026, m_steel)

    # Compact amber beacon mast on front-west corner (-1.05, +4.85)
    mast_base = deck + V((-1.05, 4.85, 0.0))
    add_tube("A1 / beacon mast", mast_base, mast_base + V((0.0, 0.0, 1.62)), 0.032, m_steel)
    add_box("A1 / beacon cap", mast_base + V((0.0, 0.0, 1.70)), (0.14, 0.14, 0.16), m_beacon)
    # Second compact corner post beacon on front-east corner (+1.05, +4.85)
    mast2 = deck + V((1.05, 4.85, 0.0))
    add_tube("A1 / beacon mast E", mast2, mast2 + V((0.0, 0.0, 1.50)), 0.030, m_steel)
    add_box("A1 / beacon cap E", mast2 + V((0.0, 0.0, 1.57)), (0.12, 0.12, 0.14), m_beacon)

    # Four sturdy vertical hanger rods + two diagonal knee struts into measured bridge soffit
    soffit_z = anchor.z + 0.40
    for hy in (-4.2, -1.4, 1.4, 4.2):
        add_tube("A1 / hanger rod", deck + V((1.02, hy, -0.18)), V((anchor.x, anchor.y + hy, soffit_z)), 0.068, m_steel)
    for hy in (-3.2, 3.2):
        add_tube("A1 / knee strut", deck + V((-0.96, hy, -0.22)), V((anchor.x + 0.25, anchor.y + hy, soffit_z)), 0.060, m_steel)

    # Override existing scene environment materials with frost clay
    cat_set = set(cat_objs)
    for o in list(D.objects):
        if o in cat_set or o.type not in GEOMETRY:
            continue
        if not o.material_slots:
            o.data.materials.append(m_env)
        for slot in o.material_slots:
            slot.link = "OBJECT"
            slot.material = m_env

    # Append F-22 Raptor Clay (0.70x) + rectangular cyan afterburner plumes
    with D.libraries.load(str(RAPTOR), link=False) as (src, dst):
        assert "F22 / Raptor Clay" in src.collections
        dst.collections = ["F22 / Raptor Clay"]
    jet_col = dst.collections[0]
    S.collection.children.link(jet_col)
    jet = D.objects["F22_Raptor_Root"]
    jet.rotation_mode = "QUATERNION"
    jet.scale = (0.70, 0.70, 0.70)
    jet_parts = set(jet.children_recursive)
    for part in jet_parts:
        if part.type not in GEOMETRY:
            continue
        if not part.material_slots:
            part.data.materials.append(m_slate)
        for slot in part.material_slots:
            slot.link = "OBJECT"
            slot.material = m_slate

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
        me = D.meshes.new(f"A1 / F22 plume {side}")
        me.from_pydata(verts, [], faces)
        me.update()
        me.materials.append(m_plume)
        ob = D.objects.new(me.name, me)
        S.collection.objects.link(ob)
        ob.parent = jet
        ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
        plumes.append(ob)
    jet_group = [jet, *jet_parts, *plumes]

    # Cameras
    def make_cam(name: str, loc: V, target: V, lens_mm: float):
        cd = D.cameras.new(name + " data")
        cd.lens = lens_mm
        cd.sensor_fit = "HORIZONTAL"
        cd.sensor_width = 36.0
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

    # Frame 1: Look toward tower/arch while keeping catwalk rail & grating cleanly in lower 15-20%
    aim1 = V((0.0, 0.0, 195.0))
    cam1 = make_cam("A1 FPV / 01 tower", eye1, aim1, 18.0)

    # Frame 2: Whip chase downward across outer railing into open canyon abyss + F-22 58m ahead
    chase_target = eye2 + chase_dir * 90.0
    cam2 = make_cam("A1 FPV / 02 abyss chase", eye2, chase_target, 20.0)
    C.view_layer.update()

    # Check Frame 1 NDC projections
    def ndc(cam, pt: V):
        S.camera = cam
        v = world_to_camera_view(S, cam, pt)
        return [round(float(v.x), 3), round(float(v.y), 3), round(float(v.z), 2)]

    cam1_probes = {
        "tower_crown": ndc(cam1, V((0.0, 0.0, 308.0))),
        "tower_mid": ndc(cam1, V((0.0, 0.0, 220.0))),
        "rail_front_W": ndc(cam1, deck + V((-1.06, 4.85, 1.12))),
        "rail_mid_W": ndc(cam1, deck + V((-1.06, 2.0, 1.12))),
        "beacon_W": ndc(cam1, deck + V((-1.05, 4.85, 1.70))),
        "rail_front_E": ndc(cam1, deck + V((1.06, 4.85, 1.12))),
        "deck_front": ndc(cam1, deck + V((0.0, 4.85, 0.0))),
    }
    log("Frame 1 NDC probes:", json.dumps(cam1_probes))

    # Position F-22 ~58 m ahead of eye2 (slightly right-center, diving away & banked 35 deg)
    fwd2 = (cam2.rotation_quaternion @ V((0.0, 0.0, -1.0))).normalized()
    right2 = (cam2.rotation_quaternion @ V((1.0, 0.0, 0.0))).normalized()
    up2 = (cam2.rotation_quaternion @ V((0.0, 1.0, 0.0))).normalized()
    jet_pos = eye2 + fwd2 * 58.0 + right2 * 5.0 - up2 * 2.5
    jet_dir = (fwd2 * 0.92 + right2 * 0.25 - up2 * 0.30).normalized()
    jet.location = jet_pos
    jet.rotation_quaternion = (jet_dir.to_track_quat("X", "Z") @ Q(V((1.0, 0.0, 0.0)), math.radians(35.0))).normalized()
    C.view_layer.update()

    # Check F-22 clearance against environment & catwalk (excluding jet hierarchy)
    env_rays = SolidRays(C.evaluated_depsgraph_get(), {})
    jet_env_dists = []
    for offset_local in (V((0, 0, 0)), V((6.7, 0, 0)), V((-6.4, 0, 0)), V((0, 4.7, 0)), V((0, -4.7, 0))):
        wp = jet.matrix_world @ offset_local
        hits = env_rays.cast(wp, dirs64, limit=40.0)
        valid = [h for h in hits if h and h["object"] not in {p.name for p in jet_group}]
        if valid:
            jet_env_dists.append(min(valid, key=lambda h: h["distance_m"]))
    f22_min_clear = min((h["distance_m"] for h in jet_env_dists), default=40.0)
    log(f"F-22 pos={list(jet_pos)} range={(jet_pos-eye2).length:.2f}m min_env_clear={f22_min_clear:.2f}m")
    # If tight, slide slightly further down the unobstructed chase direction
    if f22_min_clear < 6.0:
        jet_pos = eye2 + fwd2 * 70.0
        jet.location = jet_pos
        C.view_layer.update()
        env_rays2 = SolidRays(C.evaluated_depsgraph_get(), {})
        hits_c = env_rays2.cast(jet_pos, dirs64, limit=40.0)
        valid_c = [h for h in hits_c if h and h["object"] not in {p.name for p in jet_group}]
        f22_min_clear = min((h["distance_m"] for h in valid_c), default=40.0)
        log(f"Adjusted F-22 pos={list(jet_pos)} range={(jet_pos-eye2).length:.2f}m min_env_clear={f22_min_clear:.2f}m")

    # Configure OPTIX 854x480 8spp clay
    backend, devices = configure_cycles_gpu(S, preferred_backend="OPTIX")
    assert backend == "OPTIX" and len(devices) == 1 and "2070 SUPER" in devices[0], (backend, devices)
    r, cy = S.render, S.cycles
    r.threads_mode = "FIXED"
    r.threads = 2
    r.resolution_x, r.resolution_y, r.resolution_percentage = 854, 480, 100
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

    S.world = D.worlds.new("A1 cool skylight")
    S.world.use_nodes = True
    bg = next(n for n in S.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.68, 0.79, 0.96, 1.0)
    bg.inputs[1].default_value = 0.72
    sun = D.lights.new("A1 key sun", "SUN")
    sun.energy = 3.25
    sun.angle = math.radians(7.0)
    sun.color = (1.0, 0.966, 0.90)
    sun_ob = D.objects.new(sun.name, sun)
    S.collection.objects.link(sun_ob)
    sun_ob.rotation_euler = V((0.78, 0.36, -0.88)).to_track_quat("-Z", "Y").to_euler()
    assert sum(o.type == "LIGHT" and not o.hide_render for o in S.objects) == 1

    OUT.mkdir(parents=True, exist_ok=True)
    # Render 1: clean opening look-up (hide F-22)
    for o in jet_group:
        o.hide_render = True
    S.camera = cam1
    p1 = OUT / "A1_fpv_01_look_up_tower.png"
    r.filepath = str(p1)
    t0 = time.monotonic()
    bpy.ops.render.render(write_still=True)
    log(f"Rendered {p1.name} in {time.monotonic() - t0:.2f}s ({p1.stat().st_size} B)")

    # Render 2: chase abyss view (show F-22 + plumes)
    for o in jet_group:
        o.hide_render = False
    S.camera = cam2
    p2 = OUT / "A1_fpv_02_whip_chase_abyss.png"
    r.filepath = str(p2)
    t1 = time.monotonic()
    bpy.ops.render.render(write_still=True)
    log(f"Rendered {p2.name} in {time.monotonic() - t1:.2f}s ({p2.stat().st_size} B)")

    cam2_probes = {
        "f22_center": ndc(cam2, jet_pos),
        "rail_front_E": ndc(cam2, deck + V((1.06, 4.85, 1.12))),
        "rail_mid_E": ndc(cam2, deck + V((1.06, 1.5, 1.12))),
        "rail_front_W": ndc(cam2, deck + V((-1.06, 4.85, 1.12))),
    }
    report = {
        "frame": 286,
        "anchor": {
            "object": anchor_obj,
            "world_xyz_m": [round(float(v), 3) for v in anchor],
            "probed_hits": len(probed),
            "passing_candidates": len(passing),
            "overhang_ray_m": round(float(overhang), 2),
        },
        "catwalk": {
            "deck_center_m": [round(float(v), 3) for v in deck],
            "size_m": [2.2, 10.0, 1.14],
            "world_aabb_m": {
                "min": [round(deck.x - 1.1, 3), round(deck.y - 5.0, 3), round(deck.z - 0.30, 3)],
                "max": [round(deck.x + 1.1, 3), round(deck.y + 5.0, 3), round(soffit_z, 3)],
            },
            "parts_count": len(cat_objs),
        },
        "cameras": [
            {
                "name": cam1.name,
                "position_m": [round(float(v), 3) for v in cam1.location],
                "target_m": [round(float(v), 3) for v in aim1],
                "quaternion_wxyz": [round(float(v), 6) for v in cam1.rotation_quaternion],
                "lens_mm": 18.0,
                "eye_height_above_deck_m": 1.65,
                "min64_clearance_m": round(float(min64), 2),
                "tower_sightline_m": [round(min(d, 320.0), 1) for d in tower_dists],
                "ndc_probes": cam1_probes,
            },
            {
                "name": cam2.name,
                "position_m": [round(float(v), 3) for v in cam2.location],
                "target_m": [round(float(v), 3) for v in chase_target],
                "quaternion_wxyz": [round(float(v), 6) for v in cam2.rotation_quaternion],
                "lens_mm": 20.0,
                "chase_unobstructed_m": round(min(best_chase_d, 180.0), 1),
                "ndc_probes": cam2_probes,
            },
        ],
        "f22": {
            "root": jet.name,
            "scale": [0.70, 0.70, 0.70],
            "position_m": [round(float(v), 3) for v in jet_pos],
            "quaternion_wxyz": [round(float(v), 6) for v in jet.rotation_quaternion],
            "range_from_cam2_m": round(float((jet_pos - eye2).length), 2),
            "min_env_clearance_m": round(float(f22_min_clear), 2),
        },
        "render": {
            "backend": backend,
            "devices": devices,
            "resolution": [854, 480],
            "samples": 8,
            "adaptive_threshold": 0.05,
            "denoiser": "OPENIMAGEDENOISE FAST CPU",
            "threads": 2,
            "motion_blur": False,
        },
    }
    (TMP / "report_partial.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if "bpy" in sys.modules:
        worker_main()
    else:
        host_main()
