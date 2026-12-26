"""Fast 720p OPTIX clay animatic renderer (read-only against R22.1 master)."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from types import SimpleNamespace


ROOT = Path(r"D:\alpine-mega-arch")
WORK = ROOT / "work"
MASTER = ROOT / "outputs" / "Alpine_Transit_30s" / "MX_assets_r22_1_master_30fps.blend"
OUT_DIR = ROOT / "outputs" / "Alpine_Transit_30s" / "trailer_r22" / "clay_720p_review"
TMP = ROOT / ".tmp_clay720"
BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
VALID_SHOTS = ("S02", "S03", "S04", "S05", "S06")


def isolated_env() -> dict[str, str]:
    TMP.mkdir(parents=True, exist_ok=True)
    mapping = {
        "TEMP": TMP,
        "TMP": TMP,
        "TMPDIR": TMP,
        "HOME": TMP / "home",
        "USERPROFILE": TMP / "home",
        "APPDATA": TMP / "appdata",
        "LOCALAPPDATA": TMP / "localappdata",
        "XDG_CACHE_HOME": TMP / "xdg_cache",
        "XDG_CONFIG_HOME": TMP / "xdg_config",
        "XDG_DATA_HOME": TMP / "xdg_data",
        "XDG_STATE_HOME": TMP / "xdg_state",
        "BLENDER_USER_RESOURCES": TMP / "blender_user_resources",
        "BLENDER_USER_CONFIG": TMP / "blender_user_config",
        "BLENDER_USER_DATAFILES": TMP / "blender_user_datafiles",
        "BLENDER_USER_SCRIPTS": TMP / "blender_user_scripts",
        "BLENDER_USER_EXTENSIONS": TMP / "blender_user_extensions",
        "BLENDER_USER_CACHE": TMP / "blender_user_cache",
        "OPTIX_CACHE_PATH": TMP / "optix_cache_path",
        "CUDA_CACHE_PATH": TMP / "cuda_cache_path",
        "__GL_SHADER_DISK_CACHE_PATH": TMP / "gl_shader_cache",
    }
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    for key, path in mapping.items():
        path.mkdir(parents=True, exist_ok=True)
        env[key] = str(path)
    return env


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Fast 720p OPTIX clay animatic renderer")
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--shot", choices=VALID_SHOTS)
    ap.add_argument("--shots", nargs="+", choices=VALID_SHOTS, default=["S02", "S05", "S06"])
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--backend", default="OPTIX", choices=("OPTIX", "CUDA"))
    ap.add_argument("--tile", type=int, default=512)
    return ap.parse_args(argv)


def worker(a: argparse.Namespace) -> None:
    import bpy

    if str(WORK) not in sys.path:
        sys.path.insert(0, str(WORK))
    import r22_pipeline as p
    import render_trailer_r22 as r22

    assert bpy.app.background and bpy.app.version == (5, 3, 1) and a.shot in VALID_SHOTS
    assert Path(bpy.data.filepath).resolve() == MASTER.resolve()
    assert all(Path(os.environ[k]).resolve() == TMP.resolve() for k in ("TEMP", "TMP", "TMPDIR"))
    fp = bpy.context.preferences.filepaths
    fp.use_auto_save_temporary_files = False
    fp.save_version = 0
    fp.temporary_directory = str(TMP)
    assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP.resolve())
    shot = a.shot
    scene = bpy.context.scene
    spec = p.SHOTS[shot]
    scene.timeline_markers.clear()
    scene.camera = bpy.data.objects[spec.camera]
    for obj in p.pelting(scene):
        for prop in ("hide_render", "hide_viewport"):
            obj.driver_remove(prop)
            setattr(obj, prop, True)
    ridge = bpy.data.collections[p.RIDGE]
    ridge.hide_render = ridge.hide_viewport = not spec.ridge
    scout = r22.look_functions(scene)
    scout.clay()
    assert all(v.material_override for v in scene.view_layers)
    for obj in scene.objects:
        if obj.type == "VOLUME" or obj.name.startswith("R21 / OTS Ridge Spindrift") or obj.get("r22_atmosphere"):
            obj.hide_viewport = obj.hide_render = True
    bpy.context.view_layer.update()

    ns = SimpleNamespace(
        backend=a.backend,
        width=a.width,
        height=a.height,
        batch_size=2,
        samples=a.samples,
        adaptive_threshold=0.05,
        tile=a.tile,
    )
    device = r22.configure(scene, ns)

    r = scene.render
    cy = scene.cycles
    r.use_persistent_data = True
    r.use_motion_blur = True
    r.film_transparent = False
    cy.max_bounces = 3
    cy.diffuse_bounces = 2
    cy.glossy_bounces = 1
    cy.transmission_bounces = 0
    cy.volume_bounces = 0
    cy.transparent_max_bounces = 2
    cy.denoising_prefilter = "FAST"
    if hasattr(cy, "denoising_use_gpu"):
        cy.denoising_use_gpu = False

    if shot == "S05":
        ld = bpy.data.lights.new("Clay720 / B07 Hangar Fill", type="AREA")
        ld.energy = 60000.0
        ld.color = (0.95, 0.97, 1.0)
        ld.size = 36.0
        ob = bpy.data.objects.new("Clay720 / B07 Hangar Fill", ld)
        ob.location = (-32.0, -384.0, 88.0)
        ob.rotation_euler = (0.0, 0.0, 0.0)
        scene.collection.objects.link(ob)
        bpy.context.view_layer.update()

    frames_dir = TMP / f"frames_{shot}"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)

    count = p.SHOTS[shot].count
    t0 = time.monotonic()
    print(f"[CLAY720] START shot={shot} count={count} {a.width}x{a.height} spp={a.samples} device={device}", flush=True)
    for i in range(count):
        src = p.set_time(scene, shot, i)
        if shot == "S05" and i == 0:
            bpy.context.view_layer.update()
        out_png = frames_dir / f"frame_{i + 1:04d}.png"
        scene.render.filepath = str(out_png)
        ti = time.monotonic()
        res = bpy.ops.render.render(write_still=True)
        dt = time.monotonic() - ti
        assert "FINISHED" in res and out_png.exists() and out_png.stat().st_size > 1000
        if i == 0 or (i + 1) % 10 == 0 or i + 1 == count:
            elapsed = time.monotonic() - t0
            avg = elapsed / (i + 1)
            print(
                f"[CLAY720] {shot} frame {i + 1}/{count} src={src:.3f} "
                f"dt={dt:.2f}s avg={avg:.2f}s elapsed={elapsed:.1f}s bytes={out_png.stat().st_size}",
                flush=True,
            )
    total = time.monotonic() - t0
    print(f"[CLAY720] DONE shot={shot} total_render_s={total:.2f}", flush=True)


def encode_and_probe(shot: str, count: int, width: int, height: int, frames_dir: Path) -> dict:
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise FileNotFoundError("ffmpeg and ffprobe are required")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    dest = OUT_DIR / f"{shot}_clay_720p_30fps.mp4"
    tmp_mp4 = TMP / dest.name
    tmp_mp4.unlink(missing_ok=True)
    cmd = [
        ffmpeg,
        "-nostdin",
        "-loglevel",
        "error",
        "-y",
        "-framerate",
        "30",
        "-start_number",
        "1",
        "-i",
        str(frames_dir / "frame_%04d.png"),
        "-frames:v",
        str(count),
        "-an",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
        "-c:v",
        "libx264",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-x264-params",
        "colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-movflags",
        "+faststart",
        str(tmp_mp4),
    ]
    kwargs = dict(cwd=str(TMP), creationflags=subprocess.CREATE_NO_WINDOW)
    subprocess.run(cmd, check=True, **kwargs)
    probe_out = subprocess.check_output(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height,pix_fmt,avg_frame_rate,nb_frames,duration,color_space,color_transfer,color_primaries,bit_rate",
            "-of",
            "json",
            str(tmp_mp4),
        ],
        **kwargs,
    )
    info = json.loads(probe_out)["streams"][0]
    assert int(info["nb_frames"]) == count, info
    assert info["avg_frame_rate"] == "30/1", info
    assert (int(info["width"]), int(info["height"])) == (width, height), info
    assert info["codec_name"] == "h264" and info["pix_fmt"] == "yuv420p", info
    assert all(info.get(k) == "bt709" for k in ("color_space", "color_transfer", "color_primaries")), info
    os.replace(tmp_mp4, dest)
    return {
        "shot": shot,
        "mp4": str(dest),
        "bytes": dest.stat().st_size,
        "nb_frames": int(info["nb_frames"]),
        "duration_s": float(info["duration"]),
        "width": int(info["width"]),
        "height": int(info["height"]),
        "codec": info["codec_name"],
        "pix_fmt": info["pix_fmt"],
        "color": {k: info[k] for k in ("color_space", "color_transfer", "color_primaries")},
        "bit_rate": int(info["bit_rate"]) if info.get("bit_rate") else None,
    }


def host(a: argparse.Namespace) -> None:
    if str(WORK) not in sys.path:
        sys.path.insert(0, str(WORK))
    import r22_pipeline as p

    assert BLENDER.exists(), f"Missing Blender: {BLENDER}"
    assert MASTER.exists(), f"Missing master: {MASTER}"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = OUT_DIR / "clay_720p_manifest.json"
    manifest: dict = {"master": str(MASTER), "width": a.width, "height": a.height, "samples": a.samples, "shots": {}}
    if manifest_path.exists():
        try:
            old = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(old, dict) and isinstance(old.get("shots"), dict):
                manifest["shots"] = old["shots"]
        except (OSError, json.JSONDecodeError):
            pass

    env = isolated_env()
    try:
        for shot in a.shots:
            count = p.SHOTS[shot].count
            frames_dir = TMP / f"frames_{shot}"
            cmd = [
                str(BLENDER),
                "-b",
                "--factory-startup",
                "--offline-mode",
                "--disable-autoexec",
                "--disable-crash-handler",
                "--disable-abort-handler",
                "--python-exit-code",
                "9",
                str(MASTER),
                "-P",
                str(Path(__file__).resolve()),
                "--",
                "--worker",
                "--shot",
                shot,
                "--width",
                str(a.width),
                "--height",
                str(a.height),
                "--samples",
                str(a.samples),
                "--backend",
                a.backend,
                "--tile",
                str(a.tile),
            ]
            t0 = time.monotonic()
            print(f"[CLAY720] HOST launching {shot} ({count} frames)...", flush=True)
            with subprocess.Popen(
                cmd,
                env=env,
                cwd=str(ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            ) as proc:
                assert proc.stdout is not None
                for raw in proc.stdout:
                    line = raw.decode("utf-8", "replace").rstrip()
                    if line and not line.startswith("Fra:"):
                        print(line, flush=True)
                rc = proc.wait()
            if rc != 0:
                raise subprocess.CalledProcessError(rc, cmd)
            entry = encode_and_probe(shot, count, a.width, a.height, frames_dir)
            entry["wall_seconds"] = round(time.monotonic() - t0, 2)
            manifest["shots"][shot] = entry
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            shutil.rmtree(frames_dir, ignore_errors=True)
            print(f"[CLAY720] HOST READY {shot}: {entry['mp4']} ({entry['bytes']} B, {entry['wall_seconds']}s)", flush=True)
    finally:
        if TMP.exists():
            shutil.rmtree(TMP, ignore_errors=True)
        assert not TMP.exists(), f"Failed to clean {TMP}"
        print("[CLAY720] CLEANED .tmp_clay720", flush=True)


def main() -> None:
    embedded = "bpy" in sys.modules
    argv = sys.argv[sys.argv.index("--") + 1 :] if embedded else None
    a = parse_args(argv)
    if a.worker:
        if not embedded:
            raise SystemExit("Worker must run inside Blender")
        worker(a)
    else:
        if embedded:
            raise SystemExit("Run host with python -B")
        host(a)


if __name__ == "__main__":
    main()
