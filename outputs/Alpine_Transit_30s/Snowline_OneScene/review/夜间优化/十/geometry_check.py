"""正式座舱离线几何抽检。只读工程和机位矩阵，不启动应用，不写缓存或媒体。
在独立目录使用支持标准压缩库的解释器和数值库运行。两次流式读取工程。
"""
import sys
sys.dont_write_bytecode=True
import json, re, struct
import numpy as np
from pathlib import Path
from types import SimpleNamespace as Box
from collections import Counter
import patch
from inspect_scene import DNA, chunks, geometry

spec=Path(__file__).resolve().parent
review=spec.parents[1]
base=spec.parents[2]

def local_file(digest,folder,ext):
    files=[p for p in folder.glob("*"+ext) if patch._token(p.name)==digest and p.is_file() and not p.is_symlink()]
    assert len(files)==1 and files[0].resolve().parent==folder.resolve()
    return files[0]

def g(ptr,key,fmt=None):
    c,i,b=blocks[ptr]
    return d.get(b,d.types[i],key,fmt)

def get_cam_table():
    path=local_file(_AUDIT,review,".json")
    data=json.loads(path.read_text(encoding="utf-8-sig"))
    samples=list(data.values())[2]
    out={}
    for frame,record in samples.items():
        a=list(record.values())
        if patch._token(a[1])!=patch._CAMERAS[1]:continue
        assert abs(a[2]-17.8)<.001 and 241<=int(frame)<=600
        out[int(frame)]=np.linalg.solve(np.asarray(a[4]),np.asarray(a[3]))
    assert sorted(out)==[241,474,492,493,600]
    return out

def read_scene():
    global blocks,d,group,camdata,geo,selected,cam,materials,ob,frame_table
    blocks={}
    for code,i,ptr,size,count,take in chunks(src):
        if code=="DNA1":
            d=DNA(take())
        elif code in ("OB","MA","CA","SC","ME") or (code=="DATA" and (size<=8 or 72<=size<=200)):
            blocks[ptr]=(code,i,take())
    assert not d.bad
    ob={p:g(p,"id.name")[2:] for p,(c,_,_) in blocks.items() if c=="OB"}
    cams={patch._token(v):p for p,v in ob.items() if patch._token(v) in patch._CAMERAS}
    cam=cams[patch._CAMERAS[1]]
    camdata=g(cam,"data")
    root=g(cam,"parent")
    assert patch._token(ob[root])==patch._ROOT
    scene=next(p for p,(c,_,_) in blocks.items() if c=="SC")
    assert abs(g(scene,"unit.scale_length")-1.)<1.e-5
    marker=g(scene,"markers.first")
    frame_table={}
    while marker:
        t=g(marker,"frame")
        frame_table[t]=g(marker,"camera")
        marker=g(marker,"next")
    assert frame_table[241]==cam and frame_table[601]!=cam and frame_table[1633]==cams[patch._CAMERAS[0]]
    assert not any(241<f<=600 or 1633<f<=2082 for f in frame_table)
    assert g(scene,"r.efra")>=2082
    for digest,start,end in patch._RANGES:
        camera=cams[digest]
        data=g(camera,"data")
        obj=Box(type="CAMERA",name=ob[camera],data=Box(type="PERSP" if not g(data,"type") else "OTHER",
            lens=g(data,"lens"),sensor_width=g(data,"sensor_x")))
        test=Box(camera=obj,unit_settings=Box(scale_length=g(scene,"unit.scale_length")))
        for frame in (start-1,start,end,end+1,474,1868):
            test.frame_current=frame
            assert patch._active(test)==(start<=frame<=end)
    assert g(camdata,"shiftx")==g(camdata,"shifty")==0
    assert abs(g(camdata,"clipsta")-.009)<.0001
    group=[p for p in ob if g(p,"parent")==root and g(p,"data") in blocks and blocks[g(p,"data")][0]=="ME"]
    materials={}
    selected={}
    for i,p in enumerate(group):
        m=g(p,"data")
        mt=g(m,"mat")
        if mt in blocks and g(m,"totcol")==1:
            a=struct.unpack_from("<Q",blocks[mt][2])[0]
            materials[p]=g(a,"id.name")[2:] if a in blocks else ""
        token=patch._token(ob[p])
        if token not in patch._TARGETS:continue
        row=patch._TARGETS[token]
        assert patch._token(materials[p])==row[1] and g(m,"totcol")==1
        assert not g(p,"restrictflag") and not g(p,"adt") and not g(p,"constraints.first")
        assert not g(m,"key") and not g(m,"id.lib") and not g(p,"id.lib")
        assert patch._near(g(p,"loc"),row[6]) and patch._near(g(p,"size"),(1.,1.,1.))
        assert (g(m,"totvert"),g(m,"totpoly"))==row[2:4]
        selected[i]=row
    assert len(selected)==len(patch._TARGETS)==94
    for p in [group[i] for i in selected]:
        assert g(p,"parentinv")==g(cam,"parentinv") and g(p,"rotmode")==1
        assert not any(g(p,"dloc")) and not any(g(p,"drot")) and g(p,"dscale")==(1.,1.,1.)
    geo=geometry(src,d,blocks,group)
    assert len(geo)==len(group)
    for i,row in selected.items():
        pos=geo[g(group[i],"data")][0]
        v=np.frombuffer(pos,"<f4").reshape(-1,3)
        assert patch._near(v.min(0),row[4]) and patch._near(v.max(0),row[5])

def matrole(p):
    return "玻璃" if re.search("glass|wind|window|glaz|canopy|透光|风挡|玻璃|舷窗|窗",materials.get(p,""),re.I) else ""

def localmatrix(p):
 x,y,z=g(p,'rot');cx,cy,cz=np.cos([x,y,z]);sx,sy,sz=np.sin([x,y,z])
 return np.array([[cz*cy,cz*sy*sx-sz*cx,cz*sy*cx+sz*sx],
                  [sz*cy,sz*sy*sx+cz*cx,sz*sy*cx-cz*sx],
                  [-sy,cy*sx,cy*cx]])*np.asarray(g(p,'size'))[None,:]
def initgeo():
 global vertices,world,tri,ns,xyz,spans,proj,frames,meta,idx,roles
 read_scene()
 frames=get_cam_table()
 vertices={};world={};tri={};meta={}
 for p in group:
  m=g(p,'data');pos,cs,os,_=geo[m]
  v=np.frombuffer(pos,'<f4').reshape(-1,3)
  vertices[p]=v
  world[p]=v@localmatrix(p).T+np.array(g(p,'loc'))
  meta[p]=(world[p].min(0),world[p].max(0))
 xyz=np.array([(meta[p][0]+meta[p][1])/2 for p in group])
 spans=np.array([meta[p][1]-meta[p][0] for p in group])
 idx={p:i for i,p in enumerate(group)}
 ns=np.array([len(vertices[p]) for p in group])
 proj=g(camdata,'lens')/g(camdata,'sensor_x')
def project(v,A):
 q=(v-A[:3,3])@A[:3,:3]
 return q[:,:2]*np.array([proj,-proj*16/9])/np.maximum(.009,-q[:,2:3])+0.5,-q[:,2]
def inview():
 result={}
 for f,A in frames.items():
  xy,z=project(xyz,A)
  radius=np.linalg.norm(spans,axis=1)*0.5
  result[f]=np.flatnonzero((z+radius>.009)&(np.abs(xy[:,0]-.5)*np.maximum(z,.009)<.5*z+radius*.72)&(np.abs(xy[:,1]-.5)*np.maximum(z,.009)<.5*z+radius*1.04)&(z-radius<1.7))
 return result
def brief(p):
 i=idx[p]
 return (i,'部位',classify(ob[p]),'材质',*[md[x] for x in mats(p)],'中心毫米',vec(xyz[i],1000),'尺寸毫米',vec(spans[i],1000))

def rays(W=640,H=360):
    # 在归一化机位平面取样，只统计几何交点。无颜色、灯光或图像输出。
    cand=inview()
    result={}
    for f,A in frames.items():
        oo=A[:3,3]
        hits=np.full((H,W),np.inf);pick=np.full((H,W),-1,dtype=np.int32)
        xx=((np.arange(W)+0.5)/W-.5)/proj; yy=(.5-(np.arange(H)+0.5)/H)*9/(16*proj)
        for i in sorted(cand[f],key=lambda k:np.linalg.norm(xyz[k]-oo)):
            p=group[i]
            if '玻璃' in matrole(p):continue
            v=(world[p]-oo)@A[:3,:3]
            if np.max(-v[:,2])<=.009:continue
            m=g(p,'data');pos,cs,os,_=geo[m]
            corners=np.frombuffer(cs,'<i4')
            edge=np.frombuffer(os,'<i4')
            xy,z=project(world[p],A);uv=xy*[W,H]
            if z.min()>.009 and ((uv.max(0)<.5).any() or (uv.min(0)>[W-.5,H-.5]).any()):continue
            if i not in tri:
                ns0=np.diff(edge)-2
                base=np.repeat(edge[:-1],ns0)
                offset=np.arange(len(base))-np.repeat(np.cumsum(ns0)-ns0,ns0)
                tri[i]=corners[np.column_stack([base,base+offset+1,base+offset+2])]
            ij=tri[i]
            lo=np.maximum(0,np.ceil(uv[ij].min(axis=1)-.5)).astype(int);hi=np.minimum([W,H],np.floor(uv[ij].max(axis=1)-.5)+1).astype(int)
            mask=(lo<hi).all(axis=1)&(z[ij].max(axis=1)>.009)
            for (x,y),(u,w),(ia,ib,ic) in zip(lo[mask],hi[mask],ij[mask]):
                h=hits[y:w,x:u]
                if h.max()<=min(z[ia],z[ib],z[ic]):continue
                a=v[ia];b=v[ib]-a;c=v[ic]-a
                # 直接求射线与三角形的距离及重心坐标
                normal=np.cross(b,c); denom=normal@a
                if abs(denom)<1e-13:continue
                X=xx[None,x:u];Y=yy[y:w,None]
                def dot(q):return q[0]*X+q[1]*Y-q[2]
                with np.errstate(divide='ignore',invalid='ignore'):
                    depth=denom/dot(normal)
                    vb=dot(np.cross(c,a))*depth/denom
                    vc=dot(np.cross(a,b))*depth/denom
                hit=(depth>=.009)&(depth<h)&(vb>=-1e-8)&(vc>=-1e-8)&(vb+vc<=1.00000001)
                if hit.any():
                    h[hit]=depth[hit];pick[y:w,x:u][hit]=i
        values,num=np.unique(pick,return_counts=True)
        result[int(f)]={int(i):int(n) for i,n in zip(values,num) if i>=0}
    return result

def audit_coverage():
    initgeo()
    samples=rays()
    visible={i for counts in samples.values() for i in selected if counts.get(i,0)>0}
    assert visible==set(selected)
    assert all(sum(t.get(i,0) for t in samples.values())>=12 for i in selected)
    # 将局部点经相机坐标变换和逆变换回代，机位变化不能改变毫米纹理坐标。
    error=0.
    for f,A in frames.items():
        for i,row in selected.items():
            p=group[i]
            eye=(world[p]-A[:3,3])@A[:3,:3]
            restored=eye@np.linalg.inv(A[:3,:3])+A[:3,3]
            local=(restored-np.array(g(p,"loc")))@np.linalg.inv(localmatrix(p)).T
            error=max(error,float(np.max(np.abs(vertices[p]-local))))
    assert error<1.e-8
    print("正式镜几何匹配",len(visible),"跨机位回代通过")
    for frame,counts in sorted(samples.items()):
        present={i for i in selected if i in counts}
        hits=sum(counts[i] for i in present)
        assert hits>0
        print("帧",frame,"目标件",len(present),"几何交点",hits,"万分比",round(hits*10000/(640*360)))
    roles=Counter(selected[i][0] for i in selected if i in samples[474])
    print("参考帧分项",*(int(roles[k]) for k in ("key","rocker","knob","liner","plate","rim","metal","curve","socket")))

_AUDIT='58fac799de60fa2bd07e'
src=local_file('c6600ffa8d62422e5e4e',base,".blend")
if __name__=="__main__":
    try:
        audit_coverage()
    except Exception:
        print("几何复核未通过")
        sys.exit(1)
