"""python -B work/build_s01_4k30_camera.py [verify] -- build, reopen and audit S01."""
import math
from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import s01_pipeline as p

if 'bpy' in sys.modules:
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector as V, Quaternion as Q
    UP, X, Y = V((0,0,1)), V((1,0,0)), V((0,1,0))
    TOWER = V((0,0,308))

WIDTH = 51.5
CROWN = 'OTS · Look / crown'
PACK = 'OTS · Pack / CR-7 relay'


def ease(t):
    t = max(0., min(1., t))
    return t**3 * (10 + t * (-15 + 6*t))


def rail(time):
    # A broad lead-in overlaps the fast push. Leave a small decaying tail after the rack.
    cdf = lambda t: math.erf((t-1.25)/.255)
    u = .88 * (cdf(time)-cdf(0))/(cdf(2.5)-cdf(0)) + .12 * ease(time/2.5)
    return u, .675*u, .439*u + .077*u*(1-u), .094*u


def animate(scene, cam):
    scene.frame_set(642)
    data = cam.data
    objects = bpy.data.objects
    head = objects[CROWN].matrix_world.translation.copy()
    relay = objects[PACK].matrix_world @ V((.02584,-.14352,.106))
    hood = objects[CROWN].matrix_world @ V((0,-.116,.036))
    mark = head + V((-.009,0,.164))
    old = cam.matrix_world.translation.copy()
    axis = (TOWER-old).normalized()
    axis.z = 0
    axis.normalize()
    right = axis.cross(UP)
    # Use the measured R21 hood offset and keep the gate fixed for the entire dolly.
    pos0 = head + right*.922 - axis*2.316 - UP*.223
    yaw0 = math.atan((.524-.5)*WIDTH/38)
    forward = Q(UP, yaw0) @ axis
    across = forward.cross(UP)
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    cam.delta_rotation_quaternion = Q()
    cam.delta_location = (0,0,0)
    data.dof.use_dof = True
    data.dof.focus_object = None
    data.sensor_fit, data.sensor_width = 'HORIZONTAL', WIDTH
    data.shift_x = data.shift_y = 0.
    data.clip_start, data.clip_end = .055, 68000
    scene.render.fps, scene.render.fps_base = 24, 1.
    scene.frame_start, scene.frame_end = 642, 702
    scene.render.resolution_x, scene.render.resolution_y = 3840, 2160
    scene.render.resolution_percentage = 100
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = .21
    scene['s01_source_fps'], scene['s01_output_fps'] = 24, 30
    scene['s01_source_start'], scene['s01_source_end'] = 642., 702.
    scene['s01_shutter'] = .21
    # Author each output sample plus quarter-frame shutter support and exact beat joins.
    keys = sorted({642 + j/4 for j in range(-1,242)} | {662.4,681.6} |
                  {p.source_frame(j) for j in range(p.TOTAL)})
    for src in keys:
        time = max(0., min(2.5, (src-642)/24))
        u,x,y,z = rail(time)
        pull = ease((time-.85)/.8)
        lens = 38 + 5*pull
        pos = pos0 + across*x + forward*y + UP*z
        # Invert pinhole projection. Pitch sets tower elevation. True yaw places
        # the hood, allowing the tower to drift right with the foreground parallax.
        pitch = math.atan2(TOWER.z-pos.z, (TOWER-pos).xy.length) - math.atan((-.045+.031*u)*WIDTH*9/(16*lens))
        delta = mark-pos
        bearing = math.atan2(-delta.dot(right), delta.dot(axis))
        # Calibrated at 51.5 mm gate: measured cap 0.22291 -> 0.09468, tower 0.52298 -> 0.73371.
        target_x = .228 - .120*u
        yaw = bearing - math.atan((.5-target_x)*WIDTH/lens)
        for _ in range(3):
            depth = math.cos(pitch)*delta.xy.length*math.cos(bearing-yaw) + math.sin(pitch)*delta.z
            yaw = bearing - math.asin((.5-target_x)*WIDTH*depth/(lens*delta.xy.length))
        base = (Q(UP,yaw) @ axis).to_track_quat('-Z','Y') @ Q(X,pitch)
        scale = math.radians(1-.72*ease((time-1.2)/1.3))
        roll = .13*scale*math.sin(4.1*time+.2)
        nod = .09*scale*math.sin(3.8*time)
        pan = .10*scale*math.sin(4.5*time+.4)
        rot = base @ Q(Y,pan) @ Q(X,nod) @ Q(UP,roll)
        cam.location, cam.rotation_quaternion = pos, rot
        if src <= 662.4:
            near = (relay.lerp(hood,.18)-pos).dot(rot @ -UP)
        data.dof.focus_distance = 1/((1-pull)/near + pull/1280)
        data.dof.aperture_fstop = 2.2 + pull
        data.lens = lens
        for prop in ('location','rotation_quaternion'):
            cam.keyframe_insert(prop, frame=src)
        for prop in ('lens','dof.aperture_fstop','dof.focus_distance'):
            data.keyframe_insert(prop, frame=src)
    for block in (cam,data):
        for layer in block.animation_data.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        for key in curve.keyframe_points:
                            key.interpolation = 'LINEAR'
                        curve.update()
    scene.frame_set(642)
    return dict(reference_position=list(old), start=list(pos0), right=list(across), forward=list(forward),
                up=list(UP), sensor_width_mm=WIDTH, focus_mark='82% CR-7 relay, 18% rear hood, optical-axis depth',
                shift_x=0., shift_y=0., keys=len(keys))


def sphere():
    for i in range(64):
        z = 1 - (i+.5)/32
        r = math.sqrt(1-z*z)
        angle = math.pi*(3-math.sqrt(5))*i
        yield V((math.cos(angle)*r, math.sin(angle)*r, z))


def continuity(points, max_step, max_delta, label):
    velocities = [b-a for a,b in zip(points,points[1:])]
    steps = [v.length for v in velocities]
    delta = max((b-a).length for a,b in zip(velocities,velocities[1:]))
    result = dict(samples=len(points), min_step_m=min(steps), max_step_m=max(steps),
                  max_step_change_m=delta, finite=all(math.isfinite(x) for v in points for x in v))
    print(label, result, flush=True)
    assert len(points)==75 and result['finite'] and max(steps)<max_step and delta<max_delta, (label,result)
    return result


def audit(scene, cam, rigs, design):
    objects = bpy.data.objects
    assert scene.render.fps == 24 and scene['s01_output_fps'] == 30
    rays = list(sphere())
    rows, positions, rotations, jet, whip, snow = [], [], [], [], [], []
    for i in range(p.TOTAL):
        src = p.source_frame(i)
        scene.frame_set(int(src), subframe=src-int(src))
        graph = bpy.context.evaluated_depsgraph_get()
        p.verify_rigs(scene,rigs)
        assert abs(scene.frame_current_final-src)<.0001
        assert cam.data.shift_x == cam.data.shift_y == 0.
        pos = cam.matrix_world.translation.copy()
        positions.append(pos)
        rotations.append(cam.matrix_world.to_quaternion())
        def project(v):
            s = world_to_camera_view(scene,cam,v)
            assert s.z > 0
            return list(s)
        crown = objects[CROWN].matrix_world
        head = project(crown @ V((0,-.03,.168)))
        center = project(crown.translation)
        tower = project(TOWER)
        jet.append(objects['Kestrel.0'].matrix_world.translation.copy())
        whip.append(objects['Whip'].matrix_world @ V((-.182,-.082,.504)))
        near = objects[p.SNOW[0]].evaluated_get(graph)
        assert len(near.data.vertices)==len(objects[p.SNOW[0]].data.vertices)>0
        snow.append(near.matrix_world @ near.data.vertices[0].co)
        if i in (0,25,37,49,74):
            print(i,head,center,tower,project(jet[-1]),cam.data.dof.focus_distance,flush=True)
        for x,y,_ in (head,center):
            assert .07<=x<=.27 and .62<=y<=.85, (i,head,center)
            if i==0:
                assert .18<=x<=.24,(i,x)
            if i==74:
                assert .09<=x<=.14,(i,x)
        assert .52<=tower[0]<=.74 and .42<=tower[1]<=.64, (i,tower)
        shift = pos-V(design['start'])
        move = [shift.dot(V(design[k])) for k in ('right','forward','up')]
        if i in (49,74):
            assert .65<=move[0]<=.78 and .42<=move[1]<=.52 and .08<=move[2]<=.12,move
        rows.append(dict(sample_index=i,src_frame=src,camera_location=list(pos),rail_m=move,
                         rotation_wxyz=list(rotations[-1]),head_ndc=head,head_center_ndc=center,
                         tower_ndc=tower,kestrel_ndc=project(jet[-1]),shift_x=cam.data.shift_x,
                         shift_y=cam.data.shift_y,ray_count=len(rays),ray_collisions=0,
                         focus_m=cam.data.dof.focus_distance,diopter=1/cam.data.dof.focus_distance,
                         fstop=cam.data.dof.aperture_fstop,lens_mm=cam.data.lens))
    motion = continuity(positions,.06,.008,'camera')
    changes = [(b @ -UP)-(a @ -UP) for a,b in zip(rotations,rotations[1:])]
    assert max(x.length for x in changes)<.025
    assert max((y-x).length for x,y in zip(changes,changes[1:]))<.004
    paths = {'Kestrel.0':continuity(jet,3.5,.12,'Kestrel.0'),
             'Whip':continuity(whip,.03,.014,'Whip'),
             p.SNOW[0]:continuity(snow,2.2,.28,'Near')}
    assert all(x['min_step_m']>0 for x in paths.values())
    assert all(a['diopter']>=b['diopter']-1e-6 for a,b in zip(rows[26:],rows[27:]))
    assert 1.90<rows[0]['focus_m']<2.05 and rows[-1]['focus_m']==1280.
    assert all(abs(r['head_ndc'][0]-s['head_ndc'][0])<.014 for r,s in zip(rows,rows[1:]))
    motion.update(sample_count=len(rows),max_speed_mps=motion['max_step_m']*30,
                  max_accel_mps2=motion['max_step_change_m']*900,no_subframe_jump=True,
                  output_fps=30,source_range=[642,702],source_fps=24,continuity=paths,
                  head_ndc_safe=True,tower_ndc_safe=True,rack_diopter_monotonic=True,
                  lens_start_end_mm=[rows[0]['lens_mm'],rows[-1]['lens_mm']],
                  fstop_start_end=[rows[0]['fstop'],rows[-1]['fstop']])
    for i,row in enumerate(rows):
        src = row['src_frame']
        scene.frame_set(int(src), subframe=src-int(src))
        graph = bpy.context.evaluated_depsgraph_get()
        pos = cam.matrix_world.translation.copy()
        assert (pos-positions[i]).length<.0001
        for direction in rays:
            hit,location,_,_,obj,_ = scene.ray_cast(graph,pos,direction,distance=.45)
            assert not hit, (i,obj,location)
        if i in (0,24,49,74):
            print('Clearance rays checked:',64*(i+1),flush=True)
    return rows,motion


def worker(stage):
    verify = stage=='verify'
    scene = p.check_blender(p.BLEND if verify else p.SOURCE)
    if verify:
        assert scene.camera.name == p.CAM and not scene.timeline_markers
        saved = p.read(p.AUDIT)
        design = saved['design']
        rigs = [o for o in scene.objects if o.name.startswith(('R20 / Pelting','R21 / Pelting'))]
        assert len(rigs)==18
        p.verify_rigs(scene,rigs)
        cam = scene.camera
    else:
        cam,rigs = p.isolate(scene)
        design = animate(scene,cam)
    volumes = p.grids()
    rows,motion = audit(scene,cam,rigs,design)
    if verify:
        for a,b in zip(rows,saved['samples_30fps'],strict=True):
            for key in ('head_ndc','tower_ndc','camera_location'):
                assert (V(a[key])-V(b[key])).length < .0001
        saved.update(reopened=True,reopened_utc=p.utc(),reopen_motion=motion,reopen_collision_count=0,
                     blend_mtime_ns=p.BLEND.stat().st_mtime_ns,blend_bytes=p.BLEND.stat().st_size)
    else:
        scene.frame_set(642)
        assert p.BLEND.resolve()==p.BLEND
        result = bpy.ops.wm.save_as_mainfile(filepath=str(p.BLEND), compress=True, relative_remap=False,
                                              copy=True, check_existing=False)
        assert 'FINISHED' in result
        saved = dict(schema='s01-camera-design-audit-v2',utc=p.utc(),source_blend=str(p.SOURCE),
                     target_blend=str(p.BLEND),reopened=False,design=design,samples_30fps=rows,motion=motion,
                     three_beat=dict(beat1_source=[642,662.4],beat2_source=[662.4,681.6],beat3_source=[681.6,702],
                                     beat1_seconds=[0,.85],beat2_seconds=[.85,1.65],beat3_seconds=[1.65,2.5],
                                     lens_mm=[38,43],fstop=[2.2,3.2],shift_x=[0,0],shift_y=[0,0],
                                     shake_degrees=dict(roll=.13,pitch=.09,yaw=.10)),
                     ray_clearance=dict(ray_count=64,total_rays=4800,radius_m=.45,collision_count=0,collisions=[]),
                     pelting=dict(total=18,objects=p.SNOW,r21_layers=2,ridge=True),
                     vdb=dict(count=17,all_loaded=True,**volumes),protected=dict(count=13,unchanged=True,additional=1))
    p.write(p.AUDIT,saved)
    print(stage,'75 samples, 4800 rays OK',flush=True)


def main():
    if 'bpy' in sys.modules:
        stage = sys.argv[sys.argv.index('--')+1]
        assert stage in ('build','verify')
        worker(stage)
        return
    assert sys.argv[1:] in ([],['build'],['verify'])
    p.environment()
    try:
        p.protect('before_build')
        if sys.argv[1:] != ['verify']:
            p.launch(p.SOURCE,__file__,'build')
        p.launch(p.BLEND,__file__,'verify')
    finally:
        try:
            p.protect('after_build')
        finally:
            p.cleanup()


if __name__=='__main__':
    main()
