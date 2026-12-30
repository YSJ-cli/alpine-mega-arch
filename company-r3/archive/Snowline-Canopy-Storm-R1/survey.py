import inputs
from flight import *
import json
def spans(x,f):
    a=np.flatnonzero(np.diff(np.r_[False,x,False]))
    return [[int(f[i]),int(f[j-1])] for i,j in a.reshape(-1,2)]
def main():
    report={}
    with np.load(DATA) as d:
        tri=d['v'][d['t']]
    cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    area=mag(cross)*.5
    center=tri.mean(1)
    n=unit(cross)
    for shot,key in [('03',474),('13',1868)]:
        fl=Flight(shot)
        f=np.arange(fl.first,fl.last+1)
        p=np.array([5.35,0.,1.48])
        u=fl.at(f,p)
        cam=inv(fl.Q,u)
        row=dict(reference=p.tolist(),measures={},body_right_negative=spans(-u[:,1]<0,f),view_right_negative=spans(cam[:,0]<0,f))
        for name,x in [('flight',mag(fl.velocity)),('rel',mag(u)),('body_right',-u[:,1]),('cam_right',cam[:,0]),('turn_term',mag(np.cross(fl.omega,p))),('view_right_dot_body_right',-fl.Q[:,1,0])]:
            row['measures'][name]=np.round(np.percentile(x,[0,50,100]),5).tolist()
        print(shot,row['measures'],'negative',row['body_right_negative'],row['view_right_negative'])
        row['frames']={}
        for a in sorted(set([fl.first,fl.last,key,fl.first+90,fl.first+240,int(f[np.argmin(cam[:,0])]),int(f[np.argmax(cam[:,0])])])):
            i=a-fl.first
            eye,Q=fl.camera(a)
            uv,z=project(center,eye,Q)
            seen=in_view(uv,z)
            flow=fl.at(a,center)
            outward=dot(flow,n)>=0
            stats={'v_world':fl.velocity[i],'snow_world':fl.weather(a),'air_body':u[i],'air_camera':cam[i],'right_body':Q[:,0],'look_body':-Q[:,2],'eye':eye,'speed':mag(fl.velocity[i]),'relative':mag(u[i]),'in_frustum_m2':area[seen].sum(),'outgoing_m2':area[seen&outward].sum()}
            row['frames'][str(a)]={k:np.asarray(x).round(5).tolist() for k,x in stats.items()}
            print(a,'flight,relative',round(mag(fl.velocity[i]),2),round(mag(u[i]),2),'body',u[i].round(2),'cam',cam[i].round(2),'right',Q[:,0].round(3),'area',np.round([area[seen].sum(),area[seen&outward].sum()],2))
        report[shot]=row
    with open('wind_survey.json','x',encoding='utf8') as fp:json.dump(report,fp,indent=2)
if __name__=='__main__':main()
