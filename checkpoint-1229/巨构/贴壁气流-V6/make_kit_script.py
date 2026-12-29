from pathlib import Path
s=Path('../贴壁气流-V5/kit.py').read_text(encoding='utf8').replace('SL05','SL06').replace("name='雾 %03d","name='V6 雾 %03d")
s=s.replace("mat=d.materials.new", """# Protect the camp and deck camera ranges with continuous falloffs.
guard,_,end=tree('近景保护',[],[('V6 权重','Float')])
pos=node('ShaderNodeVectorTransform','机位世界坐标')
pos.vector_type='POINT';pos.convert_from='CAMERA';pos.convert_to='WORLD';pos.inputs[0].default_value=(0.,0.,0.)
eye=pos.outputs[0]
cx,_,_=split(eye)
lane=vec(M('MINIMUM',M('MAXIMUM',cx,-850.),-120.),-12.,104.)
camp=vm('LENGTH',vm('SUBTRACT',eye,(-1240.,-653.,407.)))
road=vm('LENGTH',vm('SUBTRACT',eye,lane))
fade=M('MINIMUM',ramp(camp,50.,105.,'营地与雪地'),ramp(road,18.,50.,'桥面车队'))
put(fade,end.inputs[0]);layout(end)
mat=d.materials.new""")
s=s.replace("p=node('ShaderNodeTexCoord'", """weight=group(guard,'近景保护').outputs[0]
p=node('ShaderNodeTexCoord'""")
s=s.replace("prop('sl_x')),","prop('sl_x'),mul(weight,prop('sl_phase'))),")
s=s.replace("tail=mul(ramp(px,","tail=mul(ramp(sub(px,mul(weight,prop('sl_lag'))),")
s=s.replace("sigma=mul(prop('sl_gain'),power,tail,body,grain,edge)","""head=prop('sl_head');tip=prop('sl_tail')
local=add(head,mul(sub(tip,head),ramp(u,.04,.74,'迎风与尾迹')))
amount=add(1.,mul(weight,sub(local,1.+0.)))
amount=mul(amount,sub(1.,mul(prop('sl_outer'),sub(1.,weight))))
sigma=mul(prop('sl_gain'),power,tail,body,grain,edge,amount)""")
s=s.replace("x=e['seed'][0],y=", """head=e.get('head',1.),tail=e.get('tail',1.),phase=e.get('shift',0.),lag=e.get('lag',0.),outer=float(e['group']==11),
                       x=e['seed'][0],y=""")
s=s.replace('整组追加。','整组追加。近景保护在营地与车队机位保留 V5 远雾。')
Path('kit.py').write_text(s,encoding='utf8')

