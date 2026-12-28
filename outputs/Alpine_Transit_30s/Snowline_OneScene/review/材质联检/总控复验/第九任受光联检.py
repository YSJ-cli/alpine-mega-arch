from pathlib import Path
import sys, time, os, traceback
import sys, os, json, math, time, runpy, traceback, bpy
HOME=Path(__file__).resolve().parent
BASE=HOME.parent
sys.path.insert(0,str(BASE))
from 八边界图检组合 import *
sys.path.insert(0,str(HOME))
from 单太阳与局部光源量测 import rays as prior_geometry
from mathutils import Vector
from collections import Counter
def checked_scene():
    ticket = read(Path(sys.argv[sys.argv.index('--') + 1]))
    started = time.monotonic()
    row = ticket['row']
    k = row['key']
    diag = {}
    plan = read(C / 'review/plan.json')
    file = Path(plan['source'])
    before = file.stat().st_mtime_ns
    need(digest(file) == plan['sha256'] == ticket['source'], 152)
    for name, value in ticket['tools'].items():
        need(digest(H / name) == value, 153)
    need(row in read(H / '静帧清单.json')['rows'] and k != 'TR2', 154)
    s = prepare(file, row, ticket['tasks'], diag)
    proof = diag['sun_surface']
    if not isinstance(proof, dict) or not proof:
        raise ValueError(181)
    if bpy.context.scene != s or not s.camera or (not s.world):
        raise ValueError(182)
    return s, proof

HERE=Path(__file__).resolve().parent
REPORT=HERE/"第九任受光核算.json"
def require9(ok):
    if not ok: raise ValueError("核查条件不满足")
def unit(v):
    require9(v.length>1.0e-10)
    return v.normalized()
def cnum(x):return round(float(x),7)
def color_key(o):
    # 只保留来源类别。物体名只作本地归类，无法据此证明灯具实体存在。
    k=' '.join([o.name,o.data.name]+[c.name for c in o.users_collection]).casefold()
    for category, words in [
        ('跑道与引导','runway taxiway airfield approach beacon marker runwaylight 导航 进近 机场 跑道 航标 信标 引导'),
        ('交通与道路','street roadway highway vehicle headlight taillight lamp post 路灯 道路 车灯 路面 灯杆 交通'),
        ('建筑与窗','city building window facade interior tower hall 城市 建筑 窗 室内 立面 塔楼'),
        ('座舱与飞机','cockpit plane jet cabin fuselage aircraft dashboard instrument 机翼 机舱 座舱 飞机 舱内 仪表'),
        ('环境与补光','fill fake bounce rim wash backlight keylight softbox 补光 反光板 提亮 环境光 轮廓'),
        ('拱与设施','arch bridge platform support 拱 桥 平台 设施')]:
        if any(w in k for w in words.split()):return category
    return '未归类'
def graph(tree):
    if not tree:return []
    out=[n for n in tree.nodes if n.type in {'OUTPUT_MATERIAL','OUTPUT_WORLD','OUTPUT_LIGHT'} and n.is_active_output]
    nodes=[];seen=set()
    while out:
        n=out.pop();key=n.as_pointer()
        if key in seen:continue
        seen.add(key);nodes.append(n)
        for p in n.inputs:
            if p.enabled:out.extend(a.from_node for a in p.links if a.is_valid)
    return nodes
def inputs(mat):
    a=graph(mat.node_tree) if mat and getattr(mat,'node_tree',None) else []
    kinds=Counter(n.type for n in a)
    flags=Counter()
    if not a:flags['无活动材质图']+=1
    for node in a:
        if node.mute:flags['静音分支待核']+=1
        if node.type=='GROUP':flags['嵌套组待核']+=1
        if node.type=='NORMAL_MAP':
            src=node.inputs.get('Color')
            if node.space=='TANGENT':flags['切线法线']+=1
            if src and src.is_linked:
                t=src.links[0].from_node
                if t.type=='TEX_IMAGE' and t.image and t.image.colorspace_settings.is_data:flags['数据贴图']+=1
                else:flags['法线来源待核']+=1
            else:flags['法线无输入']+=1
        if node.type=='BUMP':
            if not node.inputs['Height'].is_linked:flags['凹凸无高度输入']+=1
            if node.inputs['Strength'].is_linked:flags['动态强度']+=1
        if node.type in {'BSDF_TRANSPARENT','BSDF_GLASS','BSDF_REFRACTION','HOLDOUT'}:flags['可能透射']+=1
        if node.type=='BSDF_PRINCIPLED':
            for a1 in ('Transmission Weight','Alpha'):
                item=node.inputs.get(a1)
                if item and (item.is_linked or (item.default_value<0.9999 if a1=='Alpha' else item.default_value>1e-5)):
                    flags['可能透射']+=1
            if node.inputs['Roughness'].is_linked:flags['动态粗糙度']+=1
    return kinds,flags
def hitmat(obj,idx):
    if not obj or obj.type!='MESH' or idx<0 or idx>=len(obj.data.polygons):return None
    n=obj.data.polygons[idx].material_index
    return obj.material_slots[n].material if n<len(obj.material_slots) else None
def skyinfo(s,normal):
    a=graph(s.world.node_tree);result=[]
    for n in a:
        if n.type!='TEX_SKY':continue
        v=Vector((-math.sin(n.sun_rotation)*math.cos(n.sun_elevation),math.cos(n.sun_rotation)*math.cos(n.sun_elevation),math.sin(n.sun_elevation)))
        def scalar(*keys):
            for k in keys:
                value=getattr(n,k,None)
                if isinstance(value,(float,int)):return cnum(value)
            return None
        result.append(dict(仰角=cnum(math.degrees(n.sun_elevation)),旋转=cnum(math.degrees(n.sun_rotation)),天空方向与太阳夹角=cnum(math.degrees(v.angle(normal))),向量接线=n.inputs[0].is_linked,太阳盘=bool(n.sun_disc),直径=cnum(math.degrees(n.sun_size)),空气=scalar('air_density'),尘埃=scalar('dust_density'),气溶胶=scalar('aerosol_density'),臭氧=scalar('ozone_density'),天空类型=n.sky_type))
    return dict(直接可追溯天空=result,组待核=sum(n.type=='GROUP' for n in a),相机射线分支=sum(n.type=='LIGHT_PATH' for n in a))
def occlusion(s,dg,p,d,limit):
    if limit<=0:return 2
    yes,q,n,idx,o,m=s.ray_cast(dg,p,d,distance=limit)
    if not yes:return 0
    if not o or o.hide_render or not o.visible_shadow or not o.visible_camera:return 2
    mat=hitmat(o,idx)
    if not mat:return 2
    k,flags=inputs(mat)
    return 2 if flags['可能透射'] or flags['嵌套组待核'] or flags['无活动材质图'] else 1
def local_probe(s,dg,cam,lights,sun):
    # 直射估计只作距衰排序，面积灯、节点灯与能量值不替代照度。
    data=Counter();buckets={};targets=[];rows=[];audit=Counter()
    for i,(o,m) in enumerate(lights):
        d=o.data;kind=color_key(o);key=kind+'_'+d.type
        k=buckets.setdefault(key,dict(数量=0,最小能量=1e30,最大能量=0,自定义范围=0,无阴影=0,节点=0,有链接=0,镜面启用=0))
        k['数量']+=1;k['自定义范围']+=int(bool(getattr(d,'use_custom_distance',False)));k['无阴影']+=int(not getattr(d,'use_shadow',True))
        k['节点']+=int(bool(getattr(d,'use_nodes',getattr(d,'node_tree',None))));k['有链接']+=int(any(getattr(getattr(o,'light_linking',None),s1,None)!=None for s1 in ('receiver_collection','blocker_collection')))
        k['最小能量']=min(k['最小能量'],cnum(d.energy));k['最大能量']=max(k['最大能量'],cnum(d.energy))
        k['镜面启用']+=int(getattr(o,'visible_glossy',True) and getattr(d,'specular_factor',1)>0)
        targets.append((key,d,m.translation.copy(),unit(m.to_quaternion()@Vector((0,0,-1)))))
    corners=cam.data.view_frame(scene=s);o=cam.matrix_world.translation.copy();rot=cam.matrix_world.to_quaternion()
    for iy in range(5):
        for ix in range(9):
            x=(ix+0.5)/9;y=(iy+0.5)/5
            cp=corners[0].lerp(corners[3],x).lerp(corners[1].lerp(corners[2],x),y)
            dv=unit(rot@cp);near=cam.data.clip_start/max(1e-6,-cp.normalized().z)
            yes,p,n,idx,obj,m=s.ray_cast(dg,o+dv*near,dv,distance=cam.data.clip_end*1.2)
            if not yes: data['未命中']+=1;continue
            mat=hitmat(obj,idx)
            if not mat or obj.hide_render or not obj.visible_camera: data['视线待核']+=1;continue
            n=unit(n);v=-dv
            if n.dot(v)<=0: data['背面待核']+=1;continue
            g,fl=inputs(mat);audit.update(fl);audit['活动凹凸']+=g['BUMP'];audit['活动法线贴图']+=g['NORMAL_MAP']
            audit['可用视线']+=1
            dot=n.dot(sun);eye=unit(n*(2*n.dot(v))-v);mis=math.degrees(eye.angle(sun))
            eps=max(0.0003,max(map(abs,p),default=1)*2**-20,(p-o).length*1e-6)
            start=p+n*eps
            vis=occlusion(s,dg,start,sun,1.0e6) if dot>0 else 3
            data[['日心未挡','日心几何遮挡','日心待核','背日'][vis]]+=1
            if dot>0 and mis<=1:data['几何反射一度内']+=1
            m1=[]
            for j,(key,d,pos,axis) in enumerate(targets):
                off=pos-start;dist=off.length
                if dist<=eps: data['距离极近']+=1;continue
                if getattr(d,'use_custom_distance',False) and dist>d.cutoff_distance:data['超出光距']+=1;continue
                ld=off/dist;inc=n.dot(ld);cone=axis.dot(-ld)
                if inc<=0:data['背向局部灯']+=1;continue
                if d.type=='SPOT' and cone<math.cos(d.spot_size/2):data['光锥外']+=1;continue
                if d.type=='AREA' and cone<=0:data['面灯背侧']+=1;continue
                weight=d.energy*inc/(dist*dist)
                m1.append((weight,j,ld,dist,key))
            m1.sort(key=lambda t:-t[0])
            data['局部中心几何可达上界']+=len(m1)
            for w,j,l,dist,key in m1[:4]:
                tag=occlusion(s,dg,start,l,dist-eps)
                data[['局部中心未挡','局部中心被挡','局部中心待核'][tag]]+=1
                if tag==0 and not targets[j][1].use_shadow:data['无阴影未挡样点']+=1
            rows.append([ix,iy,cnum(dot),vis,cnum(mis),len(m1),cnum(sum(x[0] for x in m1[:4])),cnum(sum(x[0] for x in m1)),int(bool(g['BUMP'])),int(bool(fl['可能透射']))])
    return dict(局部分类=buckets,几何抽样=data,活动链路=audit,测点列=['横格','纵格','法线点积','日心分类','反射夹角度','局部上界数','前四排序权重','全部排序权重','有凹凸','可能透射'],测点=rows)
def main9():
    require9(not REPORT.exists())
    sc,proof=checked_scene()
    dg=bpy.context.evaluated_depsgraph_get();dg.update()
    lights=[];sun=[]
    for ins in dg.object_instances:
        obj=ins.object
        if obj.type!='LIGHT' or obj.hide_render or obj.data.energy<=0:continue
        pair=(obj,ins.matrix_world.copy())
        (sun if obj.data.type=='SUN' else lights).append(pair)
    require9(len(sun)==1)
    o,m=sun[0];v=unit(m.to_quaternion()@Vector((0,0,1)))
    require9(sc.render.threads==2 and sc.cycles.device=='CPU')
    raw=prior_geometry(sc,v,9,5,13,256)
    result=dict(场景已组合=True,太阳数=1,太阳向量=[cnum(x) for x in v],太阳角直径=cnum(math.degrees(o.data.angle)),太阳仰角=cnum(math.degrees(math.asin(v.z))),太阳有阴影=bool(o.data.use_shadow),局部总数=len(lights),天空核算=skyinfo(sc,v),原几何检验=raw,成片验收=False)
    result.update(local_probe(sc,dg,sc.camera.evaluated_get(dg),lights,v))
    result['边界']='只读几何测量。局部光源按灯具中心抽查。透射、面灯、雾、着色法线及实际照度不能用该结果替代。'
    tmp=REPORT.with_suffix('.partial');tmp.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf8');tmp.rename(REPORT)
if __name__=='__main__':
    try:main9()
    except Exception as problem:
        details=[type(problem).__name__,[q.lineno for q in traceback.extract_tb(problem.__traceback__)]]
        (HERE/'第九任受光兼容状态.json').write_text(json.dumps(details),encoding='utf8')
        raise
