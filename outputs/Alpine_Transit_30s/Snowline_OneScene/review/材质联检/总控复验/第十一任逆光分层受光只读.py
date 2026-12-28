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
REPORT=HERE/"第十一任逆光分层受光报告.json"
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

from collections import Counter as _Tally,defaultdict as _group
import hashlib as _hash
import statistics as _stats
from mathutils import Vector as _V

def _n(v):
    return round(float(v),7)
def _vec(v):
    return [_n(x) for x in v]
def _dig(o):
    return _hash.sha256(o.name_full.encode('utf-8')).hexdigest()[:14] if o else None
def _enabled(o, mode):
    return not getattr(o,'hide_render',False) and getattr(o,'visible_'+mode,True)
def _inp(node,key,default=None):
    s=node.inputs.get(key)
    if not s or s.is_linked: return default
    v=s.default_value
    return _n(v) if isinstance(v,(int,float)) else default
def _reach(tree,mode):
    if not tree:return [],True
    sinks=[n for n in tree.nodes if n.type==mode and getattr(n,'is_active_output',True) and getattr(n,'target','ALL') in {'ALL','CYCLES'}]
    if len(sinks)>1 and any(n.target=='CYCLES' for n in sinks):sinks=[n for n in sinks if n.target=='CYCLES']
    seen=set();order=[];multi=False
    def follow(n):
        nonlocal multi
        if n.as_pointer() in seen:return
        seen.add(n.as_pointer());order.append(n)
        if n.type in {'GROUP','SCRIPT'} or n.mute:multi=True
        for s in n.inputs:
            for l in s.links:
                if l.is_valid and not getattr(l,'is_muted',False):follow(l.from_node)
    for n in sinks:follow(n)
    return order,multi or len(sinks)!=1
def _profile(m):
    if m is None:return {'kind':'empty','normal':'unknown'}
    nodes,unk=_reach(m.node_tree,'OUTPUT_MATERIAL')
    ty=_Tally(n.type for n in nodes)
    pr=[n for n in nodes if n.type=='BSDF_PRINCIPLED']
    alpha=[_inp(n,'Alpha') for n in pr]
    trans=[_inp(n,'Transmission Weight',_inp(n,'Transmission')) for n in pr]
    rough=[_inp(n,'Roughness') for n in pr]
    allnormal=[n for n in nodes if n.type in ('NORMAL_MAP','BUMP')]
    nm=[n for n in allnormal if n.type=='NORMAL_MAP']
    tex=[]
    for n in nm:
        source=n.inputs['Color']
        for link in source.links:
            im=getattr(link.from_node,'image',None)
            tex.append(bool(getattr(im.colorspace_settings,'is_data',False)) if im else None)
    norm=('mapped' if nm else 'bump' if ty['BUMP'] else 'none')
    k='unknown'
    if not unk and ty['OUTPUT_MATERIAL'] and not ty['VOLUME_SCATTER'] and not ty['VOLUME_ABSORPTION'] and not ty['PRINCIPLED_VOLUME']:
        sink=next(n for n in nodes if n.type=='OUTPUT_MATERIAL')
        source=sink.inputs['Surface'].links
        head=source[0].from_node if source else None
        if head and not sink.inputs['Volume'].is_linked:
            if head.type=='BSDF_PRINCIPLED':
                a=_inp(head,'Alpha');t=_inp(head,'Transmission Weight',_inp(head,'Transmission'))
                if a==0:k='transparent'
                elif a==1 and t==0:k='opaque'
                elif a==1 and t is not None and t>0:k='transmission'
                elif a is not None and a<1:k='alpha'
            elif head.type=='BSDF_TRANSPARENT':
                s=head.inputs['Color']
                k='transparent' if not s.is_linked and min(s.default_value[:3])>=.999999 else 'filtered'
            elif head.type in {'BSDF_GLASS','BSDF_REFRACTION','BSDF_TRANSLUCENT'}:k='transmission'
            elif head.type in {'BSDF_DIFFUSE','BSDF_GLOSSY','BSDF_ANISOTROPIC','EMISSION','BSDF_VELVET'}:k='opaque'
            elif head.type in {'MIX_SHADER','ADD_SHADER'}:k='mixture'
    return dict(kind=k,normal=norm,id=_dig(m),cull=bool(m.use_backface_culling),nodes=dict(ty),
        linked_normal=sum(int(bool(n.inputs.get('Normal') and n.inputs['Normal'].is_linked)) for n in pr),
        maps=[dict(space=n.space,uv_named=bool(n.uv_map),power=_inp(n,'Strength')) for n in nm],
        data_inputs=tex,bump=[[_inp(n,'Strength'),_inp(n,'Distance'),bool(n.invert)] for n in allnormal if n.type=='BUMP'],
        alpha=alpha,transmission=trans,roughness=rough)
def _mat(ob,face,dg):
    if ob is None or ob.type!='MESH' or face<0:return None,None
    try:
        ev=ob.evaluated_get(dg)
        if face>=len(ev.data.polygons):return None,ev
        mi=ev.data.polygons[face].material_index
        return (ev.material_slots[mi].material if mi<len(ev.material_slots) else None),ev
    except (RuntimeError,ReferenceError,IndexError):return None,None

def _lamp_list(lamps):
    rows=[]
    for ob,mx in lamps:
        d=ob.data
        nodes,unk=_reach(d.node_tree,'OUTPUT_LIGHT')
        lower=ob.name.lower()+' '+d.name.lower()
        tags=[i for i,keys in enumerate([('road','street','路灯','道路'),('fill','ambient','补光','环境光'),('cockpit','仪表','座舱'),('lamp','bulb','灯泡'),('hangar','机库'),('vehicle','car','车灯')]) if any(k in lower for k in keys)]
        rows.append(dict(id=_dig(ob),data=_dig(d),type=d.type,location=_vec(mx.translation),direction=_vec((mx.to_3x3()@_V((0,0,-1))).normalized()),
            hint=tags,power=_n(d.energy),color=_vec(d.color),shadow=bool(d.use_shadow),hide=bool(ob.hide_render),node_tree=bool(d.use_nodes),linked=bool(ob.parent),group=bool(unk),
            size=_n(getattr(d,'size',getattr(d,'shadow_soft_size',0))),reach=_n(d.cutoff_distance) if getattr(d,'use_custom_distance',False) else None,
            diffuse=bool(ob.visible_diffuse),glossy=bool(ob.visible_glossy),through=bool(ob.visible_transmission),
            nodes=dict(_Tally(n.type for n in nodes)),strength=[_inp(n,'Strength') for n in nodes if n.type=='EMISSION']))
    return rows
def _disk(center,angle,k):
    p=center.orthogonal().normalized();q=center.cross(p).normalized()
    for i in range(k):
        r=math.sqrt((i+.5)/k)*math.tan(angle*.5);a=i*2.399963229728653
        yield (center+r*(math.cos(a)*p+math.sin(a)*q)).normalized()
def _sky(center,k):
    p=center.orthogonal().normalized();q=center.cross(p).normalized()
    for i in range(k):
        z=math.sqrt(1-(i+.5)/k);a=i*2.399963229728653
        yield (z*center+math.sqrt(1-z*z)*(math.cos(a)*p+math.sin(a)*q)).normalized()


def _audit(sc,dg,cam,lights,sun,angle):
    cache={};stats=_Tally()
    def ray(start,d,limit,mode,trail=None):
        stats['paths']+=1
        if limit<=0:return 'range',None
        p=start.copy(); last=None
        for layer in range(24):
            stats['casts']+=1
            ok,pos,n,face,ob,matx=sc.ray_cast(dg,p,d,distance=limit)
            if not ok:return 'clear',None
            dist=(pos-p).dot(d)
            if dist<-.0001:return 'precision',None
            mat,ev=_mat(ob,face,dg)
            key=_dig(mat)
            if key not in cache:cache[key]=_profile(mat)
            profile=cache[key]
            back=n.dot(d)>=0
            renderable=_enabled(ob,mode) and (ev is None or _enabled(ev,mode))
            item=dict(object=_dig(ob),material=key,mode=mode,kind=profile['kind'],enabled=renderable,
                face=int(face),back=back,step=_n(dist),depth=_n((pos-start).dot(d)),point=_vec(pos),normal=_vec(n))
            if trail is not None:trail.append(item)
            if not renderable or profile['kind']=='transparent':
                stats['skipped']+=1
                sig=(item['object'],face)
                if sig==last and dist<1e-6:return 'precision',None
                last=sig
                eps=max(1e-5,max(abs(v) for v in pos)*3.5e-7)
                p=pos+eps*d; limit-=dist+eps
                if limit<=0:return 'range',None
                continue
            if n.length<.1 or not mat:return 'unknown',None
            if profile['kind']!='opaque':return profile['kind'],(item,pos,n)
            return 'opaque',(item,pos,n)
        return 'cap',None
    fr=cam.data.view_frame(scene=sc); eye=cam.matrix_world.translation.copy()
    rot=cam.matrix_world.to_quaternion(); begin=cam.data.clip_start; end=cam.data.clip_end
    if not cam.data.type=='PERSP':raise ValueError('projection')
    lamp_rows=_lamp_list(lights)
    rows=[]; samplepaths=[]
    for j in range(5):
        for i in range(9):
            u=(i+.5)/9;v=(j+.5)/5
            near=fr[0].lerp(fr[3],u).lerp(fr[1].lerp(fr[2],u),v)
            direction=(rot@near).normalized();cosine=-near.normalized().z
            p=eye+direction*(begin/cosine)
            row={'i':i,'j':j,'origin':_vec(p),'view':_vec(direction),'layers':[]}
            before=[];row['near_status']=ray(eye,direction,begin/cosine,'camera',before)[0]
            row['near_layers']=before
            status,hit=ray(p,direction,(end-begin)/cosine,'camera',row['layers'])
            row['status']=status
            rows.append(row)
            if len(row['layers']) and row['layers'][0]['enabled']:
                first=row['layers'][0]
                nextp=_V(first['point'])+direction*max(.00004,max(abs(a) for a in first['point'])*4e-7)
                tail=[];row['behind']=ray(nextp,direction,(end-begin)/cosine-first['depth'],'camera',tail)[0]
                row['next']=tail[:4]
            if status!='opaque':continue
            info,pos,n=hit
            n=n.normalized()
            orient=-n if n.dot(direction)>0 else n
            row['surface']=info
            row['sided_sun']=_n(n.dot(sun));row['facing_sun']=_n(orient.dot(sun))
            off=max(.00005,max(abs(x) for x in pos)*7e-7)
            row['eps']=_n(off); origin=pos+orient*off
            def shade(d,scale=1):
                if orient.dot(d)<=0:return 'below'
                return ray(pos+orient*(off*scale),d,1e6,'shadow')[0]
            row['center']=[shade(sun,q) for q in (.5,1,2)]
            rays11={'sun11':[],'sky11':[]}
            def tap11(tag,vec,state):
                rays11[tag].append(([float(a) for a in vec],state))
                return state
            row['disk'] = dict(_Tally((tap11('sun11', d, shade(d)) for d in _disk(sun, angle, 37))))
            row['sky'] = dict(_Tally((tap11('sky11', d, shade(d) if d.z > 0 else 'ground') for d in _sky(orient, 32))))
            refl=direction.reflect(orient).normalized()
            row['spec_sep']=_n(math.degrees(refl.angle(sun)))
            ref=[]; row['reflection']=ray(origin,refl,1e6,'glossy',ref)[0]
            row['ref_first']=ref[:2]
            near_lights=sorted([(float((_V(o['location'])-pos).length),k) for k,o in enumerate(lamp_rows)])[:5]
            row['local']=[]
            for distance,k in near_lights:
                target=lamp_rows[k]; delta=_V(target['location'])-pos
                dot=orient.dot(delta.normalized())
                row['local'].append([k,_n(distance),_n(dot),('below' if dot<=0 else ray(origin,delta.normalized(),max(distance-off,0),'shadow')[0])])
            row['directional11']=rays11
    for (ob,mx),item in zip(lights,lamp_rows):
        a=mx.translation.copy();nearby=[]
        for axis in [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]:
            st,hit=ray(a,_V(axis),max(2,min(item['size']*2,25)),'shadow')
            nearby.append([st,hit[0]['depth'] if hit else None,hit[0]['object'] if hit else None])
        item['nearby']=nearby
    wnodes,_unknown=_reach(sc.world.node_tree,'OUTPUT_WORLD')
    return dict(version=1,frame=sc.frame_current,unit=_n(sc.unit_settings.scale_length),eye=_vec(eye),near=_n(begin),far=_n(end),
        projection=cam.data.type,camera=_dig(cam),samples=rows,lights=lamp_rows,profiles=list(cache.values()),counts=dict(stats),
        world=dict(_Tally(n.type for n in wnodes)),world_unknown=_unknown,sun=_vec(sun),diameter=_n(math.degrees(angle)),
        camera_engine=sc.render.engine,reliability='evaluated_viewport_geometry_only')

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
    result=_audit(sc,dg,sc.camera.evaluated_get(dg),lights,v,o.data.angle)
    tmp=REPORT.with_suffix('.partial');tmp.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf8');tmp.rename(REPORT)
if __name__=='__main__':
    try:main9()
    except Exception as problem:
        details=[type(problem).__name__,[q.lineno for q in traceback.extract_tb(problem.__traceback__)]]
        (HERE/'第十一任逆光分层受光异常.json').write_text(json.dumps(details),encoding='utf8')
        raise
