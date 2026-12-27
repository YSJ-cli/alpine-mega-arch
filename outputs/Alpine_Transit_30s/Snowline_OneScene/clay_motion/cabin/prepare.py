"""Open only the verified canopy glazing for the active cabin shot."""

SHOTS = ("S02B", "S02B_V5_LONG")
CANOPY = "MX  /  Single piece smoke canopy"
GLASS = "Optics  /  clear canopy"
STRUCTURE = 884


def prepare(scene, shot):
    report = {"shot": shot, "ok": False, "removed": 0}
    if shot not in SHOTS:
        return dict(report, reason="unsupported_shot")

    obj = scene.objects.get(CANOPY)
    if obj is None or obj.type != "MESH":
        return dict(report, reason="canopy_missing")
    slots = obj.material_slots
    if not slots or slots[0].material is None or slots[0].material.name != GLASS:
        return dict(report, reason="glass_slot_mismatch")

    source = obj.data
    total = len(source.polygons)
    glazing = sum(p.material_index == 0 for p in source.polygons)
    report["structure"] = total - glazing
    if report["structure"] != STRUCTURE:
        return dict(report, reason="structure_count_mismatch")
    if not glazing:
        return dict(report, ok=True, state="already_open")

    import bmesh
    import bpy

    bm = bmesh.new()
    opened = None
    try:
        bm.from_mesh(source)
        glass_faces = [f for f in bm.faces if f.material_index == 0]
        if len(bm.faces) != total or len(glass_faces) != glazing:
            return dict(report, reason="mesh_conversion_mismatch")
        bmesh.ops.delete(bm, geom=glass_faces, context="FACES")
        if len(bm.faces) != STRUCTURE or any(f.material_index == 0 for f in bm.faces):
            return dict(report, reason="structure_check_failed")

        # Swap the mesh only after checking the detached copy.
        opened = source.copy()
        bm.to_mesh(opened)
        opened.update()
        if len(opened.polygons) != STRUCTURE or any(
            p.material_index == 0 for p in opened.polygons
        ):
            return dict(report, reason="copy_check_failed")
        obj.data = opened
        return dict(report, ok=True, state="opened", removed=glazing)
    except (RuntimeError, TypeError, ValueError, AttributeError) as exc:
        return dict(report, reason=type(exc).__name__)
    finally:
        bm.free()
        if opened is not None and opened.users == 0:
            bpy.data.meshes.remove(opened)
