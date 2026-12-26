"""R20.2 serial entry points. Use project-local TEMP, TMP and python -B."""
from pathlib import Path
import os, sys, hashlib, shutil, subprocess
from build_r20_blizzard import ROOT, BASE, OUT, TMP, SRC, DST, AUDIT, read, save, baselines

BLENDER = Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
WORK = ROOT/'work'
ARCHIVE = OUT/'review_r20_1'
TRIAL = OUT/'review_r20_2_pass1'
GUARD = OUT/'r20_2_protected.json'


def sha(p):
    with p.open('rb') as src:
        return hashlib.file_digest(src, 'sha256').hexdigest()


def snapshot():
    paths = [BASE/r['Name'] for r in baselines()] + [WORK/f'render_angles_r{i}.py' for i in (17,19)]
    return {str(p): dict(length=p.stat().st_size, mtime_ns=p.stat().st_mtime_ns, sha256=sha(p)) for p in paths}


def archive():
    before = snapshot()
    assert not GUARD.exists() and not ARCHIVE.exists()
    audit = read(AUDIT)
    assert audit['baseline_after'] == baselines() and audit['reopened']['frames_checked'] == 720
    assert audit['output_bytes'] == DST.stat().st_size and audit['target'] == str(DST)
    assert audit['revision']=='R20.1' and audit['blend_sha256']==sha(DST)
    assert read(OUT/'r20_1_protected.json')['after']==before
    files = [AUDIT, OUT/'R20_review.md', OUT/'comparison.json']
    for i in range(1,7):
        code = f'{i:02}'
        meta = audit['render'][code]
        p = OUT/(meta['stem']+'_r20.json')
        assert read(p) == meta and p.name.startswith('angle'+code+'_')
        files.append(p)
        for ext in ('png','jpg'):
            img = p.with_suffix('.'+ext)
            assert img.stat().st_size == meta[ext+'_bytes']
            files.append(img)
    assert len(set(files)) == 21 and all(p.resolve()==p and p.parent==OUT for p in files)
    ARCHIVE.mkdir()
    checks = {p.name:sha(p) for p in files}
    for p in files:
        shutil.copy2(p, ARCHIVE/p.name)
    assert all(sha(ARCHIVE/k)==h for k,h in checks.items())
    save(GUARD, dict(before=before, archive=checks))
    print('21 files archived and verified. 10 protected fingerprints recorded.', flush=True)


def check():
    guard = read(GUARD)
    assert len(guard['archive'])==21 and all(sha(ARCHIVE/k)==h for k,h in guard['archive'].items())
    prior=read(OUT/'r20_1_protected.json')
    assert prior['after']==guard['before'] and len(prior['archive'])==21
    assert all(sha(OUT/'review_r20_0'/k)==h for k,h in prior['archive'].items())
    guard['after']=snapshot()
    assert guard['before']==guard['after']
    return guard


def env_setup():
    assert all(Path(os.environ[k]).resolve()==TMP for k in ('TEMP','TMP'))
    assert TMP.resolve()==TMP and not TMP.is_symlink() and not TMP.is_junction()
    TMP.mkdir(exist_ok=True)
    for key in ('TEMP','TMP','TMPDIR','USERPROFILE','APPDATA','LOCALAPPDATA','XDG_CACHE_HOME',
                'BLENDER_USER_RESOURCES','BLENDER_USER_CONFIG','BLENDER_USER_DATAFILES','BLENDER_USER_SCRIPTS',
                'BLENDER_USER_EXTENSIONS','CUDA_CACHE_PATH','OPTIX_CACHE_PATH','OIIO_CACHE_PATH','BLENDER_USER_CACHE','XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_STATE_HOME'):
        p = TMP if key in ('TEMP','TMP','TMPDIR') else TMP/key.lower()
        p.mkdir(exist_ok=True)
        os.environ[key] = str(p)
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'


def blender(mode):
    src = SRC if mode=='build' else DST
    args = [str(BLENDER), '-b', '--factory-startup', '--offline-mode', '--disable-autoexec',
            '--python-exit-code', '9', str(src), '-P']
    if mode in ('trial','render'):
        out = TRIAL if mode=='trial' else OUT
        out.mkdir(exist_ok=True)
        assert out.resolve()==out
        angles = '03,04,06' if mode=='trial' else '01,02,03,04,05,06'
        args += [str(WORK/'render_angles_r19.py'), '--', '--angles', angles, '--samples','16','--width','960',
                 '--height','540','--adaptive-threshold','0.02','--format','PNG8','--backend','CUDA',
                 '--denoiser','OPENIMAGEDENOISE','--tile-size','512','--out-dir',str(out),'--suffix','_r20']
        log = out/'png8.log'
    else:
        args += [str(WORK/'build_r20_blizzard.py'), '--', mode]
        log = OUT/f'{mode}.log'
    if mode=='build':
        check()
        if DST.exists():
            a = read(AUDIT)
            assert DST.resolve()==DST and DST.parent==BASE and not DST.is_symlink() and not DST.samefile(SRC)
            assert a['target']==str(DST) and a['output_bytes']==DST.stat().st_size
            if a['revision']=='R20.1':
                assert sha(AUDIT)==sha(ARCHIVE/AUDIT.name) and sha(DST)==a['blend_sha256']
            else:
                assert a['revision']=='R20.2' and read(TRIAL/AUDIT.name)==a
            DST.unlink()
    else:
        assert read(AUDIT)['revision']=='R20.2' and read(AUDIT)['output_bytes']==DST.stat().st_size
    print('Starting',mode,log,flush=True)
    with log.open('wb') as f:
        proc = subprocess.run(args, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    print(log.read_text(encoding='utf8',errors='replace')[-1900:],flush=True)
    proc.check_returncode()
    if mode=='trial':
        for p in (AUDIT, OUT/'build.log'):
            shutil.copy2(p, TRIAL/p.name)


if __name__=='__main__':
    assert __debug__ and OUT.resolve()==OUT and BASE.resolve()==BASE and Path.cwd()==ROOT
    env_setup()
    for mode in sys.argv[1:]:
        if mode=='archive':
            assert b'Blender 5.3.1' in subprocess.check_output([str(BLENDER),'--version'],creationflags=subprocess.CREATE_NO_WINDOW)
            archive()
        elif mode=='check':
            check()
            print('Archive and protected files OK.')
        elif mode in ('build','trial','render','verify'):
            blender(mode)
        else:
            raise ValueError(mode)
