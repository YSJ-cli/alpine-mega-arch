"""Read-only R22 monitor. One JSON record per poll for DeepSeek V4.1 Flash.
Select the production namespace using --mode, --width and --samples. No network or process access.
"""
import argparse
import datetime
import json
from pathlib import Path
import shutil
import sys
import time
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import r22_pipeline as p
import render_trailer_r22 as render


def inspect(a):
    errors,warnings = [],[]
    active = None
    try:
        active = p.read(p.safe(a.out/'active.json'))
        if active['shot'] not in a.shots:
            active = None
    except FileNotFoundError:
        pass
    except (KeyError,OSError,ValueError,TypeError):
        errors.append('invalid_active_record')
        active = None
    try:
        records = render.rows(a)
    except (ValueError,KeyError,TypeError,OSError):
        errors.append('invalid_progress_log')
        records = {}
    details = {}
    done = total = output_done = output_total = 0
    valid = set()
    last = None
    for shot in a.shots:
        layers = {}
        for layer,(lo,hi) in p.layers(shot).items():
            complete = 0
            previous = None
            missing = []
            for i in range(lo,hi+1):
                key = (shot,layer,i)
                file = render.png(a,key)
                if key not in records:
                    missing.append(i)
                    if file.exists() and not active:
                        warnings.append([*key,'unlogged_png'])
                    continue
                row = records[key]
                if not render.valid(a,key,records,full=a.verify_all):
                    missing.append(i)
                    errors.append([*key,'invalid_png_or_metadata'])
                    continue
                valid.add(key)
                complete += 1
                if row['mean_luma']<=.5 or row['mean_luma']>=254.5:
                    warnings.append([*key,'near_black_or_white'])
                if previous and i==previous['frame_idx']+1 and abs(row['mean_luma']-previous['mean_luma'])>35:
                    warnings.append([*key,'luma_jump'])
                if row.get('utc') and (last is None or row['utc']>last['utc']):
                    last = row
                previous = row
            done += complete
            total += hi-lo+1
            layers[layer] = dict(done=complete,total=hi-lo+1,next_index=missing[0] if missing else None)
            if a.verify_all:
                layers[layer]['missing_indices'] = missing
        ready = sum(all(job in valid for job in render.inputs(shot,i)) for i in range(p.SHOTS[shot].count))
        details[shot] = dict(layers=layers,ready_output_frames=ready,output_frames=p.SHOTS[shot].count)
        output_done += ready
        output_total += p.SHOTS[shot].count
    now = datetime.datetime.now(datetime.timezone.utc)
    age = None
    if active:
        try:
            recent = max(active['started_utc'],last['utc'] if last else '')
            age = round((now-datetime.datetime.fromisoformat(recent)).total_seconds()/60,2)
        except (KeyError,TypeError,ValueError):
            errors.append('invalid_progress_time')
    free = round(shutil.disk_usage(p.ROOT).free/2**30,2)
    if free<10:
        warnings.append('disk_free_under_10_GiB')
    if age is not None and age>=a.stall_minutes and done<total:
        health = 'STALLED'
    elif errors or warnings:
        health = 'WARN'
    elif done==total:
        health = 'COMPLETE'
    elif active:
        health = 'RUNNING'
    else:
        health = 'PARTIAL' if done else 'PENDING'
    return dict(health=health,shot=a.shot,mode=a.mode,size=[a.width,a.height],samples=a.samples,
                done=done,total=total,ready_output_frames=output_done,output_frames=output_total,
                shots=details,active=active,last_update_utc=last['utc'] if last else None,
                last_mean_luma=last['mean_luma'] if last else None,minutes_without_progress=age,
                stall_minutes=a.stall_minutes,verify_all=a.verify_all,disk_free_gib=free,
                warnings=warnings,errors=errors,utc=now.isoformat())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    render.options(parser)
    parser.add_argument('--watch',action='store_true')
    parser.add_argument('--interval',type=float,default=60)
    parser.add_argument('--stall-minutes',type=float,default=30)
    a = render.resolve(parser,parser.parse_args(argv))
    if a.interval<=0 or a.stall_minutes<=0:
        parser.error('interval and stall-minutes must be positive')
    while True:
        state = inspect(a)
        print(json.dumps(state,ensure_ascii=False,allow_nan=False),flush=True)
        if not a.watch or state['health']=='COMPLETE':
            return int(state['health'] in ('WARN','STALLED'))
        time.sleep(a.interval)


if __name__=='__main__':
    raise SystemExit(main())
