"""Reusable OptiX GPU angle verification renderer for Alpine Mega-Arch (Blender 5.3.1).

Does NOT modify the opened .blend file.

Example:
  blender -b --factory-startup --python-exit-code 9 \
    outputs/Alpine_Transit_30s/MX_assets_r17_p0fix.blend \
    -P work/render_angles_r17.py -- --angles 03,04 --samples 96 --width 1920 --height 1080
"""
import argparse
import json
import sys
import time
from pathlib import Path

import bpy

ANGLE_TABLE = {
    "01": ("angle01_cloudline", "M01  /  Cloudline", 114),
    "02": ("angle02_highwire", "M02  /  High wire", 182),
    "03": ("angle03_tower_overtake", "M03  /  Overtake", 286),
    "04": ("angle04_atlas_berth", "M04  /  AX 218", 422),
    "05": ("angle05_b07_dock", "M05  /  Apron 07", 548),
    "06": ("angle06_master_panorama", "M06  /  The crossing", 666),
}


def configure_cycles_gpu(scene, preferred_backend="CUDA"):
    scene.render.engine = "CYCLES"
    cprefs = bpy.context.preferences.addons["cycles"].preferences
    order = (preferred_backend, "OPTIX" if preferred_backend == "CUDA" else "CUDA")
    selected_backend = None
    enabled_devices = []
    for backend in order:
        try:
            cprefs.compute_device_type = backend
            cprefs.get_devices()
            gpus = [d for d in cprefs.devices if d.type == backend]
            if not gpus:
                gpus = [d for d in cprefs.devices if d.type != "CPU"]
            if gpus:
                for d in cprefs.devices:
                    d.use = (d in gpus)
                selected_backend = backend
                enabled_devices = [f"{d.name} ({d.type})" for d in gpus]
                break
        except Exception as exc:
            print(f"[GPU] Backend {backend} failed: {exc}", flush=True)
    if not selected_backend:
        raise RuntimeError("No NVIDIA GPU backend (CUDA/OPTIX) available for Cycles.")
    scene.cycles.device = "GPU"
    return selected_backend, enabled_devices


def save_jpg_copy(scene, png_path: Path, jpg_path: Path, quality: int = 95):
    ds = scene.display_settings
    vs = scene.view_settings
    r = scene.render
    saved_cm = (ds.display_device, vs.view_transform, vs.look, vs.exposure, vs.gamma)
    saved_fmt = (r.image_settings.file_format, r.image_settings.quality)
    img = bpy.data.images.load(str(png_path))
    try:
        ds.display_device = "sRGB"
        vs.view_transform = "Raw"
        vs.look = "None"
        vs.exposure = 0.0
        vs.gamma = 1.0
        r.image_settings.file_format = "JPEG"
        r.image_settings.quality = quality
        img.save_render(str(jpg_path), scene=scene)
    finally:
        bpy.data.images.remove(img)
        ds.display_device, vs.view_transform, vs.look, vs.exposure, vs.gamma = saved_cm
        r.image_settings.file_format, r.image_settings.quality = saved_fmt


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--angles", default="03,04", help="Comma-separated angle codes (01..06)")
    p.add_argument("--samples", type=int, default=96)
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--height", type=int, default=1080)
    p.add_argument("--adaptive-threshold", type=float, default=0.015)
    p.add_argument("--shutter", type=float, default=0.28)
    p.add_argument("--backend", default="CUDA", choices=["CUDA", "OPTIX"])
    p.add_argument("--denoiser", default="OPENIMAGEDENOISE", choices=["OPENIMAGEDENOISE", "OPTIX"])
    p.add_argument("--tile-size", type=int, default=512)
    p.add_argument("--out-dir", default=r"D:\alpine-mega-arch\outputs\Alpine_Transit_30s\angles_r17")
    p.add_argument("--suffix", default="_r17")
    return p.parse_args(argv)


def main():
    args = parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    codes = [c.strip().zfill(2) for c in args.angles.split(",") if c.strip()]
    for c in codes:
        if c not in ANGLE_TABLE:
            raise ValueError(f"Unknown angle code: {c}. Valid: {sorted(ANGLE_TABLE)}")

    scene = bpy.context.scene
    # Verify all VDB volume datablocks load their density grid cleanly on fresh open
    vdb_ok = 0
    for v in bpy.data.volumes:
        loaded = v.grids.load()
        gnames = [g.name for g in v.grids]
        if not loaded or "density" not in gnames:
            raise RuntimeError(f"VDB volume failed load: {v.name} ({v.filepath}) loaded={loaded} grids={gnames}")
        vdb_ok += 1
    print(f"[VDB] Verified {vdb_ok}/{len(bpy.data.volumes)} volume datablocks loaded cleanly.", flush=True)
    backend, gpus = configure_cycles_gpu(scene, args.backend)
    r = scene.render
    cyc = scene.cycles
    r.resolution_x = args.width
    r.resolution_y = args.height
    r.resolution_percentage = 100
    r.use_motion_blur = True
    r.motion_blur_shutter = args.shutter
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    cyc.samples = args.samples
    cyc.use_adaptive_sampling = True
    cyc.adaptive_threshold = args.adaptive_threshold
    cyc.use_denoising = True
    cyc.denoiser = args.denoiser
    if args.denoiser == "OPENIMAGEDENOISE":
        cyc.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    if args.tile_size > 0:
        cyc.use_auto_tile = True
        cyc.tile_size = args.tile_size
    else:
        cyc.use_auto_tile = False

    print(
        f"[RENDER] Blender {bpy.app.version_string} | backend={backend} {gpus} | "
        f"{args.width}x{args.height} {args.samples}spp adaptive={args.adaptive_threshold} "
        f"denoiser={args.denoiser} tile={args.tile_size} | mb=True shutter={args.shutter} | "
        f"cm={scene.view_settings.view_transform}/{scene.view_settings.look} exp={scene.view_settings.exposure:.3f}",
        flush=True,
    )

    for code in codes:
        stem, cam_name, frame = ANGLE_TABLE[code]
        cam = bpy.data.objects.get(cam_name)
        if cam is None:
            raise RuntimeError(f"Camera not found: {cam_name}")
        scene.camera = cam
        scene.frame_set(frame)
        png_path = out_dir / f"{stem}{args.suffix}.png"
        jpg_path = out_dir / f"{stem}{args.suffix}.jpg"
        json_path = out_dir / f"{stem}{args.suffix}.json"
        r.filepath = str(png_path)
        print(
            f"[RENDER] Angle {code}: {stem}{args.suffix} | cam={cam_name} | f{frame} | "
            f"cm={scene.view_settings.view_transform}/{scene.view_settings.look} exp={scene.view_settings.exposure:.3f}",
            flush=True,
        )
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        elapsed = time.time() - t0
        save_jpg_copy(scene, png_path, jpg_path, quality=95)
        meta = {
            "angle": code,
            "stem": stem,
            "source_blend": bpy.data.filepath,
            "blender_version": bpy.app.version_string,
            "frame": frame,
            "camera": cam_name,
            "resolution": [args.width, args.height],
            "samples": args.samples,
            "adaptive_threshold": args.adaptive_threshold,
            "denoiser": args.denoiser,
            "tile_size": args.tile_size,
            "vdb_loaded": vdb_ok,
            "motion_blur": True,
            "shutter": args.shutter,
            "view_transform": scene.view_settings.view_transform,
            "look": scene.view_settings.look,
            "exposure": round(float(scene.view_settings.exposure), 4),
            "gpu_backend": backend,
            "gpu_devices": gpus,
            "render_seconds": round(elapsed, 2),
            "png_path": str(png_path),
            "png_bytes": png_path.stat().st_size,
            "jpg_path": str(jpg_path),
            "jpg_bytes": jpg_path.stat().st_size,
        }
        json_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[RENDER] Done {stem}{args.suffix}: {elapsed:.2f}s | png={meta['png_bytes']}B | jpg={meta['jpg_bytes']}B", flush=True)


if __name__ == "__main__":
    main()
