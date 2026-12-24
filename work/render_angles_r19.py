"""Read-only angle renderer, Blender 5.3.1. Use --factory-startup --disable-autoexec.
Run with TEMP/TMP and Blender's temp directory redirected to D:/alpine-mega-arch/.tmp.
Example: -P work/render_angles_r19.py -- --angles 01,02,03,04,05,06 --format PNG8
"""
import argparse
import os
import json
import sys
import time
from pathlib import Path

import bpy

ROOT = Path('D:/alpine-mega-arch')
SHUTTER_TABLE = {"01": 0.28, "02": 0.30, "03": 0.42, "04": 0.34, "05": 0.28, "06": 0.26}
FORMATS = {'EXR16':('OPEN_EXR','16','.exr'),'PNG16':('PNG','16','.png'),'PNG8':('PNG','8','.png')}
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
    order = (preferred_backend,)
    selected_backend = None
    enabled_devices = []
    for backend in order:
        try:
            cprefs.compute_device_type = backend
            cprefs.get_devices()
            gpus = [d for d in cprefs.devices if d.type == backend]
            if gpus:
                gpus = [next((d for d in gpus if '2070 SUPER' in d.name), gpus[0])]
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


def setup_format(scene, fmt):
    im = scene.render.image_settings
    im.file_format, depth, ext = FORMATS[fmt]
    im.color_mode, im.color_depth = 'RGB', depth
    im.color_management = 'FOLLOW_SCENE'
    if fmt=='EXR16':
        im.exr_codec = 'ZIP'
        im.use_preview = False
        im.linear_colorspace_settings.name = 'Linear Rec.709'
    return ext


def image_state(scene):
    im, view = scene.render.image_settings, scene.view_settings
    return (im.file_format, im.color_mode, im.color_depth, im.compression, im.quality, im.exr_codec,
            im.use_preview, im.color_management, im.linear_colorspace_settings.name,
            scene.display_settings.display_device, view.view_transform, view.look, view.exposure, view.gamma,
            view.use_curve_mapping, view.use_white_balance, scene.render.dither_intensity)


def save_jpg_copy(scene, main_path: Path, jpg_path: Path, quality: int = 95):
    """EXR is scene linear. Preserve the display values of already graded PNGs."""
    im, view = scene.render.image_settings, scene.view_settings
    saved = image_state(scene)
    img = bpy.data.images.load(str(main_path),check_existing=False)
    try:
        source = img.colorspace_settings.name
        if main_path.suffix.lower()=='.exr':
            if not img.is_float or source!='Linear Rec.709':
                raise ValueError(f'Expected a linear Rec.709 EXR, got {source}, float={img.is_float}')
            assert (view.view_transform,view.look)==('AgX','AgX - High Contrast')
        else:
            img.colorspace_settings.name = 'Non-Color'
            scene.display_settings.display_device = 'sRGB'
            view.view_transform, view.look, view.exposure, view.gamma = 'Raw','None',0.,1.
            view.use_curve_mapping = view.use_white_balance = False
            scene.render.dither_intensity = 0.
        im.file_format, im.color_mode, im.quality = 'JPEG','RGB',quality
        im.color_management = 'FOLLOW_SCENE'
        preview = dict(source=source,interpretation=img.colorspace_settings.name,view=view.view_transform,
                       look=view.look,exposure=round(view.exposure,4),gamma=view.gamma,quality=quality)
        img.save_render(str(jpg_path),scene=scene)
        return preview
    finally:
        bpy.data.images.remove(img)
        (im.file_format, im.color_mode, im.color_depth, im.compression, im.quality, im.exr_codec,
         im.use_preview, im.color_management, im.linear_colorspace_settings.name,
         scene.display_settings.display_device, view.view_transform, view.look, view.exposure, view.gamma,
         view.use_curve_mapping, view.use_white_balance, scene.render.dither_intensity) = saved
        assert image_state(scene)==saved, (image_state(scene),saved)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--angles", default="03,04", help="Comma-separated angle codes (01..06)")
    p.add_argument("--samples", type=int, default=96)
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--height", type=int, default=1080)
    p.add_argument("--adaptive-threshold", type=float, default=0.015)
    p.add_argument("--shutter", type=float, default=None)
    p.add_argument("--format", choices=tuple(FORMATS), default="PNG8")
    p.add_argument("--backend", default="CUDA", choices=["CUDA", "OPTIX"])
    p.add_argument("--denoiser", default="OPENIMAGEDENOISE", choices=["OPENIMAGEDENOISE", "OPTIX"])
    p.add_argument("--tile-size", type=int, default=512)
    p.add_argument("--out-dir", default=r"D:\alpine-mega-arch\outputs\Alpine_Transit_30s\angles_r19_step5")
    p.add_argument("--suffix", default="_r19_s5")
    return p.parse_args(argv)


def main():
    args = parse_args()
    assert bpy.app.version==(5,3,1) and Path(bpy.app.tempdir).resolve().is_relative_to(ROOT/'.tmp')
    assert all(Path(os.environ[k]).resolve()==ROOT/'.tmp' for k in ('TEMP','TMP'))
    out_dir = Path(args.out_dir).resolve()
    if not out_dir.is_relative_to(ROOT) or any(c in args.suffix for c in '/\\:'):
        raise ValueError('Use a project-local output directory and a plain filename suffix.')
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
    assert vdb_ok == 17
    backend, gpus = configure_cycles_gpu(scene, args.backend)
    r = scene.render
    cyc = scene.cycles
    r.resolution_x = args.width
    r.resolution_y = args.height
    r.resolution_percentage = 100
    r.use_motion_blur = True
    ext = setup_format(scene,args.format)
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
        shutter = SHUTTER_TABLE[code] if args.shutter is None else args.shutter
        r.motion_blur_shutter = shutter
        scene.frame_set(frame)
        scene.camera = cam
        assert abs(r.motion_blur_shutter-shutter)<1e-6
        main_path = out_dir / f"{stem}{args.suffix}{ext}"
        jpg_path = out_dir / f"{stem}{args.suffix}.jpg"
        json_path = out_dir / f"{stem}{args.suffix}.json"
        r.filepath = str(main_path)
        print(
            f"[RENDER] Angle {code}: {stem}{args.suffix} | cam={cam_name} | f{frame} | shutter={shutter} {args.format} | "
            f"cm={scene.view_settings.view_transform}/{scene.view_settings.look} exp={scene.view_settings.exposure:.3f}",
            flush=True,
        )
        t0 = time.time()
        result = bpy.ops.render.render(write_still=True)
        assert "FINISHED" in result and scene.camera==cam
        elapsed = time.time() - t0
        preview = save_jpg_copy(scene, main_path, jpg_path, quality=95)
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
            "shutter": shutter,
            "shutter_source": "table" if args.shutter is None else "override",
            "format": args.format,
            "color_depth": r.image_settings.color_depth,
            "color_mode": r.image_settings.color_mode,
            "exr_codec": r.image_settings.exr_codec if args.format=='EXR16' else None,
            "preview": preview,
            "image_settings_restored": True,
            "temp": bpy.app.tempdir,
            "view_transform": scene.view_settings.view_transform,
            "look": scene.view_settings.look,
            "exposure": round(float(scene.view_settings.exposure), 4),
            "gpu_backend": backend,
            "gpu_devices": gpus,
            "render_seconds": round(elapsed, 2),
            "main_path": str(main_path),
            "main_bytes": main_path.stat().st_size,
            "jpg_path": str(jpg_path),
            "jpg_bytes": jpg_path.stat().st_size,
        }
        if ext=='.png':
            meta.update(png_path=meta['main_path'], png_bytes=meta['main_bytes'])
        json_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[RENDER] Done {stem}{args.suffix}: {elapsed:.2f}s | main={meta['main_bytes']}B | jpg={meta['jpg_bytes']}B", flush=True)


if __name__ == "__main__":
    main()
