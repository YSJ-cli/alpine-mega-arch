"""The original diagonal, including the narrow front fan. No UV atlas or screen coordinates."""
import numpy as np
if __package__:
    from .flight import DATA,mag,unit,dot
else:
    from flight import DATA,mag,unit,dot

class Glass:
    def __init__(self):
        with np.load(DATA,allow_pickle=False) as a:
            self.vertices=a['v']
            self.faces=a['t']
        self.grid=self.vertices.reshape(67,53,3)
        A,B,C,D=(x.reshape(-1,3) for x in (self.grid[:-1,:-1],self.grid[1:,:-1],self.grid[:-1,1:],self.grid[1:,1:]))
        self.o=np.repeat(A,2,axis=0)
        self.du=np.stack((B-A,D-C),1).reshape(-1,3)
        self.dv=np.stack((D-B,C-A),1).reshape(-1,3)
        self.n=unit(np.cross(self.du,self.dv))
        self.area=mag(np.cross(self.du,self.dv))*.5
        self.total=self.area.sum()
        self.cdf=np.cumsum(self.area)/self.total
        self.cdf[-1]=1.
        self.centers=self.vertices[self.faces].mean(1)
        assert np.count_nonzero(self.area)==6812
        assert np.array_equal(self.o,self.vertices[self.faces[:,0]])
        assert np.min(self.n[:,2])>=0
        self.dX=self.du[:,0]
        self.dS=np.maximum(dot(self.dv,self.dv),1e-16)
        self.X=self.grid[:,0,0]
    def sample(self,u,a,b):
        k=np.searchsorted(self.cdf,u,side='right')
        r=np.sqrt(a)
        # Lower triangle A,B,D and upper A,D,C
        st=np.where((k%2==0)[:,None],np.stack((r,r*b),1),np.stack((r*b,r),1))
        tip=k>=65*104
        st[tip,1]=(st[tip,1]-st[tip,0])/np.maximum(1-st[tip,0],1e-14)
        return st+np.stack((k//104,(k//2)%52),1)
    def index(self,st):
        cell=np.minimum(np.maximum(st.astype(np.int32),0),(65,51))
        a,b=(st-cell).T
        tip=cell[:,0]==65
        b=np.where(tip,a+(1-a)*b,b)
        k=104*cell[:,0]+2*cell[:,1]+((a<b)|tip)
        return k,a,b
    def eval(self,st):
        k,a,b=self.index(st)
        return self.o[k]+self.du[k]*a[:,None]+self.dv[k]*b[:,None],self.n[k],k
    def delta(self,k,move,st):
        # Metric inverse of the piecewise affine chart; unlike XY inversion this is stable at the sill.
        dx=move[:,0]/self.dX[k]
        ds=dot(move-self.du[k]*dx[:,None],self.dv[k])/self.dS[k]
        tip=k>=65*104
        v=st[tip,1]%1.
        ds[tip]=(ds[tip]-(1-v)*dx[tip])/np.maximum(.001,66-st[tip,0]-dx[tip])
        return np.stack((dx,ds),1)
    def fit(self,points,guess,iterations=2):
        st=guess.copy()
        for _ in range(iterations):
            p,n,k=self.eval(st)
            diff=points-p
            st+=self.delta(k,diff-dot(n,diff)[:,None]*n,st)
            st=np.clip(st,[.00001,.00001],[65.99999,51.99999])
        return st
    def xy_face(self,p):
        return self.signed_xy(p,face_only=True)
    def signed_xy(self,p,with_normal=False,face_only=False):
        # Independent check vs height of exact triangles. Outside the glass has no height.
        x,y,z=p.T
        i=np.clip(np.searchsorted(self.X,x,side='right')-1,0,65)
        a=(x-self.X[i])/(self.X[i+1]-self.X[i])
        def boundary(col):
            return (1-a)*self.grid[i,col,1]+a*self.grid[i+1,col,1]
        width=boundary(-1)
        ok=(x>=self.X[0])&(x<self.X[-1])&(y>=boundary(0))&(y<=width)
        # The section profiles are similar. Correct the lookup with the exact local samples.
        j=np.clip(np.searchsorted(self.grid[0,:,1]/self.grid[0,-1,1],y/np.maximum(width,1e-15))-1,0,51)
        j=np.clip(j+(y>boundary(j+1))-(y<boundary(j)),0,51)
        diag=(1-a)*self.grid[i,j,1]+a*self.grid[i+1,j+1,1]
        k=104*i+2*j+((y>diag)|(i==65))
        if face_only:return np.where(ok,k,-1)
        distance=np.where(ok,dot(p-self.o[k],self.n[k]),np.nan)
        return (distance,self.n[k]) if with_normal else distance
