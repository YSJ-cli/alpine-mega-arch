"""Prepare one approved truck still inside the controller's Blender process.

Import has no Blender dependency. prepare() opens a fresh R6 file in memory.
The controller owns scheduling, look development, output settings and rendering.
"""
import csv
import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HANDOFF = Path("D:/Snowline-Centre-8101583/review/HANDOFF_1K.json")
IDS = ("T05", "T06", "T08", "T09", "T12")
SHELL = ("Tower", "Deck", "Panel")


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _check(ok, detail):
    if not ok:
        raise RuntimeError(f"truck.prepare: {detail}")


def _one(rows, label):
    items = list(rows)
    _check(len(items) == 1, f"{label}: {len(items)} matches")
    return items[0]


def _resolve(shot):
    if shot not in IDS:
        raise ValueError(f"Expected one of {IDS}, got {shot!r}")
    h = _read(HANDOFF)
    plan = _read(ROOT / "review/truck_plan.json")
    _check(h["revision"] == plan["revision"] == "8101583", "revision")
    spec = _one((r for r in h["shots"] if r["id"] == shot), shot)
    g, frame, zone = spec["reference_G"], spec["reference_scene_frame"], spec["scene"]
    selected = _read(h["source"]["freight"])
    wind = _read(h["source"]["freight_weather"])
    _check(selected["selection"] == wind["sequence"] == [k[1:] for k in IDS]
           and wind["source_sha256"] == selected["video"]["sha256"], "Wind selection")
    seg = _one((r for r in selected["segments"] if r["shot"] == shot[1:]), "Wind segment")
    lo, hi = spec["range_G_inclusive"]
    _check((lo, hi + 1) == (seg["G_in"], seg["G_out_exclusive"]) and lo <= g <= hi, "range")
    with Path(selected["source"]["ledger"]).open(encoding="utf-8-sig", newline="") as src:
        row = next(r for r in csv.DictReader(src) if int(r["rec_0"]) == g)
    _check(row["shot"] == shot[1:] and int(row["scene_1"]) == frame, "R4 ledger")
    base = Path(plan["root"])
    original = _read(base / plan["camera_table"])[shot[1:]]
    ref = _one((r for r in original["frames"] if r["rec"] == g), "W9 camera")
    _check(original["scene"].startswith(zone + " ") and ref["f"] == frame
           and ref["src"] == int(row["src_1"]), "W9 scene or source clock")
    # F is shot-local. The original B clip, five-shot edit and Blender have distinct clocks.
    mapping = dict(G=g, F=g-lo+1, outputF=seg["output_in"]+g-lo+1, src1=ref["src"],
                   scene=zone, source=frame, camera=original["camera"])
    lock = plan["shots"][shot]
    _check(all(lock[k] == v for k, v in mapping.items())
           and abs(ref["l"] - lock["lens_mm"]) < 1e-5, "handoff changed, review plan")
    tower = h["tower"]
    report = _read(tower["report"])
    _check(tower["model"] == plan["tower"]["model"]
           and tower["sha256"] == report["model_sha"] == plan["tower"]["sha256"]
           and report["traffic"]["traffic_clear"] and report["traffic"]["reserve_clear"]
           and _read(tower["checks"])["ok"], "Centre receipt")
    if shot == "T09":
        wide = report["views"]["wide"]
        _check(wide["camera"] == original["camera"] and math.dist(wide["eye"], ref["p"]) < .001
               and abs(wide["focal_mm"] - ref["l"]) < .001, "original C wide view")
    asset = plan["assets"][zone]
    blend = base / asset["file"]
    meta = dict(mapping, shot=shot, name=spec["name"], focus=spec["focus"],
                source_blend=blend.as_posix(), scene_name=original["scene"],
                document=HANDOFF.as_posix(), ledger=selected["source"]["ledger"],
                camera_table=(base / plan["camera_table"]).as_posix(),
                expected=dict(camera_location=ref["p"], rotation_wxyz=ref["q"], lens_mm=ref["l"]),
                wind_video_correction=shot[1:] in wind["changed_shots"],
                wind_video_used=False, stage=plan["stage"], visual="未验")
    return meta, asset, original, ref, tower, report


def _verify(path, expected):
    # Only during the controller's queued prepare, before opening either library.
    with Path(path).open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    _check(digest == expected, f"unexpected source digest: {path}")
    return digest


def _bind(obj, material, index=0):
    _check(material and material.node_tree and not material.name.startswith("clay"), obj.name)
    slot = obj.material_slots[index]
    slot.link = "OBJECT"
    slot.material = material


def _centre(data, scene, tower, report, hall):
    # West R6 already uses the V9 cut shell. Gate R6 has an incompatible low-arch
    # shell and hall. Restore V9 there before adding the seven Centre meshes.
    skin = {k: scene.objects[("" if hall else "R6 | ") + k] for k in SHELL}
    mats = {k: ob.material_slots[0].material for k, ob in skin.items()}
    liner = skin["Tower"].material_slots[1].material if hall else mats["Deck"]
    parts = {f"S01 | {k} | centre": mats[k] for k in SHELL}
    parts.update({"Opening | S01 pale inner face": liner, "Opening | returns": liner,
                  "West | projected carriageway": mats["Tower"]})
    sign = report["views"]["wide"]["sign_hit"]
    names = [*parts, sign]
    _check(len(names) == report["traffic"]["objects"] == 7, "Centre mesh count")
    roads = ["11.1   /   Transfer table and viaducts", "11.2   /   Four-way freight routes"]
    shells = ["Bridge / " + k for k in SHELL]
    if hall:
        legacy = _one((c for c in scene.collection.children if c.name.startswith("11 ")
                       and "R4" in c.name), "old R4 transfer hall")
        road_mats = {"J / lane": scene.objects["01   /   sealed steel deck"].material_slots[0].material,
                     "J / worn": data.materials.get("R6 / Tire polish"),
                     "J / iron": data.materials.get("R6 / Blue steel"),
                     "J / cast": mats["Tower"], "J / zinc": mats["Panel"], "J / slate": liner}
    with data.libraries.load(tower["model"], link=False) as (src, dst):
        _check(set(names) <= set(src.objects), "Centre object names")
        dst.objects = names.copy()  # no close camera or white-model fill lights
        if hall:
            _check(set(roads) <= set(src.collections) and set(shells) <= set(src.meshes),
                   "Centre V9 road or shell")
            dst.meshes = shells.copy()
            dst.collections = roads.copy()
    if hall:
        scene.collection.children.unlink(legacy)
        hidden = [legacy.name]
        for name, mesh in zip(SHELL, dst.meshes):
            skin[name].data = mesh
            _bind(skin[name], mats[name])
        for collection in dst.collections:
            scene.collection.children.link(collection)
            for obj in collection.all_objects:
                for i, slot in enumerate(obj.material_slots):
                    if slot.material:
                        key = slot.material.name.split(".")[0]
                        if key in road_mats:
                            _bind(obj, road_mats[key], i)
    else:
        hidden = report["hidden"]
        _check(len(hidden) == 4, "Centre visibility list")
        for name in hidden:
            c = data.collections[name]
            c.hide_render = c.hide_viewport = True
    group = data.collections.new("T237 | S01 original centre and road")
    scene.collection.children.link(group)
    for name, obj in zip(names, dst.objects):
        _check(obj and obj.type == "MESH" and not obj.hide_render, name)
        if name != sign:
            _bind(obj, parts[name])
        group.objects.link(obj)
    for k in SHELL:
        obj = group.objects[f"S01 | {k} | centre"]
        _check(len(obj.data.polygons) == report["mesh"][k]["restored_after_cut"], obj.name)
    return dict(model=tower["model"], sha256=tower["sha256"], report=tower["report"],
                hidden=hidden, collection=group.name, shell="Centre V9" if hall else "West V9",
                materials={o.name: [s.material.name for s in o.material_slots] for o in group.objects})


def _inspect(scene, asset, original, ref, hall, shared=False):
    cam = scene.camera
    d = cam.data
    _check(cam.name == original["camera"] and scene.frame_current == ref["f"]
           and scene.frame_subframe == 0, "camera or frame switch")
    pose_error = math.dist(cam.matrix_world.translation, ref["p"])
    dot = abs(sum(a*b for a, b in zip(cam.matrix_world.to_quaternion(), ref["q"])))
    optics = [d.lens, d.sensor_width, d.shift_x, d.shift_y, d.dof.focus_distance,
              d.dof.aperture_fstop, d.clip_start, d.clip_end]
    expected = [ref[k] for k in ("l", "sw", "sx", "sy", "focus", "stop")] + original["clip"]
    _check(pose_error < .001 and dot > .999999 and d.dof.use_dof == original["dof"]
           and max(abs(a-b) for a, b in zip(optics, expected)) < .001, "camera pose or optics")
    prefix = asset["fleet"] + " "
    units = [o for o in scene.objects if o.type == "EMPTY" and o.name.startswith(prefix)
             and o.name[len(prefix):].isdigit()]
    _check(len(units) == asset["count"], f"fleet size {len(units)}")
    hero = scene.objects[prefix+"313"]
    axles = sorted((o for o in hero.children if o.type == "EMPTY" and "Axle " in o.name),
                   key=lambda o: -o.location.x)
    _check(len(axles) == 4 and math.dist(hero.matrix_world.translation, ref["car"]) < .001,
           "313 clock or axles")
    if "axles" in ref:
        _check(all(math.dist(o.matrix_world.translation, p) < .001
                   for o, p in zip(axles, ref["axles"])), "313 axle positions")
    active = [o for o in hero.children_recursive if o.type == "MESH" and not o.hide_render]
    mats = {slot.material.name for o in active for slot in o.material_slots if slot.material}
    _check({"R4 | Tread", "R4 | Door", "R4 | Fleet", "R4 | Window"} <= mats
           and sum(o.name.startswith("R4 | Five rib siped tread") for o in active) == 4,
           "313 material or wheel visibility")
    if shared:
        snow = []
        _check(all(c.hide_render for c in scene.collection.children if c.name.startswith(("08    /    S01 crosswind", "14    /    Entrance crosswind"))), "duplicate wind")
    elif hall:
        snow = [o.name for o in scene.objects if o.name.startswith("Portal ") and
                "drifting snow" in o.name and not o.hide_render]
        _check(len(snow) == 1 and snow[0].startswith("Portal E"), "east portal snow")
    else:
        snow = [o.name for o in scene.objects if "velocity_mps" in o and not o.hide_render]
        _check(len(snow) == 6 and all(n.startswith(cam.name[0]+" ") for n in snow),
               f"wind layers: {snow}")
    return dict(camera_error_m=pose_error, rotation_dot=dot, lens_mm=d.lens, dof=d.dof.use_dof,
                vehicle=hero.name, vehicle_xyz=list(hero.matrix_world.translation),
                fleet={o.name: list(o.matrix_world.translation) for o in units},
                axle_y_rad=[o.rotation_euler.y for o in axles], hero_materials=sorted(mats),
                active_snow=snow)


def prepare(shot):
    """Load one T shot in the current background session and return JSON-safe metadata."""
    meta, asset, original, ref, tower, report = _resolve(shot)
    import bpy

    _check(bpy.app.background, "use the controller's background process")
    meta["source_sha256"] = _verify(meta["source_blend"], asset["sha256"])
    _verify(tower["model"], tower["sha256"])
    result = bpy.ops.wm.open_mainfile(filepath=meta["source_blend"], load_ui=False, use_scripts=False)
    _check("FINISHED" in result, meta["source_blend"])
    ctx = bpy.context
    ctx.preferences.filepaths.use_auto_save_temporary_files = False
    scene = bpy.data.scenes[meta["scene_name"]]
    ctx.window.scene = scene
    for sc in bpy.data.scenes:
        sc.cycles.device = "CPU"
        sc.cycles.denoising_use_gpu = False
        sc.render.threads_mode = "FIXED"
        sc.render.threads = 2
        sc.render.compositor_device = "CPU"
    _check(scene.render.fps == 30 and scene.render.fps_base == 1
           and all(v.material_override is None for v in scene.view_layers), "timing or override")
    scene.render.use_compositing = scene.render.use_sequencer = False
    hall = meta["scene"] == "02"
    meta["tower"] = _centre(bpy.data, scene, tower, report, hall)
    # Disable only the in-memory automatic cuts. Keep original animated lenses, rigs and weather.
    scene.timeline_markers.clear()
    scene.camera = scene.objects[meta["camera"]]
    scene.frame_set(meta["source"], subframe=0.0)
    ctx.view_layer.update()
    meta.update(_inspect(scene, asset, original, ref, hall))
    return meta
