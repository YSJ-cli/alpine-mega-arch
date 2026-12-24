"""Read-only PNG/JPEG verification, image-space contrast sampling, and delivery checks."""
import json
import csv
from pathlib import Path
import sys
import numpy as np
from PIL import Image

ROOT = Path('D:/alpine-mega-arch')
P = ROOT / 'outputs/Alpine_Transit_30s'
OUT = P / 'angles_r18_3'
REGIONS = {
    '06': {'pillar': (460,445,700,538), 'pillar_left': (460,470,518,538),
           'pillar_core': (540,475,617,533), 'pillar_right': (630,475,700,530),
           'pocket': (700,418,805,488), 'arch': (745,265,870,330),
           'east_lower': (660,451,815,501), 'east_saddle': (639,431,716,501),
           'west_lower': (335,461,446,522),
           'arch_sky': (795,278,866,312)},
    '04': {'below_B07': (300,405,590,535), 'below_B07_wide': (190,403,680,535)},
    '05': {'below_B07': (427,432,545,490), 'below_B07_wide': (152,424,529,505)},
}


def read_json(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def stats(folder, code):
    p, = folder.glob(f'angle{code}_*.png')
    with Image.open(p) as im:
        assert im.size == (960, 540)
        rgb = np.asarray(im.convert('RGB'), dtype=np.float64)
    output = {}
    for k,(x,y,x2,y2) in REGIONS[code].items():
        crop = rgb[y:y2,x:x2]
        luma = crop @ [0.2126, 0.7152, 0.0722]
        output[k] = dict(rect=[x,y,x2,y2],mean=round(float(luma.mean()),2),
                         p95=round(float(np.percentile(luma,95)),2),
                         pct_over_145=round(float((luma>145).mean()*100),2),
                         pct_below_60=round(float((luma<60).mean()*100),2))
    return output


def compare(codes):
    comparisons = {}
    for code in codes:
        comparisons[code] = {}
        dirs = [P/'angles_r18_2', *sorted(OUT.glob('review_pass*')), OUT/'review_pre_b07',
                OUT/'review_pre_thickness', OUT]
        for folder in dirs:
            if not list(folder.glob(f'angle{code}_*.png')):
                continue
            metrics = stats(folder,code)
            comparisons[code][folder.name] = metrics
            print(code,folder.name, 'mean/p95', {k: [v['mean'],v['p95']] for k,v in metrics.items()})
    return comparisons


def color_samples(folder):
    # Compare only cloud midtones at matched display luma, avoiding the dark
    # aircraft, lamp highlights, pylons, cables and sunset-lit snow.
    rects = {'left_lower': (350,486,447,536), 'left_upper': (237,342,350,393),
             'pillar_left': (472,475,520,519), 'pillar_center': (553,489,630,518),
             'east_bank': (727,409,826,452), 'east_pocket': (683,430,754,485),
             'arch_ribbon': (809,285,867,310)}
    with Image.open(next(folder.glob('angle06*.png'))) as im:
        rgb = np.asarray(im.convert('RGB'), dtype=np.float64)
    data = {}
    for zone,(x,y,x2,y2) in rects.items():
        crop = rgb[y:y2,x:x2]
        luma = crop @ [0.2126,0.7152,0.0722]
        data[zone] = dict(rect=[x,y,x2,y2], samples={})
        for lo,hi in [(90,110),(110,130),(130,150),(150,170),(170,200)]:
            selected = crop[(luma>=lo) & (luma<hi)]
            if len(selected) < 40:
                continue
            med = np.median(selected,axis=0)
            diff = np.median(selected[:,0]-selected[:,2])
            data[zone]['samples'][str(lo)] = dict(pixels=len(selected), rgb=med.tolist(), red_minus_blue=float(diff))
        print(zone, {k:(v['rgb'],v['red_minus_blue']) for k,v in data[zone]['samples'].items()})
    return data


def write_measurements(aircraft):
    """Flatten all world measurements so a reviewer can filter by shot or part."""
    with (OUT/'r18_3_aircraft_world_bounds.csv').open('w', newline='', encoding='utf-8-sig') as f:
        rows = csv.writer(f)
        rows.writerow(['frame','aircraft','group','objects','before_x_m','before_y_m','before_z_m',
                       'after_x_m','after_y_m','after_z_m','ratio_x','ratio_y','ratio_z',
                       'before_lowest_z_m','after_lowest_z_m','after_lowest_object',
                       'Atlas_after_z_above_B07_m','origin_x_m','origin_y_m','origin_z_m'])
        count = 0
        for frame, planes in aircraft['ratios'].items():
            before = aircraft['before'][frame]
            after = aircraft['after'][frame]
            for name, groups in planes.items():
                for key, ratio in groups.items():
                    a = before['aircraft'][name]['groups'][key]
                    b = after['aircraft'][name]['groups'][key]
                    clearance = after['Atlas_Z'][key]['clearance'] if name == 'Atlas' else ''
                    rows.writerow([frame,name,key,b['count'],*a['size'],*b['size'],*ratio,
                                   a['low'][2],b['low'][2],b['lowest'],clearance,*after['aircraft'][name]['origin']])
                    count += 1
        assert count == aircraft['measurements']


def validate():
    report = read_json(OUT/'r18_3_build_audit.json')
    aircraft = report['aircraft']
    blend = Path(report['output'])
    assert report['frame'] == 666 and blend.stat().st_size == report['output_bytes']
    assert report['validation']['vdb_loaded'] == 17 and report['validation']['shadow_disabled'] == 5
    assert aircraft['root_count'] == 8 and aircraft['max_abs_ratio_error'] < 0.001
    for f in aircraft['frames']:
        for name in aircraft['roots']:
            assert aircraft['after'][str(f)]['aircraft'][name]['scale'] == [0.7]*3
    renders = {}
    for code,frame in [('03',286),('04',422),('05',548),('06',666)]:
        path, = OUT.glob(f'angle{code}_*.json')
        meta = read_json(path)
        assert meta['angle'] == code and meta['frame'] == frame and meta['resolution'] == [960,540]
        assert meta['blender_version'] == '5.3.1' and Path(meta['source_blend']) == blend
        assert meta['gpu_backend'] == 'CUDA' and meta['gpu_devices'] == ['NVIDIA GeForce RTX 2070 SUPER (CUDA)']
        assert meta['vdb_loaded'] == 17 and meta['denoiser'] == 'OPENIMAGEDENOISE'
        assert meta['motion_blur'] and meta['shutter'] == 0.28 and meta['adaptive_threshold'] == 0.02
        assert meta['samples'] == 16 and meta['tile_size'] == 512
        for ext in ['png','jpg']:
            image = path.with_suffix('.'+ext)
            assert image == Path(meta[ext+'_path']) and image.stat().st_size == meta[ext+'_bytes']
            assert image.stat().st_mtime_ns >= blend.stat().st_mtime_ns, 'Render predates current build'
            with Image.open(image) as im:
                im.load()
                assert im.size == (960,540) and im.format == {'png':'PNG','jpg':'JPEG'}[ext]
        renders[code] = dict(meta, json_path=str(path), json_bytes=path.stat().st_size)
        print(code,meta['render_seconds'],meta['png_bytes'],meta['jpg_bytes'],path.stat().st_size,meta['vdb_loaded'])
    originals = read_json(OUT/'baseline_before.json')
    assert len(originals) == 4
    for rec in originals:
        p = Path(rec['FullName'])
        mtime = (rec['ticks'] - 621355968000000000)*100
        assert p.stat().st_size == rec['Length'] and p.stat().st_mtime_ns == mtime
        assert report['baseline_before'][p.name] == dict(size=rec['Length'], mtime_ns=mtime)
    assert not list(P.glob(blend.name+'?*')) and not list(OUT.rglob('*.tmp'))
    probes = compare(('04','05','06'))
    for code in ('04','05'):
        for zone in REGIONS[code]:
            assert probes[code][OUT.name][zone]['mean'] < probes[code]['angles_r18_2'][zone]['mean'], (code,zone)
    for zone in ['pillar','pocket','arch']:
        assert probes['06'][OUT.name][zone]['mean'] > probes['06']['angles_r18_2'][zone]['mean'], zone
    for cam, data in report['camera_checks'].items():
        if cam.startswith('M06'):
            assert min(pair[0] for pair in data['cloud_distance_m'].values()) > report['sky_fill_distance_map'][1]
    colors = {p.name:color_samples(p) for p in [OUT/'review_pre_color', OUT] if p.is_dir()}
    old = probes['06'].get('review_pre_thickness')
    if old:
        for zone in ['pocket', 'east_lower', 'east_saddle']:
            assert probes['06'][OUT.name][zone]['mean'] > old[zone]['mean'], zone
    for zone in ['east_bank', 'east_pocket']:
        reference = colors[OUT.name]['left_lower']['samples']['130']['red_minus_blue']
        assert abs(colors[OUT.name][zone]['samples']['130']['red_minus_blue']-reference) < 12, zone
    packed = dict(blend=str(blend), bytes=blend.stat().st_size, renders=renders, matched_luma_rgb=colors,
                  baseline_unchanged=True, baseline=originals, aircraft_maximum_error=aircraft['max_abs_ratio_error'],
                  metrics='sRGB 8-bit Rec.709 weighted pixel values, not linear-light luminance. Rectangles use exclusive upper bounds.',
                  regions=probes)
    (OUT/'r18_3_delivery_check.json').write_text(json.dumps(packed, ensure_ascii=False, indent=2), encoding='utf-8')
    write_measurements(aircraft)
    print('PASS',len(renders),'views, all sizes, image decodes, build time order, CUDA, camera frames and baseline timestamps')


if __name__ == '__main__':
    if '--colors' in sys.argv:
        color_samples(OUT)
    elif '--final' in sys.argv:
        validate()
    else:
        compare(sys.argv[1:] or ['06'])
