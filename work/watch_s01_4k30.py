"""Small dependency-free S01 render monitor for scheduled CPU checks."""
import argparse, datetime, json, os, shutil, struct, time
from pathlib import Path

ROOT = Path(r"D:/alpine-mega-arch")
OUT = ROOT / "outputs/Alpine_Transit_30s/s01_4k30"
TOTAL = 75
WIDTH, HEIGHT = 3840, 2160

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def png_header(path):
    try:
        with path.open("rb") as fh:
            head = fh.read(33)
        if head[:8] != bytes((137,80,78,71,13,10,26,10)):
            return None
        width, height = struct.unpack(">II", head[16:24])
        return {"width": width, "height": height, "bit_depth": head[24], "bytes": path.stat().st_size}
    except (OSError, struct.error):
        return None

def luma_hint(row):
    vals = [row.get(k) for k in ("mean_luma", "p10", "p50", "p95", "std_luma", "clip_high_pct")]
    return vals if all(isinstance(v, (int, float)) for v in vals) else None

def progress_rows():
    path = OUT / "render_progress.jsonl"
    if not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            try:
                row = json.loads(line)
                if isinstance(row, dict):
                    rows.append(row)
            except json.JSONDecodeError:
                continue
    return rows

def active_pid():
    path = OUT / "render.pid"
    if not path.exists():
        return None, False
    try:
        pid = int(path.read_text(encoding="utf-8").strip())
        if os.name == "nt":
            import ctypes
            handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            alive = bool(handle)
            if handle:
                ctypes.windll.kernel32.CloseHandle(handle)
        else:
            os.kill(pid, 0)
            alive = True
        return pid, alive
    except (ValueError, OSError):
        return None, False

def inspect(args):
    rows = progress_rows()
    pngs = sorted(OUT.glob("frame_*.png"))
    errors, warnings, frames = [], [], []
    for path in pngs:
        info = png_header(path)
        if not info:
            errors.append(path.name + ":invalid_png")
            continue
        frames.append(path.name)
        if (info["width"], info["height"], info["bit_depth"]) != (WIDTH, HEIGHT, 8):
            errors.append(path.name + ":wrong_dimensions_or_depth")
        if info["bytes"] < 1024 * 1024:
            warnings.append(path.name + ":under_1MB")
    latest = {r['frame_idx']: r for r in rows if isinstance(r.get('frame_idx'),int) and 0<=r['frame_idx']<TOTAL}
    done_rows = []
    for index,row in latest.items():
        name = f'frame_{index+1:04d}.png'
        path = OUT / name
        if row.get('status') != 'done':
            errors.append(name + ':unfinished')
        elif name not in frames or path.stat().st_size != row.get('png_bytes'):
            errors.append(name + ':missing_or_mismatched_file')
        elif luma_hint(row) is None:
            errors.append(name + ':missing_luma')
        elif not any(e.startswith(name + ':') for e in errors):
            done_rows.append(row)
    for row in done_rows:
        hint = luma_hint(row)
        if hint:
            mean, p10, p50, p95, std, clip = hint
            if mean <= 0.5 or mean >= 254.5:
                warnings.append(f"frame_{int(row.get('frame_idx', -1))+1:04d}:near_black_or_white")
            if not all(isinstance(v, (int, float)) and v == v for v in hint):
                errors.append(f"frame_{int(row.get('frame_idx', -1))+1:04d}:nan_luma")
    pid, alive = active_pid()
    last_utc = rows[-1].get("utc") if rows else None
    stalled = False
    if last_utc:
        try:
            age = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(last_utc.replace("Z", "+00:00"))).total_seconds()
            stalled = age > 1800 and alive and len(done_rows) < TOTAL
            if age > 1800 and alive:
                warnings.append("no_progress_over_30_minutes")
        except ValueError:
            warnings.append("invalid_progress_timestamp")
    drive = shutil.disk_usage(OUT.drive or ROOT.drive)
    free_gb = drive.free / (1024 ** 3)
    if free_gb <= 10:
        warnings.append("disk_free_below_10GB")
    if args.verify_all and len(done_rows) >= TOTAL:
        for index in range(1, TOTAL + 1):
            if not (OUT / f"frame_{index:04d}.png").exists():
                errors.append(f"missing_frame_{index:04d}")
    ordered = sorted((r for r in done_rows if isinstance(r.get("mean_luma"), (int, float))),
                     key=lambda r: int(r.get("frame_idx", -1)))
    for left, right in zip(ordered, ordered[1:]):
        if abs(left["mean_luma"] - right["mean_luma"]) > 35.0:
            warnings.append(f"luma_jump_{int(right.get('frame_idx', -1))+1:04d}")
    if len(done_rows) >= TOTAL and not errors and not warnings:
        health = "COMPLETE"
    elif stalled:
        health = "STALLED"
    elif errors or warnings:
        health = "WARN"
    else:
        health = "OK"
    next_command = ("python -B work/render_s01_4k30.py --mode full30fps --width 3840 "
                    "--samples 24 --batch-size 5 --render")
    if done_rows:
        done = sorted({int(r.get("frame_idx", -1)) for r in done_rows if isinstance(r.get("frame_idx"), int)})
        if done:
            missing = [i for i in range(TOTAL) if i not in done]
            if missing:
                next_command += f" --start {missing[0]} --end {missing[-1]}"
            else:
                next_command = None
    return {"health": health, "done": len(done_rows), "total": TOTAL,
            "png_count": len(pngs), "active_pid": pid, "pid_alive": alive,
            "last_update_utc": last_utc, "disk_free_gb": round(free_gb, 2),
            "warnings": warnings, "errors": errors, "frames": frames,
            "resume_command": next_command, "utc": utc()}

def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--once", action="store_true")
    p.add_argument("--verify-all", action="store_true")
    args = p.parse_args(argv)
    result = inspect(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["health"] in ("WARN", "STALLED") else 0

if __name__ == "__main__":
    raise SystemExit(main())
