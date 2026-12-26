"""Build and reopen R22. CPU only. No render, device discovery or frame input."""
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import r22_pipeline as p

if 'bpy' in sys.modules:
    import bpy
    import numpy as np
    from mathutils import Vector as V
    from mathutils.bvhtree import BVHTree
    from bpy_extras.object_utils import world_to_camera_view
    from render_angles_r19 import ANGLE_TABLE
    import build_r21_storyboard as r21
    argv = sys.argv
    try:
        sys.argv = argv[:1]
        import build_r21_2_atlas_b_pbr as pbr
    finally:
        sys.argv = argv
    D,C,S,O = bpy.data,bpy.context,bpy.context.scene,bpy.data.objects
    r21.TMP = p.TMP
    pbr.D,pbr.C,pbr.S,pbr.O,pbr.A = D,C,S,O,O['Atlas']
    pbr.np,pbr.r21,pbr.ANGLE_TABLE = np,r21,ANGLE_TABLE

S01 = p.SHOTS['S01']
LAND = 'Traverse / wind cornice'
SNOW = p.RIDGE_MESH
JOIN = 'R22 / S05 orientation bridge'
PULL = p.BASE/'storyboard_r21_3_s05_pullback/r21_3_s05_pullback_audit.json'
ATLAS = p.BASE/'storyboard_r21_2_atlas_b/r21_2_atlas_b_audit.json'
R21 = p.BASE/'storyboard_r21_1k/r21_build_audit.json'
R20 = p.BASE/'angles_r20_blizzard/r20_blizzard_build_audit.json'


def matrix(m):
    return [list(row) for row in m]


def rig_transform(o):
    return dict(parent=o.parent.name,local=matrix(o.matrix_basis),inverse=matrix(o.matrix_parent_inverse))


def donor_state():
    S.frame_set(642)
    cam = O[S01.camera]
    d = cam.data
    assert cam.rotation_mode=='QUATERNION' and cam.parent is None
    assert d.sensor_fit=='HORIZONTAL' and d.sensor_width==51.5 and d.shift_x==d.shift_y==0
    assert abs(d.clip_start-.055)<1e-6 and d.clip_end==68000 and d.dof.use_dof and d.dof.focus_object is None
    props = {k:S[k] for k in S.keys() if k.startswith('s01_')}
    assert props['s01_output_fps']==30 and props['s01_source_fps']==24
    dof = {k:getattr(d.dof,k) for k in ('use_dof','focus_distance','aperture_fstop','aperture_blades',
                                           'aperture_rotation','aperture_ratio')}
    return dict(props=props,object_action=pbr.action(cam),data_action=pbr.action(d),
                sensor_fit=d.sensor_fit,sensor_width=d.sensor_width,shift=[d.shift_x,d.shift_y],
                clip=[d.clip_start,d.clip_end],dof=dof,rigs={n:rig_transform(O[n]) for n in S01.snow},
                delta_rotation=list(cam.delta_rotation_quaternion),delta_location=list(cam.delta_location))


def donor():
    doc = p.read(p.S01_AUDIT)
    assert doc['reopened'] and len(doc['samples_30fps'])==75 and doc['blend_bytes']==p.DONOR.stat().st_size
    assert doc['blend_mtime_ns']==p.DONOR.stat().st_mtime_ns
    state = donor_state()
    p.write(p.TMP/'donor.json',state)
    print('S01 donor',state['props'],state['object_action'],state['data_action'],flush=True)


def transplant():
    # Keep the existing object ID so the two children and collection links survive intact.
    cam = O[S01.camera]
    old_data = cam.data
    slots = [block.animation_data.action for block in (cam,old_data)]
    old_actions = set(slots)
    for action in old_actions:
        assert action.users==slots.count(action)
        action.name = 'R22 retired '+action.name
    old_data.name = 'R22 retired camera data'
    with D.libraries.load(str(p.DONOR),link=False) as (src,dst):
        assert S01.camera in src.objects
        dst.objects = [S01.camera]
    incoming = dst.objects[0]
    assert incoming.parent is None and not incoming.constraints and not cam.constraints
    cam.data = incoming.data
    cam.animation_data_clear()
    ad = cam.animation_data_create()
    ad.action = incoming.animation_data.action
    ad.action_slot = incoming.animation_data.action_slot
    for field in ('rotation_mode','delta_rotation_quaternion','delta_location','delta_scale','scale'):
        setattr(cam,field,getattr(incoming,field))
    D.objects.remove(incoming,do_unlink=True)
    assert old_data.users==0
    D.cameras.remove(old_data)
    for action in old_actions:
        assert action.users==0
        D.actions.remove(action)
    state = p.read(p.TMP/'donor.json')
    for k,v in state['props'].items():
        S[k] = v
    S.render.resolution_x,S.render.resolution_y,S.render.resolution_percentage = 3840,2160,100
    S.render.fps,S.render.fps_base = 30,1.
    S['r22_source_fps'],S['r22_output_fps'],S['r22_output_frames'] = 24,30,563
    S['r22_edit'] = json.dumps(p.edit(),ensure_ascii=False)
    actual = donor_state()
    assert actual==state, {k:(actual[k],v) for k,v in state.items() if actual[k]!=v}


def flight():
    # These are ballistic point attributes, not finite F-curves. Cross-check the generation
    # manifests, live modifier input, topology, and actual time coverage of the particle bands.
    rows = {}
    for rig in p.read(R20)['rigs'].values():
        for part in ('Near','MidNear'):
            row = rig[part]
            rows[row['object']] = row
    rows.update(p.read(R21)['pelting'])
    rows.update(p.read(PULL)['pelting'])
    assert set(rows)=={o.name for o in p.pelting(S)} and len(rows)==18
    active = {name:shot for shot,spec in p.SHOTS.items() for name in spec.snow}
    details = {}
    for name,row in sorted(rows.items()):
        ob = O[name]
        code = name.split(' / ')[1].split()[-1]
        slot = int(code[1:]) if code[0]=='M' else {'S01':6,'S03':3,'S05':4}[code]
        parent = ANGLE_TABLE[code[1:]][1] if code[0]=='M' else p.SHOTS[code].camera
        assert ob.parent==O[parent] and ob.parent.type=='CAMERA'
        mod = ob.modifiers['R20_Flight']
        nodes = mod.node_group.nodes
        ref = nodes['R20_Reference'].inputs[1].default_value
        assert mod.show_render and mod.show_viewport and ref==row['ref'] and nodes['R20_Seconds'].inputs[1].default_value==24
        span = [min(120*slot-119,ref-65)-3,max(120*slot,ref+65)+3]
        assert span==row['span'] and len(ob.data.vertices)==row['tracks']*row['vpf']==row['vertices']
        shot = active.get(name)
        domain = [p.SHOTS[shot].first,p.SHOTS[shot].last] if shot else [120*slot-119,120*slot]
        margins = [domain[0]-span[0],span[1]-domain[1]]
        assert min(margins)>=3,(name,span,domain)
        def attr(field):
            buf = np.empty(len(ob.data.vertices)*3,dtype=np.float32)
            ob.data.attributes['R20_'+field].data.foreach_get('vector',buf)
            return buf.reshape(-1,3)[::row['vpf'],2].astype(float)
        z,vz = attr('Center'),attr('Velocity')
        assert np.isfinite(z).all() and np.min(vz)>0
        # Sample a depth inside both Near/bokeh or both MidNear bands every source frame.
        depth = 3. if name.endswith('/ Near') else 10.
        arrivals = np.sort(ref+24*(-z-depth)/vz)
        ticks = np.arange(domain[0],domain[1]+1)
        flow = np.searchsorted(arrivals,ticks+.5)-np.searchsorted(arrivals,ticks-.5)
        assert flow.min()>0,(name,flow.min())
        detail = dict(**rig_transform(ob),shot=shot,span=span,required=domain,margin=margins,reference=ref,
                      tracks=len(z),min_tracks_per_frame=int(flow.min()),depth_probe_m=depth,covered=True)
        if code=='S05':
            mat = ob.active_material
            assert mat.name=='MX / R21.3 S05 / '+name.rsplit(' / ',1)[1]
            factor = mat.node_tree.nodes['R20_Feathered flake'].inputs[0]
            gain = factor.links[0].from_node
            value = gain.inputs[1].default_value
            assert gain.operation=='MULTIPLY' and abs(value-row['transmission_gain'])<1e-6
            assert not gain.inputs[1].is_linked and gain.inputs[0].is_linked
            detail.update(material=mat.name,gain=value,node_count=len(mat.node_tree.nodes))
        details[name] = detail
    assert len(active)==12 and set(active)<=set(details)
    return dict(total=18,active_pairs=6,active_objects=12,repairs=[],objects=details)


def inventory():
    known = p.read(PULL)
    inv = json.loads(json.dumps(pbr.invariants()))
    expected = known['scene_invariants']
    assert inv==expected, [k for k in inv if inv[k]!=expected[k]]
    r = p.read(ATLAS)
    variant = r['variant']
    root = O[variant['root']]
    assert root.parent==O['Atlas'] and not root.hide_render
    snow = O['Atlas B / Wind packed snow']
    assert snow.parent==root and not snow.hide_render
    assert len(snow.data.vertices)==variant['snow']['vertices'] and len(snow.data.polygons)==variant['snow']['faces']
    mats = {n:len(D.materials[n].node_tree.nodes) for n in variant['materials']}
    rotors = {}
    for side,row in r['rotors'].items():
        blade = O[root.name+' / Rotor '+side]
        src = O[row['source']]
        assert blade.animation_data.action==src.animation_data.action and blade.animation_data.action_slot==src.animation_data.action_slot
        assert pbr.action(blade)==known['rotor_action_signatures'][src.name]
        rotors[side] = dict(action=pbr.action(blade),angle=blade.rotation_euler.z)
    assert rotors['-1']['angle']*rotors['1']['angle']<0
    hero = r21.measure_hero(SimpleNamespace(ROOTOBJ=O['Explorer · 1.75 m'],BUILT=D.collections['R21 / Hero Explorer'].all_objects))
    s05 = O[p.SHOTS['S05'].camera]
    return dict(scene=inv,rotors=rotors,hero=hero,pbr_nodes=mats,atlas_geometry=pbr.geometry_hash(root.children_recursive),
                snow_vertices=len(snow.data.vertices),s05_actions=[pbr.action(s05),pbr.action(s05.data)],pelting=flight())


def smooth_join():
    # R21.3 re-enters the old nacelle orientation at 463 after aiming toward B07 at
    # 462. A separate world-rotation target keeps every original action and slot intact.
    cam = O[p.SHOTS['S05'].camera]
    assert not cam.constraints and cam.parent is None
    keys = {}
    for f in (461,462,463,484,485):
        S.frame_set(f)
        keys[f] = np.array(cam.matrix_world.to_quaternion(),dtype=float)
    angle = math.degrees(4*math.asin(math.dist(keys[462],keys[463])/2))
    assert 11<angle<12,angle
    guide = D.objects.new(JOIN,None)
    S.collection.objects.link(guide)
    guide.rotation_mode = 'QUATERNION'
    guide.hide_render = True
    start,end = keys[462],keys[484]
    v0,v1 = start-keys[461],keys[485]-end
    for f in range(461,486):
        if 462<f<484:
            u = (f-462)/22
            q = (1-3*u**2+2*u**3)*start + (3*u**2-2*u**3)*end
            q += 22*((u**3-2*u**2+u)*v0+(u**3-u**2)*v1)
        else:
            q = keys[f]
        guide.rotation_quaternion = q/np.linalg.norm(q)
        guide.keyframe_insert('rotation_quaternion',frame=f)
    constraint = cam.constraints.new('COPY_ROTATION')
    constraint.name = JOIN
    constraint.target = guide
    constraint.driver_add('influence').driver.expression = 'max(0,min(1,frame-461,485-frame))'
    S['r22_join_original_deg'] = angle
    return guide


def build():
    state = inventory()
    print('R21.3 inventory OK',flush=True)
    transplant()
    smooth_join()
    assert flight()==state['pelting']
    S.frame_set(592)
    S.camera = O[p.SHOTS['S05'].camera]
    dest = p.safe(p.MASTER)
    assert not dest.exists() or dest.stat().st_nlink==1
    result = bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False,copy=True,check_existing=False)
    assert 'FINISHED' in result and Path(D.filepath)==p.SOURCE
    p.write(p.TMP/'baseline.json',state)
    print('Saved',dest,dest.stat().st_size,flush=True)


def worker(stage):
    assert os.environ['CUDA_VISIBLE_DEVICES']=='-1'
    src = {'donor':p.DONOR,'build':p.SOURCE,'reference':p.R19,'verify':p.MASTER}[stage]
    p.check_blender(src)
    r21.init_scene(src)
    globals()[stage]()


def physical_scene():
    # No camera markers or drifting crystals in the disposable ray-test scene.
    S.timeline_markers.clear()
    S.render.resolution_x,S.render.resolution_y,S.render.resolution_percentage = 3840,2160,100
    for ob in S.objects:
        mat = ob.active_material
        if (ob.type=='VOLUME' or ob.name.startswith(('R21 / Pelting','R21 / OTS Ridge Spindrift'))
            or any(c.name.startswith(('07 ','24 ','26 ','44 ','55 ','67 ','96 ','R18 /','R20 /')) for c in ob.users_collection)
            or mat and mat.name.startswith(('trail','Soft-focus flake','Aircraft ice crystals','MX / wind ',
                                           'cloud','Blowing snow /','Ice / SnowBanner','Ice / Entrained ice'))):
            ob.driver_remove('hide_viewport')
            ob.hide_viewport = True
    C.view_layer.update()


def projection(cam,graph):
    projection = cam.calc_matrix_camera(graph,x=3840,y=2160,scale_x=S.render.pixel_aspect_x,scale_y=S.render.pixel_aspect_y)
    world = cam.matrix_world.normalized()
    vp = projection @ world.inverted()
    test = []
    for v in ((0,0,308),(-1233,-653,406),(0,0,0),(-300,-400,80),(130,400,50)):
        h = vp @ V((*v,1))
        test.append([(1+h.x/h.w)*1920,(1+h.y/h.w)*1080])
    return dict(world=matrix(world),projection=matrix(projection),view_projection=matrix(vp),pixel_probes=test)


class Terrain:
    def __init__(self,master):
        graph = C.evaluated_depsgraph_get()
        land = O[LAND]
        self.rock = BVHTree.FromObject(land,graph)
        self.inv = land.matrix_world.inverted()
        self.geo = dict(geometry=pbr.geometry_hash([land]),matrix=matrix(land.matrix_world))
        self.ridge = None
        if master:
            ridge = O[SNOW]
            assert not ridge.hide_render and not D.collections[p.RIDGE].hide_render
            assert not any(o.name.startswith('R21 / OTS Ridge Crags') for o in S.objects)
            self.ridge = BVHTree.FromObject(ridge,graph)
            self.local = ridge.matrix_world.inverted()
            tr = self.inv @ ridge.matrix_world
            nx,ny = p.read(R21)['hero']['ridge']['surface']['grid']
            index = np.arange(nx*ny).reshape(ny,nx)
            edge = np.r_[index[0,:],index[-1,:],index[1:-1,0],index[1:-1,-1]]
            up = V((0,0,1))
            depths = []
            for i in edge:
                pt = tr @ ridge.data.vertices[int(i)].co
                hit = self.rock.ray_cast(pt+up*2,-up,4)[0]
                assert hit is not None
                depths.append(hit.z-pt.z)
            assert min(depths)>.3
            self.boundary = dict(samples=len(edge),min_inset_m=min(depths),max_inset_m=max(depths),
                                 exposed_edges=sum(x<=0 for x in depths),crags=0)

    def profile(self,cam):
        # Compare the actual lower-left cornice silhouette at 4K. Sample every 48 pixels
        # in X, and refine the upper transition of the nearest terrain to subpixel Y.
        origin = cam.matrix_world.translation
        rot = cam.matrix_world.to_3x3()
        corners = cam.data.view_frame(scene=S)
        left,right = min(v.x for v in corners),max(v.x for v in corners)
        bottom,top = min(v.y for v in corners),max(v.y for v in corners)
        land = self.inv @ origin
        ridge = self.local @ origin if self.ridge else None
        def sample(x,y):
            ray = rot @ V((left+(right-left)*x/3840,bottom+(top-bottom)*y/2160,corners[0].z))
            a = self.rock.ray_cast(land,self.inv.to_3x3()@ray)[3]
            b = self.ridge.ray_cast(ridge,self.local.to_3x3()@ray)[3] if self.ridge else None
            return a is not None,b is not None
        def height(x,include):
            def covered(y):
                a,b = sample(x,y)
                return a or (include and b)
            ys = range(1080,-1,-90)
            low = next((y for y in ys if covered(y)),None)
            if low is None or low==1080:
                return -1 if low is None else low
            high = low+90
            for _ in range(13):
                mid = (low+high)/2
                if covered(mid):
                    low = mid
                else:
                    high = mid
            return low
        xs = range(0,1921,48)
        base = [height(x,False) for x in xs]
        combined = [height(x,True) for x in xs] if self.ridge else base
        return base,combined


def reference():
    assert not p.pelting(S)
    p.visibility(S,'S06',p.L3)
    grids = r21.grids()
    physical_scene()
    S.camera = cam = O[p.SHOTS['S06'].camera]
    terrain = Terrain(True)
    rows = []
    for i in range(150):
        p.set_time(S,'S06',i)
        base,matched = terrain.profile(cam)
        rows.append(dict(**projection(cam,C.evaluated_depsgraph_get()),profile=base,matched=matched))
    p.write(p.TMP/'reference.json',dict(grids=grids,terrain=terrain.geo,frames=rows))
    print('R19 M06 reference',len(rows),'profiles',sum(max(r['profile'])>=0 for r in rows),flush=True)


def sphere():
    for i in range(64):
        z = 1-(i+.5)/32
        r = math.sqrt(1-z*z)
        a = math.pi*(3-math.sqrt(5))*i
        yield V((r*math.cos(a),r*math.sin(a),z))


class SolidRays:
    """Per-subframe evaluated meshes and instances, batched ray/AABB culling, exact local BVH hits."""
    def __init__(self,graph,frozen):
        self.graph = graph
        self.items = []
        self.cache = {}
        boxes = []
        new = 'boxes' not in frozen
        static = frozen.setdefault('parents',{})
        cached = frozen.setdefault('items',[])
        fixed = []
        for inst in graph.object_instances:
            freeze = False
            if inst.is_instance:
                parent = inst.parent.original
                if parent not in static:
                    block = parent
                    while block and not (block.animation_data or block.constraints or
                                         getattr(block.data,'animation_data',None)):
                        block = block.parent
                    static[parent] = block is None
                freeze = static[parent]
                if freeze and not new:
                    continue
            # The iterator owns ephemeral copies of inst.object for instances.
            obj = inst.instance_object if inst.is_instance else inst.object
            if obj is None:
                continue
            if obj.type not in {'MESH','CURVE','FONT','SURFACE'} or obj.hide_render or not inst.show_self:
                continue
            m = inst.matrix_world.copy()
            lo,hi = V(obj.bound_box[0]),V(obj.bound_box[6])
            center = m @ ((lo+hi)*.5)
            a,b,c = (hi-lo)*.5
            ext = [abs(row.x*a)+abs(row.y*b)+abs(row.z*c)+.002 for row in m.row[:3]]
            if freeze:
                cached.append((obj.original,m))
                fixed.append((*center,*ext))
            else:
                self.items.append((obj.original,m))
                boxes.append((*center,*ext))
        if new:
            frozen['boxes'] = np.asarray(fixed).reshape(-1,6)
        self.items.extend(cached)
        bb = np.vstack((boxes,frozen['boxes']))
        self.lo = bb[:,:3]-bb[:,3:]
        self.hi = bb[:,:3]+bb[:,3:]
        assert len(boxes)>500

    def cast(self,origin,directions,limit=3000.):
        lo,hi = self.lo-origin,self.hi-origin
        subset = np.flatnonzero((lo<=limit).all(axis=1)&(hi>=-limit).all(axis=1))
        lo,hi = lo[subset],hi[subset]
        result = []
        for direction in directions:
            inv = [1/d if abs(d)>1e-20 else 1e25 for d in direction]
            x,y,z = [(lo[:,i]*k,hi[:,i]*k) if k>0 else (hi[:,i]*k,lo[:,i]*k) for i,k in enumerate(inv)]
            near = np.maximum(np.maximum(x[0],y[0]),z[0])
            far = np.minimum(np.minimum(x[1],y[1]),z[1])
            candidates = np.flatnonzero((near<=far)&(far>=0)&(near<=limit))
            best = limit
            name = None
            for j in candidates[np.argsort(near[candidates])]:
                if near[j]>best:
                    break
                idx = subset[j]
                original,m = self.items[idx]
                obj = original.evaluated_get(self.graph)
                if idx not in self.cache:
                    tree = None if obj.type=='MESH' else BVHTree.FromObject(obj,self.graph)
                    self.cache[idx] = m.inverted_safe(),tree
                inverse,tree = self.cache[idx]
                local = inverse @ origin
                ray = inverse.to_3x3() @ direction
                scale = ray.length
                if scale==0:
                    continue
                ray.normalize()
                if tree is None:
                    hit,pt,_,_ = obj.ray_cast(local,ray,distance=(best+.002)*scale,depsgraph=self.graph)
                    distance = (pt-local).length/scale if hit else None
                else:
                    hit = tree.ray_cast(local,ray,(best+.002)*scale)[3]
                    distance = hit/scale if hit is not None else None
                if distance is not None and distance<=best:
                    best,name = distance,obj.name
            result.append(dict(distance_m=best,object=name) if name else None)
        return result


def continuity(rows):
    points = np.asarray([r['camera_location'] for r in rows])
    q = np.asarray([r['rotation_wxyz'] for r in rows])
    assert np.isfinite(points).all() and np.isfinite(q).all()
    q /= np.linalg.norm(q,axis=1)[:,None]
    sign_flips = []
    for i in range(1,len(q)):
        if q[i-1] @ q[i]<0:
            q[i] *= -1
            sign_flips.append(i)
    velocity = np.diff(points,axis=0)
    steps = np.linalg.norm(velocity,axis=1)
    delta = np.linalg.norm(np.diff(velocity,axis=0),axis=1)
    angles = np.degrees(4*np.arcsin(np.linalg.norm(np.diff(q,axis=0),axis=1)/2))
    change = np.abs(np.diff(angles))
    for i,r in enumerate(rows[1:]):
        r.update(step_m=float(steps[i]),rotation_step_deg=float(angles[i]))
    # Report raw extrema, including authored whip/acceleration. Quaternion signs are equivalent.
    ok = max(angles)<10 and max(steps)<12 and max(delta)<3 and max(change)<5
    return dict(samples=len(rows),finite=True,min_step_m=float(min(steps)),max_step_m=float(max(steps)),
                max_step_change_m=float(max(delta)),max_rotation_deg=float(max(angles)),
                max_rotation_change_deg=float(max(change)),hemisphere_corrected=sign_flips,continuous=bool(ok))


def compare_ots(row,expected,cam):
    def ndc(point):
        q = world_to_camera_view(S,cam,point)
        assert q.z>0
        return list(q)
    crown = O['OTS · Look / crown'].matrix_world
    row.update(head_ndc=ndc(crown@V((0,-.03,.168))),tower_ndc=ndc(V((0,0,308))),
               lens_mm=cam.data.lens,focus_m=cam.data.dof.focus_distance,fstop=cam.data.dof.aperture_fstop)
    assert cam.data.shift_x==cam.data.shift_y==0 and row['src_frame']==expected['src_frame']
    errors = {k:math.dist(row[k],expected[k]) for k in ('camera_location','rotation_wxyz','head_ndc','tower_ndc')}
    errors.update({k:abs(row[k]-expected[k]) for k in ('lens_mm','focus_m','fstop')})
    assert max(errors.values())<1e-4,(row['frame_idx'],errors)
    row['errors'] = errors


def sightlines(ray,origin,atlas):
    sign = O['Stencil / B 07']
    center = sum((sign.matrix_world@V(v) for v in sign.bound_box),V())/8
    seen = {}
    for label,point,allowed in (('Atlas',O['Atlas'].matrix_world.translation,atlas),('B07',center,{sign.name})):
        direction = point-origin
        hit = ray.cast(origin,[direction.normalized()],direction.length+1)[0]
        clear = not hit or hit['object'] in allowed or hit['distance_m']>=direction.length-.01
        seen[label] = dict(clear=clear,first_hit=hit,target_distance_m=direction.length)
    return seen


def compare_panorama(cam,terrain,reference,graph):
    actual = projection(cam,graph)
    errors = {name:float(np.max(np.abs(np.array(x)-reference[name]))) for name,x in actual.items()}
    assert max(errors.values())<1e-5,errors
    base,combined = terrain.profile(cam)
    assert base==reference['profile']
    native = [abs(a-b) for a,b in zip(base,combined)]
    delta = [abs(a-b) for a,b in zip(reference['matched'],combined)]
    assert max(delta)==0,delta
    return dict(errors=errors,base_profile_matches=True,rock_y_px=base,ridge_and_rock_y_px=combined,
                max_silhouette_delta_px=max(delta),changed_columns=sum(d>0 for d in delta),
                native_r19_delta_px=max(native))


def audit_shot(key,spec,reference,expected):
    S.camera = cam = O[spec.camera]
    ridge = D.collections[p.RIDGE]
    ridge.hide_render = ridge.hide_viewport = not spec.ridge
    p.set_time(S,key,0)
    atlas = {o.name for o in [O['Atlas'],*O['Atlas'].children_recursive]}
    if key=='S06':
        terrain = Terrain(True)
        assert terrain.geo==reference['terrain']
    rows,occlusions = [],[]
    frozen = {}
    directions = list(sphere())
    for i in range(spec.count):
        src = p.set_time(S,key,i)
        graph = C.evaluated_depsgraph_get()
        assert S.camera==cam
        pos = cam.matrix_world.translation.copy()
        row = dict(frame_idx=i,src_frame=src,shutter=spec.shutter(i),camera_location=list(pos),
                   rotation_wxyz=list(cam.matrix_world.to_quaternion()),ray_count=len(directions))
        if key=='S01':
            compare_ots(row,expected[i],cam)
        if key=='S06':
            row['alignment'] = compare_panorama(cam,terrain,reference['frames'][i],graph)
        rays = SolidRays(graph,frozen)
        # Extend the 0.45 m probes to also identify the nearest surface outside the safety sphere.
        hits = rays.cast(pos,directions,512.)
        if not any(hits):
            hits = rays.cast(pos,directions,68000.)
        valid = [dict(**h,ray=j) for j,h in enumerate(hits) if h]
        nearest = min(valid,key=lambda x:x['distance_m'],default=None)
        row.update(nearest=nearest,collisions=[h for h in valid if h['distance_m']<=.45])
        if key=='S05':
            constraint = cam.constraints[JOIN]
            assert abs(constraint.influence-max(0,min(1,src-461,485-src)))<.0001
            row['rotation_bridge_weight'] = constraint.influence
            row['sightlines'] = sightlines(rays,pos,atlas)
            for label,sight in row['sightlines'].items():
                if not sight['clear']:
                    occlusions.append(dict(index=i,target=label,**sight))
        rows.append(row)
        if i%25==0:
            print(key,i,'/',spec.count,'source',src,'nearest',nearest,flush=True)
        del rays
    nearest = min((dict(**r['nearest'],frame_idx=r['frame_idx'],src_frame=r['src_frame'])
                   for r in rows if r['nearest']),key=lambda x:x['distance_m'])
    summary = dict(continuity=continuity(rows),nearest=nearest,radius_m=.45,rays=64*len(rows),
                   collision_count=sum(len(r['collisions']) for r in rows),occlusions=occlusions)
    if key=='S01':
        summary['max_error'] = {k:max(r['errors'][k] for r in rows) for k in rows[0]['errors']}
    if key=='S05':
        summary['rotation_bridge'] = dict(constraint=JOIN,source_window=[461,485],
            original_462_to_463_deg=S['r22_join_original_deg'],original_actions_preserved=True,
            guide_action=pbr.action(O[JOIN]),method='normalized cubic Hermite, matched endpoint velocities')
        assert summary['continuity']['max_rotation_deg']<2,summary['continuity']
    if key=='S06':
        alignment = [r['alignment'] for r in rows]
        summary['alignment'] = dict(max_errors={k:max(x['errors'][k] for x in alignment) for k in alignment[0]['errors']},
            samples=len(rows),terrain=terrain.geo,boundary=terrain.boundary,base_profiles_equal=True,
            columns_per_frame=41,changed_columns=sum(x['changed_columns'] for x in alignment),
            native_r19_overlap_max_delta_px=max(x['native_r19_delta_px'] for x in alignment[105:120]),
            l3_in_memory_surface=SNOW,
            max_silhouette_delta_px=max(x['max_silhouette_delta_px'] for x in alignment),
            overlap_max_delta_px=max(x['max_silhouette_delta_px'] for x in alignment[105:120]))
    print('Summary',key,json.dumps(summary,ensure_ascii=False)[:2400],flush=True)
    return dict(**summary,frames=rows)


def verify():
    baseline = p.read(p.TMP/'baseline.json')
    inv = inventory()
    assert inv==baseline,{k for k in inv if inv[k]!=baseline[k]}
    state = donor_state()
    assert state==p.read(p.TMP/'donor.json') and S.render.fps==30
    assert S['r22_output_frames']==563 and S['r22_output_fps']==30
    assert not any(x.library for x in (O[S01.camera],O[S01.camera].data,O[S01.camera].animation_data.action))
    ref = p.read(p.TMP/'reference.json')
    expected = p.read(p.S01_AUDIT)['samples_30fps']
    for key in p.SHOTS:
        rigs = p.visibility(S,key,p.L4)
        p.check_visibility(S,key,p.L4,rigs)
    physical_scene()
    shots = {}
    for key,spec in p.SHOTS.items():
        shots[key] = audit_shot(key,spec,ref,expected)
    for key,shot in shots.items():
        assert shot['continuity']['continuous'],(key,shot['continuity'])
        if key in ('S01','S03','S05'):
            assert not shot['collision_count'],key
        assert not shot['occlusions'],(key,shot['occlusions'][:4])
    assert sum(len(r['frames']) for r in shots.values())==563
    audit = dict(schema='r22-master-v1',utc=p.utc(),master=str(p.MASTER),source=str(p.SOURCE),
                 donor=str(p.DONOR),donor_settings=state,reopened=True,blender=bpy.app.version_string,
                 save=dict(compress=True,copy=True,relative_remap=False,save_version=0),
                 inventory=inv,invariants_equal=True,edit=p.edit(),shots=shots,
                 reference=dict(source=str(p.R19),vdb=ref['grids'],pelting=0),
                 ray_method='64 Fibonacci directions, evaluated solids and instances, atmospheric FX excluded',
                 protection=str(p.GUARD),rendered_frames=0)
    p.write(p.TMP/'verified.json',audit)


def main():
    if 'bpy' in sys.modules:
        worker(sys.argv[sys.argv.index('--')+1])
        return
    if sys.argv[1:]:
        raise SystemExit('Usage: python -B work/build_r22_master.py')
    with p.isolated('build'):
        assert p.read(p.GUARD)['before'][str(p.SOURCE)]==p.read(PULL)['output']
        workers = []
        for stage,path in [('donor',p.DONOR),('build',p.SOURCE),('reference',p.R19),('verify',p.MASTER)]:
            workers.append(dict(stage=stage,**p.launch(path,__file__,stage)))
        audit = p.read(p.TMP/'verified.json')
        audit.update(workers=workers,master_fingerprint=p.fingerprint(p.MASTER))
        p.write(p.AUDIT,audit)
    print('R22 CPU build and reopen complete',p.AUDIT,flush=True)


if __name__=='__main__':
    main()



