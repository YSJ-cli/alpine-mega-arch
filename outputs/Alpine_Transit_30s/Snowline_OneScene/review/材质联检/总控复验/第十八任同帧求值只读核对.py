"""仅供已有共享任务在同帧场景就绪后只读调用。无独立入口，不切帧，不渲染，不写文件。
统计只证明几何与命中归属，不测量节点着色结果。
"""
from pathlib import Path
import hashlib
import json
import math

def at(row,i):
    return list(row.values())[i] if isinstance(row,dict) else row[i]

def weights(p,verts,eps):
    import numpy as np
    a,b,c=verts
    u,v=b-a,c-a
    area=np.cross(u,v)
    l2=float(area@area)
    if not np.isfinite(l2) or l2<=1e-28:
        return None
    w=p-a
    wb=float(np.cross(w,v)@area)/l2
    wc=float(np.cross(u,w)@area)/l2
    bary=np.array([1-wb-wc,wb,wc])
    if not np.isfinite(bary).all() or min(bary)<-1.e-5 or np.linalg.norm(bary@verts-p)>eps:
        return None
    return bary

def matches(a,b):
    import numpy as np
    return bool(np.allclose(np.asarray(a),np.asarray(b),rtol=1.e-6,atol=1.e-6))

def source():
    root=Path(__file__).resolve().parent.parents[2]
    docs=[]
    for file,check in [('review/材质联检/总控复验/第十三任法线与遮挡隔离对照.json', 'cacd939be1221d98fe16c99e20d7fb2db099605f826f36deb21f9bfc01b83fa4'), ('review/材质联检/总控复验/第十一任逆光分层受光报告.json', 'f223c3a4a65300ecf71c4d2fa4269a1b01e78f69bb4ec98d4038c71aa1a1ffb1'), ('review/材质联检/总控复验/第十任分层受光报告.json', '0696bbdf3921e970df1aec7abe16ba1d458057d9604b05acf005979322c4514c')]:
        p=(root/file).resolve()
        if not p.is_relative_to(root):raise ValueError()
        data=p.read_bytes()
        if hashlib.sha256(data).hexdigest()!=check:raise ValueError()
        docs.append(json.loads(data.decode('utf-8-sig')))
    return docs

def requests(frame,docs):
    selection,left,right=docs
    sources=[d for d in (left,right) if at(d,1)==frame]
    if len(sources)!=1:raise ValueError()
    cases=[]
    for r in at(selection,7):
        if at(r,0)!=frame:continue
        i,j=at(r,1)
        if not (0<=i<9 and 0<=j<5):raise ValueError()
        ray=at(sources[0],8)[j*9+i]
        if (at(ray,0),at(ray,1))!=(i,j) or len(at(ray,4))!=1:raise ValueError()
        cases.append((ray,at(ray,4)[0]))
    if not cases:raise ValueError()
    return cases

def tagged(ob,key):
    if ob is None:return False
    return hashlib.sha256(ob.name_full.encode()).hexdigest()[:len(key)]==key

def face_check(me,face_id,matrix,point,normal,tolerance):
    import numpy as np
    if not 0<=face_id<len(me.polygons):return False,False,False
    invt=np.linalg.inv(matrix[:3,:3]).T
    found=False
    for tri in me.loop_triangles:
        if tri.polygon_index!=face_id:continue
        verts=np.array([me.vertices[k].co[:] for k in tri.vertices])@matrix[:3,:3].T+matrix[:3,3]
        bc=weights(point,verts,tolerance)
        if bc is None:continue
        found=True
        geometric=np.cross(verts[1]-verts[0],verts[2]-verts[0])
        geometric/=np.linalg.norm(geometric)
        aligned=bool(float(geometric@normal)>0.9999)
        if not aligned:continue
        corners=me.corner_normals
        if not len(corners):return True,True,False
        n=invt@(bc@np.array([corners[k].vector[:] for k in tri.loops]))
        usable=bool(np.isfinite(n).all() and np.linalg.norm(n)>1.e-12)
        return True,True,usable
    return found,False,False

def audit_current_frame(scene,depsgraph):
    """由已持有共享队列的调用方提供同一场景和依赖图。仅返回统计，不输出原始数据。"""
    import numpy as np
    from mathutils import Vector
    if depsgraph.scene_eval.original!=scene or scene.frame_subframe!=0:
        raise ValueError()
    frame=scene.frame_current
    if depsgraph.scene_eval.frame_current!=frame:raise ValueError()
    cases=requests(frame,source())
    counts=dict(抽样点=len(cases),同帧射线=0,唯一实例=0,匹配材质=0,求值面命中=0,几何方向一致=0,可插值角点法线=0,着色实测通过=False)
    for ray,h in cases:
        eye=Vector(at(ray,2))
        direction=Vector(at(ray,3)).normalized()
        point=Vector(at(h,9))
        if (point-eye).dot(direction)<0:direction.negate()
        eps=max(1.e-5,2.e-6*max(1.0,point.length))
        if (point-eye).cross(direction).length>eps:continue
        hit,world,geo,face,obj,mw=scene.ray_cast(depsgraph,eye,direction,distance=(point-eye).length+eps)
        if not hit or not tagged(obj,at(h,0)) or (world-point).length>eps or face!=at(h,5):continue
        if geo.dot(Vector(at(h,10)))<0.9999:continue
        counts['同帧射线']+=1
        # 依赖图实例迭代器的记录仅在本次迭代内有效。
        occurrences=0
        metrics=None
        for instance in depsgraph.object_instances:
            ev=instance.object
            if ev.type!='MESH' or not tagged(ev.original,at(h,0)) or not matches(instance.matrix_world,mw):continue
            occurrences+=1
            if occurrences>1:break
            mesh=ev.to_mesh(preserve_all_data_layers=True,depsgraph=depsgraph)
            try:
                if mesh is None or not 0<=face<len(mesh.polygons):continue
                mi=mesh.polygons[face].material_index
                if not 0<=mi<len(ev.material_slots) or not tagged(ev.material_slots[mi].material,at(h,1)):continue
                mesh.calc_loop_triangles()
                metrics=face_check(mesh,face,np.asarray(mw,dtype=float),np.array(point),np.asarray(at(h,10)),eps)
            finally:
                ev.to_mesh_clear()
        if occurrences!=1:continue
        counts['唯一实例']+=1
        if metrics is None:continue
        counts['匹配材质']+=1
        for k,result in zip(('求值面命中','几何方向一致','可插值角点法线'),metrics):
            counts[k]+=int(result)
    return counts
