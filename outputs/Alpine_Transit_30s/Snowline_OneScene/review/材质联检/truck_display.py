"""独立货车暗部的显示变换后接口。只操作传入内存的真实显示像素。"""
from plan import *
import numpy as np
def mapping():
    p=loadmod(N/'四/patch.py','night_truck_grade')
    info=p.project_plan()
    table=read(V/'truck_plan.json')
    m=table['shots'][info.shot]
    need(info.shot=='T06' and m['camera']==info.camera and m['scene']==info.source_scene,180)
    need((info.output_key,info.source_key,info.first,info.last,info.source_first)==(169,310,100,238,241),181)
    track=read(Path(table['root'])/table['camera_table'])['06']['frames']
    need(len(track)==139,182)
    for j,frame in enumerate(track):
        need(frame['f']==j+info.source_first and abs(info.lens-frame['l'])<.001,183)
    return p,info,track
def check_camera(scene,meta,row):
    patch,info,track=mapping()
    need(row['key']=='TR2' and row['group']=='独立货车' and row['edit']-100==row['source']-241==row['local']-1,184)
    need(100<=row['edit']<=238 and meta['scene']==info.source_scene and meta['camera']==info.camera,185)
    need(scene.name==meta['scene_name'] and scene.camera.name==info.camera and scene.frame_current==row['source'],186)
    need(math.dist(scene.camera.matrix_world.translation,track[row['local']-1]['p'])<.004 and abs(scene.camera.data.lens-info.lens)<.001,187)
    need(not scene.render.use_compositing and not scene.render.use_sequencer and
         all(layer.material_override is None for layer in scene.view_layers),188)
    return patch,info
def apply_display(scene,meta,row,pixels):
    patch,info=check_camera(scene,meta,row)
    need(type(pixels) is np.ndarray and pixels.shape[:2]==(576,1024),189)
    before=pixels.copy()
    frame=patch.capture(scene,pixels,shot=info.shot,output=row['edit'],source_scene=meta['scene'],
                        scope=patch.SCOPE,encoding=patch.DISPLAY,clean=True)
    result=patch.apply(frame)
    need(result is not None and result.applied and patch.apply(result) is result,190)
    need(np.array_equal(before,pixels) and np.array_equal(before,patch.revert(frame)),191)
    return inspect_change(before,np.asarray(result.pixels))
def inspect_change(before,after):
    factor=255./np.iinfo(before.dtype).max if before.dtype.kind=='u' else 255.
    a=before[:,:,:3].astype(float)*factor;b=after[:,:,:3].astype(float)*factor
    y=a@np.array([.2126,.7152,.0722])
    delta=b-a;protected=(y<=8)|(y>=88)|(np.max(a,axis=2)>=95)
    need(np.all(np.isfinite(delta)) and delta.min()>=-1e-4 and delta.max()<=6.01,192)
    need(not np.any(abs(delta[protected])>1e-4),193)
    changed=np.any(abs(delta)>1e-4,axis=2)
    need(np.any(changed),194)
    return after,dict(changed=int(changed.sum()),protected=int(protected.sum()),max_gain=float(delta.max()))
def test():
    p,q,track=mapping()
    rows=[r for r in read(H/'静帧清单.json')['rows'] if r['key']=='TR2']
    need(len(rows)==3 and all(r['edit']-q.first==r['source']-q.source_first for r in rows),195)
    # 纯数组边界测试，不作为实拍或画面证据。
    a=np.repeat(np.tile(np.arange(256,dtype=np.uint8),(32,1))[:,:,None],3,axis=2)
    x=p.DisplayFrame(a,q.shot,169,310,q.source_scene,q.camera,q.lens,p.SCOPE,p.DISPLAY,'AgX',True,True)
    y=p.apply(x);need(y is not None and p.apply(y) is y,196)
    _,r=inspect_change(a,y.pixels)
    need(p.apply(x._replace(output=1249)) is None and p.apply(x._replace(clean=False)) is None,197)
    print('独立车段匹配',len(track),'候选',len(rows),'受保护样点',r['protected'])
if __name__=='__main__':test()
