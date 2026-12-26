"""R21 offline storyboard renderer. Run from the project root with python -B.
Default: 22 keys. --only S05,S07 or --only S01_02_f672 --redo for retakes.
--sequence --width 1920 --samples 128 writes a separate 432-frame sequence.
--only S07 --frames 624:631 --layer L2_pbr_lights for a custom source range.
Each job works in a disposable Blender process. No blend is ever saved here.
"""
import argparse, sys, os, json, time, struct, shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_r21_storyboard as b
from build_r21_storyboard import BASE, OUT, DST, SUNSET, WORK, TMP, ROOT, AUDIT, GUARD, read, write, launch
L1,L2,L3,L4=LAYERS=('L1_clay','L2_pbr_lights','L3_r19_sunset','L4_r20_blizzard')
SHOTS={
 'S01':('S01',.26,[642,672,702]),'S02':('M02',.30,[160,184,208]),
 'S03':('S03',.42,[262,286,310]),'S04':('M03',.42,[262,289,316]),
 'S05':('S05',.34,[414,438,462]),'S06':('M05',.28,[538,565,592]),
 'S07':('M06',.26,[615,645,680,718])}

def plan(seq=False):
    rows=[]
    for shot,(rig,shutter,keys) in SHOTS.items():
        for j,f in enumerate((range(601,721) if shot=='S07' else range(keys[0],keys[-1])) if seq else keys):
            layer=L4
            if shot=='S06' and f>=566:layer=L3
            if shot=='S07':layer=LAYERS[sum(f>=k for k in (630,663,699))]
            suffix='_'+layer if shot=='S07' else ('_r19' if layer==L3 else '_r20') if shot=='S06' else ''
            stem=f'{shot}_{j+1:02}_f{f}{suffix}' if not seq else f'{len(rows)+1:04}_{shot}_f{f}_{layer}'
            rows.append(dict(shot=shot,rig=rig,shutter=shutter,frame=f,layer=layer,stem=stem))
    assert len(rows)==(432 if seq else 22)
    return rows

def clean_blue(scout):
    S,D=b.S,b.D
    hidden=[]
    for o in S.objects:
        if o.type!='LIGHT' and (scout.fx(o) or o.name.startswith(('R21 / Pelting','R21 / OTS Ridge Spindrift'))):
            for prop in ('hide_viewport','hide_render'):
                o.driver_remove(prop)
                setattr(o,prop,True)
            hidden.append(o.name)
    w=D.worlds.new('R21 / Clear blue hour')
    w.use_nodes=True
    nodes=w.node_tree.nodes
    bg=next(n for n in nodes if n.type=='BACKGROUND')
    bg.inputs['Strength'].default_value=.47
    tc=nodes.new('ShaderNodeTexCoord')
    sep=nodes.new('ShaderNodeSeparateXYZ')
    ramp=nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color=(.085,.20,.46,1)
    ramp.color_ramp.elements[1].color=(.55,.68,.91,1)
    scale=nodes.new('ShaderNodeMapRange')
    scale.inputs['From Min'].default_value=-.39
    scale.inputs['From Max'].default_value=.04
    link=w.node_tree.links.new
    link(tc.outputs['Normal'],sep.inputs[0]);link(sep.outputs['Z'],scale.inputs[0])
    link(scale.outputs[0],ramp.inputs[0]);link(ramp.outputs[0],bg.inputs[0])
    S.world=w
    assert len(D.lights)==212 and all(o.hide_render for o in S.objects if o.type=='VOLUME')
    assert all(not vl.material_override for vl in S.view_layers)
    return dict(world=w.name,hidden_count=len(hidden),lights=len(D.lights),volumes_hidden=True)

def worker(job):
    import bpy
    src=SUNSET if job['layer']==L3 else DST
    b.init_scene(src)
    from render_angles_r19 import ANGLE_TABLE,save_jpg_copy
    scout=b.scout_module()
    S,D,O=b.S,b.D,b.O
    rig,layer,f=job['rig'],job['layer'],job['frame']
    cam=O[b.CAM[rig] if rig[0]=='S' else ANGLE_TABLE[rig[1:]][1]]
    for marker in S.timeline_markers:marker.camera=None
    S.camera=cam
    S.frame_set(f)
    settings=scout.configure(job['shutter'])
    settings.update(grids=b.grids(),muted=['Foehn','Front'])
    r=S.render
    r.resolution_x,r.resolution_y=job['size']
    S.cycles.samples=job['samples']
    settings.update(resolution=job['size'],spp=S.cycles.samples)
    pelting=[o for o in S.objects if o.name.startswith(('R20 / Pelting','R21 / Pelting'))]
    assert len(pelting)==(0 if src==SUNSET else 18)
    for o in pelting:
        for prop in ('hide_viewport','hide_render'):
            o.driver_remove(prop)
            setattr(o,prop,not (layer==L4 and o.parent==cam))
    look=scout.clay() if layer==L1 else clean_blue(scout) if layer==L2 else {}
    if src==DST:
        look.update(snow_diffusion='BURLEY')
        if rig not in ('S01','M06'):D.collections['R21 / OTS Foreground Ridge'].hide_render=True
    if job['shot']=='S06' and f<560:
        # The f538 retime clears the worker. Use a short, eased gate adjustment
        # to clear the last dark corner on the right, preserving the M05 rail.
        # Sample the original data action before inserting optical keys.
        d=cam.data
        # M05 has a driven lens. Bake the evaluated focal length for the gate move.
        samples=[]
        for frame in range(536,562):
            S.frame_set(frame)
            blend=1-b.ease((frame-538)/21)
            samples.append((frame,d.lens*(1+.21*blend),-.211*blend))
        d.driver_remove('lens')
        for frame,lens,shift in samples:
            d.lens=lens
            d.shift_x=shift
            for prop in ('lens','shift_x'):d.keyframe_insert(prop,frame=frame)
        S.frame_set(f)
        look.update(hangar_gate=dict(start=538,return_frame=559,shift_x=d.shift_x,lens=d.lens))
    if rig=='S05':
        # Late gate rise clears the sign as the Atlas closes. Preserve the full
        # camera trajectory and fan-plane lock, and animate shift for subframes.
        for key in range(438,463,2):
            cam.data.shift_y=.094*b.ease((key-438)/24)
            cam.data.keyframe_insert('shift_y',frame=key)
        look.update(gate_rise_at_462=.094)
        if layer==L4:
            # Local optical attenuation only; leave all nine pairs' tracks intact.
            look['ice_transmission']={}
            for o in pelting:
                if o.parent!=cam:continue
                nt=o.active_material.node_tree
                fac=nt.nodes['R20_Feathered flake'].inputs[0]
                atten=nt.nodes.new('ShaderNodeMath');atten.operation='MULTIPLY'
                gain=.34 if o.name.endswith('/ Near') else .47
                atten.inputs[1].default_value=gain
                nt.links.new(fac.links[0].from_socket,atten.inputs[0]);nt.links.new(atten.outputs[0],fac)
                look['ice_transmission'][o.name]=gain
    S.frame_set(f)
    b.C.view_layer.update()
    active=[o.name for o in pelting if not o.hide_render]
    assert len(active)==(2 if layer==L4 else 0) and S.camera==cam
    if layer in (L1,L2):assert all(o.hide_render for o in S.objects if o.type=='VOLUME')
    paths={k:str(Path(job['out'])/(job['stem']+'.'+k)) for k in ('png','jpg','json')}
    png,jpg=map(Path,[paths['png'],paths['jpg']])
    r.filepath=str(png)
    meta=dict(**job,**paths,source=str(src),camera=scout.optics(cam),settings=settings,look=look,pelting=active)
    print('R21 START',job['stem'],settings,meta['camera'],active,flush=True)
    t=time.monotonic()
    assert 'FINISHED' in bpy.ops.render.render(write_still=True)
    elapsed=time.monotonic()-t
    assert S.camera==cam and S.frame_current==f
    preview=save_jpg_copy(S,png,jpg,quality=95)
    meta.update(render_seconds=round(elapsed,3),seconds_with_jpg=round(time.monotonic()-t,3),preview=preview,
                png_bytes=png.stat().st_size,jpg_bytes=jpg.stat().st_size)
    write(Path(paths['json']),meta)
    print('R21 SAVED',job['stem'],elapsed,flush=True)


def valid(job):
    try:
        row=read(Path(job['out'])/(job['stem']+'.json'))
        if not all(row[k]==v for k,v in job.items()):return False
        for key in ('png','jpg'):
            if Path(row[key]).stat().st_size!=row[key+'_bytes']:return False
        with Path(row['png']).open('rb') as stream:
            head=stream.read(26)
        return list(struct.unpack('>II',head[16:24]))==job['size'] and head[24]==8
    except (KeyError,ValueError,OSError,IndexError,struct.error):return False

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only',help='comma-separated shot IDs or stems')
    parser.add_argument('--sequence',action='store_true')
    parser.add_argument('--frames',help='inclusive start:end, with --only Snn')
    parser.add_argument('--width',type=int,default=1024)
    parser.add_argument('--samples',type=int,default=16)
    parser.add_argument('--layer',choices=LAYERS)
    parser.add_argument('--redo',action='store_true')
    parser.add_argument('--list',action='store_true')
    args=parser.parse_args()
    assert args.width>0 and args.width%16==0 and args.samples>0
    if args.frames:
        assert args.only in SHOTS
        rig,shutter,keys=SHOTS[args.only]
        a,z=map(int,args.frames.split(':'))
        assert 1<=a<=z<=720
        rows=[dict(shot=args.only,rig=rig,shutter=shutter,frame=f,layer=args.layer or L4,stem=f'{args.only}_f{f:04}_{args.layer or L4}') for f in range(a,z+1)]
    else:
        rows=plan(args.sequence)
        if args.only:
            tags=args.only.split(',')
            rows=[x for tag in tags for x in rows if tag in (x['shot'],x['stem'])]
        if args.layer:
            for x in rows:x.update(layer=args.layer,stem=x['stem']+'_'+args.layer)
    assert rows
    default=not (args.sequence or args.frames or args.layer) and args.width==1024 and args.samples==16
    mode='sequence' if args.sequence else 'custom' if args.frames else 'keys'
    out=OUT if default else BASE/f'storyboard_r21_{mode}_{args.width}_{args.samples}spp'
    assert out.resolve()==out
    for job in rows:
        job.update(out=str(out),size=[args.width,args.width*9//16],samples=args.samples)
        assert job['layer']!=L3 or job['rig'].startswith('M'), 'R19 has original M cameras only'
    if args.list:
        for job in rows:print(job['stem'])
        print(len(rows),'frames')
        return
    b.environment()
    b.protect('render')
    assert read(AUDIT)['reopened']
    logs=out/'logs'
    logs.mkdir(exist_ok=True,parents=True)
    try:
        for i,job in enumerate(rows):
            if not args.redo and valid(job):continue
            print(i+1,'/',len(rows),job['stem'],flush=True)
            jobfile=TMP/'r21_job.json'
            write(jobfile,job)
            launch(SUNSET if job['layer']==L3 else DST,Path(__file__),logs/(job['stem']+'.log'),'render',str(jobfile))
            assert valid(job)
    finally:b.protect('check')

if __name__=='__main__':
    if '--' in sys.argv:worker(read(Path(sys.argv[-1])))
    else:main()
