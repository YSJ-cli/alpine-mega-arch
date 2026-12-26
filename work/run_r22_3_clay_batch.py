"""Serial single-GPU 720p clay batch runner & 6-shot ffprobe verifier for R22.3.

Runs strictly sequentially on RTX 2070 SUPER without touching any protected files:
  1. python -B work/scout_s02_s05_clay.py render   (S02 60f + S05 150f)
  2. python -B work/scout_s06_v2_clay.py render    (S06 150f)
  3. python -B work/scout_s01_v2_preview.py clay   (S01 75f)
Then verifies all 6 v2 720p clay MP4s with ffprobe and checks temp dirs / processes.
"""
from __future__ import annotations

import datetime
import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(r"D:\alpine-mega-arch")
TRAILER = ROOT / "outputs" / "Alpine_Transit_30s" / "trailer_r22"
OUT_DIR = TRAILER / "clay_720p_v2"
LOG_PATH = OUT_DIR / "batch_clay_720p.log"
SUMMARY_PATH = OUT_DIR / "batch_clay_720p_summary.json"

STEPS = [
    {
        "id": "step1_s02_s05",
        "label": "S02 (60f) + S05 (150f)",
        "cmd": [sys.executable, "-B", str(ROOT / "work" / "scout_s02_s05_clay.py"), "render"],
        "tmp_dir": ROOT / ".tmp_s02_s05_clay",
        "progress_dirs": [
            ("S02", ROOT / ".tmp_s02_s05_clay" / "frames_S02", 60),
            ("S05", ROOT / ".tmp_s02_s05_clay" / "frames_S05", 150),
        ],
        "expected_outputs": [
            OUT_DIR / "S02_v2_clay_720p_30fps.mp4",
            OUT_DIR / "S05_v2_clay_720p_30fps.mp4",
        ],
    },
    {
        "id": "step2_s01",
        "label": "S01 (75f clay)",
        "cmd": [sys.executable, "-B", str(ROOT / "work" / "scout_s01_v2_preview.py"), "clay"],
        "tmp_dir": ROOT / ".tmp_s01_v2",
        "progress_dirs": [
            ("S01", ROOT / ".tmp_s01_v2" / "frames720", 75),
        ],
        "expected_outputs": [
            TRAILER / "s01_v2_preview" / "S01_v2_clay_720p_30fps.mp4",
        ],
    },
]

ALL_SIX_SHOTS = [
    ("S01", TRAILER / "s01_v2_preview" / "S01_v2_clay_720p_30fps.mp4", 75, 2.50),
    ("S02", OUT_DIR / "S02_v2_clay_720p_30fps.mp4", 60, 2.00),
    ("S03", TRAILER / "s03_v2_redbox_3s_clay" / "S03_v2_redbox_3s_clay_720p_30fps.mp4", 90, 3.00),
    ("S04", TRAILER / "s04_v2_clay_preview" / "S04_v2_clay_720p_30fps.mp4", 90, 3.00),
    ("S05", OUT_DIR / "S05_v2_clay_720p_30fps.mp4", 150, 5.00),
    ("S06", OUT_DIR / "S06_v2_clay_720p_30fps.mp4", 150, 5.00),
]


def now_str() -> str:
    return datetime.datetime.now().strftime("%H:%M:%S")


def count_blender_processes() -> int:
    out = subprocess.check_output(
        ["tasklist", "/FI", "IMAGENAME eq blender.exe", "/NH"],
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return sum(1 for line in out.splitlines() if line.lower().startswith("blender.exe"))


def format_progress(progress_dirs) -> str:
    parts = []
    for name, folder, total in progress_dirs:
        cnt = sum(1 for _ in folder.glob("f*.png")) if folder.is_dir() else 0
        parts.append(f"{name}={cnt}/{total}")
    return " ".join(parts)


def run_step(idx: int, step: dict, log_fh) -> dict:
    def emit(msg: str) -> None:
        line = f"[{now_str()}] {msg}"
        print(line, flush=True)
        log_fh.write(line + "\n")
        log_fh.flush()

    blenders = count_blender_processes()
    if blenders > 0:
        raise RuntimeError(f"Refusing to start {step['id']}: {blenders} blender.exe process(es) already running.")

    emit(f"=== STEP {idx}/{len(STEPS)} START: {step['label']} ===")
    emit("CMD: " + " ".join(step["cmd"]))
    t0 = time.monotonic()

    proc = subprocess.Popen(
        step["cmd"],
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=subprocess.CREATE_NO_WINDOW,
    )

    tail: list[str] = []
    lock = threading.Lock()

    def reader() -> None:
        assert proc.stdout is not None
        for raw in proc.stdout:
            s = raw.rstrip()
            if not s:
                continue
            with lock:
                tail.append(s)
                if len(tail) > 60:
                    del tail[:-60]
                log_fh.write(s + "\n")
                log_fh.flush()
            print(s, flush=True)

    t = threading.Thread(target=reader, daemon=True)
    t.start()

    next_hb = t0 + 30.0
    while proc.poll() is None:
        now = time.monotonic()
        if now >= next_hb:
            elapsed = int(now - t0)
            prog = format_progress(step["progress_dirs"])
            bl = count_blender_processes()
            emit(f"[HEARTBEAT] Step {idx}/{len(STEPS)} {step['label']} elapsed={elapsed}s blender_procs={bl} | {prog}")
            next_hb = now + 30.0
        time.sleep(2.0)

    t.join(timeout=10.0)
    elapsed_s = round(time.monotonic() - t0, 2)
    rc = proc.returncode
    emit(f"=== STEP {idx}/{len(STEPS)} END: rc={rc} elapsed={elapsed_s}s ===")
    if rc != 0:
        raise RuntimeError(
            f"Step {step['id']} failed with exit code {rc} after {elapsed_s}s.\nLast lines:\n"
            + "\n".join(tail[-25:])
        )

    for out_path in step["expected_outputs"]:
        if not out_path.is_file() or out_path.stat().st_size < 10_000:
            raise RuntimeError(f"Expected output missing or too small: {out_path}")

    return {
        "id": step["id"],
        "label": step["label"],
        "exit_code": rc,
        "elapsed_s": elapsed_s,
        "tmp_exists_after": step["tmp_dir"].exists(),
        "outputs": [str(p) for p in step["expected_outputs"]],
    }


def probe_video(path: Path) -> dict:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise FileNotFoundError("ffprobe not found in PATH")
    raw = subprocess.check_output(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height,pix_fmt,avg_frame_rate,nb_frames,duration,color_space,color_transfer,color_primaries",
            "-of",
            "json",
            str(path),
        ],
        text=True,
        encoding="utf-8",
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    stream = json.loads(raw)["streams"][0]
    stream["bytes"] = path.stat().st_size
    return stream


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    batch_t0 = time.monotonic()
    step_results = []

    with LOG_PATH.open("w", encoding="utf-8") as log_fh:
        for idx, step in enumerate(STEPS, start=1):
            res = run_step(idx, step, log_fh)
            step_results.append(res)

        leftover_tmps = [str(s["tmp_dir"]) for s in STEPS if s["tmp_dir"].exists()]
        remaining_blenders = count_blender_processes()

        six_shots = []
        all_ok = (len(leftover_tmps) == 0) and (remaining_blenders == 0)
        for shot_name, mp4_path, exp_frames, exp_dur in ALL_SIX_SHOTS:
            if not mp4_path.is_file():
                all_ok = False
                six_shots.append({"shot": shot_name, "path": str(mp4_path), "exists": False, "ok": False})
                continue
            info = probe_video(mp4_path)
            nb = int(info.get("nb_frames", 0))
            dur = float(info.get("duration", 0.0))
            ok = (
                info.get("codec_name") == "h264"
                and int(info.get("width", 0)) == 1280
                and int(info.get("height", 0)) == 720
                and info.get("pix_fmt") == "yuv420p"
                and info.get("avg_frame_rate") == "30/1"
                and nb == exp_frames
                and abs(dur - exp_dur) < 0.02
                and info.get("color_space") == "bt709"
                and info.get("color_transfer") == "bt709"
                and info.get("color_primaries") == "bt709"
            )
            all_ok = all_ok and ok
            six_shots.append(
                {
                    "shot": shot_name,
                    "path": str(mp4_path),
                    "exists": True,
                    "bytes": info["bytes"],
                    "width": int(info["width"]),
                    "height": int(info["height"]),
                    "fps": info["avg_frame_rate"],
                    "nb_frames": nb,
                    "duration_s": round(dur, 3),
                    "codec": info["codec_name"],
                    "pix_fmt": info["pix_fmt"],
                    "color_space": info.get("color_space"),
                    "color_transfer": info.get("color_transfer"),
                    "color_primaries": info.get("color_primaries"),
                    "ok": ok,
                }
            )

        summary = {
            "completed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "total_elapsed_s": round(time.monotonic() - batch_t0, 2),
            "all_ok": all_ok,
            "leftover_tmps": leftover_tmps,
            "remaining_blender_processes": remaining_blenders,
            "steps": step_results,
            "six_shots": six_shots,
        }
        SUMMARY_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        print("\n=== ALL 6 V2 CLAY 720P MP4 VERIFICATION ===", flush=True)
        print("| Shot | Frames | Duration | Resolution | Codec/Color | Size (MB) | Status |", flush=True)
        print("|---|---:|---:|---|---|---:|---|", flush=True)
        for s in six_shots:
            mb = s.get("bytes", 0) / (1024 * 1024)
            print(
                f"| {s['shot']} | {s.get('nb_frames')} | {s.get('duration_s')}s | "
                f"{s.get('width')}x{s.get('height')}@{s.get('fps')} | "
                f"{s.get('codec')}/{s.get('pix_fmt')}/{s.get('color_space')} | "
                f"{mb:.2f} | {'PASS' if s['ok'] else 'FAIL'} |",
                flush=True,
            )
        print(f"Summary saved: {SUMMARY_PATH}", flush=True)
        if not all_ok:
            raise SystemExit("Verification failed; inspect summary JSON.")


if __name__ == "__main__":
    main()
