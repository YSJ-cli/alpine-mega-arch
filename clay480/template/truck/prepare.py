"""Truck clay-motion preparation hook for Snowline shots."""

SHOTS = ("T05", "T06", "T08", "T09", "T12")


def _safe_text(value):
    if value is None or isinstance(value, str):
        return value
    try:
        return str(value)
    except Exception:
        return None


def _safe_number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    return None


def prepare(scene, shot):
    """Inspect the active camera and provide lightweight JSON-safe scene stats."""
    shot_value = shot if isinstance(shot, str) else _safe_text(shot)
    camera = getattr(scene, "camera", None)
    camera_data = getattr(camera, "data", None)
    objects = getattr(scene, "objects", None)

    try:
        object_count = len(objects) if objects is not None else None
    except Exception:
        object_count = None

    return {
        "group": "truck",
        "shot": shot_value,
        "shot_known": shot_value in SHOTS,
        "camera_present": camera is not None,
        "camera_name": _safe_text(getattr(camera, "name", None)),
        "camera_type": _safe_text(getattr(camera_data, "type", None)),
        "lens_mm": _safe_number(getattr(camera_data, "lens", None)),
        "scene_object_count": object_count,
    }
