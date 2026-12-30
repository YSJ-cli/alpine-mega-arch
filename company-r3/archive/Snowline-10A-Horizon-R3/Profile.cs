// Non-uniform grid traversal for the changed distant terrain only.
// Input/output via pipes. No scene or file I/O.
using System;
using System.IO;
using System.Runtime.CompilerServices;
using static System.Math;

public static class FarProfile {
    const MethodImplOptions Fast=MethodImplOptions.AggressiveInlining;
    static double[] x,y;
    static float[] z;
    static int w,h;
    static readonly bool centre=Environment.GetEnvironmentVariable("FAR_CENTRE")=="1";
    static int Cell(double[] v,double p){
        int a=0,b=v.Length-1;
        while(b-a>1){int m=(a+b)/2;if(p<v[m])b=m;else a=m;}
        return a;
    }
    struct Ray {
        public double px,py,pz,dx,dy,fx,fy,fz,far;
        public double m,r,c,t,i,safe,at,danger,remote;
        double fd,margin,protect,prev,zh,dep;
        [MethodImpl(Fast)]
        double Border(double b){
            return Min(((dx>0?b:-b)-px)/dx,((dy>0?b:-b)-py)/dy);
        }
        // For a straight triangular section, z / radius is monotone.
        // Test grid crossings, diagonal crossings and cut intersections.
        [MethodImpl(Fast)]
        void Step(double u,double v){
            double a=v/u,depth=u*fd+v*fz;
            if(a>m){m=a;r=u;}
            if(a>c && depth<=far){c=a;t=u;}
            if(a>i && u<=margin)i=a;
            if(u>=10750 && u<=protect && a>safe){safe=a;at=u;}
            if(u>=(far<20000?16900:margin-400) && a>danger)danger=a;
            if(u>=margin && a>remote)remote=a;
            if(prev>0){
                if((dep<=far)!=(depth<=far)){
                    double q=(far-dep)/(depth-dep),l=prev+q*(u-prev),b=(zh+q*(v-zh))/l;
                    if(b>c){c=b;t=l;}
                }
                if(prev<margin && u>=margin){
                    double b=(zh+(v-zh)*((margin-prev)/(u-prev)))/margin;
                    i=Max(i,b);remote=Max(remote,b);
                }
                double late=far<20000?16900:margin-400;
                if(prev<late && u>=late){
                    double b=(zh+(v-zh)*((late-prev)/(u-prev)))/late;
                    danger=Max(danger,b);
                }
            }
            prev=u;zh=v;dep=depth;
        }
        public void Compute(){
            fd=fx*dx+fy*dy;
            margin=Border(20000);
            protect=17000;
            foreach(double cx in new double[]{-2510,-634})
            foreach(double cy in new double[]{-1356,-40}){
                double hx=px-cx,hy=py-cy,d=hx*dx+hy*dy;
                protect=Min(protect,Sqrt(16400*16400-hx*hx-hy*hy+d*d)-d);
            }
            safe=danger=remote=-1e6;at=0;prev=0;
            double a=centre?0.001:Border(6200);
            int j=Cell(x,px+dx*a),k=Cell(y,py+dy*a);
            int sx=dx>0?1:-1,sy=dy>0?1:-1;
            double rx=1/dx,ry=1/dy;
            while(j>=0 && k>=0 && j<w-1 && k<h-1){
                int l=k*w+j;
                double x0=x[j]-px,y0=y[k]-py,wx=x[j+1]-x[j],wy=y[k+1]-y[k];
                double tx=(x0+(sx>0?wx:0))*rx,ty=(y0+(sy>0?wy:0))*ry;
                double b=Min(tx,ty);
                double f=(dx*a-x0)/wx,g=(dy*a-y0)/wy;
                double F=(dx*b-x0)/wx,G=(dy*b-y0)/wy;
                double z0=z[l]-pz,z1=z[l+1]-pz,z2=z[l+w]-pz,z3=z[l+w+1]-pz;
                if(prev==0)Step(a,z0+f*(z1-z0)+g*(z2-z0)+Min(f,g)*(z3+z0-z1-z2));
                if((f>g)!=(F>G)){
                    double q=(f-g)/((f-g)-(F-G));
                    Step(a+(b-a)*q,z0+(f+(F-f)*q)*(z3-z0));
                }
                Step(b,z0+F*(z1-z0)+G*(z2-z0)+Min(F,G)*(z3+z0-z1-z2));
                if(tx<=ty)j+=sx;
                if(tx>=ty)k+=sy;
                a=b;
            }
        }
    }
    static double[] Doubles(BinaryReader src,int n){
        var v=new double[n];for(int j=0;j<n;j++)v[j]=src.ReadDouble();return v;
    }
    public static void Run(){
        using var src=new BinaryReader(new BufferedStream(Console.OpenStandardInput(),1<<20));
        using var dst=new BinaryWriter(new BufferedStream(Console.OpenStandardOutput(),1<<20));
        w=src.ReadInt32();h=src.ReadInt32();
        x=Doubles(src,w);y=Doubles(src,h);z=new float[w*h];
        int n=src.ReadInt32(); double[] ax=Doubles(src,n),ay=Doubles(src,n);
        while(true){
            int frames=src.ReadInt32();if(frames==0)return;
            Buffer.BlockCopy(src.ReadBytes(4*w*h),0,z,0,4*w*h);
            for(int k=0;k<frames;k++){
                double[] v=Doubles(src,7);
                Ray q=new Ray{px=v[0],py=v[1],pz=v[2],fx=v[3],fy=v[4],fz=v[5],far=v[6]};
                for(int j=0;j<n;j++){
                    q.dx=Abs(ax[j])<1e-14?1e-30:ax[j]; q.dy=Abs(ay[j])<1e-14?1e-30:ay[j];
                    q.m=src.ReadDouble();q.r=src.ReadDouble();q.c=src.ReadDouble();
                    q.t=src.ReadDouble();q.i=src.ReadDouble();
                    q.Compute();
                    dst.Write(q.m);dst.Write(q.r);dst.Write(q.c);dst.Write(q.t);dst.Write(q.i);
                    dst.Write(q.safe);dst.Write(q.at);dst.Write(q.danger);dst.Write(q.remote);
                }
            }
            dst.Flush();
        }
    }
}
