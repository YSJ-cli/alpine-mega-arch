"""从源场景的灯具、插孔和连线构造最小只读副本，执行补丁与逆向测试。"""
import math
from types import SimpleNamespace as NS
from extract import *
import patch
class Proxy:
    def __init__(self,**kw):self.__dict__.update(kw)
class Mat:
    def __init__(self,m):self.a=m;self.translation=m[:3,3]
    def __getitem__(self,k):return self.a[k]
def clone(db):
    sc=db.types['Scene'][0]
    tr=sc.link('world').link('nodetree')
    nds={}
    socks={}
    for n in tr.chain('nodes'):
        mock=Proxy(bl_idname=n['idname'],inputs=[],is_active_output=True,operation='DOT_PRODUCT' if n['custom1']==7 else '')
        nds[n]=mock
        if mock.bl_idname=='ShaderNodeTexSky':
            sky=n.link('storage')
            mock.sun_disc=bool(sky['sun_disc'])
            mock.sun_elevation=sky['sun_elevation']
            mock.sun_rotation=sky['sun_rotation']
        for s in n.chain('inputs'):
            v=s.link('default_value')
            val=v.get('value') if v else None
            if v and v.typ=='bNodeSocketValueVector':val=val[:3]
            sock=NS(links=[],is_linked=False,default_value=val)
            mock.inputs.append(sock)
            socks[s]=sock
    for link in tr.chain('links'):
        to=socks[link.link('tosock')]
        fr=link.link('fromsock')
        to.links.append(NS(from_node=nds[link.link('fromnode')],from_socket=NS(identifier=fr['identifier'])))
        to.is_linked=True
    tree=NS(nodes=list(nds.values()),animation_data=tr.get('adt'))
    lamps=[]
    for o in db.types['Object']:
        if o['type']!=10:continue
        l=o.link('data')
        typ={1:'SUN',4:'AREA',0:'POINT'}.get(l['type'],'OTHER')
        d=NS(type=typ,angle=l['sun_angle'],energy=l['energy'],size=l['area_size'],color=tuple(l[c] for c in 'rgb'),
            use_shadow=bool(l['mode']&1),animation_data=l['adt'],specular_factor=l.get('spec_fac',1.))
        lamps.append(NS(type='LIGHT',data=d,hide_render=bool(o['restrictflag']&4),parent=o['parent'] or None,
            animation_data=o['adt'],constraints=o['constraints']['first'],matrix_world=Mat(matrix(o,1498,{}))))
    return NS(objects=lamps,world=NS(node_tree=tree))
def validate(db):
    s=clone(db)
    sun,sky,all_dirs,area=patch.binding(s,True)
    assert len(area)==5
    assert len(all_dirs)==6
    old=[tuple(x.default_value) for x in all_dirs]
    assert sum(patch.near(x,patch.SUN) for x in old)==2
    obs=patch.to_sun(sun)
    angles=[math.degrees(math.acos(min(1.,np.dot(patch.unit(v),obs)))) for v in old]
    topology=lambda:tuple((id(n),tuple(tuple(id(l) for l in i.links) for i in n.inputs)) for n in s.world.node_tree.nodes)
    states=lambda:tuple((o.hide_render,o.data.energy,tuple(o.data.color)) for o in s.objects if patch.fake_index(o) is None)
    before=topology(),states()
    original=(sky.sun_disc,sky.sun_rotation,sky.sun_elevation)
    sun.data.specular_factor=0
    try:patch.apply(s)
    except ValueError:pass
    else:raise AssertionError('故障回滚未触发')
    assert [x.default_value for x in all_dirs]==old and original==(sky.sun_disc,sky.sun_rotation,sky.sun_elevation)
    sun.data.specular_factor=1
    report=patch.apply(s)
    assert patch.apply(s)['改动项数']==0
    assert (topology(),states())==before and patch.verify(s)['统一方向数']==6
    # 与本机内置着色器对应的球坐标换算。独立于补丁的反算函数。
    a,b=sky.sun_elevation-math.pi/2,sky.sun_rotation-math.pi/2
    check=(math.sin(a)*math.cos(b), math.sin(a)*math.sin(b),math.cos(a))
    assert math.dist(check,obs)<2e-6
    all_dirs[0].default_value=(0.,1.,0.)
    try:patch.verify(s)
    except ValueError:pass
    else:raise AssertionError('未检出偏向')
    report.update(灯具总量=len(s.objects),偏向角=sorted(round(float(x),4) for x in angles if x>.001),
                  世界方向=obs,天空仰角=math.degrees(original[2]),旧方位=math.degrees(original[1])+90,
                  空间误差=math.dist(check,obs))
    return report
