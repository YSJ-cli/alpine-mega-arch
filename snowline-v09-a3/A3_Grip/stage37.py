import sys, pathlib, math, json, os, shutil
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from placement import bpy, rig, origin, world, axis, objects, scene, root, cam, fmt, info, update, ground, center, Vector, Matrix, Quaternion, world_to_camera_view

sides=[('Right','R',1),('Left','L',-1)]

def tower():
    eye=cam.matrix_world.translation.copy()
    forward=-cam.matrix_world.col[2].xyz.normalized()
    aim=Vector((0,0,276.5))
    parts=[]
    for obj in scene.objects:
        if obj.type!='MESH' or obj.hide_render:continue
        span=obj.dimensions
        if not (70<span.x<240 and 70<span.y<240 and 90<span.z<440):continue
        middle=center(obj)
        if abs(middle.x)>4 or abs(middle.y)>4 or abs(middle.z-276)>100: continue
        parts.append(((middle-aim).length,obj))
    for _,obj in sorted(parts,key=lambda item:item[0])[:6]:
        evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        faces=evaluated.data.polygons
        info('tower candidate',obj.name,len(faces),fmt(center(obj)))
        if not faces:continue
        local_eye=evaluated.matrix_world.inverted()@eye
        def score(polygon):
            hit=evaluated.matrix_world@polygon.center
            return (hit-aim).length+.25*(hit-eye).length
        front=[polygon for polygon in faces if polygon.normal.dot(local_eye-polygon.center)>0]
        actual=evaluated.matrix_world@min(front or faces,key=score).center
        depth=(actual-eye).dot(forward)
        ndc=world_to_camera_view(scene,cam,actual)
        info('tower view',fmt(actual),fmt(ndc),depth)
        if 1150<depth<1550 and .4<ndc.x<.7 and .20<ndc.y<.68:
            return {'point':fmt(actual),'depth':depth,'part':obj.name,'selection':'face','view':fmt(ndc)}
    return {'point':fmt(aim),'depth':(aim-eye).dot(forward),'part':'tower body, center at 276.5 m','selection':'center','view':fmt(world_to_camera_view(scene,cam,aim))}

def focus_for_preview():
    data=cam.data
    target=tower()
    info('FOCUS',target)
    assert 1180<target['depth']<1550
    target['old']=data.dof.focus_distance
    target['fstop']=data.dof.aperture_fstop
    target['lens']=data.lens
    target['camera']=cam.name
    anim=data.animation_data
    if anim and anim.action:
        curves=anim.action.layers[0].strips[0].channelbag(anim.action_slot).fcurves
        for curve in curves:
            if curve.data_path=='dof.focus_distance':curve.mute=True
    data.dof.focus_object=None
    data.dof.use_dof=True
    data.dof.focus_distance=target['depth']
    scene.frame_set(37)
    assert abs(data.dof.focus_distance-target['depth'])<.02
    return target

def orient(bone,quaternion):
    matrix=quaternion.to_matrix().to_4x4()
    matrix.translation=bone.head.copy()
    bone.matrix=matrix
    update()

def arm(side,sign):
    bones=rig.pose.bones
    prefix='mixamorig:'+side
    upper,lower,hand=[bones[prefix+part] for part in ('Arm','ForeArm','Hand')]
    start=upper.head.copy()
    wrist=Vector((.309,.122,.978) if sign==1 else (-.304,.102,.970))
    lengths=(upper.length,lower.length)
    shoulder_wrist=wrist-start
    distance=shoulder_wrist.length
    assert abs(lengths[0]-lengths[1])<distance<sum(lengths)
    direction=shoulder_wrist.normalized()
    bend=Vector((sign*.40,-1,-.08))
    bend=(bend-direction*bend.dot(direction)).normalized()
    advance=(distance**2+lengths[0]**2-lengths[1]**2)/(2*distance)
    elbow=start+direction*advance+bend*math.sqrt(lengths[0]**2-advance**2)
    base={bone.name:(bone.vector.copy(),bone.matrix.to_quaternion()) for bone in (upper,lower,hand)}
    for bone,end in [(upper,elbow),(lower,wrist)]:
        old_direction,rotation=base[bone.name]
        orient(bone,old_direction.rotation_difference(end-bone.head)@rotation)
    pitch=math.radians(-37 if sign==1 else -25)
    orient(hand,Quaternion((1,0,0),pitch)@base[hand.name][1])
    info('arm pose',side,fmt(upper.head),fmt(lower.head),fmt(hand.head),fmt(hand.tail))
    hand_name=hand.name
    middle=bones[hand_name+'Middle1'].head.copy()
    palm=middle+Vector((-sign*.032,-.006,-.003))
    for digit in ('Index','Middle','Ring','Pinky'):
        for number,degrees in enumerate((15,32,28),1):
            finger=bones[hand_name+digit+str(number)]
            orient(finger,Quaternion((0,0,1),math.radians(sign*degrees))@finger.matrix.to_quaternion())
    for number,degrees in enumerate((12,14,10),1):
        bone=bones[hand_name+'Thumb'+str(number)]
        orient(bone,Quaternion((1,0,0),math.radians(-degrees))@bone.matrix.to_quaternion())
    info('palm',side,fmt(palm),fmt(bones[hand_name+'Thumb3'].tail),fmt(bones[hand_name+'Middle3'].tail))
    return hand, palm

def pole_set(side,letter,sign,hand,palm):
    pole=objects['EX | grip origin '+letter]
    for curve in pole.animation_data.drivers:
        variable=curve.driver.variables[0].targets[0]
        info('driver',letter,variable.id.name,variable.data_path,variable.id.path_resolve(variable.data_path))
    for constraint in pole.constraints:info('socket',constraint.name,constraint.target.name,constraint.subtarget,constraint.influence)
    for curve in list(pole.animation_data.drivers):curve.mute=True
    for constraint in pole.constraints:constraint.mute=True
    update()
    fall=Vector((sign*.081,.112 if sign==1 else .084,-1)).normalized()
    up=-fall
    rotation=Vector((0,0,1)).rotation_difference(up)@Quaternion((0,0,1),math.pi)
    relative=rotation.to_matrix().to_4x4()
    relative.translation=palm
    pivot=hand.matrix.copy()
    pivot.translation=hand.tail.copy()
    pole.parent=rig
    pole.parent_type='BONE'
    pole.parent_bone=hand.name
    pole.matrix_parent_inverse=Matrix.Identity(4)
    pole.matrix_basis=pivot.inverted()@relative
    update()
    expected=world@palm
    info('grip',letter,fmt(pole.matrix_world.translation-origin),'error',(pole.matrix_world.translation-expected).length)
    assert (pole.matrix_world.translation-expected).length<.002
    tip=next(obj for obj in pole.children_recursive if obj.name.startswith('EX | carbide'))
    tip_dir=axis@fall
    distance=.98
    for iteration in range(5):
        surface,name=ground(expected+tip_dir*distance)
        distance=(expected.z-surface+.046)/(-tip_dir.z)
    retraction=1.167-distance
    assert -.01<retraction<.49
    for stage,amount in [('II',.285*retraction/.532),('III',retraction)]:
        tube=objects['EX | tube '+stage+' '+letter]
        for curve in tube.animation_data.drivers:curve.mute=True
        tube.location.z=amount
    for obj in pole.users_collection[0].objects:
        if obj.name.startswith(('EX | cinch webbing ','EX | retainer ','EX | keeper ')):
            if obj.animation_data:
                for curve in obj.animation_data.drivers:
                    if curve.data_path in ('hide_render','hide_viewport'):curve.mute=True
            obj.hide_render=True
            obj.hide_viewport=True
    update()
    end=center(tip)
    surface,name=ground(end)
    buried=surface-end.z
    info('contact',letter,buried,'tip',fmt(end-origin),'visible',not tip.hide_render)
    assert .012<buried<.082 and not tip.hide_render
    return {'grip':fmt(palm),'driver':hand.name,'height':palm.z,'below_belt':objects['Belt buckle.001'].matrix_world.translation.z-expected.z,'snow':name,'tip_depth':buried,'extension':distance,'wrist':fmt(hand.head),'anchor':fmt(hand.matrix.inverted()@palm)}

def build():
    result={}
    original={name:rig.pose.bones['mixamorig:'+name].head.copy() for name in ['Head','Spine','LeftFoot','RightFoot']}
    strip=rig.animation_data.nla_tracks[0].strips[0]
    for layer in strip.action.layers:
        for segment in layer.strips:
            for bag in segment.channelbags:
                for curve in bag.fcurves:
                    if any(('mixamorig:'+side+part) in curve.data_path for side,letter,sign in sides for part in ('Hand','ForeArm','Arm')):curve.mute=True
    update()
    for side,letter,sign in sides:
        hand,palm=arm(side,sign)
        result[side]=pole_set(side,letter,sign,hand,palm)
    for frame in (1,37,95,180,752,2082,37):
        scene.frame_set(frame)
        for side,letter,sign in sides:
            hand=rig.pose.bones[result[side]['driver']]
            pole=objects['EX | grip origin '+letter]
            error=(pole.matrix_world.translation-world@hand.matrix@Vector(result[side]['anchor'])).length
            assert error<.002 and .915<pole.matrix_world.translation.z-origin.z<.995,(frame,side,error,pole.matrix_world.translation.z-origin.z)
            assert not next(obj for obj in pole.children_recursive if obj.name.startswith('EX | ergonomic grip')).hide_render
    for name,point in original.items():assert (rig.pose.bones['mixamorig:'+name].head-point).length<.001
    result['focus']=focus_for_preview()
    info('VALIDATED',result)
    return result

if __name__=='__main__':
    checks=build()
    (root/'checks37.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')
