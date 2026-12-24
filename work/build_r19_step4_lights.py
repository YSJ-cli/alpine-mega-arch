"""R19 step 4. Blender 5.3.1 -b --factory-startup --offline-mode --python-exit-code 9
<input> -P work/build_r19_step4_lights.py -- probe|build|verify (verify opens output).
Use Python -B for report and cleanup after the three CUDA renders. Set TEMP and TMP
plus Blender and GPU caches to the project .tmp before launching any process.
"""
import datetime
import hashlib
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path('D:/alpine-mega-arch')
BASE = ROOT / 'outputs/Alpine_Transit_30s'
SRC = BASE / 'MX_assets_r19_step3_mats_cables.blend'
DST = BASE / 'MX_assets_r19_step4_lights.blend'
TMP = ROOT / '.tmp'
OUT = BASE / 'angles_r19_step4'
AUDIT = OUT / 'r19_step4_build_audit.json'
S3 = BASE / 'angles_r19_step3/r19_step3_build_audit.json'
FRAMES = {'03': 286, '05': 548, '06': 666}
if '--' in sys.argv:
    import bpy
    D, S = bpy.data, bpy.context.scene
    O = D.objects
    assert bpy.app.version == (5, 3, 1) and S.frame_current == 666
    assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    lights = sorted([o for o in S.objects if o.type == 'LIGHT'], key=lambda o: o.name)
    assert len(lights) == 212


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, data):
    assert path.resolve().is_relative_to(OUT)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')


def family(o):
    return o.name.split('.')[0].strip()


def collection(o):
    c, = o.users_collection
    return c.name


def probe():
    print(bpy.app.tempdir, S.frame_current, S.render.fps, S.render.fps_base, len(D.lights))
    print(read(S3)['prefix'])
    print('cores', [m.name for m in D.materials if m.name in ('red', 'amber', 'blue')])
    print('multi', [(o.name,o.data.users,len(o.users_collection)) for o in lights
                    if len(o.users_collection)!=1 or o.data.users != 1 or o.data.animation_data])
    groups = defaultdict(list)
    for o in lights:
        groups[family(o),collection(o)].append(o)
    for (fam,c), rows in sorted(groups.items()):
        d = rows[0].data
        print(repr(fam),repr(c),len(rows),d.type,[round(v,4) for v in d.color],
              round(getattr(d,'shadow_soft_size',0),3),[round(o.data.energy,2) for o in rows])
        if fam in ('Locator','Recessed work light','Berth · recessed light'):
            for o in rows:
                print(o.name, [round(x,3) for x in o.matrix_world.translation],o.data.energy)
    a = read(S3)['geometry']
    for x in (a['strands'][0],a['hardware']['parts'][0]):
        obj = O[x['name']]
        print(list(x.keys()),obj.name,[c.name for c in obj.users_collection])
        owner = obj.data.shape_keys if obj.type=='CURVE' else obj
        print([(f.data_path, f.driver.expression, f.is_valid) for f in owner.animation_data.drivers])





# The count matrix is intentionally literal, including all repeated spaces.
SIGNAL = '28  /  Signal lanterns'
GATE = '58  /  South · approach lights and wash'
STORM = '57  /  Stormlight · blowing snow and cloud breaks'
BORES = ['38  /  East bore · rail alignment', '38  /  West bore · rail alignment']
TRAFFIC = '51 / Shift change · surface traffic'
PRACTICAL = '18   /   Practical illumination'
BERTH = 'Berth · recessed light'
LOW = '46  /  Berth recess · 3 -1'
WORK = 'Recessed work light'
FLOOR = '65 / South · floor guides, drainage and maintenance lighting'
COLD = {'60 / South · steelwork at the gate': 6, '61 / South · dock shutter and service gantry': 8}
AMBER = {'62 / Slip 07 · knuckle boom, hoist and twist locks': 1,
         '63 / Hauler · cab, winter chassis and cargo': 1, FLOOR: 7}
SIGNALS = {'Locator': 16, 'Accessway light': 40, 'Guidance / recessed': 8, 'Saddle shoulder': 8}
RIM = {'Break / Western ribs': (274000, (1, .648, .370)),
       'Break / Crown rim': (188000, (1, .613, .348)),
       'Break / Gate return': (49000, (1, .603, .324))}
MATRIX = {
    **{k: {GATE if k=='Guidance / recessed' else SIGNAL: n} for k,n in SIGNALS.items()},
    BERTH: {'46  /  Berth recess · '+s: 2 for s in ('0 -1','1 -1','1 1','2 -1','2 1','3 1','3 -1')},
    'Stormlight · 10°': {'13   /   Daylight': 1},
    **{f: {STORM: 1} for f in [*RIM, 'Break / Ice bounce']},
    'Apron · loading': {'52 / Flight handling · dispatch gantries': 2},
    'Intake / ceiling': {GATE: 2}, 'Gate / flood': {GATE: 1}, 'Gate / copper wash': {GATE: 2},
    'Bore · running lights': {TRAFFIC: 12}, 'Snowcat · approach': {TRAFFIC: 9},
    WORK: {**COLD, **AMBER}, 'Tunnel sodium': {c: 14 for c in BORES},
    'Hub / recessed sodium': {'31  /  Widened transfer table · four arms': 12},
    'Rail gallery lamp': {c: 6 for c in BORES},
    'Shed · sodium cluster': {'41  /  Cornices · terminal shoulders': 4},
    'Exhaust scatter': {PRACTICAL: 6}, 'Refuge lamp': {PRACTICAL: 2},
    **{f: {GATE: 1} for f in ('Atlas / fan lip','Atlas / pin light','Guide / belly reflection',
                              'Hatch / reflected snow','Storm / silver edge')},
    'Warm sunset bounce / particle rim': {'Scene Collection': 1},
}
KEEP = {
    'Stormlight · 10°': 'Preserve incident sun and direction.',
    'Break / Ice bounce': 'Retain the cool fill reference.',
    'Exhaust scatter': 'Keep blue-white engine exhaust.',
    'Refuge lamp': 'Low-output safety practical.',
    'Atlas / fan lip': 'Preserve the aircraft edge highlight.',
    'Atlas / pin light': 'Aircraft position accent.',
    'Guide / belly reflection': 'Retain the small underbody reflection.',
    'Hatch / reflected snow': 'Preserve reflected snow fill.',
    'Storm / silver edge': 'Retain cool edge separation.',
    'Warm sunset bounce / particle rim': 'Preserve particle backlight.',
}
BLINK = {'Locator.004': (40, 0.0), 'Locator.007': (48, .25),
         'Locator.008': (56, .50), 'Locator.011': (64, .75)}
CAPS = {'Recessed work light.016': (4147.5, 2580.), 'Recessed work light.019': (3543.3, 2440.)}
PLANES = ('Atlas','Atlas_Freight','Kestrel.0','Kestrel.1','Kestrel.2','Pika','Pika_Service','Tern')


def baselines():
    rows = read(OUT / 'baseline_before.json')
    assert [r['name'] for r in rows] == ['MX_assets_'+v+'.blend' for v in
        ('r16','r17_p0fix','r18_atmo_turb','r18_2_clouds','r18_3_clouds_scale','r19_step3_mats_cables')]
    current = []
    for r in rows:
        path = BASE/r['name']
        assert path.resolve() == path and (not DST.exists() or not DST.samefile(path))
        st = path.stat()
        secs, ns = divmod(st.st_mtime_ns, 1000000000)
        utc = datetime.datetime.fromtimestamp(secs, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')
        current.append(dict(name=path.name,bytes=st.st_size,utc=utc+f'.{ns//100:07d}Z'))
    assert rows == current, current
    return current


def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def graph(tree):
    def constant(s):
        value = getattr(s, 'default_value', None)
        if isinstance(value,bpy.types.ID):
            return value.name
        if isinstance(value,str) or value is None:
            return value
        return list(value) if hasattr(value,'__iter__') or hasattr(value,'__len__') else value
    nodes = {}
    for n in tree.nodes:
        vals = {key:getattr(n,key) for key in ('operation','blend_type','data_type','mute','use_clamp',
                'interpolation_type','noise_dimensions','samples','vector_type') if hasattr(n,key)}
        if hasattr(n,'color_ramp'):
            vals['ramp'] = [n.color_ramp.interpolation,[(e.position,list(e.color)) for e in n.color_ramp.elements]]
        nodes[n.name] = (n.bl_idname,vals,[(s.identifier,constant(s)) for s in [*n.inputs,*n.outputs]])
    edges = sorted((l.from_node.name,l.from_socket.identifier,l.to_node.name,l.to_socket.identifier)
                   for l in tree.links)
    return digest([nodes,edges])


def driver(owner):
    fc, = owner.animation_data.drivers
    assert fc.is_valid and not fc.mute and fc.driver.is_valid and fc.driver.is_simple_expression, (
        owner.name,fc.driver.expression,fc.is_valid,fc.driver.is_valid,fc.driver.is_simple_expression)
    assert fc.driver.type=='SCRIPTED' and not len(fc.driver.variables)
    return fc.data_path, fc.array_index, fc.driver.expression


def check():
    assert S.frame_current == 666 and S.render.fps/S.render.fps_base == 24
    assert len(MATRIX)==29 and len(D.lights)==len(lights)==212 and all(o.data.users==1 for o in lights)
    actual = Counter((family(o),collection(o)) for o in lights)
    expected = {(f,c):n for f,by in MATRIX.items() for c,n in by.items()}
    assert actual == expected, (actual-Counter(expected),Counter(expected)-actual)
    assert len({(O[n].matrix_world.translation.x>0,O[n].matrix_world.translation.y>0) for n in BLINK})==4
    assert all(395.6<=O[n].matrix_world.translation.z<=426 for n in BLINK)
    s3 = read(S3)
    assert s3['output_bytes']==SRC.stat().st_size and len(O)==s3['source_objects']
    grids = {v.name:[g.name for g in v.grids] if v.grids.load() else [] for v in D.volumes}
    assert grids==s3['input']['VDB'] and len(grids)==17 and all('density' in g for g in grids.values())
    planes = {name:list(O[name].scale) for name in PLANES}
    assert all(abs(v-.7)<1e-6 for xyz in planes.values() for v in xyz) and planes==s3['input']['planes']
    view = S.view_settings
    assert (view.view_transform,view.look,round(view.exposure,4))==('AgX','AgX - High Contrast',-.21)
    def count(tree):
        return sum(n.name.startswith('R19_S3_') for n in tree.nodes)
    mats = {m.name:count(m.node_tree) for m in D.materials if m.node_tree and count(m.node_tree)}
    comp = S.compositing_node_group
    assert mats==s3['prefix']['by_material'] and sum(mats.values())==889 and count(comp)==7
    assert comp.nodes['Group Output'].inputs['Image'].links[0].from_node.name.startswith('R19_S3_')
    shaders = {n:graph(D.materials[n].node_tree) for n in [*mats,'red','amber','blue']}
    cables,clamps = {},{}
    for x in s3['geometry']['strands']:
        o = O[x['name']]
        key = o.data.shape_keys
        drv = driver(key)
        assert drv[2]==x['expression'] and len(key.key_blocks)==2 and o.data.bevel_depth==x['bevel']
        cables[o.name] = digest([drv,[[list(p.co) for p in k.data] for k in key.key_blocks]])
    for x in s3['geometry']['hardware']['parts']:
        o = O[x['name']]
        drv = driver(o)
        assert drv[:2]==('location',2) and drv[2].endswith('*'+x['phase'])
        assert abs(float(drv[2].split('+(')[0]) - (x['base_Z']+x['dz_m']))<1e-5
        assert f"({x['amplitude_m']:.12f})" in drv[2]
        clamps[o.name] = drv
    assert (len(cables),len(clamps))==(32,480)
    return dict(version=bpy.app.version_string,frame=666,objects=len(O),total_lights=len(lights),
                VDB=grids,vdb_paths={v.name:v.filepath for v in D.volumes},aircraft=planes,
                view=[view.view_transform,view.look,view.exposure,view.gamma],s3_materials=mats,
                shader_and_core_sha256=shaders,s3_shader_nodes=sum(mats.values()),
                s3_contrast_nodes=count(comp),compositor_sha256=graph(comp),strand_drivers=len(cables),
                collar_drivers=len(clamps),strand_geometry_driver_sha256=digest(cables),
                collar_driver_sha256=digest(clamps))


def params(o):
    d = o.data
    return dict(energy=d.energy,color=list(d.color),shadow_soft_size=getattr(d,'shadow_soft_size',None),
                size=getattr(d,'size',None),size_y=getattr(d,'size_y',None),angle=getattr(d,'angle',None),
                exposure=getattr(d,'exposure',None),use_shadow=d.use_shadow)


def tune(o):
    d, f, c = o.data, family(o), collection(o)
    assert c in MATRIX[f] and not d.animation_data
    old = params(o)
    E = old['energy']
    row = dict(name=o.name,data=d.name,family=f,collection=c,type=d.type,xyz_m=list(o.matrix_world.translation),
               before=old,changed=f not in KEEP,unit='W/m²' if d.type=='SUN' else 'W')
    rng = hashlib.sha256(o.name.encode('utf-8')).digest()
    def mix(i,low,high):
        u = int.from_bytes(rng[i*8:i*8+8],'big') / 2**64
        return low + (high-low)*u
    def power(ref,lo,hi):
        gain = mix(0,lo,hi)
        d.energy = ref*gain
        row.update(energy_ref=ref,energy_gain=gain)
    def radius(ref,lo,hi):
        gain = mix(1,lo,hi)
        d.shadow_soft_size = ref*gain
        row.update(radius_ref=ref,radius_gain=gain)
    def tint(g0,g1,b0,b1):
        d.color = (1.,mix(2,g0,g1),mix(2,b0,b1))
    if f in KEEP:
        row.update(zone='preserved',reason=KEEP[f])
        if f=='Stormlight · 10°':
            assert d.type=='SUN' and abs(E-17.8)<1e-4
        if f=='Break / Ice bounce':
            assert E==23300
    elif f in SIGNALS:
        assert d.type=='POINT'
        row['zone'] = 'signal'
        locator = f=='Locator'
        power(320 if locator else E,.72,1.28)
        radius(.85 if locator else d.shadow_soft_size,.85,1.20)
        if locator:
            assert abs(old['shadow_soft_size']-1.32)<1e-5
            d.color = (1.,mix(2,.005,.095),mix(3,.002,.014))
        else:
            r,g,b = old['color']
            d.color = (r,g*mix(2,.87,1.15),b*mix(3,.86,1.18))
    elif f==BERTH:
        low = c==LOW
        assert low == (o.name in (BERTH+'.012',BERTH+'.013'))
        assert E==(4470 if low else 11175) and abs(d.shadow_soft_size-1.44)<1e-5
        row['zone'] = 'berth_3200_3400'
        power(min(E,5000.0),.88,1 if low else 1.12)
        radius(.92,.90,1.10)
        tint(.49,.56,.17,.24)
        assert d.energy<=E
    elif f in RIM:
        assert E==RIM[f][0]
        row['zone'] = 'sunset'
        d.color = RIM[f][1]
    elif f in ('Apron · loading','Intake / ceiling'):
        row['zone'] = 'hangar_3500'
        if f=='Apron · loading':
            d.energy = {890:1600,6808:4800}[E]
        else:
            assert d.type=='AREA'
        d.color = (1,.571,.259)
    elif f=='Gate / flood':
        row['zone'] = 'portal_3650'
        d.color = (1,.596,.293)
    elif f=='Gate / copper wash':
        row['zone'] = 'copper'
        d.color = (1,.4,.11)
        d.energy = E*.70
    elif f in ('Bore · running lights','Snowcat · approach'):
        row['zone'] = 'ice_white_5600_6200'
        tint(.864,.944,.790,.938)
        power(E,.90,1.10)
    elif f==WORK:
        if c in COLD:
            row['zone'] = 'external_5600'
            tint(.849,.871,.756,.802)
            power(E,.96,1.04)
        else:
            assert c in AMBER
            row['zone'] = 'work_amber_2800_3200'
            tint(.438,.49,.117,.17)
            if o.name in CAPS:
                ref, target = CAPS[o.name]
                assert c==FLOOR and abs(E-ref)<.01
                d.energy = target
            else:
                assert E<2400
                power(E,.96,1.04)
    elif f in ('Tunnel sodium','Hub / recessed sodium','Rail gallery lamp','Shed · sodium cluster'):
        row['zone'] = 'sodium_2800'
        tint(.424,.452,.105,.129)
        spread = .15 if f in ('Hub / recessed sodium','Shed · sodium cluster') else .055
        power(E,1-spread,1+spread)
    else:
        raise ValueError((f,c))
    row['after_base'] = params(o)
    assert (old!=row['after_base'])==row['changed']
    if o.name in BLINK:
        T,phi = BLINK[o.name]
        # Use x*x for the square so that this works as a simple driver with auto-run off.
        wave = f'(0.5+0.5*sin(2*pi*(frame/{T}+{phi})))'
        expr = f'{d.energy!r}*(0.25+0.75*{wave}*{wave})'
        fc = d.driver_add('energy')
        fc.driver.type = 'SCRIPTED'
        fc.driver.expression = expr
        row['driver'] = dict(period_frames=T,phase_cycles=phi,period_s=T/24,expression=expr)
    return row


def evaluate(rows):
    assert len(rows)==212 and {o.name for o in lights}==set(rows)
    assert {o.name for o in lights if o.data.animation_data}==set(BLINK)
    pulses = {}
    for frame in FRAMES.values():
        S.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        samples = {}
        for o in lights:
            row = rows[o.name]
            assert (o.data.name,family(o),collection(o),o.data.type)==(row['data'],row['family'],row['collection'],row['type'])
            got = params(o.evaluated_get(dg))
            base = row['after_base']['energy']
            if o.name in BLINK:
                T,phi = BLINK[o.name]
                assert driver(o.data)==('energy',0,row['driver']['expression'])
                predicted = base*(.25+.75*(.5+.5*math.sin(2*math.pi*(frame/T+phi)))**2)
                assert abs(got['energy']-predicted)<.001 and .25*base<=got['energy']<=base, (o.name,frame,got,predicted)
                samples[o.name] = got['energy']
                got['energy'] = base
            assert got==row['after_base'], (o.name,got,row['after_base'])
        assert len(set(samples.values()))==4
        pulses['f'+str(frame)] = samples
    assert S.frame_current==666
    return pulses


def summary(rows,pulses):
    def totals(group):
        old = sum(r['before']['energy'] for r in group)
        new = sum(r['after_base']['energy'] for r in group)
        ret = dict(count=len(group),changed=sum(r['changed'] for r in group),before=old,after_base=new,
                   change_pct=100*(new/old-1))
        for frame,values in pulses.items():
            ret[frame] = sum(values.get(r['name'],r['after_base']['energy']) for r in group)
        return ret
    by_family = {f:totals([r for r in rows if r['family']==f]) for f in sorted(MATRIX)}
    by_zone = Counter(r['zone'] for r in rows)
    assert len(by_family)==29 and sum(by_zone.values())==212 and by_zone['preserved']==16
    assert by_zone['external_5600']==14 and by_zone['work_amber_2800_3200']==9 and by_zone['signal']==72
    for f in ('Hub / recessed sodium','Shed · sodium cluster'):
        assert len({r['after_base']['energy'] for r in rows if r['family']==f})==by_family[f]['count']
    return dict(families=by_family,zones=by_zone,non_sun_W=totals([r for r in rows if r['type']!='SUN']),
                sun_W_m2=by_family['Stormlight · 10°'],raw_mixed_units=totals(rows))


def build():
    start = time.perf_counter()
    assert Path(D.filepath).resolve()==SRC and not DST.exists()
    before = baselines()
    initial = check()
    print('INPUT PASS', initial['total_lights'],initial['s3_shader_nodes'],flush=True)
    rows = {o.name:tune(o) for o in lights}
    samples = evaluate(rows)
    stats = summary(list(rows.values()),samples)
    assert check()==initial
    bpy.context.preferences.filepaths.save_version = 0
    result = bpy.ops.wm.save_as_mainfile(filepath=str(DST),compress=True,relative_remap=False,copy=True)
    assert 'FINISHED' in result and not Path(str(DST)+'1').exists() and Path(D.filepath).resolve()==SRC
    audit = dict(source=str(SRC),output=str(DST),output_bytes=DST.stat().st_size,script=str(Path(__file__).resolve()),
                 baseline_before=before,baseline_after_build=baselines(),input=initial,build_checks_passed=True,
                 lights=rows,total_lights=len(rows),exact_counts=MATRIX,blink_W=samples,summary=stats,
                 sha256_sampling='SHA-256 of UTF-8 object name, 4 big-endian uint64 fractions / 2^64, power / radius / hue / blue.',
                 energy='after_base excludes temporal modulation. Compare 211 local W separately from 1 sun W/m².',
                 color='scene-linear sRGB, approximate temperature labels, no gamma conversion',
                 build_temp=bpy.app.tempdir,build_seconds=time.perf_counter()-start)
    save(AUDIT,audit)
    print('SAVED',DST,audit['output_bytes'],stats['non_sun_W'],samples,flush=True)


def verify():
    a = read(AUDIT)
    assert Path(D.filepath).resolve()==DST and DST.stat().st_size==a['output_bytes']
    state = check()
    assert state==a['input'], [k for k in state if state[k]!=a['input'][k]]
    values = evaluate(a['lights'])
    assert values==a['blink_W'] and state==check() and baselines()==a['baseline_before']
    a.update(reopened=dict(temp=bpy.app.tempdir,preserved_input=True,full_light_readback=212,blink_W=values,
                           baseline_equal=True,frame=S.frame_current))
    save(AUDIT,a)
    print('REOPEN PASS 212 lights, 17 VDB, 8 planes, 32/480 drivers, 889+7 nodes, RGB cores',values)





# Fixed display-space windows for identical framing. Upper-left, exclusive right and bottom.
WINDOWS = {
    '03': {'tower':(600,164,729,351),'bridge_side':(277,414,500,468),
           'upper_arch':(2,20,166,122),'kestrel':(217,213,345,246),'near_signal':(667,379,700,409)},
    '05': {'front':(265,94,859,346),'outer_gantry':(278,97,849,133),
           'outer_trim':(281,127,850,156),'wall':(355,149,487,205),
           'back_door':(636,164,804,241),'floor':(630,255,719,319),
           'underdeck':(400,356,543,387),'threshold':(398,305,625,358)},
    '06': {'sky_left':(0,0,235,70),'sunset':(674,10,948,109),
           'west_arch':(76,204,349,368),'hub':(496,314,682,396),'east_berth':(715,346,880,416),
           'clouds':(620,426,884,505)},
}


def image_stats(pixels):
    import numpy as np
    flat = pixels.reshape(-1,3)
    r,g,b = flat.T
    y = flat @ np.array([.2126,.7152,.0722])
    return dict(rgb=flat.mean(0).round(3).tolist(),pixels=len(y),Y=float(y.mean()),
                Y_std=float(y.std()),Y_p01_p99=np.percentile(y,[1,99]).tolist(),
                R_G=float((r-g).mean()),R_B=float((r-b).mean()),
                red_excess=float(np.maximum(r-np.maximum(g,b),0).mean()),
                pct_red_25=float(100*((r-np.maximum(g,b))>25).mean()),
                pct_black=float(100*(y==0).mean()),pct_white=float(100*(y>=254.999).mean()),
                pct_below10=float(100*(y<10).mean()),pct_above245=float(100*(y>245).mean()))


def images(code):
    from PIL import Image
    import numpy as np
    result = {}
    for version,folder,src in [('R18.3',BASE/'angles_r18_3',BASE/'MX_assets_r18_3_clouds_scale.blend'),
                              ('S3',S3.parent if code=='06' else OUT/'reference_s3',SRC),('S4',OUT,DST)]:
        path, = folder.glob('angle'+code+'_*.json')
        meta = read(path)
        assert meta['resolution']==[960,540] and meta['samples']==16 and meta['tile_size']==512
        assert meta['gpu_backend']=='CUDA' and meta['gpu_devices']==['NVIDIA GeForce RTX 2070 SUPER (CUDA)']
        assert meta['denoiser']=='OPENIMAGEDENOISE' and meta['vdb_loaded']==17 and meta['shutter']==.28
        assert meta['motion_blur'] and meta['adaptive_threshold']==.02 and meta['frame']==FRAMES[code]
        assert meta['blender_version']=='5.3.1' and Path(meta['source_blend']).resolve()==src
        assert meta['view_transform']=='AgX' and meta['exposure']==-.21
        assert meta['look']==('AgX - Medium High Contrast' if version=='R18.3' else 'AgX - High Contrast')
        for ext in ('jpg','png'):
            f = path.with_suffix('.'+ext)
            assert f.stat().st_size==meta[ext+'_bytes'] and Path(meta[ext+'_path']).resolve()==f
            with Image.open(f) as im:
                assert im.size==(960,540)
                im.verify()
        with Image.open(path.with_suffix('.png')) as im:
            rgb = np.asarray(im.convert('RGB'),float)
        stats = {k:image_stats(rgb[t:b,l:r]) for k,(l,t,r,b) in WINDOWS[code].items()}
        stats['frame'] = image_stats(rgb)
        result[version] = dict(meta=meta,json_bytes=path.stat().st_size,stats=stats)
    for k in result['S4']['stats']:
        print(code,k,'R18.3 / S3 / S4 | RGB, red excess, %red>25, %black/white, %Y<10',
              ' | '.join(f"{p['rgb']} {p['red_excess']:.2f} {p['pct_red_25']:.2f} {p['pct_black']:.3f}/{p['pct_white']:.3f} {p['pct_below10']:.2f}"
                         for p in (v['stats'][k] for v in result.values())))
    return result


def report():
    import numpy as np
    a = read(AUDIT)
    assert a['reopened']['preserved_input'] and DST.stat().st_size==a['output_bytes']
    a['windows_xyxy'] = WINDOWS
    a['sampling'] = ('PNG displayed RGB 0..255. Top left origin, exclude right/bottom edges. '
                     'red_excess = mean(max(0,R-max(G,B))). Y=.2126R+.7152G+.0722B. '
                     'R18.3 has different grading. Isolate lighting with S3 vs S4. '
                     'These RGB measurements do not yield a physical color temperature.')
    a['comparison'] = {code:images(code) for code in FRAMES}
    a['render'] = {code:v['S4']['meta'] for code,v in a['comparison'].items()}
    a['total_render_seconds'] = round(sum(r['render_seconds'] for r in a['render'].values()),2)
    zones = {}
    for z in a['summary']['zones']:
        group = [v for v in a['lights'].values() if v['zone']==z]
        zones[z] = {stage:np.mean([r[stage]['color'] for r in group],axis=0).tolist() for stage in ('before','after_base')}
        zones[z]['count'] = len(group)
    a['zone_mean_linear_RGB'] = zones
    a['review'] = dict(
        M03='Tower and bridge retain cool reflections. Red spill reduced. Blue-white exhaust and near red points remain distinct.',
        M05='Cool gantry, warm work light and amber floor accents separate. A dark floor patch retains painted guides and reflections. Small white lamp cores remain.',
        M06='Sky and clouds stable. Fine variations in practical lights are subtle at 960px. Blink phase and plane scale verified on the reopened data.',
        S3_reference='M03 and M05 rendered under reference_s3 from the read-only S3 blend. Existing S3 M06 retained.',
        driver='Equivalent x*x in place of x**2 for Blender simple expressions. Evaluated against power-of-two reference at all three frames.',
        lighting_revisions_after_render=0)
    a['script_bytes'] = Path(__file__).stat().st_size
    a['baseline_after'] = baselines()
    a['disk'] = dict(temp=str(TMP),baseline_equal=True,
                     scope='All requested outputs and configured temporary, user and cache paths under project. No OS-wide write tracing.')
    save(OUT/'baseline_after.json',a['baseline_after'])
    save(AUDIT,a)
    print('RENDER PASSED', a['total_render_seconds'], a['output_bytes'],a['script_bytes'])
    for f,r in a['summary']['families'].items():
        print(f,r['count'],round(r['before'],2),round(r['after_base'],2),round(r['f666'],2))
    for n,r in a['lights'].items():
        if n in BLINK or r['collection']==LOW:
            print(n,r['after_base'],r['energy_gain'])
    print(zones)


def cleanup():
    import shutil
    a = read(AUDIT)
    assert a['baseline_before']==a['baseline_after']==baselines() and len(a['render'])==3
    assert 'bpy' not in sys.modules and TMP.resolve()==ROOT/'.tmp' and TMP.is_dir()
    assert not TMP.is_symlink() and not TMP.is_junction()
    shutil.rmtree(r'D:\alpine-mega-arch\.tmp', ignore_errors=True)
    assert not TMP.exists() and baselines()==a['baseline_before']
    a['disk'].update(tmp_cleaned=True,baseline_after_cleanup_equal=True)
    save(AUDIT,a)
    print('CLEAN',TMP,'Verified 6/6 baselines.')


if __name__=='__main__':
    assert all(Path(os.environ[k]).resolve()==TMP for k in ('TEMP','TMP'))
    assert DST.resolve()==DST and OUT.resolve()==OUT and TMP.resolve()==TMP
    if '--' in sys.argv:
        {'probe':probe,'build':build,'verify':verify}[sys.argv[-1]]()
    else:
        {'report':report,'cleanup':cleanup}[sys.argv[1]]()
