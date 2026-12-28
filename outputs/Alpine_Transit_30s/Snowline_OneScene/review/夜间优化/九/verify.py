"""只读离线自检，不启动三维程序。生成统计报告仅写入本目录。"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import sys, math, json, time, ctypes
from types import SimpleNamespace as NS
from pathlib import Path
import numpy as np
import patch as p
from patch import ice as m
if os.name=='nt':
    k=ctypes.windll.kernel32
    k.SetPriorityClass(-1,0x40)
    cpu=ctypes.c_size_t();other=ctypes.c_size_t()
    if k.GetProcessAffinityMask(-1,ctypes.byref(cpu),ctypes.byref(other)):
        mask=cpu.value;first=mask&-mask
        k.SetProcessAffinityMask(-1,ctypes.c_size_t(first|((mask-first)&-(mask-first))))
D=Path(__file__).resolve().parent
def percent(a):
    return np.percentile(a,[0,5,50,95,100]).round(6).tolist()

def distance_to_arch(pts,glass):
    # 由实际相邻截面和两条三角边插值，得到滑行末端至曲面的法向距离。
    grid=glass.reshape(67,53,3)
    x,y,z=pts.T
    axis=grid[:,0,0]
    i=np.clip(np.searchsorted(axis,x)-1,0,65)
    t=(x-axis[i])/(axis[i+1]-axis[i])
    row=grid[i]*(1-t[:,None,None])+grid[i+1]*t[:,None,None]
    j=np.clip(np.sum(row[:,:,1]<y[:,None],axis=1)-1,0,51)
    a=grid[i,j];b=grid[i+1,j];c=grid[i+1,j+1];d=grid[i,j+1]
    cut=a[:,1]+t*(c[:,1]-a[:,1])
    n=m.unit(np.where((y<=cut)[:,None],np.cross(b-a,c-a),np.cross(c-a,d-a)))
    return m.dot(pts-a,n)

def acceptance(short=False):
    start=time.perf_counter()
    field=p.field(short);b=field.b
    w,bands=p.environment()
    ns=b['normal']
    support=b['support']
    assert np.allclose(np.linalg.norm(ns,axis=1),1.)
    assert np.allclose(support,(ns@b['witness'].T).max(1),atol=2e-7)
    assert np.min(support-(ns@b['glass'].T).max(1))>-.000001
    fs=np.arange(field.start,field.end+1)
    winds=p.wind(fs,np.arange(len(fs))%8)
    ref=np.array([w.velocity(t,float(bands[i%8])) for i,t in enumerate(fs)])
    assert np.allclose(winds,ref,rtol=1.e-10)
    rel=field.flow(fs-field.start,winds)
    test=np.einsum('ijk,ik->ij',m.rot(field.q),rel)
    err=np.linalg.norm(test-(ref-field.v),axis=1)
    assert err.max()<1.e-7
    norm=np.array([1.,0.,0.])
    assert m.flux(norm,norm)==0 and m.flux(-norm,norm)==1.
    assert m.flux(np.array([0.,1.,0.]),norm)==0
    assert np.isclose(m.flux(-norm*200,norm)/m.flux(-norm*100,norm),2)
    assert m.flux(np.array([-.5,.866,0]),norm)<.5
    root,body,pivot,camera=p.binding(short)
    assert p.pose(NS(frame_current=1632)) is None
    assert p.pose(NS(frame_current=2000,camera=NS(name='other'))) is None
    for j in ([0,100,233,255,359] if short else [0,235,359,360,449]):
        T=np.eye(4);T[:3,:3]=m.rot(field.q[j]);T[:3,3]=b['pos'][j]
        local=np.eye(4);local[:3,:3]=m.rot(field.qcam[j]);local[:3,3]=b['eye'][j]
        rig=NS(name=root,matrix_world=T)
        cam=NS(name=camera,parent=rig if short else NS(name=pivot,parent=rig),matrix_world=T@local,
            data=NS(type='PERSP',dof=NS(use_dof=False),lens=17.8,sensor_width=36,
                    shift_x=0,shift_y=0,clip_start=.009 if short else .012,clip_end=18000 if short else 68000))
        scene=NS(camera=cam,frame_current=j+field.start,render=NS(fps=30,fps_base=1,
                 resolution_x=1024,resolution_y=576,pixel_aspect_x=1,pixel_aspect_y=1))
        assert p.pose(scene)[0]==j+field.start
        cam.data.dof.use_dof=True
        try:p.pose(scene)
        except ValueError:pass
        else:raise AssertionError('景深保护失败')
    measured=[];joint=[];counts=[];contacts=[];lifetimes=[];modes=[];clearance=[];heights=[]
    lengths=[];energies=[];central=[];cover=[];signatures=[];planes=[];vis=[]
    prev=set();common=[];continuity=[];expected=[];realized=[]
    high=0.;low=1.;maxbytes=0;maxms=0.;events=0;total=0;overlap=0
    for idx,f in enumerate(fs):
        tic=time.perf_counter()
        data=field.frame(f,p.wind,field.shutter)
        maxms=max(maxms,1000*(time.perf_counter()-tic))
        v,faces,a=(data[k] for k in ('verts','faces','alpha'))
        assert np.isfinite(v).all() and np.isfinite(a).all() and a.min()>=0 and a.max()<.34
        assert len(v)<=m.MAX_VERTS and len(faces)<=m.MAX_FACES and faces.min()==0 and faces.max()==len(v)-1
        maxbytes=max(maxbytes,v.nbytes+a.nbytes+faces.nbytes)
        assert len(v)==len(data['ids'])*12
        ids=set(zip(data['ids'].round(8),data['mode']))
        assert len(ids)==len(data['ids'])
        if prev:common.append(len(ids&prev))
        prev=ids
        if idx%37==0:
            repeated=field.frame(f,p.wind,field.shutter)
            assert np.array_equal(v,repeated['verts']) and np.array_equal(a,repeated['alpha'])
            sample=field.frame(f+.00001 if f<field.end else f-.00001,p.wind,field.shutter)
            nl=min(len(v),len(sample['verts']))
            if nl==len(v)==len(sample['verts']):
                continuity.append(float(np.max(np.linalg.norm(v-sample['verts'],axis=1))))
            stream=field.events(idx,p.wind)
            t=stream[0]
            occ=np.count_nonzero((t>=idx-.5)&(t<idx+.5))
            realized.append(occ)
            flow=field.flow(idx,w.velocity(f))
            expected.append(float(m.flux(flow,ns)@b['area']*field.density/30))
            centers=v.reshape(-1,6,2,3).mean(2)[data['mode']==0,2]
            if len(centers):
                vv,ff,aa,n=p.dedup(data,centers[:1])
                assert n>=1 and len(vv)==len(v)-12*n and len(ff)==len(faces)-10*n
                assert len(aa)==len(vv)
                overlap+=1
        tri=data['face']
        verts=v.reshape(-1,12,3)
        dist=m.dot(verts,ns[tri,None])-support[tri,None]
        assert np.min(dist)>.000329 and v[:,2].min()>.90
        clearance.append(float(dist.min()))
        heights.append(float(v[:,2].min()))
        echo=m.dot(data['contact']-b['tri'][tri,0],ns[tri])
        planes.append(float(abs(echo).max()))
        assert planes[-1]<1.e-7
        slide=data['mode']==1
        if np.any(slide):
            lifetimes.extend(data['age'][slide])
            assert dist[slide].max()<.006
            if idx%9==0 or idx in (233,235):
                pt=verts[slide,-2:,:].mean(1)
                measured.extend(distance_to_arch(pt,b['glass']))
        lo=data['stats']['layers'];counts.append(lo);contacts.append(data['stats']['contacts'])
        modes.append(np.bincount(data['mode'],minlength=5))
        total+=len(v);events+=len(ids);high=max(high,float(a.max()))
        eye,rotation,target=field.camera(idx)
        if idx in (0,len(fs)-1,233 if short else 235):
            R=m.rot(field.q[idx])
            camera=(b['pos'][idx]+R@eye,R@rotation,1024*17.8/36,np.array([512.,288.]))
            snow,_,_=w.geometry(f,camera)
            assert len(snow)%8==0 and 0<len(snow)<=400000
            xyz=(snow.reshape(-1,4,2,3)[:,[0,3]].mean((1,2))-b['pos'][idx])@R
            vv,ff,aa,n=p.dedup(data,xyz)
            joint.append([int(f),len(snow)//8,len(vv)//12,n])
            assert len(aa)==len(vv) and len(ff)==len(vv)//12*10
        uv,z=m.project(v,eye,rotation)
        assert z.min()>.012
        xy=uv*[1024,576]
        face=xy[faces]
        x=face[:,1]-face[:,0];y=face[:,2]-face[:,0]
        areas=np.abs(x[:,0]*y[:,1]-x[:,1]*y[:,0])*.5
        opacity=areas*a[faces].mean(1)
        energies.append(float(opacity.sum()))
        cover.append(float(areas.sum()/(1024*576)))
        center=((uv[faces].mean(1)-[.5,.535])/[.11,.14])
        central.append(float(opacity[m.dot(center,center)<1].sum()/(1024*576*.11*.14*np.pi)))
        lengths.extend(data['length'])
        # 以去平移、去朝向、去尺度的六个横截面宽度及弯曲率判断模板重复。
        edges=verts.reshape(-1,6,2,3)
        widths=np.linalg.norm(edges[:,:,0]-edges[:,:,1],axis=2)
        centerline=edges.mean(2)
        df=m.unit(np.diff(centerline,axis=1))
        turn=np.linalg.norm(np.diff(df,axis=1),axis=2)
        signatures.append(np.column_stack([widths[:,1:5]/widths.max(1,keepdims=True),turn]).round(4))
        vis.append(int(np.sum((uv[:,0]>=0)&(uv[:,1]>=0)&(uv[:,0]<=1)&(uv[:,1]<=1))))
    assert min(vis)>0 and min(common)>0 and len(continuity)>5 and max(continuity)<.0003
    assert max(central)<.007 and max(cover)<.17
    samples=np.vstack(signatures)
    repeat=1-len(np.unique(samples,axis=0))/len(samples)
    assert repeat<.02
    assert sum(contacts)>6000 and np.min(np.sum(modes,axis=0))>0
    assert abs(sum(realized)/sum(expected)-1)<.1
    # 合成时使用上游的曝光长度再测一轮关键帧。
    for f in ([241,320,474,496,560,600] if short else [1633,1740,1868,1992,1993,2082]):
        test=field.frame(f,p.wind,.255/30)
        assert test['stats']['count']<=m.MAX_STROKES
    assert min(measured)>0 and max(measured)<.012
    return {'联调抽样':joint,'掠走末端离面毫米':percent(np.array(measured)*1000),'帧数':len(fs),'三角面':len(ns),'有效面积':float(b['area'].sum()),
            '机速':percent(np.linalg.norm(field.v,axis=1)),'来流':percent(np.linalg.norm(rel,axis=1)),
            '速度误差':float(err.max()),'撞击':percent(contacts),'接触总数':int(sum(contacts)),
            '理论实测': [round(sum(expected),3),int(sum(realized))],
            '分层均数':np.mean(counts,axis=0).round(2).tolist(),'各类累计':np.sum(modes,axis=0).tolist(),
            '最低外间距毫米':min(clearance)*1000,'最低高度':min(heights),'贴合误差':max(planes),
            '跨帧留存数':percent(common),'微步最大位移毫米':max(continuity)*1000,
            '微步组数':len(continuity),'形状重复率':repeat,'长度像素':percent(lengths),
            '平均透明覆盖率':float(np.mean(energies)/(1024*576)),'中心透明覆盖上限':max(central),
            '相邻曝光覆盖变化上限':float(np.max(np.abs(np.diff(energies)))/(1024*576)),
            '透明峰值':high,'几何面积上限':max(cover),'去重样例':overlap,
            '峰值条数':int(np.sum(counts,axis=1).max()),'条数':percent(np.sum(counts,axis=1)),
            '输出数组峰值字节':maxbytes,'峰值计算毫秒':round(maxms,2),
            '合计计算秒':round(time.perf_counter()-start,2),'总条次':events,
            '总顶点次':total,'已画面验收':False,'已运行三维应用':False}
if __name__=='__main__':
    r={'正式':acceptance(True),'独立':acceptance(False)}
    (D/'数值验收.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    print('专项九离线数值通过')
