"""Lightweight per-shot clay preview preparation for the main exterior and hangar group."""


def _attribute(value, name):
    try:
        return getattr(value, name, None)
    except Exception:
        return None


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
    except Exception:
        return None


def _count(value):
    try:
        return int(len(value))
    except (TypeError, ValueError):
        return None
    except Exception:
        return None


def prepare(scene, shot):
    """Inspect the active camera for one shot without changing Blender state."""
    camera = _attribute(scene, "camera")
    camera_data = _attribute(camera, "data")

    return {
        "shot": "" if shot is None else str(shot),
        "camera_ok": camera is not None and camera_data is not None,
        "camera_name": _attribute(camera, "name"),
        "camera_type": _attribute(camera_data, "type"),
        "lens": _number(_attribute(camera_data, "lens")),
        "sensor_width": _number(_attribute(camera_data, "sensor_width")),
        "shift_x": _number(_attribute(camera_data, "shift_x")),
        "shift_y": _number(_attribute(camera_data, "shift_y")),
        "clip_start": _number(_attribute(camera_data, "clip_start")),
        "clip_end": _number(_attribute(camera_data, "clip_end")),
        "frame_current": _number(_attribute(scene, "frame_current")),
        "scene_object_count": _count(_attribute(scene, "objects")),
    }
