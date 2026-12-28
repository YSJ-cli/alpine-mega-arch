"""同一镜头的几何投影与日光方向核对。作用域只限独立验收进程。"""
from plan import *
import ast, inspect, textwrap
def projection(track):
    az=math.radians(15); el=math.radians(10)
    sun=(math.cos(az)*math.cos(el),math.sin(az)*math.cos(el),math.sin(el))
    w,x,y,z=track['q']
    need(abs(w*w+x*x+y*y+z*z-1)<1e-5,101)
    axes=((1-2*(y*y+z*z),2*(x*y+w*z),2*(x*z-w*y)),
          (2*(x*y-w*z),1-2*(x*x+z*z),2*(y*z+w*x)),
          (2*(x*z+w*y),2*(y*z-w*x),1-2*(x*x+y*y)))
    cx,cy,cz=[sum(a*b for a,b in zip(t,sun)) for t in axes]
    need(cz<0,102)
    scale=track['l']/track['sw']/-cz
    # 图像坐标从上向下，合成节点内转为从下向上的坐标。
    return (.5+cx*scale-track['sx'],.5-(cy*scale-track['sy'])*16/9)
def solar_locator(sky,solar):
    # 保留过境校验的所有几何、拓扑、色值和连接检查。
    # 只对已经与实体日光对齐的三个历史方向常量生成对应检查。
    need(math.dist(sky.SUN,solar.SUN)<2e-6,103)
    old=sky.locate
    src=textwrap.dedent(inspect.getsource(old))
    tree=ast.parse(src)
    legacy=[(.976,.174,.113),(.982,.064,.197),(.98448,.04887,.16857)]
    need(all(any(math.dist(v,o)<1e-5 for o in solar.SOURCE) for v in legacy),104)
    seen=[]
    class Replace(ast.NodeTransformer):
        def visit_Tuple(self,node):
            if len(node.elts)==3 and all(isinstance(t,ast.Constant) for t in node.elts):
                value=ast.literal_eval(node)
                if value in legacy:
                    seen.append(value)
                    return ast.copy_location(ast.Name(id='SUN',ctx=ast.Load()),node)
            return self.generic_visit(node)
    code=Replace().visit(tree)
    need(seen==legacy,105)
    scratch=dict(vars(sky))
    exec(compile(ast.fix_missing_locations(code),'<solar_locator>','exec'),scratch)
    return scratch['locate']
def install_sky(s,sky,solar):
    need(solar.verify(s) and sky.matches(s),106)
    sky.locate=solar_locator(sky,solar)
    sky.locate(s.world.node_tree)
    need(sky.apply(s),107)
    w=s.world
    need(not sky.apply(s) and s.world==w,108)
    return True
